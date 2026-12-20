import test from "node:test";
import assert from "node:assert/strict";
import {DeadlineQueue, planNeeds} from "../web/play/woodland/deadline_schedule.mjs";

const flush=async()=>{for(let i=0;i<10;i++) await Promise.resolve();};
function fixture(budget=100) {
  let time=0; const started=[], pending=new Map(), freed=[];
  const queue=new DeadlineQueue({budget,now:()=>time,estimate:()=>3,
    load:(key,signal)=>new Promise((resolve,reject)=>{
      started.push(key);pending.set(key,{resolve,reject,signal});
    }),release:key=>freed.push(key)});
  return {queue,started,pending,freed,tick:n=>{time+=n;},done:async key=>{pending.get(key).resolve(key);await flush();}};
}
const need=(key,priority,deadline=0,bytes=10)=>({key,priority,deadline,bytes});

test("late impact cannot block first pose; a missing first pose never resolves ready",async()=>{
  const f=fixture();
  const late=f.queue.acquire(need("impact",1,1540)), first=f.queue.acquire(need("pose",0));
  let ready=false;first.ready.then(()=>{ready=true;});
  await flush();assert.deepEqual(f.started,["pose","impact"]);assert.equal(ready,false);
  await f.done("pose");assert.equal(ready,true);assert.equal(f.pending.get("impact").signal.aborted,false);
  first.release();late.release();await f.done("impact");f.queue.dispose();
});

test("shared leases, wrong predictions and immediate input preserve urgent work",async()=>{
  const f=fixture();
  const a=f.queue.acquire(need("shared",1,100)), b=f.queue.acquire(need("shared",0));
  const wrong=f.queue.acquire(need("wrong",2,Infinity));wrong.release();a.release();
  await flush();assert.deepEqual(f.started,["shared"]);assert.equal(f.pending.get("shared").signal.aborted,false);
  await f.done("shared");assert.equal(await b.ready,"shared");b.release();f.queue.dispose();
  assert.deepEqual(f.freed,["shared"]);
});

test("cancelled non-preemptible work stays charged until completion; eviction is unpinned only",async()=>{
  const f=fixture(20);
  const old=f.queue.acquire(need("old",0,0,20));await flush();old.release();
  const next=f.queue.acquire(need("next",0,0,20));await flush();
  assert.equal(f.pending.get("old").signal.aborted,true);assert.deepEqual(f.started,["old"]);
  await f.done("old");assert.deepEqual(f.started,["old","next"]);
  await f.done("next");await next.ready;next.release();
  const last=f.queue.acquire(need("last",0,0,20));await flush();assert.ok(f.freed.includes("next"));
  await f.done("last");last.release();f.queue.dispose();assert.ok(f.queue.peak<=20);
});

test("frame reservations share the budget and only unpinned sheets can be evicted",async()=>{
  const freed=[], queue=new DeadlineQueue({budget:16,load:async key=>key,release:key=>freed.push(key)});
  const sheet=queue.acquire(need("sheet",0,0,8));await sheet.ready;
  assert.equal(queue.evict("sheet"),false);
  const release=queue.reserve(8);assert.ok(release);assert.equal(queue.bytes,16);
  assert.equal(queue.reserve(1),null);
  sheet.release();assert.equal(queue.evict("sheet"),true);assert.equal(queue.bytes,8);
  release();release();assert.equal(queue.bytes,0);assert.equal(queue.peak,16);
  assert.deepEqual(freed,["sheet"]);queue.dispose();
});

test("decode scratch stays charged until the load settles, including cancellation",async()=>{
  const f=fixture(30), demand={...need("first",0,0,10),transientBytes:15};
  const first=f.queue.acquire(demand);await flush();assert.equal(f.queue.bytes,25);
  first.release();assert.equal(f.queue.bytes,25);
  const next=f.queue.acquire({...need("next",0,0,10),transientBytes:15});
  await flush();assert.deepEqual(f.started,["first"]);
  await f.done("first");assert.deepEqual(f.started,["first","next"]);
  await f.done("next");await next.ready;assert.equal(f.queue.bytes,10);
  next.release();f.queue.dispose();assert.equal(f.queue.bytes,0);assert.equal(f.queue.peak,25);
});

test("plan changes, terminal seeks and speed preserve evaluator-owned identities",()=>{
  const plan={duration:32,requiredClips:()=>["idle","impact","possible"],
    sample:t=>[{clip:t<16?"idle":"impact"}]};
  const result=planNeeds(plan,()=>10,{speed:4});
  assert.deepEqual(result,[need("idle",0,0),need("impact",1,4),need("possible",2,Infinity)]);
  assert.throws(()=>planNeeds({...plan,sample:()=>[{clip:"foreign"}]},()=>10));
  assert.throws(()=>planNeeds({...plan,duration:30001},()=>10));
});
