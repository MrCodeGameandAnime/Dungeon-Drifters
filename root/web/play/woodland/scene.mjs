import {artUrl, catalog} from "./catalog.mjs";
import {size} from "./projection.mjs";

const scale = .72;
const scenery = ["background", "midground", "ground", "leaves", "foreground"];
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

function wait(ms, signal) {
  return new Promise(resolve => {
    if (signal.aborted) { resolve(); return; }
    const stop = () => { clearTimeout(timer); signal.removeEventListener("abort",stop); resolve(); };
    const timer = setTimeout(stop,ms);
    signal.addEventListener("abort",stop,{once:true});
  });
}

export function createScene(viewport, actors) {
  const world = document.createElement("div");
  world.className = "woodland-world";
  world.setAttribute("aria-hidden","true");
  viewport.prepend(world);
  const layers = new Map();
  const artwork = new Map();
  const base = new Set([...scenery,...actors.map(actor => catalog.actors[actor.content_id].idle)]);
  const held = new Map();
  let live = new Set();
  let sequence = null;
  let terminalPose = null;
  let frame = 0;
  const adjust = () => {
    world.style.transform = `scale(${viewport.clientWidth / size[0]})`;
  };
  const observer = new ResizeObserver(adjust);
  observer.observe(viewport);
  adjust();
  let disposed = false;
  const epoch = performance.now();

  async function load(ids) {
    const requested = ids.map(id => {
      if (artwork.has(id)) return artwork.get(id).ready;
      const request = new AbortController();
      const entry = {request};
      entry.ready = (async () => {
        const response = await fetch(artUrl(catalog.clips[id].path),{signal:request.signal});
        if (!response.ok) throw new Error("Artwork unavailable: "+id);
        const blob = await response.blob();
        const decoded = await createImageBitmap(blob);
        try {
          request.signal.throwIfAborted();
          entry.url = URL.createObjectURL(blob);
        } finally { decoded.close(); }
      })().catch(error => {
        if (artwork.get(id) === entry) artwork.delete(id);
        throw error;
      });
      artwork.set(id,entry);
      return entry.ready;
    });
    await Promise.all(requested);
  }

  function release(ids) {
    for (const [id, entry] of artwork) {
      if (ids.has(id)) continue;
      entry.request.abort();
      if (entry.url) URL.revokeObjectURL(entry.url);
      artwork.delete(id);
    }
  }

  function paint(pictures) {
    const visible = new Set();
    for (const [order,{id,key,anchor,t=0,loop=false,magnify=scale,opacity=1}] of pictures.entries()) {
      const url = artwork.get(key)?.url;
      if (!url) continue;
      visible.add(id);
      let layer = layers.get(id);
      if (!layer) {
        layer = document.createElement("div");
        layer.className = "woodland-layer";
        layer.dataset.layer = id;
        layers.set(id, layer);
        world.append(layer);
      }
      if (layer.dataset.clip !== key) layer.dataset.clip = key;
      const clip = catalog.clips[key];
      const [w,h] = clip.cell;
      const f = frameAt(clip, t, loop);
      const [x,y] = anchor;
      const [px,py] = clip.pivot;
      const css = `width:${w}px;height:${h}px;z-index:${order};opacity:${opacity};` +
        `transform:translate(${x-px*magnify}px,${y-py*magnify}px) scale(${magnify});` +
        `background-image:url("${url}");background-position:${-(f%clip.columns)*w}px ${-Math.floor(f/clip.columns)*h}px`;
      if (layer.dataset.paint !== css) {layer.style.cssText = css; layer.dataset.paint = css;}
    }
    for (const [id, layer] of layers) if (!visible.has(id)) {layer.remove();layers.delete(id);}
  }

  function draw(now) {
    if (disposed) return;
    const time = now - epoch;
    const pictures = scenery.slice(0,-1).map(key => ({id:key,key,
      anchor:key === "leaves"?[330,350]:[0,0], t:time, loop:true, magnify:1, opacity:key === "leaves"?.82:1}));
    const age = sequence ? now - sequence.start : 0;
    const actorPictures = actors.map(actor => {
      const defaults = catalog.actors[actor.content_id];
      const finishing = terminalPose?.poses.get(actor.instance_id);
      const resting = held.get(actor.instance_id);
      const p = {id:actor.instance_id,key:resting ?? defaults.idle,anchor:actor.anchor,t:resting?duration(resting):time,loop:!resting,layers:[]};
      if (finishing) return {...p, key:finishing, t:now-terminalPose.start, loop:false};
      if (!sequence || resting) return p;
      const {event, action, approach, retreat, hit, lead, actionTime, end, reach} = sequence;
      if (actor.instance_id === event.actor_instance_id && action) {
        const elapsed = Math.max(0,age-lead);
        const returning = age >= lead + actionTime;
        let distance = lead ? Math.min(1,age/lead) : 1;
        if (returning && retreat) distance = Math.max(0,1-(age-lead-actionTime)/duration(retreat));
        const offset = reach * distance;
        const clip = age < lead ? approach : returning ? (retreat ?? action.clip) : action.clip;
        const t = age < lead ? age : returning && retreat ? elapsed-actionTime : elapsed;
        const jump = action.lift?.[frameAt(catalog.clips[action.clip],elapsed,false)] ?? 0;
        p.anchor = [actor.anchor[0]+offset,actor.anchor[1]];
        if (artwork.get(clip)?.url) {p.key=clip;p.t=t;p.loop=false;}
        p.depth = p.anchor[1];
        p.anchor = [p.anchor[0],p.anchor[1] - (age>=lead && !returning ? jump*scale : 0)];
        p.layers = (action.layers ?? []).flatMap((layer,i) => {
          const at = elapsed-layer.offset;
          if (age<lead || at<0 || at>=duration(layer.clip) || (layer.place==="target" && event.hit !== true)) return [];
          const target = actors.find(member => member.instance_id === event.target_instance_id);
          if (layer.place==="target" && !target) return [];
          const [x,y] = layer.place==="target" ? target.anchor : p.anchor;
          return [{id:"effect"+i,key:layer.clip,anchor:[x,layer.place==="target"?y-145:y],t:at,behind:layer.behind}];
        });
      }
      if (actor.instance_id === event.target_instance_id && artwork.get(hit)?.url && age>=lead+(action?.impact ?? 0) &&
          age<end && age-lead-(action?.impact ?? 0)<duration(hit)) {
        p.key=hit;p.t=age-lead-(action?.impact ?? 0);p.loop=false;
      }
      return p;
    }).sort((a,b)=>(a.depth ?? a.anchor[1])-(b.depth ?? b.anchor[1]));
    for (const {layers,...pose} of actorPictures) {
      pictures.push(...layers.filter(l=>l.behind), pose, ...layers.filter(l=>!l.behind));
    }
    pictures.push({id:"foreground",key:"foreground",anchor:[0,0],magnify:1});
    paint(pictures);
    frame = requestAnimationFrame(draw);
  }

  async function play(event, feedback, signal, reduced) {
    if (disposed || signal.aborted) return;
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
      await load(poses.map(([,key])=>key)).catch(()=>{});
      if (disposed || signal.aborted) {clear();return;}
      const ready = new Map(poses.filter(([,key])=>artwork.get(key)?.url));
      terminalPose = {poses:ready,start:performance.now()};
      feedback();
      await wait(Math.max(420,...Array.from(ready.values(),duration)),signal);
      for (const [id,key] of ready) held.set(id,key);
      terminalPose = null;
      return;
    }

    const candidate = catalog.actions[event.action_content_id];
    const action = !reduced && actor && candidate ? candidate : null;
    const translate = action?.melee && target && actor.instance_id !== target.instance_id;
    const approach = translate ? from.approach : null;
    const retreat = translate ? from.retreat : null;
    const gap = translate ? target.anchor[0]-actor.anchor[0] : 0;
    const reach = approach && retreat ? Math.sign(gap)*Math.max(0,Math.abs(gap)-205) : 0;
    const hit = event.damage && !reduced ? to?.hit : null;
    const ids = [action?.clip,approach,retreat,hit,...(action?.layers??[]).map(layer=>layer.clip)].filter(Boolean);
    live = new Set(ids);
    await load(ids).catch(()=>{});
    if (disposed || signal.aborted) {clear();return;}
    const lead = duration(approach);
    const actionTime = duration(action?.clip);
    const visualImpact = lead + (action?.impact ?? 0);
    const end = Math.max(lead+actionTime+duration(retreat),visualImpact+duration(hit),
      ...((action?.layers??[]).map(layer=>lead+layer.offset+duration(layer.clip))), reduced?55:240);
    sequence = {start:performance.now(),event,action,approach,retreat,hit,lead,actionTime,end,reach};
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
      await load([...base]);
      if (!disposed) frame = requestAnimationFrame(draw);
    },
    play,
    clear,
    async reconcile(current) {
      const down = current.filter(member=>!member.alive).flatMap(member=>{
        const key=catalog.actors[member.content_id]?.down;
        return key?[[member.instance_id,key]]:[];
      });
      const keys = new Set(down.map(([,key])=>key));
      await load([...keys]).catch(()=>{});
      if (disposed) return;
      held.clear();
      for(const [id,key] of down) if(artwork.get(key)?.url)held.set(id,key);
      release(new Set([...base,...keys,...live]));
    },
    dispose() {
      disposed = true;
      cancelAnimationFrame(frame);
      observer.disconnect();
      release(new Set());
      layers.clear();
      world.remove();
    },
  };
}
