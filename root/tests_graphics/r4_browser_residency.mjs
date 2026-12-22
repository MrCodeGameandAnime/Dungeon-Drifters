// Isolated presentation diagnostic: real Wasm and assets, no campaign traversal.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {createServer} from "node:http";
import {access,readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {gzipSync,gunzipSync} from "node:zlib";
import {chromium} from "playwright";
import {createBudgetMemorySampler} from "./r4_budget_memory.mjs";
import {analyzeP3} from "./p3_evidence.mjs";

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const [siteArg,out,...flags]=process.argv.slice(2);
if (!siteArg || !out) throw Error("Usage: r4_browser_residency <built-site> <output.json> [--expect-ready]");
const site=path.resolve(siteArg);
const qualification=flags.includes("--qualify");
const p3=flags.includes("--p3");
const budgetIsolation=flags.includes("--budget-isolation");
const selectionCorrection=flags.includes("--selection-correction") || p3;
const selectionDiagnosis=flags.includes("--selection-diagnosis") || selectionCorrection;
const counterfactual=flags.includes("--counterfactual-hold") || budgetIsolation || selectionDiagnosis;
const diagnose=flags.includes("--diagnose-hold") || counterfactual;
const bundleArg=flags.find(f=>f.startsWith("--bundle="))?.slice(9);
if (diagnose) {
  const mode=p3?"--p3":selectionCorrection?"--selection-correction":selectionDiagnosis?"--selection-diagnosis":budgetIsolation?"--budget-isolation":
    counterfactual?"--counterfactual-hold":"--diagnose-hold";
  if (!bundleArg || flags.some(f=>f!==mode && !f.startsWith("--bundle=")))
    throw Error("Hold diagnosis requires exactly one bundled Goblin Lord action");
  await access(out).then(()=>{throw Error("Diagnostic output already exists; refusing to repeat the action");},
    error=>{if (error.code!=="ENOENT") throw error;});
}
if (qualification && (!bundleArg || flags.some(f=>/^--(node|nodes|policy|synthetic|snapshot-check)(=|$)/.test(f))))
  throw Error("Qualification requires a matching bundle and the fixed three repetitions of four encounters");
const hash=bytes=>createHash("sha256").update(bytes).digest("hex");
let packageOverlay;
if (bundleArg) {
  const proof=path.join(site,"presentation-proof"), bundle=path.resolve(bundleArg);
  assert.equal(hash(await readFile(path.join(bundle,"bundle.json"))),hash(await readFile(path.join(proof,"bundle.json"))),
    "Generated metadata must match the installed evaluator bundle");
  const assets=await readFile(path.join(bundle,"assets.browser.json"));
  const manifest=JSON.parse(await readFile(path.join(proof,"manifest.json"),"utf8"));
  manifest.files["assets.browser.json"]=hash(assets);
  packageOverlay=new Map([["presentation-proof/assets.browser.json",assets],
    ["presentation-proof/manifest.json",Buffer.from(JSON.stringify(manifest))]]);
}
const source=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json"),"utf8"))
  .inputs.find(i=>i.name==="branoc");
const catalog=JSON.parse(await readFile(path.join(root,"web/play/woodland/catalog.json"),"utf8"));
const clipBundle=JSON.parse(await readFile(path.join(site,"presentation-proof/bundle.json"),"utf8")).clips;
const clipDigests=Object.fromEntries(Object.entries(clipBundle).map(([key,value])=>[key,value.sha256]));
const clipGeometry=Object.fromEntries(Object.entries(clipBundle).map(([key,value])=>[key,{cell:value.cell,columns:value.columns}]));
const encounters=JSON.parse(execFileSync(process.env.DD_TEST_PYTHON??"python",
  [path.join(root,"tests_graphics/r4_action_fixture.py")],{encoding:"utf8"}));
const profiles=JSON.parse(execFileSync(process.env.DD_TEST_PYTHON??"python",
  [path.join(root,"tests_graphics/r4_action_fixture.py"),"--profiles"],{encoding:"utf8"}));
const mime={".html":"text/html",".mjs":"text/javascript",".json":"application/json",".css":"text/css",
  ".js":"text/javascript",".py":"text/plain",".zip":"application/zip",".ttf":"font/ttf",".m4a":"audio/mp4",
  ".wasm":"application/wasm",".png":"image/png",".webp":"image/webp"};
const server=createServer(async(req,res)=>{
  try {
    const name=decodeURIComponent(new URL(req.url,"http://localhost").pathname).replace(/^\/+/,"");
    if (name==="residency-test") {
      res.writeHead(200,{"Content-Type":"text/html"});
      return res.end('<!doctype html><link rel="stylesheet" href="./woodland/woodland.css"><div id="stage" class="woodland-viewport" style="width:1280px;height:720px"></div>');
    }
    const base=/^(woodland|resources)\//.test(name) && name.endsWith(".mjs") ? path.join(root,"web/play") : site;
    const file=path.resolve(base,name||"index.html"), relative=path.relative(base,file);
    if (relative.startsWith("..") || path.isAbsolute(relative)) throw Error("Invalid path");
    let bytes=packageOverlay?.get(name)??await readFile(file);
    // Test-only observation hooks retain scene/queue handles for teardown checks.
    if ((qualification || counterfactual) && name==="woodland/presentation_delivery.mjs") {
      let source=bytes.toString("utf8");const signature="export function createDeliveryScene(";
      if (!source.includes(signature)) throw Error("Missing scene observer boundary");
      if (selectionCorrection) {
        const constructed="painter=createPacketPainter(viewport,runtime);";
        if (source.split(constructed).length!==2) throw Error("Missing queue ownership boundary");
        source=source.replace(constructed,`(globalThis.__r4QueueScenes??=new WeakMap()).set(queue,sceneTrace);\n        ${constructed}`);
        const painted="release(pins);pins=nextPins;";
        if (source.split(painted).length!==2) throw Error("Missing painted projection boundary");
        // Capture evaluator-derived requirements, not the queue's own inventory.
        source=source.replace(painted,painted+`\n;(globalThis.__r4ExpectedScenes??=new WeakMap()).set(queue,{
          scene:sceneTrace,visible:[...new Set(pictures.map(p=>clips.get(p.clip)))].map(key=>({key,bytes:resources.get(key).bytes}))});`);
      }
      bytes=source.replace(signature,"function createDeliverySceneImpl(")+
        `\nexport function createDeliveryScene(...args) {const scene=createDeliverySceneImpl(...args`+
        (budgetIsolation || selectionDiagnosis?`,{resourceBudget:512*1024*1024}`:``)+`);\n`+
        (selectionCorrection?`(globalThis.__r4WeakScenes??=[]).push(new WeakRef(scene));return scene;}\n`:
          selectionDiagnosis?`return scene;}\n`:`(globalThis.__r4Scenes??=[]).push(scene);return scene;}\n`);
    }
    if (selectionCorrection && name==="resources/deadline_queue.mjs") {
      bytes=bytes.toString("utf8")+`\n;{const pump=DeadlineQueue.prototype.pump,dispose=DeadlineQueue.prototype.dispose;\n`+
        `const ids=new WeakMap();function track(q){if(!ids.has(q)){const rows=globalThis.__r4WeakQueues??=[];`+
        `const id=rows.length;ids.set(q,id);rows.push({id,scene:globalThis.__r4QueueScenes?.get(q),ref:new WeakRef(q)});}return ids.get(q);}\n`+
        `DeadlineQueue.prototype.pump=function(...args){track(this);return pump.apply(this,args);};\n`+
        `DeadlineQueue.prototype.dispose=function(...args){const id=track(this),scene=globalThis.__r4QueueScenes?.get(this),begin=performance.now(),wasClosed=this.closed,result=dispose.apply(this,args);\n`+
        `if(wasClosed)return result;\n`+
        `const ref=new WeakRef(this),until=performance.now()+5000;function settled(){const q=ref.deref();\n`+
        `if (!q) {(globalThis.__r4QueueDisposals??=[]).push({id,scene,begin,at:performance.now(),unavailable:"collected"});return;}\n`+
        `if(q.active && performance.now()<until){setTimeout(settled,10);return;}\n`+
        `(globalThis.__r4QueueDisposals??=[]).push({id,scene,begin,at:performance.now(),closed:q.closed,active:q.active,bytes:q.bytes,entries:q.entries.size});}\n`+
        `queueMicrotask(settled);return result;};}\n`;
    } else if ((qualification || (counterfactual && !selectionDiagnosis)) && name==="resources/deadline_queue.mjs") {
      bytes=bytes.toString("utf8")+`\n;{const pump=DeadlineQueue.prototype.pump;\n`+
        `DeadlineQueue.prototype.pump=function(...args){(globalThis.__r4Queues??=new Set()).add(this);\n`+
        `return pump.apply(this,args);};}\n`;
    }
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream","Cache-Control":"no-store"});
    res.end(bytes);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const url=`http://127.0.0.1:${server.address().port}/residency-test`;
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  args:["--enable-precise-memory-info"]});

function observeImages() {
  const images=new Map(), direct=new Map(), peaks={};
  function snapshot() {
    const dom=[...document.querySelectorAll("#stage img")].map(i=>i.currentSrc||i.src);
    const used=new Set(dom);
    let blobBytes=0,decodedRgbaBytes=0,blobCount=0;
    for (const [url,image] of images) if (image.active || used.has(url)) {
      blobCount++;blobBytes+=image.bytes;decodedRgbaBytes+=image.decoded;
    }
    let directRgbaBytes=0;
    for (const [url,image] of direct) if (image.ref.deref() || used.has(url)) directRgbaBytes+=image.bytes;
    const sample={blobBytes,decodedRgbaBytes,blobCount,directRgbaBytes,domImages:dom.length,
      jsHeapUsed:performance.memory?.usedJSHeapSize??null};
    for (const [key,value] of Object.entries(sample)) if (value!==null) peaks[key]=Math.max(peaks[key]??0,value);
    return sample;
  }
  const create=URL.createObjectURL.bind(URL), revoke=URL.revokeObjectURL.bind(URL);
  URL.createObjectURL=blob=>{
    const url=create(blob);
    if (blob.type.startsWith("image/")) {images.set(url,{bytes:blob.size,decoded:0,active:true});snapshot();}
    return url;
  };
  URL.revokeObjectURL=url=>{
    const image=images.get(url);if (image) {image.active=false;snapshot();}
    return revoke(url);
  };
  const decode=HTMLImageElement.prototype.decode;
  HTMLImageElement.prototype.decode=function(...args) {
    return decode.apply(this,args).then(result=>{
      const url=this.currentSrc||this.src, bytes=4*this.naturalWidth*this.naturalHeight;
      const image=images.get(url);
      if (image) image.decoded=bytes;
      else if (bytes) direct.set(url,{bytes,ref:new WeakRef(this)});
      snapshot();return result;
    });
  };
  window.__r4Memory={snapshot,peaks};
}

async function measure(node,policy) {
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  await page.addInitScript(observeImages);
  const cdp=await page.context().newCDPSession(page);
  const heap=[];let polling=false;
  const poll=async()=>{if (polling) return;polling=true;
    try {heap.push(await cdp.send("Runtime.getHeapUsage"));} catch {} finally {polling=false;}};
  const timer=setInterval(poll,100);
  try {
    await page.goto(url,{waitUntil:"domcontentloaded"});await poll();
    const actors=[source.combatants[0],...encounters[node].map((content_id,i)=>({
      ...source.combatants[1],content_id,ordinal:i+1,instance_id:`battle-1:enemy:${i+1}`}))];
    const result=await page.evaluate(async({sceneId,actors,event,policy})=>{
      const {createDeliveryScene}=await import("./woodland/presentation_delivery.mjs");
      const events=[], memory=window.__r4Memory;let wasmBytes=null,peakReserved=0,maxHoldMs=0,cues=0,limit=null;
      const trace=e=>{
        if (e.type==="runtime-memory") wasmBytes=e.wasmBytes;
        if (e.type==="dom-pose") peakReserved=Math.max(peakReserved,e.peak??0);
        if (e.type==="resource-hold") maxHoldMs=Math.max(maxHoldMs,e.end-e.start);
        if (e.type==="reservation-limit") limit={...e,memory:memory.snapshot()};
        if (["scene-ready","fallback","first-pose","complete"].includes(e.type))
          events.push({type:e.type,reason:e.reason??null,memory:memory.snapshot()});
      };
      trace.enabled=true;
      const scene=createDeliveryScene(document.querySelector("#stage"),actors,sceneId,policy,trace);
      try {
        await scene.start();
        if (!events.some(e=>e.type==="fallback"))
          await scene.play(event,()=>cues++,new AbortController().signal,false);
        return {events,wasmBytes,peakReserved,maxHoldMs,cues,limit,peaks:{...memory.peaks},end:memory.snapshot()};
      } finally {scene.dispose();}
    },{sceneId:catalog.battleScenes[node],actors,event:source.event,policy});
    await poll();
    return {node,scene:catalog.battleScenes[node],policy,...result,
      jsHeap:heap.length ? {used:Math.max(...heap.map(h=>h.usedSize)),total:Math.max(...heap.map(h=>h.totalSize)),
        backing:Math.max(...heap.map(h=>h.backingStorageSize??0))} : null};
  } finally {clearInterval(timer);await cdp.detach();await page.close();}
}

async function measureLive(node,policy) {
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  const errors=[];page.on("pageerror",error=>errors.push(String(error)));
  if (!diagnose || budgetIsolation) await page.addInitScript(observeImages);
  await page.addInitScript(({key,value})=>localStorage.setItem(key,value),profiles[node]);
  await page.route("**/python/dd_bridge.py",async route=>{
    const body=await readFile(path.join(site,"python/dd_bridge.py"),"utf8");
    await route.fulfill({contentType:"text/plain",body:body+"\nimport random as _r4_random\n_r4_random.seed(431)\n"});
  });
  await page.route("**/js/pyd4_runtime.js",async route=>{
    const body=await readFile(path.join(site,"js/pyd4_runtime.js"),"utf8");
    const hook=`\n;(()=>{const factory=window.DDPythonRuntimeFactory;
      window.DDPythonRuntimeFactory=()=>{const runtime=factory(),submit=runtime.submitBattleIntent;
      runtime.submitBattleIntent=async intent=>{const result=await submit(intent);
        (window.__r4Submitted??=[]).push(result.accepted);
        ${selectionDiagnosis?'if (result.accepted && result.result_batch?.events?.length<=256) window.__r4Batch=result.result_batch;':''}
        return result;};return runtime;};})();`;
    await route.fulfill({contentType:"text/javascript",body:body+hook});
  });
  const cdp=await page.context().newCDPSession(page), heap=[];let budgetMemory=null;
  let polling=false;
  const poll=async()=>{if (polling) return;polling=true;
    try {heap.push(await cdp.send("Runtime.getHeapUsage"));} catch {} finally {polling=false;}};
  const timer=diagnose?null:setInterval(poll,100);
  try {
    const target=new URL(url);target.pathname="/";
    target.search=new URLSearchParams({graphics:"approach",r4:policy,r4trace:"1",...(diagnose?{r4resources:"1"}:{}),
      ...(selectionDiagnosis?{r4select:"1"}:{}),...(p3?{r4batch:"1"}:{})});
    await page.goto(target.href,{waitUntil:"domcontentloaded"});
    await page.waitForFunction(()=>window.__DD_BROWSER_READY__,null,{timeout:180000});
    await page.getByRole("button",{name:"Start",exact:true}).click();
    await page.getByRole("button",{name:"Continue",exact:true}).click();
    await page.getByRole("button",{name:"Enter Battle",exact:true}).click();
    await page.locator('#woodland-battle[data-stage="commands"]').waitFor({timeout:60000});
    const eligibility=await page.evaluate(()=>window.DDCombatOperations.getEligibility());
    assert.equal(eligibility.route_node_id,node,"Wrong seeded encounter");
    const controls=page.locator(".woodland-controls");
    await controls.getByRole("button",{name:"Attack",exact:true}).click();
    await controls.locator("button[data-actor]:not(:disabled)").first().click();
    const move=controls.getByRole("button",{name:"Crestgrave Reaping",exact:true});
    assert.ok(await move.isEnabled(),"Reference move is unavailable");
    if (budgetIsolation) {
      budgetMemory=await createBudgetMemorySampler(page,browser);
      await budgetMemory.take("baseline");budgetMemory.start();
    }
    if (qualification || diagnose) await move.evaluate(button=>button.addEventListener("click",()=>{
      window.__r4InputAt=performance.now();
    },{capture:true,once:true}));
    await move.click();
    const collectionErrors=[];
    try {
      await page.waitForFunction(()=>window.__r4Submitted?.length>0,null,{timeout:60000});
      await page.waitForFunction(()=>{const b=document.querySelector("#woodland-battle");
        return b.hidden || b.dataset.stage==="commands";},null,{timeout:60000});
    } catch (error) {if (!counterfactual) throw error;collectionErrors.push(String(error));}
    if (diagnose) {
      try {
        await page.waitForFunction(()=>window.__ddR4Trace.snapshot().events.some(e=>
          e.type==="complete" && e.at>=window.__r4InputAt),null,{timeout:60000,polling:100});
      } catch (error) {if (!counterfactual) throw error;collectionErrors.push(String(error));}
      const checkpoint=await page.evaluate(()=>({input:window.__r4InputAt,ready:performance.now()}));
      if (budgetMemory) {await budgetMemory.stop();await budgetMemory.take("ready");}
      const checks=counterfactual && !selectionDiagnosis?await counterfactualChecks(page):null;
      if (budgetMemory) await budgetMemory.take("disposed");
      const result={...await page.evaluate(()=>({input:window.__r4InputAt,ready:performance.now(),
        accepted:window.__r4Submitted,visibility:document.visibilityState,
        resources:window.__ddR4ResourceTrace.snapshot(),presentation:window.__ddR4Trace.snapshot(),
        ...(window.__ddR4SelectionTrace?{selection:window.__ddR4SelectionTrace.snapshot()}:{}),
        ...(window.__r4Batch?{batch:window.__r4Batch}:{}),
        network:performance.getEntriesByType("resource").filter(e=>e.initiatorType==="fetch")
          .map(e=>({path:new URL(e.name).pathname,start:e.startTime,fetchStart:e.fetchStart,
            responseStart:e.responseStart,end:e.responseEnd,transfer:e.transferSize,
            encoded:e.encodedBodySize,decoded:e.decodedBodySize}))})),...checkpoint,node,policy,errors,
        ...(selectionDiagnosis?{initialCombatants:eligibility.combatants,sceneId:catalog.battleScenes[node]}:{}),
        ...(counterfactual?{checks,collectionErrors,observers:"test-only scene and queue handles"}:{}),
        ...(budgetMemory?{memorySamples:budgetMemory.samples,memoryErrors:budgetMemory.errors,
          processMeasurement:budgetMemory.processMeasurement}:{})};
      if (selectionCorrection) {
        result.ownership=await selectionOwnershipChecks(page);
        result.resources=await page.evaluate(()=>window.__ddR4ResourceTrace.snapshot());
        const verdict=selectionOwnershipVerdict(result.ownership,result.resources);
        Object.assign(result.ownership,verdict);
        result.ownership.issues=[...verdict.observerFailures,...verdict.runtimeFailures];
      }
      return result;
    }
    if (qualification) return await qualifyLive(page,cdp,heap,node,policy,errors);
    const result=await page.evaluate(()=>{
      const trace=window.__ddR4Trace.snapshot(), events=trace.events;
      const of=type=>events.filter(e=>e.type===type);
      return {accepted:window.__r4Submitted,traceDropped:trace.dropped,
        wasmBytes:Math.max(0,...of("runtime-memory").map(e=>e.wasmBytes)),
        peakReserved:Math.max(0,...of("dom-pose").map(e=>e.peak??0)),
        maxHoldMs:Math.max(0,...of("resource-hold").map(e=>e.end-e.start)),
        limits:of("reservation-limit"),stalls:of("queue-stall"),fallbacks:of("fallback"),snapshots:of("frame-snapshot"),
        cues:of("cue").length,memory:window.__r4Memory.snapshot(),peaks:{...window.__r4Memory.peaks}};
    });
    assert.deepEqual(result.accepted,[true],"Action must be accepted exactly once");
    assert.equal(result.traceDropped,0,"Trace overflow");
    await poll();
    return {node,scene:catalog.battleScenes[node],policy,...result,
      jsHeap:heap.length ? {used:Math.max(...heap.map(h=>h.usedSize)),total:Math.max(...heap.map(h=>h.totalSize)),
        backing:Math.max(...heap.map(h=>h.backingStorageSize??0))} : null};
  } finally {clearInterval(timer);await budgetMemory?.dispose();await cdp.detach();await page.close();}
}

// Checks run after playback. Weak handles never extend a queue's lifetime.
async function selectionOwnershipChecks(page) {
  const errors=[];let ready=[],disposed=[],tracked=0,traceEnd=0,traceOmitted=null,readyAt=null;
  try {
    await page.waitForFunction(()=>{
      const rows=window.__r4WeakQueues;
      return !!rows?.length && rows.every(({ref})=>{
        if (!ref || typeof ref.deref!=="function") return true;
        const q=ref.deref();return !q || q.active===0;
      });
    },null,{timeout:5000});
    ({ready,tracked,traceEnd,traceOmitted,readyAt}=await page.evaluate(digests=>{
      const displayed=[...new Set([...document.querySelectorAll("#woodland-battle .woodland-layer[data-clip]")]
        .map(layer=>digests[layer.dataset.clip]))];
      const queues=window.__r4WeakQueues??[],trace=window.__ddR4ResourceTrace.snapshot();
      return {tracked:queues.length,traceEnd:trace.events.length,traceOmitted:trace.omitted,readyAt:performance.now(),
        ready:queues.map(({id,scene,ref})=>{
          if (!ref || typeof ref.deref!=="function") return {id,scene,unavailable:"missing handle"};
          const q=ref.deref();
          if (!q) return {id,scene,unavailable:"collected"};
          const entries=[...q.entries.values()].map(e=>({key:e.key,state:e.state,bytes:e.bytes,
            temporary:e.transientBytes,priorities:[...e.refs.values()].map(r=>r.priority)}));
          return {id,scene,closed:q.closed,active:q.active,bytes:q.bytes,peak:q.peak,budget:q.budget,
            displayed:q.closed?[]:displayed,projection:window.__r4ExpectedScenes?.get(q)??null,entries};
        })};
    },clipDigests));
  } catch (error) {errors.push("ready: "+String(error));}
  try {
    await page.evaluate(()=>{
      for (const ref of window.__r4WeakScenes??[]) {
        if (ref && typeof ref.deref==="function") ref.deref()?.dispose();
      }
    });
    await page.waitForFunction(()=>window.__r4QueueDisposals?.length>=2,null,{timeout:6000});
    disposed=await page.evaluate(()=>window.__r4QueueDisposals??[]);
  } catch (error) {
    errors.push("disposal: "+String(error));
    disposed=await page.evaluate(()=>window.__r4QueueDisposals??[]);
  }
  return {ready,tracked,traceEnd,traceOmitted,readyAt,disposed,errors,
    scope:"Weak test handles; disposal runs after the measured action."};
}

// The projected visible set comes from the evaluator's painted pictures. The
// existing resource trace independently accounts for retained, unleased cache.
function selectionExpectedInventory(projection,resources,budget) {
  const observerFailures=[],runtimeFailures=[];
  if (!projection || !Number.isSafeInteger(projection.scene) || !Array.isArray(projection.visible) ||
      !resources || resources.omitted!==0 || !Array.isArray(resources.events)) {
    return {observerFailures:["missing projection or complete resource trace"],runtimeFailures,entries:[],frameBytes:0};
  }
  const events=resources.events.filter(e=>e.scene===projection.scene);
  if (!resources.events.some(e=>e.id===projection.scene && e.type==="scene-create"))
    observerFailures.push("missing scene identity");
  const entries=new Map(),leases=new Map();let frameBytes=0;
  for (const e of events) {
    if (e.type==="queue-request") {
      if (entries.has(e.key)) observerFailures.push("duplicate request for "+e.key);
      entries.set(e.key,{key:e.key,request:e.request,state:"queued",bytes:e.bytes,temporary:e.transientBytes});
    }
    const entry=entries.get(e.key);
    if (e.type==="queue-admitted") {
      if (!entry || entry.request!==e.request || entry.state!=="queued") runtimeFailures.push("invalid admission "+e.key);
      else entry.state="active";
    }
    if (e.type==="queue-load-settled" && entry?.request===e.request) {
      if (e.cancelled) entries.delete(e.key);else entry.state="ready";
    }
    if ((e.type==="queue-drop" || e.type==="queue-load-failed") && entry?.request===e.request)
      entries.delete(e.key);
    if (e.type==="queue-lease-acquire") {
      if (leases.has(e.lease)) observerFailures.push("duplicate lease "+e.lease);
      leases.set(e.lease,e.request);
    }
    if (e.type==="queue-lease-release" && !leases.delete(e.lease)) observerFailures.push("unmatched lease "+e.lease);
    if (e.type==="queue-eviction-request" && (e.state!=="ready" || [...leases.values()].includes(e.request)))
      runtimeFailures.push("invalid eviction "+e.key);
    if (e.type==="frame-reservation") frameBytes+=e.bytes;
    if (e.type==="frame-reservation-release") frameBytes-=e.bytes;
    if (e.type==="queue-reservation" || e.type==="frame-reservation") {
      if (!Number.isSafeInteger(e.total) || e.total<0) observerFailures.push("invalid reservation record");
      else if (e.total>budget) runtimeFailures.push("reservation exceeds budget");
    }
  }
  const visible=new Map();
  for (const item of projection.visible) {
    if (!item || typeof item.key!=="string" || !Number.isSafeInteger(item.bytes) || item.bytes<1 || visible.has(item.key)) {
      observerFailures.push("invalid projected resource");continue;
    }
    visible.set(item.key,item.bytes);
    const entry=entries.get(item.key);
    if (!entry || entry.bytes!==item.bytes) observerFailures.push("missing or conflicting projected request "+item.key);
  }
  if (!visible.size || frameBytes<0) observerFailures.push("empty projection or invalid frame accounting");
  return {observerFailures,runtimeFailures,frameBytes,entries:[...entries.values()].map(e=>({
    key:e.key,state:e.state,bytes:e.bytes,temporary:e.temporary,priorities:visible.has(e.key)?[0,0]:[]
  })),visible:[...visible.keys()]};
}

function selectionOwnershipVerdict(snapshot,resources) {
  const observerFailures=[...snapshot.errors],runtimeFailures=[],observations=[];
  if (!resources || !Array.isArray(resources.events) || !Number.isSafeInteger(snapshot.traceEnd) ||
      snapshot.traceEnd<0 || snapshot.traceEnd>resources.events.length || snapshot.traceOmitted!==0 ||
      resources.omitted!==0) {
    observerFailures.push("missing or incomplete ready-state trace");resources={events:[],omitted:1};
  } else resources={events:resources.events.slice(0,snapshot.traceEnd),omitted:0};
  const expectedIds=[0,1];
  if (snapshot.tracked!==expectedIds.length) observerFailures.push("unexpected tracked queue count");
  const readyIds=snapshot.ready.map(q=>q.id),disposedIds=snapshot.disposed.map(q=>q.id);
  for (const [label,ids] of [["ready",readyIds],["disposal",disposedIds]]) {
    if (ids.length!==expectedIds.length || new Set(ids).size!==ids.length ||
        ids.some(id=>!expectedIds.includes(id)) || expectedIds.some(id=>!ids.includes(id)))
      observerFailures.push(label+" IDs do not match expected queues");
  }
  const disposals=new Map(),scenes=new Map(resources.events.filter(e=>e.type==="scene-create").map(e=>[e.id,e]));
  for (const id of expectedIds) {
    const rows=snapshot.disposed.filter(q=>q.id===id);
    if (rows.length!==1) continue;
    const d=rows[0];disposals.set(id,d);
    if (typeof d.closed!=="boolean" || ![d.active,d.bytes,d.entries].every(Number.isSafeInteger))
      observerFailures.push("queue "+id+" incomplete disposal record");
    else if (!d.closed || d.active!==0 || d.bytes!==0 || d.entries!==0)
      runtimeFailures.push("queue "+id+" disposal retains work or resources");
    const q=snapshot.ready.find(row=>row.id===id);
    if (!Number.isSafeInteger(d.scene) || d.scene!==q?.scene)
      observerFailures.push("queue "+id+" disposal identity unavailable or mismatched");
  }
  const current=snapshot.ready.filter(q=>!q.unavailable && !q.closed && q.projection);
  if (current.length!==1) observerFailures.push("expected one directly observed live queue");
  const liveScene=current.length===1?scenes.get(current[0].scene):null;
  for (const id of expectedIds) {
    const rows=snapshot.ready.filter(q=>q.id===id);
    if (rows.length!==1) {observations.push({id,status:"unavailable"});continue;}
    const q=rows[0],d=disposals.get(id),bad=[],unknown=[];
    if (q.unavailable) {
      const created=scenes.get(q.scene);
      const retired=!!(created && liveScene && created.id!==liveScene.id &&
        Number.isFinite(created.at) && Number.isFinite(liveScene.at) && created.at<liveScene.at &&
        Number.isFinite(snapshot.readyAt) && liveScene.at<=snapshot.readyAt &&
        d && d.scene===q.scene && d.closed===true && d.active===0 && d.bytes===0 && d.entries===0 &&
        Number.isFinite(d.begin) && Number.isFinite(d.at) && created.at<=d.begin &&
        d.begin<=d.at && d.at<=snapshot.readyAt);
      if (q.unavailable==="collected" && retired) observations.push({id,status:"retired-verified"});
      else {observerFailures.push("queue "+id+" unavailable without established retirement");
        observations.push({id,status:"unavailable"});}
      continue;
    }
    if (typeof q.closed!=="boolean" || !Array.isArray(q.entries) || !Array.isArray(q.displayed) ||
        ![q.active,q.bytes,q.peak,q.budget].every(Number.isSafeInteger) || q.budget<1 ||
        !Number.isSafeInteger(q.scene) || q.entries.some(e=>!e || !Array.isArray(e.priorities))) {
      observerFailures.push("queue "+id+" incomplete snapshot");observations.push({id,status:"unavailable"});continue;
    }
    if (!q.closed && q.projection?.scene!==q.scene) unknown.push("projection identity mismatch");
    let expected={entries:[],frameBytes:0,visible:[],observerFailures:[],runtimeFailures:[]};
    if (!q.closed) expected=selectionExpectedInventory(q.projection,resources,q.budget);
    unknown.push(...expected.observerFailures);bad.push(...expected.runtimeFailures);
    if (!unknown.length) {
      const actual=new Map(q.entries.map(e=>[e.key,e])),wanted=new Map(expected.entries.map(e=>[e.key,e]));
      if (actual.size!==q.entries.length || actual.size!==wanted.size) bad.push("inventory size");
      for (const [key,e] of wanted) {
        const a=actual.get(key);
        if (!a) {bad.push("missing "+key);continue;}
        const priorities=[...a.priorities].sort((x,y)=>x-y);
        if (a.state!==e.state || a.bytes!==e.bytes || a.temporary!==e.temporary ||
            JSON.stringify(priorities)!==JSON.stringify(e.priorities)) bad.push("resource mismatch "+key);
      }
      for (const key of actual.keys()) if (!wanted.has(key)) bad.push("unexpected "+key);
      if (!q.closed && (new Set(q.displayed).size!==expected.visible.length ||
          expected.visible.some(key=>!q.displayed.includes(key)))) bad.push("displayed resources differ from projection");
      const resident=expected.entries.filter(e=>e.state==="ready").reduce((n,e)=>n+e.bytes,0);
      if (expected.entries.some(e=>e.state!=="ready") || q.active!==0 || q.bytes<0 ||
          q.bytes!==resident+expected.frameBytes || q.peak<q.bytes || q.bytes>q.budget || q.peak>q.budget)
        bad.push("unfinished work or incorrect accounting");
    }
    observerFailures.push(...unknown.map(s=>"queue "+id+": "+s));
    runtimeFailures.push(...bad.map(s=>"queue "+id+": "+s));
    observations.push({id,status:unknown.length?"unavailable":bad.length?"observed-invalid":
      q.closed?"observed-closed-valid":"observed-valid"});
  }
  return {observations,observerFailures,runtimeFailures};
}

async function counterfactualChecks(page) {
  const errors=[];let ownership=[],visual=null,disposed=[];
  try {
    await page.waitForFunction(()=>window.__r4Queues?.size && [...window.__r4Queues].every(q=>q.active===0),
      null,{timeout:5000});
    ({ownership,visual}=await page.evaluate(({digests,geometry})=>{
      const layers=[...document.querySelectorAll("#woodland-battle .woodland-layer[data-clip]")];
      const visible=new Set(layers.map(l=>digests[l.dataset.clip]));
      const ownership=[...window.__r4Queues].map(q=>{
        const entries=[...q.entries.values()],resident=entries.filter(e=>e.state==="ready").reduce((n,e)=>n+e.bytes,0);
        const stale=entries.filter(e=>!visible.has(e.key) && (e.refs.size>1 ||
          [...e.refs.values()].some(ref=>ref.priority===0))).map(e=>e.key);
        return {closed:q.closed,active:q.active,bytes:q.bytes,peak:q.peak,resident,
          queued:entries.filter(e=>e.state==="queued").length,stale};
      });
      const frames=layers.map(layer=>{
        const clip=layer.dataset.clip,frame=Number(layer.dataset.frame),child=layer.firstElementChild,c=geometry[clip];
        if (!c || !child || !Number.isInteger(frame)) return {clip,frame,equal:false,reason:"invalid layer"};
        const [w,h]=c.cell;
        if (child instanceof HTMLCanvasElement)
          return {clip,frame,frozen:true,equal:child.width===w && child.height===h};
        if (!(child instanceof HTMLImageElement) || !child.complete || !child.naturalWidth)
          return {clip,frame,equal:false,reason:"image not ready"};
        const matrix=new DOMMatrixReadOnly(getComputedStyle(child).transform),x=-matrix.m41,y=-matrix.m42;
        const expectedX=(frame%c.columns)*w,expectedY=Math.floor(frame/c.columns)*h;
        const a=document.createElement("canvas"),b=document.createElement("canvas");a.width=b.width=w;a.height=b.height=h;
        try {
          const ac=a.getContext("2d",{willReadFrequently:true}),bc=b.getContext("2d",{willReadFrequently:true});
          ac.drawImage(child,x,y,w,h,0,0,w,h);bc.drawImage(child,expectedX,expectedY,w,h,0,0,w,h);
          const av=ac.getImageData(0,0,w,h).data,bv=bc.getImageData(0,0,w,h).data;
          return {clip,frame,equal:x===expectedX && y===expectedY && av.every((v,i)=>v===bv[i])};
        } finally {a.width=b.width=1;a.height=b.height=1;}
      });
      return {ownership,visual:{frames,passed:frames.length>0 && frames.every(f=>f.equal),
        scope:"Ready-frame source-cell offsets and pixels; frozen canvases checked for dimensions only."}};
    },{digests:clipDigests,geometry:clipGeometry}));
  } catch (error) {errors.push("ready: "+String(error));}
  try {
    await page.evaluate(()=>{for (const scene of window.__r4Scenes??[]) scene.dispose();});
    await page.waitForFunction(()=>window.__r4Queues?.size && [...window.__r4Queues].every(q=>q.active===0),
      null,{timeout:5000});
    disposed=await page.evaluate(()=>[...(window.__r4Queues??[])].map(q=>({closed:q.closed,active:q.active,
      bytes:q.bytes,entries:q.entries.size})));
  } catch (error) {errors.push("disposal: "+String(error));}
  return {ownership,visual,disposed,errors};
}

async function diagnoseHold() {
  let referenceBatch,referenceSha256;
  if (p3) {
    const raw=await readFile(path.join(root,"../docs/current/native/p6-r4-evidence/observer-lifecycle-verification-trace.json.gz"));
    referenceSha256=hash(raw);
    assert.equal(referenceSha256,"f196126eba6501f3f9590e0fe719ab3c0c67c888c2a6e64fdbe3ee23f5416c57");
    referenceBatch=JSON.parse(gunzipSync(raw)).batch;
  }
  const row=await measureLive("surface_goblin_lord","deadline");
  const files=["web/play/woodland/presentation_delivery.mjs","web/play/woodland/batch_projection.mjs",
    "web/play/woodland/battle.mjs","web/play/woodland/deadline_schedule.mjs",
    "web/play/woodland/verified_images.mjs","web/play/resources/deadline_queue.mjs",
    "web/play/resources/verified_images.mjs","web/play/resources/select_resource_uses.mjs","web/play/resources/batch_preparation.mjs",
    "web/play/woodland/presentation_client.mjs",
    "web/play/woodland/presentation_wasm.mjs","tests_graphics/r4_browser_residency.mjs","tests_graphics/p3_evidence.mjs"];
  if (budgetIsolation) files.push("tests_graphics/r4_budget_memory.mjs");
  const proof=["manifest.json","bundle.json","present.wasm","present.mjs","assets.browser.json"];
  const hashes=async(base,names)=>Object.fromEntries(await Promise.all(names.map(async name=>
    [name,hash(await readFile(path.join(base,name)))])));
  const report={schema:1,mode:p3?"p3":selectionCorrection?"selection-correction":selectionDiagnosis?"selection-diagnosis":budgetIsolation?"budget-isolation":
    counterfactual?"counterfactual":"diagnostic",seed:431,viewport:[1280,720],
    baseline:execFileSync("git",["rev-parse","HEAD"],{cwd:root,encoding:"utf8"}).trim(),
    browser:browser.version(),clock:"performance.now() milliseconds; network and long tasks use the same time origin",
    source:await hashes(root,files),proof:await hashes(path.join(site,"presentation-proof"),proof),
    overlayAssets:hash(await readFile(path.join(path.resolve(bundleArg),"assets.browser.json"))),...row,
    ...(p3?{referenceSha256,p3:analyzeP3(row,referenceBatch)}:{})};
  await writeFile(out,gzipSync(Buffer.from(JSON.stringify(report)),{level:9}),{flag:"wx"});
  console.log(`DD_R4|HOLD_TRACE|${row.resources.events.length} events|${row.resources.omitted} omitted`);
  assert.deepEqual(row.accepted,[true]);assert.equal(row.resources.omitted,0);assert.equal(row.presentation.dropped,0);
  assert.deepEqual(row.errors,[]);assert.equal(row.visibility,"visible");
  if (budgetIsolation || selectionDiagnosis) {
    const mount=row.presentation.events.find(e=>e.type==="mount" && e.resourceBudget===512*1024*1024);
    assert.ok(mount,"The isolated hard budget was not applied");
    assert.equal(mount.selectionLimit,256*1024*1024*.72,"The absolute soft gate changed");
  }
  if (selectionDiagnosis) {
    assert.ok(row.selection,"Missing selection trace");
    assert.ok(row.batch?.events?.length,"Missing accepted batch context");
  }
  if (selectionCorrection) assert.deepEqual(row.ownership.issues,[],"Live ownership verification failed");
  if (p3) assert.deepEqual(report.p3.failures,[],"P3 functional qualification failed");
}

// Read-only observations of the real scene and queue, followed by test-owned
// teardown. No command is submitted again and no gameplay result is replayed.
async function qualifyLive(page,cdp,heap,node,policy,errors) {
  const timing=await page.evaluate(()=>{
    const {events,dropped}=window.__ddR4Trace.snapshot(), input=window.__r4InputAt;
    const ready=performance.now(), rows=events.filter(e=>e.at>=input && e.at<=ready);
    const frames=events.filter(e=>e.type==="raf" && e.at<input).slice(-61);
    const intervals=frames.slice(1).map((e,i)=>e.time-frames[i].time).filter(v=>v>0).sort((a,b)=>a-b);
    const refresh=intervals.length>=10 ? intervals[Math.floor(intervals.length/2)] : null;
    const poses=rows.filter(e=>e.type==="first-pose"), completions=rows.filter(e=>e.type==="complete");
    let activeStart=null;const activeHolds=[],allHolds=[];
    for (const e of rows) {
      if (e.type==="first-pose") activeStart=e.at;
      if (e.type==="resource-hold") {
        const ms=e.end-e.start;allHolds.push(ms);
        if (activeStart!==null && e.start>=activeStart) activeHolds.push(ms);
      }
      if (e.type==="complete" || e.type==="dispatch") activeStart=null;
    }
    const raf=rows.filter(e=>e.type==="raf"), gaps=raf.slice(1).map((e,i)=>e.time-raf[i].time);
    return {input,ready,refresh,refreshSamples:intervals.length,dropped,visibility:document.visibilityState,
      accepted:window.__r4Submitted,firstPoseMs:poses.length?poses[0].at-input:null,
      completeMs:completions.length?completions.at(-1).at-input:null,nextReadyMs:ready-input,
      dispatches:rows.filter(e=>e.type==="dispatch").length,poses:poses.length,completions:completions.length,
      cues:rows.filter(e=>e.type==="cue").length,activeHolds,allHolds,
      maxFrameGapMs:Math.max(0,...gaps),frameGaps:gaps.length,
      peakReserved:Math.max(0,...events.filter(e=>e.type==="dom-pose").map(e=>e.peak??0)),
      fallbacks:events.filter(e=>e.type==="fallback").map(e=>e.reason),
      snapshots:events.filter(e=>e.type==="frame-snapshot").map(e=>({bytes:e.bytes,released:e.released})),
      wasmBytes:Math.max(0,...events.filter(e=>e.type==="runtime-memory").map(e=>e.wasmBytes)),
      imagePeaks:{...window.__r4Memory.peaks},imageAtReady:window.__r4Memory.snapshot()};
  });
  await page.waitForFunction(()=>window.__r4Queues?.size && [...window.__r4Queues].every(q=>q.active===0),null,{timeout:5000});
  const ownership=await page.evaluate(digests=>{
    const visible=new Set([...document.querySelectorAll("#woodland-battle .woodland-layer[data-clip]")]
      .map(layer=>digests[layer.dataset.clip]));
    return [...window.__r4Queues].map(q=>{
      const entries=[...q.entries.values()], resident=entries.filter(e=>e.state==="ready").reduce((n,e)=>n+e.bytes,0);
      const stale=entries.filter(e=>!visible.has(e.key) && (e.refs.size>1 ||
        [...e.refs.values()].some(ref=>ref.priority===0))).map(e=>e.key);
      return {closed:q.closed,active:q.active,bytes:q.bytes,peak:q.peak,resident,
        queued:entries.filter(e=>e.state==="queued").length,
        unpinned:entries.filter(e=>e.state==="ready" && !e.refs.size).length,stale};
    });
  },clipDigests);
  await page.evaluate(()=>{for (const scene of window.__r4Scenes??[]) scene.dispose();});
  await page.waitForFunction(()=>[...window.__r4Queues].every(q=>q.active===0),null,{timeout:5000});
  const disposed=await page.evaluate(()=>[...window.__r4Queues].map(q=>({closed:q.closed,active:q.active,
    bytes:q.bytes,entries:q.entries.size})));
  try {heap.push(await cdp.send("Runtime.getHeapUsage"));} catch {}
  const issues=[];
  if (errors.length) issues.push("page errors: "+errors.join("; "));
  if (timing.dropped || timing.visibility!=="visible") issues.push("incomplete or hidden trace");
  if (timing.accepted?.length!==1 || timing.accepted[0]!==true) issues.push("action not accepted exactly once");
  if (!timing.poses || timing.dispatches!==timing.completions || !timing.cues) issues.push("incomplete playback");
  if (timing.fallbacks.length || timing.peakReserved>256*1024*1024) issues.push("fallback or budget violation");
  if (!timing.refresh) issues.push("refresh interval unavailable");
  else if (timing.activeHolds.some(ms=>ms>2*timing.refresh)) issues.push("active resource hold exceeds two refreshes");
  if (!ownership.length || ownership.some(q=>q.active || q.bytes!==q.resident || q.stale.length))
    issues.push("stale lease or unreleased temporary reservation at ready");
  if (!disposed.length || disposed.some(q=>!q.closed || q.active || q.bytes || q.entries)) issues.push("resources remain after disposal");
  return {node,scene:catalog.battleScenes[node],policy,...timing,ownership,disposed,issues,
    jsHeap:heap.length?{used:Math.max(...heap.map(h=>h.usedSize)),total:Math.max(...heap.map(h=>h.totalSize)),
      backing:Math.max(...heap.map(h=>h.backingStorageSize??0))}:null};
}

async function checkSnapshot() {
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  try {
    await page.goto(url,{waitUntil:"domcontentloaded"});
    const result=await page.evaluate(async()=>{
      const {loadPresentation,createPacketPainter}=await import("./woodland/presentation_wasm.mjs");
      const runtime=await loadPresentation(), stage=document.querySelector("#stage");
      const painter=createPacketPainter(stage,runtime), clip="goblin_lord-approach";
      try {
        await painter.prepare([clip]);
        const [w,h]=runtime.bundle.clips[clip].cell, columns=runtime.bundle.clips[clip].columns, frame=2;
        const picture={id:"test",clip,frame,order:0,x:0,y:0,width:w,height:h,opacity:1};
        painter.paint([picture]);
        const layer=stage.querySelector('[data-layer="test"]'), image=layer.firstChild;
        const reference=document.createElement("canvas");reference.width=w;reference.height=h;
        const context=reference.getContext("2d");
        context.drawImage(image,(frame%columns)*w,Math.floor(frame/columns)*h,w,h,0,0,w,h);
        const bytes=painter.snapshotBytes(new Set([clip]));painter.snapshot(new Set([clip]));
        const frozen=layer.firstChild, a=context.getImageData(0,0,w,h).data;
        const b=frozen.getContext("2d").getImageData(0,0,w,h).data;
        const equal=a.length===b.length && a.every((value,i)=>value===b[i]);
        painter.release([clip]);await painter.prepare([clip]);painter.paint([{...picture,frame:3}]);
        return {bytes,equal,frozen:frozen.tagName,restored:layer.firstChild.tagName,frame:layer.dataset.frame};
      } finally {painter.dispose();runtime.dispose();}
    });
    assert.ok(result.bytes>0);assert.equal(result.equal,true);assert.equal(result.frozen,"CANVAS");
    assert.equal(result.restored,"IMG");assert.equal(result.frame,"3");
    console.log(`DD_R4|FRAME_SNAPSHOT|${JSON.stringify(result)}`);
    return result;
  } finally {await page.close();}
}

async function qualify() {
  const nodes=["surface_goblin_lord","surface_warrior_pair","surface_shaman_pair","surface_elite_patrol"];
  const files=["web/play/woodland/presentation_delivery.mjs","web/play/woodland/batch_projection.mjs",
    "web/play/woodland/battle.mjs","web/play/woodland/deadline_schedule.mjs",
    "web/play/woodland/verified_images.mjs","web/play/resources/deadline_queue.mjs",
    "web/play/resources/verified_images.mjs","web/play/resources/select_resource_uses.mjs","web/play/resources/batch_preparation.mjs",
    "web/play/woodland/presentation_wasm.mjs",
    "web/play/woodland/presentation_client.mjs","tools/build_presentation.py"];
  const proof=["manifest.json","bundle.json","present.wasm","present.mjs","assets.browser.json"];
  const hashes=async(base,names)=>Object.fromEntries(await Promise.all(names.map(async name=>
    [name,hash(await readFile(path.join(base,name)))])));
  const report={schema:1,baseline:execFileSync("git",["rev-parse","HEAD"],{cwd:root,encoding:"utf8"}).trim(),
    browser:browser.version(),policy:"deadline",budget:256*1024*1024,repetitions:3,
    source:await hashes(root,files),proof:await hashes(path.join(site,"presentation-proof"),proof),
    overlayAssets:hash(await readFile(path.join(path.resolve(bundleArg),"assets.browser.json"))),
    scope:"One real Python action per fresh seeded browser session. Test-only scene/queue observers. " +
      "Refresh is an rAF proxy; logical reservations are not process or GPU measurements. " +
      "GPU residency and browser process memory are unavailable.",records:[]};
  const save=()=>writeFile(out,JSON.stringify(report,null,2)+"\n");
  try {
    report.snapshot=await checkSnapshot();await save();
    for (let repeat=1;repeat<=3;repeat++) for (const node of nodes) {
      let row;
      try {row=await measureLive(node,"deadline");}
      catch (error) {row={node,policy:"deadline",issues:[String(error).replaceAll(root,"<root>").replaceAll(site,"<site>")]};}
      row.repeat=repeat;report.records.push(row);
      report.status=row.issues.length?"failed":report.records.length===12?"passed":"incomplete";
      await save();console.log(`DD_R4|QUALIFY|${node}|${repeat}|${report.status}`);
      if (row.issues.length) {process.exitCode=1;return;}
    }
  } catch (error) {
    report.status="failed";report.error=String(error).replaceAll(root,"<root>").replaceAll(site,"<site>");
    await save();process.exitCode=1;
  }
}

try {
  if (diagnose) {
    await diagnoseHold();
  } else if (qualification) {
    await qualify();
  } else if (flags.includes("--snapshot-check")) {
    await checkSnapshot();
  } else {
  const records=[];
  const run=flags.includes("--synthetic") ? measure : measureLive;
  const nodeFilter=flags.find(f=>f.startsWith("--node="))?.slice(7);
  const nodeList=flags.find(f=>f.startsWith("--nodes="))?.slice(8).split(",");
  const policyFilter=flags.find(f=>f.startsWith("--policy="))?.slice(9);
  if (nodeFilter && !Object.hasOwn(encounters,nodeFilter)) throw Error("Unknown encounter");
  if (nodeList && (nodeFilter || new Set(nodeList).size!==nodeList.length ||
      nodeList.some(n=>!Object.hasOwn(encounters,n)))) throw Error("Invalid encounter list");
  if (policyFilter && !["deadline","full"].includes(policyFilter)) throw Error("Unknown policy");
  const cases=nodeFilter ? [nodeFilter] : nodeList??Object.keys(encounters);
  for (const node of cases) {
    const policy=policyFilter??"deadline";
    records.push(await run(node,policy));console.log(`DD_R4|RESIDENCY_CASE|${node}|${policy}`);
  }
  if (!nodeFilter && !nodeList && !policyFilter) records.push(await run(cases[0],"full"));
  await writeFile(out,JSON.stringify({schema:1,browser:browser.version(),
    scope:"Isolated authored encounter fixtures; no campaign traversal. No GPU counter available. " +
      "Decoded RGBA is a 4-byte-per-pixel estimate; browser caches and GPU residency are not observable.",records},null,2)+"\n");
  if (flags.includes("--expect-ready")) for (const row of records.filter(r=>r.policy==="deadline")) {
    if (row.events) {
      assert.equal(row.events.filter(e=>e.type==="fallback").length,0,`${row.node} fell back`);
      assert.ok(row.events.some(e=>e.type==="complete"),`${row.node} did not complete`);
    } else {
      assert.equal(row.fallbacks.length,0,`${row.node} fell back`);
      assert.ok(row.peakReserved<=256*1024*1024,`${row.node} exceeded the reservation budget`);
      assert.ok(row.wasmBytes>0,`${row.node} did not initialize Wasm`);
    }
    assert.ok(row.cues>0,`${row.node} did not deliver a cue`);
  }
  console.log(`DD_R4|RESIDENCY|${records.length} isolated scenes`);
  }
} finally {await browser.close();await new Promise(resolve=>server.close(resolve));}
