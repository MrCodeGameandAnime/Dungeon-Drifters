const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {labHarness, captureFailure} = require("./lab-harness.cjs");
const {evidence, entry, server, launch} = labHarness(__filename);

const protocol=async cdp=>{
  for(let i=0;i<2;i++)await cdp.send('HeapProfiler.collectGarbage');
  const c=await cdp.send('Memory.getDOMCounters');
  const detached=await cdp.send('DOM.getDetachedDomNodes').catch(error=>({error:error.message}));
  const names={};
  for(const node of detached.detachedNodes||[]) {
    const name=node.treeNode?.nodeName||'?';
    names[name]=(names[name]||0)+1;
  }
  const h=Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(row=>[row.name,row.value]));
  return {...c,jsHeapUsedBytes:h.JSHeapUsedSize,detachedTrees:names,detachedError:detached.error};
}
async function inspect(page) {
  return page.evaluate(()=>({connected:document.querySelectorAll('*').length,pendingRaf:window.outstandingRaf(),
    phase:document.querySelector('#combat-context').dataset.phase,cleanup:woodlandLab.inspect().cleanup}));
}
async function verify(){
  await fs.mkdir(evidence,{recursive:true});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  let browser;
  try {
    browser=await launch();
    const context=await browser.newContext({viewport:{width:1440,height:900}});
    await context.addInitScript(()=>{
      const pending=new Set();
      const request=window.requestAnimationFrame.bind(window);
      const cancel=window.cancelAnimationFrame.bind(window);
      window.requestAnimationFrame=callback=>{
        const id=request(time=>{pending.delete(id);callback(time);});
        pending.add(id);return id;
      };
      window.cancelAnimationFrame=id=>{pending.delete(id);cancel(id);};
      window.outstandingRaf=()=>pending.size;
    });
    const page=await context.newPage();
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    const cdp=await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    await page.goto('http://127.0.0.1:'+server.address().port+entry+'?formation=4v4');
    await page.waitForFunction(()=>woodlandLab.inspect().state==='ready');
    const samples=[];
    const control=await context.newPage(); await control.goto('about:blank');
    const ctrl=await context.newCDPSession(control); await ctrl.send('Performance.enable');
    const calibration=[];
    for(let turn=0;turn<6;turn++){
      await control.evaluate(()=>{ const outer=document.createElement('section'); for(let i=0;i<40;i++){const n=document.createElement('div');n.textContent='measurement';outer.append(n);} document.body.append(outer);outer.remove(); });
      calibration.push(await protocol(ctrl));
    }
    await control.close();
    for(let index=0;index<6;index++) {
      await page.evaluate(()=>{
        document.querySelector('#combat-context [data-choice="defend"]').click();
        if(document.querySelector('#combat-context').dataset.phase!=='execution')throw new Error('Expected playback');
        woodlandLab.dispose();
      });
      const unmounted=await inspect(page);
      assert.equal(unmounted.pendingRaf,0);
      assert.deepEqual(unmounted.cleanup,{nodes:0,refs:0,scheduled:false});
      samples.push({unmounted,unmountedMemory:await protocol(cdp)});
      await page.evaluate(async()=>woodlandLab.select('4v4'));
      const remounted=await inspect(page);
      assert.deepEqual(remounted.cleanup,{nodes:14,refs:13,scheduled:true});
      assert.equal(remounted.phase,'commands');
      assert.equal(remounted.pendingRaf,1);
      samples.at(-1).remounted=remounted;
      samples.at(-1).remountedMemory=await protocol(cdp);
    }
    assert.equal(new Set(samples.map(r=>r.unmounted.connected)).size,1);
    assert.equal(new Set(samples.map(r=>r.remounted.connected)).size,1);
    console.log('diagnostic listener ranges',samples.map(r=>[r.unmountedMemory.jsEventListeners,r.remountedMemory.jsEventListeners]));
    assert.deepEqual(errors,[]);
    await fs.writeFile(path.join(evidence,'dom-diagnostics.json'),JSON.stringify({browser:browser.version(),samples,calibration},null,2)+'\n');
    console.log('Captured detached-node diagnostics and the DOM-removal control.');
  } catch (error) {
    await captureFailure(browser,evidence);
    throw error;
  } finally {
    await browser?.close();
    server.close();
  }
}
verify().catch(error=>{console.error(error);process.exitCode=1;});
