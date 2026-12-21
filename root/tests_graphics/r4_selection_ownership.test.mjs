// Exercise the test-only browser observer without starting a browser.
import assert from "node:assert/strict";
import test from "node:test";
import {readFile} from "node:fs/promises";
import vm from "node:vm";

const source=await readFile(new URL("./r4_browser_residency.mjs",import.meta.url),"utf8");
const begin=source.indexOf("async function selectionOwnershipChecks(page) {");
const end=source.indexOf("async function counterfactualChecks(page) {",begin);
assert.ok(begin>=0 && end>begin);
function fixture() {
  const queue={closed:false,active:0,bytes:10,peak:10,entries:new Map([
    ["visible",{key:"visible",state:"ready",bytes:10,refs:new Map([[1,{priority:0}],[2,{priority:0}]])}]] )};
  const scene={dispose(){window.__r4QueueDisposals.push({id:0,closed:true,active:0,bytes:0,entries:0});}};
  const window={__r4WeakQueues:[{id:0,ref:new WeakRef(queue)}],__r4WeakScenes:[new WeakRef(scene)],
    __r4QueueDisposals:[]};
  const document={querySelectorAll:()=>[{dataset:{clip:"idle"}}]};
  const check=vm.runInNewContext(source.slice(begin,end)+"\nselectionOwnershipChecks",
    {window,document,clipDigests:{idle:"visible"}});
  const page={async waitForFunction(fn){if (!fn()) throw Error("timeout");},async evaluate(fn,arg){return fn(arg);}};
  return {check,page,window,queue,scene};
}

test("readiness observer dereferences queues and checks disposal",async()=>{
  const {check,page}=fixture(),result=await check(page);
  assert.equal(result.errors.length,0);assert.equal(result.tracked,1);
  assert.equal(result.ready[0].bytes,10);assert.equal(result.ready[0].stale.length,0);
  assert.equal(result.disposed[0].bytes,0);assert.equal(result.disposed[0].closed,true);
});

test("readiness observer reports failures without hiding disposal",async()=>{
  const {check,page,window}=fixture();
  window.__r4WeakQueues[0].ref={deref(){throw Error("unavailable");}};
  const result=await check(page);
  assert.equal(result.errors.length,1);assert.equal(result.disposed[0].bytes,0);
});
