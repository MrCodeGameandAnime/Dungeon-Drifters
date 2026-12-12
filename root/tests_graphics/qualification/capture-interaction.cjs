const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {labHarness, captureFailure} = require("./lab-harness.cjs");
const {evidence, entry, server, launch} = labHarness(__filename, {cacheArtwork: false});

const button=(page,name)=>page.getByRole('button',{name,exact:typeof name==='string'});
const waitPhase=(page,phase)=>page.waitForFunction(p=>document.querySelector('#combat-context')?.dataset.phase===p,phase,{timeout:7000});
const pathTo=(name)=>path.join(evidence,name);
async function recording(context,page,name,action) {
  const session=await context.newCDPSession(page);
  const dir=pathTo(name+'-frames');
  await fs.mkdir(dir,{recursive:true});
  const frames=[];
  session.on('Page.screencastFrame', frame=>{
    const index=frames.length;
    const file=path.join(dir,String(index).padStart(4,'0')+'.jpg');
    frames.push({file,time:frame.metadata.timestamp,write:fs.writeFile(file,Buffer.from(frame.data,'base64'))});
    void session.send('Page.screencastFrameAck',{sessionId:frame.sessionId}).catch(()=>{});
  });
  await session.send('Page.startScreencast',{format:'jpeg',quality:78,maxWidth:960,maxHeight:580,everyNthFrame:1});
  await action();
  await session.send('Page.stopScreencast');
  await Promise.all(frames.map(frame=>frame.write));
  assert.ok(frames.length>=10,'Expected live recording frames');
  let concat='';
  for(const [i,f] of frames.entries()){
    const p=f.file.replaceAll('\\','/').replaceAll("'","'\\''");
    const delta=frames[i+1]?.time-f.time;
    const hold=Number.isFinite(delta)?Math.max(.017,Math.min(2,delta)):.35;
    concat+="file '"+p+"'\nduration "+hold+"\n";
  }
  const tail=frames.at(-1).file.replaceAll('\\','/').replaceAll("'","'\\''");
  await fs.writeFile(pathTo(name+'.ffconcat'),concat+"file '"+tail+"'\n");
  await session.detach();
  return frames.length;
}
async function layout(page) {
  return page.evaluate(()=>{
    const scene=document.querySelector('#scene-viewport').getBoundingClientRect();
    const panel=document.querySelector('#combat-context').getBoundingClientRect();
    const zone=[...document.querySelectorAll('.lab-hud')].map(e=>e.getBoundingClientRect().toJSON());
    const controls=[...document.querySelectorAll('#combat-context button')].map(e=>({name:e.textContent,rect:e.getBoundingClientRect().toJSON()}));
    const labControls=[...document.querySelectorAll('.lab-toolbar button,.lab-toolbar select')].map(e=>e.getBoundingClientRect().toJSON());
    const partyRows=document.querySelectorAll('#mock-party li').length;
    return {scene:scene.toJSON(),panel:panel.toJSON(),zone,controls,labControls,partyRows,
      drifters:woodlandLab.inspect().actors.filter(actor=>actor.faction==='drifter').length,screen:[innerWidth,innerHeight]};
  });
}
function assertFit(d) {
  assert.ok(d.scene.bottom<=d.panel.top+.5);
  assert.equal(d.partyRows,d.drifters);
  assert.ok(d.labControls.every(r=>r.right<=d.scene.left+.5 || r.bottom<=d.scene.top+.5), 'Lab tools overlapped the scene');
  assert.ok(d.panel.bottom<=d.screen[1]+.5 && d.panel.left>=0 && d.panel.right<=d.screen[0]+.5);
  assert.ok(d.controls.every(x=>x.rect.height>=31 && x.rect.left>=d.panel.left-.5 && x.rect.right<=d.panel.right+.5 && x.rect.bottom<=d.panel.bottom+.5));
}
async function capture(page,profile,state,result) {
  const d=await layout(page);
  assertFit(d);
  result.layouts[profile+'-'+state]=d;
  await page.screenshot({path:pathTo(profile+'-'+state+'.png')});
}
async function start(){
  await fs.mkdir(evidence,{recursive:true});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const url='http://127.0.0.1:'+server.address().port+entry;
  let browser;
  try{
    browser=await launch();
    const result={browser:browser.version(),layouts:{},recordings:{},checks:[]};
    const desktop=await browser.newContext({viewport:{width:1440,height:900}});
    const page=await desktop.newPage();
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(url+'?formation=2v2');
    await waitPhase(page,'commands');
    await capture(page,'desktop','commands',result);
    const commands=(await layout(page)).controls.slice(0,4);
    assert.equal(new Set(commands.map(x=>x.rect.top)).size,1);
    await button(page,'Attack').focus();
    await page.keyboard.press('ArrowRight');
    assert.equal(await page.evaluate(()=>document.activeElement.textContent.trim()),'Defend');
    await page.evaluate(()=>{
      let active;
      window.mockPad=key=>{active=key;};
      Object.defineProperty(navigator,'getGamepads',{value:()=>[{
        mapping:'standard',buttons:Array.from({length:16},(_,i)=>({pressed:i===active})),
      }]});
    });
    await page.evaluate(()=>mockPad(14));
    await page.waitForFunction(()=>document.activeElement.textContent.trim()==='Attack');
    await page.evaluate(()=>mockPad(null));
    await page.keyboard.press('Enter');
    await waitPhase(page,'targeting');
    await capture(page,'desktop','targeting',result);
    assert.equal(await page.locator('#battle-markers [data-actor]').count(),2);
    await button(page,/Goblin Warrior/).click();
    await waitPhase(page,'abilities');
    await capture(page,'desktop','abilities',result);
    assert.equal(await page.locator('#target-detail [data-resource="mp"]').count(),0);
    assert.equal(await page.locator('#active-detail [data-resource="mp"]').count(),1);
    assert.ok(await button(page,/Ironwake Dismemberment/).isDisabled());
    await page.keyboard.press('Escape');
    assert.match(await page.evaluate(()=>document.activeElement.textContent),/Goblin Warrior/);
    await page.keyboard.press('Escape');
    assert.equal(await page.evaluate(()=>document.activeElement.textContent.trim()),'Attack');
    await button(page,'Attack').click();
    await button(page,/Goblin Warrior/).click();
    await button(page,/Crestgrave Reaping/).click();
    await waitPhase(page,'execution');
    await capture(page,'desktop','execution',result);
    assert.equal(await button(page,'Attack').count(),0);
    await button(page,'Interrupt').click();
    await waitPhase(page,'abilities');
    assert.ok(await page.evaluate(()=>!woodlandLab.inspect().execution.active));
    await page.keyboard.press('Escape');
    await page.keyboard.press('Escape');
    await button(page,'Heal').click();
    await button(page,/Azhvielle/).click();
    await waitPhase(page,'abilities');
    assert.equal(await page.locator('#target-detail [data-resource="mp"]').count(),1);
    await button(page,/Healing Draught/).click();
    await waitPhase(page,'execution');
    await waitPhase(page,'commands');
    await button(page,'Defend').click();
    await waitPhase(page,'execution');
    await waitPhase(page,'commands');
    await button(page,'Items').click();
    await waitPhase(page,'abilities');
    assert.ok(await button(page,/Smoke Flask/).isDisabled());
    await page.keyboard.press('Escape');
    await waitPhase(page,'commands');
    await button(page,'Attack').click();
    await button(page,/Goblin Warrior/).click();
    await button(page,'Activate Super').click();
    assert.ok(await button(page,/Third Gate Obsequy/).isEnabled());
    assert.ok(await button(page,'Activate Super').isDisabled());
    await button(page,/Third Gate Obsequy/).click();
    await waitPhase(page,'execution');
    await page.waitForFunction(()=>woodlandLab.inspect().execution.cue==='impact');
    await page.screenshot({path:path.join(evidence,'desktop-super-impact.png')});
    await waitPhase(page,'commands');
    await page.getByLabel('Formation').selectOption('1v1');
    await page.waitForFunction(()=>woodlandLab.inspect().formation==='1v1');
    await button(page,'Attack').click();
    await button(page,/Goblin/).click();
    result.recordings.finisher=await recording(desktop,page,'melee-finisher',async()=>{
      await button(page,/Crestgrave Reaping/).click();
      await waitPhase(page,'execution');
      await page.waitForFunction(()=>woodlandLab.inspect().execution.cue==='victory');
      await page.waitForTimeout(650);
      await page.screenshot({path:pathTo('desktop-defeat-victory.png')});
      await waitPhase(page,'commands');
      assert.equal(await page.locator('#scene-art [data-clip="goblinDefeat"]').count(),1);
    });
    assert.deepEqual(errors,[]);
    await desktop.close();
    const mobile=await browser.newContext({viewport:{width:667,height:375},deviceScaleFactor:2,isMobile:true,hasTouch:true});
    const m=await mobile.newPage();
    await m.goto(url+'?formation=4v4&super=unavailable');
    await waitPhase(m,'commands');
    await capture(m,'mobile','commands',result);
    await button(m,'Attack').tap();
    await waitPhase(m,'targeting');
    await capture(m,'mobile','targeting',result);
    assert.ok(await button(m,/Goblin Elite/).isDisabled());
    assert.equal(await m.locator('#mock-order li:visible').count(),4);
    assert.equal(await m.locator('#mock-order-extra').textContent(),'+4');
    await button(m,/Goblin Shaman/).tap();
    await waitPhase(m,'abilities');
    await capture(m,'mobile','abilities',result);
    assert.ok(await button(m,'Activate Super').isDisabled());
    result.recordings.magic=await recording(mobile,m,'magical-multi-target',async()=>{
      await button(m,/Cinderlung Vesper/).tap();
      await waitPhase(m,'execution');
      await capture(m,'mobile','execution',result);
      await m.waitForFunction(()=>woodlandLab.inspect().execution.cue==='impact');
      const hit=await m.evaluate(()=>woodlandLab.inspect().execution.feedback);
      assert.equal(hit.filter(x=>x.kind==='hp').length,3);
      await m.screenshot({path:pathTo('mobile-multi-impact.png')});
      await waitPhase(m,'commands');
      assert.equal(await m.locator('#scene-art [data-clip="cinderFx"]').count(),0);
    });
    await m.evaluate(()=>woodlandLab.dispose());
    assert.deepEqual(await m.evaluate(()=>woodlandLab.inspect().cleanup),{nodes:0,refs:0,scheduled:false});
    await mobile.close();
    result.checks=['target-first flow','horizontal commands','directional focus','focus restoration','disabled choices','resource omission','separate Super activation and playback','controller mapping probe','self actions','friendly targeting','multi-target playback','interruption','defeat hold','victory','touch','scene cleanup','mobile HUD clearance'];
    await fs.writeFile(pathTo('interaction-evidence.json'),JSON.stringify(result,null,2)+'\n');
    console.log('G1.3 passed desktop and mobile workflow, animation, resource, focus, and layout checks.');
  } catch (error) {
    await captureFailure(browser,evidence);
    throw error;
  } finally {
    await browser?.close();
    server.close();
  }
}
start().catch(e=>{console.error(e);process.exitCode=1;});
