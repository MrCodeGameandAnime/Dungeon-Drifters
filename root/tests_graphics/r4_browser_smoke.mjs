import assert from "node:assert/strict";
import {createServer} from "node:http";
import {execFileSync} from "node:child_process";
import {readFile,writeFile} from "node:fs/promises";
import path from "node:path";
import {chromium} from "playwright";

const [siteArg,out,...flags]=process.argv.slice(2);
if (!siteArg || !out) throw Error("Usage: r4_browser_smoke <site> <output.json> [--quick] [--faults] [--packaged] [--no-trace] [--policies=...] [--pairs=5]");
const site=path.resolve(siteArg), quick=flags.includes("--quick"), trace=!flags.includes("--no-trace");
const baselineArg=flags.find(f=>f.startsWith("--baseline-site="))?.slice("--baseline-site=".length);
const baseline=baselineArg ? path.resolve(baselineArg) : null;
const catalog=JSON.parse(await readFile(path.resolve("web/play/woodland/catalog.json"),"utf8"));
const faultPath=catalog.clips[catalog.actors.branoc.approach].path;
const packaged=flags.includes("--packaged"), faults=flags.includes("--faults");
const policies=(flags.find(f=>f.startsWith("--policies="))?.split("=")[1]??"legacy,original,full,visible,deadline").split(",");
const pairs=Number(flags.find(f=>f.startsWith("--pairs="))?.split("=")[1]??1);
const starters=(flags.find(f=>f.startsWith("--starters="))?.split("=")[1]??"branoc,azhvielle,zhaivra,joruun").split(",");
const journeyPolicy=flags.find(f=>f.startsWith("--journey-policy="))?.split("=")[1]??"deadline";
assert.ok(pairs>=1 && pairs<=40 && policies.every(p=>["legacy","original","full","visible","deadline"].includes(p)));
assert.ok(["legacy","original","full","visible","deadline"].includes(journeyPolicy));
const mime={".html":"text/html",".js":"text/javascript",".mjs":"text/javascript",".json":"application/json",
  ".css":"text/css",".png":"image/png",".wasm":"application/wasm",".zip":"application/zip",
  ".py":"text/plain",".webp":"image/webp",".m4a":"audio/mp4",".ttf":"font/ttf"};
const server=createServer(async(req,res)=>{
  try {
    let name=decodeURIComponent(new URL(req.url,"http://localhost").pathname);
    let root=site;
    if (name.startsWith("/baseline/") && baseline) { root=baseline; name=name.slice("/baseline/".length); }
    else if (name.startsWith("/release/play/")) name=name.slice("/release/play/".length);
    else name=name.replace(/^\/+/,"");
    if (name==="r4-test") {
      res.writeHead(200,{"Content-Type":"text/html"});
      res.end('<!doctype html><link rel="stylesheet" href="./woodland/woodland.css"><div id="stage" class="woodland-viewport" style="width:100vw;height:100vh"></div>');
      return;
    }
    const file=path.resolve(root,name||"index.html"), relative=path.relative(root,file);
    if (relative.startsWith("..") || path.isAbsolute(relative)) throw Error("Invalid path");
    const data=await readFile(file);
    res.writeHead(200,{"Content-Type":mime[path.extname(file)]??"application/octet-stream","Cache-Control":"no-store"});res.end(data);
  } catch {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const base=`http://127.0.0.1:${server.address().port}/${packaged?"release/play/":""}`;
const launch=()=>chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  args:["--ignore-certificate-errors","--enable-precise-memory-info"]});
const browser=await launch();
const records=[], checks=[];

async function run(starter,arm,pair,fault="") {
  const policy=arm==="original-drift" ? "original" : arm;
  const historical=arm==="legacy" && !!baseline, assetRoot=historical ? baseline : site;
  const trial=flags.includes("--fresh-process") ? await launch() : browser;
  const page=await trial.newPage({viewport:{width:1280,height:720},reducedMotion:quick?"reduce":"no-preference"});
  const errors=[];page.on("pageerror",error=>errors.push(String(error)));
  let armed=false, injected=false;
  await page.route("**/python/dd_bridge.py",async route=>{
    const source=await readFile(path.join(assetRoot,"python/dd_bridge.py"),"utf8");
    await route.fulfill({contentType:"text/plain",body:source+"\nimport random as _r4_random\n_r4_random.seed(431)\n"});
  });
  await page.route("**/js/pyd4_runtime.js",async route=>{
    const source=await readFile(path.join(assetRoot,"js/pyd4_runtime.js"),"utf8");
    const hook=`\n;(()=>{const factory=window.DDPythonRuntimeFactory;
      window.DDPythonRuntimeFactory=()=>{const runtime=factory(),submit=runtime.submitBattleIntent;
      runtime.submitBattleIntent=async intent=>{const result=await submit(intent);
        (window.__r4Submitted??=[]).push({intent,accepted:result.accepted,batch:result.result_batch});return result;};return runtime;};})();`;
    await route.fulfill({contentType:"text/javascript",body:source+hook});
  });
  if (["late","corrupt"].includes(fault)) await page.route("**/assets/woodland/**",async route=>{
    if (!armed || injected || route.request().resourceType()!=="fetch" ||
        !decodeURIComponent(new URL(route.request().url()).pathname).endsWith("/"+faultPath))
      return route.continue();
    injected=true;
    if (fault==="corrupt") return route.fulfill({status:200,contentType:"image/png",body:Buffer.from([1,2,3])});
    // Deliberate diagnostic delay, not a gameplay or readiness wait.
    await new Promise(resolve=>setTimeout(resolve,400));await route.continue();
  });
  const url=new URL(historical ? base+"baseline/" : base);url.searchParams.set("graphics","approach");
  if (policy!=="legacy") url.searchParams.set("r4",policy);
  if (trace && !historical) url.searchParams.set("r4trace","1");
  try {
    await page.goto(url.href,{waitUntil:"domcontentloaded"});
    await page.waitForFunction(()=>window.__DD_BROWSER_READY__,null,{timeout:180000});
    await page.getByRole("button",{name:"Start",exact:true}).click();
    await page.locator(`#drifter-options [data-drifter-id="${starter}"]`).click();
    const enter=await page.evaluate(()=>performance.now());
    await page.getByRole("button",{name:"Enter Battle",exact:true}).click();
    const battle=page.locator('#woodland-battle[data-stage="commands"]'), controls=page.locator(".woodland-controls");
    await battle.waitFor({timeout:60000});
    const sceneReady=await page.evaluate(()=>performance.now());
    await controls.getByRole("button",{name:"Attack",exact:true}).click();
    await controls.locator("button[data-actor]:not(:disabled)").first().click();
    armed=true;
    const input=await page.evaluate(()=>performance.now());
    let blockEnd;
    if (fault==="block") {
      injected=true;
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>{
        const until=performance.now()+100;while(performance.now()<until){};requestAnimationFrame(resolve);
      })));
      blockEnd=await page.evaluate(()=>performance.now());
    }
    const move=starter==="branoc"?"Crestgrave Reaping":"Mournpoint Verdict";
    await controls.getByRole("button",{name:move,exact:true}).click();
    await page.waitForFunction(()=>window.__r4Submitted?.length>0,null,{timeout:60000});
    await page.waitForFunction(()=>{const b=document.querySelector("#woodland-battle");return b.hidden || b.dataset.stage==="commands";},null,{timeout:60000});
    const data=await page.evaluate(()=>({now:performance.now(),trace:window.__ddR4Trace?.snapshot(),submitted:window.__r4Submitted,
      effective:document.querySelector("#woodland-battle .woodland-viewport")?.dataset.r4Renderer??"legacy"}));
    assert.ok(data.submitted.length===1 && data.submitted[0].accepted,"Action must be accepted once");
    assert.equal(errors.length,0,errors.join("\n"));
    const events=data.trace?.events??[], fallbacks=events.filter(e=>e.type==="fallback");
    assert.equal(data.effective,fault==="corrupt"?"legacy":policy,
      `Requested renderer was not active: ${JSON.stringify(fallbacks.map(e=>e.reason))}`);
    if (trace && !historical) {
      assert.ok(!data.trace.dropped,"Trace overflow");
      assert.ok(events.some(e=>e.type==="scene-ready" && e.sceneId),"Scene did not become ready");
      assert.ok(events.some(e=>e.type==="dispatch"),"Scene did not receive the action");
      assert.ok(events.some(e=>e.type==="cue"),"No authored cue delivered");
      assert.equal(fallbacks.length,fault==="corrupt"?1:0,JSON.stringify(fallbacks));
    }
    if (fault) assert.ok(injected,`Fault ${fault} was not exercised`);
    const windowEvents=events.filter(e=>e.at>=input && e.at<=data.now);
    const frames=windowEvents.filter(e=>e.type==="raf"), gaps=frames.slice(1).map((e,i)=>e.time-frames[i].time);
    if (fault==="block" && trace) {
      assert.ok(Math.max(...gaps,0)>=80,"100 ms block was not detected");
      assert.ok(!windowEvents.some(e=>e.type==="resource-hold" && e.start<blockEnd && e.end>input),
        "Block must be detectable without a resource hold");
    }
    if (fault==="late" && trace) assert.ok(windowEvents.some(e=>e.type==="resource-hold" && e.end-e.start>=250),"Late image hold not detected");
    const eventTime=type=>windowEvents.find(e=>e.type===type)?.at-input;
    const ready=events.find(e=>e.type==="scene-ready" && e.at>=enter);
    const outcome=data.submitted[0].batch.events.map(e=>[e.event_type,e.actor_instance_id,e.target_instance_id,
      e.action_content_id,e.damage,e.hit]);
    const pose=events.find(e=>e.type==="first-pose")?.at, complete=events.find(e=>e.type==="complete")?.at;
    return {starter,policy,arm,effective:data.effective,pair,fault,packaged,trace:trace && !historical,accepted:1,input_at:input,ready_at:data.now,
      scene_ready_ms:historical ? sceneReady-enter : ready ? ready.at-enter : null,
      first_pose_ms:Number.isFinite(eventTime("first-pose"))?eventTime("first-pose"):null,
      cue_ms:Number.isFinite(eventTime("cue"))?eventTime("cue"):null,complete_ms:Number.isFinite(eventTime("complete"))?eventTime("complete"):null,
      next_ready_ms:data.now-input,max_gap_ms:Math.max(...gaps,0),gaps_over_34ms:gaps.filter(g=>g>34).length,
      holds:windowEvents.filter(e=>e.type==="resource-hold").map(e=>e.end-e.start),
      active_holds:windowEvents.filter(e=>e.type==="resource-hold" && e.start>=pose && e.end<=complete)
        .map(e=>e.end-e.start),
      peak_reserved_bytes:Math.max(0,...events.filter(e=>e.type==="dom-pose").map(e=>e.peak)),
      fallback:fallbacks.length,events:trace?events:undefined,outcome};
  } finally {await page.close();if (trial!==browser) await trial.close();}
}

const restFixtures=new Map();
async function restScreen(starter,arm,pair) {
  const policy=arm==="original-drift" ? "original" : arm;
  const historical=arm==="legacy" && !!baseline;
  if (!restFixtures.has(starter)) restFixtures.set(starter,JSON.parse(execFileSync(process.env.DD_TEST_PYTHON??"python",
    [path.resolve("tests_graphics/r4_rest_fixture.py"),starter],{encoding:"utf8"})));
  const fixture=restFixtures.get(starter);
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  await page.addInitScript(({key,value})=>localStorage.setItem(key,value),fixture);
  const url=new URL(historical ? base+"baseline/" : base);url.searchParams.set("graphics","approach");
  if (policy!=="legacy") url.searchParams.set("r4",policy);
  if (trace && !historical) url.searchParams.set("r4trace","1");
  try {
    await page.goto(url.href,{waitUntil:"domcontentloaded"});
    await page.waitForFunction(()=>window.__DD_BROWSER_READY__,null,{timeout:180000});
    await page.getByRole("button",{name:"Start",exact:true}).click();
    const start=await page.evaluate(()=>performance.now());
    await page.getByRole("button",{name:"Continue",exact:true}).click();
    await page.waitForFunction(()=>{
      const image=document.querySelector('.woodland-route-scene [data-scene="woodland-rest"] img');
      return image?.complete && image.naturalWidth>0;
    },null,{timeout:60000});
    const ready=await page.evaluate(()=>performance.now());
    await page.getByRole("button",{name:"Rest",exact:true}).click();
    await page.getByRole("button",{name:"Enter Battle",exact:true}).waitFor();
    return {starter,arm,policy,pair,trace,rest_ready_ms:ready-start,scene:"woodland-rest",recovered:true};
  } finally {await page.close();}
}

async function lifecycle() {
  const reference=JSON.parse(await readFile(path.resolve("presentation/tests/fixtures/browser-reference.json"),"utf8"));
  const inputs=JSON.parse(await readFile(path.resolve("presentation/tests/fixtures/browser-reference.inputs.json"),"utf8"));
  const c=reference.cases.find(x=>x.name==="branoc"), input=inputs.inputs.find(x=>x.name==="branoc");
  const actors=input.combatants??c.actors;
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  try {
    for (let reload=0;reload<2;reload++) {
      if (reload) await page.reload();else await page.goto(base+"r4-test");
      const result=await page.evaluate(async({actors,sceneId,event})=>{
        const {createDeliveryScene}=await import("./woodland/presentation_delivery.mjs");
        const stage=document.querySelector("#stage"), events=[];let count=0;
        const late=createDeliveryScene(stage,actors,sceneId,"deadline",e=>events.push(e));
        const pending=late.start();late.dispose();await pending;
        if (stage.querySelectorAll(".woodland-world").length) throw Error("Late mount survived disposal");
        const scene=createDeliveryScene(stage,actors,sceneId,"deadline",e=>events.push(e));
        await scene.start();
        const controller=new AbortController();let cue;
        const first=new Promise(resolve=>cue=resolve);
        const playing=scene.play(event,()=>{count++;cue();},controller.signal,false);
        await first;controller.abort();await playing;scene.clear();
        await scene.reconcile(actors);
        await scene.play(event,()=>count++,new AbortController().signal,true);
        scene.dispose();scene.dispose();
        return {count,remaining:stage.querySelectorAll(".woodland-world").length,
          fallbacks:events.filter(e=>e.type==="fallback").length};
      },{actors,sceneId:c.sceneId,event:input.event});
      assert.deepEqual(result,{count:2,remaining:0,fallbacks:0});
    }
    await page.evaluate(async({actors,sceneId,event})=>{
      const {createDeliveryScene}=await import("./woodland/presentation_delivery.mjs");
      const events=[], scene=createDeliveryScene(document.querySelector("#stage"),actors,sceneId,"deadline",e=>events.push(e));
      await scene.start();let cues=0;
      window.__r4Background={events,done:false};
      void scene.play(event,()=>cues++,new AbortController().signal,false).then(()=>{
        scene.dispose();Object.assign(window.__r4Background,{done:true,cues});
      });
    },{actors,sceneId:c.sceneId,event:input.event});
    await page.waitForFunction(()=>window.__r4Background.events.some(e=>e.type==="dispatch"));
    const cdp=await page.context().newCDPSession(page);
    await cdp.send("Page.setWebLifecycleState",{state:"frozen"});
    await new Promise(resolve=>setTimeout(resolve,300));
    await cdp.send("Page.setWebLifecycleState",{state:"active"});await cdp.detach();
    await page.waitForFunction(()=>window.__r4Background.done,null,{timeout:15000});
    const bg=await page.evaluate(()=>({cues:window.__r4Background.cues,
      fallbacks:window.__r4Background.events.filter(e=>e.type==="fallback").length}));
    assert.deepEqual(bg,{cues:1,fallbacks:0});
  } finally {await page.close();}
  console.log("DD_R4|BROWSER_LIFECYCLE|PASS|reload,cancel,skip,dispose,background");
}

async function journey(starter) {
  const page=await browser.newPage({viewport:{width:1280,height:720},reducedMotion:"reduce"});
  const errors=[];page.on("pageerror",error=>errors.push(String(error)));
  await page.route("**/python/dd_bridge.py",async route=>{
    const source=await readFile(path.join(site,"python/dd_bridge.py"),"utf8");
    await route.fulfill({contentType:"text/plain",body:source+"\nimport random as _r4_random\n_r4_random.seed(431)\n"});
  });
  const moves={branoc:"Crestgrave Reaping",azhvielle:"Scepter Sweep",zhaivra:"Mournpoint Verdict",joruun:"Bring the Horse to Water"};
  const expected=["surface_goblin_solo","surface_goblin_pair","surface_warrior_solo","surface_warrior_pair",
    "surface_shaman_solo","surface_shaman_pair","surface_elite_patrol","surface_goblin_lord"];
  const url=new URL(base);url.searchParams.set("graphics","approach");
  if (journeyPolicy!=="legacy") url.searchParams.set("r4",journeyPolicy);
  url.searchParams.set("r4trace","1");
  let actions=0;
  let spent=0;
  const fallbackDetails=[];
  async function develop() {
    await page.getByRole("button",{name:"Character",exact:true}).click();
    await page.locator("#character-options").getByRole("button",{name:"Skills",exact:true}).click();
    await page.locator("#skills-panel").waitFor();
    const tabs=page.locator("#prototype-skill-sections");
    if (await tabs.count()) await tabs.getByRole("button",{name:"Advancement",exact:true}).click();
    for (const suffix of ["a01","p01"]) {
      const purchase=page.locator(`#skill-advancement [data-skill-id="${starter}_${suffix}"] button`);
      if (await purchase.count() && await purchase.isEnabled()) {
        const tier=purchase.locator("xpath=ancestor::details");
        if (await tier.count() && !await tier.evaluate(el=>el.open)) await tier.locator("summary").click();
        const before=await page.locator("#growth-summary").textContent();
        await purchase.click();
        await page.waitForFunction(old=>document.querySelector("#growth-summary").textContent!==old,before);
        spent++;
      }
    }
    if (await tabs.count()) await tabs.getByRole("button",{name:"Attributes",exact:true}).click();
    for (let i=0;i<30;i++) {
      const growth=Number((await page.locator("#growth-summary").textContent()).match(/\d+/)?.[0]??0);
      if (!growth) break;
      const offense={branoc:"Strength",azhvielle:"Intelligence",zhaivra:"Dexterity",joruun:"Dexterity"}[starter];
      const stat=page.locator("#skill-stats .skill-stat").filter({hasText:spent%2?offense:"Constitution"})
        .getByRole("button",{name:"[+1]",exact:true});
      if (!await stat.count() || !await stat.isEnabled()) break;
      const before=await page.locator("#growth-summary").textContent();
      await stat.click();
      await page.waitForFunction(old=>document.querySelector("#growth-summary").textContent!==old,before);
      spent++;
    }
    await page.locator("#skills-options").getByRole("button",{name:"Back",exact:true}).click();
    await page.locator("#character-options").getByRole("button",{name:"Back",exact:true}).click();
  }
  try {
    await page.goto(url.href,{waitUntil:"domcontentloaded"});
    await page.waitForFunction(()=>window.__DD_BROWSER_READY__,null,{timeout:180000});
    await page.getByRole("button",{name:"Start",exact:true}).click();
    await page.locator(`#drifter-options [data-drifter-id="${starter}"]`).click();
    const controls=page.locator(".woodland-controls");
    for (const node of expected) {
      console.log(`DD_R4|JOURNEY_STEP|${starter}|${node}`);
      await page.getByRole("button",{name:"Enter Battle",exact:true}).waitFor();
      await develop();
      await page.getByRole("button",{name:"Enter Battle",exact:true}).click();
      await page.locator('#woodland-battle[data-stage="commands"]').waitFor({timeout:60000});
      const eligibility=await page.evaluate(()=>window.DDCombatOperations.getEligibility());
      assert.equal(eligibility.route_node_id,node);
      const decisions=[];
      for (let turn=0;turn<100;turn++) {
        if (await page.locator("#woodland-battle").isHidden()) break;
        const {state,target,offers}=await page.evaluate(async()=>{const e=await window.DDCombatOperations.getEligibility();
          const enemies=e.combatants.filter(a=>a.side==="enemy"&&a.alive).map(a=>({id:a.instance_id,
            hp:e.combatant_states.find(s=>s.instance_id===a.instance_id).health_current}));
          enemies.sort((a,b)=>a.hp-b.hp);
          const target=enemies[0]?.id;
          const offers=e.offers.filter(o=>o.enabled && o.intent.action==="move" && o.intent.target_instance_id===target);
          return {state:e.combatant_states.find(a=>a.instance_id===e.actor_instance_id),target,offers};});
        const heal=controls.getByRole("button",{name:"Heal",exact:true});
        if (state && state.health_current*2<state.health_maximum && await heal.isEnabled()) {
          decisions.push("heal:"+state.health_current);await heal.click();actions++;
        } else {
        await controls.getByRole("button",{name:"Attack",exact:true}).click();
        await controls.locator(`button[data-actor="${target}"]:not(:disabled)`).click();
        const score=o=>o.resource_type==="super"?240:o.intent.move_key==="Ironwake Dismemberment"?125:
          o.intent.move_key===moves[starter]?110:80;
        const best=offers.sort((a,b)=>score(b)-score(a))[0];
        if (best?.resource_type==="super") await controls.getByRole("button",{name:"Activate Super",exact:true}).click();
        const preferred=controls.getByRole("button",{name:best?.intent.move_key??moves[starter],exact:true});
        const choice=await preferred.count() && await preferred.isEnabled() ? preferred :
          controls.locator(".woodland-ability-grid button:not(:disabled)").first();
        decisions.push((await choice.textContent())+":"+state?.health_current);await choice.click();
        actions++;
        }
        await page.waitForFunction(()=>{const b=document.querySelector("#woodland-battle");return b.hidden||b.dataset.stage==="commands";},null,{timeout:60000});
      }
      assert.ok(await page.locator("#woodland-battle").isHidden(),`Battle did not finish: ${node}`);
      const buttons=await page.locator("button:visible").allTextContents();
      assert.ok(!buttons.some(label=>["Retry","Retry Encounter"].includes(label.trim())),
        `Defeat at ${node}: ${decisions.join(", ")}`);
      if (["surface_warrior_solo","surface_shaman_pair","surface_elite_patrol"].includes(node)) {
        await page.getByRole("button",{name:"Rest",exact:true}).click();
      }
      const failures=await page.evaluate(()=>window.__ddR4Trace.snapshot().events.filter(e=>e.type==="fallback"));
      for (const failure of failures) if (!fallbackDetails.some(e=>e.at===failure.at)) {
        fallbackDetails.push(failure);console.log(`DD_R4|JOURNEY_FALLBACK|${node}|${failure.sceneId}|${failure.reason}`);
      }
    }
    await page.waitForFunction(()=>document.querySelector("#screen-badge").textContent.trim()==="HUB",null,{timeout:60000});
    const counts=await page.evaluate(()=>window.__ddR4Trace.snapshot().counts);
    assert.equal(counts.fallback??0,0,JSON.stringify(fallbackDetails));assert.equal(errors.length,0,errors.join("\n"));
    return {starter,policy:journeyPolicy,actions,spent,encounters:expected.length,hub:true,counts};
  } finally {await page.close();}
}

try {
  const outcomes=new Map();
  const rests=[];
  if (flags.includes("--rest-probe")) rests.push(await restScreen("branoc","deadline",0));
  if (flags.includes("--screen")) {
    const arms=["legacy","original","full","visible","deadline","original-drift"];
    for (const [index,starter] of ["branoc","zhaivra"].entries()) for (let pair=0;pair<pairs;pair++) {
      const order=(pair+index)%2 ? [...arms].reverse() : arms;
      for (const arm of order) {
        try {
          const row=await run(starter,arm,pair);
          if (outcomes.has(starter)) assert.deepEqual(row.outcome,outcomes.get(starter));
          else outcomes.set(starter,row.outcome);
          records.push(row);
        } catch (error) {records.push({starter,arm,pair,error:String(error).slice(0,500)});}
        try {rests.push(await restScreen(starter,arm,pair));}
        catch (error) {rests.push({starter,arm,pair,recovered:false,error:String(error).slice(0,500)});}
      }
    }
  }
  if (flags.includes("--lifecycle") || flags.includes("--lifecycle-only")) await lifecycle();
  const journeys=[];
  if (flags.includes("--journey") || flags.includes("--journey-only")) for (const starter of starters)
    journeys.push(await journey(starter));
  for (const starter of (flags.includes("--screen") || flags.includes("--rest-probe") || flags.includes("--lifecycle-only") || flags.includes("--journey-only") ? [] : ["branoc","zhaivra"])) for (let pair=0;pair<pairs;pair++) {
    const order=pair%2 ? [...policies].reverse() : policies;
    for (const policy of order) {
      const row=await run(starter,policy,pair);
      if (outcomes.has(starter)) assert.deepEqual(row.outcome,outcomes.get(starter),"Gameplay outcome changed");
      else outcomes.set(starter,row.outcome);
      records.push(row);
    }
  }
  if (faults) for (const fault of ["block","late","corrupt"]) checks.push(await run("branoc","deadline",0,fault));
  await writeFile(out,JSON.stringify({schema:1,browser:browser.version(),records,checks,journeys,rests},null,2)+"\n");
  console.log(`DD_R4|BROWSER|PASS|${records.length} live actions, ${checks.length} fault checks`);
} finally {await browser.close();await new Promise(resolve=>server.close(resolve));}
