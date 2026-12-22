import {artUrl} from "./catalog.mjs";
import {createScene} from "./scene.mjs";
import {createPacketPainter,createPresentationScene,loadPresentation} from "./presentation_wasm.mjs";
import {DeadlineQueue,firstUseNeeds} from "./deadline_schedule.mjs";
import {VerifiedImages} from "./verified_images.mjs";
import {BatchPreparation} from "../resources/batch_preparation.mjs";
import {projectBatch,sameResourceUses} from "./batch_projection.mjs";

const MiB=1024*1024;
const defaultResourceBudget=256*MiB;
const selectionLimit=defaultResourceBudget*.72;
const now=()=>performance.now();
let shared;

import {selectResourceUses as selectPresentationUses} from "../resources/select_resource_uses.mjs";
export {selectResourceUses as selectPresentationUses} from "../resources/select_resource_uses.mjs";

function retainRuntime() {
  if (!shared) {
    const entry={refs:0};
    entry.promise=loadPresentation().then(runtime=>{
      entry.runtime=runtime;
      if (!entry.refs) runtime.dispose();
      return runtime;
    }).catch(error=>{if (shared===entry) shared=null;throw error;});
    shared=entry;
  }
  const entry=shared; entry.refs++;
  let released=false;
  return {promise:entry.promise,release(){
    if (released) return; released=true;
    if (!--entry.refs) {if (shared===entry) shared=null;entry.runtime?.dispose();}
  }};
}

function bounded(promise,signal) {
  return new Promise((resolve,reject)=>{
    let timer;
    const finish=(fn,value)=>{clearTimeout(timer);signal.removeEventListener("abort",abort);fn(value);};
    const abort=()=>finish(reject,Error("Presentation cancelled"));
    if (signal.aborted) return abort();
    signal.addEventListener("abort",abort,{once:true});
    timer=setTimeout(()=>finish(reject,Error("Presentation resource timeout")),5000);
    promise.then(value=>finish(resolve,value),error=>finish(reject,error));
  });
}
function frame(signal) {
  return new Promise(resolve=>{
    if (signal.aborted) return resolve(false);
    const abort=()=>{cancelAnimationFrame(id);resolve(false);};
    const id=requestAnimationFrame(()=>{signal.removeEventListener("abort",abort);resolve(true);});
    signal.addEventListener("abort",abort,{once:true});
  });
}

// Each scene owns its leases and cancellation; the shared evaluator never owns
// images or executes gameplay. The existing scene is the explicit fallback.
export function createDeliveryScene(viewport,actors,sceneId,policy,trace=()=>{},
                                    {resourceBudget=defaultResourceBudget}={}) {
  const ownership=retainRuntime(), lifetime=new AbortController();
  let runtime,painter,queue,pool,base,legacy,operation,idleControl,raf=0,disposed=false,epoch=0,started=0,reconciling=false;
  let roster=actors.map(a=>({...a,alive:a.alive??true})), held=new Map(), pins=new Map(), published=new Map();
  let snapshots=[],snapshotBytes=0;
  let resources=new Map(), clips=new Map(), baseUses, starting, failing, batch, preparation, batchEpoch=0;
  const sceneTrace=trace.resource?.("scene-create",{sceneId,policy});
  let diagnosticPeak=0,diagnosticVisible=new Set(),planSerial=0,lastDecision=null;
  function memorySnapshot() {
    if (!queue) return null;
    const entries=new Set([...queue.entries.values(),...(queue.diagnosticActive??[])]);
    const rows=[];let charged=0;
    for (const e of entries) {
      const r=resources.get(e.key);
      if (!r) continue;
      const resident=["active","ready"].includes(e.state)?e.bytes:0;
      const temporary=e.state==="active"?e.transientBytes:0;
      const pixels=r.size[0]*r.size[1], encoded=r.encodedBytes??0;
      charged+=resident+temporary;
      rows.push({key:e.key,clips:r.clips,request:e.diagnosticId,state:e.state,
        visible:diagnosticVisible.has(e.key),incoming:diagnosticVisible.has(e.key)&&e.state!=="ready",
        outgoing:pins.has(e.key)&&!diagnosticVisible.has(e.key),
        speculative:held.has(e.key)&&!diagnosticVisible.has(e.key)&&!pins.has(e.key),
        reclaimable:e.state==="ready"&&!e.refs.size,retired:queue.entries.get(e.key)!==e,refs:e.refs.size,
        resident,temporary,charged:resident+temporary,encoded:resident?encoded:0,
        decoded:resident?4*pixels:0,upload:resident?4*pixels:0,overhead:resident?65536:0,
        fetchTemporary:temporary?2*encoded+65536:0,decodeTemporary:temporary?4*pixels:0});
    }
    return {budget:queue.budget,bytes:queue.bytes,peak:queue.peak,active:queue.active,
      retainedFrames:snapshotBytes,unmapped:queue.bytes-snapshotBytes-charged,resources:rows};
  }
  const diagnostic=trace.resource ? (type,detail={})=>{
    const id=trace.resource(type,{scene:sceneTrace,...detail});
    if (type==="queue-admitted") diagnostic("admission-memory",{key:detail.key,request:detail.request,memory:memorySnapshot()});
    if (type==="queue-reservation") checkHighWater();
    return id;
  } : null;
  function checkHighWater() {
    if (diagnostic && queue && queue.bytes>diagnosticPeak) {
      diagnosticPeak=queue.bytes;diagnostic("memory-high-water",{memory:memorySnapshot()});
    }
  }
  const input=event=>({scene:sceneId,actors:roster,...(event?{event}:{})});
  const bytesFor=key=>{
    const size=runtime.bundle.clips[key]?.image_size;
    if (!size) throw Error("Unknown presentation resource");
    if (policy==="full" || policy==="original") return size[0]*size[1]*12+65536;
    const encoded=runtime.assets[key]?.encoded_bytes;
    if (!Number.isSafeInteger(encoded) || encoded<1) throw Error("Missing encoded image size");
    // Retain the encoded blob, decoded RGBA and an upload allowance.
    return size[0]*size[1]*8+encoded+65536;
  };
  const transientFor=key=>{
    if (policy==="full" || policy==="original") return 0;
    const [w,h]=runtime.bundle.clips[key].image_size;
    // Decode scratch and temporary fetch/hash copies are charged only while loading.
    return 4*w*h+2*runtime.assets[key].encoded_bytes+65536;
  };
  function release(map) {for (const item of map.values()) item.lease.release();map.clear();}
  function clearPreparation(reason) {
    if (batch?.staged) {
      if (diagnostic) diagnostic("batch-release",{eventId:batch.staged,reason});
      batch.staged=null;
    }
    preparation?.clear();
  }
  function invalidateBatch() {batchEpoch++;clearPreparation("invalidate");batch=null;}
  function releaseSnapshots() {
    for (const release of snapshots) release();
    snapshots=[];snapshotBytes=0;
  }
  function destroyDelivery() {
    invalidateBatch();
    cancelAnimationFrame(raf); operation?.abort(); idleControl?.abort();
    release(held);release(pins);queue?.dispose();pool?.dispose();painter?.dispose();releaseSnapshots();base?.dispose();
    ownership.release();
  }
  async function fallback(error) {
    if (disposed) return;
    if (failing) return failing;
    trace({type:"fallback",reason:String(error),sceneId});
    failing=(async()=>{
      destroyDelivery();
      if (disposed) return;
      viewport.dataset.r4Renderer="legacy";
      legacy=createScene(viewport,actors,sceneId);
      await legacy.start();
      if (!disposed) await legacy.reconcile(roster);
    })();
    return failing;
  }
  function usePlan(plan) {
    const needs=firstUseNeeds(plan,bytesFor,0);
    const byDigest=new Map();
    for (const n of needs) {
      const key=clips.get(n.key);
      if (!key) throw Error("Missing verified presentation resource");
      const old=byDigest.get(key);
      if (!old || n.deadline<old.first) byDigest.set(key,{key,bytes:n.bytes,transientBytes:transientFor(n.key),first:n.deadline});
    }
    return [...byDigest.values()].sort((a,b)=>a.first-b.first || a.key.localeCompare(b.key));
  }
  function select(uses,pictures,origin,elapsed,context) {
    const visible=new Set(pictures.map(p=>clips.get(p.clip)));
    if (diagnostic) diagnosticVisible=visible;
    const budget=queue.budget;
    const {selected,bytes,decision}=selectPresentationUses(uses,visible,
      {policy,budget,softLimit:selectionLimit,origin,elapsed,queue,
        observer:context?.phase==="playback" && context.plan===4 && elapsed<=1300 ? trace.selection : null,context});
    if (diagnostic) {
      const signature=decision?`${decision.key}:${decision.reason}`:null;
      if (signature!==lastDecision && decision) diagnostic("selection-decision",{...decision,memory:memorySnapshot()});
      lastDecision=signature;
    }
    if (bytes>budget) {
      if (trace.enabled) trace({type:"reservation-limit",budget,visibleBytes:bytes,
        previousBytes:[...pins.keys()].reduce((sum,key)=>sum+(visible.has(key)?0:resources.get(key).bytes),0),
        queueBytes:queue.bytes,wasmBytes:runtime.memoryBytes(),
        visible:[...visible].map(key=>({key,bytes:resources.get(key).bytes,size:resources.get(key).size}))});
      throw Error(`Visible presentation exceeds resource budget (${bytes}/${budget} bytes, ${visible.size} pages)`);
    }
    if (bytes>budget) throw Error("Full presentation exceeds diagnostic budget");
    const next=new Map();
    for (const n of selected) {
      const old=held.get(n.key);
      if (old && old.priority===n.priority && old.deadline===n.deadline) next.set(n.key,old);
      else next.set(n.key,{...n,lease:queue.acquire(n)});
    }
    for (const [key,old] of held) if (next.get(key)!==old) old.lease.release();
    held=next;
    return visible;
  }
  function trimPrevious(visible) {
    if (policy==="full" || !pins.size) return;
    let required=snapshotBytes;
    let loading=0,incoming=0;
    for (const key of visible) {
      required+=resources.get(key).bytes;
      if (!queue.hasReady(key)) {
        incoming+=resources.get(key).bytes;
        loading=Math.max(loading,resources.get(key).transientBytes);
      }
    }
    required+=loading;
    for (const key of pins.keys()) if (!visible.has(key)) required+=resources.get(key).bytes;
    if (queue.bytes+incoming+loading>queue.budget) {
      for (const [key,item] of held) if (!visible.has(key)) {item.lease.release();held.delete(key);}
    }
    if (required<=queue.budget) return;
    const previous=[...pins.keys()].filter(key=>!visible.has(key))
      .sort((a,b)=>resources.get(b).bytes-resources.get(a).bytes);
    // A displayed frame can outlive its full sheet. Keep only its cell while
    // the next frame loads, rather than pinning both complete sheets.
    for (const [key,item] of held) if (!visible.has(key)) {item.lease.release();held.delete(key);}
    for (const key of previous) {
      if (required<=queue.budget) break;
      const r=resources.get(key), clips=new Set(r.clips), cost=painter.snapshotBytes(clips);
      if (!cost || cost>=r.bytes) continue;
      const release=queue.reserve(cost);
      if (!release) continue;
      try {painter.snapshot(clips);} catch (error) {release();throw error;}
      snapshots.push(release);snapshotBytes+=cost;
      if (diagnostic) checkHighWater();
      pins.get(key).lease.release();pins.delete(key);
      const evicted=queue.evict(key);
      if (evicted) required+=cost-r.bytes;
      trace({type:"frame-snapshot",bytes:cost,released:evicted?r.bytes:0,queueBytes:queue.bytes});
    }
  }
  async function present(plan,uses,sceneTime,beatTime,origin,signal,context=null,firstUses=null) {
    const sampleStart=now(), pictures=plan.sample(sceneTime,beatTime);
    trace({type:"wasm-sample",start:sampleStart,end:now()});
    const visible=select(uses,pictures,origin,beatTime,context);
    const required=policy==="full" ? [...held.keys()] : [...visible];
    trimPrevious(visible);
    if (diagnostic && firstUses) for (const key of visible) if (!firstUses.has(key)) {
      firstUses.add(key);
      const first=uses.find(n=>n.key===key)?.first??beatTime;
      diagnostic("first-use",{context,key,first,deadline:origin+first,ready:queue.hasReady(key)});
    }
    const waitStart=now(), missing=required.some(key=>!queue.hasReady(key));
    let holdId;
    if (diagnostic && missing) {
      const missingKeys=required.filter(key=>!queue.hasReady(key));
      holdId=diagnostic("hold-start",{context,start:waitStart,missing:missingKeys,
        deadlines:missingKeys.map(key=>({key,deadline:origin+(uses.find(n=>n.key===key)?.first??beatTime)})),
        memory:memorySnapshot()});
    }
    let all;
    try {all=await bounded(Promise.all(required.map(async key=>[key,await held.get(key).lease.ready])),signal);}
    catch (error) {
      if (diagnostic && missing) diagnostic("hold-error",{holdId,context,start:waitStart,error:String(error),memory:memorySnapshot()});
      if (trace.enabled && !signal.aborted) trace({type:"queue-stall",budget:queue.budget,
        queueBytes:queue.bytes,active:queue.active,wasmBytes:runtime.memoryBytes(),
        missing:required.filter(key=>!queue.hasReady(key)).map(key=>({key,
          bytes:resources.get(key).bytes,size:resources.get(key).size})),
        entries:[...queue.entries.values()].map(e=>({key:e.key,bytes:e.bytes,state:e.state,refs:e.refs.size}))});
      throw Error(`${error}; required=${required.length}, pinned=${pins.size}, reserved=${queue.bytes}, `+
        `budget=${queue.budget}, active=${queue.active}, missing=${required.filter(key=>!queue.hasReady(key)).length}`);
    }
    const values=all.filter(([key])=>visible.has(key));
    if (signal.aborted || disposed) return null;
    const nextPins=new Map();
    for (const [key,value] of values) {
      const r=resources.get(key);
      nextPins.set(key,{lease:queue.acquire({key,bytes:r.bytes,transientBytes:r.transientBytes,priority:0,deadline:now()})});
      for (const clip of r.clips) {
        if (published.get(clip)!==value.image) {painter.publish(clip,value.image);published.set(clip,value.image);}
      }
    }
    const paintStart=now(); painter.paint(pictures);
    trace({type:"dom-pose",start:paintStart,end:now(),bytes:queue.bytes,peak:queue.peak});
    releaseSnapshots();
    release(pins);pins=nextPins;
    const blocked=missing ? now()-waitStart : 0;
    if (missing) {
      const end=now();trace({type:"resource-hold",start:waitStart,end});
      if (diagnostic) diagnostic("hold-end",{holdId,context,start:waitStart,end,memory:memorySnapshot()});
    }
    return {blocked};
  }
  function idle() {
    cancelAnimationFrame(raf);idleControl?.abort();
    if (disposed || legacy || operation || reconciling) return;
    idleControl=new AbortController();const signal=idleControl.signal;
    const token=epoch;
    const draw=async()=>{
      if (disposed || legacy || operation || token!==epoch) return;
      try {
        const t=Math.max(0,now()-started);
        if (!await present(base,baseUses,t,0,started,signal,{phase:"idle"})) return;
        if (!disposed && !operation && token===epoch) raf=requestAnimationFrame(draw);
      } catch (error) {if (!disposed && token===epoch) await fallback(error);}
    };
    raf=requestAnimationFrame(draw);
  }
  function resetBase() {
    base?.dispose();base=runtime.createPlan(input());baseUses=usePlan(base);
  }
  async function start() {
    if (starting) return starting;
    starting=(async()=>{
      try {
        trace({type:"mount",sceneId,policy,resourceBudget:policy==="full"?768*MiB:resourceBudget,selectionLimit});
        runtime=await ownership.promise;
        if (disposed) return;
        if (trace.enabled) trace({type:"runtime-memory",wasmBytes:runtime.memoryBytes()});
        for (const [clip,asset] of Object.entries(runtime.assets)) {
          const spec=runtime.bundle.clips[clip], key=asset.sha256;
          if (!spec || !/^[a-f0-9]{64}$/.test(key)) throw Error("Invalid resource identity");
          let r=resources.get(key);
          if (!r) {r={key,bytes:bytesFor(clip),transientBytes:transientFor(clip),encodedBytes:asset.encoded_bytes,
            size:spec.image_size,url:artUrl(asset.path),clips:[]};resources.set(key,r);}
          if (r.bytes!==bytesFor(clip)) throw Error("Conflicting resource dimensions");
          r.clips.push(clip);clips.set(clip,key);
        }
        if (policy==="original") {
          legacy=createPresentationScene(viewport,actors,sceneId,Promise.resolve(runtime),d=>{
            if (d.type==="fallback") viewport.dataset.r4Renderer="legacy";
            trace(d.type==="ready" ? {...d,type:"scene-ready",sceneId,policy} : d);
          },!!trace.enabled);
          viewport.dataset.r4Renderer=policy;
          await legacy.start();return;
        }
        pool=new VerifiedImages({trace,diagnostic});
        queue=new DeadlineQueue({budget:policy==="full"?768*MiB:resourceBudget,diagnostic,
          load:async (key,signal)=>{
            const r=resources.get(key), start=now(), lease=pool.acquire(key,r.url,r.size,policy==="full"?undefined:r.encodedBytes);
            const abort=()=>lease.release();signal.addEventListener("abort",abort,{once:true});
            if (signal.aborted) abort();
            try {const image=await lease.ready;trace({type:"load",start,end:now()});return {image,lease};}
            catch (error) {lease.release();throw error;}
            finally {signal.removeEventListener("abort",abort);}
          },release:(key,value)=>{
            for (const clip of resources.get(key).clips) if (published.get(clip)===value.image) {
              published.delete(clip);painter.release([clip]);
            }
            value.lease.release();
          }});
        preparation=new BatchPreparation(queue);
        painter=createPacketPainter(viewport,runtime);
        resetBase();started=now();
        if (!await present(base,baseUses,0,0,started,lifetime.signal,{phase:"startup"})) return;
        viewport.dataset.r4Renderer=policy;
        trace({type:"scene-ready",sceneId,policy,memory:runtime.memoryBytes()});
        idle();
      } catch (error) {if (!disposed) await fallback(error);}
    })();
    return starting;
  }
  async function prepareBatch(events) {
    invalidateBatch();
    const version=batchEpoch;
    if (diagnostic) diagnostic("batch-available",{count:Array.isArray(events)?events.length:0});
    await start();
    if (disposed || legacy || version!==batchEpoch || policy!=="deadline" || !queue || !runtime) return;
    const rows=projectBatch(events,event=>runtime.createPlan(input(event)),usePlan);
    if (rows) batch={rows,index:0};
    if (diagnostic) diagnostic("batch-projected",{accepted:!!rows,rows:rows?.map(row=>({
      eventId:row.event.event_id??null,uses:row.uses.map(n=>({key:n.key,first:n.first}))
    }))??[]});
  }
  async function play(event,feedback,signal,reduced) {
    await start();
    if (disposed || signal.aborted) return;
    if (legacy) {
      trace({type:"dispatch",sceneId,policy});
      await legacy.play(event,()=>{trace({type:"cue",sceneId});feedback();},signal,reduced);
      trace({type:"complete",sceneId});return;
    }
    cancelAnimationFrame(raf);idleControl?.abort();operation?.abort();
    const op=new AbortController(), token=++epoch;
    operation=op;
    const abort=()=>op.abort(); signal.addEventListener("abort",abort,{once:true});
    const currentBatch=batch;
    let plan, delivered=0, terminal=["victory","defeat"].includes(event.event_type);
    const planId=diagnostic?++planSerial:0;
    const firstUses=diagnostic?new Set():null;
    let origin=now(), pausedAt=null, pauseTime=0;
    const visibility=()=>{
      if (document.hidden && pausedAt===null) pausedAt=now();
      else if (!document.hidden && pausedAt!==null) {pauseTime+=now()-pausedAt;pausedAt=null;}
    };
    document.addEventListener("visibilitychange",visibility);visibility();
    trace({type:"dispatch",sceneId,policy});
    try {
      const before=now();plan=runtime.createPlan(input(event));
      const uses=usePlan(plan);trace({type:"wasm-plan",start:before,end:now()});
      const row=batch?.rows[batch.index];
      if (batch && (!row || row.event!==event || !sameResourceUses(row.uses,uses))) invalidateBatch();
      if (!await present(plan,uses,0,0,origin,op.signal,{phase:"opening",plan:planId})) return;
      if (disposed || op.signal.aborted || token!==epoch) return;
      if (batch) {
        clearPreparation("advance");
        batch.index++;
        // The next event has no playback origin yet. Only its opening resources
        // are eligible for bounded, low-priority preparation.
        const next=batch.rows[batch.index];
        if (next) {
          const opening=next.uses.filter(n=>n.first===0);
          const accepted=preparation.stage(opening,{softLimit:selectionLimit});
          if (accepted) batch.staged=next.event.event_id??"unknown";
          if (diagnostic) diagnostic("batch-stage",{eventId:next.event.event_id??null,accepted,
            origin:null,keys:opening.map(n=>n.key)});
        }
      }
      trace({type:"first-pose",sceneId});
      origin=now();pauseTime=0;pausedAt=document.hidden?origin:null;
      if (diagnostic) {
        diagnostic("playback-start",{plan:planId,origin,eventType:event.event_type,eventId:event.event_id??null});
        for (const n of uses) diagnostic("plan-resource",{plan:planId,key:n.key,clips:resources.get(n.key).clips,
          firstMs:n.first,deadline:origin+n.first});
      }
      if (reduced) {
        plan.advance(plan.duration,true);feedback();delivered++;trace({type:"cue",sceneId});
        await bounded(new Promise(resolve=>setTimeout(resolve,55)),op.signal);
      } else {
        while (!op.signal.aborted && token===epoch) {
          if (!await frame(op.signal)) return;
          const t=Math.min(plan.duration,Math.max(0,Math.floor(now()-origin-pauseTime)));
          const shown=await present(plan,uses,t,t,origin+pauseTime,op.signal,{phase:"playback",plan:planId},firstUses);
          if (!shown) return;
          // Suspend only actual resource waits, not ordinary paint or long tasks.
          pauseTime+=shown.blocked;
          for (const cue of plan.advance(t)) {feedback();delivered++;trace({type:"cue",id:cue.id,time:cue.time});}
          if (t===plan.duration) break;
        }
      }
      trace({type:"complete",sceneId});
      if (terminal && !reduced && !op.signal.aborted) {
        // Keep the terminal DOM frame until the session reconciles or clears it.
      }
    } catch (error) {
      if (!op.signal.aborted && !disposed && token===epoch) {
        await fallback(error);
        if (!disposed && !signal.aborted && legacy) {
          if (!delivered) await legacy.play(event,feedback,signal,reduced);
        }
      }
    } finally {
      if (currentBatch && batch===currentBatch && (op.signal.aborted || signal.aborted || disposed ||
          token!==epoch || batch?.index===batch?.rows.length)) invalidateBatch();
      plan?.dispose();signal.removeEventListener("abort",abort);document.removeEventListener("visibilitychange",visibility);
      if (operation===op) {operation=null;if (!disposed && !legacy && (!terminal || op.signal.aborted || token!==epoch)) idle();}
    }
  }
  return {start,play,prepareBatch,cancelBatch:invalidateBatch,
    clear() {
      invalidateBatch();epoch++;operation?.abort();
      if (legacy) legacy.clear();else if (!disposed && base && !operation) idle();
    },
    async reconcile(current) {
      invalidateBatch();
      const alive=new Map(current.map(a=>[a.instance_id,a.alive]));
      roster=roster.map(a=>({...a,alive:alive.get(a.instance_id)??a.alive}));
      await start();
      if (legacy) return legacy.reconcile(current);
      if (disposed) return;
      reconciling=true;epoch++;operation?.abort();idleControl?.abort();cancelAnimationFrame(raf);resetBase();started=now();
      try {if (await present(base,baseUses,0,0,started,lifetime.signal,{phase:"reconcile"})) idle();}
      catch (error) {if (!disposed) await fallback(error);}
      finally {reconciling=false;if (!disposed && !legacy) idle();}
    },
    dispose() {
      if (disposed) return;
      disposed=true;epoch++;lifetime.abort();
      delete viewport.dataset.r4Renderer;
      if (legacy) {legacy.dispose();ownership.release();} else destroyDelivery();
    },
  };
}
