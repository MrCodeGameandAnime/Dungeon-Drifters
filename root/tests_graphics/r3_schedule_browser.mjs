// Live, isolated browser scheduling screen. The default client is not switched.
import {createServer} from "node:http";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg,outArg,mode="--quick"]=process.argv.slice(2);
if (!siteArg || !outArg || !["--quick","--full"].includes(mode)) throw Error("Usage: r3_schedule_browser <site> <new-output> [--quick|--full]");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),".."),site=path.resolve(siteArg);
const inputs=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const reference=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const mime={".mjs":"text/javascript",".json":"application/json",".wasm":"application/wasm",".png":"image/png",".css":"text/css"};
const server=createServer(async(req,res)=>{
  try {
    const name=decodeURIComponent(new URL(req.url,"http://localhost").pathname);
    if (name==="/") {
      res.writeHead(200,{"Content-Type":"text/html","Cache-Control":"no-store"});
      res.end('<!doctype html><link rel="stylesheet" href="/woodland/woodland.css"><style>body{margin:0;background:#000}#stage{width:100vw;height:100vh}</style><div id="stage" class="woodland-viewport"></div>');return;
    }
    let base=site,relative=name.slice(1);
    if (name==="/schedule-host.mjs") {base=path.join(root,"tests_graphics/fixtures");relative="r3_schedule_host.mjs";}
    if (["/woodland/presentation_wasm.mjs","/woodland/deadline_schedule.mjs"].includes(name)) {
      base=path.join(root,"web/play");relative=name.slice(1);
    }
    const file=path.resolve(base,relative);
    if (path.relative(base,file).startsWith("..")) throw Error("path");
    const bytes=await readFile(file);
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream","Cache-Control":"no-store"});res.end(bytes);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
const rows=[];
try {
  const cases=mode==="--quick" ? ["branoc","woodland-rest"] : ["branoc","zhaivra","woodland-rest"];
  const conditions=mode==="--quick" ? [{dwell:0,speed:4,wrong:true}] :
    [{dwell:0,speed:1,wrong:false},{dwell:500,speed:1,wrong:true},{dwell:0,speed:4,wrong:true}];
  for (let pair=0;pair<(mode==="--quick"?1:3);pair++) for (const name of cases) {
    const item=reference.cases.find(x=>x.name===name),input=inputs.inputs.find(x=>x.name===name);
    const request={scene:item.sceneId,actors:input.combatants??item.actors,...(input.event?{event:input.event}:{})};
    for (const condition of (input.event?conditions:[conditions[0]])) {
      const policies=["full","visible","deadline","predict"];
      if (pair%2) policies.reverse();
      for (const policy of policies) {
        const context=await browser.newContext({viewport:{width:1280,height:720},deviceScaleFactor:1});
        const page=await context.newPage();
        try {
          await page.goto(`http://127.0.0.1:${server.address().port}/`);
          const result=await page.evaluate(async args=>(await import("/schedule-host.mjs")).runSchedule(args),
            {request,policy,...condition});
          if (!(result.firstScene>0) || (input.event && (!(result.pose>0) || !(result.impact>0) ||
              result.complete<result.impact || result.nextReady<result.complete))) throw Error("Incomplete playback");
          rows.push({name,pair,condition,policy,result});
        } finally {await context.close();}
      }
    }
  }
  await writeFile(outArg,JSON.stringify({schema:1,browser:browser.version(),mode,rows},null,2)+"\n",{flag:"wx"});
  console.log(`DD_R3|BROWSER_SCHEDULE|PASS|${rows.length}`);
} finally {await browser.close();await new Promise(resolve=>server.close(resolve));}
