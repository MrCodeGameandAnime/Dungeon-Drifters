// Sample evaluator-visible clips separately from its conservative dependency union.
import {createServer} from "node:http";
import {readFile, writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg, proofArg, outArg]=process.argv.slice(2);
if (!siteArg || !proofArg || !outArg) throw Error("Usage: r2_usage <site> <proof> <new-output>");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const site=path.resolve(siteArg), proof=path.resolve(proofArg);
const reference=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const inputs=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const cases=[];
for (const item of reference.cases) {
  const src=inputs.inputs.find(x=>x.name===item.name);
  const request={scene:item.sceneId,actors:src.combatants??item.actors,...(src.event?{event:src.event}:{})};
  const boundaries=item.samples.map(s=>s.time);
  cases.push({name:item.name,request,boundaries});
  if (src.batch?.events?.length>1)
    cases.push({name:item.name+"-batch",request:{scene:item.sceneId,actors:request.actors,events:src.batch.events},boundaries});
}
const mime={".mjs":"text/javascript",".json":"application/json",".wasm":"application/wasm"};
const server=createServer(async(req,res)=>{
  try {
    const name=new URL(req.url,"http://localhost").pathname;
    if (name==="/") {res.writeHead(200,{"Content-Type":"text/html"});res.end("<!doctype html>");return;}
    const base=name.startsWith("/proof/")?proof:site;
    const relative=name.startsWith("/proof/")?name.slice(7):name.slice(1);
    const file=name==="/woodland/presentation_wasm.mjs"?path.join(root,"web/play/woodland/presentation_wasm.mjs"):path.resolve(base,relative);
    if (file!==path.join(root,"web/play/woodland/presentation_wasm.mjs") && path.relative(base,file).startsWith("..")) throw Error("path");
    const bytes=await readFile(file);
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream"});res.end(bytes);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
try {
  const page=await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const result=await page.evaluate(async cases=>{
    const {loadPresentation}=await import("/woodland/presentation_wasm.mjs");
    const runtime=await loadPresentation(new URL("/proof/",location.href));
    const reports=[];
    for (const {name,request,boundaries} of cases) {
      const plan=runtime.createPlan(request), dependencies=plan.requiredClips(), allowed=new Set(dependencies);
      const times=new Set([0,plan.duration]);
      for (let t=0;t<=plan.duration;t+=7) times.add(t);
      for (const t of boundaries) for (const d of [-1,0,1]) if (t+d>=0 && t+d<=plan.duration) times.add(t+d);
      const visible={}; let peak=0;
      for (const t of [...times].sort((a,b)=>a-b)) {
        const pictures=plan.sample(t,t), clips=new Set(pictures.map(p=>p.clip));
        peak=Math.max(peak,clips.size);
        for (const clip of clips) {
          if (!allowed.has(clip)) throw Error(`${name}: missing dependency ${clip}`);
          const use=visible[clip]??={first_ms:t,last_ms:t,samples:0};
          use.last_ms=t; use.samples++;
        }
      }
      reports.push({name,duration_ms:plan.duration,sample_count:times.size,dependencies,
        visible,peak_simultaneous_clips:peak});
      plan.dispose();
    }
    runtime.dispose(); return reports;
  },cases);
  await writeFile(outArg,JSON.stringify({schema:1,browser:browser.version(),step_ms:7,
    note:"First/last observed at sampled times, not exact continuous boundaries.",cases:result},null,2)+"\n",{flag:"wx"});
  console.log("DD_R2|USAGE|PASS");
} finally {await browser.close(); await new Promise(resolve=>server.close(resolve));}
