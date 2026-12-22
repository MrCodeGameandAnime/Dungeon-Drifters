import {createScene} from "./scene.mjs";

const params=new URLSearchParams(globalThis.window?.location?.search??"");
const policy=params.get("r4");
const batchEnabled=params.get("r4batch")==="1";
const noop=()=>{};

// Store primitive snapshots only. No queue entries, leases or images are retained.
export function createSelectionTrace() {
  const limits={invocations:192,candidates:16384,queueRows:16384,perInvocation:512,prioritiesPerEntry:8};
  const invocations=[];
  let candidates=0,queueRows=0,omittedInvocations=0,omittedCandidates=0;
  return {
    begin(context,uses,visible,queue,initialBytes) {
      const count=uses.length,entries=queue.entries?.size??0;
      if (invocations.length>=limits.invocations || count>limits.perInvocation ||
          entries>limits.perInvocation || candidates+count>limits.candidates ||
          queueRows+entries>limits.queueRows) {
        omittedInvocations++;omittedCandidates+=count;return null;
      }
      const started=performance.now();
      const row={id:invocations.length,started,...context,initialBytes,closed:!!queue.closed,
        charged:queue.bytes??null,order:uses.map(n=>n.key),visible:[...visible],
        queue:[...(queue.entries?.values()??[])].map(e=>{
          const priorities=[];
          for (const r of e.refs.values()) {
            if (priorities.length===limits.prioritiesPerEntry) break;
            priorities.push({priority:r.priority,deadline:Number.isFinite(r.deadline)?r.deadline:null});
          }
          return {key:e.key,state:e.state,bytes:e.bytes,temporary:e.transientBytes,refs:e.refs.size,priorities};
        }),
        decisions:[]};
      candidates+=count;queueRows+=entries;invocations.push(row);return row;
    },
    candidate(row,value) {row.decisions.push(value);},
    end(row,bytes) {row.selectedBytes=bytes;row.end=performance.now();},
    snapshot() {return {limits,candidates,queueRows,omittedInvocations,omittedCandidates,invocations};},
  };
}

// The trace is opt-in and bounded; its timestamps are browser software proxies.
function traceClock() {
  if (params.get("r4trace")!=="1") return noop;
  const ring=[], counts={}, limit=16384; let cursor=0, dropped=0;
  const record=event=>{
    const row={at:performance.now(),visibility:document.visibilityState,...event};
    counts[row.type]=(counts[row.type]??0)+1;
    if (ring.length<limit) ring.push(row);
    else {ring[cursor]=row;cursor=(cursor+1)%limit;dropped++;}
  };
  record.enabled=true;
  window.__ddR4Trace={snapshot:()=>({dropped,counts:{...counts},
    events:dropped ? [...ring.slice(cursor),...ring.slice(0,cursor)] : [...ring]})};
  if (params.get("r4resources")==="1") {
    const resources=[],limit=250000;let omitted=0;
    record.resource=(type,data={})=>{
      const id=resources.length;
      if (id<limit) resources.push({id,type,at:performance.now(),...data}); else omitted++;
      return id;
    };
    window.__ddR4ResourceTrace={snapshot:()=>({omitted,events:[...resources]})};
    if (params.get("r4select")==="1") {
      record.selection=createSelectionTrace();
      window.__ddR4SelectionTrace={snapshot:()=>record.selection.snapshot()};
    }
  }
  const frame=time=>{record({type:"raf",time});requestAnimationFrame(frame);};
  requestAnimationFrame(frame);
  for (const type of ["pointerdown","keydown","visibilitychange"])
    document.addEventListener(type,()=>record({type}),{capture:true,passive:true});
  if (globalThis.PerformanceObserver?.supportedEntryTypes?.includes("longtask")) {
    const observer=new PerformanceObserver(list=>{
      for (const e of list.getEntries()) {
        record({type:"longtask",start:e.startTime,duration:e.duration});
        record.resource?.("main-longtask",{start:e.startTime,duration:e.duration});
      }
    });
    observer.observe({type:"longtask",buffered:true});
  }
  return record;
}
const trace=traceClock();

// Default and explicit original gameplay continue to use the established renderer.
export function createClientScene(viewport,actors,sceneId) {
  if (!["full","visible","deadline","original"].includes(policy)) {
    trace({type:"legacy-mount",sceneId});
    const scene=createScene(viewport,actors,sceneId);
    if (params.get("r4trace")!=="1") return scene;
    return {...scene,
      async start() {await scene.start();trace({type:"scene-ready",sceneId,policy:"legacy"});},
      async play(event,feedback,signal,reduced) {
        trace({type:"dispatch",sceneId,policy:"legacy"});
        await scene.play(event,()=>{trace({type:"cue",sceneId});feedback();},signal,reduced);
        trace({type:"complete",sceneId});
      },
    };
  }
  let scene, disposed=false, starting;
  async function start() {
    if (!starting) starting=(async()=>{
      try {
        const {createDeliveryScene}=await import("./presentation_delivery.mjs");
        if (disposed) return;
        scene=createDeliveryScene(viewport,actors,sceneId,policy,trace);
        await scene.start();
      } catch (error) {
        if (disposed) return;
        scene?.dispose();trace({type:"fallback",reason:String(error),sceneId});
        scene=createScene(viewport,actors,sceneId);await scene.start();
      }
    })();
    return starting;
  }
  return {start,
    async prepareBatch(events) {
      if (!batchEnabled || policy!=="deadline") return;
      await start();if (!disposed) await scene?.prepareBatch?.(events);
    },
    cancelBatch() {scene?.cancelBatch?.();},
    async play(...args) {await start(); if (!disposed) return scene?.play(...args);},
    async reconcile(...args) {await start(); if (!disposed) return scene?.reconcile(...args);},
    clear() {scene?.clear();},
    dispose() {if (!disposed) {disposed=true;scene?.dispose();}},
  };
}
