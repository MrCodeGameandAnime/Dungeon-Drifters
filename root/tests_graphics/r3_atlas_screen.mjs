// Compare R2 atlas and grouped pages with the same full-barrier painter.
import {createServer} from "node:http";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [controlArg,groupArg,outArg]=process.argv.slice(2);
if (!controlArg || !groupArg || !outArg) throw Error("Usage: r3_atlas_screen <atlas-site> <group-site> <new-output>");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const control=path.resolve(controlArg), group=path.resolve(groupArg);
const reference=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const inputs=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const mime={".mjs":"text/javascript",".json":"application/json",".wasm":"application/wasm",".png":"image/png",".css":"text/css"};
let requests=[];
const server=createServer(async(req,res)=>{
  try {
    const name=decodeURIComponent(new URL(req.url,"http://localhost").pathname);
    if (name==="/") {
      res.writeHead(200,{"Content-Type":"text/html","Cache-Control":"no-store"});
      res.end('<!doctype html><link rel="stylesheet" href="/woodland/woodland.css"><style>body{margin:0}#stage{width:100vw;height:100vh}</style><div id="stage" class="woodland-viewport"></div>');
      return;
    }
    const prefix=name.startsWith("/control/")?"/control/":name.startsWith("/group/")?"/group/":"/";
    const base=prefix==="/control/"?control:group, file=path.resolve(base,name.slice(prefix.length));
    if (path.relative(base,file).startsWith("..")) throw Error("Invalid path");
    const bytes=await readFile(file); requests.push({name,bytes:bytes.length});
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream","Cache-Control":"no-store"});
    res.end(bytes);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
const rows=[];
try {
  for (let pair=0;pair<5;pair++) for (const name of ["branoc","zhaivra","woodland-rest"]) {
    const item=reference.cases.find(x=>x.name===name), input=inputs.inputs.find(x=>x.name===name);
    const request={scene:item.sceneId,actors:input.combatants??item.actors,...(input.event?{event:input.event}:{})};
    for (const arm of pair%2?["group","control"]:["control","group"]) {
      const context=await browser.newContext({viewport:{width:1280,height:720},deviceScaleFactor:1});
      const page=await context.newPage(), errors=[]; page.on("pageerror",e=>errors.push(String(e)));
      const offset=requests.length;
      try {
        await page.goto(`http://127.0.0.1:${server.address().port}/`);
        const sample=await page.evaluate(async({request,arm})=>{
          const now=()=>performance.now(), frame=()=>new Promise(r=>requestAnimationFrame(r));
          const start=now(), mod=await import("/woodland/presentation_wasm.mjs");
          const rt=await mod.loadPresentation(new URL(`/${arm}/presentation-proof/`,location.href),undefined,{compiledAssets:true});
          if (!rt.compiledAssets) throw Error("Compiled atlas not loaded");
          const painter=mod.createPacketPainter(document.querySelector("#stage"),rt);
          const base=rt.createPlan({...request,event:undefined});
          await painter.prepare(base.requiredClips()); painter.paint(base.sample(0,0)); await frame();
          const scene=now()-start; let pose=null, actionReady=null, plan;
          if (request.event) {
            const actor=request.event.actor_instance_id, initial=base.sample(0,0).find(p=>p.id===actor)?.clip;
            const input=now(); plan=rt.createPlan(request); await painter.prepare(plan.requiredClips());
            actionReady=now()-input; const playback=now();
            while (now()-playback<=plan.duration+1000) {
              await frame(); const t=Math.min(plan.duration,Math.floor(now()-playback)), pictures=plan.sample(t,t);
              painter.paint(pictures);
              if (pictures.find(p=>p.id===actor)?.clip!==initial) {pose=now()-input;break;}
            }
            if (pose===null) throw Error("Missing action pose");
          }
          plan?.dispose();base.dispose();painter.dispose();rt.dispose();
          return {scene,actionReady,pose};
        },{request,arm});
        const images=requests.slice(offset).filter(r=>r.name.includes("/compiled-assets/images/"));
        if (errors.length || !images.length || !(sample.scene>0)) throw Error("Invalid atlas run: "+errors.join());
        rows.push({name,arm,pair,...sample,imageRequests:images.length,encodedBytes:images.reduce((n,r)=>n+r.bytes,0)});
      } finally {await context.close();}
    }
  }
  await writeFile(outArg,JSON.stringify({schema:1,browser:browser.version(),rows},null,2)+"\n",{flag:"wx"});
  console.log(`DD_R3|ATLAS_BROWSER|PASS|${rows.length}`);
} finally {await browser.close();await new Promise(resolve=>server.close(resolve));}
