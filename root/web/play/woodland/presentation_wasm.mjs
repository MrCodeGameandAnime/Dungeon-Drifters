import {createScene} from "./scene.mjs";
import {artUrl,catalog} from "./catalog.mjs";

const pictureBytes = 56, pictureCapacity = 128, cueCapacity = 256, clipCapacity = 512;
const encoder = new TextEncoder();
const ms = value => Math.max(0, Math.min(0xffffffff, Math.floor(value)));

async function fetchBytes(url, signal) {
  const response = await fetch(url, {signal, cache:"no-cache"});
  if (!response.ok) throw Error(`Presentation resource unavailable: ${url}`);
  return new Uint8Array(await response.arrayBuffer());
}
async function verified(url, expected, signal) {
  const bytes = await fetchBytes(url, signal);
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  const actual = Array.from(new Uint8Array(hash), n=>n.toString(16).padStart(2,"0")).join("");
  if (actual !== expected) throw Error(`Presentation resource changed: ${url}`);
  return bytes;
}
function parse(bytes) { return JSON.parse(new TextDecoder().decode(bytes)); }

const verifiedModules=new Map();
async function importVerified(bytes, digest) {
  let ready=verifiedModules.get(digest);
  if (!ready) {
    ready=(async()=>{
      const url=URL.createObjectURL(new Blob([bytes],{type:"text/javascript"}));
      try { return await import(url); }
      finally { URL.revokeObjectURL(url); }
    })();
    verifiedModules.set(digest,ready);
    if (verifiedModules.size>4) verifiedModules.delete(verifiedModules.keys().next().value);
    ready.catch(()=>{if (verifiedModules.get(digest)===ready) verifiedModules.delete(digest);});
  }
  return ready;
}

// Also used by the diagnostic warm-module control. Never import a URL before
// verifying the bytes that will actually execute.
export async function preloadPresentationGlue(base, signal) {
  base=new URL(base);
  const manifest=parse(await fetchBytes(new URL("manifest.json",base),signal));
  if (manifest.schema!==1 || manifest.sdk!=="7.0.5") throw Error("Unsupported presentation package");
  const digest=manifest.files["present.mjs"];
  return importVerified(await verified(new URL("present.mjs",base),digest,signal),digest);
}

// One module and bundle per host; plans and their cursors are explicitly released.
export async function loadPresentation(base = new URL("../presentation-proof/", import.meta.url), signal) {
  base = new URL(base);
  const manifest = parse(await fetchBytes(new URL("manifest.json", base), signal));
  if (manifest.schema !== 1 || manifest.sdk !== "7.0.5") throw Error("Unsupported presentation package");
  const names = ["bundle.json","assets.browser.json","present.mjs","present.wasm"];
  // Compile while the remaining package files are being verified. Nothing is
  // instantiated until the complete package has passed its digest checks.
  const compiled = fetchBytes(new URL("present.wasm", base), signal).then(async bytes=>{
    const [hash, module] = await Promise.all([crypto.subtle.digest("SHA-256", bytes), WebAssembly.compile(bytes)]);
    const actual=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,"0")).join("");
    if (actual!==manifest.files["present.wasm"]) throw Error("Presentation resource changed: present.wasm");
    return module;
  });
  const [bundleBytes, mapBytes, glueBytes, wasm] = await Promise.all([
    ...names.slice(0,3).map(name=>verified(new URL(name, base), manifest.files[name], signal)), compiled,
  ]);
  const bundle = parse(bundleBytes), assets = parse(mapBytes);
  if (bundle.schema !== 1) throw Error("Unsupported presentation bundle");
  for (const [key, clip] of Object.entries(bundle.clips))
    if (assets[key]?.sha256 !== clip.sha256) throw Error(`Invalid presentation asset: ${key}`);
  const {default:createModule}=await importVerified(glueBytes,manifest.files["present.mjs"]);
  const module = await createModule({instantiateWasm(imports, receive) {
    const instance=new WebAssembly.Instance(wasm, imports); receive(instance, wasm); return instance.exports;
  }});
  function withBytes(bytes, callback) {
    const ptr = module._malloc(bytes.length || 1);
    if (!ptr) throw Error("Presentation allocation failed");
    try { module.HEAPU8.set(bytes,ptr); return callback(ptr); }
    finally { module._free(ptr); }
  }
  const error = () => Error(module.UTF8ToString(module._dd_error()) || "Presentation operation failed");
  const handle = withBytes(bundleBytes, ptr=>module._dd_load(ptr,bundleBytes.length));
  if (!handle) throw error();
  const clips = [];
  for (const [key,index] of Object.entries(bundle.indices.clips)) clips[index] = key;
  let closed = false, plans = 0;
  const release = () => {
    if (closed && !plans && handle && !released) { module._dd_release_bundle(handle); released = true; }
  };
  let released = false;
  function createPlan(input) {
    if (closed) throw Error("Presentation package is closed");
    const bytes = encoder.encode(JSON.stringify(input));
    const plan = withBytes(bytes, ptr=>module._dd_prepare(handle,ptr,bytes.length));
    if (!plan) throw error();
    const packet = module._malloc(pictureBytes*pictureCapacity);
    const cues = module._malloc(8*cueCapacity);
    const need = module._malloc(4);
    if (!packet || !cues || !need) {
      if (packet) module._free(packet);
      if (cues) module._free(cues);
      if (need) module._free(need);
      module._dd_release_plan(plan); throw Error("Presentation buffer allocation failed");
    }
    plans++;
    let disposed = false, cancelled = false;
    const ids = new Map();
    function id(index) {
      if (!ids.has(index)) ids.set(index,module.UTF8ToString(module._dd_name(plan,index)));
      return ids.get(index);
    }
    function live() { if (disposed || cancelled) throw Error("Presentation plan is closed"); }
    return {
      duration:module._dd_duration(plan),
      requiredClips() {
        live();
        // The picture buffer also holds the bounded array of clip IDs.
        const count=module._dd_required_clips(plan,packet,clipCapacity,need);
        if (count<0) throw error();
        const view=new DataView(module.HEAPU8.buffer), result=[];
        for (let i=0;i<count;i++) {
          const clip=clips[view.getUint32(packet+i*4,true)];
          if (!clip) throw Error("Unknown presentation clip");
          result.push(clip);
        }
        return result;
      },
      clipUses() {
        live();
        const count=module._dd_clip_uses(plan,packet,clipCapacity,need);
        if (count<0) throw error();
        const view=new DataView(module.HEAPU8.buffer), result=[];
        for (let i=0;i<count;i++) {
          const clip=clips[view.getUint32(packet+i*8,true)];
          if (!clip) throw Error("Unknown presentation clip");
          result.push({clip,firstMs:view.getUint32(packet+i*8+4,true)});
        }
        return result;
      },
      sample(sceneTime, beatTime) {
        live();
        const count = module._dd_sample(plan,ms(sceneTime),ms(beatTime),packet,pictureCapacity,need);
        if (count < 0) throw error();
        // Allocations may grow Wasm memory: never retain a view across a call.
        const view = new DataView(module.HEAPU8.buffer);
        const pictures = [];
        for (let i=0;i<count;i++) {
          const at=packet+i*pictureBytes, clip=clips[view.getUint32(at+4,true)];
          pictures.push({id:id(view.getUint32(at,true)),clip,frame:view.getUint32(at+8,true),
            order:view.getUint32(at+12,true),x:view.getFloat64(at+16,true),y:view.getFloat64(at+24,true),
            width:view.getFloat64(at+32,true),height:view.getFloat64(at+40,true),opacity:view.getFloat64(at+48,true)});
        }
        return pictures;
      },
      advance(time, silent = false) {
        live();
        const count=module._dd_advance(plan,ms(time),silent?1:0,cues,cueCapacity,need);
        if (count<0) throw Error("Invalid presentation cursor");
        const view=new DataView(module.HEAPU8.buffer), result=[];
        for (let i=0;i<count;i++) result.push({id:id(view.getUint32(cues+i*8,true)),time:view.getUint32(cues+i*8+4,true)});
        return result;
      },
      cancel() { if (!disposed && !cancelled) { module._dd_cancel(plan); cancelled=true; } },
      dispose() {
        if (disposed) return;
        disposed=true; module._dd_release_plan(plan); module._free(packet); module._free(cues); module._free(need);
        plans--; release();
      },
    };
  }
  function projectViewport(width, height) {
    const ptr = module._malloc(40);
    if (!ptr) throw Error("Viewport allocation failed");
    try {
      if (module._dd_scene_viewport(width, height, ptr) !== 0) throw Error("Invalid viewport");
      const values = new Float64Array(module.HEAPU8.buffer, ptr, 5);
      const [left, top, widthPx, heightPx, scale] = values;
      return {left, top, width:widthPx, height:heightPx, scale};
    } finally { module._free(ptr); }
  }
  return {bundle,assets,createPlan,projectViewport,
    memoryBytes:()=>module.HEAPU8.byteLength,
    dispose() { closed=true; release(); },
  };
}

// Only consumes explicit source cells and destination rectangles from the evaluator.
export function createPacketPainter(viewport, runtime, images = new Map()) {
  const world=document.createElement("div"); world.className="woodland-world";
  world.setAttribute("aria-hidden","true"); viewport.prepend(world);
  const layers=new Map();
  let disposed=false;
  const adjust=()=>{
    const w=viewport.clientWidth,h=viewport.clientHeight;
    if (!w || !h) return;
    const {left,top,width,height,scale:factor}=runtime.projectViewport(w,h);
    world.style.transform=`translate(${left}px,${top}px) scale(${factor})`;
    for (const [key,value] of Object.entries({left,top,width,height}))
      viewport.style.setProperty(`--world-${key}`,value+"px");
  };
  const observer=new ResizeObserver(adjust); observer.observe(viewport); adjust();
  async function ensure(keys) {
    await Promise.all([...new Set(keys)].filter(Boolean).map(key=>{
      if (images.has(key)) return images.get(key);
      const asset=runtime.assets[key]; if (!asset) throw Error(`Unsupported clip: ${key}`);
      const image=new Image(); image.decoding="async"; image.src=artUrl(asset.path);
      const ready=image.decode().then(()=>image).catch(error=>{images.delete(key);throw error;});
      images.set(key,ready); return ready;
    }));
  }
  const decoded=new Map();
  async function prepare(keys) {
    const unique=[...new Set(keys)].filter(Boolean);
    const loading=ensure(unique), refs=unique.map(key=>images.get(key));
    await loading;
    const ready=await Promise.all(refs);
    if (!disposed) unique.forEach((key,i)=>{if (images.get(key)===refs[i]) decoded.set(key,ready[i]);});
  }
  function paint(pictures) {
    if (disposed) return;
    const visible=new Set();
    for (const p of pictures) {
      const source=decoded.get(p.clip); if (!source) throw Error(`Clip not prepared: ${p.clip}`);
      visible.add(p.id);
      let layer=layers.get(p.id);
      if (!layer) {
        layer=document.createElement("div"); layer.className="woodland-layer"; layer.dataset.layer=p.id;
        layers.set(p.id,layer); world.append(layer);
      }
      if (layer.dataset.clip!==p.clip || layer.dataset.frozen) {
        const image=source.cloneNode(); image.alt=""; image.draggable=false;
        layer.replaceChildren(image); layer.dataset.clip=p.clip;delete layer.dataset.frozen;
      }
      if (layer.dataset.frame!==String(p.frame)) layer.dataset.frame=String(p.frame);
      const c=runtime.bundle.clips[p.clip], [w,h]=c.cell;
      const style=`width:${w}px;height:${h}px;z-index:${p.order};opacity:${p.opacity};`+
        `transform:translate(${p.x}px,${p.y}px) scale(${p.width/w},${p.height/h});`;
      if (layer.dataset.paint!==style) { layer.style.cssText=style; layer.dataset.paint=style; }
      const offset=`translate(${-(p.frame%c.columns)*w}px,${-Math.floor(p.frame/c.columns)*h}px)`;
      if (layer.firstChild.style.transform!==offset) layer.firstChild.style.transform=offset;
    }
    for (const [id,layer] of layers) if (!visible.has(id)) {layer.remove();layers.delete(id);}
  }
  function snapshotLayers(keys) {
    return [...layers.values()].filter(layer=>keys.has(layer.dataset.clip) && !layer.dataset.frozen);
  }
  function snapshotBytes(keys) {
    return snapshotLayers(keys).reduce((sum,layer)=>{
      const [w,h]=runtime.bundle.clips[layer.dataset.clip].cell;
      // Allow for the canvas backing store and its displayed copy.
      return sum+8*w*h+65536;
    },0);
  }
  function snapshot(keys) {
    for (const layer of snapshotLayers(keys)) {
      const clip=layer.dataset.clip, c=runtime.bundle.clips[clip], [w,h]=c.cell;
      const source=decoded.get(clip), frame=Number(layer.dataset.frame);
      if (!source || !Number.isInteger(frame)) throw Error("Cannot snapshot an unprepared frame");
      const canvas=document.createElement("canvas");canvas.width=w;canvas.height=h;canvas.style.display="block";
      const context=canvas.getContext("2d");
      if (!context) throw Error("Frame snapshot unavailable");
      context.drawImage(source,(frame%c.columns)*w,Math.floor(frame/c.columns)*h,w,h,0,0,w,h);
      layer.replaceChildren(canvas);layer.dataset.frozen="1";
    }
  }
  return {prepare,paint,snapshot,snapshotBytes,
    publish(key,image) {
      if (disposed) return;
      if (!runtime.assets[key]) throw Error(`Unsupported clip: ${key}`);
      decoded.set(key,image);
    },
    // The deadline adapter owns its image map and releases only unpinned keys.
    release(keys) { for (const key of keys) {decoded.delete(key);images.delete(key);} },
    dispose() {
      if (disposed) return;
      disposed=true; observer.disconnect(); layers.clear(); decoded.clear(); images.clear(); world.remove();
      for (const key of ["left","top","width","height"]) viewport.style.removeProperty(`--world-${key}`);
    },
  };
}

function wait(time, signal) {
  return new Promise(resolve=>{
    if (signal.aborted) {resolve(false);return;}
    const finish=value=>{clearTimeout(timer);signal.removeEventListener("abort",abort);resolve(value);};
    const abort=()=>finish(false), timer=setTimeout(()=>finish(true),time);
    signal.addEventListener("abort",abort,{once:true});
  });
}

// The existing scene remains the fallback. No command is retried here.
export function createPresentationScene(viewport, actors, sceneId, runtimePromise, diagnostic = ()=>{}, measure = false) {
  let runtime, painter, base, current, legacy, frame=0, disposed=false, epoch=0, started=0, generation=0;
  let playing=false, pendingFailure=null, firstActionPaint=false;
  const preloaded=new Map();
  let roster=actors.map(a=>({...a,alive:a.alive??true}));
  const input=event=>({scene:sceneId,actors:roster,...(event ? {event} : {})});
  const sceneKeys=()=>{
    const scene=runtime.bundle.scenes[sceneId];
    if (!scene) throw Error("Unsupported presentation scene");
    return [...scene.before,...scene.after].map(l=>l.clip)
      .concat(scene.standard,roster.map(a=>runtime.bundle.actors[a.content_id]?.idle)).filter(Boolean);
  };
  function releaseCurrent() {
    if (current && current!==base) current.dispose();
    current=base;
  }
  function draw() {
    if (disposed || legacy) return;
    const now=performance.now();
    const ambient=sceneId==="woodland-road" ? now : now-epoch;
    try {
      const before=measure ? performance.now() : 0;
      const pictures=current.sample(ambient,current===base ? 0 : now-started);
      const sampled=measure ? performance.now() : 0;
      painter.paint(pictures);
      if (measure && firstActionPaint && current!==base) {
        firstActionPaint=false;diagnostic({type:"first-pose"});
      }
      if (measure) diagnostic({type:"frame",sample:sampled-before,paint:performance.now()-sampled});
    }
    catch (error) {
      // Hold the last frame until this beat finishes; never change evaluators mid-beat.
      if (playing) pendingFailure=error;
      else void fallback(error);
      return;
    }
    frame=requestAnimationFrame(draw);
  }
  async function fallback(error) {
    if (disposed || legacy) return;
    diagnostic({type:"fallback",reason:String(error)});
    generation++; cancelAnimationFrame(frame);
    releaseCurrent(); base?.dispose(); base=null; current=null; painter?.dispose(); preloaded.clear();
    legacy=createScene(viewport,actors,sceneId);
    await legacy.start();
    if (!disposed) await legacy.reconcile(roster);
  }
  return {
    async start() {
      epoch=performance.now();
      try {
        // Decode the first scene while the module and bundle are loading.
        const scene=catalog.scenes[sceneId];
        if (scene) {
          const keys=[...scene.before,...scene.after].map(layer=>layer.clip)
            .concat(scene.standard,roster.map(a=>catalog.actors[a.content_id]?.[a.alive?"idle":"down"]));
          for (const key of new Set(keys.filter(Boolean))) {
            const image=new Image(); image.decoding="async"; image.src=artUrl(catalog.clips[key].path);
            preloaded.set(key,image.decode().then(()=>image));
          }
        }
        const decoded=Promise.all(preloaded.values());
        // Attach a rejection handler immediately, even if the module fails first.
        decoded.catch(()=>{});
        runtime=await runtimePromise;
        await decoded;
        if (disposed) return;
        base=runtime.createPlan(input()); current=base;
        painter=createPacketPainter(viewport,runtime,preloaded);
        await painter.prepare([...sceneKeys(),...roster.filter(a=>!a.alive).map(a=>runtime.bundle.actors[a.content_id]?.down)]);
        if (disposed) return;
        diagnostic({type:"ready",memory:runtime.memoryBytes()});
        draw();
      } catch (error) { await fallback(error); }
    },
    async play(event, feedback, signal, reduced) {
      if (disposed || signal.aborted) return;
      if (pendingFailure) {const error=pendingFailure; pendingFailure=null; await fallback(error);}
      if (legacy) return legacy.play(event,feedback,signal,reduced);
      const token=++generation;
      let plan;
      try {
        const before=measure ? performance.now() : 0;
        plan=runtime.createPlan(input(event));
        if (measure) diagnostic({type:"plan",ms:performance.now()-before});
        await painter.prepare(plan.requiredClips());
      } catch (error) {
        plan?.dispose(); await fallback(error);
        if (!disposed && !signal.aborted) return legacy.play(event,feedback,signal,reduced);
        return;
      }
      if (disposed || signal.aborted || token!==generation) {plan.dispose();return;}
      releaseCurrent(); current=plan; started=performance.now(); playing=true;firstActionPaint=true;
      const cues=plan.advance(plan.duration);
      try {
        if (reduced) {
          feedback(); await wait(["victory","defeat"].includes(event.event_type)?50:55,signal);
        } else {
          let last=0;
          for (const cue of cues) {
            if (!await wait(cue.time-last,signal) || disposed || token!==generation) return;
            feedback(); last=cue.time;
          }
          await wait(plan.duration-last,signal);
        }
      } finally {
        playing=false;
        const terminal=["victory","defeat"].includes(event.event_type);
        if (current===plan && (!terminal || reduced || signal.aborted || disposed)) releaseCurrent();
        if (pendingFailure && !disposed) {const error=pendingFailure; pendingFailure=null; await fallback(error);}
      }
    },
    clear() { generation++; if (legacy) legacy.clear(); else releaseCurrent(); },
    async reconcile(currentRoster) {
      const alive=new Map(currentRoster.map(a=>[a.instance_id,a.alive]));
      roster=roster.map(a=>({...a,alive:alive.get(a.instance_id) ?? a.alive}));
      if (legacy) return legacy.reconcile(currentRoster);
      if (disposed || !runtime) return;
      releaseCurrent(); base?.dispose(); base=runtime.createPlan(input()); current=base;
      await painter.prepare(roster.filter(a=>!a.alive).map(a=>runtime.bundle.actors[a.content_id]?.down));
    },
    dispose() {
      if (disposed) return;
      disposed=true; generation++; cancelAnimationFrame(frame);
      if (legacy) legacy.dispose();
      else { releaseCurrent(); base?.dispose(); painter?.dispose(); }
      preloaded.clear();
    },
  };
}
