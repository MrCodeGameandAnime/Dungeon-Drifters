// Offline replay of frozen selector snapshots. Never schedules or acquires resources.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {gunzipSync} from "node:zlib";
import {DeadlineQueue} from "../web/play/woodland/deadline_schedule.mjs";
import {selectPresentationUses} from "../web/play/woodland/presentation_delivery.mjs";
import {createSelectionTrace} from "../web/play/woodland/presentation_client.mjs";

const [traceArg,proofArg,assetsArg,out]=process.argv.slice(2);
if (!traceArg || !proofArg || !assetsArg) throw Error("Usage: <trace.gz> <proof> <assets.json> [output.json]");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const revision="e05f09535de3013b225b093399411c071504ccac";
const hash=b=>createHash("sha256").update(b).digest("hex");
const raw=await readFile(traceArg),trace=JSON.parse(gunzipSync(raw));
const previous=JSON.parse(await readFile(path.join(root,"../docs/current/native/p6-r4-evidence/selection-diagnostic-analysis.json"),"utf8"));
assert.equal(hash(raw),previous.traceSha256);
for (const [name,expected] of Object.entries(trace.source)) {
  const bytes=execFileSync("git",["show",`${revision}:root/${name}`],{cwd:root});
  assert.equal(hash(bytes),expected,`Historical source ${name}`);
}
const proof=path.resolve(proofArg),assetsBytes=await readFile(assetsArg),assets=JSON.parse(assetsBytes);
assert.equal(hash(assetsBytes),trace.overlayAssets);
for (const [name,expected] of Object.entries(trace.proof))
  assert.equal(hash(await readFile(path.join(proof,name))),expected,`Proof ${name}`);
const bundle=JSON.parse(await readFile(path.join(proof,"bundle.json"),"utf8"));
const hit=trace.resources.events.find(e=>e.type==="plan-resource" && e.plan===4 && e.clips.includes("branoc-hit"));
assert.ok(hit);
const resources=trace.resources.events.filter(e=>e.type==="plan-resource" && e.scene===hit.scene && e.plan===4);
const catalog=new Map(resources.map(e=>{
  const clip=e.clips[0],spec=bundle.clips[clip],asset=assets[clip];
  assert.equal(asset.sha256,e.key);assert.equal(spec.sha256,e.key);
  const [w,h]=spec.image_size;
  return [e.key,{clips:e.clips,bytes:8*w*h+asset.encoded_bytes+65536,
    temporary:4*w*h+2*asset.encoded_bytes+65536}];
}));
const rows=[];
for (const row of trace.selection.invocations) {
  const hitDecision=row.decisions.find(d=>d.key===hit.key);
  const consumer=row.decisions.find(d=>d.consumedMarker);
  if (hitDecision?.reason!=="soft-skip" || !hitDecision.near || consumer?.reason!=="normal") continue;
  const original=[...row.order.filter(k=>row.visible.includes(k)),
    ...row.decisions.filter(d=>d.reason==="normal" || d.reason==="bypass").map(d=>d.key)];
  const uses=row.decisions.map(d=>({key:d.key,first:d.first,bytes:catalog.get(d.key).bytes,
    transientBytes:catalog.get(d.key).temporary}));
  const entries=new Map(row.queue.map(e=>[e.key,{...e,transientBytes:e.temporary,
    refs:new Map(Array.from({length:e.refs},(_,i)=>[i,e.priorities[i]??{priority:2,deadline:null}]))}]));
  const queue={closed:row.closed,entries,bytes:row.charged,budget:row.budget,
    preparationRoom(needs){return DeadlineQueue.prototype.preparationRoom.call(this,needs);}};
  const observer=createSelectionTrace();
  const result=selectPresentationUses(uses,new Set(row.visible),{policy:row.policy,budget:row.budget,
    softLimit:row.softLimit,origin:row.origin,elapsed:row.elapsed,queue,observer,context:row.context});
  const decisions=observer.snapshot().invocations[0].decisions;
  const attempted=decisions.filter(d=>d.room),hitResult=decisions.find(d=>d.key===hit.key);
  const corrected=result.selected.map(n=>n.key),removed=original.filter(k=>!corrected.includes(k));
  const added=corrected.filter(k=>!original.includes(k)),room=hitResult.room;
  rows.push({invocation:row.id,elapsedMs:row.elapsed,leadMs:hitDecision.lead,
    originalConsumer:consumer.key,originalSelected:original,correctedSelected:corrected,
    hitReason:hitResult.reason,hitAttempted:!!room,preview:room,previewAttempts:attempted.length,
    projectedLogicalBytes:room?.required??null,hardBudgetHeadroom:room?.required==null?null:row.budget-room.required,
    beforeReclaimBytes:room?.additional==null?null:room.charged+room.additional,added,removed,
    unexpected:removed.length>0 || added.some(k=>k!==hit.key) || attempted.length>1 || !room?.fits});
}
assert.equal(rows.length,43,"Historical affected snapshot count");
const result={schema:1,sourceRevision:revision,traceSha256:hash(raw),overlaySha256:trace.overlayAssets,
  hit:hit.key,resources:Object.fromEntries(catalog),summary:{snapshots:rows.length,
    hitAttempted:rows.filter(r=>r.hitAttempted).length,hitFits:rows.filter(r=>r.preview?.fits).length,
    displaced:rows.filter(r=>r.removed.length).length,unexpected:rows.filter(r=>r.unexpected).length,
    minHeadroom:Math.min(...rows.map(r=>r.hardBudgetHeadroom??0)),
    maxHeadroom:Math.max(...rows.map(r=>r.hardBudgetHeadroom??0))},rows,
  limitation:"Independent frozen snapshots only; no evolving queue, lease, eviction or live timing simulation."};
const text=JSON.stringify(result,null,2)+"\n";
if (out) await writeFile(out,text);else process.stdout.write(text);
if (result.summary.unexpected || result.summary.hitFits!==rows.length) process.exitCode=1;
