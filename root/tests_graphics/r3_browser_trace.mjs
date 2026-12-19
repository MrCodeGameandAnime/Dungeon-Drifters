// Diagnostic instrumentation only; no production hooks or execution of unverified code.
import assert from "node:assert/strict";
import {createServer} from "node:http";
import {readFile, writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg, proofArg, output, ...flags] = process.argv.slice(2);
if (!siteArg || !proofArg || !output) throw Error("Usage: r3_browser_trace <site> <proof> <output> [--faults] [--compiled-assets] [--quick]");
const site = path.resolve(siteArg), proof = path.resolve(proofArg);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const reference = JSON.parse(await readFile(path.join(root, "presentation/tests/fixtures/browser-reference.json")));
const inputs = JSON.parse(await readFile(path.join(root, "presentation/tests/fixtures/browser-reference.inputs.json")));
const mime = {".mjs":"text/javascript", ".json":"application/json", ".wasm":"application/wasm",
  ".png":"image/png", ".webp":"image/webp", ".css":"text/css"};
const server = createServer(async (req, res) => {
  try {
    const name = decodeURIComponent(new URL(req.url, "http://localhost").pathname);
    if (name === "/") {
      res.writeHead(200, {"Content-Type":"text/html", "Cache-Control":"no-store"});
      res.end('<!doctype html><link rel="stylesheet" href="/woodland/woodland.css"><style>body{margin:0}#stage{width:100vw;height:100vh}</style><div id="stage" class="woodland-viewport"></div>');
      return;
    }
    const base = name.startsWith("/proof/") ? proof : site;
    const file = path.resolve(base, name.startsWith("/proof/") ? name.slice(7) : name.slice(1));
    const relative = path.relative(base, file);
    if (relative.startsWith("..") || path.isAbsolute(relative)) throw Error("Invalid path");
    const bytes = await readFile(file);
    res.writeHead(200, {"Content-Type":mime[path.extname(file)] ?? "application/octet-stream", "Cache-Control":"no-store"});
    res.end(bytes);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});

async function capture(name, instrument, fault = "") {
  const item = reference.cases.find(c => c.name === name), input = inputs.inputs.find(c => c.name === name);
  const page = await browser.newPage({viewport:{width:1280,height:720}}), errors = [];
  page.on("pageerror", error => errors.push(String(error)));
  await page.addInitScript(({instrument, fault}) => {
    const rows = [], buffers = new WeakMap(), responses = new WeakMap(), modules = new WeakMap(), decoded = new Map();
    let origin = 0, phase = "startup", generation = 0, injected = false;
    const now = () => performance.now();
    function begin(name, resource = "", deps = []) {
      const row = {id:rows.length, name, resource, phase, generation, deps:[...new Set(deps)], start_ms:now()-origin};
      rows.push(row); return row;
    }
    function finish(row) { row.end_ms = now()-origin; return row.id; }
    function inject(name, async) {
      if (fault !== name || injected) return async ? Promise.resolve() : undefined;
      injected = true;
      if (async) return new Promise(resolve => setTimeout(resolve, 50));
      const until = now()+50; while (now()<until) {}
    }
    function sync(name, fn, resource = "", deps = []) {
      const row = begin(name, resource, deps); inject(name, false);
      try { return fn(); } finally { finish(row); }
    }
    async function span(name, fn, resource = "", deps = []) {
      const row = begin(name, resource, deps);
      try { await inject(name, true); return await fn(row); } finally { finish(row); }
    }
    function barrier(name, explicit) {
      const deps = explicit ?? rows.filter(r => r.phase === phase && r.end_ms !== undefined).map(r => r.id);
      const row = begin(name, "", deps); finish(row); return row.id;
    }
    window.__r3 = {rows, sync, span, barrier, begin(){origin=now();}, phase(v){phase=v;generation++;},
      latest(name){return rows.findLast(r=>r.name===name && r.end_ms!==undefined)?.id;},
      network(){return performance.getEntriesByType("resource").filter(e=>e.startTime>=origin)
        .map(e=>({resource:e.name,start_ms:e.startTime-origin,end_ms:e.responseEnd-origin,bytes:e.transferSize}));},
      elapsed(){return now()-origin;}, get injected(){return injected;}};
    if (!instrument) return;
    const fetch0 = window.fetch;
    window.fetch = async (url, ...args) => {
      let row;
      const response = await span("fetch", r => {row=r; return fetch0.call(window, url, ...args);}, String(url));
      responses.set(response, row.id); return response;
    };
    const read = Response.prototype.arrayBuffer;
    Response.prototype.arrayBuffer = async function(...args) {
      let row;
      const dep = responses.get(this);
      const bytes = await span("body", r => {row=r; return read.apply(this, args);}, this.url, dep===undefined?[]:[dep]);
      buffers.set(bytes, row.id); return bytes;
    };
    const digest = crypto.subtle.digest.bind(crypto.subtle);
    crypto.subtle.digest = (algorithm, bytes) => {
      const dep = buffers.get(bytes);
      return span("digest", () => digest(algorithm, bytes), String(bytes.byteLength), dep===undefined?[]:[dep]);
    };
    const compile = WebAssembly.compile.bind(WebAssembly);
    WebAssembly.compile = async bytes => {
      let row; const dep = buffers.get(bytes);
      const module = await span("compile", r => {row=r; return compile(bytes);}, String(bytes.byteLength), dep===undefined?[]:[dep]);
      modules.set(module, row.id); return module;
    };
    const Instance = WebAssembly.Instance;
    WebAssembly.Instance = new Proxy(Instance, {construct(target, args) {
      const dep = modules.get(args[0]);
      return sync("instantiate", () => Reflect.construct(target, args), "", dep===undefined?[]:[dep]);
    }});
    const decode = HTMLImageElement.prototype.decode;
    HTMLImageElement.prototype.decode = function(...args) {
      const url=this.currentSrc || this.src; let row;
      return span("decode", r => {row=r; return decode.apply(this,args);}, url)
        .then(value=>{decoded.set(url,row.id); return value;});
    };
    const replace = Element.prototype.replaceChildren;
    Element.prototype.replaceChildren = function(...args) {
      if (!this.classList?.contains("woodland-layer")) return replace.apply(this,args);
      const dep=decoded.get(args[0]?.currentSrc || args[0]?.src);
      return sync("paint", () => replace.apply(this,args), this.dataset.layer || "", dep===undefined?[]:[dep]);
    };
    const parse = JSON.parse;
    JSON.parse = function(value, ...args) { return sync("parse", () => parse.call(this,value,...args), String(value.length)); };
  }, {instrument, fault});
  try {
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    const result = await page.evaluate(async ({item, input, compiled}) => {
      const p = window.__r3, stage = document.querySelector("#stage"), diagnostics = [];
      p.begin();
      const mod = await p.span("module.import", () => import("/woodland/presentation_wasm.mjs"));
      let runtime, dispatch;
      const loading = mod.loadPresentation(new URL("/proof/", location.href), undefined, {compiledAssets:compiled}).then(rt => {
        runtime = rt;
        const ready=p.barrier("runtime.ready",p.rows.filter(r=>r.end_ms!==undefined &&
          ["module.import","fetch","body","digest","compile","parse","instantiate"].includes(r.name)).map(r=>r.id));
        return {...rt, createPlan(value) {
          const dep=value.event ? dispatch : ready;
          const plan = p.sync("plan", () => rt.createPlan(value), value.event?.event_id || "idle",
            dep===undefined?[]:[dep]);
          let first = true;
          return {...plan, sample(scene, beat) {
            if (value.event && beat > 0 && first) {
              first = false; const dep=p.latest("plan");
              return p.sync("first-action", () => plan.sample(scene, beat), value.event.event_id, dep===undefined?[]:[dep]);
            }
            return plan.sample(scene, beat);
          }};
        }};
      });
      loading.compiledAssets = compiled;
      const scene = mod.createPresentationScene(stage, item.actors, item.sceneId, loading, d => diagnostics.push(d));
      await scene.start();
      if (!stage.querySelector(".woodland-layer") || diagnostics.some(d => d.type === "fallback")) throw Error("Invalid first scene");
      const ready = p.elapsed(), readyId=p.barrier("scene.ready");
      let pose = null, feedback = 0, feedbackMs = null, complete = null;
      if (input.event) {
        p.phase("action"); dispatch=p.barrier("action.dispatch",[readyId]); const start = p.elapsed();
        const actor = () => [...stage.querySelectorAll(".woodland-layer")].find(l => l.dataset.layer === input.event.actor_instance_id);
        const initial = actor()?.dataset.clip;
        if (!initial) throw Error("Missing actor");
        const observer = new MutationObserver(() => {
          if (pose === null && actor()?.dataset.clip && actor().dataset.clip !== initial) {
            pose = p.elapsed()-start; p.barrier("action.pose");
          }
        });
        observer.observe(stage, {subtree:true, attributes:true, attributeFilter:["data-clip"], childList:true});
        await scene.play(input.event, () => {feedback++; feedbackMs=p.elapsed()-start; p.barrier("action.impact");}, new AbortController().signal, false);
        complete = p.elapsed()-start; observer.disconnect(); p.barrier("action.complete");
        if (pose === null || feedback !== 1) throw Error("Invalid action");
      }
      scene.dispose(); runtime?.dispose();
      return {ready_ms:ready, pose_ms:pose, feedback_ms:feedbackMs, complete_ms:complete,
        rows:p.rows, network:p.network(), injected:p.injected, diagnostics};
    }, {item, input, compiled:flags.includes("--compiled-assets")});
    assert.deepEqual(errors, []); assert.deepEqual(result.diagnostics.filter(d => d.type === "fallback"), []);
    if (fault) assert.ok(result.injected, `Missing fault ${fault}`);
    return {name, instrument, fault, ...result};
  } finally { await page.close(); }
}

try {
  const records = [];
  for (const name of ["branoc", "zhaivra", "woodland-rest"]) {
    for (let i=0; i<(flags.includes("--quick")?1:5); i++) for (const instrument of i%2 ? [true,false] : [false,true])
      records.push(await capture(name, instrument));
  }
  if (flags.includes("--faults")) for (const fault of ["fetch", "digest", "compile", "decode", "plan", "paint", "first-action"])
    records.push(await capture("branoc", true, fault));
  await writeFile(output, JSON.stringify({schema:1, compiled:flags.includes("--compiled-assets"), browser:browser.version(), records}, null, 2)+"\n", {flag:"wx"});
  console.log("DD_R3|BROWSER_TRACE|PASS");
} finally { await browser.close(); await new Promise(resolve => server.close(resolve)); }
