// Analyze captured actions only. This program never launches a browser.
import {readFile,writeFile} from "node:fs/promises";
import {createHash} from "node:crypto";
import {gunzipSync} from "node:zlib";

const [oldPath,newPath,out]=process.argv.slice(2);
if (!oldPath || !newPath) throw Error("Usage: r4_budget_analysis <256-trace.gz> <512-trace.gz> [summary.json]");
async function read(path) {
  const bytes=await readFile(path);
  return {hash:createHash("sha256").update(bytes).digest("hex"),trace:JSON.parse(gunzipSync(bytes))};
}
const old=await read(oldPath),candidate=await read(newPath);
const round=n=>n==null?null:Math.round(n*10)/10;
const at=(t,n)=>n==null?null:round(n-t.input);
const sum=(rows,key)=>rows.reduce((n,r)=>n+(r[key]??0),0);
const events=t=>t.resources.events;
const clips=t=>new Map(events(t).filter(e=>e.type==="plan-resource").map(e=>[e.key,e.clips]));
const holdEnd=(t,h)=>events(t).find(e=>e.type==="hold-end" && e.holdId===h.id);
const holds=t=>events(t).filter(e=>e.type==="hold-start" && e.context?.phase==="playback" &&
  e.start>=t.input && e.start<=t.ready);

function playback(t) {
  const p=t.presentation.events.filter(e=>e.at>=t.input && e.at<=t.ready);
  const active=holds(t).map(h=>round(holdEnd(t,h).end-h.start));
  const frames=t.presentation.events.filter(e=>e.type==="raf");
  const gaps=rows=>rows.slice(1).map((r,i)=>r.time-rows[i].time).filter(n=>n>0).sort((a,b)=>a-b);
  const before=gaps(frames.filter(e=>e.at<t.input).slice(-61));
  const during=gaps(frames.filter(e=>e.at>=t.input && e.at<=t.ready));
  const opening=events(t).filter(e=>e.type==="hold-start" && e.context?.phase==="opening" &&
    e.start>=t.input && e.start<=t.ready).map(h=>({plan:h.context.plan,atMs:at(t,h.start),
      ms:round(holdEnd(t,h).end-h.start)}));
  const poses=p.filter(e=>e.type==="first-pose"),completions=p.filter(e=>e.type==="complete");
  const peak=events(t).filter(e=>e.type==="memory-high-water").sort((a,b)=>b.memory.bytes-a.memory.bytes)[0];
  return {firstPoseMs:at(t,poses[0]?.at),lastCompletionMs:at(t,completions.at(-1)?.at),
    activeHoldCount:active.length,maxActiveHoldMs:Math.max(0,...active),holdsOver33_4:active.filter(n=>n>33.4).length,
    peakLogicalBytes:peak?.memory.bytes??null,peakLogicalMiB:peak?round(peak.memory.bytes/1048576):null,
    fallbacks:p.filter(e=>e.type==="fallback").length,openingHolds:opening,
    firstUseMisses:events(t).filter(e=>e.type==="first-use" && !e.ready && e.at>=t.input && e.at<=t.ready).length,
    framePacing:{preInputMedianMs:round(before[Math.floor(before.length/2)]),preInputSamples:before.length,
      duringSamples:during.length,medianMs:round(during[Math.floor(during.length/2)]),
      p95Ms:round(during[Math.floor(during.length*.95)]),maxMs:round(during.at(-1)),
      longTasks:p.filter(e=>e.type==="longtask" && e.start+e.duration>=t.input).map(e=>round(e.duration))}};
}

function lifecycle(t,plan,key,matchedHold=null) {
  const es=events(t),use=es.find(e=>e.type==="first-use" && e.context?.plan===plan && e.key===key);
  if (!use) return {missing:true};
  const reused=Boolean(matchedHold && use.ready);
  const deadline=reused?null:(matchedHold?.deadlines.find(d=>d.key===key)?.deadline??use.deadline);
  const reference=reused?matchedHold.start:deadline;
  const cutoff=matchedHold?holdEnd(t,matchedHold).end:use.at;
  const scene=use.scene,rows=es.filter(e=>e.scene===scene && e.key===key && e.at<=cutoff);
  const request=rows.filter(e=>e.type==="queue-request").at(-1);
  const admit=rows.find(e=>e.type==="queue-admitted" && e.request===request?.request);
  const image=rows.find(e=>e.type==="image-request" && admit && e.at>=admit.at);
  const imageRows=image?rows.filter(e=>e.image===image.image):[];
  const find=type=>imageRows.find(e=>e.type===type);
  const stage=(a,b)=>find(a)&&find(b)?round(find(b).at-find(a).at):null;
  const ready=find("image-ready"),start=es.find(e=>e.type==="playback-start" && e.scene===scene && e.plan===plan);
  const decision=rows.filter(e=>e.type==="selection-decision" && e.at>=(start?.at??0)).at(-1);
  const hold=holds(t).filter(h=>h.context.plan===plan && h.missing.includes(key));
  const eviction=rows.filter(e=>e.type==="queue-eviction-complete").at(-1);
  return {readyAtFirstUse:use.ready,readyForMatchedUse:hold.length===0 && use.ready,
    deadlineMs:at(t,deadline),referenceMs:at(t,reference),referenceBasis:reused?"reuse hold start":"first-use deadline",
    requestMs:at(t,request?.at),requestLeadMs:request?round(reference-request.at):null,admissionMs:at(t,admit?.at),
    queueMs:request&&admit?round(admit.at-request.at):null,readyMs:at(t,ready?.at),
    readyLeadMs:ready?round(reference-ready.at):null,preparationMs:request&&ready?round(ready.at-request.at):null,
    fetchMs:stage("image-fetch-start","image-fetch-end"),verifyMs:stage("image-verify-start","image-verify-end"),
    decodeMs:stage("image-decode-start","image-decode-end"),
    selection:decision?{atMs:at(t,decision.at),leadMs:decision.leadMs,reason:decision.reason,room:decision.room}:null,
    lastEvictionMs:at(t,eviction?.at),holdMs:hold.map(h=>round(holdEnd(t,h).end-h.start))};
}

function pressure(t) {
  const es=events(t),names=clips(t),leases=new Map(),invalid=[],evictions=[],requests=new Map();
  const counts={queueRequests:0,repeatedQueueRequests:0,imageRequests:0,uniqueImageKeys:0,
    evictionRequests:0,evictionCompletions:0,memoryWaits:0,coexistenceRejections:0,reloadsAfterEviction:0};
  const imageKeys=new Set(),imageScenes=new Map();
  for (const e of es) {
    const identity=`${e.scene}:${e.request}`,key=`${e.scene}:${e.key}`;
    if (!leases.has(identity)) leases.set(identity,new Set());
    const refs=leases.get(identity);
    if (e.type==="queue-lease-acquire") refs.add(e.lease);
    if (e.type==="queue-lease-release") refs.delete(e.lease);
    if (e.type==="queue-request") {
      counts.queueRequests++;if (requests.has(key)) counts.repeatedQueueRequests++;
      requests.set(key,(requests.get(key)??0)+1);
    }
    if (e.type==="image-request") {
      counts.imageRequests++;imageKeys.add(e.key);imageScenes.set(key,(imageScenes.get(key)??0)+1);
    }
    if (e.type==="queue-wait" && e.reason==="memory") counts.memoryWaits++;
    if (e.type==="selection-decision" && e.reason==="hard-budget") counts.coexistenceRejections++;
    if (e.type==="queue-eviction-request") {
      counts.evictionRequests++;
      if (refs.size || e.state!=="ready") invalid.push({id:e.id,key:e.key,refs:refs.size,state:e.state});
      evictions.push({scene:e.scene,key:e.key,clips:names.get(e.key)??[],atMs:at(t,e.at),reason:e.reason});
    }
    if (e.type==="queue-eviction-complete") counts.evictionCompletions++;
  }
  counts.uniqueImageKeys=imageKeys.size;
  counts.repeatedImageRequestsInScene=[...imageScenes.values()].reduce((n,v)=>n+Math.max(0,v-1),0);
  for (const ev of evictions) {
    const next=es.find(e=>e.type==="queue-request" && e.scene===ev.scene && e.key===ev.key && at(t,e.at)>ev.atMs);
    const nextUse=es.find(e=>e.type==="first-use" && e.scene===ev.scene && e.key===ev.key && at(t,e.at)>ev.atMs);
    ev.nextRequestMs=at(t,next?.at);ev.gapToRequestMs=next?round(next.at-(ev.atMs+t.input)):null;
    ev.nextObservedUseMs=at(t,nextUse?.at);ev.gapToObservedUseMs=nextUse?round(nextUse.at-(ev.atMs+t.input)):null;
    if (next) counts.reloadsAfterEviction++;
  }
  const idleKey=[...names].find(([,names])=>names.includes("branoc-idle"))?.[0];
  const idleUses=es.filter(e=>e.type==="first-use" && e.key===idleKey && e.at>=t.input && e.at<=t.ready);
  const actionCounts={evictions:evictions.filter(e=>e.atMs>=0).length,
    memoryWaits:es.filter(e=>e.type==="queue-wait" && e.reason==="memory" && e.at>=t.input && e.at<=t.ready).length,
    coexistenceRejections:es.filter(e=>e.type==="selection-decision" && e.reason==="hard-budget" &&
      e.at>=t.input && e.at<=t.ready).length};
  return {counts,actionCounts,invalidEvictions:invalid,evictions,
    idle:{key:idleKey,uses:idleUses.map(e=>({plan:e.context?.plan,atMs:at(t,e.at),ready:e.ready})),
      evictionsDuringAction:evictions.filter(e=>e.key===idleKey && e.atMs>=0).length,
      requestsDuringAction:es.filter(e=>e.type==="queue-request" && e.key===idleKey && e.at>=t.input && e.at<=t.ready).length}};
}

function memory(t) {
  const peak=events(t).filter(e=>e.type==="memory-high-water").sort((a,b)=>b.memory.bytes-a.memory.bytes)[0];
  const m=peak.memory,fields=["resident","temporary","encoded","decoded","upload","overhead","fetchTemporary","decodeTemporary"];
  const samples=t.memorySamples.map(s=>({label:s.label,atMs:at(t,s.page?.at),
    logicalBytes:sum(s.page?.queues??[],"bytes"),residentBytes:sum(s.page?.queues??[],"resident"),
    temporaryBytes:sum(s.page?.queues??[],"temporary"),imageBlobBytes:s.page?.images?.blobBytes??null,
    decodedRgbaEstimate:s.page?.images?.decodedRgbaBytes??null,jsHeap:s.jsHeap??null,
    process:s.processes?{requested:s.processes.requested,measured:s.processes.measured,
      workingSetSum:s.processes.workingSetSum,privateBytesSum:s.processes.privateBytesSum}:null}));
  const peakSample=key=>samples.filter(s=>key(s)!=null).sort((a,b)=>key(b)-key(a))[0]??null;
  return {logicalHighWater:{atMs:at(t,peak.at),bytes:m.bytes,retainedFrames:m.retainedFrames,unmapped:m.unmapped,
      components:Object.fromEntries(fields.map(k=>[k,sum(m.resources,k)]))},samples,
    sampledPeaks:{logical:peakSample(s=>s.logicalBytes)?.logicalBytes??null,
      encoded:peakSample(s=>s.imageBlobBytes)?.imageBlobBytes??null,
      decoded:peakSample(s=>s.decodedRgbaEstimate)?.decodedRgbaEstimate??null,
      jsUsed:peakSample(s=>s.jsHeap?.usedSize)?.jsHeap?.usedSize??null,
      jsTotal:peakSample(s=>s.jsHeap?.totalSize)?.jsHeap?.totalSize??null,
      workingSetSum:peakSample(s=>s.process?.workingSetSum)?.process?.workingSetSum??null,
      privateBytesSum:peakSample(s=>s.process?.privateBytesSum)?.process?.privateBytesSum??null},
    wasmBytesObserved: [...new Set(t.presentation.events.filter(e=>e.type==="runtime-memory").map(e=>e.wasmBytes))],
    errors:t.memoryErrors,processMeasurement:t.processMeasurement};
}

const a=old.trace,b=candidate.trace,rows=holds(a).flatMap(h=>h.missing.map(key=>({
  plan:h.context.plan,key,clips:clips(a).get(key)??[],old: lifecycle(a,h.context.plan,key,h),
  candidate:lifecycle(b,h.context.plan,key)})));
const oldPressure=pressure(a);
const summary={schema:1,traceHashes:{old:old.hash,candidate:candidate.hash},
  matched:{browser:a.browser===b.browser,viewport:JSON.stringify(a.viewport)===JSON.stringify(b.viewport),
    seed:a.seed===b.seed,proof:JSON.stringify(a.proof)===JSON.stringify(b.proof),overlay:a.overlayAssets===b.overlayAssets},
  sourceChanges:Object.keys(b.source).filter(k=>a.source[k]!==b.source[k]),
  configuration:b.presentation.events.filter(e=>e.type==="mount").map(e=>({policy:e.policy,
    hardBytes:e.resourceBudget,softBytes:e.selectionLimit})),
  old:playback(a),candidate:playback(b),matchedPriorHolds:rows,pressure:pressure(b),
  oldPressure:{counts:oldPressure.counts,actionCounts:oldPressure.actionCounts,idle:oldPressure.idle},memory:memory(b),
  checks:b.checks,accepted:b.accepted,traceOmitted:b.resources.omitted,presentationDropped:b.presentation.dropped,
  scope:"One action per trace. Opening holds are separate from active playback holds. " +
    "Process sums may double-count shared pages; samples are not continuous peaks or GPU residency."};
const json=JSON.stringify(summary,null,2)+"\n";
if (out) await writeFile(out,json);else process.stdout.write(json);
