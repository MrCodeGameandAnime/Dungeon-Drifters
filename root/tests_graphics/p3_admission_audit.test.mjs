import test from "node:test";
import assert from "node:assert/strict";
import {auditPreparation} from "./p3_admission_audit.mjs";

test("reconstructs a soft rejection without treating reclaimable bytes as pinned",()=>{
  const e=(type,extra={})=>({type,scene:1,...extra});
  const trace={input:0,resources:{omitted:0,events:[
    e("queue-request",{key:"pinned",request:1,bytes:200000000,transientBytes:0}),
    e("queue-lease-acquire",{key:"pinned",request:1,lease:1}),
    e("queue-admitted",{key:"pinned",request:1}),e("queue-reservation",{total:200000000}),
    e("queue-load-settled",{key:"pinned",request:1}),
    e("queue-request",{key:"cache",request:2,bytes:10000000,transientBytes:0}),
    e("queue-lease-acquire",{key:"cache",request:2,lease:2}),e("queue-admitted",{key:"cache",request:2}),
    e("queue-reservation",{total:210000000}),e("queue-load-settled",{key:"cache",request:2}),
    e("queue-lease-release",{key:"cache",request:2,lease:2}),
    e("hold-end",{memory:{bytes:210000000}}),e("batch-stage",{at:5,eventId:"next",accepted:false,keys:["pinned"]})]}};
  const result=auditPreparation(trace);
  assert.deepEqual(result.errors,[]);
  assert.deepEqual(result.results.map(r=>[r.reclaimable,r.required,r.inferred]),[[10000000,200000000,"soft-limit"]]);
  trace.resources.events.at(-2).memory.bytes=1;
  assert.equal(auditPreparation(trace).errors.length,1);
});
