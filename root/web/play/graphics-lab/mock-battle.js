import {assets, formations} from "./woodland.js";

// These snapshots and options are authored presentation fixtures. Python owns real legality and effects.
const profiles = {
  branoc: {hp: 84, maxHp: 100, mp: 24, maxMp: 30},
  azhvielle: {hp: 71, maxHp: 84, mp: 31, maxMp: 40, status: "Focused"},
  zhaivra: {hp: 95, maxHp: 104, mp: 15, maxMp: 25},
  joruun: {hp: 62, maxHp: 92, mp: 21, maxMp: 32},
  goblin: {hp: 76, maxHp: 76},
  warrior: {hp: 105, maxHp: 105},
  elite: {hp: 130, maxHp: 130, status: "Guarded"},
  shaman: {hp: 82, maxHp: 82},
};
export const options = {
  attack: [
    {id:"reaping", name:"Crestgrave Reaping", note:"Melee"},
    {id:"cinder", name:"Cinderlung Vesper", note:"4 MP · multiple targets", mockMp:4},
    {id:"ironwake", name:"Ironwake Dismemberment", note:"Unavailable", disabled:true},
  ],
  defend: [{id:"brace", name:"Brace", note:"Self"}],
  heal: [{id:"heal", name:"Healing Draught", note:"Restore HP"}],
  items: [
    {id:"tonic", name:"Field Tonic", note:"Self · restore MP"},
    {id:"smoke", name:"Smoke Flask", note:"Unavailable", disabled:true},
  ],
  super: [{id:"gate", name:"Third Gate Obsequy", note:"Super"}],
};

export function mockView(formation, offered) {
  return {
    actors: formations[formation].map(actor => ({...actor, ...profiles[actor.key]})),
    activeActor:"branoc",
    activationOffered: offered,
    superActive: false,
    superValue: 100,
  };
}

export function candidates(view, command) {
  return view.actors.filter(actor => actor.faction === (command === "attack" ? "enemy" : "drifter"))
    .map(actor => ({...actor, unavailable: actor.hp === 0 || (command === "attack" && actor.key === "elite")}));
}

const track = (actor, clip, start, end = start + assets[clip].duration, from, to, effect) =>
  ({actor, clip, start, end, from, to, effect});
const status = (actor, text) => ({actor, status:text});
const damage = (actor, limit) => ({actor, limit, kind:"hp", mode:"lower"});
const shift = (actor, kind, delta) => ({actor, kind, delta});

export function sequence(view, formation, ability, target) {
  const lead = view.actors.find(actor => actor.id === view.activeActor);
  const targetActor = view.actors.find(actor => actor.id === target);
  const finishing = formation === "1v1" && ability === "reaping";
  if (ability === "reaping") {
    const home = lead.anchor;
    const close = [targetActor.anchor[0] - 242, targetActor.anchor[1]];
    const reaction = finishing ? "goblinDefeat" : targetActor.key + "Hit";
    const tracks = [
      track(lead.id,"approach",0,1080,home,close),
      track(lead.id,"reaping",1080,1920,close,close),
      track(lead.id,"retreat",1920,3000,close,home),
      track(target,reaction,1540,finishing ? Infinity : 1540 + assets[reaction].duration),
    ];
    if (finishing) tracks.push(track(lead.id,"victory",3000,Infinity));
    const cues = [{at:1540, name:"impact", text:finishing ? "Goblin defeated" : "Crestgrave Reaping",
      changes:[damage(target, finishing ? 0 : 52)]}];
    if (finishing) cues.push({at:3000,name:"victory",text:"Mock victory",changes:[]});
    return makeSequence(tracks,cues,finishing ? 4890 : 3000,finishing);
  }

  if (ability === "cinder" || ability === "gate") {
    const isSuper = ability === "gate";
    const affected = isSuper ? [targetActor] : candidates(view,"attack").filter(actor => !actor.unavailable);
    const cue = isSuper ? 1500 : 680;
    const tracks = [
      track(lead.id,ability,0),
      ...(isSuper
        ? [track(lead.id,"gateRear",0,undefined,undefined,undefined,"behind"),
          track(lead.id,"gateWeapon",0,undefined,undefined,undefined,"front")]
        : [track(lead.id,"cinderFx",0,undefined,undefined,undefined,"front")]),
      ...affected.map(actor => track(actor.id, actor.key + "Hit", cue)),
    ];
    return makeSequence(tracks,[{at:cue,name:"impact",text:isSuper ? "Third Gate Obsequy" : "Cinderlung Vesper",
      changes:[...affected.map(actor=>damage(actor.id, isSuper ? 18 : 42)),
        ...(isSuper ? [] : [shift(lead.id,"mp",-4)])], consumeSuper:isSuper}], isSuper ? 2130 : 1550);
  }

  const changes = ability === "brace" ? [status(lead.id,"Guarded")]
    : ability === "heal" ? [shift(target,"hp",21)]
    : [shift(lead.id,"mp",10)];
  return makeSequence(ability === "brace" ? [track(lead.id,"brace",0)] : [],
    [{at:300,name:"impact",text:options[ability === "brace" ? "defend" : ability === "heal" ? "heal" : "items"][0].name,changes}], 850);
}

function makeSequence(tracks,cues,duration,finishing = false) {
  return {tracks,cues,duration,finishing,keys:new Set(tracks.map(clip=>clip.clip))};
}

function slide(track, time) {
  if (!track.from) return undefined;
  if (track.clip !== "approach" && track.clip !== "retreat") return track.from;
  const progress = Math.max(0,Math.min(1,(time - 240)/600));
  return track.from.map((value,i)=>value +(track.to[i] - value)*progress);
}

export function animationPose(sequence, elapsed) {
  const poses=new Map();
  const effects=new Map();
  for (const track of sequence.tracks) {
    if (elapsed < track.start || elapsed >= track.end) continue;
    const time=Math.min(assets[track.clip].duration-1, elapsed-track.start);
    const cue={clip:track.clip,time,anchor:slide(track,time),behind:track.effect === "behind"};
    if (track.effect) {
      if (!effects.has(track.actor)) effects.set(track.actor,[]);
      effects.get(track.actor).push(cue);
    } else {
      poses.set(track.actor,cue);
    }
  }
  return {poses,effects};
}

export function applyCue(view, cue) {
  const feedback=[];
  for(const change of cue.changes) {
    const actor=view.actors.find(actor=>actor.id===change.actor);
    const stat=change.kind;
    if (stat) {
      const before=actor[stat];
      const max=stat==="hp"?actor.maxHp:actor.maxMp;
      actor[stat]=change.mode==="lower"
        ? Math.min(before,change.limit)
        : Math.max(0,Math.min(max,before+change.delta));
      const delta=actor[stat]-before;
      if (delta) feedback.push({actor:actor.id,kind:stat,text:(delta > 0 ? "+" : "−")+Math.abs(delta)+" "+stat.toUpperCase()});
    } else {
      actor.status=change.status;
      feedback.push({actor:actor.id,kind:"status",text:actor.status});
    }
  }
  if(cue.consumeSuper) {
    if(view.superValue) feedback.push({actor:view.activeActor,kind:"super",text:"−"+view.superValue+" Super"});
    view.superActive=false;
    view.activationOffered=false;
    view.superValue=0;
  }
  return feedback;
}

