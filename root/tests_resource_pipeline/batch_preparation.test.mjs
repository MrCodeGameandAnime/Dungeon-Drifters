import test from "node:test";
import assert from "node:assert/strict";
import {DeadlineQueue} from "../web/play/resources/deadline_queue.mjs";
import {BatchPreparation} from "../web/play/resources/batch_preparation.mjs";

const need=(key,bytes=8,first=0)=>({key,bytes,transientBytes:2,first});
const flush=async()=>{for (let i=0;i<10;i++) await Promise.resolve();};

test("preparation uses relative times until an origin exists and releases shared leases",async()=>{
  const queue=new DeadlineQueue({budget:64,load:async key=>key});
  const prep=new BatchPreparation(queue);
  const live=queue.acquire({key:"a",bytes:8,transientBytes:2,priority:0,deadline:1});
  await live.ready;
  assert.equal(prep.stage([need("a",8,7),need("a",8,3),need("b")]),true);
  await flush();
  assert.deepEqual([...queue.entries.get("a").refs.values()].map(r=>r.deadline),[1,Infinity]);
  prep.clear();assert.equal(queue.entries.get("a").refs.size,1);
  assert.equal(prep.stage([need("b",8,7)],{origin:100}),true);
  assert.equal([...queue.entries.get("b").refs.values()][0].deadline,107);
  prep.dispose();live.release();queue.dispose();await flush();assert.equal(queue.bytes,0);
});

test("invalid or over-budget preparation leaves no leases or new work",async()=>{
  const queue=new DeadlineQueue({budget:20,load:async key=>key});
  const prep=new BatchPreparation(queue);
  for (const [needs,options] of [
    [[need("a"),need("a",9)],{}],[[need("a"),need("b")],{softLimit:12}],
    [[need("a",30)],{}],[[need("a",8,-1)],{}],[[need("a")],{origin:NaN}]
  ]) {
    assert.equal(prep.stage(needs,options),false);
    assert.equal(queue.entries.size,0);
  }
  queue.dispose();await flush();assert.equal(queue.bytes,0);
});

test("cancellation releases in-flight work without invalidating another owner",async()=>{
  const pending=new Map(),queue=new DeadlineQueue({budget:40,load:(key,signal)=>
    new Promise(resolve=>pending.set(key,{resolve,signal}))});
  const prep=new BatchPreparation(queue);
  assert.equal(prep.stage([need("a")]),true);await flush();
  const other=queue.acquire({key:"a",bytes:8,transientBytes:2,priority:0,deadline:0});
  pending.get("a").resolve("a");assert.equal(await other.ready,"a");await flush();
  assert.equal(prep.stage([need("b")]),true);await flush();
  prep.clear();assert.equal(pending.get("a").signal.aborted,false);
  assert.equal(pending.get("b").signal.aborted,true);
  pending.get("b").resolve("b");
  assert.equal(await other.ready,"a");other.release();queue.dispose();await flush();
  assert.equal(queue.bytes,0);
});
