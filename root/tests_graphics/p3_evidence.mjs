import {isDeepStrictEqual} from "node:util";

// Interpret the single captured action without starting a browser or replaying it.
export function analyzeP3(row,referenceBatch) {
  const failures=[],events=row.resources?.events??[],input=row.input;
  if (!referenceBatch || !isDeepStrictEqual(row.batch,referenceBatch))
    failures.push("Resolved result differs from the retained seeded control");
  const since=e=>e.at>=input, relevant=events.filter(since);
  const projections=relevant.filter(e=>e.type==="batch-projected");
  const starts=relevant.filter(e=>e.type==="playback-start");
  const stages=relevant.filter(e=>e.type==="batch-stage");
  const releases=relevant.filter(e=>e.type==="batch-release");
  const ids=(row.batch?.events??[]).slice().sort((a,b)=>a.sequence-b.sequence).map(e=>e.event_id);
  const projection=projections.find(e=>e.accepted && e.rows.length===ids.length &&
    e.rows.every((r,i)=>r.eventId===ids[i]));
  if (!ids.length || !projection) failures.push("Missing ordered accepted batch projection");
  if (starts.length!==ids.length || starts.some((e,i)=>e.eventId!==ids[i]))
    failures.push("Playback does not match the accepted event order");
  if (!stages.some(e=>e.accepted)) failures.push("No next-event preparation was accepted");
  const ms=t=>t==null?null:Math.round((t-input)*10)/10;
  const observations=stages.map(stage=>{
    const start=starts.find(e=>e.scene===stage.scene && e.eventId===stage.eventId);
    const projected=projection?.rows.find(r=>r.eventId===stage.eventId);
    const keys=projected?.uses.filter(n=>n.first===0).map(n=>n.key);
    if (!start || !projected || stage.at<projection.at || stage.at>start.at ||
        JSON.stringify(keys)!==JSON.stringify(stage.keys)) failures.push("Invalid stage ordering or requirements: "+stage.eventId);
    const release=releases.find(e=>e.scene===stage.scene && e.eventId===stage.eventId && e.at>=stage.at);
    if (stage.accepted && !release) failures.push("Missing staged lease release: "+stage.eventId);
    const resources=stage.keys.map(key=>{
      const history=events.filter(e=>e.scene===stage.scene && e.key===key && e.at<=(start?.at??stage.at));
      const request=history.findLast(e=>e.type==="queue-request");
      const admitted=history.findLast(e=>e.type==="queue-admitted" && e.request===request?.request);
      const ready=history.findLast(e=>e.type==="queue-load-settled" && e.request===request?.request && !e.cancelled);
      const hold=events.find(e=>e.scene===stage.scene && e.type==="hold-start" && e.context?.plan===start?.plan &&
        e.context?.phase==="opening" && e.missing?.includes(key));
      const end=hold && events.find(e=>e.type==="hold-end" && e.holdId===hold.id && e.scene===stage.scene);
      return {key,requestMs:ms(request?.at),admissionMs:ms(admitted?.at),preparedMs:ms(ready?.at),
        readyAtPlayback:!!ready,openingHoldMs:hold && end?Math.round((end.end-hold.start)*10)/10:0};
    });
    return {eventId:stage.eventId,accepted:stage.accepted,stageMs:ms(stage.at),
      playbackMs:ms(start?.at),releaseMs:ms(release?.at),resources};
  });
  const fallback=row.presentation?.events?.filter(e=>since(e) && e.type==="fallback")??[];
  const completions=row.presentation?.events?.filter(e=>since(e) && e.type==="complete")??[];
  if (fallback.length || completions.length!==ids.length) failures.push("Incomplete or fallback presentation");
  if (row.ownership?.issues?.length || !row.ownership) failures.push("Ownership verification failed");
  return {failures,events:ids.length,projectionMs:ms(projection?.at),
    batchAvailableMs:ms(relevant.find(e=>e.type==="batch-available")?.at),
    firstPoseMs:ms(row.presentation?.events?.find(e=>since(e) && e.type==="first-pose")?.at),
    completionMs:ms(completions.at(-1)?.at),stages:observations};
}
