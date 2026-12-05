import { SIZE, assets, formations, dependencies, describeScene, MOTION_ASSETS, MOTION_DURATION } from "./woodland.js";
import {animationPose} from "./mock-battle.js";
import {createCombat} from "./combat-interface.js";

const scene = document.querySelector("#scene-art");
const formationInput = document.querySelector("#formation");
const playButton = document.querySelector("#play-fixture");
const status = document.querySelector("#lab-status");

function createAssetLoader() {
  const entries = new Map();

  async function loadEntry(key, entry) {
    const {signal} = entry.request;
    const response = await fetch(assets[key].url,{signal});
    if(!response.ok)throw new Error("Artwork unavailable: "+key);
    const blob = await response.blob();
    const bitmap = await createImageBitmap(blob);
    try {
      signal.throwIfAborted();
      entry.width=bitmap.width;
      entry.height=bitmap.height;
      entry.url=URL.createObjectURL(blob);
    } finally {
      bitmap.close();
    }
  }

  async function load(keys) {
    await Promise.all([...keys].map(key => {
      if (entries.has(key)) return entries.get(key).ready;
      const entry={request:new AbortController(),width:0,height:0,url:undefined};
      entries.set(key,entry);
      entry.ready=loadEntry(key,entry).catch(error=>{
        if(entries.get(key)===entry)entries.delete(key);
        throw error;
      });
      return entry.ready;
    }));
  }

  function retain(keys) {
    for (const [key, entry] of entries) {
      if (keys.has(key)) continue;
      entries.delete(key);
      entry.request.abort();
      if(entry.url)URL.revokeObjectURL(entry.url);
    }
  }

  function resources() {
    return [...entries].map(([key, {width,height}]) => ({
      key,width,height,rgbaBytes:width*height*4,
    }));
  }

  return {load,retain,resources,source:key=>entries.get(key)?.url};
}

function createPainter(source) {
  const world = document.createElement("div");
  world.className = "lab-world";
  scene.append(world);
  const layers = new Map();
  let previousScale;

  function draw(pictures, geometry) {
    const scale = "scale(" + geometry.scaleX + "," + geometry.scaleY + ")";
    if (scale !== previousScale) {
      world.style.transform = scale;
      previousScale = scale;
    }
    const active = new Set();
    for (const [order, item] of pictures.entries()) {
      active.add(item.id);
      let node = layers.get(item.id);
      if (!node) {
        node = document.createElement("div");
        node.className = "lab-layer";
        node.dataset.layer = item.id;
        layers.set(item.id, node);
        world.append(node);
      }
      node.dataset.clip = item.key;
      const style = [
        "width:" + item.width + "px",
        "height:" + item.height + "px",
        "transform:translate(" + item.x + "px," + item.y + "px) scale(" + item.scale + ")",
        "opacity:" + item.opacity,
        "z-index:" + order,
        'background-image:url("' + source(item.key) + '")',
        "background-position:" + -item.sx + "px " + -item.sy + "px",
      ].join(";");
      if (node.dataset.paint !== style) {
        node.style.cssText = style;
        node.dataset.paint = style;
      }
    }
    for (const [id, node] of layers) {
      if (!active.has(id)) {
        node.remove();
        layers.delete(id);
      }
    }
  }

  return {
    draw,
    dispose() { layers.clear(); world.remove(); },
  };
}

function updateHud({actors:members,activeActor}) {
  const order = document.querySelector("#mock-order");
  const party = document.querySelector("#mock-party");
  order.replaceChildren();
  party.replaceChildren();
  const drifters = members.filter(member => member.faction === "drifter")
    .sort((a,b)=>Number(b.id===activeActor)-Number(a.id===activeActor));
  const enemies = members.filter(member => member.faction === "enemy");
  const queue = [];
  for (let i = 0; i < Math.max(drifters.length, enemies.length); i++) {
    if (drifters[i]) queue.push(drifters[i]);
    if (enemies[i]) queue.push(enemies[i]);
  }
  document.querySelector("#mock-order-extra").textContent = queue.length > 4 ? "+" + (queue.length - 4) : "";
  for (const member of queue) {
    const turn = document.createElement("li");
    turn.dataset.faction = member.faction;
    turn.dataset.actor = member.id;
    if(member.id===activeActor)turn.setAttribute("aria-current","true");
    turn.title = member.name;
    turn.setAttribute("aria-label", member.shortName.startsWith("Goblin I") ? member.shortName : member.name);
    turn.textContent = member.shortName;
    order.append(turn);
  }
  for (const member of drifters) {
    if (member.hp === undefined) continue;
    const row = document.createElement("li");
    row.dataset.actor=member.id;
    if(member.id===activeActor)row.setAttribute("aria-current","true");
    const name = document.createElement("span");
    name.textContent = member.shortName;
    const gauge = document.createElement("meter");
    gauge.min = 0;
    gauge.max = member.maxHp ?? 100;
    gauge.value = member.hp;
    gauge.setAttribute("aria-label", member.name + " mock hit points");
    row.append(name, gauge);
    party.append(row);
  }
}

const loader = createAssetLoader();
let painter;
let active;
let generation = 0;
let frameRequest;
let start;
let ambient = 0;
let actorTime = 0;
let ambientEpoch;
let actorEpoch;
let lastExecution;
let motionTime = null;
let motion;
let motionEpoch = 0;
let load;
let state = "idle";
let currentScene = {actors: [], pictures: []};
let execution;
let held;
let epoch = 0;
const idleExecution = () => ({active:false,cue:null,feedback:[]});
let geometry;
let resizePending = true;

function updateGeometry() {
  const dpr = devicePixelRatio;
  if (!resizePending && geometry?.dpr === dpr) return geometry;
  const rect = scene.getBoundingClientRect();
  const width = Math.max(1, Math.floor(rect.width * dpr));
  const height = Math.max(1, Math.floor(rect.height * dpr));
  geometry = {dpr, width, height, scaleX: width / (SIZE[0] * dpr), scaleY: height / (SIZE[1] * dpr)};
  resizePending = false;
  return geometry;
}

function draw() {
  if (!active || !painter) return;
  const playback = execution?.pose ?? held?.pose;
  currentScene = describeScene(active, ambient, motionTime, playback, actorTime);
  painter.draw(currentScene.pictures, updateGeometry());
  combat.paintMarkers(currentScene.actors);
}

const viewport = new ResizeObserver(() => {
  resizePending = true;
  if (frameRequest === undefined) draw();
});
viewport.observe(scene);

function stopClock() {
  if (frameRequest !== undefined) cancelAnimationFrame(frameRequest);
  frameRequest = undefined;
  start = undefined;
}

function tick(now) {
  frameRequest = undefined;
  if (!painter) return;
  ambientEpoch ??= now;
  actorEpoch ??= now;
  ambient = Math.max(0,now-ambientEpoch);
  actorTime = Math.max(0,now-actorEpoch);
  combat.pollGamepad();
  const sample=execution?.ready ? execution : null;
  advanceExecution(now);
  if (motion && !motion.complete) {
    start ??= now;
    motionTime = now - start;
    if (motion.previous !== undefined) motion.intervals.push(now - motion.previous);
    motion.previous = now;
    motion.samples++;
    if (motionTime >= MOTION_DURATION) {
      motionTime = null;
      motion.complete = true;
      playButton.setAttribute("aria-disabled", "false");
      loader.retain(dependencies(active));
    }
  }
  draw();
  if(sample) {
    const drawn=performance.now()-sample.inputAt;
    sample.firstFrameMs ??= drawn;
    if(sample.nextCue)sample.firstFeedbackMs ??= drawn;
  }
  frameRequest = requestAnimationFrame(tick);
}

function resumeClock() {
  if (frameRequest === undefined) frameRequest = requestAnimationFrame(tick);
}

const viewedKeys = () => new Set([...(active ? dependencies(active) : []), ...(held?.keys ?? [])]);

function recordExecution(running,result) {
  const sorted=[...running.intervals].sort((a,b)=>a-b);
  lastExecution={
    result, cues:running.nextCue, assetReadyMs:running.assetReadyMs, firstFrameMs:running.firstFrameMs,
    firstFeedbackMs:running.firstFeedbackMs, peakEstimatedRgbaBytes:running.peakEstimatedRgbaBytes,
    durationMs:performance.now()-running.inputAt, samples:sorted.length,
    p95Ms:sorted[Math.floor((sorted.length-1)*.95)] ?? null,
    long25:sorted.filter(value=>value>25).length, long50:sorted.filter(value=>value>50).length,
  };
}

function clearExecution({clearHold = false,result = "interrupted"} = {}) {
  epoch++;
  if(execution)recordExecution(execution,result);
  execution = undefined;
  if (clearHold) held = undefined;
  loader.retain(viewedKeys());
  draw();
}

async function beginExecution(sequence, callbacks) {
  const signature = ++epoch;
  motionEpoch++;
  motion = undefined;
  motionTime = null;
  if(state==="loading-motion"){
    state="ready";
    status.textContent="";
  }
  loader.retain(viewedKeys());
  playButton.disabled = true;
  execution={sequence,callbacks,start:undefined,nextCue:0,cue:null,feedback:[],inputAt:performance.now(),intervals:[]};
  try {
    await loader.load(sequence.keys);
    if (signature !== epoch) return;
    execution.ready=true;
    execution.assetReadyMs=performance.now()-execution.inputAt;
    execution.peakEstimatedRgbaBytes=loader.resources().reduce((total,item)=>total+item.rgbaBytes,0);
    callbacks.ready();
    resumeClock();
  } catch {
    if (signature !== epoch) return;
    clearExecution({result:"load-failed"});
    playButton.disabled = false;
    callbacks.failed();
  }
}

function advanceExecution(now) {
  const running=execution;
  if(!running?.ready)return;
  running.start ??= now;
  if(running.previous!==undefined)running.intervals.push(now-running.previous);
  running.previous=now;
  const elapsed=now-running.start;
  while(running.sequence.cues[running.nextCue]?.at <= elapsed) {
    const cue=running.sequence.cues[running.nextCue++];
    running.cue=cue.name;
    running.feedback=running.callbacks.cue(cue);
  }
  running.pose=animationPose(running.sequence,elapsed);
  if(elapsed < running.sequence.duration)return;
  if(running.sequence.finishing){
    held={pose:running.pose,keys:new Set(["victory","goblinDefeat"])};
  }
  recordExecution(running,"completed");
  execution=undefined;
  loader.retain(viewedKeys());
  playButton.disabled=Boolean(held);
  running.callbacks.complete();
}

const combat=createCombat({
  begin:beginExecution,
  interrupt(){clearExecution();playButton.disabled=false;},
  onView:updateHud,
  redraw:draw,
  superOffered:new URLSearchParams(location.search).get("super")!=="unavailable",
});

async function select(formation) {
  if (!Object.hasOwn(formations, formation)) return;
  const request = ++generation;
  motionEpoch++;
  combat.cancelForSceneChange();
  combat.setBusy(true);
  clearExecution({clearHold:true});
  const wanted = dependencies(formation);
  loader.retain(new Set([...wanted, ...(active ? dependencies(active) : [])]));
  stopClock();
  motionTime = null;
  motion = undefined;
  draw();
  state = "loading";
  formationInput.value = formation;
  playButton.disabled = true;
  status.textContent = "Loading formation…";
  const started = performance.now();
  const existing = new Set(loader.resources().filter(asset => asset.width).map(asset => asset.key));
  try {
    await loader.load(wanted);
    if (request !== generation) return;
    active = formation;
    painter ??= createPainter(loader.source);
    loader.retain(wanted);
    load = {
      readyMs: performance.now() - started,
      reusedKeys: [...wanted].filter(key => existing.has(key)),
    };
    motionTime = null;
    actorTime = 0;
    actorEpoch = performance.now();
    combat.setBusy(false);
    combat.reset(active);
    state = "ready";
    status.textContent = "";
    playButton.disabled = false;
    playButton.removeAttribute("aria-disabled");
    resizePending = true;
    draw();
    resumeClock();
  } catch {
    if (request !== generation) return;
    state = "error";
    loader.retain(active ? dependencies(active) : new Set());
    formationInput.value = active ?? formation;
    playButton.disabled = !active;
    playButton.removeAttribute("aria-disabled");
    status.textContent = "That formation could not load. Select a formation to retry.";
    combat.setBusy(false,true);
    if (active) resumeClock();
  }
}

async function prepareMotion() {
  if (!active || execution || held || state === "loading" || state === "loading-motion") return false;
  const request = generation;
  const signature = ++motionEpoch;
  const started = performance.now();
  state = "loading-motion";
  playButton.setAttribute("aria-disabled", "true");
  status.textContent = "Loading movement…";
  try {
    await loader.load(MOTION_ASSETS);
    if (request !== generation || signature !== motionEpoch) return false;
    state = "ready";
    status.textContent = "";
    resizePending = true;
    const resources = loader.resources().filter(entry => MOTION_ASSETS.includes(entry.key));
    return {readyMs: performance.now() - started, rgbaBytes: resources.reduce((total, entry) => total + entry.rgbaBytes, 0)};
  } catch {
    if (request !== generation || signature !== motionEpoch) return false;
    loader.retain(dependencies(active));
    state = "error";
    playButton.setAttribute("aria-disabled", "false");
    status.textContent = "Movement artwork could not load. The formation is still available.";
    return false;
  }
}

async function play() {
  if (motion && !motion.complete) return;
  const prepared = await prepareMotion();
  if (!prepared) return;
  start = undefined;
  motion = {...prepared, complete: false, intervals: [], samples: 0};
  resumeClock();
}

const lab = {
  select,
  freeze() {
    stopClock();
    motionEpoch++;
    motion = undefined;
    motionTime = null;
    ambient = actorTime = 0;
    resizePending = true;
    if (active) loader.retain(dependencies(active));
    draw();
  },
  async previewMotion(time) {
    const prepared = await prepareMotion();
    if (!prepared) return;
    stopClock();
    motion = undefined;
    motionTime = Math.min(MOTION_DURATION - 1, Math.max(0, time));
    ambient = motionTime;
    draw();
    playButton.setAttribute("aria-disabled", "false");
  },
  dispose() {
    generation++;
    motionEpoch++;
    epoch++;
    execution=held=undefined;
    ambientEpoch=actorEpoch=undefined;
    ambient=actorTime=0;
    combat.dispose();
    document.querySelector("#mock-order").replaceChildren();
    document.querySelector("#mock-party").replaceChildren();
    document.querySelector("#mock-order-extra").textContent="";
    stopClock();
    painter?.dispose();
    painter = undefined;
    loader.retain(new Set());
    active = undefined;
    motion = undefined;
    motionTime = null;
    load = undefined;
    currentScene = {actors: [], pictures: []};
    state = "disposed";
    playButton.disabled = true;
  },
  inspect() {
    const viewport = updateGeometry();
    const resources = loader.resources();
    const times = motion ? [...motion.intervals].sort((a, b) => a - b) : [];
    return {
      state, formation: active, bounds: SIZE, screen: [innerWidth, innerHeight],
      renderedPixels: [viewport.width, viewport.height], actors: currentScene.actors,
      drawOrder: currentScene.pictures.map(picture => picture.id),
      resources, liveAssets: resources.length, load,
      execution: execution ? {active:true,cue:execution.cue,feedback:execution.feedback} : idleExecution(),
      lastExecution, clocks:{ambientMs:ambient,actorMs:actorTime},
      rgbaBytes: resources.reduce((total, entry) => total + entry.rgbaBytes, 0),
      motion: motion && {
        complete: motion.complete, samples: motion.samples,
        readyMs: motion.readyMs, rgbaBytes: motion.rgbaBytes,
        p95Ms: times[Math.floor((times.length - 1) * .95)] ?? null,
      },
      cleanup: {nodes: scene.querySelectorAll("*").length, refs: resources.length, scheduled: frameRequest !== undefined},
    };
  },
};

window.woodlandLab = lab;
formationInput.addEventListener("change", () => select(formationInput.value));
playButton.addEventListener("click", play);
window.addEventListener("pagehide", lab.dispose);
const requested = new URLSearchParams(location.search).get("formation");
document.querySelector("#reset-fixture").addEventListener("click",()=>select(active ?? "2v2"));
select(Object.hasOwn(formations, requested) ? requested : "2v2");

