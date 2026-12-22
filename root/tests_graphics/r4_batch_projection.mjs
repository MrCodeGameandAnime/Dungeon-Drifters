// Offline-only: use the shipped WASM evaluator, never a browser or game host.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {pathToFileURL,fileURLToPath} from "node:url";
import {gunzipSync} from "node:zlib";
import {actorLayout,orderedBatch} from "../web/play/woodland/projection.mjs";
import {projectBatch,sameResourceUses} from "../web/play/woodland/batch_projection.mjs";

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const [proofArg,assetsArg,traceArg,out]=process.argv.slice(2);
if (!proofArg || !assetsArg) throw Error("Usage: r4_batch_projection <presentation-proof> <encoded-assets.json> [trace.gz] [output.json]");
const proof=path.resolve(proofArg),hash=data=>createHash("sha256").update(data).digest("hex");
const json=async file=>JSON.parse(await readFile(file,"utf8"));
const manifestBytes=await readFile(path.join(proof,"manifest.json"));
const manifest=JSON.parse(manifestBytes);
assert.equal(manifest.schema,1);assert.equal(manifest.sdk,"7.0.5");
const files={"manifest.json":hash(manifestBytes)};
for (const [name,expected] of Object.entries(manifest.files)) {
  const actual=hash(await readFile(path.join(proof,name)));
  assert.equal(actual,expected,`Proof hash: ${name}`);files[name]=actual;
}
const bundle=await json(path.join(proof,"bundle.json")),assetBytes=await readFile(assetsArg),assets=JSON.parse(assetBytes);
for (const [clip,spec] of Object.entries(bundle.clips)) {
  assert.equal(assets[clip]?.sha256,spec.sha256);
  assert.ok(Number.isSafeInteger(assets[clip].encoded_bytes) && assets[clip].encoded_bytes>0);
}
const {default:createModule}=await import(pathToFileURL(path.join(proof,"present.mjs")).href);
const m=await createModule({wasmBinary:await readFile(path.join(proof,"present.wasm"))});
const encoder=new TextEncoder(),clips=[];
for (const [clip,i] of Object.entries(bundle.indices.clips)) clips[i]=clip;
const error=()=>Error(m.UTF8ToString(m._dd_error())||"WASM projection failed");
function withBytes(bytes,fn) {
  const ptr=m._malloc(bytes.length||1);if (!ptr) throw error();
  try {m.HEAPU8.set(bytes,ptr);return fn(ptr);} finally {m._free(ptr);}
}
const bytes=await readFile(path.join(proof,"bundle.json"));
const handle=withBytes(bytes,ptr=>m._dd_load(ptr,bytes.length));if (!handle) throw error();

function project(input,finish=false,cancel=false) {
  const encoded=encoder.encode(JSON.stringify(input));
  const plan=withBytes(encoded,ptr=>m._dd_prepare(handle,ptr,encoded.length));
  if (!plan) throw error();
  let packet=0,cues=0,need=0;
  try {
    packet=m._malloc(56*128);cues=m._malloc(8*256);need=m._malloc(4);
    if (!packet || !cues || !need) throw error();
    const duration=m._dd_duration(plan),count=m._dd_clip_uses(plan,packet,512,need);
    if (count<0) throw error();
    const view=new DataView(m.HEAPU8.buffer),uses=[];
    for (let i=0;i<count;i++) {
      const clip=clips[view.getUint32(packet+i*8,true)],firstMs=view.getUint32(packet+i*8+4,true);
      assert.ok(clip && assets[clip] && bundle.clips[clip]);
      const [w,h]=bundle.clips[clip].image_size,encodedBytes=assets[clip].encoded_bytes;
      assert.ok(Number.isSafeInteger(w*h*8+encodedBytes+65536));
      uses.push({clip,digest:assets[clip].sha256,firstMs,baseBytes:8*w*h+encodedBytes+65536,
        temporaryBytes:4*w*h+2*encodedBytes+65536});
    }
    if (cancel) m._dd_cancel(plan);
    else if (finish && m._dd_advance(plan,duration,1,cues,256,need)<0) throw error();
    return {inputSha256:hash(encoded),duration,uses};
  } finally {
    m._dd_release_plan(plan);
    if (packet) m._free(packet);if (cues) m._free(cues);if (need) m._free(need);
  }
}
function digestUses(uses) {
  const first=new Map();
  for (const u of uses) if (!first.has(u.digest) || u.firstMs<first.get(u.digest)) first.set(u.digest,u.firstMs);
  return [...first].sort(([a],[b])=>a.localeCompare(b));
}
function requirements(projection) {
  const byKey=new Map();
  for (const u of projection.uses) {
    const n={key:u.digest,bytes:u.baseBytes,transientBytes:u.temporaryBytes,first:u.firstMs};
    const previous=byKey.get(n.key);
    if (!previous || n.first<previous.first) byKey.set(n.key,n);
  }
  return [...byKey.values()].sort((a,b)=>a.first-b.first || a.key.localeCompare(b.key));
}
function openingEvidence(recorded,starts,rows) {
  const events=recorded.resources.events,allStarts=events.filter(e=>e.type==="playback-start");
  const plans=recorded.presentation.events.filter(e=>e.type==="wasm-plan");
  const first=plans[allStarts.indexOf(starts[0])];
  assert.ok(first);
  const ms=t=>t==null?null:Math.round((t-recorded.input)*10)/10;
  function stateAt(scene,key,at) {
    let state="absent";
    for (const e of events) {
      if (e.at>at || e.scene!==scene || e.key!==key) continue;
      if (e.type==="queue-request") state="queued";
      if (e.type==="queue-admitted") state="active";
      if (e.type==="queue-load-settled") state=e.cancelled?"closed":"ready";
      if (e.type==="queue-load-failed" || e.type==="queue-reservation-release") state="closed";
    }
    return state;
  }
  return rows.map((row,i)=>{
    const start=starts[i],plan=plans[allStarts.indexOf(start)];
    assert.ok(plan);
    const approach=events.filter(e=>e.type==="plan-resource" && e.scene===start.scene && e.plan===start.plan &&
      e.clips.some(c=>c.endsWith("-approach")));
    return {eventId:row.eventId,plan:start.plan,firstPlanStartMs:ms(first.start),
      individualPlanStartMs:ms(plan.start),playbackOriginMs:ms(start.origin),
      resources:approach.map(e=>{
        const hold=events.find(h=>h.type==="hold-start" && h.context?.plan===start.plan &&
          h.context.phase==="opening" && h.missing.includes(e.key));
        const end=hold && events.find(h=>h.type==="hold-end" && h.holdId===hold.id);
        return {key:e.key,clips:e.clips,firstMs:e.firstMs,
          stateAtFirstPlan:stateAt(start.scene,e.key,first.start),
          stateAtIndividualPlan:stateAt(start.scene,e.key,plan.start),
          openingHoldMs:hold && end?Math.round((end.end-hold.start)*10)/10:0};
      })};
  });
}
function checkBatch(name,scene,combatants,batch,recorded=null) {
  const events=orderedBatch(batch,batch.battle_id);
  assert.equal(events.length,batch.events.length);assert.ok(events.length>0 && events.length<=256);
  // This is the exact scene initialization and input shape used by delivery.
  // Only reconcile changes roster; play does not, and reconcile follows the batch.
  const roster=actorLayout({combatants}).map(a=>({...a,alive:a.alive??true}));
  const inputs=events.map(event=>({scene,actors:roster,event}));
  const before=hash(JSON.stringify(inputs));
  const early=inputs.map(input=>project(input));
  // The batch adapter must match the independently constructed sequential plans.
  const prepared=projectBatch(inputs,input=>{const projection=project(input);
    return {projection,duration:projection.duration,dispose(){}};},
    plan=>requirements(plan.projection));
  assert.ok(prepared);
  for (let i=0;i<prepared.length;i++) {
    assert.equal(prepared[i].event,inputs[i]);
    assert.ok(sameResourceUses(prepared[i].uses,requirements(early[i])));
  }
  const sequential=[];
  for (const input of inputs) sequential.push(project(input,true));
  assert.deepEqual(early,sequential);
  assert.equal(hash(JSON.stringify(inputs)),before,"Projection mutated input");
  // Cancellation disposes the temporary plan without a queue or resource lease.
  assert.deepEqual(project(inputs[0],false,true),early[0]);
  const rows=events.map((event,i)=>({eventId:event.event_id,sequence:event.sequence,event,
    ...early[i],equivalent:true}));
  let traceComparison=null;
  if (recorded) {
    const starts=recorded.resources.events.filter(e=>e.type==="playback-start" && e.at>=recorded.input);
    const comparisons=rows.map((row,i)=>{
      const s=starts[i];
      if (!s) return {eventId:row.eventId,match:false,reason:"missing playback start"};
      const actual=recorded.resources.events.filter(e=>e.type==="plan-resource" && e.scene===s.scene && e.plan===s.plan)
        .map(e=>[e.key,e.firstMs]).sort(([a],[b])=>a.localeCompare(b));
      const expected=digestUses(row.uses);
      return {eventId:row.eventId,plan:s.plan,eventTypeMatch:s.eventType===row.event.event_type,
        match:s.eventType===row.event.event_type && JSON.stringify(actual)===JSON.stringify(expected),
        expected,actual};
    });
    traceComparison={playbackStarts:starts.length,comparisons,
      opening:openingEvidence(recorded,starts,rows),
      batchArrival:"Not timestamped; after input and before first plan construction.",
      match:starts.length===rows.length && comparisons.every(x=>x.match)};
  }
  return {name,scene,batchId:batch.batch_id,battleId:batch.battle_id,roster,rows,traceComparison};
}
try {
  const fixtures=await json(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json"));
  const catalog=await json(path.join(root,"web/play/woodland/catalog.json"));
  const results=fixtures.inputs.filter(x=>x.batch).map(x=>checkBatch(x.name,catalog.battleScenes[x.node],x.combatants,x.batch));
  let captured=null;
  if (traceArg) {
    const raw=await readFile(traceArg),trace=JSON.parse(gunzipSync(raw));
    for (const [name,expected] of Object.entries(trace.proof)) assert.equal(files[name],expected,`Trace proof: ${name}`);
    assert.equal(hash(assetBytes),trace.overlayAssets,"Trace encoded-asset overlay");
    captured={traceSha256:hash(raw),...checkBatch("captured-goblin-lord",trace.sceneId,trace.initialCombatants,trace.batch,trace)};
  }
  const result={schema:1,proof:files,overlaySha256:hash(assetBytes),fixtureSha256:hash(await readFile(path.join(root,
    "presentation/tests/fixtures/browser-reference.inputs.json"))),fixtures:results,captured,
    limitations:["Sequential reference follows the current fixed roster until reconciliation; changed rosters or scenes invalidate it.",
      "Only evaluator metadata is compared. No rendering, scheduling, leases or gameplay execution occur.",
      "Early projection has transient WASM plan allocations; runtime cost and feasible admission are not qualified."]};
  const text=JSON.stringify(result,null,2)+"\n";
  if (out) await writeFile(out,text);else process.stdout.write(text);
  if (captured && !captured.traceComparison.match) process.exitCode=1;
} finally {m._dd_release_bundle(handle);}
