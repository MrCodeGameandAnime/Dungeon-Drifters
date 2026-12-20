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

test("diagnostics identify blocked admission and release without changing queue ownership",async()=>{
  const events=[], pending=new Map();
  const queue=new DeadlineQueue({budget:16,workers:2,now:()=>0,diagnostic:(type,row)=>events.push({type,...row}),
    load:key=>new Promise(resolve=>pending.set(key,resolve))});
  const need=key=>({key,bytes:8,transientBytes:8,priority:0,deadline:10});
  const a=queue.acquire(need("a")), b=queue.acquire(need("b"));
  await new Promise(resolve=>setImmediate(resolve));
  assert.ok(events.some(e=>e.type==="queue-wait" && e.key==="b" && e.reason==="memory"));
  pending.get("a")("A");await a.ready;a.release();
  await new Promise(resolve=>setImmediate(resolve));
  pending.get("b")("B");assert.equal(await b.ready,"B");b.release();queue.dispose();
  assert.ok(events.some(e=>e.type==="queue-wait-end" && e.key==="b"));
  assert.ok(events.some(e=>e.type==="queue-eviction-request" && e.key==="a"));
  assert.equal(queue.bytes,0);
});
