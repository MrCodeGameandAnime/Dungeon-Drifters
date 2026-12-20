// Offline analysis of one --diagnose-hold trace; never starts a browser.
import {readFile,writeFile} from "node:fs/promises";
import {gunzipSync} from "node:zlib";

const [input,output]=process.argv.slice(2);
if (!input) throw Error("Usage: r4_resource_hold_analysis <trace.json.gz> [summary.json]");
const trace=JSON.parse(gunzipSync(await readFile(input)));
const events=trace.resources.events;
const round=n=>n==null?null:Math.round(n*10)/10;
const relative=n=>n==null?null:round(n-trace.input);
const overlap=(a,b,c,d)=>Math.max(0,Math.min(b,d)-Math.max(a,c));
const duration=(a,b)=>a && b?round(b.at-a.at):null;
const index=new Map();
for (const e of events) if (e.key) {
  const key=`${e.scene}:${e.key}`;
  if (!index.has(key)) index.set(key,[]);
  index.get(key).push(e);
}
function memory(m) {
  if (!m) return null;
  const categories={visible:0,outgoing:0,speculative:0,reclaimable:0,other:0};
  const parts={encoded:0,decoded:0,upload:0,overhead:0,fetchTemporary:0,decodeTemporary:0};
  for (const r of m.resources) {
    const category=r.visible?"visible":r.outgoing?"outgoing":r.speculative?"speculative":r.reclaimable?"reclaimable":"other";
    categories[category]+=r.charged;
    for (const key of Object.keys(parts)) parts[key]+=r[key];
  }
  return {bytes:m.bytes,headroom:m.budget-m.bytes,active:m.active,retainedFrames:m.retainedFrames,
    unmapped:m.unmapped,categories,parts};
}
const longTasks=events.filter(e=>e.type==="main-longtask");
function resource(start,end,key) {
  const rows=index.get(`${start.scene}:${key}`)??[];
  const before=rows.filter(e=>e.at<=end.end);
  const request=before.filter(e=>e.type==="queue-request").at(-1);
  if (!request) return {key,missingEvidence:"no queue request"};
  const q=before.filter(e=>e.request===request.request);
  const one=(type,items=q)=>items.find(e=>e.type===type);
  const admit=one("queue-admitted"), settled=one("queue-load-settled");
  const imageRequest=before.find(e=>e.type==="image-request" && admit && e.at>=admit.at &&
    (!settled || e.at<=settled.at));
  const im=imageRequest?before.filter(e=>e.image===imageRequest.image):[];
  const fetchStart=one("image-fetch-start",im),fetchEnd=one("image-fetch-end",im);
  const verifyStart=one("image-verify-start",im),verifyEnd=one("image-verify-end",im);
  const decodeStart=one("image-decode-start",im),decodeEnd=one("image-decode-end",im);
  const ready=one("image-ready",im);
  const deadline=start.deadlines.find(d=>d.key===key)?.deadline;
  const plan=events.find(e=>e.type==="plan-resource" && e.scene===start.scene && e.plan===start.context?.plan && e.key===key);
  const playback=events.find(e=>e.type==="playback-start" && e.scene===start.scene && e.plan===start.context?.plan);
  const lastDrop=before.filter(e=>e.type==="queue-drop" && e.id<request.id).at(-1);
  const unavailableSince=playback?Math.max(playback.at,lastDrop?.at??0):null;
  const preUseFrames=unavailableSince===null?null:trace.presentation.events.filter(e=>
    e.type==="dom-pose" && e.at>unavailableSince && e.at<request.at).length;
  const imagePath=imageRequest?.url?new URL(imageRequest.url,"http://localhost/").pathname:null;
  const net=trace.network.filter(n=>n.path===imagePath && fetchStart && n.start>=fetchStart.at-2 &&
    n.start<=fetchEnd?.at+2).sort((a,b)=>Math.abs(a.start-fetchStart.at)-Math.abs(b.start-fetchStart.at))[0];
  const stage=(a,b)=>a&&b?{startMs:relative(a.at),endMs:relative(b.at),wallMs:duration(a,b),
    duringHoldMs:round(overlap(a.at,b.at,start.start,end.end))}:null;
  const waits=[];
  for (let i=0;i<q.length;i++) if (q[i].type==="queue-wait") {
    const w=q[i],stop=q.slice(i+1).find(e=>e.type==="queue-wait-end");
    waits.push({reason:w.reason,blockedBy:w.blockedBy,startMs:relative(w.at),endMs:relative(stop?.at),
      duringHoldMs:stop?round(overlap(w.at,stop.at,start.start,end.end)):null});
  }
  return {key,clips:plan?.clips??start.memory.resources.find(r=>r.key===key)?.clips??[],
    requestId:request.request,firstUseMs:plan?.firstMs??null,deadlineMs:relative(deadline),
    requestMs:relative(request.at),requestLeadMs:deadline==null?null:round(deadline-request.at),
    priority:request.priority,admittedMs:relative(admit?.at),queueMs:duration(request,admit),waits,
    fetch:stage(fetchStart,fetchEnd),verify:stage(verifyStart,verifyEnd),
    decodeQueueMs:verifyEnd&&decodeStart?round(decodeStart.at-verifyEnd.at):null,
    decode:stage(decodeStart,decodeEnd),readyMs:relative(ready?.at),
    readyToHoldEndMs:ready?round(end.end-ready.at):null,
    network:net?{requestMs:relative(net.start),responseStartMs:relative(net.responseStart),endMs:relative(net.end),
      transferBytes:net.transfer,bodyBytes:net.encoded,postNetworkCallbackMs:round(fetchEnd.at-net.end)}:null,
    preUseFrames,lastDropMs:relative(lastDrop?.at),
    priorRequests:before.filter(e=>e.type==="queue-request" && e.id<request.id).length,
    priorEvictions:before.filter(e=>e.type==="queue-eviction-complete" && e.id<request.id).length,
    missingEvidence:!admit||!settled||!ready?"incomplete resource lifecycle":null};
}
const ends=new Map(events.filter(e=>e.type==="hold-end").map(e=>[e.holdId,e]));
const allHolds=events.filter(e=>e.type==="hold-start").map(start=>{
  const end=ends.get(start.id);
  if (!end) return {id:start.id,context:start.context,missingEvidence:"no hold end"};
  const evictions=events.filter(e=>e.scene===start.scene && e.type==="queue-eviction-complete" && e.at>=start.start && e.at<=end.end);
  return {id:start.id,scene:start.scene,context:start.context,startMs:relative(start.start),endMs:relative(end.end),
    durationMs:round(end.end-start.start),afterInput:start.start>=trace.input,
    memoryStart:memory(start.memory),memoryEnd:memory(end.memory),evictionsDuringHold:evictions.map(e=>({key:e.key,atMs:relative(e.at)})),
    longTasks:longTasks.filter(e=>overlap(e.start,e.start+e.duration,start.start,end.end)>0)
      .map(e=>({startMs:relative(e.start),durationMs:e.duration,overlapMs:round(overlap(e.start,e.start+e.duration,start.start,end.end))})),
    resources:start.missing.map(key=>resource(start,end,key))};
});
const peaks=events.filter(e=>e.type==="memory-high-water").map(e=>({scene:e.scene,atMs:relative(e.at),
  afterInput:e.at>=trace.input,memory:memory(e.memory),traceId:e.id}));
const active=allHolds.filter(h=>h.afterInput && h.context?.phase==="playback");
const memoryWaits=events.filter(e=>e.type==="queue-wait" && e.reason==="memory").map(e=>{
  const end=events.find(r=>r.type==="queue-wait-end" && r.scene===e.scene && r.request===e.request && r.id>e.id);
  return {key:e.key,startMs:relative(e.at),endMs:relative(end?.at),durationMs:duration(e,end),
    needed:e.needed,available:e.available};
});
const summary={schema:1,baseline:trace.baseline,browserVersion:trace.browser,inputMs:trace.input,
  accepted:trace.accepted,omitted:trace.resources.omitted,presentationDropped:trace.presentation.dropped,
  scope:"One submitted Goblin Lord command and its automatic responses; playback holds after input are active holds. " +
    "Wall times share performance.now(); stages overlap across resources. Memory is logical accounting, not physical residency.",
  activeHoldCount:active.length,maxActiveHoldMs:Math.max(0,...active.map(h=>h.durationMs)),
  activeHolds:active,otherHolds:allHolds.filter(h=>!active.includes(h)),
  highWater:peaks.sort((a,b)=>b.memory.bytes-a.memory.bytes)[0]??null,
  peakSnapshots:peaks,memoryWaits,source:trace.source,proof:trace.proof,overlayAssets:trace.overlayAssets};
const json=JSON.stringify(summary,null,2)+"\n";
if (output) await writeFile(output,json);else process.stdout.write(json);
