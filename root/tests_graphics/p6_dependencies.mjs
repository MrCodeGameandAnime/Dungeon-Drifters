import assert from "node:assert/strict";
import {createServer} from "node:http";
import {spawnSync} from "node:child_process";
import {open, readFile, stat} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg, proofArg, checkArg] = process.argv.slice(2);
if (!siteArg || !proofArg || !checkArg) throw Error("Usage: p6_dependencies <site> <proof> <native-check>");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const site=path.resolve(siteArg), proof=path.resolve(proofArg), native=path.resolve(checkArg);
const reference=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const inputs=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const cases=[];
for (const c of reference.cases) {
  const src=inputs.inputs.find(x=>x.name===c.name);
  const request={scene:c.sceneId,actors:src.combatants??c.actors,...(src.event?{event:src.event}:{})};
  cases.push({name:c.name,request,boundaries:c.samples.map(s=>s.time)});
  if (src.batch?.events?.length>1) {
    const multi={scene:c.sceneId,actors:request.actors,events:src.batch.events};
    cases.push({name:c.name+"-batch",request:multi,boundaries:c.samples.map(s=>s.time)});
  }
  if (src.event?.target_instance_id) {
    const miss=structuredClone(src.event); miss.event_type="miss"; miss.target_instance_id=null; miss.damage=0;
    cases.push({name:c.name+"-absent-target",request:{...request,event:miss},boundaries:[0]});
  }
}
for (let count=2;count<=4;count++) {
  const src=inputs.inputs[0], actors=structuredClone(src.combatants), events=[];
  for (let i=2;i<=count;i++) {
    const enemy={...actors[1],instance_id:`battle-1:enemy:${i}`,ordinal:i,alive:i!==count||count!==4};
    actors.push(enemy);
  }
  for (let i=1;i<count;i++) {
    events.push({...src.event,event_id:`probe:${count}:${i}`,target_instance_id:`battle-1:enemy:${i}`});
  }
  events.push({...inputs.inputs[1].event,event_id:`probe:${count}:end`});
  cases.push({name:`varied-roster-${count}`,request:{scene:"woodland-road",actors,events},boundaries:[0,1,419,420]});
}
const expected=cases.map(({name,request})=>{
  const run=spawnSync(native,["--required",path.join(proof,"bundle.json")],{input:JSON.stringify(request),encoding:"utf8"});
  assert.equal(run.status,0,`${name}: ${run.stderr}`); return JSON.parse(run.stdout);
});
const mime={".mjs":"text/javascript",".json":"application/json",".wasm":"application/wasm"};
const server=createServer(async(req,res)=>{
  try {
    const name=new URL(req.url,"http://localhost").pathname;
    if (name==="/") {res.writeHead(200,{"Content-Type":"text/html"});res.end("<!doctype html>");return;}
    const base=name.startsWith("/proof/")?proof:site;
    const relative=name.startsWith("/proof/")?name.slice(7):name.slice(1);
    const file=name==="/woodland/presentation_wasm.mjs"?path.join(root,"web/play/woodland/presentation_wasm.mjs"):path.resolve(base,relative);
    if (file!==path.join(root,"web/play/woodland/presentation_wasm.mjs") && path.relative(base,file).startsWith("..")) throw Error("path");
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream"});res.end(await readFile(file));
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
try {
  const page=await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const result=await page.evaluate(async({cases,expected})=>{
    const {loadPresentation}=await import("/woodland/presentation_wasm.mjs");
    const rt=await loadPresentation(new URL("/proof/",location.href));
    let samples=0; const reports=[];
    const check=(ok,msg)=>{if (!ok) throw Error(msg);};
    for (let i=0;i<cases.length;i++) {
      const {name,request,boundaries}=cases[i], plan=rt.createPlan(request), clips=plan.requiredClips();
      check(JSON.stringify(clips)===JSON.stringify(expected[i]),`${name} native dependencies`);
      check(new Set(clips).size===clips.length,`${name} duplicate dependency`);
      const used=new Set(clips), times=new Set([0,plan.duration,0xffffffff]);
      for (const t of boundaries) for (const delta of [-1,0,1]) if (t+delta>=0) times.add(t+delta);
      for (let t=0;t<=plan.duration;t+=7) times.add(t);
      let first; const firstUse={}, timeline=[];
      const coverage=(available,pictures)=>{
        for (const p of pictures) check(available.has(p.clip),`${name} missing ${p.clip}`);
      };
      for (const t of [...times].sort((a,b)=>a-b)) {
        const pictures=plan.sample(t,t);
        timeline.push({time:t,clips:[...new Set(pictures.map(p=>p.clip))]});
        for (const p of pictures) {
          check(used.has(p.clip),`${name} missing ${p.clip}`); first??=p.clip;
          firstUse[p.clip]??=t; samples++;
        }
      }
      let rejectedMissing=false;
      try {coverage(new Set(clips.filter(c=>c!==first)),plan.sample(0,0));} catch {rejectedMissing=true;}
      check(first && rejectedMissing,`${name} missing-clip control`);
      plan.advance(0,true); check(JSON.stringify(plan.requiredClips())===JSON.stringify(clips),`${name} cursor mutation`);
      plan.cancel(); let rejected=false; try {plan.requiredClips();} catch {rejected=true;}
      check(rejected,`${name} cancelled`);plan.dispose();
      reports.push({name,clips,firstUse,timeline});
    }
    rt.dispose(); return {cases:reports,pictures:samples};
  },{cases,expected});
  const assets=JSON.parse(await readFile(path.join(proof,"assets.browser.json")));
  result.assets={};
  for (const key of new Set(result.cases.flatMap(c=>c.clips))) {
    const file=path.join(site,"assets/woodland",assets[key].path), handle=await open(file,"r");
    try {
      const header=Buffer.alloc(24); await handle.read(header,0,24,0);
      assert.equal(header.subarray(1,4).toString(),"PNG",key);
      result.assets[key]={encoded:(await stat(file)).size,decoded:header.readUInt32BE(16)*header.readUInt32BE(20)*4};
    } finally {await handle.close();}
  }
  for (const entry of result.cases) {
    const timeline=entry.timeline;
    entry.windowPeak={};
    for (const horizon of [0,100,250,500]) {
      let peak=0, right=0; const counts=new Map();
      for (let left=0;left<timeline.length;left++) {
        while (right<timeline.length && timeline[right].time<=timeline[left].time+horizon) {
          for (const key of timeline[right].clips) counts.set(key,(counts.get(key)??0)+1);
          right++;
        }
        peak=Math.max(peak,[...counts.keys()].reduce((n,key)=>n+result.assets[key].decoded,0));
        for (const key of timeline[left].clips) {
          const n=counts.get(key)-1; if (n) counts.set(key,n); else counts.delete(key);
        }
      }
      entry.windowPeak[horizon]=peak;
    }
    delete entry.timeline;
  }
  console.log("DD_PRESENTATION|DEPENDENCIES|PASS|"+JSON.stringify(result));
} finally {await browser.close(); await new Promise(resolve=>server.close(resolve));}
