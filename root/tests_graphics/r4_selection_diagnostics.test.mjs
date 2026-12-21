import assert from "node:assert/strict";
import test from "node:test";
import {selectPresentationUses} from "../web/play/woodland/presentation_delivery.mjs";
import {createSelectionTrace} from "../web/play/woodland/presentation_client.mjs";

// Frozen selector; the legacy mode preserves the pre-correction marker timing.
function reference(uses,visible,{policy,budget,origin,elapsed,queue,softLimit},legacy=true) {
  const selected=[];let bytes=0,imminentSeen=false,decision=null;
  for (const n of uses) if (visible.has(n.key)) {
    selected.push({...n,priority:0,deadline:origin+elapsed});bytes+=n.bytes;
  }
  if (bytes>budget) return {selected,bytes,decision};
  for (const n of uses) {
    if (visible.has(n.key)) continue;
    const near=n.first>=elapsed && n.first-elapsed<=750;
    const firstImminent=policy==="deadline" && near && !imminentSeen;
    if (legacy && firstImminent) imminentSeen=true;
    if (policy!=="full" && bytes+n.bytes>softLimit) {
      if (!firstImminent) continue;
      imminentSeen=true;
      const room=queue.preparationRoom([...selected,n]);
      decision={key:n.key,first:n.first,elapsed,deadline:origin+n.first,leadMs:n.first-elapsed,
        selectedBytes:bytes,candidateBytes:n.bytes,room,reason:room.fits?"bypass":"hard-budget"};
      if (!room.fits) continue;
    }
    selected.push({...n,priority:policy==="full" ? 0 : policy==="deadline" && near ? 1 : 2,
      deadline:policy==="deadline" ? origin+n.first : Infinity});
    bytes+=n.bytes;
  }
  return {selected,bytes,decision};
}

function queue(fits) {
  const calls=[],entry={key:"cached",state:"ready",bytes:9,transientBytes:3,
    refs:new Map([[1,{priority:1,deadline:20}]])};
  return {calls,entries:new Map([["cached",entry]]),bytes:12,closed:false,
    preparationRoom(needs) {calls.push(needs.map(n=>n.key));return {fits,required:42};}};
}

test("bounded observation preserves corrected selection, order and preview count",()=>{
  let seed=431;
  const random=n=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed%n;};
  for (let i=0;i<1200;i++) {
    const uses=Array.from({length:1+random(12)},(_,k)=>({key:`r${k}`,bytes:1+random(35),
      transientBytes:random(10),first:random(1400)})).sort((a,b)=>a.first-b.first);
    const visible=new Set(uses.filter(()=>random(4)===0).map(n=>n.key));
    const policy=["deadline","visible","full"][random(3)],budget=30+random(180);
    const options={policy,budget,origin:100,elapsed:random(900),softLimit:40+random(100)};
    const a=queue(!!random(2)),b=queue(a.preparationRoom([]).fits),c=queue(b.preparationRoom([]).fits);
    a.calls.length=b.calls.length=c.calls.length=0;
    const expected=reference(uses,visible,{...options,queue:a},false);
    const plain=selectPresentationUses(uses,visible,{...options,queue:b});
    const trace=createSelectionTrace();
    const observed=selectPresentationUses(uses,visible,{...options,queue:c,observer:trace,context:{plan:4}});
    assert.deepEqual(plain,expected);assert.deepEqual(observed,expected);
    assert.deepEqual(b.calls,a.calls);assert.deepEqual(c.calls,a.calls);
    const row=trace.snapshot().invocations[0];
    assert.deepEqual(row.order,uses.map(n=>n.key));
    assert.deepEqual(row.visible,[...visible]);
    assert.equal(row.selectedBytes,expected.bytes);
    assert.equal(row.decisions.filter(d=>d.room).length,c.calls.length);
    if (policy!=="deadline") {
      const old=queue(true),current=queue(true);
      assert.deepEqual(reference(uses,visible,{...options,queue:old}),
        selectPresentationUses(uses,visible,{...options,queue:current}));
      assert.deepEqual(current.calls,old.calls);
    }
  }
});

test("records marker consumption separately from actual bypass and failed preview",()=>{
  const uses=[{key:"v",bytes:60,first:0},{key:"a",bytes:10,first:100},{key:"b",bytes:20,first:200}];
  const run=(softLimit,fits)=>{
    const trace=createSelectionTrace(),q=queue(fits);
    selectPresentationUses(uses,new Set(["v"]),{policy:"deadline",budget:200,softLimit,origin:0,elapsed:0,
      queue:q,observer:trace,context:{plan:4}});
    return {rows:trace.snapshot().invocations[0].decisions,calls:q.calls};
  };
  const normal=run(70,true);
  assert.deepEqual(normal.rows.map(r=>[r.reason,r.consumedMarker,r.exceptionUsed]),
    [["mandatory-visible",false,false],["normal",false,false],["bypass",true,true]]);
  assert.deepEqual(normal.calls,[["v","a","b"]]);
  const bypass=run(65,true),failed=run(65,false);
  assert.equal(bypass.rows[1].reason,"bypass");assert.equal(bypass.rows[1].exceptionUsed,true);
  assert.equal(failed.rows[1].reason,"hard-budget");assert.equal(failed.rows[1].exceptionUsed,false);
  assert.equal(failed.rows[2].firstKey,"a");assert.equal(failed.rows[2].reason,"soft-skip");
  assert.equal(failed.calls.length,1);
});

function runCase(uses,{fits=true,softLimit=70,budget=200,policy="deadline",visible=["v"]}={}) {
  const q=queue(fits),trace=createSelectionTrace();
  const options={policy,budget,softLimit,origin:0,elapsed:0,queue:q};
  const plain=selectPresentationUses(uses,new Set(visible),options);
  const plainCalls=q.calls.splice(0);
  const observed=selectPresentationUses(uses,new Set(visible),{...options,observer:trace,context:{plan:4}});
  assert.deepEqual(observed,plain);assert.deepEqual(q.calls,plainCalls);
  return {selected:observed.selected.map(n=>n.key),decision:observed.decision,calls:q.calls,
    rows:trace.snapshot().invocations[0].decisions,queue:q,options};
}
const use=(key,bytes,first)=>({key,bytes,transientBytes:0,first});

test("A/D: normal imminent candidates leave the exception for the first over-gate use",()=>{
  const a=runCase([use("v",60,0),use("a",5,100),use("b",4,110),use("c",15,120)]);
  assert.deepEqual(a.selected,["v","a","b","c"]);
  assert.deepEqual(a.rows.map(r=>[r.reason,r.consumedMarker]),
    [["mandatory-visible",false],["normal",false],["normal",false],["bypass",true]]);
  assert.deepEqual(a.calls,[["v","a","b","c"]]);
  const normal=runCase([use("v",60,0),use("a",5,100)]);
  assert.deepEqual(normal.calls,[]);assert.equal(normal.rows[1].consumedMarker,false);
});

test("B/C/E: only the earliest exception is attempted, whether it fits or fails",()=>{
  const uses=[use("v",60,0),use("a",20,100),use("b",25,110)];
  for (const fits of [true,false]) {
    const r=runCase(uses,{fits});
    assert.deepEqual(r.calls,[["v","a"]]);
    assert.deepEqual(r.selected,fits?["v","a"]:["v"]);
    assert.deepEqual(r.rows.slice(1).map(x=>[x.reason,x.firstKey,x.consumedMarker]),
      [[fits?"bypass":"hard-budget","a",true],["soft-skip","a",false]]);
  }
});

test("F: mandatory visible resources cannot be displaced by an exception",()=>{
  const uses=[use("v",80,0),use("a",30,100),use("w",70,120)];
  const r=runCase(uses,{fits:false,visible:["v","w"],budget:160});
  assert.deepEqual(r.selected,["v","w"]);assert.deepEqual(r.calls,[["v","w","a"]]);
  const over=runCase(uses,{visible:["v","w"],budget:140});
  assert.deepEqual(over.selected,["v","w"]);assert.deepEqual(over.calls,[]);
});

test("G: a successful or failed attempt resets on the next invocation",()=>{
  const uses=[use("v",60,0),use("a",20,100)];
  for (const fits of [true,false]) {
    const r=runCase(uses,{fits});r.queue.calls.length=0;
    selectPresentationUses(uses,new Set(["v"]),r.options);
    selectPresentationUses(uses,new Set(["v"]),r.options);
    assert.deepEqual(r.queue.calls,[["v","a"],["v","a"]]);
  }
});

test("H/I: non-deadline policies and diagnostic snapshots remain isolated",()=>{
  const uses=[use("v",60,0),use("a",20,100),use("b",25,110)];
  for (const policy of ["full","visible"]) {
    const r=runCase(uses,{policy});
    assert.deepEqual(r.calls,[]);
    assert.deepEqual(r.selected,policy==="full"?["v","a","b"]:["v"]);
    assert.ok(r.rows.every(x=>!x.consumedMarker));
  }
});

test("trace has bounded primitive snapshots and does not retain queue ownership",()=>{
  const trace=createSelectionTrace(),q=queue(true),uses=[{key:"x",bytes:2,first:100}];
  const options={policy:"deadline",budget:100,softLimit:90,origin:0,elapsed:0,queue:q,observer:trace};
  selectPresentationUses(uses,new Set(),options);
  const before=JSON.stringify(trace.snapshot());
  q.entries.get("cached").refs.clear();q.entries.get("cached").state="closed";q.entries.clear();uses[0].bytes=99;
  assert.equal(JSON.stringify(trace.snapshot()),before);
  for (let i=0;i<200;i++) selectPresentationUses(uses,new Set(),options);
  const result=trace.snapshot();
  assert.equal(result.invocations.length,result.limits.invocations);
  assert.ok(result.omittedInvocations>0);
});
