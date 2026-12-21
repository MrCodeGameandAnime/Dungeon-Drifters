import test from "node:test";
import assert from "node:assert/strict";
import {DeadlineQueue,firstUseNeeds} from "../web/play/woodland/deadline_schedule.mjs";
import {selectPresentationUses} from "../web/play/woodland/presentation_delivery.mjs";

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

const use=(key,bytes,first,transientBytes=0)=>({key,bytes,first,transientBytes});
const choose=(queue,uses,policy="deadline")=>selectPresentationUses(uses,new Set(["visible"]),
  {policy,budget:queue.budget,origin:100,elapsed:0,queue});
const lease=(queue,n)=>queue.acquire({...n,priority:0,deadline:0});

test("an increased hard budget can retain the exact original absolute soft gate",()=>{
  const MiB=1024*1024,softLimit=256*MiB*.72;
  assert.equal(softLimit,193273528.32);
  const uses=[use("visible",Math.floor(softLimit),0),use("next",1,900)];
  const select=budget=>selectPresentationUses(uses,new Set(["visible"]),
    {policy:"visible",budget,softLimit,origin:0,elapsed:0,queue:null});
  assert.deepEqual(select(256*MiB).selected.map(n=>n.key),["visible"]);
  assert.deepEqual(select(512*MiB).selected,select(256*MiB).selected);
  uses[0].bytes--;assert.deepEqual(select(512*MiB).selected.map(n=>n.key),["visible","next"]);
});

test("only the earliest imminent use requiring an exception may cross the soft gate",()=>{
  const queue=new DeadlineQueue({budget:100,load:async key=>key});
  const uses=[use("visible",60,0),use("first",25,200,10),use("second",10,300)];
  const result=choose(queue,uses);
  assert.deepEqual(result.selected.map(n=>n.key),["visible","first"]);
  assert.equal(result.selected[1].priority,1);assert.equal(result.decision.reason,"bypass");
  assert.equal(result.decision.room.required,95);assert.equal(queue.bytes,0);
  assert.deepEqual(choose(queue,uses,"visible").selected.map(n=>n.key),["visible","second"]);
  assert.deepEqual(choose(queue,[use("visible",60,0),use("first",25,751)]).selected.map(n=>n.key),["visible"]);
  const earlierFits=choose(queue,[use("visible",60,0),use("first",10,100),use("second",15,200)]);
  assert.deepEqual(earlierFits.selected.map(n=>n.key),["visible","first","second"]);
  assert.equal(earlierFits.decision.key,"second");assert.equal(earlierFits.decision.reason,"bypass");
  assert.equal(earlierFits.decision.room.required,85);queue.dispose();
});

test("hard budget includes outgoing leases and temporary work without eviction",async()=>{
  const freed=[],queue=new DeadlineQueue({budget:100,load:async key=>key,release:key=>freed.push(key)});
  const visible=use("visible",60,0),outgoing=use("outgoing",40,0);
  const a=lease(queue,visible),b=lease(queue,outgoing);await Promise.all([a.ready,b.ready]);
  const result=choose(queue,[visible,use("first",25,200,10)]);
  assert.equal(result.decision.reason,"hard-budget");assert.equal(result.decision.room.required,135);
  assert.deepEqual(result.selected.map(n=>n.key),["visible"]);
  assert.equal(queue.bytes,100);assert.deepEqual(freed,[]);assert.equal(queue.evict("outgoing"),false);
  a.release();b.release();queue.dispose();
});

test("bypass can reclaim only unpinned sheets and preserves visible and outgoing ownership",async()=>{
  const freed=[],queue=new DeadlineQueue({budget:100,load:async key=>key,release:key=>freed.push(key)});
  const visible=use("visible",40,0),outgoing=use("outgoing",10,0),cache=use("cache",30,0);
  const a=lease(queue,visible),b=lease(queue,outgoing),c=lease(queue,cache);
  await Promise.all([a.ready,b.ready,c.ready]);c.release();
  const result=choose(queue,[visible,use("first",40,200,10)]);
  assert.equal(result.decision.reason,"bypass");assert.equal(result.decision.room.reclaimable,30);
  assert.equal(result.decision.room.required,100);assert.deepEqual(freed,[]);
  const next=lease(queue,result.selected[1]);await next.ready;
  assert.deepEqual(freed,["cache"]);assert.equal(queue.evict("visible"),false);
  assert.equal(queue.evict("outgoing"),false);assert.ok(queue.peak<=100);
  next.release();a.release();b.release();queue.dispose();
});

test("preparation room counts in-flight scratch and frame reservations",async()=>{
  let finish;const queue=new DeadlineQueue({budget:100,load:()=>new Promise(resolve=>{finish=resolve;})});
  const loading=lease(queue,use("loading",20,0,30));await new Promise(resolve=>setImmediate(resolve));
  const releaseFrame=queue.reserve(15);
  const room=queue.preparationRoom([use("next",30,200,10)]);
  assert.equal(room.required,105);assert.equal(room.fits,false);
  loading.release();assert.equal(queue.preparationRoom([use("next",30,200,10)]).fits,false);
  finish("loading");await assert.rejects(loading.ready,/cancelled/);
  releaseFrame();queue.dispose();
});
