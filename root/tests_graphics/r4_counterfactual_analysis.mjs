// Compare the two captured actions offline. This script never starts a browser.
import {readFile,writeFile} from "node:fs/promises";
import {gunzipSync} from "node:zlib";

const [controlFile,candidateFile,output]=process.argv.slice(2);
if (!controlFile || !candidateFile) throw Error("Usage: r4_counterfactual_analysis <control.gz> <candidate.gz> [output.json]");
const read=async file=>JSON.parse(gunzipSync(await readFile(file)));
const control=await read(controlFile),candidate=await read(candidateFile);
const round=n=>n==null?null:Math.round(n*10)/10;
const relative=(trace,n)=>n==null?null:round(n-trace.input);
const active=trace=>trace.resources.events.filter(e=>e.type==="hold-start" &&
  e.context?.phase==="playback" && e.start>=trace.input && e.start<=trace.ready);
const endOf=(trace,h)=>trace.resources.events.find(e=>e.type==="hold-end" && e.holdId===h.id);
const duration=(a,b)=>a&&b?round(b.at-a.at):null;
function lifecycle(trace,scene,key,at,deadline) {
  const events=trace.resources.events,rows=events.filter(e=>e.scene===scene && e.key===key);
  const request=rows.filter(e=>e.type==="queue-request" && e.at<=at).at(-1);
  if (!request) return {missingEvidence:"no request"};
  const queue=rows.filter(e=>e.request===request.request);
  const admit=queue.find(e=>e.type==="queue-admitted");
  const settled=queue.find(e=>e.type==="queue-load-settled");
  const image=rows.find(e=>e.type==="image-request" && admit && e.at>=admit.at && (!settled || e.at<=settled.at));
  const imageRows=image?rows.filter(e=>e.image===image.image):[];
  const stage=(a,b)=>duration(imageRows.find(e=>e.type===a),imageRows.find(e=>e.type===b));
  const ready=imageRows.find(e=>e.type==="image-ready");
  const memory=events.find(e=>e.type==="admission-memory" && e.scene===scene && e.request===request.request)?.memory;
  return {requestId:request.request,requestMs:relative(trace,request.at),requestLeadMs:round(deadline-request.at),
    admittedMs:relative(trace,admit?.at),queueMs:duration(request,admit),
    readyMs:relative(trace,ready?.at),readyLeadMs:ready?round(deadline-ready.at):null,
    preparationMs:duration(request,ready),fetchMs:stage("image-fetch-start","image-fetch-end"),
    verifyMs:stage("image-verify-start","image-verify-end"),decodeMs:stage("image-decode-start","image-decode-end"),
    admission:memory?{charged:memory.bytes,available:memory.budget-memory.bytes,budget:memory.budget,
      visible:memory.resources.filter(r=>r.visible).map(r=>r.key),
      outgoing:memory.resources.filter(r=>r.outgoing).map(r=>r.key)}:null};
}
const ce=candidate.resources.events,baseHolds=active(control),candidateHolds=active(candidate);
const comparisons=baseHolds.flatMap(h=>h.missing.map(key=>{
  const end=endOf(control,h),plan=h.context.plan,deadline=h.deadlines.find(d=>d.key===key)?.deadline;
  const clip=h.memory.resources.find(r=>r.key===key)?.clips??[];
  const planUse=control.resources.events.find(e=>e.type==="plan-resource" && e.scene===h.scene && e.plan===plan && e.key===key);
  const use=ce.find(e=>e.type==="first-use" && e.context?.plan===plan && e.key===key);
  const candidatePlan=ce.find(e=>e.type==="plan-resource" && e.scene===use?.scene && e.plan===plan && e.key===key);
  const start=ce.find(e=>e.type==="playback-start" && e.scene===use?.scene && e.plan===plan);
  const decisions=use?ce.filter(e=>e.type==="selection-decision" && e.scene===use.scene && e.key===key &&
    e.first===candidatePlan?.firstMs && e.at>=(start?.at??0) && e.at<=use.at):[];
  const decision=decisions.at(-1);
  const holds=use?candidateHolds.filter(r=>r.scene===use.scene && r.context.plan===plan && r.missing.includes(key)):[];
  const matched=Boolean(use && planUse && candidatePlan && planUse.firstMs===candidatePlan.firstMs);
  return {plan,key,clip,matched,control:{holdMs:end?round(end.end-h.start):null,
      holdMemory:{charged:h.memory.bytes,available:h.memory.budget-h.memory.bytes},
      ...lifecycle(control,h.scene,key,end?.end??h.start,deadline)},
    candidate:use?{firstUseMs:relative(candidate,use.at),deadlineMs:relative(candidate,use.deadline),
      readyAtFirstUse:use.ready,...lifecycle(candidate,use.scene,key,use.at,use.deadline),
      decision:decision?{reason:decision.reason,atMs:relative(candidate,decision.at),leadMs:decision.leadMs,
        room:decision.room}:null,
      holdMs:holds.map(r=>round(endOf(candidate,r).end-r.start))}:null};
}));
const leaseSets=new Map(),invalidEvictions=[];let evictions=0;
for (const e of ce) {
  const id=`${e.scene}:${e.request}`;
  if (!leaseSets.has(id)) leaseSets.set(id,new Set());
  const leases=leaseSets.get(id);
  if (e.type==="queue-lease-acquire") leases.add(e.lease);
  if (e.type==="queue-lease-release") leases.delete(e.lease);
  if (e.type==="queue-eviction-request") {
    evictions++;
    if (leases.size || e.state!=="ready") invalidEvictions.push({id:e.id,key:e.key,leases:leases.size,state:e.state});
  }
}
function playback(trace) {
  const p=trace.presentation.events.filter(e=>e.at>=trace.input && e.at<=trace.ready);
  const pose=p.find(e=>e.type==="first-pose"),complete=p.filter(e=>e.type==="complete").at(-1);
  const holds=active(trace),durations=holds.map(h=>round(endOf(trace,h).end-h.start));
  const peak=trace.resources.events.filter(e=>e.type==="memory-high-water").sort((a,b)=>b.memory.bytes-a.memory.bytes)[0];
  return {firstPoseMs:relative(trace,pose?.at),completionMs:relative(trace,complete?.at),
    readyMs:relative(trace,trace.ready),activeHoldCount:holds.length,maxActiveHoldMs:Math.max(0,...durations),
    holdsOver33_4:durations.filter(n=>n>33.4).length,peakBytes:peak?.memory.bytes??null,
    peakMiB:peak?Math.round(peak.memory.bytes/1048576*100)/100:null,
    fallbacks:p.filter(e=>e.type==="fallback").length};
}
const matchedKeys=new Set(comparisons.map(r=>`${r.plan}:${r.key}`));
const additionalHolds=candidateHolds.filter(h=>h.missing.some(key=>!matchedKeys.has(`${h.context.plan}:${key}`)))
  .map(h=>({plan:h.context.plan,atMs:relative(candidate,h.start),durationMs:round(endOf(candidate,h).end-h.start),
    resources:h.missing.map(key=>({key,clips:h.memory.resources.find(r=>r.key===key)?.clips??[],
      authoredFirstUseDeadlineMs:relative(candidate,h.deadlines.find(d=>d.key===key)?.deadline),
      ...lifecycle(candidate,h.scene,key,endOf(candidate,h).end,h.start),
      lastEviction:ce.filter(e=>e.type==="queue-eviction-complete" && e.scene===h.scene && e.key===key && e.at<h.start)
        .map(e=>({atMs:relative(candidate,e.at),reason:e.reason})).at(-1)??null}))}));
const summary={schema:1,baseline:control.baseline,candidateBaseline:candidate.baseline,
  matched:{browser:control.browser===candidate.browser,proof:JSON.stringify(control.proof)===JSON.stringify(candidate.proof),
    overlay:control.overlayAssets===candidate.overlayAssets,accepted:JSON.stringify(candidate.accepted)==="[true]"},
  control:playback(control),candidate:playback(candidate),comparisons,additionalHolds,
  concealed:comparisons.filter(r=>r.matched && r.candidate?.readyAtFirstUse && !r.candidate.holdMs.length).length,
  evictions,invalidEvictions,checks:candidate.checks,collectionErrors:candidate.collectionErrors,
  traceOmitted:candidate.resources.omitted,presentationDropped:candidate.presentation.dropped,
  source:candidate.source,proof:candidate.proof,overlayAssets:candidate.overlayAssets,
  scope:"Single seeded action per trace. Times are monotonic wall milliseconds; logical reservations are not physical memory. " +
    "Selection decisions are logged on changes. First-use deadlines do not describe later re-use of a clip."};
const json=JSON.stringify(summary,null,2)+"\n";
if (output) await writeFile(output,json);else process.stdout.write(json);
