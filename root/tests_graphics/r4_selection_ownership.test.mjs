// Exercise the test-only observer without starting a browser.
import assert from "node:assert/strict";
import test from "node:test";
import {readFile} from "node:fs/promises";
import vm from "node:vm";

const source=await readFile(new URL("./r4_browser_residency.mjs",import.meta.url),"utf8");
const begin=source.indexOf("// Checks run after playback.");
const end=source.indexOf("async function counterfactualChecks(page) {",begin);
assert.ok(begin>=0 && end>begin);
const helpers=vm.runInNewContext(source.slice(begin,end)+"\n({selectionOwnershipChecks,selectionOwnershipVerdict})",
  {clipDigests:{idle:"visible"}});
function fixture() {
  const request=(key,id,bytes,temporary)=>[
    {type:"queue-request",scene:5,key,request:id,bytes,transientBytes:temporary},
    {type:"queue-admitted",scene:5,key,request:id},
    {type:"queue-load-settled",scene:5,key,request:id,cancelled:false}];
  const resources={omitted:0,events:[{id:5,type:"scene-create"},...request("visible",1,10,4),...request("cache",2,3,2)]};
  const closed={closed:true,active:0,bytes:0,peak:0,budget:30,entries:new Map()};
  const queue={closed:false,active:0,bytes:13,peak:20,budget:30,entries:new Map([
    ["visible",{key:"visible",state:"ready",bytes:10,transientBytes:4,refs:new Map([[1,{priority:0}],[2,{priority:0}]])}],
    ["cache",{key:"cache",state:"ready",bytes:3,transientBytes:2,refs:new Map()}]])};
  const scene={dispose(){window.__r4QueueDisposals.push(
    {id:0,closed:true,active:0,bytes:0,entries:0},{id:1,closed:true,active:0,bytes:0,entries:0});}};
  const window={__r4WeakQueues:[{id:0,ref:new WeakRef(closed)},{id:1,ref:new WeakRef(queue)}],
    __r4WeakScenes:[new WeakRef(scene)],__r4QueueDisposals:[],
    __r4ExpectedScenes:new WeakMap([[queue,{scene:5,visible:[{key:"visible",bytes:10}]}]]),
    __ddR4ResourceTrace:{snapshot:()=>resources}};
  const document={querySelectorAll:()=>[{dataset:{clip:"idle"}}]};
  const check=vm.runInNewContext(source.slice(begin,end)+"\nselectionOwnershipChecks",
    {window,document,clipDigests:{idle:"visible"}});
  const page={async waitForFunction(fn){if (!fn()) throw Error("timeout");},async evaluate(fn,arg){return fn(arg);}};
  return {check,page,window,queue,closed,scene,resources,validate:helpers.selectionOwnershipVerdict};
}

test("direct snapshots validate projected resources and legitimate unleased cache",async()=>{
  const f=fixture(),snapshot=await f.check(f.page),v=f.validate(snapshot,f.resources);
  assert.equal(snapshot.errors.length,0);assert.equal(snapshot.ready[1].entries.length,2);
  assert.equal(v.observerFailures.length,0,JSON.stringify(v));assert.equal(v.runtimeFailures.length,0,JSON.stringify(v));
  assert.equal(v.observations[0].status,"observed-valid");assert.equal(v.observations[1].status,"observed-valid");
});

test("missing or collected handles are inconclusive even with valid disposal",async()=>{
  const f=fixture(),snapshot=await f.check(f.page);
  for (const value of [{id:0,unavailable:"missing handle"},{id:0,unavailable:"collected"},null]) {
    const copy=structuredClone(snapshot);
    if (value) copy.ready[0]=value;else copy.ready.shift();
    const verdict=f.validate(copy,f.resources);
    assert.ok(verdict.observerFailures.length);assert.equal(verdict.observations[0].status,"unavailable");
  }
  for (const ref of [null,{deref:()=>undefined}]) {
    const f=fixture();f.window.__r4WeakQueues[0].ref=ref;
    const observed=await f.check(f.page),verdict=f.validate(observed,f.resources);
    assert.ok(observed.ready[0].unavailable);assert.equal(verdict.observations[0].status,"unavailable");
    assert.ok(verdict.observerFailures.length);assert.equal(verdict.runtimeFailures.length,0);
  }
});

test("exact identities, states, multiplicities, cache and accounting are checked",async()=>{
  const f=fixture(),snapshot=await f.check(f.page);
  const changes=[
    s=>s.ready[1].entries.shift(),
    s=>s.ready[1].entries[0].key="wrong",
    s=>s.ready[1].entries[0].state="queued",
    s=>s.ready[1].entries[0].priorities=[0],
    s=>s.ready[1].entries[0].priorities=[0,1],
    s=>s.ready[1].entries[0].priorities=[0,0,0],
    s=>s.ready[1].entries[1].priorities=[0],
    s=>s.ready[1].entries.push({key:"extra",state:"ready",bytes:1,temporary:0,priorities:[]}),
    s=>s.ready[1].bytes++,
    s=>s.ready[1].active++,
    s=>s.ready[1].peak++ && (s.ready[1].peak=31),
    s=>s.ready[1].displayed=[],
  ];
  for (const change of changes) {
    const copy=structuredClone(snapshot);change(copy);
    const verdict=f.validate(copy,f.resources);
    assert.ok(verdict.runtimeFailures.length, String(change));
    assert.equal(verdict.observations[1].status,"observed-invalid");
  }
});

test("disposal IDs, incomplete traces and invalid evictions are distinguished",async()=>{
  const f=fixture(),snapshot=await f.check(f.page);
  for (const change of [s=>s.disposed.pop(),s=>s.disposed.push({...s.disposed[0]}),
    s=>s.disposed[0].id=9,s=>s.traceOmitted=1,s=>s.ready[1].projection=null]) {
    const copy=structuredClone(snapshot);change(copy);assert.ok(f.validate(copy,f.resources).observerFailures.length);
  }
  const copy=structuredClone(snapshot);copy.disposed[1].bytes=1;
  assert.ok(f.validate(copy,f.resources).runtimeFailures.length);
  const trace=structuredClone(f.resources);
  trace.events.push({type:"queue-lease-acquire",scene:5,lease:3,request:1},
    {type:"queue-eviction-request",scene:5,request:1,key:"visible",state:"ready"});
  const changed=structuredClone(snapshot);changed.traceEnd=trace.events.length;
  assert.ok(f.validate(changed,trace).runtimeFailures.some(s=>s.includes("invalid eviction")));
  trace.events.push({type:"queue-reservation",scene:5,total:31});changed.traceEnd=trace.events.length;
  assert.ok(f.validate(changed,trace).runtimeFailures.some(s=>s.includes("exceeds budget")));
});

test("observer reports failures without hiding disposal",async()=>{
  const f=fixture();f.window.__r4WeakQueues[0].ref={deref(){throw Error("unavailable");}};
  const result=await f.check(f.page);
  assert.equal(result.errors.length,1);assert.equal(result.disposed[0].bytes,0);
});
