import assert from "node:assert/strict";
import {mkdir} from "node:fs/promises";
import path from "node:path";
import {chromium} from "playwright";
import {diagnostics} from "./diagnostics.mjs";

const base = process.argv[2];
if (!base) throw new Error("Usage: node approach_smoke.mjs <built-site-url> [evidence]");
const evidence = process.argv[3];
if (evidence) await mkdir(evidence, {recursive: true});
const log = diagnostics(evidence);
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
const browser = await chromium.launch(executablePath
  ? {executablePath, args:["--ignore-certificate-errors"]} : {});
const url = new URL(base);
url.searchParams.set("graphics", "approach");
const timeout = {timeout: 30000};

const stages = [
  ["surface_goblin_solo", "woodland-road", ["goblin"]],
  ["surface_goblin_pair", "woodland-road", ["goblin","goblin"]],
  ["surface_warrior_solo", "woodland-road", ["goblin_warrior"], "woodland-rest"],
  ["surface_warrior_pair", "woodland-road", ["goblin_warrior","goblin_warrior"]],
  ["surface_shaman_solo", "ritual-clearing", ["goblin_shaman"]],
  ["surface_shaman_pair", "ritual-clearing", ["goblin_shaman","goblin_shaman"], "ritual-rest"],
  ["surface_elite_patrol", "final-approach", ["goblin_elite","goblin"], "final-rest"],
  ["surface_goblin_lord", "lord-battlefield", ["goblin_lord","goblin","goblin_warrior"], "dungeon-entrance"],
];
const starters = {
  branoc:"Crestgrave Reaping",
  azhvielle:"Scepter Sweep",
  zhaivra:"Mournpoint Verdict",
  joruun:"Bring the Horse to Water",
};

async function start(id, device = {}) {
  const page = await browser.newPage({viewport:{width:1440,height:900},reducedMotion:"reduce", ...device});
  log.watch(page, id);
  // Bound the test duration while exercising the real route and battle settlement.
  // Low enemies and a fresh deterministic test profile do not alter authored balance.
  await page.route("**/python/dd_bridge.py", async route => {
    const response = await route.fetch();
    const fixture = `
from app import randomness as _g3_rng
_g3_rng.randint = lambda low, high: low
_g3_original_submit = BrowserRuntime.submit
def _g3_submit(self, command):
    result = _g3_original_submit(self, command)
    if command.get("kind") == "overworld_action" and command.get("action") == "enter_encounter":
        battle = self._session.active_battle
        if battle is not None and not battle.is_complete:
            for enemy in battle.enemies:
                enemy.health.take_damage(max(0, enemy.health.current - 1))
            return self.current_view()
    return result
BrowserRuntime.submit = _g3_submit
`;
    await route.fulfill({response, body:(await response.text()) + fixture});
  });
  await page.goto(url.href,{waitUntil:"domcontentloaded"});
  await page.waitForFunction(()=>window.__DD_BROWSER_READY__,null,{timeout:120000});
  await page.getByRole("button",{name:"Start",exact:true}).click();
  await page.locator(`#drifter-options [data-drifter-id="${id}"]`).click();
  return page;
}

const revealed = [
  "Goblin Ambush", "Goblin Pair", "Goblin Warrior", "Woodland Rest", "Warrior Patrol",
  "Goblin Shaman", "Shaman Pair", "Ritual Clearing Rest", "Elite Patrol", "Final Approach Rest", "Goblin Lord",
];

async function inspectMap(page, scene, count, capture, input = "mouse") {
  const world = page.locator("#overworld-screen[data-woodland-main]");
  const field = world.locator(`.woodland-exploration-scene [data-scene="${scene}"]`);
  const sprite = field.locator('[data-layer="explorer"]');
  const bar = world.locator("#woodland-overworld-bar");
  const context = world.locator("#woodland-context");
  const map = world.locator("#parchment-map");
  const trigger = bar.getByRole("button",{name:"Map",exact:true});
  await sprite.waitFor(timeout);
  const actor = await sprite.elementHandle();
  const original = await Promise.all([field.boundingBox(), sprite.boundingBox(), bar.boundingBox()]);
  const contextOpen = await context.evaluate(panel => panel.open);
  if (input === "keyboard") await trigger.press("Enter");
  else if (input === "touch") await trigger.tap();
  else await trigger.click();
  await map.waitFor(timeout);
  const labels = await map.locator("li > span:last-child").allTextContents();
  assert.deepEqual(labels, revealed.slice(0, count));
  assert.equal(await map.locator('li[aria-current="location"]').count(), 1);
  assert.equal(await map.locator('li[aria-current="location"] > span:last-child').textContent(), revealed[count - 1]);
  assert.equal(await map.getByRole("button",{name:"Inspect"}).count(), 0);
  assert.ok(!await world.locator("#route-map-panel").isVisible());
  assert.ok(!(await map.textContent()).includes("Completed"));
  assert.ok((await map.evaluate(p => getComputedStyle(p).backgroundImage)).includes("map_parchment.png"));
  const box = await map.boundingBox();
  const [sceneBox, spriteBox, barBox] = original;
  assert.ok(Math.abs(box.width / box.height - 1672 / 941) < .01);
  assert.ok(Math.abs(box.x + box.width - barBox.x - barBox.width) < 1.5);
  assert.ok(box.y >= sceneBox.y && box.y + box.height < barBox.y);
  assert.ok(box.x >= spriteBox.x + spriteBox.width - 1, "Map overlaps the Drifter's registered idle frame");
  assert.equal(await map.getByRole("button",{name:"Close Map"}).evaluate(button => button === document.activeElement), true);
  assert.deepEqual(await Promise.all([field.boundingBox(), sprite.boundingBox(), bar.boundingBox()]), original);
  if (count > 5) {
    const trail = map.locator("ol");
    const currentInView = await trail.evaluate(list => {
      const current = list.querySelector('[aria-current]');
      return list.scrollHeight > list.clientHeight && current.offsetTop >= list.scrollTop &&
        current.offsetTop + current.offsetHeight <= list.scrollTop + list.clientHeight;
    });
    assert.ok(currentInView, "A long map should scroll to the current location when opened");
  }
  if (evidence) {
    await page.waitForFunction(() => {
      const map = document.querySelector("#parchment-map");
      return map.getAnimations().every(animation => animation.playState === "finished") &&
        performance.getEntriesByType("resource").some(entry => entry.name.endsWith("/map_parchment.png"));
    }, null, timeout);
    await page.screenshot({path:path.join(evidence, capture + ".png")});
  }
  if (input === "keyboard") await page.keyboard.press("Escape");
  else if (input === "touch") await map.getByRole("button",{name:"Close Map"}).tap();
  else await map.getByRole("button",{name:"Close Map"}).click();
  await map.waitFor({state:"hidden",...timeout});
  assert.equal(await trigger.evaluate(button => button === document.activeElement), true);
  assert.equal(await context.evaluate(panel => panel.open), contextOpen);
  assert.equal(await actor.evaluate(element => element === document.querySelector('.woodland-exploration-scene [data-layer="explorer"]')), true);
  assert.deepEqual(await Promise.all([field.boundingBox(), sprite.boundingBox(), bar.boundingBox()]), original);
  console.log("MAP|" + capture + "|PASS");
}

async function enter(page) {
  await page.getByRole("button",{name:"Enter Battle",exact:true}).click();
  await page.locator('#woodland-battle[data-stage="commands"]').waitFor(timeout);
  return page.evaluate(()=>window.DDCombatOperations.getEligibility());
}

async function win(page, action, preferredTarget=null) {
  const controls=page.locator(".woodland-controls");
  for(let turn=0;turn<6;turn++) {
    if(await page.locator("#woodland-battle").isHidden())break;
    await controls.getByRole("button",{name:"Attack",exact:true}).click();
    const targets=controls.locator("button[data-actor]:not(:disabled)");
    if(preferredTarget && turn===0)await targets.and(controls.locator(`[data-actor="${preferredTarget}"]`)).click();
    else await targets.first().click();
    await controls.getByRole("button",{name:action,exact:true}).click();
    await page.waitForFunction(()=>{
      const host=document.querySelector("#woodland-battle");
      return host.hidden||host.dataset.stage==="commands";
    },null,timeout);
  }
  assert.ok(await page.locator("#woodland-battle").isHidden(),"Expected route transition after victory");
  assert.equal(await page.locator("#woodland-battle .woodland-world").count(),0);
}

try {
  const page=await start("branoc");
  const routeReport=[];
  const milestones = new Map([
    ["surface_goblin_solo", [1, "map-desktop-opening", "keyboard"]],
    ["surface_warrior_pair", [5, "map-desktop-midway", "mouse"]],
    ["surface_goblin_lord", [11, "map-desktop-near-end", "mouse"]],
  ]);
  for(const [node,scene,enemies,destination] of stages) {
    if(node==="surface_goblin_lord")await page.emulateMedia({reducedMotion:"no-preference"});
    if (milestones.has(node)) await inspectMap(page, scene, ...milestones.get(node));
    const eligibility=await enter(page);
    assert.equal(eligibility.route_id,"surface");
    assert.equal(eligibility.route_node_id,node);
    assert.equal(eligibility.encounter_id,node);
    assert.deepEqual(eligibility.combatants.filter(a=>a.side==="enemy").map(a=>a.content_id),enemies);
    const view=page.locator(`#woodland-battle [data-scene="${scene}"]`);
    await view.locator(".woodland-layer").first().waitFor(timeout);
    for(const actor of eligibility.combatants) {
      assert.equal(await view.locator(`[data-layer="${actor.instance_id}"]`).count(),1);
    }
    if(node==="surface_goblin_lord") {
      await view.locator('[data-layer="battle-standard"]').waitFor(timeout);
    }
    if(evidence)await page.screenshot({path:path.join(evidence,node+".png")});
    const firstTarget = node==="surface_goblin_lord"
      ? eligibility.combatants.find(actor=>actor.content_id==="goblin_warrior").instance_id : null;
    await win(page,starters.branoc,firstTarget);
    if(destination) {
      const field=page.locator(`.woodland-route-scene [data-scene="${destination}"]`);
      await field.locator(".woodland-layer").first().waitFor(timeout);
      if(evidence)await field.screenshot({path:path.join(evidence,destination+".png")});
      if(destination!=="dungeon-entrance") {
        const restAction=destination==="woodland-rest" ? "Rest" : "Continue Without Rest";
        await page.getByRole("button",{name:restAction,exact:true}).click();
        await field.waitFor({state:"detached",...timeout});
      } else {
        await page.waitForFunction(()=>document.querySelector("#screen-badge").textContent.trim()==="HUB",null,timeout);
        assert.ok(await page.getByRole("button",{name:"Vendors",exact:true}).isVisible());
        const hubCommands = page.locator("#overworld-options");
        const hubMap = hubCommands.getByRole("button",{name:"Map",exact:true});
        await hubMap.scrollIntoViewIfNeeded();
        const before = await hubCommands.boundingBox();
        await hubMap.click();
        const parchment = page.locator("#parchment-map");
        await parchment.waitFor(timeout);
        assert.equal(await parchment.locator('[aria-current="location"]').count(), 1);
        assert.equal(await parchment.locator('[aria-current] > span:last-child').textContent(), "Dungeon Entrance");
        assert.deepEqual(await hubCommands.boundingBox(), before);
        await parchment.getByRole("button",{name:"Close Map"}).click();
        await parchment.waitFor({state:"hidden",...timeout});
        assert.equal(await hubMap.evaluate(button => button === document.activeElement), true);
        assert.ok(await hubCommands.getByRole("button",{name:"Vendors",exact:true}).isVisible());
        console.log("MAP|HUB_CONTEXT|PASS");
      }
    }
    routeReport.push({node,scene,destination,enemies});
    console.log("G3|APPROACH|"+node+"|PASS");
  }
  await page.close();

  for(const [id,action] of Object.entries(starters).filter(([id])=>id!=="branoc")) {
    const starterPage=await start(id);
    const battle=await enter(starterPage);
    const starter=battle.combatants.find(actor=>actor.side==="drifter");
    assert.equal(starter.content_id,id);
    const sprite=starterPage.locator(`#woodland-battle [data-layer="${starter.instance_id}"][data-clip="${id}-idle"]`);
    await sprite.waitFor(timeout);
    if(evidence)await starterPage.screenshot({path:path.join(evidence,id+"-opening.png")});
    await win(starterPage,action);
    await starterPage.close();
    console.log("G3|STARTER|"+id+"|PASS");
  }
  const mobile = await start("branoc", {
    viewport:{width:667,height:375}, isMobile:true, hasTouch:true, deviceScaleFactor:2,
  });
  await mobile.evaluate(async () => {
    if (document.fullscreenElement) await document.exitFullscreen();
  });
  await mobile.waitForFunction(() => !document.fullscreenElement, null, timeout);
  await inspectMap(mobile, "woodland-road", 1, "map-mobile-opening", "touch");
  const mobileOptions = mobile.locator("#woodland-overworld-bar").getByRole("button",{name:"Options"});
  await mobileOptions.tap();
  const settings = mobile.locator("#options-dialog");
  await settings.getByRole("button",{name:"Fullscreen",exact:true}).tap();
  await mobile.waitForFunction(() => Boolean(document.fullscreenElement), null, timeout);
  await settings.getByRole("button",{name:"Close",exact:true}).tap();
  await inspectMap(mobile, "woodland-road", 1, "map-mobile-fullscreen", "touch");
  await mobile.close();
  assert.equal(routeReport.length,8);
  await log.save();
  console.log("G3|APPROACH|ALL_BATTLES_RESTS_AND_FIRST_HUB|PASS");
} catch(error) {
  await log.save(error).catch(diagnosticError=>console.error("Could not save diagnostics",diagnosticError));
  throw error;
} finally {
  await browser.close();
}
