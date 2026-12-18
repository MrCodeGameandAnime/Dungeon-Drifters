// Test-only browser startup and first-action attribution. No production hooks.
import assert from "node:assert/strict";
import {createServer} from "node:http";
import {readFile, writeFile, mkdir} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg, proofArg, outArg, ...flags] = process.argv.slice(2);
if (!siteArg || !proofArg || !outArg) throw Error("Usage: p6_startup.mjs <site> <proof> <new-output> [--faults]");
const site=path.resolve(siteArg), proof=path.resolve(proofArg), out=path.resolve(outArg);
const option=name=>flags.find(f=>f.startsWith(`--${name}=`))?.slice(name.length+3);
const frozenSite=option("frozen-site"), frozenProof=option("frozen-proof");
const pairs=Number(option("pairs")??5);
if (!Number.isSafeInteger(pairs) || pairs<1 || pairs>40) throw Error("Invalid pair count");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const fixture=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const input=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const test=fixture.cases.find(x=>x.name==="branoc"), event=input.inputs.find(x=>x.name==="branoc").event;
const requests=[];
const mime={".mjs":"text/javascript",".js":"text/javascript",".json":"application/json",".wasm":"application/wasm",
  ".css":"text/css",".png":"image/png",".webp":"image/webp",".html":"text/html"};
const server=createServer(async(req,res)=>{
  try {
    const name=decodeURIComponent(new URL(req.url,"http://localhost").pathname);
    if (name==="/probe") {
      res.writeHead(200,{"Content-Type":"text/html","Cache-Control":"no-store"});
      res.end('<!doctype html><link rel="stylesheet" href="/woodland/woodland.css"><style>body{margin:0}#stage{width:100vw;height:100vh}</style><div id="stage" class="woodland-viewport"></div>');
      return;
    }
    const prefix=["/control-proof/","/control/","/presentation-proof/"].find(p=>name.startsWith(p));
    const base=prefix==="/control-proof/"?frozenProof:prefix==="/control/"?frozenSite:
      prefix==="/presentation-proof/"?proof:site;
    if (!base) throw Error("Missing frozen control");
    const relative=name.slice(prefix?.length??1);
    const file=path.resolve(base,relative), rel=path.relative(base,file);
    if (rel.startsWith("..") || path.isAbsolute(rel)) throw Error("Invalid path");
    const bytes=await readFile(file);
    requests.push({url:name,bytes:bytes.length});
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream","Cache-Control":"no-store"});
    res.end(bytes);
  } catch { res.writeHead(404); res.end(); }
});
await mkdir(out,{recursive:false});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const url=`http://127.0.0.1:${server.address().port}/probe`;
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});

async function trial(arm, instrument, fault="") {
  const processStart=performance.now();
  const isolated=flags.includes("--fresh-process") ? await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH}) : null;
  const launchMs=isolated?performance.now()-processStart:null;
  const context=await (isolated??browser).newContext({viewport:{width:1280,height:720}}), page=await context.newPage();
  try {
  const offset=requests.length, errors=[];
  page.on("pageerror",error=>errors.push(String(error)));
  await page.addInitScript(({instrument,fault})=>{
    const rows=[]; let origin=0, phase="startup", injected=false;
    const now=()=>performance.now();
    const delay=name=>{
      if (fault!==name || injected) return;
      injected=true;
      // A synchronous delay preserves synchronous plan/paint semantics in this test.
      const until=now()+50; while (now()<until) {}
    };
    const record=(name,start,resource="",bytes=0)=>{
      if (instrument) rows.push({name,phase,resource,bytes,thread:"main",start_ms:start-origin,end_ms:now()-origin});
    };
    const sync=(name,fn,resource="")=>{
      const start=now(); delay(name);
      try { return fn(); } finally { record(name,start,resource); }
    };
    const asyncSpan=async(name,fn,resource="")=>{
      const start=now();
      if (fault===name && !injected) { injected=true; await new Promise(r=>setTimeout(r,50)); }
      try { return await fn(); } finally { record(name,start,resource); }
    };
    window.__p6={rows,delay,sync,asyncSpan,begin(){origin=now();},phase(value){phase=value;},
      get injected(){return injected;},elapsed(){return now()-origin;}};
    if (!instrument) return;
    const fetch0=window.fetch;
    window.fetch=(url,...args)=>asyncSpan("fetch",()=>fetch0.call(window,url,...args),String(url));
    const read=Response.prototype.arrayBuffer;
    Response.prototype.arrayBuffer=function(...args) {
      return asyncSpan("body",()=>read.apply(this,args),this.url);
    };
    const digest=crypto.subtle.digest.bind(crypto.subtle);
    crypto.subtle.digest=(...args)=>asyncSpan("digest",()=>digest(...args),`${args[0]}:${args[1].byteLength}`);
    const compile=WebAssembly.compile.bind(WebAssembly);
    WebAssembly.compile=(...args)=>asyncSpan("compile",()=>compile(...args),String(args[0].byteLength));
    const Instance=WebAssembly.Instance;
    WebAssembly.Instance=new Proxy(Instance,{construct(target,args) {
      return sync("instantiate",()=>Reflect.construct(target,args));
    }});
    const decode=HTMLImageElement.prototype.decode;
    HTMLImageElement.prototype.decode=function(...args) {
      return asyncSpan("decode",()=>decode.apply(this,args),this.currentSrc||this.src);
    };
    const replace=Element.prototype.replaceChildren;
    Element.prototype.replaceChildren=function(...args) {
      if (!this.classList?.contains("woodland-layer")) return replace.apply(this,args);
      return sync("paint",()=>replace.apply(this,args),this.dataset.layer||"");
    };
    const parse=JSON.parse;
    JSON.parse=function(text,...args) {
      return sync("parse",()=>parse.call(this,text,...args),String(text.length));
    };
  },{instrument,fault});
  const navigationStart=performance.now();
  await page.goto(url);
  const navigationMs=performance.now()-navigationStart;
  const launchToDispatch=performance.now()-processStart;
  const result=await page.evaluate(async({arm,instrument,test,event})=>{
    const p=window.__p6, stage=document.querySelector("#stage"), diagnostics=[];
    p.begin(); let scene, runtime;
    if (arm==="proof" || arm==="frozen-proof") {
      const prefix=arm==="frozen-proof"?"/control":"";
      const mod=await p.asyncSpan("module.import",()=>import(`${prefix}/woodland/presentation_wasm.mjs`));
      let loading;
      const promise=p.asyncSpan("runtime.load",()=>loading=mod.loadPresentation(new URL(arm==="frozen-proof"?"/control-proof/":"/presentation-proof/",location.href)))
        .then(rt=>{
          runtime=rt;
          return {...rt,createPlan(input) {
            const plan=p.sync("plan",()=>rt.createPlan(input),input.event?.event_id||"idle");
            let first=true;
            return {...plan,sample(scene,beat) {
              if (input.event && beat>0 && first) {
                first=false;
                return p.sync("first-action",()=>plan.sample(scene,beat),input.event.event_id);
              }
              return plan.sample(scene,beat);
            }};
          }};
        });
      scene=mod.createPresentationScene(stage,test.actors,test.sceneId,promise,d=>diagnostics.push(d));
    } else {
      const mod=await p.asyncSpan("module.import",()=>import(arm==="frozen-legacy"?"/control/woodland/scene.mjs":"/woodland/scene.mjs"));
      scene=mod.createScene(stage,test.actors,test.sceneId);
    }
    await p.asyncSpan("scene.start",()=>scene.start());
    const ready=p.elapsed(), layers=stage.querySelectorAll(".woodland-layer").length;
    if (!layers || diagnostics.some(d=>d.type==="fallback")) throw Error("No valid first scene: "+JSON.stringify(diagnostics));
    p.phase("action"); const actionStart=p.elapsed(); let feedback=0, feedbackTime=null, pose=null;
    const actor=()=>[...stage.querySelectorAll(".woodland-layer")].find(l=>l.dataset.layer===event.actor_instance_id);
    const initial=actor()?.dataset.clip;
    if (!initial) throw Error("Missing actor layer");
    const observer=new MutationObserver(()=>{
      if (pose===null && actor()?.dataset.clip && actor().dataset.clip!==initial) pose=p.elapsed()-actionStart;
    });
    observer.observe(stage,{subtree:true,attributes:true,attributeFilter:["data-clip"],childList:true});
    await scene.play(event,()=>{feedback++;feedbackTime=p.elapsed()-actionStart;},new AbortController().signal,false);
    const complete=p.elapsed(); observer.disconnect(); scene.dispose(); runtime?.dispose();
    if (pose===null) throw Error("No action-specific pose observed");
    return {arm,instrument,ready_ms:ready,first_pose_ms:pose,feedback_ms:feedbackTime,action_complete_ms:complete-actionStart,layers,feedback,
      injected:p.injected,rows:p.rows,resources:performance.getEntriesByType("resource").map(r=>({
        name:r.name,transfer:r.transferSize,body:r.decodedBodySize,start_ms:r.startTime,end_ms:r.responseEnd}))};
  },{arm,instrument,test,event});
  assert.deepEqual(errors,[]); assert.equal(result.feedback,1);
  result.requests=requests.slice(offset); result.fault=fault;
  result.navigation_ms=navigationMs; result.process_launch_ms=launchMs;
  result.launch_to_scene_ms=(isolated?launchToDispatch:navigationMs)+result.ready_ms;
  result.launch_to_interaction_ms=result.launch_to_scene_ms+result.first_pose_ms;
  return result;
  } finally { await context.close(); await isolated?.close(); }
}

// Diagnostic only: move one named cost outside the clock. These are not
// qualification samples and cannot satisfy a cold or first-action gate.
async function variant(name) {
  const context=await browser.newContext({viewport:{width:1280,height:720}}), page=await context.newPage();
  await page.goto(url);
  const result=await page.evaluate(async({name,test})=>{
    const stage=document.querySelector("#stage"), now=()=>performance.now(), warmStart=now();
    let restore=()=>{};
    if (name==="module") {
      const {preloadPresentationGlue}=await import("/woodland/presentation_wasm.mjs");
      await preloadPresentationGlue(new URL("/presentation-proof/",location.href));
      const bytes=await (await fetch("/presentation-proof/present.wasm")).arrayBuffer();
      const module=await WebAssembly.compile(bytes), compile=WebAssembly.compile;
      WebAssembly.compile=async data=>{
        const a=new Uint8Array(data), b=new Uint8Array(bytes);
        if (a.length!==b.length || a.some((v,i)=>v!==b[i])) throw Error("Warm module changed");
        return module;
      };
      restore=()=>{WebAssembly.compile=compile;};
    } else if (name==="bundle") {
      const bytes=await (await fetch("/presentation-proof/bundle.json")).arrayBuffer(), fetch0=window.fetch;
      window.fetch=(url,...args)=>new URL(url,location.href).pathname==="/presentation-proof/bundle.json" ?
        Promise.resolve(new Response(bytes.slice(0),{status:200})) : fetch0.call(window,url,...args);
      restore=()=>{window.fetch=fetch0;};
    }
    const prewarm=now()-warmStart;
    if (name==="module" || name==="bundle") {
      const start=now(), mod=await import("/woodland/presentation_wasm.mjs");
      const rt=mod.loadPresentation(new URL("/presentation-proof/",location.href));
      const scene=mod.createPresentationScene(stage,test.actors,test.sceneId,rt);
      await scene.start(); const measured=now()-start; scene.dispose(); (await rt).dispose(); restore();
      return {name,prewarm_ms:prewarm,scene_ms:measured};
    }
    const mod=await import("/woodland/presentation_wasm.mjs"), {artUrl}=await import("/woodland/catalog.mjs");
    const rt=await mod.loadPresentation(new URL("/presentation-proof/",location.href));
    const plan=rt.createPlan({scene:test.sceneId,actors:test.actors}), pictures=plan.sample(0,0);
    const images=new Map(), keys=[...new Set(pictures.map(p=>p.clip))], decodeStart=now();
    await Promise.all(keys.map(async key=>{
      const image=new Image(); image.src=artUrl(rt.assets[key].path); await image.decode();
      images.set(key,Promise.resolve(image));
    }));
    const decodeMs=now()-decodeStart, painter=mod.createPacketPainter(stage,rt,images), prepareStart=now();
    await painter.prepare(keys); const prepareMs=now()-prepareStart, first=now(); painter.paint(pictures);
    const paintMs=now()-first, second=now(); painter.paint(pictures); const repeatMs=now()-second;
    painter.dispose(); plan.dispose(); rt.dispose();
    return {name,decode_ms:decodeMs,prepare_ms:prepareMs,first_paint_ms:paintMs,repeat_paint_ms:repeatMs,
      note:"Decoded sources and resident DOM; browser GPU residency is not observable"};
  },{name,test});
  await context.close(); return result;
}

async function integrityProbe() {
  const context=await browser.newContext(), page=await context.newPage();
  await page.route("**/presentation-proof/present.mjs",async route=>{
    const response=await route.fetch();
    await route.fulfill({response,body:"globalThis.__p6UnverifiedGlue = true;\n"+await response.text()});
  });
  await page.goto(url);
  const error=await page.evaluate(async()=>{
    const {loadPresentation}=await import("/woodland/presentation_wasm.mjs");
    try { (await loadPresentation(new URL("/presentation-proof/",location.href))).dispose(); return ""; }
    catch (e) { return String(e); }
  });
  await page.waitForLoadState("networkidle");
  const executed=await page.evaluate(()=>Boolean(globalThis.__p6UnverifiedGlue));
  assert.match(error,/present.mjs/);
  if (flags.includes("--require-verified-glue")) assert.equal(executed,false,"Unverified glue executed");
  await context.close(); return {rejected:true,executed_unverified:executed};
}

try {
  if (flags.includes("--cold-only")) {
    if (!frozenSite || !frozenProof) throw Error("Cold qualification requires frozen controls");
    const comparisons={};
    for (const [name,arms] of Object.entries({historical:["legacy","proof"],
      identical:["frozen-proof","proof"],drift:["frozen-legacy","legacy"]})) {
      const samples=[];
      for (let i=0;i<pairs;i++) {
        const order=i%2?[...arms].reverse():arms;
        const pair={order};
        for (const arm of order) pair[arm]=await trial(arm,false);
        samples.push(pair);
      }
      comparisons[name]=samples;
    }
    await writeFile(path.join(out,"browser-cold.json"),JSON.stringify({browser:browser.version(),pairs,
      conditions:flags.includes("--fresh-process")?"Fresh browser process, no-store HTTP; OS cache retained":"Fresh contexts, shared process, no-store HTTP; OS cache retained",comparisons},null,2)+"\n");
  } else if (flags.includes("--diagnostics-only")) {
    const variants=[];
    for (const name of ["module","bundle","decoded","resident"]) variants.push(await variant(name));
    const integrity=await integrityProbe();
    await writeFile(path.join(out,"browser-diagnostics.json"),JSON.stringify({browser:browser.version(),variants,integrity},null,2)+"\n");
  } else {
  const controls=[], tracedRuns=[];
  for (let i=0;i<pairs;i++) {
    for (const arm of i%2?["proof","legacy"]:["legacy","proof"]) controls.push(await trial(arm,false));
    tracedRuns.push(await trial("proof",true));
  }
  const traced=tracedRuns[0], faults=[];
  if (flags.includes("--faults")) for (const fault of ["fetch","decode","plan","paint","first-action"]) {
    const result=await trial("proof",true,fault);
    assert.ok(result.injected,`Missing ${fault} injection`);
    assert.ok(result.rows.some(r=>r.name===fault && r.end_ms-r.start_ms>=45),`Invisible ${fault} delay`);
    faults.push(result);
  }
  const variants=[];
  if (flags.includes("--faults")) for (const name of ["module","bundle","decoded","resident"]) variants.push(await variant(name));
  const integrity=flags.includes("--faults") ? await integrityProbe() : null;
  await writeFile(path.join(out,"browser-trace.json"),JSON.stringify({browser:browser.version(),
    conditions:"Fresh contexts, shared browser process, no-store local HTTP; DOM readiness, not scanout.",controls,traced,tracedRuns,faults,variants,integrity},null,2)+"\n");
  await writeFile(path.join(out,"first-scene.png"),await (async()=>{
    const page=await browser.newPage({viewport:{width:1280,height:720}});
    await page.goto(url);
    await page.evaluate(async()=>{
      const mod=await import("/woodland/presentation_wasm.mjs"), rt=mod.loadPresentation(new URL("/presentation-proof/",location.href));
      const scene=mod.createPresentationScene(document.querySelector("#stage"),[{instance_id:"hero",content_id:"branoc",side:"drifter",anchor:[530,829]}],"woodland-road",rt);
      await scene.start();
    });
    const png=await page.screenshot(); await page.close(); return png;
  })());
  }
  console.log("DD_PRESENTATION|P6_BROWSER_TRACE|PASS");
} finally { await browser.close(); await new Promise(resolve=>server.close(resolve)); }
