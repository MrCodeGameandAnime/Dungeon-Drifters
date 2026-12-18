import {createScene} from "/woodland/scene.mjs";
import {createPresentationScene,loadPresentation} from "/woodland/presentation_wasm.mjs";

function stats(values) {
  if (!values.length) return null;
  const sorted=[...values].sort((a,b)=>a-b), q=p=>sorted[Math.min(sorted.length-1,Math.ceil(p*sorted.length)-1)];
  return {count:sorted.length,median:q(.5),p95:q(.95),p99:q(.99),max:sorted.at(-1)};
}

// Matched real-time runs alternate order to reduce warm-up and thermal bias.
export async function runBenchmark(test,source,{pairs=5,seconds=60}={}) {
  if (!Number.isSafeInteger(pairs) || pairs<1 || !Number.isSafeInteger(seconds) || seconds<1) throw Error("Invalid benchmark duration");
  const stage=document.querySelector("#stage"), rt=await loadPresentation(new URL("/proof/",location.href));
  const actors=test.actors, event=source.event, runs=[];
  async function run(mode,seconds) {
    const frames=[],sample=[],paint=[],plans=[],feedback=[],response=[],complete=[],ready=[];
    let failure="";
    const diag=d=>{
      if (d.type==="fallback") failure=d.reason;
      if (d.type==="frame") {sample.push(d.sample);paint.push(d.paint);}
      if (d.type==="plan") plans.push(d.ms);
    };
    const init=performance.now();
    const scene=mode==="wasm" ? createPresentationScene(stage,actors,test.sceneId,rt,diag,true)
      : createScene(stage,actors,test.sceneId);
    await scene.start(); const startup=performance.now()-init;
    await scene.play(event,()=>{},new AbortController().signal,false);
    let running=true, last=0, peak=performance.memory?.usedJSHeapSize??0;
    function tick(now) {
      if (!running) return;
      if (last) frames.push(now-last); last=now;
      peak=Math.max(peak,performance.memory?.usedJSHeapSize??0); requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
    const stop=new AbortController(), timer=setTimeout(()=>stop.abort(),seconds*1000);
    const start=performance.now();
    const actor=()=>[...stage.querySelectorAll(".woodland-layer")].find(l=>l.dataset.layer===event.actor_instance_id);
    let actions=0;
    while (!stop.signal.aborted) {
      const idle=actor()?.dataset.clip, input=performance.now(); let first=null, hit=null;
      const observer=new MutationObserver(()=>{
        if (first===null && actor()?.dataset.clip && actor().dataset.clip!==idle) first=performance.now()-input;
      });
      observer.observe(stage,{subtree:true,attributes:true,attributeFilter:["data-clip"],childList:true});
      await scene.play(event,()=>{hit=performance.now()-input;feedback.push(hit);},stop.signal,false);
      const elapsed=performance.now()-input; observer.disconnect();
      if (first!==null) { response.push(first); actions++; }
      if (hit!==null) { complete.push(elapsed); ready.push(elapsed); }
    }
    const elapsed=performance.now()-start;
    running=false; clearTimeout(timer); scene.dispose();
    if (failure) throw Error(failure);
    const frame=stats(frames), nominal=frame?.median??16.67;
    const missed=frames.reduce((n,t)=>n+Math.max(0,Math.round(t/nominal)-1),0);
    return {mode,elapsed,seconds:elapsed/1000,actions,startup,frame,missed,
      missed_fraction:missed/(frames.length+missed||1),response:stats(response),completion:stats(complete),nextReady:stats(ready),
      sampleBridge:stats(sample),paint:stats(paint),plan:stats(plans),feedback:stats(feedback),peakJsBytes:peak,wasmBytes:rt.memoryBytes()};
  }
  for (let i=0;i<pairs;i++) for (const mode of i%2?["wasm","legacy"]:["legacy","wasm"]) runs.push(await run(mode,seconds));
  rt.dispose();
  const legacy=runs.filter(r=>r.mode==="legacy"), wasm=runs.filter(r=>r.mode==="wasm");
  return {runs,summary:{legacyFrameP95:stats(legacy.map(r=>r.frame.p95)),
    wasmFrameP95:stats(wasm.map(r=>r.frame.p95)),sampleBridgeP95:stats(wasm.map(r=>r.sampleBridge.p95)),
    paintP95:stats(wasm.map(r=>r.paint.p95))}};
}
