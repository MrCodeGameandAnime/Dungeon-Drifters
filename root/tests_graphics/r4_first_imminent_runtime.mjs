// Read the two recorded actions; do not launch a browser or execute gameplay.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {gunzipSync} from "node:zlib";

const [beforeArg,afterArg,out]=process.argv.slice(2);
if (!beforeArg || !afterArg) throw Error("Usage: <baseline.gz> <corrected.gz> [output.json]");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const hash=b=>createHash("sha256").update(b).digest("hex");
async function load(file) {const bytes=await readFile(file);return {sha256:hash(bytes),trace:JSON.parse(gunzipSync(bytes))};}
const before=await load(beforeArg),after=await load(afterArg);
const sourceVerification={};
for (const [name,expected] of Object.entries(after.trace.source)) {
  const bytes=await readFile(path.join(root,name));
  if (hash(bytes)===expected) {sourceVerification[name]="exact";continue;}
  // The only post-run edit fixes the test-only readiness observer. Preserve the
  // exact tested identity by reversing that single line for verification.
  if (name==="tests_graphics/r4_browser_residency.mjs" &&
      after.trace.ownership?.errors.some(e=>e.includes("ref is not a function"))) {
    const source=bytes.toString("utf8"),needle="const q=ref.deref();if (!q) return {id,collected:true};";
    assert.equal(source.split(needle).length,2);
    assert.equal(hash(source.replace(needle,"const q=ref();if (!q) return {id,collected:true};")),expected);
    sourceVerification[name]="tested source reconstructed by reversing the post-run test-only WeakRef fix";
  } else assert.equal(hash(bytes),expected,`Current source ${name}`);
}
assert.deepEqual(after.trace.proof,before.trace.proof);
assert.equal(after.trace.overlayAssets,before.trace.overlayAssets);

function summarize(t) {
  const e=t.resources.events,p=t.presentation.events,ms=v=>v==null?null:Math.round((v-t.input)*10)/10;
  const round=v=>v==null?null:Math.round(v*10)/10;
  const starts=e.filter(x=>x.type==="playback-start"),start=starts.find(x=>x.plan===4);
  assert.ok(start,"Plan 4 missing");
  const scene=start.scene,plans=p.filter(x=>x.type==="wasm-plan"),known=plans[starts.indexOf(start)]?.end;
  const sceneEvents=e.filter(x=>x.scene===scene),uses=sceneEvents.filter(x=>x.type==="plan-resource");
  const hit=uses.find(x=>x.plan===4 && x.clips.includes("branoc-hit"));assert.ok(hit);
  const selected=t.selection.invocations.filter(x=>x.context.plan===4);
  const relevant=selected.map(r=>({r,d:r.decisions.find(d=>d.key===hit.key)})).filter(x=>x.d);
  const eligible=relevant.find(({d})=>d.near && !d.visible);
  const selection=relevant.find(({d})=>["normal","bypass","mandatory-visible"].includes(d.reason));
  const firstUse=sceneEvents.find(x=>x.type==="first-use" && x.context?.plan===4 && x.key===hit.key);
  const deadline=firstUse?.deadline??start.origin+hit.firstMs;
  const requests=sceneEvents.filter(x=>x.type==="queue-request" && x.key===hit.key && x.at>=known &&
    x.at<=(firstUse?.at??Infinity));
  const request=requests.at(-1),same=x=>request && x.request===request.request;
  const admitted=sceneEvents.find(x=>x.type==="queue-admitted" && same(x));
  const settled=sceneEvents.find(x=>x.type==="queue-load-settled" && same(x) && !x.cancelled);
  const holdStarts=sceneEvents.filter(x=>x.type==="hold-start" && x.at<=t.ready);
  const clips=new Map(uses.map(x=>[x.key,x.clips]));
  const holds=holdStarts.map(h=>{
    const end=e.find(x=>x.type==="hold-end" && x.holdId===h.id && x.scene===h.scene);
    return {scene:h.scene,plan:h.context?.plan,phase:h.context?.phase,startMs:ms(h.start),
      durationMs:end?round(end.end-h.start):null,missing:h.missing.map(k=>({key:k,clips:clips.get(k)??null}))};
  });
  const inWindow=sceneEvents.filter(x=>x.at>=t.input && x.at<=t.ready);
  const counts=list=>{const n={};for(const x of list)n[x.type]=(n[x.type]??0)+1;return n;};
  function churn(list) {
    const requests=list.filter(x=>x.type==="queue-request"),loads=list.filter(x=>x.type==="queue-load-settled" && !x.cancelled);
    const repeated=items=>items.length-new Set(items.map(x=>x.key)).size;
    const waits=list.filter(x=>x.type==="queue-wait"),evictions=list.filter(x=>x.type==="queue-eviction-complete");
    return {requests:requests.length,imagePreparations:list.filter(x=>x.type==="image-request").length,
      repeatedRequests:repeated(requests),completedReloads:repeated(loads),evictions:evictions.length,
      memoryWaits:waits.filter(x=>x.reason==="memory").length,workerWaits:waits.filter(x=>x.reason==="workers").length,
      behindHeadWaits:waits.filter(x=>x.reason==="behind-head").length,
      queuedCancellations:list.filter(x=>x.type==="queue-drop" && x.state==="queued").length,
      activeCancellations:list.filter(x=>x.type==="queue-drop" && x.state==="active").length,
      cancelledWork:list.filter(x=>x.type==="queue-load-settled" && x.cancelled).length,
      loadFailures:list.filter(x=>x.type==="queue-load-failed").length};
  }
  const leaseCounts=new Map(),invalidEvictions=[],overBudget=[];
  for (const x of sceneEvents) {
    const id=x.request;
    if (x.type==="queue-lease-acquire") leaseCounts.set(id,(leaseCounts.get(id)??0)+1);
    if (x.type==="queue-lease-release") leaseCounts.set(id,(leaseCounts.get(id)??0)-1);
    if (x.type==="queue-eviction-request" && (x.state!=="ready" || (leaseCounts.get(id)??0)>0))
      invalidEvictions.push({key:x.key,state:x.state,leases:leaseCounts.get(id)??0});
    if ((x.type==="queue-reservation" || x.type==="frame-reservation") && x.total>536870912)
      overBudget.push({type:x.type,total:x.total});
  }
  const water=sceneEvents.filter(x=>x.type==="memory-high-water").reduce((a,b)=>!a||b.memory.bytes>a.memory.bytes?b:a,null);
  const memory=water?{peak:water.memory.bytes,budget:water.memory.budget,headroom:water.memory.budget-water.memory.bytes,
    retainedFrames:water.memory.retainedFrames,unmapped:water.memory.unmapped,
    resident:water.memory.resources.reduce((n,r)=>n+r.resident,0),
    temporary:water.memory.resources.reduce((n,r)=>n+r.temporary,0)}:null;
  const attempts=selected.map(r=>({id:r.id,attempts:r.decisions.filter(d=>d.room).length,
    normalConsumed:r.decisions.filter(d=>d.reason==="normal" && d.consumedMarker).length,
    consumer:r.decisions.find(d=>d.consumedMarker)?.key??null,
    rejected:r.decisions.filter(d=>d.reason==="hard-budget").length}));
  const poses=p.filter(x=>x.type==="first-pose" && x.at>=t.input && x.at<=t.ready);
  const completions=p.filter(x=>x.type==="complete" && x.at>=t.input && x.at<=t.ready);
  const frames=p.filter(x=>x.type==="raf" && x.at>=t.input && x.at<=(completions.at(-1)?.at??t.ready));
  const gaps=frames.slice(1).map((x,i)=>x.time-frames[i].time).filter(v=>v>0).sort((a,b)=>a-b);
  const openings=holds.filter(h=>h.phase==="opening" && h.startMs>=0);
  const selectedQueue=selection?.r.queue??[];
  const selectedQueueStates={};for (const q of selectedQueue) selectedQueueStates[q.state]=(selectedQueueStates[q.state]??0)+1;
  const activeAtSelection=new Set();
  if (selection) for (const x of sceneEvents) {
    if (x.at>selection.r.started) break;
    if (x.type==="queue-admitted") activeAtSelection.add(x.request);
    if (x.type==="queue-load-settled" || x.type==="queue-load-failed") activeAtSelection.delete(x.request);
  }
  return {browser:t.browser,seed:t.seed,viewport:t.viewport,accepted:t.accepted,knownMs:ms(known),
    hit:{key:hit.key,firstUseMs:hit.firstMs,nominalEligibleMs:ms(start.origin+hit.firstMs-750),
      firstEligibleInvocation:eligible?.r.id??null,firstEligibleObservedMs:ms(eligible?.r.started),
      firstSelectionInvocation:selection?.r.id??null,selectedMs:ms(selection?.r.started),
      selectionReason:selection?.d.reason??null,exceptionConsumer:selection?.d.firstKey??null,
      preview:selection?.d.room??null,selectionQueueStates:selectedQueueStates,
      reconstructedActiveWorkers:activeAtSelection.size,
      selectionQueueCharged:selection?.r.charged??null,requestMs:ms(request?.at),admittedMs:ms(admitted?.at),readyMs:ms(settled?.at),
      deadlineMs:ms(deadline),firstUseObservedMs:ms(firstUse?.at),
      requestLeadMs:request?round(deadline-request.at):null,readyLeadMs:settled?round(deadline-settled.at):null,
      holds:holds.filter(h=>h.plan===4 && h.phase==="playback" && h.missing.some(m=>m.key===hit.key))},
    exceptions:{invocations:attempts.length,maxAttempts:Math.max(0,...attempts.map(x=>x.attempts)),
      attempts:attempts.reduce((n,x)=>n+x.attempts,0),rejections:attempts.reduce((n,x)=>n+x.rejected,0),
      normalConsumed:attempts.reduce((n,x)=>n+x.normalConsumed,0),rows:attempts},
    churnFullScene:churn(sceneEvents),churnAfterInput:churn(inWindow),
    readinessMisses:inWindow.filter(x=>x.type==="first-use" && !x.ready).length,
    memory,invalidEvictions,overBudget,holds,openings,
    setupHolds:holds.filter(h=>h.plan===4),afterInputHolds:holds.filter(h=>h.startMs>=0),
    leaseBalance:{open:[...leaseCounts.values()].filter(n=>n>0).length,negative:[...leaseCounts.values()].filter(n=>n<0).length,
      outstanding:[...leaseCounts.values()].reduce((n,v)=>n+v,0)},
    readinessMissesFullScene:sceneEvents.filter(x=>x.type==="first-use" && !x.ready).length,
    longTasks:e.filter(x=>x.type==="main-longtask" && x.start>=t.input && x.start<=t.ready)
      .map(x=>({atMs:ms(x.start),durationMs:x.duration})),
    presentation:{firstPoseMs:poses.length?round(poses[0].at-t.input):null,
      completionMs:completions.length?round(completions.at(-1).at-t.input):null,
      frameSamples:gaps.length,frameP50Ms:gaps.length?round(gaps[Math.floor(gaps.length*.5)]):null,
      frameP95Ms:gaps.length?round(gaps[Math.floor(gaps.length*.95)]):null,
      frameMaxMs:gaps.length?round(gaps.at(-1)):null,fallbacks:p.filter(x=>x.type==="fallback").length,
      dropped:t.presentation.dropped,resourceOmitted:t.resources.omitted,
      selectionOmitted:t.selection.omittedInvocations,omittedCandidates:t.selection.omittedCandidates},
    ownership:t.ownership??null,eventCounts:counts(inWindow)};
}
const a=summarize(before.trace),b=summarize(after.trace);
const result={schema:1,beforeSha256:before.sha256,afterSha256:after.sha256,sourceVerification,
  matched:{browser:a.browser===b.browser,proof:true,overlay:true,seed:before.trace.seed===after.trace.seed,
    viewport:JSON.stringify(before.trace.viewport)===JSON.stringify(after.trace.viewport)},before:a,after:b,
  limitations:["One action per implementation; elapsed timing is not a repeatability qualification.",
    "Logical reservations are not physical process, GPU, JS or Wasm measurements.",
    "Queue counts are scoped to the traced scene; after-input counts cover input through recorded ready time.",
    "Ownership is sampled after playback and disposal is tested after the measured trace; weak handles do not retain scenes."]};
const text=JSON.stringify(result,null,2)+"\n";
if (out) await writeFile(out,text);else process.stdout.write(text);
