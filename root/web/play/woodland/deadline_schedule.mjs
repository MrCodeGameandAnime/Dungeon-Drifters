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

// Leases share a load. Cancelled non-preemptible work remains charged until it
// actually finishes; only unpinned completed entries can be evicted.
export class DeadlineQueue {
  constructor({load, release=()=>{}, now=()=>performance.now(), estimate=()=>8,
               workers=2, budget=256*1024*1024}) {
    if (!load || workers<1 || workers>2 || !Number.isSafeInteger(budget) || budget<1) throw Error("Invalid queue limits");
    Object.assign(this,{load,free:release,now,estimate,workers,budget});
    this.entries=new Map(); this.active=0; this.bytes=0; this.peak=0; this.serial=0; this.closed=false;
  }
  acquire(need) {
    const {key,bytes,priority,deadline,transientBytes=0}=need;
    if (this.closed || !key || !Number.isSafeInteger(bytes) || bytes<1 || bytes>this.budget ||
        !Number.isSafeInteger(transientBytes) || transientBytes<0 || bytes+transientBytes>this.budget ||
        ![0,1,2].includes(priority) || !(deadline>=0)) throw Error("Invalid resource demand");
    let e=this.entries.get(key);
    if (!e) {
      let resolve,reject; const ready=new Promise((a,b)=>{resolve=a;reject=b;}); ready.catch(()=>{});
      e={key,bytes,transientBytes,ready,resolve,reject,refs:new Map(),state:"queued",used:++this.serial,controller:new AbortController()};
      this.entries.set(key,e);
    } else if (e.bytes!==bytes || e.transientBytes!==transientBytes) throw Error("Conflicting resource identity");
    const token=Symbol(); e.refs.set(token,{priority,deadline}); e.used=++this.serial;
    this.schedule();
    let released=false;
    return {ready:e.ready,release:()=>{
      if (released) return; released=true; e.refs.delete(token); e.used=++this.serial;
      if (!e.refs.size && e.state!=="ready") this.drop(e);
      this.schedule();
    }};
  }
  rank(e) {
    let priority=2,deadline=Infinity;
    for (const ref of e.refs.values()) {
      if (ref.priority<priority) {priority=ref.priority;deadline=ref.deadline;}
      else if (ref.priority===priority) deadline=Math.min(deadline,ref.deadline);
    }
    return {priority,slack:deadline-this.now()-this.estimate(e.key,e.bytes)};
  }
  hasReady(key) { return this.entries.get(key)?.state==="ready"; }
  drop(e) {
    if (this.entries.get(e.key)===e) this.entries.delete(e.key);
    if (e.state==="queued") {e.state="closed";e.reject(Error("Resource cancelled"));}
    else if (e.state==="active") {e.cancelled=true;e.controller.abort();}
    else if (e.state==="ready") {this.free(e.key,e.value);this.bytes-=e.bytes;e.state="closed";}
  }
  room(bytes) {
    const unused=[...this.entries.values()].filter(e=>e.state==="ready" && !e.refs.size).sort((a,b)=>a.used-b.used);
    for (const e of unused) {if (this.bytes+bytes<=this.budget) break; this.drop(e);}
    return this.bytes+bytes<=this.budget;
  }
  reserve(bytes) {
    if (this.closed || !Number.isSafeInteger(bytes) || bytes<1 || !this.room(bytes)) return null;
    this.bytes+=bytes;this.peak=Math.max(this.peak,this.bytes);
    let released=false;
    return ()=>{if (!released) {released=true;this.bytes-=bytes;this.schedule();}};
  }
  evict(key) {
    const e=this.entries.get(key);
    if (!e || e.state!=="ready" || e.refs.size) return false;
    this.drop(e);return true;
  }
  schedule() {
    if (this.scheduled || this.closed) return;
    this.scheduled=true;
    queueMicrotask(()=>{this.scheduled=false;this.pump();});
  }
  pump() {
    if (this.closed) return;
    const queue=[...this.entries.values()].filter(e=>e.state==="queued" && e.refs.size)
      .map(e=>({e,...this.rank(e)})).sort((a,b)=>a.priority-b.priority || a.slack-b.slack || a.e.key.localeCompare(b.e.key));
    for (const {e,priority} of queue) {
      if (this.active>=this.workers || (priority===2 && this.active>=this.workers-1)) break;
      const charge=e.bytes+e.transientBytes;
      if (!this.room(charge)) break;
      e.state="active";this.active++;this.bytes+=charge;this.peak=Math.max(this.peak,this.bytes);
      Promise.resolve().then(()=>this.load(e.key,e.controller.signal)).then(value=>{
        this.bytes-=e.transientBytes;
        if (e.cancelled || this.closed) {this.free(e.key,value);this.bytes-=e.bytes;e.state="closed";e.reject(Error("Resource cancelled"));}
        else {e.state="ready";e.value=value;e.used=++this.serial;e.resolve(value);}
      },error=>{
        if (this.entries.get(e.key)===e) this.entries.delete(e.key);
        this.bytes-=charge;e.state="closed";e.reject(error);
      }).finally(()=>{this.active--;this.schedule();});
    }
  }
  dispose() {
    if (this.closed) return; this.closed=true;
    for (const e of [...this.entries.values()]) this.drop(e);
  }
}
