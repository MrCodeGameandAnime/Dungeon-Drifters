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

async function checkOverlay(page, baseline, includeActors = true) {
  if (!baseline) {
    await page.locator('.woodland-world [data-clip$="-idle"]').first().waitFor(timeout);
    await page.waitForFunction(() => {
      const world = document.querySelector(".woodland-world");
      return Math.abs(world.getBoundingClientRect().width - world.parentElement.clientWidth) < 1;
    },null,timeout);
  }
  const layout = await page.evaluate(({sameScene, includeActors}) => {
    const viewport = document.querySelector(".woodland-viewport");
    const world = viewport.querySelector(".woodland-world");
    const controls = document.querySelector(".woodland-controls");
    const hud = viewport.querySelector(".woodland-upper");
    const rect = node => {
      const {x, y, width, height} = node.getBoundingClientRect();
      return {x,y,width,height};
    };
    if (!sameScene) window.woodlandSceneNodes = {viewport, world};
    return {
      mountedInScene: viewport.contains(controls),
      sameScene: window.woodlandSceneNodes.viewport === viewport && window.woodlandSceneNodes.world === world,
      viewport: rect(viewport),
      world: rect(world),
      controls: rect(controls),
      hud: rect(hud),
      actors: includeActors ? Array.from(world.querySelectorAll('[data-clip$="-idle"]'), node =>
        [node.dataset.layer, rect(node)]).sort(([a],[b]) => a.localeCompare(b)) : [],
    };
  }, {sameScene:Boolean(baseline), includeActors});
  const {viewport, controls, hud} = layout;
  assert.ok(layout.mountedInScene, "Controls must be mounted inside the battlefield viewport");
  assert.ok(layout.sameScene, "Menu transitions must retain the mounted battlefield");
  assert.ok(controls.width > 0 && controls.height > 0);
  assert.ok(controls.x >= viewport.x && controls.x + controls.width <= viewport.x + viewport.width + 1);
  assert.ok(controls.y >= hud.y + hud.height && controls.y + controls.height <= viewport.y + viewport.height + 1);
  if (baseline) {
    assert.deepEqual(viewport, baseline.viewport);
    assert.deepEqual(layout.world, baseline.world);
    if (includeActors) assert.deepEqual(layout.actors, baseline.actors);
  } else {
    assert.equal(layout.actors.length, 2);
  }
  return layout;
}

async function pressGamepad(page, index) {
  await page.evaluate(async index => {
    const buttons = window.woodlandTestPad;
    const frames = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    buttons[index].pressed = true;
    await frames();
    buttons[index].pressed = false;
    await frames();
  }, index);
}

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

async function qualifyOpeningAndSuper() {
  const page = await browser.newPage({viewport: {width: 1440, height: 900}});
  evidenceLog.watch(page, "opening");
  await page.addInitScript(() => {
    window.woodlandOpeningEvents = [];
    document.addEventListener("woodland-result", event => {
      window.woodlandOpeningEvents.push(event.detail);
    }, true);
  });
  await page.route("**/python/dd_bridge.py", async route => {
    const response = await route.fetch();
    // Arrange enemy-first with a full Super gauge on this synthetic profile.
    const setup = `
from app import randomness as _g2_opening_rng
_g2_rolled_initiative = False
def _g2_opening_roll(low, high):
    global _g2_rolled_initiative
    if not _g2_rolled_initiative and (low, high) == (1, 2):
        _g2_rolled_initiative = True
        return 2
    return low
_g2_opening_rng.randint = _g2_opening_roll
_original_opening_start = BrowserRuntime.start_game
def _g2_opening_start(self, drifter_id='branoc'):
    _original_opening_start(self, drifter_id)
    self._game.player_state.super_resource.gain(100)
    return self.current_view()
BrowserRuntime.start_game = _g2_opening_start
`;
    await route.fulfill({response, body: (await response.text()) + setup});
  });
  await open(page, "branoc", "execution");
  const controls = page.locator(".woodland-controls");
  assert.equal(await controls.getByRole("button", {name: "Attack", exact: true}).count(), 0);
  assert.ok(await controls.getByRole("button", {name: "Skip playback", exact: true}).isVisible());
  const initial = await page.evaluate(async () => ({
    eligibility: await window.DDCombatOperations.getEligibility(),
    batch: await window.DDCombatOperations.getResultBatch(),
  }));
  assert.equal(initial.batch.battle_id, initial.eligibility.battle_id);
  assert.equal(initial.batch.action_revision, 0);
  assert.deepEqual(initial.batch.events.map(event => event.event_type), ["encounter_start", "initiative", "damage"]);
  const damage = initial.batch.events[2];
  assert.ok(damage.damage > 0);
  assert.match(damage.actor_instance_id, /:enemy:1$/);
  assert.match(damage.target_instance_id, /:drifter:1$/);

  if (evidence) {
    await page.locator(`.woodland-impact[data-event-id="${damage.event_id}"]`).waitFor(timeout);
    await page.screenshot({path: path.join(evidence, "opening-impact.png")});
  }
  await page.locator('#woodland-battle[data-stage="commands"]').waitFor(timeout);
  const ids = () => page.evaluate(() => window.woodlandOpeningEvents.map(event => event.eventId));
  const openingIds = initial.batch.events.map(event => event.event_id);
  assert.deepEqual(await ids(), openingIds);
  assert.deepEqual(await page.evaluate(() => window.DDCombatOperations.getResultBatch()), initial.batch);
  assert.deepEqual(await page.evaluate(() => window.DDCombatOperations.getEligibility()), initial.eligibility);

  const activateSuper = controls.getByRole("button", {name: /^Activate Super/});
  assert.equal(await activateSuper.count(), 0, "Super activation belongs inside Attack");
  assert.ok(initial.eligibility.super_activation_offered);
  const superOffer = initial.eligibility.offers.find(offer => offer.resource_type === "super" && offer.enabled);
  assert.equal(superOffer.intent.move_key, "Third Gate Obsequy");
  await controls.getByRole("button", {name: "Attack", exact: true}).click();
  assert.equal(await activateSuper.count(), 0);
  await controls.getByRole("button", {name: "Goblin", exact: true}).click();
  assert.equal(await controls.getByRole("button", {name: superOffer.intent.move_key, exact: true}).count(), 0);
  await activateSuper.click();
  assert.equal(await controls.getByRole("button", {name: "Crestgrave Reaping", exact: true}).count(), 0);
  assert.deepEqual(await ids(), openingIds);
  await page.emulateMedia({reducedMotion: "reduce"});
  await controls.getByRole("button", {name: superOffer.intent.move_key, exact: true}).click();
  await page.waitForFunction(contentId =>
    window.woodlandOpeningEvents.some(event => event.contentId === contentId), superOffer.move_content_id, timeout);
  await page.waitForFunction(() => {
    const host = document.querySelector("#woodland-battle");
    return host.hidden || host.dataset.stage === "commands";
  }, null, timeout);
  const resolvedIds = await ids();
  assert.deepEqual(resolvedIds.slice(0, openingIds.length), openingIds);
  assert.equal(new Set(resolvedIds).size, resolvedIds.length);
  await page.close();
  console.log("G2|WOODLAND|AUTHORITATIVE_OPENING_AND_SUPER|PASS");
}

try {
  await qualifyOpeningAndSuper();
  // Isolate the initial asset-load check from any automatic opening animation.
  const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:"reduce"});
  evidenceLog.watch(page, "page");
  const jsErrors=[];
  page.on("pageerror",error=>jsErrors.push(error.message));
  const requests=[];
  page.on("request",r=>{if(r.url().includes("/assets/woodland/")) requests.push(decodeURIComponent(r.url()));});
  await open(page,"branoc");
  assert.ok(await page.locator("#battle-screen").isHidden());
  assert.ok(await page.locator('[data-layer="leaves"]').count());
  assert.equal(requests.filter(url=>url.endsWith(".png")).length,7);
  await page.emulateMedia({reducedMotion:"no-preference"});
  if(evidence)await page.screenshot({path:path.join(evidence,"desktop-commands.png")});

  const before=await page.evaluate(()=>window.DDCombatOperations.getEligibility());
  assert.equal(before.route_node_id,"surface_goblin_solo");
  const expected=before.offers.find(x=>x.move_content_id==="branoc_starting_crestgrave_reaping");
  assert.equal(expected.intent.move_key,"Crestgrave Reaping");
  assert.equal(before.momentum_enabled,false);
  const status = page.locator(".woodland-upper");
  assert.deepEqual(await status.getByRole("heading").allTextContents(),["Turn Order","Party"]);
  assert.equal(await status.getByRole("heading",{name:"Party",exact:true}).evaluate(
    heading => getComputedStyle(heading.parentElement).gridColumnStart), "3");
  const controls=page.locator(".woodland-controls");
  const battlefield = await checkOverlay(page);
  assert.ok(!before.offers.some(({intent, enabled}) =>
    enabled && ["potion","inventory","escape"].includes(intent.action)));
  const items = controls.getByRole("button",{name:"Items",exact:true});
  await items.click();
  await controls.getByRole("heading",{name:"Items",exact:true}).waitFor(timeout);
  await controls.getByText("No items are currently available.",{exact:true}).waitFor(timeout);
  assert.deepEqual(await controls.getByRole("button").allTextContents(), ["Back"]);
  await checkOverlay(page,battlefield);
  await page.keyboard.press("Escape");
  assert.equal(await items.evaluate(button => button === document.activeElement),true);
  assert.deepEqual(await page.evaluate(()=>window.DDCombatOperations.getEligibility()),before);
  await controls.getByRole("button",{name:"Attack",exact:true}).click();
  await checkOverlay(page,battlefield);
  if(evidence)await page.screenshot({path:path.join(evidence,"desktop-targeting.png")});
  await page.evaluate(() => {
    const buttons = Array.from({length:16}, () => ({pressed:false}));
    window.woodlandTestPad = buttons;
    Object.defineProperty(navigator, "getGamepads", {value: () => [{mapping:"standard", buttons}]});
  });
  const focusedTarget = await page.evaluate(() => document.activeElement.dataset.choice);
  await pressGamepad(page,15);
  assert.notEqual(await page.evaluate(() => document.activeElement.dataset.choice),focusedTarget);
  await pressGamepad(page,14);
  await pressGamepad(page,0);
  await checkOverlay(page,battlefield);
  await pressGamepad(page,1);
  assert.equal(await page.evaluate(() => document.activeElement.dataset.choice),focusedTarget);
  await page.keyboard.press("Escape");
  assert.equal(await page.evaluate(()=>document.activeElement.dataset.choice),"move");
  assert.deepEqual(await page.evaluate(()=>window.DDCombatOperations.getEligibility()),before);
  await controls.getByRole("button",{name:"Attack",exact:true}).click();
  await controls.getByRole("button",{name:"Goblin",exact:true}).click();
  assert.ok(!(await controls.locator(".woodland-detail").last().innerText()).includes("MP"));
  const abilities = await checkOverlay(page, battlefield);
  if(evidence)await page.screenshot({path:path.join(evidence,"desktop-abilities.png")});
  await page.evaluate(()=>{
    window.g2Observed=[];
    const moving = new Set();
    const world = document.querySelector(".woodland-world");
    const clips = new MutationObserver(records => {
      for (const record of records) {
        const key = record.target.dataset.clip;
        if (key?.endsWith("-approach") || key?.endsWith("-retreat")) moving.add(key);
      }
    });
    clips.observe(world,{subtree:true,attributes:true,attributeFilter:["data-clip"]});
    window.finishMovementProbe = () => {clips.disconnect();return [...moving].sort();};
    document.querySelector("#woodland-battle").addEventListener("woodland-result",e=>window.g2Observed.push(e.detail));
  });
  const action=controls.getByRole("button",{name:"Crestgrave Reaping",exact:true});
  await action.evaluate(node=>{node.click();node.click();});
  await page.locator('#woodland-battle[data-stage="execution"]').waitFor(timeout);
  await page.waitForFunction(()=>window.g2Observed.length>0,null,timeout);
  const execution = await checkOverlay(page,battlefield,false);
  assert.ok(execution.controls.height < abilities.controls.height);
  assert.equal(await controls.locator('button:not([data-choice="skip"])').count(),0);
  if(evidence)await page.screenshot({path:path.join(evidence,"desktop-impact.png")});
  await page.locator('#woodland-battle[data-stage="commands"]').waitFor(timeout);
  await checkOverlay(page,battlefield);
  const after=await page.evaluate(()=>window.DDCombatOperations.getEligibility());
  const events=await page.evaluate(()=>window.g2Observed);
  assert.deepEqual(await page.evaluate(()=>window.finishMovementProbe()),[
    "branoc-approach","branoc-retreat","goblin-approach","goblin-retreat",
  ]);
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
  const wide = await checkOverlay(mobile);
  await controlsMobile.getByRole("button",{name:"Attack",exact:true}).tap();
  await checkOverlay(mobile,wide);
  // The battlefield marker must remain reachable above the contextual overlay.
  await mobile.locator(".woodland-markers").getByRole("button",{name:"Goblin",exact:true}).tap();
  await checkOverlay(mobile,wide);
  if(evidence)await mobile.screenshot({path:path.join(evidence,"mobile-abilities.png")});
  await controlsMobile.getByRole("button",{name:"Back",exact:true}).tap();
  await controlsMobile.getByRole("button",{name:"Back",exact:true}).tap();
  await mobile.close();

  const narrowMobile = await browser.newPage({viewport:{width:667,height:375},hasTouch:true,isMobile:true,deviceScaleFactor:2});
  evidenceLog.watch(narrowMobile, "narrow mobile");
  await open(narrowMobile,"azhvielle");
  const narrowControls = narrowMobile.locator(".woodland-controls");
  const narrow = await checkOverlay(narrowMobile);
  await narrowControls.getByRole("button",{name:"Attack",exact:true}).tap();
  await checkOverlay(narrowMobile,narrow);
  await narrowControls.getByRole("button",{name:"Goblin",exact:true}).tap();
  await checkOverlay(narrowMobile,narrow);
  const narrowAbilities = narrowControls.locator('[data-choice^="offer-"]:enabled');
  const count = await narrowAbilities.count();
  assert.ok(count > 2);
  const narrowAbility = narrowAbilities.last();
  if(evidence)await narrowMobile.screenshot({path:path.join(evidence,"narrow-abilities.png")});
  for (let index = 1; index < count; index++) await narrowMobile.keyboard.press("ArrowRight");
  assert.ok(await narrowAbility.evaluate(node => {
    const panel = node.closest(".woodland-controls");
    const item = node.getBoundingClientRect();
    const view = panel.getBoundingClientRect();
    return node === document.activeElement && item.top >= view.top && item.bottom <= view.bottom;
  }));
  await checkOverlay(narrowMobile,narrow);
  await narrowAbility.tap();
  await narrowMobile.locator('#woodland-battle[data-stage="execution"]').waitFor(timeout);
  await checkOverlay(narrowMobile,narrow,false);
  console.log("GRAPHICS|VIEWPORT_OVERLAYS|DESKTOP_AND_MOBILE|PASS");
  await narrowMobile.close();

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
