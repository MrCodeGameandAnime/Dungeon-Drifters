import test from "node:test";
import assert from "node:assert/strict";
import {projectBatch,sameResourceUses} from "../web/play/woodland/batch_projection.mjs";

const use=(key,first=0)=>({key,bytes:8,transientBytes:2,first});
test("resolved events are projected in order without advancing or retaining plans",()=>{
  const events=[{uses:[use("a")]},{uses:[use("b",7)]}],closed=[];
  const rows=projectBatch(events,event=>({event,duration:10,advance(){throw Error("not playback");},
    dispose(){closed.push(event);}}),plan=>plan.event.uses);
  assert.deepEqual(closed,events);assert.equal(rows[0].event,events[0]);
  assert.notEqual(rows[0].uses[0],events[0].uses[0]);
  assert.equal(sameResourceUses(rows[1].uses,events[1].uses),true);
  assert.equal(sameResourceUses(rows[1].uses,[use("b",8)]),false);
});
test("failed and oversized projections dispose every acquired plan",()=>{
  let disposed=0;
  const create=()=>({duration:10,dispose(){disposed++;}});
  assert.equal(projectBatch([1,2],create,()=>{throw Error("invalid");}),null);
  assert.equal(disposed,1);
  assert.equal(projectBatch([1],create,()=>Array(8193).fill(use("x"))),null);
  assert.equal(disposed,2);assert.equal(projectBatch(Array(257).fill(0),create,()=>[]),null);
  assert.equal(disposed,2);
  for (const uses of [[use("a",-1)],[use("a",11)],[use("a"),use("a")],
    [use("a",7),use("b",2)],[{...use("a"),bytes:0}]])
    assert.equal(projectBatch([1],create,()=>uses),null);
  assert.equal(disposed,7);
});
