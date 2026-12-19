// Compare the packaged Wasm evaluator with the native evaluator at authored boundaries.
import {createServer} from "node:http";
import {readFile} from "node:fs/promises";
import {spawnSync} from "node:child_process";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg, checkerArg, bundleArg] = process.argv.slice(2);
if (!siteArg || !checkerArg || !bundleArg) throw Error("Usage: r3_demand_wasm <site> <native-checker> <bundle>");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const site=path.resolve(siteArg), checker=path.resolve(checkerArg), bundle=path.resolve(bundleArg);
const reference=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const inputs=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const mime={".mjs":"text/javascript",".json":"application/json",".wasm":"application/wasm",".png":"image/png"};
const server=createServer(async(req,res)=>{
  try {
    const name=decodeURIComponent(new URL(req.url,"http://localhost").pathname);
    if (name==="/") {res.writeHead(200,{"Content-Type":"text/html"});res.end("<!doctype html>");return;}
    const file=path.resolve(site,"."+name);
    if (path.relative(site,file).startsWith("..")) throw Error("path");
    const bytes=await readFile(file);
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream"});res.end(bytes);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
function native(request,t) {
  const result=spawnSync(checker,["--sample",bundle,String(t),String(t)],{input:JSON.stringify(request),encoding:"utf8",maxBuffer:4<<20});
  if (result.status!==0) throw Error(result.stderr || "Native sample failed");
  return JSON.parse(result.stdout);
}
function compare(a,b) {
  if (a.length!==b.length) throw Error("Picture count mismatch");
  for (let i=0;i<a.length;i++) for (const key of ["id","clip","frame","order","x","y","width","height","opacity"]) {
    const x=a[i][key], y=b[i][key];
    if (typeof x==="number" ? Math.abs(x-y)>0.000001 : x!==y) throw Error(`Picture mismatch ${key}: ${x} / ${y}`);
  }
}
try {
  const page=await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const demand=await page.evaluate(async()=>{
    const base=new URL("/presentation-proof/",location.href);
    const manifest=await (await fetch(new URL("manifest.json",base))).json();
    const bytes=await (await fetch(new URL("compiled-assets/demand.v1.json",base))).arrayBuffer();
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),n=>n.toString(16).padStart(2,"0")).join("");
    if (hash!==manifest.demand_v1_sha256) throw Error("Demand digest mismatch");
    window.runtime=await (await import("/woodland/presentation_wasm.mjs")).loadPresentation(base,undefined,{compiledAssets:true});
    return JSON.parse(new TextDecoder().decode(bytes));
  });
  if (demand.schema!==1 || demand.coverage!=="conservative-evaluator-owned") throw Error("Invalid demand schema");
  let samples=0;
  for (const name of ["branoc","zhaivra","woodland-rest"]) {
    const item=reference.cases.find(c=>c.name===name), input=inputs.inputs.find(c=>c.name===name);
    for (const hit of input.event ? [true,false] : [null]) {
      const request={scene:item.sceneId,actors:input.combatants??item.actors,...(input.event?{event:{...input.event,hit}}:{})};
      const info=await page.evaluate(request=>{
        window.plan=window.runtime.createPlan(request);
        return {duration:window.plan.duration,required:window.plan.requiredClips()};
      },request);
      if (info.required.some(key=>!demand.clips[key])) throw Error("Missing required clip");
      const times=new Set([0,1,info.duration,info.duration+1,0xffffffff]);
      for (const key of info.required) for (const end of demand.clips[key].ends_ms) {
        for (const t of [end-1,end,end+1]) if (t>=0) times.add(t);
      }
      for (const t of [...times].sort((a,b)=>a-b)) {
        const pictures=await page.evaluate(t=>window.plan.sample(t,t),t);
        if (pictures.some(p=>!demand.clips[p.clip] || p.frame>=demand.clips[p.clip].frames.length)) throw Error("Missing frame");
        compare(native(request,t),pictures); samples++;
      }
      await page.evaluate(()=>window.plan.dispose());
    }
  }
  await page.evaluate(()=>window.runtime.dispose());
  console.log(`DD_R3|DEMAND_WASM|PASS|${samples}`);
} finally {await browser.close();await new Promise(resolve=>server.close(resolve));}
