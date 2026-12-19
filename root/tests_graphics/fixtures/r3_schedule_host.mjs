import {loadPresentation,createPacketPainter} from "/woodland/presentation_wasm.mjs";
import {DeadlineQueue,planNeeds} from "/woodland/deadline_schedule.mjs";

const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve));
const bounded=promise=>new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>reject(Error("Resource recovery timed out")),5000);
  promise.then(value=>{clearTimeout(timer);resolve(value);},error=>{clearTimeout(timer);reject(error);});
});

// A diagnostic host: never submits a gameplay command or changes the evaluator.
export async function runSchedule({request,policy,dwell=0,speed=1,wrong=false}) {
  const launch=performance.now(), runtime=await loadPresentation(new URL("/presentation-proof/",location.href));
  const painter=createPacketPainter(document.querySelector("#stage"),runtime,new Map());
  const costs=new Map();
  const queue=new DeadlineQueue({
    load:async key=>{const t=performance.now();await painter.prepare([key]);costs.set(key,performance.now()-t);return key;},
    release:key=>painter.release([key]),
    estimate:(key,bytes)=>costs.get(key)??(4+bytes/(8*1024*1024))});
  const bytesFor=key=>{
    const size=runtime.bundle.clips[key]?.image_size;
    if (!size) throw Error("Missing resource size");
    return size[0]*size[1]*4;
  };
  let held=new Map(),plan,base;
  function install(needs) {
    const next=new Map();
    for (const need of needs) next.set(need.key,queue.acquire(need));
    for (const lease of held.values()) lease.release();
    held=next;
  }
  function demands(p,rate) {
    const visible=new Set(p.sample(0,0).map(x=>x.clip));
    if (policy==="deadline" || policy==="predict") return planNeeds(p,bytesFor,{speed:rate});
    return p.requiredClips().map(key=>({key,bytes:bytesFor(key),
      priority:policy==="full" || visible.has(key) ? 0 : 2,deadline:visible.has(key)?0:Infinity}));
  }
  async function ready(p,t) {
    const pictures=p.sample(t,t), keys=[...new Set(pictures.map(x=>x.clip))];
    const missing=keys.filter(key=>!queue.hasReady(key));
    if (missing.length) {
      const urgent=missing.map(key=>queue.acquire({key,bytes:bytesFor(key),priority:0,deadline:0}));
      await bounded(Promise.all(urgent.map(x=>x.ready)));
      urgent.forEach(x=>x.release());
    }
    return {pictures,missing:missing.length};
  }
  async function initial(p,needs) {
    install(needs);
    const visible=[...new Set(p.sample(0,0).map(x=>x.clip))];
    const wait=policy==="full" ? needs.map(n=>n.key) : visible;
    await bounded(Promise.all(wait.map(key=>held.get(key).ready)));
  }
  try {
    base=runtime.createPlan({...request,event:undefined});
    const beginPlan=performance.now();
    const baseNeeds=demands(base,1);
    const planning=performance.now()-beginPlan;
    await initial(base,baseNeeds);
    painter.paint((await ready(base,0)).pictures);await frame();
    const firstScene=performance.now()-launch;
    if (!request.event) return {policy,firstScene,planning,misses:0,heldMs:0,peak:queue.peak};
    let prediction;
    if (policy==="predict" && wrong) {
      const key=Object.keys(runtime.bundle.clips).find(k=>!base.requiredClips().includes(k));
      prediction=queue.acquire({key,bytes:bytesFor(key),priority:2,deadline:Infinity});
    }
    if (dwell) await new Promise(resolve=>setTimeout(resolve,dwell));
    const input=performance.now();
    plan=runtime.createPlan(request);
    const planStart=performance.now(), needs=demands(plan,speed);
    const planMs=performance.now()-planStart;
    await initial(plan,needs);
    prediction?.release();
    const actor=request.event.actor_instance_id;
    const actorContent=request.actors.find(a=>a.instance_id===actor)?.content_id;
    const roles=runtime.bundle.actors[actorContent]??{};
    const actorClips=new Set(Object.values(roles).filter(v=>typeof v==="string"));
    const actionClip=runtime.bundle.actions[request.event.action_content_id]?.clip;
    let started=performance.now(), pose=null,impact=null,misses=0,heldMs=0,previous=started,maxGap=0;
    while (true) {
      await frame();let now=performance.now();maxGap=Math.max(maxGap,now-previous);previous=now;
      const t=Math.min(plan.duration,Math.floor((now-started)*speed));
      const sample=await ready(plan,t);
      if (sample.missing) {
        misses++;const delay=performance.now()-now;heldMs+=delay;started+=delay;
      }
      painter.paint(sample.pictures);
      if (pose===null && sample.pictures.some(p=>p.clip===actionClip || p.clip===roles.approach)) pose=performance.now()-input;
      if (plan.advance(t).length && impact===null) impact=performance.now()-input;
      if (t===plan.duration) break;
    }
    const complete=performance.now()-input;
    await initial(base,demands(base,1));
    painter.paint((await ready(base,0)).pictures);await frame();
    return {policy,firstScene,planning,planMs,pose,impact,complete,nextReady:performance.now()-input,
      duration:plan.duration,misses,heldMs,maxGap,peak:queue.peak,actorClipCount:actorClips.size};
  } finally {
    for (const lease of held.values()) lease.release();
    queue.dispose();painter.dispose();plan?.dispose();base?.dispose();runtime.dispose();
  }
}
