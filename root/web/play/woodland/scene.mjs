import {artUrl, catalog} from "./catalog.mjs";
import {planMeleeRoute,positionOnRoute,size,sceneViewport,sceneBleed} from "./projection.mjs";

const scale = .72;
const duration = clip => catalog.clips[clip]?.times.reduce((sum, time) => sum + time, 0) ?? 0;

function frameAt(clip, time, loop) {
  const total = clip.times.reduce((sum, duration) => sum + duration, 0);
  let elapsed = loop && total ? time % total : time;
  for (const [index, duration] of clip.times.entries()) {
    if (elapsed < duration) return index;
    elapsed -= duration;
  }
  return Math.max(0, clip.times.length - 1);
}

function movementTiming(clip, length) {
  const times = catalog.clips[clip].times;
  const entry = times[0]+times[1];
  const stride = times.slice(2,-2).reduce((total,time)=>total+time,0);
  // Long detours repeat only the authored walk cycle. Turns and settling stay planted.
  const travel = stride*Math.max(1,Math.ceil(length/640));
  return {clip,entry,stride,travel,total:duration(clip)+travel-stride};
}

function movementFrameTime(timing, time) {
  const strides = time-timing.entry;
  if (strides<0) return time;
  if (strides<timing.travel) return timing.entry+strides%timing.stride;
  return time-(timing.travel-timing.stride);
}

function wait(ms, signal) {
  return new Promise(resolve => {
    if (signal.aborted) { resolve(); return; }
    const stop = () => { clearTimeout(timer); signal.removeEventListener("abort",stop); resolve(); };
    const timer = setTimeout(stop,ms);
    signal.addEventListener("abort",stop,{once:true});
  });
}

export function createScene(viewport, actors, sceneId, {reducedMotion = false} = {}) {
  const still = sceneId === "hub-portal" && reducedMotion;
  const scenery = still ? {before:[{clip:"portal-master",anchor:[0,0]}],after:[]} : catalog.scenes[sceneId];
  viewport.dataset.scene = sceneId;
  const lord = scenery.standard && actors.find(actor => actor.content_id === "goblin_lord");
  const standard = lord ? [lord.anchor[0] + 305 * scale, lord.anchor[1]] : null;
  const world = document.createElement("div");
  world.className = "woodland-world";
  world.setAttribute("aria-hidden","true");
  viewport.prepend(world);
  const layers = new Map();
  const bleeds = new Map();
  let bleedWidth = 0, started = false;
  const artwork = new Map();
  const initial = [
    ...[...scenery.before, ...scenery.after].map(({clip}) => [clip,clip]),
    ...actors.map(actor => [actor.instance_id,catalog.actors[actor.content_id].idle]),
  ];
  if (standard) initial.push(["battle-standard",scenery.standard]);
  const base = new Set(initial.map(([,key]) => key));
  const lifetime = new AbortController();
  const held = new Map();
  let live = new Set();
  let sequence = null;
  let terminalPose = null;
  let frame = 0;
  // Fill the height down to 16:10, trimming at most five percent from each side
  // of the authored frame. Hit targets use the same projection as the artwork.
  const adjust = () => {
    const width = viewport.clientWidth;
    const height = viewport.clientHeight;
    const view = sceneViewport(width,height);
    if (!view) return;
    bleedWidth = sceneBleed(view);
    world.style.transform = `translate(${view.left}px,${view.top}px) scale(${view.scale})`;
    viewport.style.setProperty("--world-left", view.left + "px");
    viewport.style.setProperty("--world-top", view.top + "px");
    viewport.style.setProperty("--world-width", view.width + "px");
    viewport.style.setProperty("--world-height", view.height + "px");
    if (still && started) draw(performance.now());
  };
  const observer = new ResizeObserver(adjust);
  observer.observe(viewport);
  adjust();
  let disposed = false;
  const epoch = performance.now();

  function sheet(id, key) {
    return artwork.get(key)?.images.get(id);
  }

  function prepareSheet(key) {
    const request = new AbortController();
    const entry = {request, images:new Map()};
    artwork.set(key,entry);
    entry.ready = (async () => {
      const response = await fetch(artUrl(catalog.clips[key].path),{signal:request.signal});
      if (!response.ok) throw new Error("Artwork unavailable: "+key);
      const blob = await response.blob();
      request.signal.throwIfAborted();
      entry.url = URL.createObjectURL(blob);
    })().catch(error => {
      if (artwork.get(key) === entry) artwork.delete(key);
      throw error;
    });
    return entry;
  }

  async function load(poses, signal) {
    const requested = poses.map(async ([id,key]) => {
      const entry = artwork.get(key) ?? prepareSheet(key);
      await entry.ready;
      const {signal:released} = entry.request;
      if (released.aborted || entry.images.has(id)) return;
      // Share the fetched sheet, but decode the actual element for each actor.
      const image = new Image();
      image.alt = "";
      image.draggable = false;
      image.src = entry.url;
      await image.decode();
      if (!released.aborted) entry.images.set(id,image);
    });
    signal?.addEventListener("abort",clear,{once:true});
    try {
      const results = await Promise.allSettled(requested);
      const failure = results.find(result => result.status === "rejected");
      if (failure && !signal) throw failure.reason;
    } finally {
      signal?.removeEventListener("abort",clear);
    }
  }

  function release(keys) {
    for (const [key,entry] of artwork) {
      if (keys.has(key)) continue;
      entry.request.abort();
      // Revoke the URL and drop ownership. Clearing src on a detached image
      // can register a document-level viewport listener in Chromium.
      entry.images.clear();
      if (entry.url) URL.revokeObjectURL(entry.url);
      artwork.delete(key);
    }
  }

  function paint(pictures) {
    const visible = new Set();
    const visibleBleeds = new Set();
    for (const [order,{id,key,anchor,t=0,loop=false,magnify=scale,opacity=1,size:drawSize}] of pictures.entries()) {
      const image = sheet(id,key);
      if (!image) continue;
      visible.add(id);
      let layer = layers.get(id);
      if (!layer) {
        layer = document.createElement("div");
        layer.className = "woodland-layer";
        layer.dataset.layer = id;
        layers.set(id, layer);
        world.append(layer);
      }
      if (layer.firstChild !== image) {
        layer.replaceChildren(image);
        layer.dataset.clip = key;
      }
      const clip = catalog.clips[key];
      const [w,h] = clip.cell;
      const f = frameAt(clip, t, loop);
      const [x,y] = anchor;
      const [px,py] = clip.pivot;
      const sx = drawSize ? drawSize[0] / w : magnify;
      const sy = drawSize ? drawSize[1] / h : magnify;
      // Mirror the edge of each full scene layer, not a differently scaled cover plate.
      if (bleedWidth && w === size[0] && h === size[1] && clip.columns === 1 &&
          !clip.times.length && x === 0 && y === 0 && px === 0 && py === 0 && sx === 1 && sy === 1) {
        visibleBleeds.add(id);
        let edges = bleeds.get(id);
        if (!edges) {
          edges = [0,1].map(() => {
            const edge = document.createElement("div");
            edge.className = "woodland-bleed";
            world.append(edge);
            return edge;
          });
          bleeds.set(id,edges);
        }
        for (const [side,edge] of edges.entries()) {
          const css = `left:${side ? size[0] : -bleedWidth}px;width:${bleedWidth}px;` +
            `z-index:${order};opacity:${opacity};background-image:url("${image.src}");` +
            `background-position:${side ? "right" : "left"} top;transform:scaleX(-1);`;
          if (edge.dataset.paint !== css) {edge.style.cssText = css; edge.dataset.paint = css;}
        }
      }
      const css = `width:${w}px;height:${h}px;z-index:${order};opacity:${opacity};` +
        `transform:translate(${x-px*sx}px,${y-py*sy}px) scale(${sx},${sy});`;
      if (layer.dataset.paint !== css) {layer.style.cssText = css; layer.dataset.paint = css;}
      const offset = `translate(${-(f%clip.columns)*w}px,${-Math.floor(f/clip.columns)*h}px)`;
      if (image.style.transform !== offset) image.style.transform = offset;
    }
    for (const [id, layer] of layers) if (!visible.has(id)) {layer.remove();layers.delete(id);}
    for (const [id, edges] of bleeds) if (!visibleBleeds.has(id)) {
      edges.forEach(edge => edge.remove()); bleeds.delete(id);
    }
  }

  function draw(now) {
    if (disposed) return;
    const time = now - epoch;
    // Woodland Road shares the browser clock across its exploration and battle scenes.
    const ambientTime = sceneId === "woodland-road" ? now : time;
    const layerPicture = ({clip, offset = 0, ...paint}) => ({
      id:clip, key:clip, t:ambientTime+offset, loop:true, magnify:1, ...paint,
    });
    const pictures = scenery.before.map(layerPicture);
    if (standard) pictures.push({id:"battle-standard",key:scenery.standard,anchor:standard});
    const age = sequence ? now - sequence.start : 0;
    const actorPictures = actors.map(actor => {
      const defaults = catalog.actors[actor.content_id];
      const finishing = terminalPose?.poses.get(actor.instance_id);
      const resting = held.get(actor.instance_id);
      const p = {id:actor.instance_id,key:resting ?? defaults.idle,anchor:actor.anchor,t:resting?duration(resting):time,loop:!resting,layers:[]};
      if (finishing) return {...p, key:finishing, t:now-terminalPose.start, loop:false};
      if (!sequence || resting) return p;
      const {event, action, approach, retreat, hit, lead, actionTime, end, route} = sequence;
      if (actor.instance_id === event.actor_instance_id && action) {
        const elapsed = Math.max(0,age-lead);
        const returning = age >= lead+actionTime;
        const movement = age<lead ? approach : returning ? retreat : null;
        const movementTime = Math.max(0,returning ? elapsed-actionTime : age);
        const progress = movement ? (movementTime-movement.entry)/movement.travel : 1;
        const ground = route?.length ? positionOnRoute(route,returning ? 1-progress : progress) : actor.anchor;
        const clip = movement?.clip ?? action.clip;
        const t = movement ? movementFrameTime(movement,movementTime) : elapsed;
        const jump = action.lift?.[frameAt(catalog.clips[action.clip],elapsed,false)] ?? 0;
        if (sheet(p.id,clip)) {p.key=clip;p.t=t;p.loop=false;}
        p.depth = ground[1];
        p.anchor = [ground[0],ground[1] - (age>=lead && !returning ? jump*scale : 0)];
        p.layers = (action.layers ?? []).flatMap((layer,i) => {
          const at = elapsed-layer.offset;
          if (age < lead || at < 0 || at >= (layer.flight ?? duration(layer.clip))) return [];
          const target = actors.find(member => member.instance_id === event.target_instance_id);
          let anchor = p.anchor;
          if (layer.place === "target") {
            if (!target || event.hit !== true) return [];
            anchor = [target.anchor[0], target.anchor[1]-145];
          } else if (layer.place === "projectile") {
            if (!target) return [];
            const fraction = at / layer.flight;
            const releaseX = p.anchor[0] + Math.sign(target.anchor[0]-p.anchor[0])*108;
            anchor = [
              releaseX + (target.anchor[0]-releaseX)*fraction,
              p.anchor[1]-150 + (target.anchor[1]-p.anchor[1]+5)*fraction,
            ];
          } else if (layer.place === "standard") {
            if (!standard) return [];
            anchor = [standard[0]+11*scale, standard[1]-529*scale];
          }
          if (layer.shift) anchor = anchor.map((point, axis) => point + layer.shift[axis] * scale);
          return [{id:"effect"+i,key:layer.clip,anchor,t:at,behind:layer.behind,loop:Boolean(layer.flight)}];
        });
      }
      if (actor.instance_id === event.target_instance_id && sheet(p.id,hit) && age>=lead+(action?.impact ?? 0) &&
          age<end && age-lead-(action?.impact ?? 0)<duration(hit)) {
        p.key=hit;p.t=age-lead-(action?.impact ?? 0);p.loop=false;
      }
      return p;
    }).sort((a,b)=>(a.depth ?? a.anchor[1])-(b.depth ?? b.anchor[1]));
    for (const {layers,...pose} of actorPictures) {
      pictures.push(...layers.filter(l=>l.behind), pose, ...layers.filter(l=>!l.behind));
    }
    pictures.push(...scenery.after.map(layerPicture));
    paint(pictures);
    if (!still) frame = requestAnimationFrame(draw);
  }

  async function play(event, feedback, signal, reduced) {
    if (disposed || signal.aborted) return;
    signal = AbortSignal.any([signal,lifetime.signal]);
    const actor = actors.find(member => member.instance_id === event.actor_instance_id);
    const target = actors.find(member => member.instance_id === event.target_instance_id);
    const from = catalog.actors[actor?.content_id];
    const to = catalog.actors[target?.content_id];
    const terminal = event.event_type === "victory" || event.event_type === "defeat";
    if (terminal) {
      const winner = event.event_type === "victory" ? "drifter" : "enemy";
      const poses = actors.flatMap(member => {
        const visuals = catalog.actors[member.content_id];
        const key = member.side === winner && !held.has(member.instance_id) ? visuals.win : visuals.down;
        return key ? [[member.instance_id,key]] : [];
      });
      if (reduced) {
        feedback();
        await wait(50,signal);
        return;
      }
      live = new Set(poses.map(([,key])=>key));
      await load(poses,signal);
      if (disposed || signal.aborted) {clear();return;}
      const ready = new Map(poses.filter(([id,key])=>sheet(id,key)));
      terminalPose = {poses:ready,start:performance.now()};
      feedback();
      await wait(Math.max(420,...Array.from(ready.values(),duration)),signal);
      if (!signal.aborted) {
        for (const [id,key] of ready) held.set(id,key);
      }
      clear();
      return;
    }

    const guard = event.event_type === "defend" && from?.defend;
    const candidate = catalog.actions[event.action_content_id] ??
      (guard ? {clip:guard,impact:220} : null);
    const action = !reduced && actor && candidate ? candidate : null;
    const translate = action?.melee && target && actor.instance_id !== target.instance_id && from.approach && from.retreat;
    const route = translate ? planMeleeRoute(actor,target,actors,action.reach,action.strikeHeight) : null;
    const approach = route?.length ? movementTiming(from.approach,route.length) : null;
    const retreat = route?.length ? movementTiming(from.retreat,route.length) : null;
    const hit = event.damage && !reduced ? to?.hit : null;
    const poses = [
      ...[action?.clip,approach?.clip,retreat?.clip].filter(Boolean).map(key=>[actor.instance_id,key]),
      ...(hit ? [[target.instance_id,hit]] : []),
      ...(action?.layers ?? []).map((layer,i)=>["effect"+i,layer.clip]),
    ];
    live = new Set(poses.map(([,key])=>key));
    await load(poses,signal);
    if (disposed || signal.aborted) {clear();return;}
    const lead = approach?.total ?? 0;
    const actionTime = duration(action?.clip);
    const visualImpact = lead + (action?.impact ?? 0);
    const end = Math.max(lead+actionTime+(retreat?.total ?? 0),visualImpact+duration(hit),
      ...((action?.layers??[]).map(layer=>lead+layer.offset+(layer.flight ?? duration(layer.clip)))), reduced?55:240);
    sequence = {start:performance.now(),event,action,approach,retreat,hit,lead,actionTime,end,route};
    await wait(visualImpact,signal);
    if (!disposed && !signal.aborted) feedback();
    await wait(end-visualImpact,signal);
    clear();
  }

  function clear() {
    sequence = null;
    terminalPose = null;
    live.clear();
    if (!disposed) release(new Set([...base,...held.values()]));
  }

  return {
    async start() {
      await load(initial);
      if (disposed) return;
      started = true;
      draw(performance.now());
    },
    play,
    clear,
    async reconcile(current) {
      const down = current.filter(member=>!member.alive).flatMap(member=>{
        const key=catalog.actors[member.content_id]?.down;
        return key?[[member.instance_id,key]]:[];
      });
      const keys = new Set(down.map(([,key])=>key));
      await load(down,lifetime.signal);
      if (disposed) return;
      held.clear();
      for(const [id,key] of down) if(sheet(id,key))held.set(id,key);
      release(new Set([...base,...keys,...live]));
    },
    dispose() {
      disposed = true;
      lifetime.abort();
      cancelAnimationFrame(frame);
      observer.disconnect();
      release(new Set());
      layers.clear();
      bleeds.clear();
      world.replaceChildren();
      world.remove();
    },
  };
}
