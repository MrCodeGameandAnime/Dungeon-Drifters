import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {gunzipSync} from "node:zlib";
import {auditPreparation} from "./p3_admission_audit.mjs";

test("reconstructs a soft rejection without treating reclaimable bytes as pinned",()=>{
  const e=(type,extra={})=>({type,scene:0,...extra});
  const trace={input:0,resources:{omitted:0,events:[
    e("scene-create",{id:0}),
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

function fixture(events) {
  return {input:0,resources:{omitted:0,events:[{type:"scene-create",scene:0},...events]
    .map((e,id)=>({scene:0,at:id,id,...e}))}};
}
const request=(key,request,bytes,transientBytes=0)=>({type:"queue-request",key,request,bytes,transientBytes});
const event=(type,key,request,extra={})=>({type,key,request,...extra});

test("distinguishes ready shared, unleased, active, queued, absent and unknown",()=>{
  const trace=fixture([
    request("a",1,200000000),event("queue-lease-acquire","a",1,{lease:1,priority:0}),
    event("queue-admitted","a",1),{type:"queue-reservation",total:200000000},event("queue-load-settled","a",1),
    request("b",2,10000000),event("queue-lease-acquire","b",2,{lease:2,priority:1}),
    event("queue-admitted","b",2),{type:"queue-reservation",total:210000000},event("queue-load-settled","b",2),
    event("queue-lease-release","b",2,{lease:2}),
    request("c",3,20000000,2000000),event("queue-lease-acquire","c",3,{lease:3,priority:0}),
    event("queue-admitted","c",3),{type:"queue-reservation",total:232000000},
    request("d",4,30000000,1000000),event("queue-lease-acquire","d",4,{lease:4,priority:2}),
    {type:"batch-stage",eventId:"next",accepted:false,keys:["a","b","c","d","e","unknown"]},
    request("e",5,40000000,2000000)
  ]);
  const {errors,results:[r]}=auditPreparation(trace);
  assert.deepEqual(errors,[]);
  assert.deepEqual(r.resources.map(x=>x.category),["ready-leased","ready-unleased","active-reserved","queued","absent","unknown"]);
  assert.equal(r.additional,73000000);
  assert.equal(r.resources[1].newlyProtectedBytes,10000000);
  assert.equal(r.resources[0].leases[0].priority,0);
  assert.equal(r.known,false);
  assert.equal(r.candidateAdmits,false);
});

test("records stage-only windows and competing demand in trace order",()=>{
  const trace=fixture([
    request("a",1,200000000),event("queue-lease-acquire","a",1,{lease:1,priority:0}),
    event("queue-admitted","a",1),{type:"queue-reservation",total:200000000},event("queue-load-settled","a",1),
    {type:"batch-stage",eventId:"next",accepted:false,keys:["a"]},
    event("queue-lease-release","a",1,{lease:1}),request("b",2,1000000),
    event("queue-wait","b",2,{priority:0,reason:"memory"}),event("queue-admitted","b",2,{priority:0}),
    {type:"batch-stage",eventId:"later",accepted:true,keys:[]}
  ]);
  const {errors,results:[r]}=auditPreparation(trace);
  assert.deepEqual(errors,[]);
  assert.equal(r.candidateAdmits,true);
  assert.equal(r.resources[0].leases[0].released.id,7);
  assert.deepEqual(r.resources[0].hypotheticalStageOnly.map(w=>[w.start.id,w.end.id,w.competing.admissions,w.competing.memoryWaits]),[[7,11,1,1]]);
});

test("does not infer sharing from zero allocation or conflicting costs",()=>{
  const trace=fixture([
    request("a",1,200000000),event("queue-admitted","a",1),
    {type:"queue-reservation",total:200000000},event("queue-load-settled","a",1),
    {type:"batch-stage",eventId:"next",accepted:false,keys:["a"]},
    request("a",2,200000001)
  ]);
  let r=auditPreparation(trace);
  assert.equal(r.results[0].resources[0].category,"unknown");
  assert.equal(r.results[0].candidateAdmits,false);
  assert.match(r.errors[0],/Conflicting cost/);
  trace.resources.events.pop();
  r=auditPreparation(trace);
  assert.equal(r.results[0].additional,0);
  assert.equal(r.results[0].resources[0].category,"ready-unleased");
  assert.equal(r.results[0].candidateAdmits,false);
});

test("sharing never bypasses the hard budget",()=>{
  const trace=fixture([
    request("a",1,200000000),event("queue-lease-acquire","a",1,{lease:1,priority:0}),
    event("queue-admitted","a",1),{type:"queue-reservation",total:600000000},event("queue-load-settled","a",1),
    {type:"batch-stage",eventId:"next",accepted:false,keys:["a"]}
  ]);
  const {results:[r]}=auditPreparation(trace);
  assert.equal(r.allShared,true);
  assert.equal(r.inferred,"hard-budget");
  assert.equal(r.candidateAdmits,false);
});

test("retained reconstruction matches the trace and the three selected stages",()=>{
  const base=new URL("../../docs/current/native/p6-r4-evidence/",import.meta.url);
  const trace=JSON.parse(gunzipSync(readFileSync(new URL("p3-browser-verification-trace.json.gz",base))));
  const recorded=JSON.parse(readFileSync(new URL("p3-admission-reconstruction.json",base),"utf8"));
  const actual=auditPreparation(trace);
  assert.deepEqual(actual,recorded);
  assert.deepEqual(actual.errors,[]);
  assert.deepEqual(actual.results.map(r=>[r.resources.filter(x=>x.category==="ready-leased").length,
    r.resources.filter(x=>x.category==="ready-unleased").length,
    r.resources.filter(x=>x.category==="absent").length,r.candidateAdmits]),[[7,1,0,false],[6,2,0,false],[7,0,1,false]]);
});
