// Project only already-resolved events. Plans are temporary and are never
// advanced; playback still constructs and checks its own authoritative plan.
export function projectBatch(events,createPlan,usesFor) {
  if (!Array.isArray(events) || !events.length || events.length>256) return null;
  const rows=[];let count=0;
  try {
    for (const event of events) {
      const plan=createPlan(event);
      try {
        const uses=usesFor(plan);
        if (!Number.isSafeInteger(plan.duration) || plan.duration<0 || plan.duration>30000 ||
            !Array.isArray(uses) || (count+=uses.length)>8192) return null;
        const keys=new Set();let first=-1;
        for (const n of uses) {
          if (!n || typeof n.key!=="string" || !n.key || keys.has(n.key) ||
              !Number.isSafeInteger(n.bytes) || n.bytes<1 ||
              !Number.isSafeInteger(n.transientBytes) || n.transientBytes<0 ||
              !Number.isSafeInteger(n.first) || n.first<first || n.first<0 || n.first>plan.duration) return null;
          keys.add(n.key);first=n.first;
        }
        rows.push({event,uses:uses.map(n=>({...n}))});
      } finally {plan.dispose();}
    }
    return rows;
  } catch {return null;}
}

export function sameResourceUses(expected,actual) {
  return Array.isArray(expected) && Array.isArray(actual) && expected.length===actual.length &&
    expected.every((n,i)=>n.key===actual[i].key && n.bytes===actual[i].bytes &&
      n.transientBytes===actual[i].transientBytes && n.first===actual[i].first);
}
