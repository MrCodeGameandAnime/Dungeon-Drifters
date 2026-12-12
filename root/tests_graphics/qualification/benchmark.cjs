const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {labHarness, captureFailure} = require("./lab-harness.cjs");
const {evidence, entry, server, launch} = labHarness(__filename);

const assertReady=(p,id)=>p.waitForFunction(f=>window.woodlandLab?.inspect().state==='ready'&&woodlandLab.inspect().formation===f,id);
const phase=(p,name)=>p.waitForFunction(v=>document.querySelector('#combat-context')?.dataset.phase===v,name);
const button=(p,n)=>p.getByRole('button',{name:n,exact:typeof n==='string'});
const action=async(p,target,ability)=>{
  await button(p,'Attack').click();
  await button(p,target).click();
  await button(p,ability).click();
  await phase(p,'execution');
};
const settled=(p)=>phase(p,'commands');
const on=async(p,name)=>p.getByLabel('Formation').selectOption(name).then(()=>assertReady(p,name));

async function counter(cdp){
  await cdp.send('HeapProfiler.collectGarbage');
  const dom=await cdp.send('Memory.getDOMCounters');
  const perf=Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(r=>[r.name,r.value]));
  return {...dom,jsHeapUsedBytes:perf.JSHeapUsedSize,jsHeapTotalBytes:perf.JSHeapTotalSize};
}
async function state(p){
  return p.evaluate(()=>{
    const s=woodlandLab.inspect();
    const resources=performance.getEntriesByType('resource').filter(x=>new URL(x.name).pathname.startsWith('/res/'));
    const scene=document.querySelector('#scene-viewport').getBoundingClientRect();
    const panel=document.querySelector('#combat-context').getBoundingClientRect();
    const nav=performance.getEntriesByType('navigation')[0];
    return {...s, navigation:{domContentLoadedMs:nav.domContentLoadedEventEnd,loadEventMs:nav.loadEventEnd,
      sampleFromNavigationMs:performance.now()}, transfer:{requests:resources.filter(x=>x.transferSize>0).length,
      bytes:resources.reduce((v,x)=>v+x.transferSize,0),
      names:resources.filter(x=>x.transferSize>0).map(x=>new URL(x.name).pathname)},
      rectangles:{scene:scene.toJSON(),panel:panel.toJSON(),viewport:[innerWidth,innerHeight]}};
  });
}
async function cadence(p){
  return p.evaluate(()=>new Promise(resolve=>{
    const values=[];
    let first,prev;
    const tick=t=>{
      first??=t;
      if(prev!==undefined)values.push(t-prev);
      prev=t;
      if(t-first<1200){requestAnimationFrame(tick);return;}
      const sorted=[...values].sort((a,b)=>a-b);
      resolve({count:values.length,p50:sorted[Math.floor((sorted.length-1)*.5)],
        p95:sorted[Math.floor((sorted.length-1)*.95)],long25:values.filter(x=>x>25).length,
        long50:values.filter(x=>x>50).length,max:Math.max(...values)});
    };
    requestAnimationFrame(tick);
  }));
}
function residue(s,expected){
  assert.equal(s.liveAssets,expected);
  assert.ok(!s.execution.active);
  assert.ok(!s.drawOrder.some(x=>/Fx|gateRear|gateWeapon/.test(x)));
}
async function verifyActive(p){
  const result=await p.evaluate(()=>({
    initiative:document.querySelector('#mock-order [aria-current="true"]')?.dataset.actor,
    party:document.querySelector('#mock-party [aria-current="true"]')?.dataset.actor,
  }));
  assert.deepEqual(result,{initiative:'branoc',party:'branoc'},'Initiative and party must identify the same active Drifter');
}
async function run(){
  await fs.mkdir(evidence,{recursive:true});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const url='http://127.0.0.1:'+server.address().port+entry;
  let browser;
  try{
    browser=await launch();
    const d={browser:browser.version(),profiles:{},checks:[]};
    const desktop={viewport:{width:1440,height:900},deviceScaleFactor:1};
    const wide={viewport:{width:844,height:390},deviceScaleFactor:3,isMobile:true,hasTouch:true};
    const narrow={viewport:{width:667,height:375},deviceScaleFactor:2,isMobile:true,hasTouch:true};

    const smoke=await browser.newContext(narrow);
    const p=await smoke.newPage();
    await p.goto(url+'?formation=4v4');
    await assertReady(p,'4v4');
    await verifyActive(p);
    await button(p,'Heal').tap();await phase(p,'targeting');
    assert.equal(await p.locator('#combat-context [data-choice]').count(),4);
    await button(p,/Azhvielle/).tap();await phase(p,'abilities');
    assert.equal(await p.locator('#active-detail').getAttribute('data-actor'),'branoc');
    assert.equal(await p.locator('#target-detail [data-resource="mp"]').count(),1);
    await p.keyboard.press('Escape');
    assert.equal(await p.evaluate(()=>document.activeElement.dataset.choice),'azhvielle');
    await p.keyboard.press('Escape');await settled(p);
    await button(p,'Attack').tap();await phase(p,'targeting');
    assert.equal(await p.locator('#combat-context [data-choice]').count(),4);
    assert.ok(await button(p,/Goblin Elite/).isDisabled());
    await button(p,/Goblin Shaman/).tap();await phase(p,'abilities');
    assert.equal(await p.locator('#target-detail [data-resource="mp"]').count(),0);
    await p.screenshot({path:path.join(evidence,'narrow-mobile-abilities.png')});
    await p.setViewportSize({width:375,height:667});
    await phase(p,'abilities');
    await p.setViewportSize(narrow.viewport);
    await p.evaluate(()=>{
      document.documentElement.style.setProperty('--lab-safe-left','30px');
      document.documentElement.style.setProperty('--lab-safe-right','20px');
      document.documentElement.style.setProperty('--lab-safe-bottom','14px');
    });
    await p.waitForFunction(()=>document.querySelector('#combat-context').getBoundingClientRect().bottom<=innerHeight-14);
    const safe=await state(p);
    assert.equal(safe.formation,'4v4');
    assert.ok(safe.rectangles.panel.bottom<=361.1);
    assert.ok(safe.rectangles.scene.right<=647.1);
    assert.ok(safe.rectangles.panel.top>=safe.rectangles.scene.bottom);
    const rail=await p.evaluate(() => {
      const top=document.querySelector('.lab-toolbar h1').getBoundingClientRect().top;
      const bottom=document.querySelector('#reset-fixture').getBoundingClientRect().bottom;
      const limit=document.querySelector('#combat-context').getBoundingClientRect().top;
      return {top,bottom,limit};
    });
    assert.ok(rail.top>=0 && rail.bottom<=rail.limit, 'Lab toolbar must stay within its landscape safe area');
    await p.screenshot({path:path.join(evidence,'narrow-mobile-safe-insets.png')});
    await p.keyboard.press('Escape');await p.keyboard.press('Escape');await settled(p);
    await on(p,'1v1');
    await button(p,'Heal').tap();await phase(p,'abilities');
    await p.keyboard.press('Escape');await settled(p);
    await smoke.close();

    for (const [name,settings] of Object.entries({desktop,wideMobile:wide})){
      const profiles=[];
      for(let round=0;round<3;round++){
        const context=await browser.newContext(settings);
        const page=await context.newPage();
        const errors=[];
        page.on('pageerror',error=>errors.push(error.message));
        const cdp=await context.newCDPSession(page);
        await cdp.send('Performance.enable');
        await page.goto(url+'?formation=4v4');
        await assertReady(page,'4v4');
        const cold=await state(page);
        assert.equal(cold.liveAssets,13);
        assert.equal(cold.transfer.requests,13);
        await verifyActive(page);
        const idle=await cadence(page);
        const memoryBefore=await counter(cdp);
        const clock=await state(page);
        const recorded=[];
        for(let repeat=0;repeat<3;repeat++){
          if(repeat>0){
            await page.getByRole('button',{name:'Reset mock'}).click();
            await assertReady(page,'4v4');
          }
          const before=await state(page);
          await action(page,/Goblin Shaman/,/Cinderlung Vesper/);
          if (repeat===0) {
            await page.waitForFunction(()=>woodlandLab.inspect().execution.cue==='impact');
            const live=await state(page);
            assert.equal(live.execution.feedback.filter(x=>x.kind==='hp').length,3);
            assert.equal(live.execution.feedback.find(x=>x.kind==='mp')?.text,'−4 MP');
            if(round===0)await page.screenshot({path:path.join(evidence,name+'-dense-impact.png')});
          }
          await settled(page);
          const end=await state(page);
          residue(end,13);
          assert.equal(end.lastExecution.result,'completed');
          assert.equal(end.lastExecution.cues,1);
          assert.ok(end.lastExecution.firstFeedbackMs>=680);
          assert.ok(end.lastExecution.peakEstimatedRgbaBytes>end.rgbaBytes);
          assert.ok(end.clocks.ambientMs>=before.clocks.ambientMs);
          const focus=await page.evaluate(()=>document.activeElement.dataset.choice);
          assert.equal(focus,'attack');
          recorded.push({timing:end.lastExecution,extraRequests:end.transfer.requests-before.transfer.requests,
            extraTransferBytes:end.transfer.bytes-before.transfer.bytes,memory:await counter(cdp)});
        }
        const repeatMemory=await counter(cdp);
        const swaps=[];
        let previousAmbient=(await state(page)).clocks.ambientMs;
        for(const formation of ['1v1','2v2','4v4','1v2','4v4']){
          await on(page,formation);
          const s=await state(page);
          const count={'1v1':7,'1v2':7,'2v2':9,'4v4':13}[formation];
          residue(s,count);
          assert.ok(s.clocks.ambientMs>=previousAmbient,'Formation change restarted environmental time');
          assert.ok(s.clocks.actorMs<s.clocks.ambientMs,'Actor idle time should have its own epoch');
          previousAmbient=s.clocks.ambientMs;
          swaps.push({formation,assets:s.liveAssets,loadMs:s.load.readyMs,reused:s.load.reusedKeys.length,
            clocks:s.clocks});
        }
        await page.evaluate(()=>woodlandLab.dispose());
        assert.deepEqual((await state(page)).cleanup,{nodes:0,refs:0,scheduled:false});
        const disposedMemory=await counter(cdp);
        assert.deepEqual(errors,[]);
        profiles.push({cold,idle,memoryBefore,clock,recorded,repeatMemory,swaps,disposedMemory});
        await context.close();
      }
      d.profiles[name]=profiles;
    }

    const recover=await browser.newContext(desktop);
    const page=await recover.newPage();
    await page.goto(url+'?formation=2v2');
    await assertReady(page,'2v2');
    await page.route('**/Cinderlung%20Vesper%20-%20War%20Breath.png',route=>route.abort());
    await button(page,'Attack').click();
    await button(page,/Goblin Warrior/).click();
    await button(page,/Cinderlung Vesper/).click();
    await page.waitForFunction(()=>woodlandLab.inspect().lastExecution?.result==='load-failed');
    await phase(page,'abilities');
    assert.equal(await page.evaluate(()=>document.activeElement.dataset.choice),'cinder');
    residue(await state(page),9);
    await page.unroute('**/Cinderlung%20Vesper%20-%20War%20Breath.png');
    await button(page,/Cinderlung Vesper/).evaluate(node=>{node.click();node.click();});
    await phase(page,'execution');
    await page.waitForFunction(()=>woodlandLab.inspect().execution.cue==='impact');
    await button(page,'Interrupt').click();
    await phase(page,'abilities');
    assert.equal((await state(page)).lastExecution.result,'interrupted');
    assert.equal((await state(page)).lastExecution.cues,1);
    assert.equal(await page.locator('[data-type=feedback]').count(),0);
    assert.equal(await page.evaluate(()=>document.activeElement.dataset.choice),'cinder');
    residue(await state(page),9);
    await page.keyboard.press('Escape');await page.keyboard.press('Escape');
    await action(page,/Goblin Warrior/,/Crestgrave Reaping/);
    await page.route('**/goblin%20elite/base/Combat%20Idle.png',route=>route.abort());
    await page.getByLabel('Formation').selectOption('4v4');
    await page.waitForFunction(()=>woodlandLab.inspect().state==='error');
    assert.equal((await state(page)).formation,'2v2');
    await phase(page,'abilities');
    assert.equal(await page.evaluate(()=>document.activeElement.dataset.choice),'reaping');
    await page.unroute('**/goblin%20elite/base/Combat%20Idle.png');
    await on(page,'4v4');
    await settled(page);
    await page.screenshot({path:path.join(evidence,'desktop-dense-commands.png')});
    residue(await state(page),13);
    await on(page,'1v1');
    await action(page,/Goblin/,/Crestgrave Reaping/);
    await settled(page);
    const goblin=page.locator('#scene-art [data-clip="goblinDefeat"]');
    const leaves=page.locator('#scene-art [data-clip="leaves"]');
    const crop=locator=>locator.evaluate(node=>node.style.backgroundPosition);
    const settledPose=await crop(goblin), ambientFrame=await crop(leaves);
    await page.waitForTimeout(430);
    assert.equal(await crop(goblin),settledPose,'Defeat pose should remain held');
    assert.notEqual(await crop(leaves),ambientFrame,'Leaves continue while an actor pose is held');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'reset-fixture');
    await recover.close();
    d.checks=['active identity','four allied/enemy options','resource omission','back focus','safe insets and orientation round-trip',
      'three runs per profile','repeated playback and transition disposal','missing action and formation recovery',
      'interruption after impact','duplicate action guard','ambient clock continues through defeat hold','focus reaches reset on settlement'];
    d.narrowSafe=safe.rectangles;
    await fs.writeFile(path.join(evidence,'benchmark.json'),JSON.stringify(d,null,2)+'\n');
    console.log('G1.4 lifecycle, performance and responsive checks passed in six timed and two functional contexts.');
  } catch (error) {
    await captureFailure(browser,evidence);
    throw error;
  } finally {
    await browser?.close();
    server.close();
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
