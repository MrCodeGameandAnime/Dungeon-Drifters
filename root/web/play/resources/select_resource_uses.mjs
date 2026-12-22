// The visible set is mandatory. Only the first imminent future use can cross
// the soft gate, and only when the queue can reserve the complete working set.
export function selectResourceUses(uses,visible,{policy,budget,origin,elapsed,queue,softLimit=budget*.72,
  observer=null,context=null}) {
  const selected=[];let bytes=0,imminentSeen=false,decision=null,firstKey=null;
  for (const n of uses) if (visible.has(n.key)) {
    selected.push({...n,priority:0,deadline:origin+elapsed});bytes+=n.bytes;
  }
  const invocation=observer?.begin({context,policy,budget,softLimit,origin,elapsed},uses,visible,queue,bytes);
  const record=invocation ? (n,before,near,first,over,reason,room=null)=>observer.candidate(invocation,{
    key:n.key,first:n.first,deadline:origin+n.first,lead:n.first-elapsed,bytes:n.bytes,
    visible:visible.has(n.key),near,markerBefore:before,markerAfter:imminentSeen,
    firstKey,consumedMarker:first,softExceeded:over,exceptionUsed:reason==="bypass",
    selectedBytesBefore:bytes,reason,room}) : null;
  if (bytes>budget) {
    if (invocation) observer.end(invocation,bytes);
    return {selected,bytes,decision};
  }
  for (const n of uses) {
    if (visible.has(n.key)) {
      if (invocation) record(n,imminentSeen,false,false,null,"mandatory-visible");
      continue;
    }
    const before=imminentSeen;
    const near=n.first>=elapsed && n.first-elapsed<=750;
    const firstImminent=policy==="deadline" && near && !imminentSeen;
    if (policy!=="full" && bytes+n.bytes>softLimit) {
      if (!firstImminent) {
        if (invocation) record(n,before,near,false,true,"soft-skip");
        continue;
      }
      imminentSeen=true;
      if (invocation) firstKey=n.key;
      const room=queue.preparationRoom([...selected,n]);
      decision={key:n.key,first:n.first,elapsed,deadline:origin+n.first,leadMs:n.first-elapsed,
        selectedBytes:bytes,candidateBytes:n.bytes,room,reason:room.fits?"bypass":"hard-budget"};
      if (!room.fits) {
        if (invocation) record(n,before,near,true,true,"hard-budget",room);
        continue;
      }
      if (invocation) record(n,before,near,true,true,"bypass",room);
    } else if (invocation) {
      record(n,before,near,false,false,"normal");
    }
    selected.push({...n,priority:policy==="full" ? 0 : policy==="deadline" && near ? 1 : 2,
      deadline:policy==="deadline" ? origin+n.first : Infinity});
    bytes+=n.bytes;
  }
  if (invocation) observer.end(invocation,bytes);
  return {selected,bytes,decision};
}
