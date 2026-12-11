import assert from "node:assert/strict";
import {chromium} from "playwright";
import {mkdir} from "node:fs/promises";
import path from "node:path";
import {diagnostics} from "./diagnostics.mjs";

const base = process.argv[2];
if(!base) throw new Error("Usage: node woodland_smoke.mjs <built-site-url> [evidence]");
const evidence=process.argv[3];
if(evidence)await mkdir(evidence,{recursive:true});
const evidenceLog = diagnostics(evidence);
const browser=await chromium.launch(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
  ? {executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,args:["--ignore-certificate-errors"]} : {});
const url=new URL(base);
url.searchParams.set("graphics","woodland");
const timeout={timeout:30000};

async function open(page,id,stage="commands") {
  await page.goto(url.href,{waitUntil:"domcontentloaded"});
  await page.waitForFunction(()=>window.__DD_BROWSER_READY__,null,{timeout:120000});
  await page.getByRole("button",{name:"Start",exact:true}).click();
  await page.locator(`#drifter-options [data-drifter-id="${id}"]`).click();
  await page.getByRole("button",{name:"Enter Encounter",exact:true}).click();
  await page.locator(`#woodland-battle[data-stage="${stage}"]`).waitFor(timeout);
}

async function attack(page,move) {
  const controls=page.locator(".woodland-controls");
  await controls.getByRole("button",{name:"Attack",exact:true}).click();
  await page.locator('#woodland-battle[data-stage="targeting"]').waitFor(timeout);
  await controls.getByRole("button",{name:/^Goblin/}).first().click();
  await page.locator('#woodland-battle[data-stage="abilities"]').waitFor(timeout);
  await controls.getByRole("button",{name:move,exact:true}).click();
}

try {
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  evidenceLog.watch(page, "page");
  const jsErrors=[];
  page.on("pageerror",error=>jsErrors.push(error.message));
  const requests=[];
  page.on("request",r=>{if(r.url().includes("/assets/woodland/")) requests.push(decodeURIComponent(r.url()));});
  await open(page,"branoc");
  assert.ok(await page.locator("#battle-screen").isHidden());
  assert.ok(await page.locator('[data-layer="leaves"]').count());
  assert.equal(requests.filter(url=>url.endsWith(".png")).length,7);
  if(evidence)await page.screenshot({path:path.join(evidence,"desktop-commands.png")});

  const before=await page.evaluate(()=>window.DDCombatOperations.getEligibility());
  assert.equal(before.route_node_id,"surface_goblin_solo");
  const expected=before.offers.find(x=>x.move_content_id==="branoc_starting_crestgrave_reaping");
  assert.equal(expected.intent.move_key,"Crestgrave Reaping");
  assert.equal(before.momentum_enabled,false);
  const controls=page.locator(".woodland-controls");
  await controls.getByRole("button",{name:"Attack",exact:true}).click();
  if(evidence)await page.screenshot({path:path.join(evidence,"desktop-targeting.png")});
  await page.keyboard.press("Escape");
  assert.equal(await page.evaluate(()=>document.activeElement.dataset.choice),"move");
  assert.deepEqual(await page.evaluate(()=>window.DDCombatOperations.getEligibility()),before);
  await controls.getByRole("button",{name:"Attack",exact:true}).click();
  await controls.getByRole("button",{name:"Goblin",exact:true}).click();
  assert.ok(!(await controls.locator(".woodland-detail").last().innerText()).includes("MP"));
  const visible = await page.evaluate(()=>{
    const hud = document.querySelector(".woodland-upper").getBoundingClientRect();
    const panel = document.querySelector(".woodland-controls").getBoundingClientRect();
    return hud.top >= 0 && panel.bottom <= innerHeight + 1 && hud.bottom < panel.top;
  });
  assert.equal(visible,true);
  if(evidence)await page.screenshot({path:path.join(evidence,"desktop-abilities.png")});
  await page.evaluate(()=>{
    window.g2Observed=[];
    document.querySelector("#woodland-battle").addEventListener("woodland-result",e=>window.g2Observed.push(e.detail));
  });
  const action=controls.getByRole("button",{name:"Crestgrave Reaping",exact:true});
  await action.evaluate(node=>{node.click();node.click();});
  await page.locator('#woodland-battle[data-stage="execution"]').waitFor(timeout);
  await page.waitForFunction(()=>window.g2Observed.length>0,null,timeout);
  if(evidence)await page.screenshot({path:path.join(evidence,"desktop-impact.png")});
  await page.locator('#woodland-battle[data-stage="commands"]').waitFor(timeout);
  const after=await page.evaluate(()=>window.DDCombatOperations.getEligibility());
  const events=await page.evaluate(()=>window.g2Observed);
  assert.ok(after.revision>before.revision);
  assert.equal(events.filter(x=>x.contentId===expected.move_content_id).length,1);
  assert.ok(events[0].sequence<events.at(-1).sequence);
  assert.equal(new Set(events.map(x=>x.eventId)).size,events.length);
  assert.ok(requests.some(url=>url.endsWith("Ser Branoc Standard Attack.png")));

  await page.emulateMedia({reducedMotion:"reduce"});
  for(let count=0;count<16;count++) {
    if(await page.locator("#woodland-battle").isHidden())break;
    await attack(page,"Crestgrave Reaping");
    await page.waitForFunction(()=>document.querySelector("#woodland-battle").hidden||
      document.querySelector("#woodland-battle").dataset.stage==="commands",null,timeout);
  }
  assert.ok(await page.locator("#woodland-battle").isHidden());
  assert.equal(await page.locator(".woodland-world").count(),0);
  assert.match(await page.locator("#location-label").innerText(),/Goblin Pair/);
  const journal=await page.evaluate(()=>window.g2Observed);
  assert.equal(new Set(journal.map(x=>x.eventId)).size,journal.length);

  await page.locator("#overworld-options").getByRole("button",{name:"Options",exact:true}).click();
  await page.getByRole("button",{name:"Save",exact:true}).click();
  await page.waitForFunction(()=>Object.keys(localStorage).some(key=>key.startsWith("dungeon-drifters.profile.v1.")),null,timeout);
  await page.reload();
  await page.waitForFunction(()=>window.__DD_BROWSER_READY__,null,{timeout:120000});
  await page.getByRole("button",{name:"Start",exact:true}).click();
  await page.locator("#continue-saved-game").click();
  await page.waitForFunction(()=>document.querySelector("#location-label").textContent.trim()==="Goblin Pair",null,timeout);
  await page.getByRole("button",{name:"Enter Encounter",exact:true}).click();
  await page.locator('#woodland-battle[data-stage="commands"]').waitFor(timeout);
  await controls.getByRole("button",{name:"Attack",exact:true}).click();
  assert.equal(await controls.getByRole("button",{name:/^Goblin [12]$/}).count(),2);
  await page.keyboard.press("Escape");
  await controls.getByRole("button",{name:"Classic view",exact:true}).click();
  assert.ok(await page.locator("#battle-screen").isVisible());
  assert.ok(await page.locator("#woodland-battle").isHidden());
  assert.deepEqual(jsErrors,[]);
  await page.close();

  const mobile=await browser.newPage({viewport:{width:844,height:390},hasTouch:true,isMobile:true,deviceScaleFactor:2});
  evidenceLog.watch(mobile, "mobile");
  await open(mobile,"azhvielle");
  const controlsMobile=mobile.locator(".woodland-controls");
  await controlsMobile.getByRole("button",{name:"Attack",exact:true}).tap();
  await controlsMobile.getByRole("button",{name:"Goblin",exact:true}).tap();
  const layout=await mobile.evaluate(()=>{
    const scene=document.querySelector(".woodland-viewport").getBoundingClientRect();
    const panel=document.querySelector(".woodland-controls").getBoundingClientRect();
    return scene.bottom<=panel.top && panel.right<=innerWidth+1;
  });
  assert.equal(layout,true);
  if(evidence)await mobile.screenshot({path:path.join(evidence,"mobile-abilities.png"),fullPage:true});
  await mobile.close();

  const defeat=await browser.newPage({reducedMotion:"reduce"});
  evidenceLog.watch(defeat, "defeat");
  await defeat.route("**/python/dd_bridge.py",async route=>{
    const response=await route.fetch();
    // Lower HP only on this fresh synthetic test profile. Combat still runs in Python.
    const setup = "\nfrom app import randomness as _g2_randomness\n_g2_randomness.randint = lambda low, high: low\n_original_g2_start = BrowserRuntime.start_game\n"
      + "def _g2_start(self, drifter_id='branoc'):\n"
      + "    _original_g2_start(self, drifter_id)\n"
      + "    hp = self._game.player_state.health\n"
      + "    hp.take_damage(hp.current - 1)\n"
      + "    return self.current_view()\n"
      + "BrowserRuntime.start_game = _g2_start\n";
    await route.fulfill({response,body:(await response.text())+setup});
  });
  await open(defeat,"branoc");
  await defeat.evaluate(()=>{
    window.g2Defeat=[];
    document.querySelector("#woodland-battle").addEventListener("woodland-result",e=>window.g2Defeat.push(e.detail));
  });
  const defend=defeat.locator(".woodland-controls").getByRole("button",{name:"Defend",exact:true});
  for(let count=0;count<8;count++){
    if(await defeat.locator("#woodland-battle").isHidden())break;
    await defend.click();
    await defeat.waitForFunction(()=>document.querySelector("#woodland-battle").hidden||
      document.querySelector("#woodland-battle").dataset.stage==="commands",null,timeout);
  }
  assert.ok(await defeat.locator("#woodland-battle").isHidden());
  const retry=defeat.getByRole("button",{name:"Retry",exact:true});
  await retry.waitFor(timeout);
  await retry.click();
  await defeat.locator('#woodland-battle[data-stage="commands"]').waitFor(timeout);
  assert.ok(await defeat.evaluate(()=>window.g2Defeat.length>0));
  console.log("G2|WOODLAND|TARGET_FIRST_ORDERED_PLAYBACK_VICTORY_RELOAD_CLASSIC_TOUCH|PASS");
  console.log("G2|WOODLAND|DEFEAT_RETRY|PASS");
  await defeat.close();

  const missing=await browser.newPage();
  evidenceLog.watch(missing, "missing");
  await missing.route(url=>url.pathname.endsWith("/Woodland%20Road/Foreground.png"), route=>route.abort());
  await open(missing,"joruun","error");
  await missing.locator(".woodland-controls").getByRole("button",{name:"Classic view",exact:true}).click();
  await missing.locator("#battle-screen").waitFor(timeout);
  assert.equal(await missing.locator(".woodland-world").count(),0);
  console.log("G2|WOODLAND|MISSING_ART_CLASSIC|PASS");
  await evidenceLog.save();
} catch (error) {
  await evidenceLog.save(error).catch(diagnosticError => console.error("Could not save browser diagnostics", diagnosticError));
  throw error;
} finally {
  await browser.close();
}
