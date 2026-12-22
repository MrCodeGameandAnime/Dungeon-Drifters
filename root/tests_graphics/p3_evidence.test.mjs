import test from "node:test";
import assert from "node:assert/strict";
import {analyzeP3} from "./p3_evidence.mjs";

function fixture() {
  const e=(type,at,extra={})=>({type,at,scene:1,...extra});
  return {input:0,batch:{events:[{event_id:"a",sequence:1},{event_id:"b",sequence:2}]},
    ownership:{issues:[]},presentation:{events:[{type:"first-pose",at:3},{type:"complete",at:5},{type:"complete",at:9}]},
    resources:{events:[e("batch-available",1),e("batch-projected",2,{accepted:true,rows:[
      {eventId:"a",uses:[]},{eventId:"b",uses:[{key:"x",first:0}]}]}),
      e("playback-start",3,{eventId:"a",plan:1}),e("queue-request",4,{key:"x",request:7}),
      e("queue-admitted",5,{key:"x",request:7}),e("batch-stage",6,{eventId:"b",accepted:true,keys:["x"]}),
      e("queue-load-settled",7,{key:"x",request:7}),e("batch-release",8,{eventId:"b"}),
      e("playback-start",8,{eventId:"b",plan:2})]}};
}
test("P3 evidence distinguishes projection, admission and readiness",()=>{
  const row=fixture(),result=analyzeP3(row,row.batch);assert.deepEqual(result.failures,[]);
  assert.equal(result.stages[0].resources[0].admissionMs,5);
  assert.equal(result.stages[0].resources[0].preparedMs,7);
});
test("missing, late, or unreleased staging cannot qualify",()=>{
  for (const change of [r=>r.resources.events.splice(5,1),r=>r.resources.events[5].at=10,
    r=>r.resources.events.splice(7,1),r=>r.batch.events.reverse().pop()]) {
    const row=fixture(),reference=structuredClone(row.batch);change(row);
    assert.ok(analyzeP3(row,reference).failures.length);
  }
});
