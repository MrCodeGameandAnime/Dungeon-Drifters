// Reconstruct the queue's read-only preparationRoom decision from a retained
// trace. This does not run a browser or change the scheduling policy.
import {readFile} from "node:fs/promises";
import {gunzipSync} from "node:zlib";
import {pathToFileURL} from "node:url";

export function auditPreparation(trace) {
  const events=trace.resources.events, sizes=new Map(), scenes=new Map(), results=[], errors=[];
  if (trace.resources.omitted) errors.push("Incomplete resource trace");
  for (const e of events) if (e.type==="queue-request") sizes.set(e.key,{bytes:e.bytes,temporary:e.transientBytes});
  const state=id=>{
    if (!scenes.has(id)) scenes.set(id,{bytes:0,entries:new Map()});
    return scenes.get(id);
  };
  for (const e of events) {
    if (e.scene==null) continue;
    const s=state(e.scene),current=()=>s.entries.get(e.key);
    const entry=current();
    if (e.type==="queue-request") s.entries.set(e.key,{request:e.request,state:"queued",bytes:e.bytes,
      temporary:e.transientBytes,leases:new Set()});
    else if (e.type==="queue-lease-acquire" && entry?.request===e.request) entry.leases.add(e.lease);
    else if (e.type==="queue-lease-release" && entry?.request===e.request) entry.leases.delete(e.lease);
    else if (e.type==="queue-admitted" && entry?.request===e.request) entry.state="active";
    else if (e.type==="queue-load-settled" && entry?.request===e.request && !e.cancelled) entry.state="ready";
    else if (["queue-drop","queue-load-failed"].includes(e.type) && entry?.request===e.request) s.entries.delete(e.key);
    if (["queue-reservation","queue-temporary-release","queue-reservation-release","queue-load-failed",
      "frame-reservation","frame-reservation-release"].includes(e.type)) s.bytes=e.total;
    if (e.type==="hold-end" && e.memory?.bytes!==s.bytes)
      errors.push(`Queue accounting differs from hold snapshot at ${e.id}`);
    if (e.type!=="batch-stage" || e.accepted) continue;
    const keys=new Set(e.keys),missing=[...keys].filter(key=>!sizes.has(key));
    if (missing.length) {errors.push(`Unknown resource sizes for ${e.eventId}`);continue;}
    let additional=0,reclaimable=0;
    for (const key of keys) {
      const resource=s.entries.get(key),size=sizes.get(key);
      if (!resource || resource.state==="queued") additional+=size.bytes+size.temporary;
    }
    for (const [key,resource] of s.entries)
      if (!keys.has(key) && resource.state==="ready" && !resource.leases.size) reclaimable+=resource.bytes;
    const required=s.bytes-reclaimable+additional,soft=256*1024*1024*.72,hard=512*1024*1024;
    results.push({eventId:e.eventId,afterInputMs:Math.round((e.at-trace.input)*10)/10,
      charged:s.bytes,reclaimable,additional,required,soft,hard,
      inferred:required>hard?"hard-budget":required>soft?"soft-limit":"unexplained"});
  }
  return {errors,results};
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const trace=JSON.parse(gunzipSync(await readFile(process.argv[2])));
  const result=auditPreparation(trace);
  console.log(JSON.stringify(result,null,2));
  if (result.errors.length || result.results.some(r=>r.inferred==="unexplained")) process.exitCode=1;
}
