// Compare the unchanged controls with opt-in verified first-scene preparation.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {createServer} from "node:http";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg,proofArg,atlasSiteArg,atlasProofArg,atlasModuleArg,canonicalModuleArg,outArg,...flags]=process.argv.slice(2);
if (!outArg) throw Error("Usage: r3_browser_overlap <site> <proof> <atlas-site> <atlas-proof> <atlas-module> <canonical-module> <out> [--faults] [--quick]");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const arms=["canonical","canonical-overlap","atlas-serial","atlas-overlap"];
const site=path.resolve(siteArg), proof=path.resolve(proofArg), atlasSite=path.resolve(atlasSiteArg);
const atlasProof=path.resolve(atlasProofArg), atlasModule=path.resolve(atlasModuleArg);
const canonicalModule=path.resolve(canonicalModuleArg);
const source=path.join(root,"web/play/woodland");
const helper=path.join(root,"tests_graphics/fixtures/r3_verified_images.mjs");
const reference=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const inputs=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const sha=b=>createHash("sha256").update(b).digest("hex");
const mime={".mjs":"text/javascript",".json":"application/json",".wasm":"application/wasm",
  ".png":"image/png",".webp":"image/webp",".css":"text/css"};
const server=createServer(async(req,res)=>{
  try {
    const pathname=decodeURIComponent(new URL(req.url,"http://localhost").pathname);
    const parts=pathname.split("/").filter(Boolean), arm=parts.shift();
    if (!arms.includes(arm)) throw Error("arm");
    if (!parts.length) {
      res.writeHead(200,{"Content-Type":"text/html","Cache-Control":"no-store"});
      res.end('<!doctype html><link rel="stylesheet" href="./woodland/woodland.css"><style>body{margin:0}#stage{width:100vw;height:100vh}</style><div id="stage" class="woodland-viewport"></div>');
      return;
    }
    const atlas=arm.startsWith("atlas"), overlap=arm.endsWith("overlap");
    const relative=parts.join("/"), isProof=parts[0]==="proof";
    let file;
    if (overlap && relative==="woodland/presentation_wasm.mjs") file=atlas?atlasModule:canonicalModule;
    else if (overlap && relative==="woodland/verified_images.mjs") file=helper;
    else {
      const base=isProof?(atlas?atlasProof:proof):(atlas?atlasSite:site);
      file=path.resolve(base,isProof?parts.slice(1).join("/"):relative);
      const check=path.relative(base,file);
      if (check.startsWith("..") || path.isAbsolute(check)) throw Error("path");
    }
    const bytes=await readFile(file);
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream","Cache-Control":"no-store"});
    res.end(bytes);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
const url=arm=>`http://127.0.0.1:${server.address().port}/${arm}/`;

async function install(page,arm) {
  await page.addInitScript(()=>{
    window.__unhandled=[]; window.__glueBlobs=0;
    addEventListener("unhandledrejection",e=>window.__unhandled.push(String(e.reason)));
    const create=URL.createObjectURL.bind(URL);
    URL.createObjectURL=blob=>{if(blob.type==="text/javascript") window.__glueBlobs++;return create(blob);};
  });
  await page.goto(url(arm));
}
async function runScene(page,name,arm,{startOnly=false}={}) {
  const item=reference.cases.find(c=>c.name===name), input=inputs.inputs.find(c=>c.name===name);
  return page.evaluate(async({item,input,arm,startOnly})=>{
    const stage=document.querySelector("#stage"), diagnostics=[], start=performance.now();
    const mod=await import(new URL("woodland/presentation_wasm.mjs",location.href));
    const loading=mod.loadPresentation(new URL("proof/",location.href),undefined,
      {compiledAssets:arm.startsWith("atlas"),overlap:arm.endsWith("overlap")});
    const scene=mod.createPresentationScene(stage,item.actors,item.sceneId,loading,d=>diagnostics.push(d));
    const state={scene,loading,diagnostics};
    if (startOnly) {window.__pending=state;state.start=scene.start();return true;}
    try {
      await scene.start();
      const ready=performance.now()-start;
      const fallback=diagnostics.some(d=>d.type==="fallback");
      if (fallback) return {fallback,diagnostics,glueBlobs:window.__glueBlobs,unhandled:window.__unhandled};
      const layers=[...stage.querySelectorAll(".woodland-layer")];
      if (!layers.length || layers.some(l=>!l.firstChild?.complete || !l.firstChild.naturalWidth)) throw Error("Incomplete first scene");
      const resources=performance.getEntriesByType("resource").filter(e=>e.name.includes("/proof/") ||
        e.name.includes("/assets/woodland/")).map(e=>({path:new URL(e.name).pathname.replace(/^\/[^/]+/,""),
        bytes:e.transferSize,ms:e.duration}));
      let pose=null,impact=null,complete=null,next=null;
      if (input.event) {
        const actor=()=>[...stage.querySelectorAll(".woodland-layer")].find(l=>l.dataset.layer===input.event.actor_instance_id);
        const idle=actor()?.dataset.clip;
        if (!idle) throw Error("Missing actor");
        const dispatch=performance.now(); let feedback=0;
        const observer=new MutationObserver(()=>{
          if (pose===null && actor()?.dataset.clip && actor().dataset.clip!==idle) pose=performance.now()-dispatch;
        });
        observer.observe(stage,{subtree:true,attributes:true,attributeFilter:["data-clip"],childList:true});
        try {
          await scene.play(input.event,()=>{feedback++;impact=performance.now()-dispatch;},new AbortController().signal,false);
          complete=performance.now()-dispatch;
          await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
          next=performance.now()-dispatch;
        } finally {observer.disconnect();}
        if (feedback!==1 || pose===null) throw Error("Invalid action");
      }
      return {fallback:false,ready_ms:ready,pose_ms:pose,impact_ms:impact,complete_ms:complete,
        next_ready_ms:next,resources,layers:layers.length,unhandled:window.__unhandled};
    } finally {
      scene.dispose();
      try {(await loading).dispose();} catch {}
    }
  },{item,input,arm,startOnly});
}
async function sample(arm,name) {
  const page=await browser.newPage({viewport:{width:1280,height:720}}), errors=[];
  page.on("pageerror",e=>errors.push(String(e)));
  try {
    await install(page,arm);
    const result=await runScene(page,name,arm);
    assert.equal(result.fallback,false,JSON.stringify(result.diagnostics));
    assert.deepEqual(result.unhandled,[]); assert.deepEqual(errors,[]);
    if (arm.endsWith("overlap")) {
      const counts=new Map();
      for (const r of result.resources) counts.set(r.path,(counts.get(r.path)??0)+1);
      for (const [name,count] of counts) assert.equal(count,1,`Duplicate first-scene request: ${name}`);
    }
    return result;
  } finally {await page.close();}
}
async function faultCheck(arm,fault) {
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  let hit=false, alteredAssets;
  const base=arm.startsWith("atlas")?atlasProof:proof;
  if (fault==="catalog") {
    const assets=JSON.parse(await readFile(path.join(base,"assets.browser.json")));
    assets["branoc-idle"]=assets["zhaivra-idle"];
    alteredAssets=Buffer.from(JSON.stringify(assets));
  }
  const handler=async route=>{
    const request=route.request(), name=new URL(request.url()).pathname;
    const target=fault==="glue"?name.endsWith("/proof/present.mjs"):
      fault==="manifest"?name.endsWith("/proof/manifest.json"):
      fault==="catalog"?name.endsWith("/proof/assets.browser.json"):
      fault==="image" && request.resourceType()==="fetch" && name.endsWith(".png");
    if (fault==="catalog" && name.endsWith("/proof/manifest.json")) {
      const response=await route.fetch(), value=await response.json();
      value.files["assets.browser.json"]=sha(alteredAssets);
      return route.fulfill({response,body:JSON.stringify(value)});
    }
    if (!target || hit) return route.continue();
    hit=true;
    if (fault==="catalog") return route.fulfill({status:200,contentType:"application/json",body:alteredAssets});
    const response=await route.fetch(), body=await response.body();
    const changed=Buffer.from(body); changed[0]^=1;
    if (fault==="manifest") return route.fulfill({response,body:'{"schema":0}'});
    return route.fulfill({response,body:changed});
  };
  try {
    await page.route("**/*",handler); await install(page,arm);
    const failed=await runScene(page,"branoc",arm);
    assert.ok(hit,`Fault not exercised: ${fault}`);
    assert.equal(failed.fallback,true,`Fault was not rejected: ${fault}`);
    if (fault==="glue") assert.equal(failed.glueBlobs,0,"Unverified glue was executed");
    await page.unroute("**/*",handler);
    await page.reload();
    const retry=await runScene(page,"branoc",arm);
    assert.equal(retry.fallback,false); assert.deepEqual(retry.unhandled,[]);
    return {arm,fault,retry:true};
  } finally {await page.close();}
}
async function disposeCheck(arm) {
  const page=await browser.newPage(); let release, intercepted;
  const gate=new Promise(r=>{release=r;});
  const seen=new Promise(r=>{intercepted=r;});
  try {
    await page.route("**/*",async route=>{
      const req=route.request();
      if (req.resourceType()==="fetch" && new URL(req.url()).pathname.endsWith(".png")) {
        intercepted(); await gate; return route.abort().catch(()=>{});
      }
      return route.continue();
    });
    await install(page,arm);
    await runScene(page,"branoc",arm,{startOnly:true});
    await Promise.race([seen,new Promise((_,reject)=>setTimeout(()=>reject(Error("No image request")),15000))]);
    await page.evaluate(()=>window.__pending.scene.dispose()); release();
    const result=await page.evaluate(async()=>{
      const p=window.__pending; await p.start;
      try {(await p.loading).dispose();} catch {}
      return {layers:document.querySelectorAll(".woodland-layer").length,unhandled:window.__unhandled};
    });
    assert.deepEqual(result,{layers:0,unhandled:[]}); return {arm,dispose:true};
  } finally {release();await page.close();}
}

try {
  const records=[], checks=[];
  for (const name of ["branoc","zhaivra","woodland-rest"]) {
    for (let pair=0;pair<(flags.includes("--quick")?1:5);pair++) {
      for (const arm of pair%2?[...arms].reverse():arms)
        records.push({name,pair,arm,...await sample(arm,name)});
    }
  }
  if (flags.includes("--faults")) {
    for (const arm of ["canonical-overlap","atlas-overlap"]) {
      for (const fault of ["glue","manifest","catalog","image"]) checks.push(await faultCheck(arm,fault));
      checks.push(await disposeCheck(arm));
    }
  }
  const identity={canonical_module:sha(await readFile(canonicalModule)),
    helper:sha(await readFile(helper)),atlas_module:sha(await readFile(atlasModule))};
  await writeFile(outArg,JSON.stringify({schema:1,browser:browser.version(),identity,records,checks},null,2)+"\n",{flag:"wx"});
  console.log("DD_R3|BROWSER_OVERLAP|PASS");
} finally {await browser.close();await new Promise(r=>server.close(r));}
