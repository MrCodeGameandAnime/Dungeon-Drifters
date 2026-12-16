const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {labHarness, captureFailure} = require("./lab-harness.cjs");
const {evidence, entry, server, launch} = labHarness(__filename, {cacheArtwork:false});

const roster = {
  '1v1': ['Ser Branoc','Goblin'],
  '1v2': ['Ser Branoc','Goblin','Goblin'],
  '2v2': ['Ser Branoc','Azhvielle','Goblin','Goblin Warrior'],
  '4v4': ['Zhaivra Kelyth','Azhvielle','Ser Branoc','Joruun Veyr','Goblin Shaman','Goblin Elite','Goblin','Goblin Warrior'],
};
const assets = {'1v1':7, '1v2':7, '2v2':9, '4v4':13};
const prefixLayers = ['background','midground','ground','leaves'];

async function inspect(page, lineup) {
  return page.evaluate(async ({lineup, prefixLayers}) => {
    const state = woodlandLab.inspect();
    const holder = document.querySelector('#scene-viewport').getBoundingClientRect();
    const controls = document.querySelector('#combat-context').getBoundingClientRect();
    const hud = [...document.querySelectorAll('.lab-hud')].map(x => x.getBoundingClientRect().toJSON());
    const alphaBoxes = await Promise.all(state.actors.map(async actor => {
      const pic = actor.picture;
      const img = new Image();
      img.src = pic.url;
      await img.decode();
      const cv = document.createElement('canvas');
      cv.width = pic.width; cv.height = pic.height;
      const ctx = cv.getContext('2d');
      ctx.drawImage(img,pic.sx,pic.sy,pic.width,pic.height,0,0,pic.width,pic.height);
      const {data} = ctx.getImageData(0,0,pic.width,pic.height);
      let left = pic.width, right=0, top=pic.height, bottom=0;
      for(let y=0;y<pic.height;y++) for(let x=0;x<pic.width;x++){
        if(data[(y*pic.width+x)*4+3]<128) continue;
        left=Math.min(left,x); right=Math.max(right,x); top=Math.min(top,y); bottom=Math.max(bottom,y);
      }
      const {scale}=pic;
      return {id:actor.id, faction:actor.faction, left:pic.x+left*scale, right:pic.x+right*scale,
        top:pic.y+top*scale, bottom:pic.y+bottom*scale, groundDelta:pic.y+(bottom+1)*scale-actor.anchor[1]};
    }));
    const zIndexes = Object.fromEntries([...document.querySelectorAll('.lab-layer')].map(n => [n.dataset.layer,Number(n.style.zIndex)]));
    const network = performance.getEntriesByType('resource').filter(item => item.initiatorType === 'fetch' && new URL(item.name).pathname.startsWith('/res/') && item.transferSize);
    return {...state, alphaBoxes, zIndexes, holder:holder.toJSON(), controls:controls.toJSON(), hud, observedArtRequests:network.length,
      observedArtTransferBytes:network.reduce((sum,item)=>sum+item.transferSize,0)};
  },{lineup,prefixLayers});
}

function assertComposition(lineup,state){
  assert.deepEqual(state.bounds,[1920,1080]);
  assert.equal(state.formation,lineup);
  assert.deepEqual(state.actors.map(a=>a.name),roster[lineup]);
  assert.equal(new Set(state.actors.map(a=>a.id)).size,state.actors.length);
  assert.deepEqual(state.drawOrder.slice(0,4),prefixLayers);
  assert.equal(state.drawOrder.at(-1),'foreground');
  assert.equal(state.liveAssets,assets[lineup]);
  assert.ok(state.resources.every(a=>a.width>0 && a.height>0));
  assert.ok(Math.abs(state.holder.width/state.holder.height-16/9)<.006);
  assert.ok(state.holder.left>=-.1 && state.holder.right<=state.screen[0]+.1);
  assert.ok(state.controls.top >= state.holder.bottom - .5, 'Combat controls overlap the scene');
  for (const box of state.alphaBoxes){
    assert.ok(box.left>=0 && box.right<=1920 && box.top>=0 && box.bottom<=1080, JSON.stringify(box));
    assert.ok(Math.abs(box.groundDelta)<=4, JSON.stringify(box));
    assert.ok(box.top * state.holder.height/1080 + state.holder.top > Math.max(...state.hud.map(rect=>rect.bottom)), 'Actor encroached on the HUD');
  }
  const drifters=state.alphaBoxes.filter(x=>x.faction==='drifter');
  const enemies=state.alphaBoxes.filter(x=>x.faction==='enemy');
  assert.ok(Math.min(...enemies.map(x=>x.left))-Math.max(...drifters.map(x=>x.right))>=180);
  assert.ok(state.hud.every((rect,i)=>i===0 || rect.left > state.hud[i-1].right));
  assert.ok(state.drawOrder.every((id,i)=>state.zIndexes[id]===i));
}

function crossing(frame, foreground){
  const moving=frame.alphaBoxes.find(x=>x.id==='branoc');
  const anchor=frame.alphaBoxes.find(x=>x.id==='azhvielle');
  const w=Math.min(moving.right,anchor.right)-Math.max(moving.left,anchor.left);
  const h=Math.min(moving.bottom,anchor.bottom)-Math.max(moving.top,anchor.top);
  assert.ok(w>30 && h>35, 'Expected a meaningful sprite overlap');
  assert.equal(frame.zIndexes.branoc > frame.zIndexes.azhvielle,foreground);
  assert.equal(frame.drawOrder.at(-1),'foreground');
  assert.ok(Math.abs(moving.groundDelta)<=4);
}

async function main(){
  await fs.mkdir(evidence,{recursive:true});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  let browser;
  try{
    browser=await launch();
    const profiles={
      desktop:{viewport:{width:1440,height:900},deviceScaleFactor:1},
      mobile:{viewport:{width:844,height:390},deviceScaleFactor:3,isMobile:true,hasTouch:true},
      'mobile-narrow':{viewport:{width:667,height:375},deviceScaleFactor:2,isMobile:true,hasTouch:true},
    };
    const result={browser:browser.version(),profiles:{}};
    for (const [name,settings] of Object.entries(profiles)){
      const url='http://127.0.0.1:'+server.address().port+entry;
      const context=await browser.newContext(settings);
      const page=await context.newPage();
      await page.goto(url+'?formation=1v1');
      await page.waitForFunction(()=>window.woodlandLab?.inspect().state==='ready',{},{timeout:5000});
      const output={settings,formations:{},movement:{},coldDense:null,safeArea:null};
      for(const lineup of Object.keys(roster)){
        if(lineup!=='1v1'){
          await page.getByLabel('Formation').selectOption(lineup);
          await page.waitForFunction(id=>woodlandLab.inspect().state==='ready' && woodlandLab.inspect().formation===id,lineup);
        }
        await page.evaluate(()=>woodlandLab.freeze());
        const state=await inspect(page,lineup);
        assertComposition(lineup,state);
        const utilization = state.holder.width * state.holder.height / (settings.viewport.width * settings.viewport.height);
        if (lineup==='1v2') assert.equal(state.observedArtRequests,output.formations['1v1'].observedArtRequests);
        output.formations[lineup]={...state,viewportUtilization:utilization};
        await page.screenshot({path:path.join(evidence,name+'-'+lineup+'.png')});
      }
      if(name !== 'mobile-narrow'){
        for(const [tag,elapsed,front] of [['passing-in-front',405,true],['passing-behind',725,false]]){
          await page.evaluate(async t=>woodlandLab.previewMotion(t),elapsed);
          const pose=await inspect(page,'4v4');
          crossing(pose,front);
          output.movement[tag]=pose;
          await page.screenshot({path:path.join(evidence,name+'-4v4-'+tag+'.png')});
        }
        await page.evaluate(()=>woodlandLab.previewMotion(840));
        output.movement['corridor-approach']=await inspect(page,'4v4');
        assert.equal(output.movement['corridor-approach'].actors.find(x=>x.id==='branoc').anchor[0],890);
        await page.screenshot({path:path.join(evidence,name+'-4v4-corridor-approach.png')});
        const button=page.getByRole('button',{name:'Play movement'});
        if(name==='mobile') await button.tap(); else await button.press('Space');
        await page.waitForFunction(()=>woodlandLab.inspect().motion?.complete);
        const completed=await inspect(page,'4v4');
        assert.deepEqual(completed.actors.find(x=>x.id==='branoc').anchor,output.formations['4v4'].actors.find(x=>x.id==='branoc').anchor);
        assert.equal(completed.liveAssets,13);
        assert.ok(completed.motion.samples>10);
        output.movement.complete=completed;
        if(name==='mobile'){
          await page.evaluate(()=>{
            document.documentElement.style.setProperty('--lab-safe-left','34px');
            document.documentElement.style.setProperty('--lab-safe-right','26px');
            document.documentElement.style.setProperty('--lab-safe-bottom','18px');
          });
          await page.evaluate(()=>woodlandLab.freeze());
          let state=await inspect(page,'4v4');
          await page.evaluate(()=>new Promise(requestAnimationFrame));
          state=await inspect(page,'4v4');
          assertComposition('4v4',state);
          assert.ok(state.holder.left>=34 && state.holder.right<=settings.viewport.width-26 && state.holder.bottom<=settings.viewport.height-18);
          output.safeArea=state;
          await page.screenshot({path:path.join(evidence,'mobile-4v4-safe-insets.png')});
        }
        await page.evaluate(async()=>{
          await woodlandLab.select('1v1');
          woodlandLab.dispose();
        });
        assert.deepEqual(await page.evaluate(()=>woodlandLab.inspect().cleanup),{nodes:0,refs:0,scheduled:false});
      }
      await context.close();
      const cold=await browser.newContext(settings);
      const coldPage=await cold.newPage();
      await coldPage.goto(url+'?formation=4v4');
      await coldPage.waitForFunction(()=>woodlandLab.inspect().state==='ready');
      await coldPage.evaluate(()=>woodlandLab.freeze());
      output.coldDense=await inspect(coldPage,'4v4');
      assertComposition('4v4',output.coldDense);
      assert.equal(output.coldDense.observedArtRequests,13);
      result.profiles[name]=output;
      await cold.close();
    }
    const resilience=await browser.newContext();
    const page=await resilience.newPage();
    const url='http://127.0.0.1:'+server.address().port+entry;
    await page.goto(url+'?formation=1v1');
    await page.waitForFunction(()=>window.woodlandLab?.inspect().state==='ready');
    await page.route('**/goblin%20elite/base/Combat%20Idle.png',route=>route.abort());
    await page.getByLabel('Formation').selectOption('4v4');
    await page.waitForFunction(()=>woodlandLab.inspect().state==='error');
    assert.equal((await page.evaluate(()=>woodlandLab.inspect())).formation,'1v1');
    await page.unroute('**/goblin%20elite/base/Combat%20Idle.png');
    await page.evaluate(async()=>{
      const superseded=woodlandLab.select('4v4');
      await woodlandLab.select('2v2');
      await superseded;
    });
    assert.equal((await page.evaluate(()=>woodlandLab.inspect())).formation,'2v2');
    result.resilience={failedSwitchKeepsLastFormation:true,supersededSwitchIsolated:true};
    await resilience.close();
    await fs.writeFile(path.join(evidence,'composition-measurements.json'),JSON.stringify(result,null,2)+'\n');
    console.log('Verified all four formations in three viewport profiles, draw order, ground contact, motion overlap, safe insets, scene-scoped loading and disposal.');
  } catch (error) {
    await captureFailure(browser,evidence);
    throw error;
  } finally {
    await browser?.close();
    server.close();
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
