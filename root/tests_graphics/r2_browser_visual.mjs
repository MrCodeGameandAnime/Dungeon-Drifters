// Compare actual browser-painted frames with the canonical proof, not just PNG bytes.
import {createServer} from "node:http";
import {readFile, writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg, proofArg, outArg]=process.argv.slice(2);
if (!siteArg || !proofArg || !outArg) throw Error("Usage: r2_browser_visual <site> <proof> <new-output>");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const site=path.resolve(siteArg), proof=path.resolve(proofArg);
const reference=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const inputs=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const mime={".mjs":"text/javascript",".json":"application/json",".wasm":"application/wasm",".png":"image/png",".css":"text/css"};
const server=createServer(async(req,res)=>{
  try {
    const name=decodeURIComponent(new URL(req.url,"http://localhost").pathname);
    if (name==="/") {
      res.writeHead(200,{"Content-Type":"text/html"});
      res.end('<!doctype html><link rel="stylesheet" href="/woodland/woodland.css"><style>body{margin:0;background:#000}#stage{width:100vw;height:100vh}</style><div id="stage" class="woodland-viewport"></div>');
      return;
    }
    const base=name.startsWith("/proof/")?proof:site, relative=name.startsWith("/proof/")?name.slice(7):name.slice(1);
    const file=path.resolve(base,relative);
    if (path.relative(base,file).startsWith("..")) throw Error("path");
    const bytes=await readFile(file);
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream"});res.end(bytes);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
const results=[];
try {
  for (const [width,height] of [[1280,720],[1920,1080]]) {
    const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1});
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate(async()=>{
      const mod=await import("/woodland/presentation_wasm.mjs");
      const base=new URL("/proof/",location.href);
      window.__r2={mod,control:await mod.loadPresentation(base),candidate:await mod.loadPresentation(base,undefined,{compiledAssets:true})};
    });
    for (const name of ["branoc","zhaivra","woodland-rest"]) {
      const item=reference.cases.find(x=>x.name===name), src=inputs.inputs.find(x=>x.name===name);
      const request={scene:item.sceneId,actors:src.combatants??item.actors,...(src.event?{event:src.event}:{})};
      const captures={};
      for (const arm of ["control","candidate"]) {
        await page.evaluate(async({request,arm})=>{
          const r=window.__r2, rt=r[arm];
          r.plan=rt.createPlan(request);r.painter=r.mod.createPacketPainter(document.querySelector("#stage"),rt);
          await r.painter.prepare(r.plan.requiredClips());
        },{request,arm});
        captures[arm]=[];
        for (const time of [0,400,800]) {
          await page.evaluate(async time=>{
            const r=window.__r2;r.painter.paint(r.plan.sample(time,time));
            await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
          },time);
          captures[arm].push((await page.screenshot()).toString("base64"));
        }
        await page.evaluate(()=>{const r=window.__r2;r.painter.dispose();r.plan.dispose();});
      }
      for (let i=0;i<3;i++) {
        const metrics=await page.evaluate(async({a,b})=>{
          async function pixels(encoded) {
            const image=await createImageBitmap(await (await fetch("data:image/png;base64,"+encoded)).blob());
            const canvas=Object.assign(document.createElement("canvas"),{width:image.width,height:image.height});
            const ctx=canvas.getContext("2d");ctx.drawImage(image,0,0);image.close();
            return ctx.getImageData(0,0,canvas.width,canvas.height);
          }
          const x=await pixels(a), y=await pixels(b), w=x.width, h=x.height;
          let sum=0,shift=0,over16=0,over64=0;
          for (let p=0;p<w*h;p++) {
            let max=0;
            for (let c=0;c<3;c++) {
              const d=Math.abs(x.data[p*4+c]-y.data[p*4+c]);sum+=d;max=Math.max(max,d);
              const q=(p%w+2)%w+Math.floor(p/w)*w;
              shift+=Math.abs(x.data[p*4+c]-y.data[q*4+c]);
            }
            if (max>16) over16++;
            if (max>64) over64++;
          }
          return {mae:sum/(w*h*3),shifted_mae:shift/(w*h*3),fraction_over_16:over16/(w*h),fraction_over_64:over64/(w*h)};
        },{a:captures.control[i],b:captures.candidate[i]});
        if (metrics.shifted_mae<=metrics.mae) throw Error("Visual negative control failed");
        results.push({name,width,height,time:[0,400,800][i],...metrics});
      }
    }
    await page.evaluate(()=>{window.__r2.control.dispose();window.__r2.candidate.dispose();});
    await page.close();
  }
  await writeFile(outArg,JSON.stringify({schema:1,browser:browser.version(),frames:results},null,2)+"\n",{flag:"wx"});
  console.log("DD_R2|BROWSER_VISUAL|PASS");
} finally {await browser.close();await new Promise(resolve=>server.close(resolve));}
