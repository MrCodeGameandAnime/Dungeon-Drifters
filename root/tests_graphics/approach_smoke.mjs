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

async function start(id) {
  const page = await browser.newPage({viewport:{width:1440,height:900},reducedMotion:"reduce"});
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

async function enter(page) {
  await page.getByRole("button",{name:"Enter Encounter",exact:true}).click();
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
  for(const [node,scene,enemies,destination] of stages) {
    if(node==="surface_goblin_lord")await page.emulateMedia({reducedMotion:"no-preference"});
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
        await page.locator(".woodland-route-scene").waitFor({state:"detached",...timeout});
      } else {
        await page.waitForFunction(()=>document.querySelector("#screen-badge").textContent.trim()==="HUB",null,timeout);
        assert.ok(await page.getByRole("button",{name:"Vendors",exact:true}).isVisible());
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
  assert.equal(routeReport.length,8);
  await log.save();
  console.log("G3|APPROACH|ALL_BATTLES_RESTS_AND_FIRST_HUB|PASS");
} catch(error) {
  await log.save(error).catch(diagnosticError=>console.error("Could not save diagnostics",diagnosticError));
  throw error;
} finally {
  await browser.close();
}
