// Reconstruct the captured queue ledger without opening a browser.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile,writeFile} from "node:fs/promises";
import {fileURLToPath} from "node:url";
import path from "node:path";
import {gunzipSync} from "node:zlib";

const [tracePath,out]=process.argv.slice(2);
if (!tracePath) throw Error("Usage: r4_lifetime_audit <trace.gz> [audit.json]");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const raw=await readFile(tracePath),trace=JSON.parse(gunzipSync(raw));
const sha256=data=>createHash("sha256").update(data).digest("hex");
const evidenceDir=path.dirname(path.resolve(tracePath));
const summary=JSON.parse(await readFile(path.join(evidenceDir,"residency-budget-512-summary.json"),"utf8"));
assert.equal(sha256(raw),summary.traceHashes.candidate);
assert.equal(sha256(await readFile(path.join(evidenceDir,"residency-counterfactual-trace.json.gz"))),summary.traceHashes.old);
const sourceVerification={};
for (const [file,expected] of Object.entries(trace.source)) {
  const actual=sha256(await readFile(path.join(root,file)));
  assert.equal(actual,expected,`Captured source differs: ${file}`);sourceVerification[file]=actual;
}
const catalog=JSON.parse(await readFile(path.join(root,"web/play/woodland/catalog.json"),"utf8"));
const events=trace.resources.events,presentation=trace.presentation.events;
const readyTime=trace.memorySamples.find(s=>s.label==="ready").page.at;
const readyBytes=trace.memorySamples.find(s=>s.label==="ready").page.queues.reduce((n,q)=>n+q.bytes,0);
const budget=536870912;
assert.equal(trace.resources.omitted,0);assert.equal(trace.presentation.dropped,0);
const round=n=>n==null?null:Math.round(n*10)/10;
const ms=n=>n==null?null:round(n-trace.input);
const sum=(rows,key)=>rows.reduce((n,r)=>n+(r[key]??0),0);
const identity=(scene,request)=>`${scene}:${request}`;
const keyIdentity=(scene,key)=>`${scene}:${key}`;
const metadata=new Map();
function meta(key,clips=[]) {
  if (!metadata.has(key)) metadata.set(key,{clips:new Set()});
  const m=metadata.get(key);for (const clip of clips??[]) m.clips.add(clip);return m;
}
for (const e of events) {
  if (e.type==="plan-resource") meta(e.key,e.clips);
  for (const r of e.memory?.resources??[]) meta(r.key,r.clips);
  if (e.type==="image-request") Object.assign(meta(e.key),{size:e.size,encoded:e.encodedBytes,
    sourcePath:decodeURIComponent(new URL(e.url).pathname).replace(/^\/assets\/woodland\//,"")});
}
function describe(key) {
  const m=metadata.get(key),clips=[...(m?.clips??[])],paths=clips.map(c=>catalog.clips[c]?.path??null);
  const source=m?.sourcePath??paths[0]??"";
  const category=/\/vfx\/|\/effects\/|\/dust\//i.test(source)?"effect":/^(environments|Hub)\//i.test(source)?"environment":
    /\/props\//i.test(source)?"prop":/^sprites\//i.test(source)?"actor animation":"interface/other";
  const pixels=m?.size?m.size[0]*m.size[1]:null,encoded=m?.encoded??null;
  return {clips,paths:paths.map(p=>p??source).filter(Boolean),category,size:m?.size??null,encoded,decoded:pixels==null?null:4*pixels,
    upload:pixels==null?null:4*pixels,overhead:pixels==null?null:65536};
}

// A reservation total is checked at every ledger-changing event, not inferred
// from browser process memory or from the number of image handles.
const entries=new Map(),current=new Map(),ledgers=new Map(),evictions=[],holds=[],mismatches=[];
const ledger=scene=>ledgers.get(scene)??0;
function change(e,delta) {
  const total=ledger(e.scene)+delta;ledgers.set(e.scene,total);
  if (e.total!==total || total<0) mismatches.push({id:e.id,expected:e.total,actual:total});
}
let readySnapshot;
function captureReady() {
  return [...entries.values()].filter(r=>r.state==="ready" && r.charge>0).map(r=>({
    id:r.id,refs:[...r.refs.values()].map(x=>({...x})),charge:r.charge,lastUnleased:r.lastUnleased}));
}
for (const e of events) {
  if (!readySnapshot && e.at>readyTime) readySnapshot=captureReady();
  const id=identity(e.scene,e.request),ki=keyIdentity(e.scene,e.key);
  let r=entries.get(id);
  if (e.type==="queue-request") {
    r={id,scene:e.scene,key:e.key,request:e.request,created:e.at,bytes:e.bytes,tmp:e.transientBytes,
      state:"queued",charge:0,refs:new Map(),observations:[],bridges:[],leaseStarts:[],leasePeriods:[],waits:[],lastTouch:e.id};
    entries.set(id,r);current.set(ki,r);
  }
  if (e.type==="first-use") {
    const active=current.get(ki);
    if (active) active.observations.push({type:"first-use",at:e.at,plan:e.context?.plan,ready:e.ready});
  }
  for (const s of e.memory?.resources??[]) {
    const active=entries.get(identity(e.scene,s.request));
    if (active && s.visible && s.state==="ready")
      active.observations.push({type:"visible-sample",at:e.at,ready:true});
  }
  if (!r) {
    if (e.type==="frame-reservation") change(e,e.bytes);
    if (e.type==="frame-reservation-release") change(e,-e.bytes);
    if (e.type==="hold-start") holds.push(e);
    continue;
  }
  switch (e.type) {
    case "queue-lease-acquire":
      if (!r.refs.size) {
        r.leaseStarts.push({at:e.at,priority:e.priority});
        r.leasePeriods.push({start:e.at,end:null});
      }
      if (!r.refs.size && r.lastUnleased!=null && e.state==="ready" && e.priority===0)
        r.bridges.push({released:r.lastUnleased,acquired:e.at});
      r.refs.set(e.lease,{priority:e.priority,deadline:e.deadline});r.lastTouch=e.id;break;
    case "queue-lease-release":
      r.refs.delete(e.lease);
      if (!r.refs.size) {r.lastUnleased=e.at;r.leasePeriods.at(-1).end=e.at;}
      r.lastTouch=e.id;break;
    case "queue-admitted": r.admitted=e.at;break;
    case "queue-reservation":
      r.state="active";r.charge=e.resident+e.temporary;change(e,r.charge);break;
    case "queue-temporary-release": r.charge-=e.bytes;change(e,-e.bytes);break;
    case "queue-load-settled":
      r.state=e.cancelled?"closed":"ready";r.wasReady=!e.cancelled;r.settled=e.at;r.lastTouch=e.id;break;
    case "queue-load-failed": r.charge-=e.released;r.state="closed";change(e,-e.released);break;
    case "queue-drop":
      r.dropped=e.at;if (e.state!=="active") r.state="closed";
      if (current.get(ki)===r) current.delete(ki);break;
    case "queue-reservation-release": r.charge-=e.bytes;r.state="closed";change(e,-e.bytes);break;
    case "queue-wait": r.waits.push({at:e.at,reason:e.reason});break;
    case "queue-wait-end": {
      const wait=r.waits.at(-1);
      if (wait && wait.end==null) wait.end=e.at;
      break;
    }
    case "queue-eviction-request": {
      const alternatives=[...entries.values()].filter(x=>x.scene===e.scene && x!==r &&
        x.state==="ready" && !x.refs.size && x.charge>0);
      evictions.push({event:e,entry:r,charged:ledger(e.scene),refs:r.refs.size,
        eligible:r.state==="ready" && !r.refs.size,oldestEligible:alternatives.every(x=>x.lastTouch>=r.lastTouch),
        otherReclaimable:sum(alternatives,"charge"),alternatives});break;
    }
  }
}
readySnapshot??=captureReady();
assert.deepEqual(mismatches,[],"Recorded ledger totals must reconcile");
assert.equal(sum(readySnapshot,"charge"),readyBytes,"Ready inventory must reconcile with sampled queue total");
assert.equal(readySnapshot.length,18);
assert.ok(evictions.every(e=>e.eligible),"Evictions must be unleased and ready");

const starts=events.filter(e=>e.type==="playback-start"),wasm=presentation.filter(e=>e.type==="wasm-plan");
const completions=presentation.filter(e=>e.type==="complete");
assert.equal(starts.length,wasm.length);
const plans=starts.map((s,i)=>{
  const complete=completions.find(e=>e.at>=s.at);
  assert.ok(wasm[i].end<=s.at && complete);
  return {id:s.plan,scene:s.scene,event:s.eventType,known:wasm[i].end,start:s.at,end:complete.at,
    resources:events.filter(e=>e.type==="plan-resource" && e.scene===s.scene && e.plan===s.plan)};
});
function imageStages(r) {
  if (r.stages) return r.stages;
  const img=events.find(e=>e.type==="image-request" && e.scene===r.scene && e.key===r.key &&
    r.admitted!=null && e.at>=r.admitted && (r.settled==null || e.at<=r.settled));
  if (!img) return {};
  const rows=events.filter(e=>e.scene===r.scene && e.image===img.image && e.key===r.key);
  const time=type=>rows.find(e=>e.type===type)?.at;
  const duration=(a,b)=>time(a)==null || time(b)==null?null:round(time(b)-time(a));
  r.stages={image:img.at,ready:time("image-ready"),fetch:duration("image-fetch-start","image-fetch-end"),
    verify:duration("image-verify-start","image-verify-end"),decode:duration("image-decode-start","image-decode-end")};
  return r.stages;
}
function lifetime(r,until=Infinity) {
  const obs=r.observations.filter(o=>o.at<=until),used=obs.filter(o=>o.ready);
  const stages=imageStages(r);
  return {scene:r.scene,request:r.request,key:r.key,...describe(r.key),createdMs:ms(r.created),admittedMs:ms(r.admitted),
    readyMs:ms(stages.ready),droppedMs:ms(r.dropped),baseBytes:r.bytes,temporaryBytes:r.tmp,
    imageRequestedMs:ms(stages.image),
    preparationMs:stages.ready==null?null:round(stages.ready-r.created),
    processingMs:stages.ready==null?null:round(stages.ready-r.admitted),
    fetchMs:stages.fetch??null,verifyMs:stages.verify??null,decodeMs:stages.decode??null,
    firstObservedUseMs:ms(used[0]?.at),lastObservedUseMs:ms(used.at(-1)?.at),
    attemptedUseCount:obs.filter(o=>o.type==="first-use").length,
    observedUseEvidenceCount:used.length,observedReadyPlans:[...new Set(used.map(o=>o.plan).filter(p=>p!=null))],
    planEvidence:plans.filter(p=>p.known<=Math.min(until,r.dropped??Infinity) && p.end>=r.created && p.scene===r.scene)
      .flatMap(p=>p.resources.filter(n=>n.key===r.key).map(n=>({plan:p.id,availableMs:ms(p.known),
        firstMs:n.firstMs,deadlineMs:ms(n.deadline)}))),
    selectionDecisions:events.filter(e=>e.type==="selection-decision" && e.scene===r.scene &&
      e.key===r.key && e.at<=Math.min(until,r.dropped??Infinity)).map(e=>({atMs:ms(e.at),leadMs:e.leadMs,reason:e.reason,
        selectedBytes:e.selectedBytes,candidateBytes:e.candidateBytes,room:e.room})),
    leasePeriods:r.leasePeriods.filter(p=>p.start<=until).map(p=>({acquiredMs:ms(p.start),
      releasedMs:p.end!=null && p.end<=until?ms(p.end):null})),
    laterRecordedRequests:[...entries.values()].filter(x=>x.scene===r.scene && x.key===r.key && x.created>r.created)
      .map(x=>({request:x.request,createdMs:ms(x.created),ready:x.wasReady??false})),
    bridges:r.bridges.filter(b=>b.acquired<=until)
      .map(b=>({releaseMs:ms(b.released),reacquireMs:ms(b.acquired),gapMs:round(b.acquired-b.released)})),
    waits:r.waits.filter(w=>w.at<=until).map(w=>({atMs:ms(w.at),endMs:ms(w.end),
      durationMs:w.end==null?null:round(w.end-w.at),reason:w.reason}))};
}
const inventory=readySnapshot.map(s=>{
  const r=entries.get(s.id),life=lifetime(r,readyTime),refs=s.refs;
  const imminent=refs.some(x=>x.priority===1 && x.deadline>=readyTime && x.deadline<=readyTime+750);
  const classification=refs.some(x=>x.priority===0)?"required":imminent?"imminent":
    refs.length?"speculative":life.bridges.length || life.observedReadyPlans.length>1?"reuse valuable":"unclassified";
  assert.equal(life.encoded+life.decoded+life.upload+life.overhead,life.baseBytes);
  return {...life,classification,leaseCount:refs.length,leases:refs.map(x=>({priority:x.priority,
    deadlineMs:ms(x.deadline)})),evictable:!refs.length,lastUnleasedMs:ms(s.lastUnleased),
    observedReloadCostMs:life.processingMs};
});
const evictionRows=evictions.map(({event:e,entry:r,charged,refs,eligible,oldestEligible,otherReclaimable,alternatives})=>{
  const trigger=events.find(x=>x.id>e.id && x.scene===e.scene && x.type==="queue-reservation");
  const matched=trigger && trigger.resident+trigger.temporary===e.needed && trigger.at-e.at<20?trigger:null;
  const later=[...entries.values()].filter(x=>x.scene===e.scene && x.key===e.key && x.created>e.at);
  const next=later.find(x=>x.wasReady),firstRequest=later[0];
  const known=plans.filter(p=>p.scene===e.scene && p.known<=e.at && p.end>=e.at);
  const future=known.flatMap(p=>p.resources.filter(x=>x.key===e.key && x.deadline>e.at)
    .map(x=>({plan:p.id,deadlineMs:ms(x.deadline),leadMs:round(x.deadline-e.at)})));
  const reload=next?lifetime(next):null;
  // This is a frozen-trace, local swap only: the alternative stays unleased
  // and resident until the reloaded sheet is next observed. It is not a
  // prediction the live scheduler could have made at eviction time.
  const targetUse=next?.observations.find(o=>o.ready && o.at>=next.created)?.at??null;
  const hindsightAlternatives=targetUse!=null?alternatives.filter(x=>
    (x.dropped==null || x.dropped>targetUse) && !x.leaseStarts.some(l=>l.at>e.at && l.at<=targetUse)):[];
  const hindsightSwaps=hindsightAlternatives.filter(x=>x.bytes>=r.bytes)
    .map(x=>({key:x.key,clips:describe(x.key).clips,bytes:x.bytes}));
  // Compare one eviction at a time. A replacement set must free at least as
  // much as the original victim and stay unleased on the recorded timeline.
  assert.ok(hindsightAlternatives.length<16);
  let swap=null;
  for (let mask=1;mask<2**hindsightAlternatives.length;mask++) {
    const items=hindsightAlternatives.filter((_,i)=>mask & (1<<i));
    const bytes=sum(items,"bytes");
    if (bytes>=r.bytes && (!swap || items.length<swap.items.length ||
        (items.length===swap.items.length && bytes<swap.bytes))) swap={items,bytes};
  }
  const frozenTraceSwap=swap?{bytes:swap.bytes,items:swap.items.map(x=>({key:x.key,
    clips:describe(x.key).clips,bytes:x.bytes,originalDropMs:ms(x.dropped)}))}:null;
  const affected=next?events.filter(h=>h.type==="hold-start" && h.scene===e.scene && h.missing.includes(e.key) &&
    h.start>=next.created && h.start<=(next.settled??-Infinity)):[];
  const waits=affected.map(h=>{
    const end=events.find(x=>x.type==="hold-end" && x.holdId===h.id);
    return {phase:h.context?.phase,plan:h.context?.plan,startMs:ms(h.start),durationMs:round(end.end-h.start)};
  });
  return {scene:e.scene,key:e.key,...describe(e.key),atMs:ms(e.at),reason:e.reason,eligible,refs,oldestEligible,
    chargedBefore:charged,needed:e.needed,shortfall:Math.max(0,charged+(e.needed??0)-budget),
    otherReclaimable,alternativeAtThatInstant:otherReclaimable>=Math.max(0,charged+(e.needed??0)-budget),
    admissionThatNeededRoom:matched?{key:matched.key,clips:describe(matched.key).clips,atMs:ms(matched.at)}:null,
    knownPlan:known.map(p=>p.id),knownFutureFirstUses:future,hindsightSwaps,frozenTraceSwap,
    hindsightAlternativeBytes:sum(hindsightAlternatives,"bytes"),
    alternativesAtEviction:alternatives.map(x=>({key:x.key,clips:describe(x.key).clips,bytes:x.bytes,
      nextLeaseMs:ms(x.leaseStarts.find(l=>l.at>e.at)?.at),dropMs:ms(x.dropped)})),
    reloadUseMs:ms(targetUse),
    prior:lifetime(r,e.at),reload,firstReRequestMs:ms(firstRequest?.created),
    gapToReloadMs:next?round(next.created-e.at):null,waits};
});
const holdRows=holds.map(h=>{
  const end=events.find(e=>e.type==="hold-end" && e.holdId===h.id),plan=plans.find(p=>p.id===h.context?.plan);
  return {phase:h.context?.phase,plan:h.context?.plan??null,afterInput:h.start>=trace.input,
    startMs:ms(h.start),endMs:ms(end?.end),durationMs:end?round(end.end-h.start):null,
    planKnownMs:ms(plan?.known),priorPlanEndMs:ms(plan?plans.find(p=>p.id===plan.id-1)?.end:null),
    missing:h.missing.map(key=>{
      const r=[...entries.values()].filter(x=>x.scene===h.scene && x.key===key && x.created<=h.start).at(-1);
      const prior=evictionRows.filter(e=>e.scene===h.scene && e.key===key && e.atMs<=ms(h.start)).at(-1);
      return {key,...describe(key),request:r?lifetime(r,h.start):null,priorEvictionMs:prior?.atMs??null};
    })};
});
const components={encoded:sum(inventory,"encoded"),decoded:sum(inventory,"decoded"),
  upload:sum(inventory,"upload"),overhead:sum(inventory,"overhead")};
assert.equal(Object.values(components).reduce((a,b)=>a+b,0),readyBytes);
const allLifetimes=[...entries.values()].map(r=>lifetime(r));
const report={schema:1,traceSha256:sha256(raw),sourceVerification,baseline:trace.baseline,
  readyMs:ms(readyTime),budget,readyBytes,readyHeadroom:budget-readyBytes,components,
  classificationBytes:Object.fromEntries([...new Set(inventory.map(r=>r.classification))].map(c=>
    [c,sum(inventory.filter(r=>r.classification===c),"baseBytes")])),
  inventory,evictions:evictionRows,reloads:evictionRows.filter(e=>e.reload),holds:holdRows,
  lifetimes:allLifetimes,ledgerMismatches:mismatches,
  limitations:["First-use probes and visible snapshots are sampled evidence, not every painted frame.",
    "Priority-zero leases mean required ownership, not proof of continuous visibility.",
    "A zero-reference entry can be useful later; retention after the last observed use has unknown future value.",
    "Plan availability is bounded by the recorded evaluator completion, not future gameplay events.",
    "Alternative reclaimability is local to each eviction, not proof of a globally better schedule.",
    "No browser, GPU or physical-memory measurement is performed by this audit."]};
const json=JSON.stringify(report,null,2)+"\n";
if (out) await writeFile(out,json);else process.stdout.write(json);
