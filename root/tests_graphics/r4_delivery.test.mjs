import test from "node:test";
import assert from "node:assert/strict";
import {DeadlineQueue,firstUseNeeds} from "../web/play/woodland/deadline_schedule.mjs";

test("first-use scheduling preserves sub-frame evaluator boundaries",()=>{
  const plan={duration:500,clipUses:()=>[{clip:"scene",firstMs:0},{clip:"flash",firstMs:7}]};
  assert.deepEqual(firstUseNeeds(plan,()=>8,100,2),[
    {key:"scene",bytes:8,priority:0,deadline:100},
    {key:"flash",bytes:8,priority:1,deadline:103.5}]);
  assert.throws(()=>firstUseNeeds(plan,()=>8,100,0),/horizon/);
});

test("cancelled publication cannot invalidate another consumer or exceed budget",async()=>{
  const pending=new Map(), freed=[];
  const queue=new DeadlineQueue({budget:16,workers:2,load:(key,signal)=>new Promise(resolve=>{
    pending.set(key,{resolve,signal});
  }),release:(key,value)=>freed.push([key,value])});
  const need=key=>({key,bytes:8,priority:0,deadline:0});
  const a=queue.acquire(need("a")), shared=queue.acquire(need("a")), b=queue.acquire(need("b"));
  await new Promise(resolve=>setImmediate(resolve));
  a.release(); b.release(); assert.equal(pending.get("b").signal.aborted,true);
  pending.get("a").resolve("A"); pending.get("b").resolve("B");
  assert.equal(await shared.ready,"A"); await assert.rejects(b.ready,/cancelled/);
  shared.release(); queue.dispose(); await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(freed.sort(),[["a","A"],["b","B"]]);
  assert.equal(queue.bytes,0); assert.ok(queue.peak<=16);
});
