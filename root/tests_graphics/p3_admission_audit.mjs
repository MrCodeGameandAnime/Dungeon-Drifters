// Replay recorded queue events in trace order. No browser or runtime policy is invoked.
import {readFile,writeFile} from "node:fs/promises";
import {gunzipSync} from "node:zlib";
import {pathToFileURL} from "node:url";

const soft=256*1024*1024*.72,hard=512*1024*1024;
const queueTypes=new Set(["queue-request","queue-admitted","queue-load-settled","queue-load-failed",
  "queue-drop","queue-eviction-request","queue-eviction-complete","queue-reservation-release"]);

export function auditPreparation(trace) {
  const events=trace.resources.events,scenes=new Map(),histories=new Map(),sizes=new Map(),badCosts=new Set(),results=[],errors=[];
  const ordinal=new Map(events.map((e,i)=>[e,e.id??i]));
  const ref=e=>e?{id:ordinal.get(e),ms:Number.isFinite(e.at)?Math.round((e.at-trace.input)*10)/10:null}:null;
  const scene=id=>{
    if (!scenes.has(id)) scenes.set(id,{started:false,bytes:0,entries:new Map(),requests:new Map()});
    return scenes.get(id);
  };
  const history=(id,key)=>histories.get(`${id}:${key}`)??[];
  if (trace.resources.omitted!==0) errors.push("Incomplete resource trace");
  for (let i=0;i<events.length;i++) {
    const e=events[i];
    if (e.id!==undefined && e.id!==i) errors.push(`Unexpected event ID at ${i}`);
    if (i && Number.isFinite(e.at) && e.at<events[i-1].at) errors.push(`Clock reversal at ${i}`);
    if (e.scene==null || !e.key) continue;
    const id=`${e.scene}:${e.key}`;
    if (!histories.has(id)) histories.set(id,[]);
    histories.get(id).push(e);
    if (e.type==="queue-request") {
      const previous=sizes.get(id);
      if (previous && (previous.bytes!==e.bytes || previous.temporary!==e.transientBytes)) {
        errors.push(`Conflicting cost for ${id}`);badCosts.add(id);
      }
      sizes.set(id,{bytes:e.bytes,temporary:e.transientBytes});
    }
  }
  for (const e of events) {
    if (e.type==="scene-create") scene(e.id).started=true;
    if (e.scene==null) continue;
    const s=scene(e.scene),entry=s.requests.get(e.request),live=s.entries.get(e.key);
    if (e.type==="queue-request") {
      const r={key:e.key,request:e.request,bytes:e.bytes,temporary:e.transientBytes,state:"queued",
        leases:new Map(),allLeases:new Map()};
      s.entries.set(e.key,r);s.requests.set(e.request,r);
    } else if (e.type==="queue-lease-acquire") {
      if (!entry || live!==entry || entry.leases.has(e.lease)) errors.push(`Invalid acquire ${ordinal.get(e)}`);
      else {
        const lease={id:e.lease,priority:e.priority,deadline:e.deadline??null,acquired:ref(e),released:null};
        entry.leases.set(e.lease,lease);entry.allLeases.set(e.lease,lease);
      }
    } else if (e.type==="queue-lease-release") {
      const lease=entry?.leases.get(e.lease);
      if (!lease) errors.push(`Unknown release ${ordinal.get(e)}`);
      else {lease.released=ref(e);entry.leases.delete(e.lease);}
    } else if (e.type==="queue-admitted" && entry) entry.state="active";
    else if (e.type==="queue-load-settled" && entry) entry.state=e.cancelled?"closed":"ready";
    else if (["queue-drop","queue-load-failed"].includes(e.type) && live===entry) s.entries.delete(e.key);
    if (["queue-reservation","queue-temporary-release","queue-reservation-release","queue-load-failed",
      "frame-reservation","frame-reservation-release"].includes(e.type)) s.bytes=e.total;
    if (e.type==="hold-end" && e.memory?.bytes!==s.bytes)
      errors.push(`Queue accounting differs from hold snapshot at ${ordinal.get(e)}`);
    if (e.type!=="batch-stage" || e.accepted || e.at<trace.input) continue;

    const stageId=ordinal.get(e),keys=new Set(e.keys),resources=[];
    const playback=events.find(x=>x.scene===e.scene && x.type==="playback-start" && x.eventId===e.eventId);
    const hold=playback && events.find(x=>x.scene===e.scene && x.type==="hold-start" &&
      x.context?.phase==="opening" && x.context?.plan===playback.plan);
    const end=hold && events.find(x=>x.scene===e.scene && x.type==="hold-end" && x.holdId===hold.id);
    const boundary=events.find(x=>x.scene===e.scene && ordinal.get(x)>stageId &&
      ["batch-stage","batch-release"].includes(x.type));
    const cutoff=boundary??playback;
    let additional=0,reclaimable=0,known=s.started && keys.size===e.keys.length;
    for (const key of keys) {
      const r=s.entries.get(key),cost=sizes.get(`${e.scene}:${key}`);
      const validCost=!badCosts.has(`${e.scene}:${key}`) && !!cost && Number.isSafeInteger(cost.bytes) && cost.bytes>0 &&
        Number.isSafeInteger(cost.temporary) && cost.temporary>=0;
      const state=!s.started || !validCost || (r && !["queued","active","ready"].includes(r.state))
        ?"unknown":r?.state??"absent";
      const leases=r?[...r.leases.values()]:[];
      const category=state==="ready"?(leases.length?"ready-leased":"ready-unleased"):
        state==="active"?"active-reserved":state==="queued"?"queued":state;
      if (state==="unknown") known=false;
      if (state==="absent" || state==="queued") additional+=cost.bytes+cost.temporary;
      const h=history(e.scene,key),until=cutoff?ordinal.get(cutoff):stageId;
      const relevant=h.filter(x=>ordinal.get(x)>stageId && ordinal.get(x)<=until);
      const firstUse=h.find(x=>x.type==="first-use" && x.context?.plan===playback?.plan);
      const request=hold?.missing?.includes(key)?h.findLast(x=>x.type==="queue-request" && ordinal.get(x)<ordinal.get(hold)):null;
      const admitted=request && h.find(x=>x.type==="queue-admitted" && x.request===request.request);
      const ready=request && h.find(x=>x.type==="queue-load-settled" && x.request===request.request && !x.cancelled);
      const prior=type=>h.findLast(x=>x.type===type && ordinal.get(x)<stageId);
      const lastReady=prior("queue-load-settled"),lastRelease=prior("queue-lease-release"),lastDrop=prior("queue-drop");
      let originalLeaseCount=leases.length,liveLeaseCount=leases.length;
      let stageOnlyStart=category==="ready-unleased"?ref(e):null;
      const stageOnly=[];
      if (["ready-leased","ready-unleased"].includes(category)) for (const x of relevant) {
        if (x.request!==r.request) continue;
        if (x.type==="queue-lease-acquire") liveLeaseCount++;
        if (x.type==="queue-lease-release") liveLeaseCount--;
        if (!liveLeaseCount && stageOnlyStart===null) stageOnlyStart=ref(x);
        if (liveLeaseCount && stageOnlyStart) {stageOnly.push({start:stageOnlyStart,end:ref(x)});stageOnlyStart=null;}
        if (x.type==="queue-drop") {
          if (stageOnlyStart) {stageOnly.push({start:stageOnlyStart,end:ref(x),wouldPreventEviction:true});stageOnlyStart=null;}
          break;
        }
      }
      if (stageOnlyStart) stageOnly.push({start:stageOnlyStart,end:ref(cutoff),wouldPreventEviction:false});
      const competingBetween=(start,end,retainedBytes=0)=>{
        const competing=events.filter(x=>x.scene===e.scene && x.key && !keys.has(x.key) &&
          ordinal.get(x)>start.id && ordinal.get(x)<end.id &&
          ((x.type==="queue-admitted" && x.priority<=1) || (x.type==="queue-wait" && x.priority<=1)));
        return {admissions:competing.filter(x=>x.type==="queue-admitted").length,
          waits:competing.filter(x=>x.type==="queue-wait").length,
          memoryWaits:competing.filter(x=>x.type==="queue-wait" && x.reason==="memory").length,
          admitted:competing.filter(x=>x.type==="queue-admitted").map(x=>{
            const reservation=history(e.scene,x.key).find(y=>y.type==="queue-reservation" && y.request===x.request);
            const total=reservation?.total??null,estimate=total===null?null:total+retainedBytes;
            return {key:x.key,priority:x.priority,admission:ref(x),reservation:ref(reservation),
              recordedTotal:total,totalIfOtherwiseUnchanged:estimate,overHardIfOtherwiseUnchanged:estimate===null?null:Math.max(0,estimate-hard)};
          }),
          first:ref(competing[0]),last:ref(competing.at(-1))};
      };
      for (const window of stageOnly) {
        window.competing=window.end?competingBetween(window.start,window.end):null;
        if (window.wouldPreventEviction) {
          const next=h.find(x=>x.type==="queue-request" && ordinal.get(x)>window.end.id);
          const end=next && ordinal.get(next)<until?ref(next):ref(cutoff);
          window.afterObservedEviction={end,retainedBytes:cost.bytes,competing:competingBetween(window.end,end,cost.bytes)};
        }
      }
      resources.push({key,request:r?.request??null,state,category,residentBytes:cost?.bytes??null,
        transientBytes:cost?.temporary??null,chargedAtStage:r?(state==="ready"?r.bytes:state==="active"?r.bytes+r.temporary:0):0,
        leaseCount:originalLeaseCount,leases,preparationComplete:state==="ready",lastReady:ref(lastReady),
        lastRelease:ref(lastRelease),lastDrop:ref(lastDrop),
        reclaimableBefore:state==="ready" && !leases.length,
        additionalBytes:state==="absent" || state==="queued"?cost.bytes+cost.temporary:0,
        newlyProtectedBytes:state==="ready" && !leases.length?cost.bytes:0,
        stagingEffect:category==="ready-leased"?"none":category==="ready-unleased"?"protect-cache":
          category==="queued" || category==="absent"?"new-reservation":category==="active-reserved"?"share-active":"unknown",
        openingMissing:!!hold?.missing?.includes(key),firstUse:ref(firstUse),
        openingRequest:ref(request),openingAdmission:ref(admitted),openingReady:ref(ready),
        lifecycle:relevant.filter(x=>queueTypes.has(x.type)).map(x=>({type:x.type,...ref(x),request:x.request,state:x.state})),
        hypotheticalStageOnly:stageOnly});
    }
    for (const [key,r] of s.entries)
      if (!keys.has(key) && r.state==="ready" && !r.leases.size) reclaimable+=r.bytes;
    const required=s.bytes-reclaimable+additional, fits=required<=hard;
    const allShared=known && resources.length>0 && resources.every(r=>r.category==="ready-leased");
    const exception=known && fits && required>soft && allShared;
    results.push({eventId:e.eventId,stage:ref(e),hypotheticalRetentionBoundary:ref(cutoff),
      afterInputMs:Math.round((e.at-trace.input)*10)/10,
      charged:s.bytes,reclaimable,additional,required,soft,hard,known,
      inferred:!known?"unknown":!fits?"hard-budget":required>soft?"soft-limit":"unexplained",
      allShared,exception,candidateAdmits:known && fits && (required<=soft || allShared),
      playback:ref(playback),openingHold:hold?{start:ref(hold),end:ref(end),
        durationMs:end?Math.round((end.end-hold.start)*10)/10:null,missing:hold.missing}:null,resources});
  }
  return {errors,results};
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const trace=JSON.parse(gunzipSync(await readFile(process.argv[2]))),result=auditPreparation(trace);
  const output=process.argv[3];
  if (output) await writeFile(output,JSON.stringify(result,null,2)+"\n",{flag:"wx"});
  console.log(JSON.stringify({errors:result.errors,results:result.results.map(({resources,...r})=>({
    ...r,categories:resources.reduce((a,x)=>(a[x.category]=(a[x.category]??0)+1,a),{}),
  }))},null,2));
  if (result.errors.length || result.results.some(r=>r.inferred==="unexplained" || !r.known)) process.exitCode=1;
}
