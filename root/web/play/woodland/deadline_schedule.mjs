// Host-side resource scheduling only. The evaluator supplies every clip identity.
export function planNeeds(plan, bytesFor, {step=16, speed=1}={}) {
  if (!(step>0 && speed>0) || plan.duration>30000) throw Error("Invalid schedule horizon");
  const required=new Set(plan.requiredClips()), first=new Map();
  for (let t=0;;t=Math.min(plan.duration,t+step)) {
    for (const p of plan.sample(t,t)) {
      if (!required.has(p.clip)) throw Error("Sample outside evaluator dependencies");
      if (!first.has(p.clip)) first.set(p.clip,t);
    }
    if (t===plan.duration) break;
  }
  return [...required].map(key=>({key,bytes:bytesFor(key),
    priority:first.get(key)===0 ? 0 : first.has(key) ? 1 : 2,
    deadline:first.has(key) ? first.get(key)/speed : Infinity}));
}

// The evaluator owns the conservative first-use boundaries, including clips
// shorter than a display frame. The sampled planner above remains an R3 control.
export function firstUseNeeds(plan, bytesFor, start, speed=1) {
  if (!(speed>0) || plan.duration>30000) throw Error("Invalid schedule horizon");
  return plan.clipUses().map(({clip,firstMs})=>({key:clip,bytes:bytesFor(clip),
    priority:firstMs===0 ? 0 : firstMs/speed<=750 ? 1 : 2, deadline:start+firstMs/speed}));
}

export {DeadlineQueue} from "../resources/deadline_queue.mjs";
