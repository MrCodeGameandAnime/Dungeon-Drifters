import {createScene} from "/woodland/scene.mjs";
import {createPresentationScene,loadPresentation} from "/woodland/presentation_wasm.mjs";

function stats(values) {
  if (!values.length) return null;
  const sorted=[...values].sort((a,b)=>a-b), q=p=>sorted[Math.min(sorted.length-1,Math.ceil(p*sorted.length)-1)];
  return {count:sorted.length,median:q(.5),p95:q(.95),p99:q(.99),max:sorted.at(-1)};
}

// Matched real-time runs alternate order to reduce warm-up and thermal bias.
export async function runBenchmark(test,source) {
  const stage=document.querySelector("#stage"), rt=await loadPresentation(new URL("/proof/",location.href));
  const actors=test.actors, event=source.event, runs=[];
  async function run(mode,seconds) {
    const frames=[],sample=[],paint=[],plans=[],feedback=[];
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
    while (!stop.signal.aborted) {
      const input=performance.now();
      await scene.play(event,()=>feedback.push(performance.now()-input),stop.signal,false);
    }
    const elapsed=performance.now()-start;
    running=false; clearTimeout(timer); scene.dispose();
    if (failure) throw Error(failure);
    const frame=stats(frames), nominal=frame?.median??16.67;
    return {mode,elapsed,startup,frame,missed:frames.reduce((n,t)=>n+Math.max(0,Math.round(t/nominal)-1),0),
      sampleBridge:stats(sample),paint:stats(paint),plan:stats(plans),feedback:stats(feedback),peakJsBytes:peak,wasmBytes:rt.memoryBytes()};
  }
  for (let i=0;i<5;i++) for (const mode of i%2?["wasm","legacy"]:["legacy","wasm"]) runs.push(await run(mode,60));
  rt.dispose();
  const legacy=runs.filter(r=>r.mode==="legacy"), wasm=runs.filter(r=>r.mode==="wasm");
  return {runs,summary:{legacyFrameP95:stats(legacy.map(r=>r.frame.p95)),
    wasmFrameP95:stats(wasm.map(r=>r.frame.p95)),sampleBridgeP95:stats(wasm.map(r=>r.sampleBridge.p95)),
    paintP95:stats(wasm.map(r=>r.paint.p95))}};
}
