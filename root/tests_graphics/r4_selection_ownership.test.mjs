// Offline contracts for the test-only observer; no browser is launched.
import assert from "node:assert/strict";
import test from "node:test";
import {readFile} from "node:fs/promises";
import vm from "node:vm";

const source=await readFile(new URL("./r4_browser_residency.mjs",import.meta.url),"utf8");
const begin=source.indexOf("// Checks run after playback.");
const end=source.indexOf("async function counterfactualChecks(page) {",begin);
assert.ok(begin>=0 && end>begin);
const helpers=vm.runInNewContext(source.slice(begin,end)+"\n({selectionOwnershipChecks,selectionOwnershipVerdict})",
  {clipDigests:{idle:"visible"},performance});

function fixture() {
  const request=(key,id,bytes,temporary)=>[
    {type:"queue-request",scene:6,key,request:id,bytes,transientBytes:temporary},
    {type:"queue-admitted",scene:6,key,request:id},
    {type:"queue-load-settled",scene:6,key,request:id,cancelled:false}];
  const resources={omitted:0,events:[{id:5,type:"scene-create",at:10},{id:6,type:"scene-create",at:20},
    ...request("visible",1,10,4),...request("cache",2,3,2)]};
  const closed={closed:true,active:0,bytes:0,peak:0,budget:30,entries:new Map()};
  const queue={closed:false,active:0,bytes:13,peak:20,budget:30,entries:new Map([
    ["visible",{key:"visible",state:"ready",bytes:10,transientBytes:4,refs:new Map([[1,{priority:0}],[2,{priority:0}]])}],
    ["cache",{key:"cache",state:"ready",bytes:3,transientBytes:2,refs:new Map()}]])};
  const disposal=(id,scene,begin,at)=>({id,scene,begin,at,closed:true,active:0,bytes:0,entries:0});
  const scene={dispose(){window.__r4QueueDisposals.push(disposal(1,6,30,31));}};
  const window={__r4WeakQueues:[{id:0,scene:5,ref:{deref:()=>undefined}},{id:1,scene:6,ref:new WeakRef(queue)}],
    __r4WeakScenes:[new WeakRef(scene)],__r4QueueDisposals:[disposal(0,5,11,12)],
    __r4ExpectedScenes:new WeakMap([[queue,{scene:6,visible:[{key:"visible",bytes:10}]}]]),
    __ddR4ResourceTrace:{snapshot:()=>resources}};
  const document={querySelectorAll:()=>[{dataset:{clip:"idle"}}]};
  const check=vm.runInNewContext(source.slice(begin,end)+"\nselectionOwnershipChecks",
    {window,document,clipDigests:{idle:"visible"},performance});
  const page={async waitForFunction(fn){if (!fn()) throw Error("timeout");},async evaluate(fn,arg){return fn(arg);}};
  return {check,page,window,queue,closed,scene,resources,validate:helpers.selectionOwnershipVerdict};
}

test("current inventory and a proven retired collected queue pass",async()=>{
  const f=fixture(),s=await f.check(f.page),v=f.validate(s,f.resources);
  assert.equal(s.errors.length,0);assert.equal(s.ready[1].entries.length,2);
  assert.equal(v.observerFailures.length,0,JSON.stringify(v));assert.equal(v.runtimeFailures.length,0,JSON.stringify(v));
  assert.equal(v.observations[0].status,"retired-verified");assert.equal(v.observations[1].status,"observed-valid");
});
test("closed but reachable queues must be empty",async()=>{
  const f=fixture();f.window.__r4WeakQueues[0].ref=new WeakRef(f.closed);
  const s=await f.check(f.page),v=f.validate(s,f.resources);
  assert.equal(v.observerFailures.length,0);assert.equal(v.runtimeFailures.length,0);
  assert.equal(v.observations[0].status,"observed-closed-valid");
  s.ready[0].bytes=1;assert.ok(f.validate(s,f.resources).runtimeFailures.length);
});
test("collection without identity and ordered disposal is inconclusive",async()=>{
  const f=fixture(),s=await f.check(f.page);
  for (const change of [s=>delete s.ready[0].scene,s=>delete s.disposed[0].begin,
    s=>s.disposed[0].at=s.readyAt+1,s=>s.disposed[0].begin=0,s=>s.disposed[0].scene=6,
    s=>s.ready[0].unavailable="missing handle",s=>s.ready.splice(1,1),
    s=>s.ready[1]={id:1,scene:6,unavailable:"collected"}]) {
    const copy=structuredClone(s);change(copy);const v=f.validate(copy,f.resources);
    assert.ok(v.observerFailures.length,String(change));assert.equal(v.runtimeFailures.length,0);
  }
});
test("identities, states, multiplicity, cache, work and accounting are checked",async()=>{
  const f=fixture(),s=await f.check(f.page);
  for (const change of [s=>s.ready[1].entries.shift(),s=>s.ready[1].entries[0].key="wrong",
    s=>s.ready[1].entries[0].state="queued",s=>s.ready[1].entries[0].priorities=[0],
    s=>s.ready[1].entries[0].priorities=[0,1],s=>s.ready[1].entries[0].priorities=[0,0,0],
    s=>s.ready[1].entries[1].priorities=[0],
    s=>s.ready[1].entries.push({key:"extra",state:"ready",bytes:1,temporary:0,priorities:[]}),
    s=>s.ready[1].bytes++,s=>s.ready[1].active++,s=>s.ready[1].peak=31,s=>s.ready[1].displayed=[]]) {
    const copy=structuredClone(s);change(copy);const v=f.validate(copy,f.resources);
    assert.ok(v.runtimeFailures.length,String(change));assert.equal(v.observations[1].status,"observed-invalid");
  }
});
test("disposal identity, trace completeness and cleanup remain mandatory",async()=>{
  const f=fixture(),s=await f.check(f.page);
  for (const change of [s=>s.disposed.pop(),s=>s.disposed.push({...s.disposed[0]}),
    s=>s.disposed[0].id=9,s=>s.traceOmitted=1,s=>s.ready[1].projection=null]) {
    const copy=structuredClone(s);change(copy);assert.ok(f.validate(copy,f.resources).observerFailures.length);
  }
  for (const field of ["active","bytes","entries"]) {
    const copy=structuredClone(s);copy.disposed[1][field]=1;
    assert.ok(f.validate(copy,f.resources).runtimeFailures.length);
  }
  const trace=structuredClone(f.resources);
  trace.events.push({type:"queue-lease-acquire",scene:6,lease:3,request:1},
    {type:"queue-eviction-request",scene:6,request:1,key:"visible",state:"ready"});
  const copy=structuredClone(s);copy.traceEnd=trace.events.length;
  assert.ok(f.validate(copy,trace).runtimeFailures.some(x=>x.includes("invalid eviction")));
  trace.events.push({type:"queue-reservation",scene:6,total:31});copy.traceEnd=trace.events.length;
  assert.ok(f.validate(copy,trace).runtimeFailures.some(x=>x.includes("exceeds budget")));
});
test("observer exceptions remain failures and do not hide disposal",async()=>{
  const f=fixture();f.window.__r4WeakQueues[0].ref={deref(){throw Error("unavailable");}};
  const result=await f.check(f.page);
  assert.equal(result.errors.length,1);assert.equal(result.disposed[0].bytes,0);
  assert.ok(f.validate(result,f.resources).observerFailures.length);
});
