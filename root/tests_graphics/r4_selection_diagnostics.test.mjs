import assert from "node:assert/strict";
import test from "node:test";
import {selectPresentationUses} from "../web/play/woodland/presentation_delivery.mjs";
import {createSelectionTrace} from "../web/play/woodland/presentation_client.mjs";

// Frozen pre-instrumentation selector. Compare decisions and preview calls,
// including failed previews, rather than only comparing the final selection.
function reference(uses,visible,{policy,budget,origin,elapsed,queue,softLimit}) {
  const selected=[];let bytes=0,imminentSeen=false,decision=null;
  for (const n of uses) if (visible.has(n.key)) {
    selected.push({...n,priority:0,deadline:origin+elapsed});bytes+=n.bytes;
  }
  if (bytes>budget) return {selected,bytes,decision};
  for (const n of uses) {
    if (visible.has(n.key)) continue;
    const near=n.first>=elapsed && n.first-elapsed<=750;
    const firstImminent=policy==="deadline" && near && !imminentSeen;
    if (firstImminent) imminentSeen=true;
    if (policy!=="full" && bytes+n.bytes>softLimit) {
      if (!firstImminent) continue;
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

test("bounded observation preserves selection, order and preview count",()=>{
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
    const expected=reference(uses,visible,{...options,queue:a});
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
    [["mandatory-visible",false,false],["normal",true,false],["soft-skip",false,false]]);
  assert.deepEqual(normal.calls,[]);
  const bypass=run(65,true),failed=run(65,false);
  assert.equal(bypass.rows[1].reason,"bypass");assert.equal(bypass.rows[1].exceptionUsed,true);
  assert.equal(failed.rows[1].reason,"hard-budget");assert.equal(failed.rows[1].exceptionUsed,false);
  assert.equal(failed.rows[2].firstKey,"a");assert.equal(failed.rows[2].reason,"soft-skip");
  assert.equal(failed.calls.length,1);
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
