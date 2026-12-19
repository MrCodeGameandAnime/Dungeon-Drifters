import assert from "node:assert/strict";
import {createServer} from "node:http";
import {spawnSync} from "node:child_process";
import {mkdir, readFile, writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [siteArg, proofArg, evidenceArg, mode, mutationArg, nativeArg] = process.argv.slice(2);
const requireBuiltModule=process.argv.includes("--require-built-module");
if (!siteArg || !proofArg || !evidenceArg) throw Error("Usage: node presentation_wasm_smoke.mjs <site> <proof> <evidence> [--performance]");
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const site=path.resolve(siteArg), proof=path.resolve(proofArg), evidence=path.resolve(evidenceArg);
const reference=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.json")));
const inputs=JSON.parse(await readFile(path.join(root,"presentation/tests/fixtures/browser-reference.inputs.json")));
const mime={".html":"text/html",".js":"text/javascript",".mjs":"text/javascript",".json":"application/json",
  ".css":"text/css",".png":"image/png",".wasm":"application/wasm",".zip":"application/zip",
  ".py":"text/plain",".webp":"image/webp",".m4a":"audio/mp4",".ttf":"font/ttf"};
const server=createServer(async(req,res)=>{
  try {
    let name=decodeURIComponent(new URL(req.url,"http://localhost").pathname).replace(/^\/+/,"");
    const packaged=name.startsWith("release/play/");
    if (packaged) name=name.slice("release/play/".length);
    if (name==="proof-test") {
      res.writeHead(200,{"Content-Type":"text/html"});
      res.end('<!doctype html><link rel="stylesheet" href="./woodland/woodland.css"><style>body{margin:0;background:#111}#stage{width:100vw;height:100vh}</style><div id="stage" class="woodland-viewport"></div>'); return;
    }
    let file;
    if (!packaged && name==="woodland/presentation_wasm.mjs") file=requireBuiltModule
      ? path.join(site,"woodland/presentation_wasm.mjs") : path.join(root,"web/play/woodland/presentation_wasm.mjs");
    else if (name==="proof/presentation_test_entry.mjs") file=path.join(root,"tests_graphics/presentation_test_entry.mjs");
    else if (name==="proof/presentation_benchmark.mjs") file=path.join(root,"tests_graphics/presentation_benchmark.mjs");
    else {
      const prefix=packaged ? "" : name.startsWith("proof/") ? "proof/" : name.startsWith("presentation-proof/") ? "presentation-proof/" :
        name.startsWith("mutation/") ? "mutation/" : "";
      const base=prefix==="mutation/" && mutationArg ? path.resolve(mutationArg) : prefix ? proof : site;
      const relative=prefix ? name.slice(prefix.length) : name || "index.html";
      file=path.resolve(base,relative);
      if (path.relative(base,file).startsWith("..") || path.isAbsolute(path.relative(base,file))) throw Error("Invalid path");
    }
    let bytes=await readFile(file);
    // The production import is changed only in the served test copy.
    if (name==="woodland/battle.mjs") {
      const text=bytes.toString(), before='import {createClientScene as createScene} from "./presentation_client.mjs";';
      assert.equal(text.split(before).length,2);
      bytes=Buffer.from(text.replace(before,'import {createScene} from "/proof/presentation_test_entry.mjs";'));
    }
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream"}); res.end(bytes);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const base=`http://127.0.0.1:${server.address().port}/`;
const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  args:["--performance","--p6-warm","--p6-soak"].includes(mode)?["--enable-precise-memory-info"]:[]});
await mkdir(evidence,{recursive:true});
try {
  if (mode==="--packaged") {
    const page=await browser.newPage();
    for (let i=0;i<2;i++) {
      if (i) await page.reload(); else await page.goto(base+"release/play/proof-test");
      const result=await page.evaluate(async()=>{
        const {loadPresentation,createPresentationScene}=await import("./woodland/presentation_wasm.mjs");
        const response=await fetch("./presentation-proof/present.wasm"), mime=response.headers.get("content-type");
        const rt=loadPresentation(), events=[];
        const scene=createPresentationScene(document.querySelector("#stage"),[{instance_id:"hero",content_id:"branoc",side:"drifter",anchor:[530,829]}],
          "woodland-road",rt,d=>events.push(d.type));
        await scene.start(); scene.dispose(); (await rt).dispose(); return {mime,events};
      });
      assert.deepEqual(result,{mime:"application/wasm",events:["ready"]});
    }
    console.log("DD_PRESENTATION|PACKAGED_RELATIVE_RELOAD|PASS"); await page.close();
  } else if (mode==="--mutations") {
    assert.ok(mutationArg && nativeArg,"Mutation qualification needs a native checker and generated packages");
    const boundary=JSON.parse(await readFile(path.join(mutationArg,"boundary.json"))).time;
    const request={scene:"woodland-rest",actors:[{instance_id:"explorer",content_id:"branoc",side:"drifter"}]};
    const page=await browser.newPage(); await page.goto(base+"proof-test");
    const wasm=await page.evaluate(async({request,boundary})=>{
      const {loadPresentation}=await import("/woodland/presentation_wasm.mjs"), result={};
      for (const name of ["baseline","pivot","timing"]) {
        const rt=await loadPresentation(new URL(`/mutation/${name}/`,location.href)), plan=rt.createPlan(request);
        result[name]=plan.sample(boundary,boundary); plan.dispose(); rt.dispose();
      }
      return result;
    },{request,boundary});
    for (const name of ["baseline","pivot","timing"]) {
      const run=spawnSync(path.resolve(nativeArg),["--sample",path.join(mutationArg,name,"bundle.json"),String(boundary),String(boundary)],
        {input:JSON.stringify(request),encoding:"utf8"});
      assert.equal(run.status,0,run.stderr);
      const actual=JSON.parse(run.stdout), expected=wasm[name]; assert.equal(actual.length,expected.length);
      for (let i=0;i<actual.length;i++) for (const [key,value] of Object.entries(actual[i])) {
        if (typeof value==="number") assert.ok(Math.abs(value-expected[i][key])<1e-8,`${name} ${i} ${key}`);
        else assert.equal(value,expected[i][key]);
      }
    }
    const actor=pack=>pack.find(p=>p.id==="explorer");
    assert.notEqual(actor(wasm.baseline).x,actor(wasm.pivot).x,"Pivot edit did not propagate");
    assert.notEqual(actor(wasm.baseline).frame,actor(wasm.timing).frame,"Timing edit did not propagate");
    console.log("DD_PRESENTATION|SHARED_EDIT|PASS|pivot,timing"); await page.close();
  } else if (mode==="--p6-warm" || mode==="--p6-soak") {
    const pairs=Number(mutationArg), seconds=Number(nativeArg);
    assert.ok(Number.isSafeInteger(pairs) && pairs>0 && Number.isSafeInteger(seconds) && seconds>0);
    const page=await browser.newPage({viewport:{width:1280,height:720}});
    await page.goto(base+"proof-test");
    const result=await page.evaluate(async({test,source,pairs,seconds})=>{
      const {runBenchmark}=await import("/proof/presentation_benchmark.mjs");
      return runBenchmark(test,source,{pairs,seconds});
    },{test:reference.cases[0],source:inputs.inputs[0],pairs,seconds});
    await writeFile(path.join(evidence,"performance.json"),JSON.stringify({...result,browser:browser.version()},null,2)+"\n");
    console.log("DD_PRESENTATION|P6_BROWSER_TIMED|COMPLETE|"+mode); await page.close();
  } else if (mode==="--performance" || mode==="--cold" || mode==="--cold-detail") {
    const cold=[];
    for (let i=0;i<5;i++) for (const target of i%2?["wasm","legacy"]:["legacy","wasm"]) {
      const context=await browser.newContext({viewport:{width:1280,height:720}});
      const page=await context.newPage();
      if (mode==="--cold-detail") await page.addInitScript(()=>{
        window.__timings=[];
        const wrap=(object,key,label)=>{
          const original=object[key]; object[key]=function(...args){
            const start=performance.now(), result=original.apply(this,args);
            if (result?.then) return result.finally(()=>window.__timings.push([label,start,performance.now()]));
            window.__timings.push([label,start,performance.now()]); return result;
          };
        };
        wrap(HTMLImageElement.prototype,"decode","decode"); wrap(WebAssembly,"compile","compile");
        wrap(crypto.subtle,"digest","digest");
      });
      await page.goto(base+"proof-test");
      cold.push(await page.evaluate(async(mode)=>{
        const start=performance.now();
        let scene,runtimePromise,moduleDone=0;
        const stage=document.querySelector("#stage"), actors=[{instance_id:"hero",content_id:"branoc",side:"drifter",anchor:[530,829]}];
        if (mode==="wasm") {
          const {loadPresentation,createPresentationScene}=await import("/woodland/presentation_wasm.mjs");
          runtimePromise=loadPresentation(new URL("/proof/",location.href)).then(runtime=>{
            moduleDone=performance.now(); return runtime;
          });
          scene=createPresentationScene(stage,actors,"woodland-road",runtimePromise);
        } else {
          const {createScene}=await import("/woodland/scene.mjs");
          scene=createScene(stage,actors,"woodland-road");
        }
        const loaded=performance.now();
        await scene.start(); const done=performance.now(); scene.dispose();
        (await runtimePromise)?.dispose();
        return {mode,moduleMs:(moduleDone||loaded)-start,sceneMs:done-(moduleDone||loaded),totalMs:done-start,
          ...(window.__timings?{timings:window.__timings.map(([name,a,b])=>[name,Math.round(a-start),Math.round(b-start)])}:{})};
      },target));
      await context.close();
    }
    if (mode!=="--performance") {
      await writeFile(path.join(evidence,"cold.json"),JSON.stringify({cold,browser:browser.version()},null,2)+"\n");
      console.log("DD_PRESENTATION|WASM_COLD|COMPLETE|"+JSON.stringify(cold));
    } else {
    const page=await browser.newPage({viewport:{width:1280,height:720}});
    await page.goto(base+"proof-test");
    const result=await page.evaluate(async ({test,source})=>{
      const {runBenchmark}=await import("/proof/presentation_benchmark.mjs");
      return runBenchmark(test,source);
    },{test:reference.cases[0],source:inputs.inputs[0]});
    await writeFile(path.join(evidence,"performance.json"),JSON.stringify({...result,cold,browser:browser.version()},null,2)+"\n");
    console.log("DD_PRESENTATION|WASM_PERFORMANCE|COMPLETE|"+JSON.stringify(result.summary));
    await page.close();
    }
  } else {
  const page=await browser.newPage({viewport:{width:1920,height:1080}});
  const errors=[]; page.on("pageerror",e=>errors.push(String(e)));
  await page.goto(base+"proof-test");
  const result=await page.evaluate(async({reference,inputs})=>{
    const {loadPresentation,createPacketPainter}=await import("/woodland/presentation_wasm.mjs");
    const started=performance.now(), runtime=await loadPresentation();
    const startup=performance.now()-started, stage=document.querySelector("#stage");
    let samples=0, maximum=0, cues=0, painter;
    const near=(a,b,where,tolerance=.05)=>{
      maximum=Math.max(maximum,Math.abs(a-b));
      if (Math.abs(a-b)>tolerance) throw Error(`${where}: ${a} != ${b}`);
    };
    for (const test of reference.cases) {
      const source=inputs.inputs.find(x=>x.name===test.name);
      const request={scene:test.sceneId,actors:source.combatants??test.actors,...(source.event?{event:source.event}:{})};
      const plan=runtime.createPlan(request);
      const uses=new Map(plan.clipUses().map(({clip,firstMs})=>[clip,firstMs]));
      if (JSON.stringify([...uses.keys()])!==JSON.stringify(plan.requiredClips())) throw Error(`${test.name}: clip union`);
      painter=createPacketPainter(stage,runtime);
      await painter.prepare([...new Set(test.samples.flatMap(s=>s.pictures.map(p=>p.clip)))]);
      for (const sample of test.samples) {
        const pictures=plan.sample(sample.time,sample.time);
        for (const p of pictures) if (!uses.has(p.clip) || uses.get(p.clip)>sample.time) throw Error(`${test.name}: late clip boundary`);
        if (pictures.length!==sample.pictures.length) throw Error(`${test.name}: count`);
        for (let i=0;i<pictures.length;i++) {
          const p=pictures[i], expected=sample.pictures[i], clip=runtime.bundle.clips[p.clip];
          if (p.id!==expected.id || p.clip!==expected.clip || p.order!==expected.order) throw Error(`${test.name}: identity ${i}`);
          const [w,h]=clip.cell, src=[p.frame%clip.columns*w,Math.floor(p.frame/clip.columns)*h,w,h];
          src.forEach((v,j)=>near(v,expected.src[j],`${test.name} ${sample.time} source ${j}`,0));
          [p.x,p.y,p.width,p.height].forEach((v,j)=>near(v,expected.rect[j],`${test.name} ${sample.time} rect ${j}`));
          near(p.opacity,expected.opacity,"opacity",1/255);
        }
        samples++;
      }
      const got=plan.advance(0xffffffff);
      if (JSON.stringify(got)!==JSON.stringify(test.cues.map(c=>({id:c.id,time:c.time})))) throw Error(`${test.name}: cues`);
      if (plan.advance(0xffffffff).length) throw Error("duplicate cue");
      cues+=got.length;
      const imageTime=test.name==="zhaivra"?730:test.name==="branoc"?1540:0;
      const pictures=plan.sample(imageTime,imageTime); painter.paint(pictures);
      const layers=[...stage.querySelectorAll(".woodland-layer")].sort((a,b)=>+a.style.zIndex-+b.style.zIndex);
      if (layers.length!==pictures.length) throw Error("paint count");
      for (let i=0;i<layers.length;i++) {
        const layer=layers[i], p=pictures[i], matrix=new DOMMatrixReadOnly(layer.style.transform);
        if (layer.dataset.layer!==p.id || layer.dataset.clip!==p.clip) throw Error("paint identity");
        near(matrix.e,p.x,"paint x"); near(matrix.f,p.y,"paint y");
      }
      painter.dispose(); plan.dispose();
    }
    const memory=runtime.memoryBytes(); runtime.dispose();
    return {samples,cues,maximum,startup,memory};
  },{reference,inputs});
  assert.deepEqual(errors,[]);
  assert.equal(result.samples,68); assert.equal(result.cues,3);
  console.log("DD_PRESENTATION|WASM_PARITY|PASS|"+JSON.stringify(result));

  // Scene-only captures share timestamps and dimensions with the SDL proof.
  for (const viewport of [{width:1920,height:1080},{width:1280,height:720}]) {
    await page.setViewportSize(viewport);
    for (const [name,time] of [["branoc",1540],["zhaivra",730],["woodland-rest",0]]) {
      await page.evaluate(async({reference,inputs,name,time})=>{
        const {loadPresentation,createPacketPainter}=await import("/woodland/presentation_wasm.mjs");
        const rt=await loadPresentation(new URL("/proof/",location.href));
        const c=reference.cases.find(x=>x.name===name), source=inputs.inputs.find(x=>x.name===name);
        const plan=rt.createPlan({scene:c.sceneId,actors:source.combatants??c.actors,
          ...(source.event?{event:source.event}:{})});
        const painter=createPacketPainter(document.querySelector("#stage"),rt), pictures=plan.sample(time,time);
        await painter.prepare([...new Set(pictures.map(x=>x.clip))]); painter.paint(pictures);
        window.__disposeProof=()=>{painter.dispose();plan.dispose();rt.dispose();};
      },{reference,inputs,name,time});
      await page.screenshot({path:path.join(evidence,`scene-${name}-${viewport.width}x${viewport.height}.png`)});
      await page.evaluate(()=>window.__disposeProof());
    }
  }

  // Capture actual painted packets at desktop and landscape touch sizes.
  for (const viewport of [{width:1920,height:1080},{width:1280,height:720},{width:844,height:390}]) {
    await page.setViewportSize(viewport);
    await page.evaluate(async({reference,inputs})=>{
      const {loadPresentation,createPacketPainter}=await import("/woodland/presentation_wasm.mjs");
      const rt=await loadPresentation(new URL("/proof/",location.href)), c=reference.cases[2];
      const source=inputs.inputs.find(x=>x.name===c.name), p=rt.createPlan({scene:c.sceneId,actors:source.combatants,event:source.event});
      const painter=createPacketPainter(document.querySelector("#stage"),rt), pictures=p.sample(730,730);
      await painter.prepare(pictures.map(x=>x.clip)); painter.paint(pictures);
      window.__disposeProof=()=>{painter.dispose();p.dispose();rt.dispose();};
    },{reference,inputs});
    await page.screenshot({path:path.join(evidence,`projectile-${viewport.width}x${viewport.height}.png`)});
    await page.evaluate(()=>window.__disposeProof());
  }

  // A corrupt or missing module must leave the original scene usable.
  const failure=await browser.newPage();
  await failure.route("**/proof/present.wasm",route=>route.fulfill({status:503,body:"unavailable"}));
  await failure.goto(base+"proof-test");
  const fallback=await failure.evaluate(async()=>{
    const {createPresentationScene,loadPresentation}=await import("/woodland/presentation_wasm.mjs");
    const events=[], rt=loadPresentation(new URL("/proof/",location.href));
    const scene=createPresentationScene(document.querySelector("#stage"),[{instance_id:"hero",content_id:"branoc",side:"drifter",anchor:[530,829]}],
      "woodland-road",rt,d=>events.push(d));
    await scene.start();
    const visible=!!document.querySelector('[data-clip="branoc-idle"]'); scene.dispose();
    return {events,visible,remaining:document.querySelectorAll(".woodland-world").length};
  });
  assert.equal(fallback.events[0].type,"fallback"); assert.ok(fallback.visible); assert.equal(fallback.remaining,0);
  await failure.close();

  const stale=await browser.newPage();
  await stale.route("**/proof/manifest.json",async route=>{
    const response=await route.fetch(), manifest=await response.json();
    manifest.files["bundle.json"]="0".repeat(64);
    await route.fulfill({response,json:manifest});
  });
  await stale.goto(base+"proof-test");
  const rejected=await stale.evaluate(async()=>{
    const {loadPresentation,createPresentationScene}=await import("/woodland/presentation_wasm.mjs");
    const events=[], rt=loadPresentation(new URL("/proof/",location.href));
    const scene=createPresentationScene(document.querySelector("#stage"),[{instance_id:"hero",content_id:"branoc",side:"drifter",anchor:[530,829]}],
      "woodland-road",rt,d=>events.push(d));
    await scene.start();
    const visible=!!document.querySelector('[data-clip="branoc-idle"]'); scene.dispose();
    return {events,visible};
  });
  assert.equal(rejected.events[0].type,"fallback"); assert.match(rejected.events[0].reason,/bundle.json/);
  assert.ok(rejected.visible); await stale.close();

  // Abort, late load, silent skip and repeated disposal must not leave a scene or cue.
  const lifecycle=await page.evaluate(async({reference,inputs})=>{
    const {loadPresentation,createPresentationScene}=await import("/woodland/presentation_wasm.mjs");
    const rt=await loadPresentation(new URL("/proof/",location.href)), stage=document.querySelector("#stage");
    const test=reference.cases[0], source=inputs.inputs[0];
    const actors=test.actors, diagnostics=[];
    let finish; const delayed=new Promise(resolve=>finish=resolve);
    const late=createPresentationScene(stage,actors,test.sceneId,delayed,d=>diagnostics.push(d));
    const pending=late.start(); late.dispose(); finish(rt); await pending;
    let feedback=0;
    for (let i=0;i<100;i++) {
      const scene=createPresentationScene(stage,actors,test.sceneId,rt,d=>diagnostics.push(d));
      await scene.start(); const controller=new AbortController();
      const playing=scene.play(source.event,()=>feedback++,controller.signal,false);
      controller.abort(); await playing; scene.dispose(); scene.dispose();
    }
    const plan=rt.createPlan({scene:test.sceneId,actors,event:source.event});
    plan.advance(plan.duration,true); const skipped=plan.advance(plan.duration).length;
    plan.dispose(); rt.dispose();
    return {feedback,skipped,remaining:stage.querySelectorAll(".woodland-world").length,
      fallback:diagnostics.filter(d=>d.type==="fallback").length};
  },{reference,inputs});
  assert.deepEqual(lifecycle,{feedback:0,skipped:0,remaining:0,fallback:0});
  console.log("DD_PRESENTATION|WASM_LIFECYCLE|PASS|100 cycles");

  const background=await browser.newPage(); await background.goto(base+"proof-test");
  await background.evaluate(async({test,source})=>{
    const {loadPresentation,createPresentationScene}=await import("/woodland/presentation_wasm.mjs");
    const rt=await loadPresentation(new URL("/proof/",location.href));
    const scene=createPresentationScene(document.querySelector("#stage"),test.actors,test.sceneId,rt);
    await scene.start();
    window.__background={cues:0,done:false};
    void scene.play(source.event,()=>window.__background.cues++,new AbortController().signal,false)
      .then(()=>{scene.dispose();rt.dispose();window.__background.done=true;});
  },{test:reference.cases[0],source:inputs.inputs[0]});
  const cdp=await background.context().newCDPSession(background);
  await cdp.send("Page.setWebLifecycleState",{state:"frozen"});
  await new Promise(resolve=>setTimeout(resolve,500));
  await cdp.send("Page.setWebLifecycleState",{state:"active"});
  await background.waitForFunction(()=>window.__background.done,null,{timeout:15000});
  assert.equal(await background.evaluate(()=>window.__background.cues),1);
  await cdp.detach(); await background.close();
  console.log("DD_PRESENTATION|WASM_BACKGROUND|PASS");

  const lateFailure=await page.evaluate(async({test,source})=>{
    const {loadPresentation,createPresentationScene}=await import("/woodland/presentation_wasm.mjs");
    const rt=await loadPresentation(new URL("/proof/",location.href)), order=[];
    const faulty={...rt,createPlan(input){
      const plan=rt.createPlan(input);
      return {...plan,sample(scene,beat){if(input.event && beat>0) throw Error("injected sample failure");
        return plan.sample(scene,beat);}};
    }};
    const scene=createPresentationScene(document.querySelector("#stage"),test.actors,test.sceneId,faulty,
      d=>order.push(d.type));
    await scene.start(); await scene.play(source.event,()=>order.push("feedback"),new AbortController().signal,false);
    const visible=!!document.querySelector('[data-clip="branoc-idle"]');
    scene.dispose(); rt.dispose(); return {order,visible};
  },{test:reference.cases[0],source:inputs.inputs[0]});
  assert.deepEqual(lateFailure.order,["ready","feedback","fallback"]);
  assert.ok(lateFailure.visible,"Fallback failed after the beat");
  console.log("DD_PRESENTATION|WASM_LATE_FALLBACK|PASS");

  for (const [id,move,reduced] of [["branoc","Crestgrave Reaping",false],["zhaivra","Mournpoint Verdict",true]]) {
    const game=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:reduced?"reduce":"no-preference"});
    await game.addInitScript(()=>{window.__submitted=[];});
    await game.route("**/python/dd_bridge.py",async route=>{
      const response=await route.fetch(); await route.fulfill({response,body:(await response.text())+
        "\nimport random as _proof_random\n_proof_random.seed(431)\n"});
    });
    await game.route("**/js/pyd4_runtime.js",async route=>{
      const response=await route.fetch(); const hook=`\n;(() => {const factory=window.DDPythonRuntimeFactory;
        window.DDPythonRuntimeFactory=()=>{const runtime=factory(),submit=runtime.submitBattleIntent;
        runtime.submitBattleIntent=async intent=>{const result=await submit(intent);window.__submitted.push({intent,accepted:result.accepted,batch:result.result_batch});return result;};return runtime;};})();`;
      await route.fulfill({response,body:(await response.text())+hook});
    });
    await game.goto(base+"?graphics=approach",{waitUntil:"domcontentloaded"});
    await game.waitForFunction(()=>window.__DD_BROWSER_READY__,null,{timeout:180000});
    await game.getByRole("button",{name:"Start",exact:true}).click();
    await game.locator(`#drifter-options [data-drifter-id="${id}"]`).click();
    await game.getByRole("button",{name:"Enter Battle",exact:true}).click();
    const battle=game.locator("#woodland-battle"), controls=game.locator(".woodland-controls");
    await game.locator('#woodland-battle[data-stage="commands"]').waitFor({timeout:60000});
    for (let turn=0;turn<20 && !(await battle.isHidden());turn++) {
      await controls.getByRole("button",{name:"Attack",exact:true}).click();
      await controls.locator("button[data-actor]:not(:disabled)").first().click();
      await controls.getByRole("button",{name:move,exact:true}).click();
      await game.waitForFunction(()=>{const el=document.querySelector("#woodland-battle");return el.hidden||el.dataset.stage==="commands";},null,{timeout:60000});
    }
    assert.ok(await battle.isHidden(),`${id} battle did not end`);
    const live=await game.evaluate(()=>({commands:window.__submitted,diagnostics:window.__presentationDiagnostics}));
    assert.ok(live.commands.length && live.commands.every(c=>c.accepted));
    assert.ok(live.diagnostics.some(d=>d.type==="ready" && d.scene==="woodland-road"));
    assert.equal(live.diagnostics.filter(d=>d.type==="fallback").length,0,JSON.stringify(live.diagnostics));
    const events=live.commands.flatMap(c=>c.batch.events).map(e=>[e.event_type,e.actor_instance_id,e.target_instance_id,e.action_content_id,e.damage,e.hit]);
    const expected=inputs.live_evidence.find(x=>x.id===id).commands.flatMap(c=>c.batch.events)
      .map(e=>[e.event_type,e.actor_instance_id,e.target_instance_id,e.action_content_id,e.damage,e.hit]);
    assert.deepEqual(events,expected,`${id} authoritative outcomes differ`);
    console.log(`DD_PRESENTATION|WASM_LIVE|PASS|${id}|${live.commands.length} submissions`);
    await game.close();
  }
  await writeFile(path.join(evidence,"parity.json"),JSON.stringify({...result,browser:browser.version()},null,2)+"\n");
  await page.close();
  }
} finally {
  await browser.close(); await new Promise(resolve=>server.close(resolve));
}
