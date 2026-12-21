// Reconstruct the observed selector and counterfactual previews without a browser.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {gunzipSync} from "node:zlib";

const [traceArg,proofArg,assetsArg,out]=process.argv.slice(2);
if (!traceArg || !proofArg || !assetsArg) throw Error("Usage: r4_selection_analysis <trace.gz> <proof> <assets.json> [output.json]");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const hash=b=>createHash("sha256").update(b).digest("hex");
const raw=await readFile(traceArg),t=JSON.parse(gunzipSync(raw));
const proof=path.resolve(proofArg),assetBytes=await readFile(assetsArg),assets=JSON.parse(assetBytes);
assert.equal(hash(assetBytes),t.overlayAssets);
for (const [name,expected] of Object.entries(t.proof)) assert.equal(hash(await readFile(path.join(proof,name))),expected);
for (const [name,expected] of Object.entries(t.source)) assert.equal(hash(await readFile(path.join(root,name))),expected);
assert.equal(t.resources.omitted,0);assert.equal(t.selection.omittedInvocations,0);
const bundle=JSON.parse(await readFile(path.join(proof,"bundle.json"),"utf8"));
const events=t.resources.events,ms=v=>v==null?null:Math.round((v-t.input)*10)/10;
const round=v=>Math.round(v*10)/10;
const hit=events.find(e=>e.type==="plan-resource" && e.plan===4 && e.clips.includes("branoc-hit"));
assert.ok(hit);
const resources=events.filter(e=>e.type==="plan-resource" && e.scene===hit.scene && e.plan===4);
const names=new Map(resources.map(e=>[e.key,e.clips.join(", ")]));
const costs=new Map();
for (const e of resources) {
  const clip=e.clips[0],spec=bundle.clips[clip],asset=assets[clip];
  assert.equal(asset.sha256,e.key);assert.equal(spec.sha256,e.key);
  const [w,h]=spec.image_size,encoded=asset.encoded_bytes;
  costs.set(e.key,{bytes:8*w*h+encoded+65536,temporary:4*w*h+2*encoded+65536});
}
function preview(row,selected) {
  const entries=new Map(row.queue.map(e=>[e.key,e])),protectedKeys=new Set();
  let additional=0,reclaimable=0;
  for (const key of selected) {
    if (protectedKeys.has(key)) continue;
    protectedKeys.add(key);
    const n=costs.get(key),e=entries.get(key);assert.ok(n);
    if (e && (e.bytes!==n.bytes || e.temporary!==n.temporary)) return {fits:false,reason:"invalid"};
    if (!e || e.state==="queued") additional+=n.bytes+n.temporary;
  }
  const reclaimableKeys=[];
  for (const e of entries.values()) if (e.state==="ready" && !e.refs && !protectedKeys.has(e.key)) {
    reclaimable+=e.bytes;reclaimableKeys.push(e.key);
  }
  const required=row.charged-reclaimable+additional;
  return {fits:required<=row.budget,required,available:row.budget-(row.charged-reclaimable),
    additional,reclaimable,charged:row.charged,budget:row.budget,
    minimumReclaim:Math.max(0,row.charged+additional-row.budget),reclaimableKeys};
}
function roomFields(room) {
  if (!room || room.reason) return room;
  const {minimumReclaim,reclaimableKeys,...rest}=room;return rest;
}
function replay(row,mode) {
  const visible=new Set(row.visible),byKey=new Map(row.decisions.map(d=>[d.key,d]));
  const selected=row.order.filter(k=>visible.has(k));
  let bytes=selected.reduce((sum,k)=>sum+costs.get(k).bytes,0),seen=false,owner=null;
  const decisions=[],attempts=[];
  if (bytes>row.budget) return {selected,bytes,decisions,attempts};
  for (const key of row.order) {
    const d=byKey.get(key),n=costs.get(key);assert.ok(d && n);assert.equal(d.bytes,n.bytes);
    const before=seen,selectedBytesBefore=bytes,near=d.first>=row.elapsed && d.first-row.elapsed<=750;
    let reason,room=null,consumedMarker=false;
    if (visible.has(key)) reason="mandatory-visible";
    else {
      const first=row.policy==="deadline" && near && !seen;
      const over=row.policy!=="full" && bytes+n.bytes>row.softLimit;
      if (mode==="observed" && first) {seen=true;owner=key;consumedMarker=true;}
      if (over && first) {
        if (mode!=="observed") {seen=true;owner=key;consumedMarker=true;}
        room=preview(row,[...selected,key]);attempts.push(key);
        reason=room.fits?"bypass":"hard-budget";
      } else if (over) reason="soft-skip";
      else reason="normal";
      if (reason==="normal" || reason==="bypass") {selected.push(key);bytes+=n.bytes;}
    }
    decisions.push({key,reason,markerBefore:before,markerAfter:seen,firstKey:owner,consumedMarker,
      selectedBytesBefore,room});
  }
  return {selected,bytes,decisions,attempts};
}
const rows=[];
const active=new Set();let cursor=0,captureMs=0;
for (const row of t.selection.invocations) {
  while (cursor<events.length && events[cursor].at<=row.started) {
    const e=events[cursor++];
    if (e.scene!==hit.scene) continue;
    const id=`${e.scene}:${e.request}`;
    if (e.type==="queue-admitted") active.add(id);
    if (e.type==="queue-load-settled" || e.type==="queue-load-failed") active.delete(id);
  }
  captureMs+=row.end-row.started;
  assert.equal(row.policy,"deadline");assert.equal(row.context.plan,4);
  const current=replay(row,"observed");
  assert.equal(current.bytes,row.selectedBytes);
  assert.equal(current.decisions.length,row.decisions.length);
  for (let i=0;i<row.decisions.length;i++) {
    const a=row.decisions[i],b=current.decisions[i];
    for (const key of ["key","reason","markerBefore","markerAfter","firstKey","consumedMarker","selectedBytesBefore"])
      assert.equal(a[key],b[key],`Invocation ${row.id}, candidate ${i}, ${key}`);
    assert.deepEqual(a.room,roomFields(b.room),`Preview ${row.id}, ${i}`);
  }
  const alternative=replay(row,"attempt-once");
  const actualHit=current.decisions.find(d=>d.key===hit.key),altHit=alternative.decisions.find(d=>d.key===hit.key);
  const marker=current.decisions.find(d=>d.consumedMarker);
  const protectedBefore=[...row.order.filter(k=>row.visible.includes(k))];
  for (const d of current.decisions) {
    if (d.key===hit.key) break;
    if (d.reason==="normal" || d.reason==="bypass") protectedBefore.push(d.key);
  }
  const forced=preview(row,[...protectedBefore,hit.key]);
  rows.push({invocation:row.id,atMs:ms(row.started),elapsed:row.elapsed,lead:1200-row.elapsed,
    hitVisible:actualHit?.reason==="mandatory-visible",hitReason:actualHit?.reason,
    markerOwner:marker?names.get(marker.key)??marker.key:null,markerReason:marker?.reason??null,
    hitBytesBefore:row.decisions.find(d=>d.key===hit.key)?.selectedBytesBefore,
    observedPreview:actualHit?.room?roomFields(actualHit.room):null,
    forcedHitPreview:{...forced,reclaimableKeys:forced.reclaimableKeys?.map(k=>names.get(k)??k)},
    proposedHitReason:altHit?.reason,proposedPreview:altHit?.room?roomFields(altHit.room):null,
    proposedAttempts:alternative.attempts.map(k=>names.get(k)??k),
    workers:{active:active.size,limit:2,available:Math.max(0,2-active.size)},
    added:alternative.selected.filter(k=>!current.selected.includes(k)).map(k=>names.get(k)??k),
    removed:current.selected.filter(k=>!alternative.selected.includes(k)).map(k=>names.get(k)??k),
    selectorAndCaptureMs:round(row.end-row.started)});
}
const starts=events.filter(e=>e.type==="playback-start"),start=starts.find(e=>e.scene===hit.scene && e.plan===4);
const wasm=t.presentation.events.filter(e=>e.type==="wasm-plan"),known=wasm[starts.indexOf(start)]?.end;
const request=events.find(e=>e.type==="queue-request" && e.scene===hit.scene && e.key===hit.key && e.at>=known);
const hold=events.find(e=>e.type==="hold-start" && e.context?.plan===4 && e.context.phase==="playback" && e.missing.includes(hit.key));
const end=hold?events.find(e=>e.type==="hold-end" && e.holdId===hold.id):null;
const image=request?events.find(e=>e.type==="image-request" && e.scene===hit.scene && e.key===hit.key && e.at>=request.at):null;
const stage=type=>image?events.find(e=>e.type===type && e.scene===hit.scene && e.image===image.image && e.key===hit.key)?.at:null;
const queueEvents=request?events.filter(e=>e.scene===hit.scene && e.request===request.request &&
  ["queue-admitted","queue-wait","queue-wait-end","queue-load-settled","queue-load-failed"].includes(e.type))
  .map(e=>({type:e.type,atMs:ms(e.at),reason:e.reason??null})):[];
const frames=t.presentation.events.filter(e=>e.type==="raf" && e.at>=known && e.at<=(end?.end??Infinity));
const gaps=frames.slice(1).map((e,i)=>e.time-frames[i].time).filter(n=>n>0);
const imminent=rows.filter(r=>r.lead>=0 && r.lead<=750 && !r.hitVisible);
const skipped=imminent.filter(r=>r.hitReason==="soft-skip");
const proposed=skipped.filter(r=>r.proposedHitReason==="bypass");
const group=Object.create(null);
for (const r of skipped) {const k=`${r.markerOwner} | ${r.markerReason}`;group[k]=(group[k]??0)+1;}
function memorySummary(e) {
  const m=e.memory,fields=["resident","temporary","encoded","decoded","upload","overhead","fetchTemporary","decodeTemporary"];
  const sum=items=>Object.fromEntries(fields.map(k=>[k,items.reduce((n,r)=>n+r[k],0)]));
  const categories=Object.fromEntries(["visible","incoming","outgoing","speculative","reclaimable"].map(k=>
    [k,{count:m.resources.filter(r=>r[k]).length,...sum(m.resources.filter(r=>r[k]))}]));
  return {type:e.type,atMs:ms(e.at),phase:e.context?.phase??null,bytes:m.bytes,peak:m.peak,
    budget:m.budget,active:m.active,retainedFrames:m.retainedFrames,unmapped:m.unmapped,
    count:m.resources.length,totals:sum(m.resources),categories};
}
const high=events.filter(e=>e.type==="memory-high-water" && e.scene===hit.scene)
  .reduce((a,b)=>!a || b.memory.bytes>a.memory.bytes?b:a,null);
const memory={holds:events.filter(e=>e.type==="hold-start" && e.scene===hit.scene && e.context?.plan===4)
  .map(memorySummary),sceneHighWater:high?memorySummary(high):null,
  note:"Logical charges only. Visible/incoming/outgoing/speculative/reclaimable flags may overlap; raw per-resource rows are in the trace."};
const result={schema:1,traceSha256:hash(raw),browser:t.browser,baseline:t.baseline,source:t.source,
  proof:t.proof,overlaySha256:t.overlayAssets,configuration:{budget:536870912,softLimit:193273528.32,lookaheadMs:750},
  instrumentation:{limits:t.selection.limits,invocations:rows.length,candidates:t.selection.candidates,
    queueRows:t.selection.queueRows,omittedInvocations:t.selection.omittedInvocations,
    omittedCandidates:t.selection.omittedCandidates,resourceOmitted:t.resources.omitted,
    presentationDropped:t.presentation.dropped,selectorAndCaptureMs:round(captureMs)},
  timeline:{knownMs:ms(known),playbackOriginMs:ms(start.origin),deadlineMs:ms(start.origin+hit.firstMs),
    firstEligibleMs:ms(start.origin+hit.firstMs-750),requestMs:ms(request?.at),imageFetchStartMs:ms(stage("image-fetch-start")),
    imageFetchEndMs:ms(stage("image-fetch-end")),verifyEndMs:ms(stage("image-verify-end")),
    decodeStartMs:ms(stage("image-decode-start")),decodeEndMs:ms(stage("image-decode-end")),
    readyMs:ms(stage("image-ready")),queueEvents,frameCount:frames.length,
    maxFrameGapMs:gaps.length?round(Math.max(...gaps)):null,
    holdStartMs:ms(hold?.start),holdEndMs:ms(end?.end),
    holdMs:hold && end?round(end.end-hold.start):null,
    firstRecordedImminent:imminent[0]?.invocation??null,lastSuppressed:skipped.at(-1)?.invocation??null,
    skippedImminent:skipped.length,markerGroups:group,
    proposedBypassOnSkipped:proposed.length,firstProposedBypass:proposed[0]??null,
    longTasks:events.filter(e=>e.type==="main-longtask" && e.start<=end?.end && e.start+e.duration>=known)
      .map(e=>({startMs:ms(e.start),duration:e.duration}))},
  memory,rows,limitations:["Each counterfactual starts from the observed queue snapshot; it is not a live reschedule.",
    "Reclaimable keys are possible victims, not actual LRU evictions. Queue order and later effects are not simulated.",
    "Selector-and-capture time includes normal work; no uninstrumented browser control was run.",
    "A single diagnostic cannot establish repeatability or the prior run's exact causal chain."]};
const text=JSON.stringify(result,null,2)+"\n";
if (out) await writeFile(out,text);else process.stdout.write(text);
