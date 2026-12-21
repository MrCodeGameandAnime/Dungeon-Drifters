// Offline lease audit for the captured, nonlethal fixed-roster action only.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {pathToFileURL} from "node:url";
import {gunzipSync} from "node:zlib";
import {actorLayout} from "../web/play/woodland/projection.mjs";

const [traceArg,proofArg,assetsArg,out]=process.argv.slice(2);
if (!traceArg || !proofArg || !assetsArg) throw Error("Usage: <trace.gz> <proof> <assets.json> [output.json]");
const hash=b=>createHash("sha256").update(b).digest("hex"),raw=await readFile(traceArg);
const trace=JSON.parse(gunzipSync(raw)),proof=path.resolve(proofArg),assetBytes=await readFile(assetsArg);
assert.equal(hash(assetBytes),trace.overlayAssets);
for (const [name,expected] of Object.entries(trace.proof))
  assert.equal(hash(await readFile(path.join(proof,name))),expected,`Proof ${name}`);
const assets=JSON.parse(assetBytes),bundleBytes=await readFile(path.join(proof,"bundle.json"));
const bundle=JSON.parse(bundleBytes),clips=[];
for (const [clip,i] of Object.entries(bundle.indices.clips)) clips[i]=clip;
assert.ok(trace.initialCombatants.every(a=>a.alive));
assert.ok(trace.batch.events.every(e=>e.event_type==="damage" && e.outcomes.length===0),
  "Roster stability is only inferred for this nonlethal damage-only batch");
const {default:createModule}=await import(pathToFileURL(path.join(proof,"present.mjs")).href);
const m=await createModule({wasmBinary:await readFile(path.join(proof,"present.wasm"))});
function withBytes(bytes,fn) {
  const ptr=m._malloc(bytes.length||1);assert.ok(ptr);
  try {m.HEAPU8.set(bytes,ptr);return fn(ptr);} finally {m._free(ptr);}
}
const handle=withBytes(bundleBytes,p=>m._dd_load(p,bundleBytes.length));assert.ok(handle);
let plan=0,packet=0,need=0;
try {
  const input=new TextEncoder().encode(JSON.stringify({scene:trace.sceneId,
    actors:actorLayout({combatants:trace.initialCombatants}).map(a=>({...a,alive:a.alive??true}))}));
  plan=withBytes(input,p=>m._dd_prepare(handle,p,input.length));assert.ok(plan);
  packet=m._malloc(56*128);need=m._malloc(4);assert.ok(packet && need);
  const count=m._dd_clip_uses(plan,packet,512,need);assert.ok(count>=0);
  const view=new DataView(m.HEAPU8.buffer),base=[];
  for (let i=0;i<count;i++) {
    const clip=clips[view.getUint32(packet+i*8,true)];assert.ok(assets[clip]);
    base.push({clip,key:assets[clip].sha256});
  }
  const events=trace.resources.events,scene=events.find(e=>e.type==="playback-start" && e.plan===4).scene;
  const live=new Map(),states=new Map(),charges=new Map(),errors=[];
  let lastTotal=null,frameBytes=0;
  for (const e of events.filter(e=>e.scene===scene)) {
    if (e.type==="queue-request") {
      states.set(e.request,"queued");charges.set(e.request,{resident:e.bytes,temporary:e.transientBytes});
    }
    if (e.type==="queue-admitted") states.set(e.request,"active");
    if (e.type==="queue-load-settled") states.set(e.request,e.cancelled?"closed":"ready");
    if (e.type==="queue-drop" || e.type==="queue-load-failed") states.set(e.request,"closed");
    if (e.type==="frame-reservation") frameBytes+=e.bytes;
    if (e.type==="frame-reservation-release") frameBytes-=e.bytes;
    if (Number.isSafeInteger(e.total) && ["queue-reservation","queue-temporary-release","queue-reservation-release",
      "queue-load-settled","queue-load-failed","frame-reservation","frame-reservation-release"].includes(e.type)) lastTotal=e.total;
    if (e.type==="queue-lease-acquire") {
      if (live.has(e.lease)) errors.push(`duplicate lease ${e.lease}`);
      live.set(e.lease,{key:e.key,request:e.request,priority:e.priority});
    }
    if (e.type==="queue-lease-release" && !live.delete(e.lease)) errors.push(`unmatched release ${e.lease}`);
  }
  const byKey=new Map();
  for (const l of live.values()) {
    const group=byKey.get(l.key)??[];group.push({...l,state:states.get(l.request)});byKey.set(l.key,group);
  }
  const expected=new Set(base.map(x=>x.key));
  const unexpected=[...byKey].filter(([key,leases])=>!expected.has(key) || leases.length!==2 ||
    leases.some(l=>l.priority!==0 || l.state!=="ready")).map(([key,leases])=>({key,leases}));
  const missing=[...expected].filter(key=>!byKey.has(key));
  let residentBytes=0,temporaryBytes=0,active=0,queued=0;
  for (const [id,state] of states) {
    const charge=charges.get(id);
    if (!charge) continue;
    if (state==="ready" || state==="active") residentBytes+=charge.resident;
    if (state==="active") {temporaryBytes+=charge.temporary;active++;}
    if (state==="queued") queued++;
  }
  const accounting={residentBytes,temporaryBytes,frameBytes,active,queued,lastTotal,
    reconciles:residentBytes+temporaryBytes+frameBytes===lastTotal};
  const result={schema:1,traceSha256:hash(raw),scene,base,live:[...byKey].map(([key,leases])=>({key,leases})),
    accounting,errors,unexpected,missing,match:!errors.length && !unexpected.length && !missing.length && accounting.reconciles,
    limitation:"Reconstructed trace leases compared with an offline idle plan under the inferred unchanged roster. " +
      "This is not a direct DOM/readiness snapshot; the live ready-state observer failed."};
  const text=JSON.stringify(result,null,2)+"\n";
  if (out) await writeFile(out,text);else process.stdout.write(text);
  if (!result.match) process.exitCode=1;
} finally {
  if (plan) m._dd_release_plan(plan);if (packet) m._free(packet);if (need) m._free(need);m._dd_release_bundle(handle);
}
