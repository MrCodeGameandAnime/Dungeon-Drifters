import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {mkdir, writeFile} from "node:fs/promises";
import path from "node:path";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

// Test-only visual evidence. The scene hook holds the first real Python result
// at its impact cue until Skip aborts playback; it never fabricates a result.
const [site, outputArg] = process.argv.slice(2);
assert.ok(site && outputArg, "Usage: node portable_ui_u4_visual_reference.mjs <built-site> <output-dir>");
const output = path.resolve(outputArg);
await mkdir(output, {recursive: true});
const server = await startProofServer(site, {battleFixture: true, u4Visual: true});
const options = {headless: true};
if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH)
  options.executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
let browser;
const results = [];
const digest = bytes => createHash("sha256").update(bytes).digest("hex");

function encounterKey(battle) {
  const actors = new Map(battle.combatants.map(a => [a.instance_id,
    `${a.side}:${a.content_id}:${a.ordinal ?? 1}`]));
  return {actors, key: {
    route: battle.route_node_id, active: actors.get(battle.actor_instance_id),
    combatants: battle.combatant_states.map(a => ({id: actors.get(a.instance_id),
      health: a.health_current, mana: a.mana_current, super: a.super_current, statuses: a.statuses})),
    offers: battle.offers.map(({intent, enabled, resource_type}) => ({action: intent.action,
      move: intent.move_key, target: actors.get(intent.target_instance_id) ?? null, enabled, resource_type})),
  }};
}

function resultKey(batch, actors) {
  assert.ok(batch?.events?.length, "A real ordered Python result batch is required");
  return batch.events.map(e => ({sequence: e.sequence, type: e.event_type,
    actor: actors.get(e.actor_instance_id) ?? null, target: actors.get(e.target_instance_id) ?? null,
    action: e.action_content_id, damage: e.damage, healing: e.healing, hit: e.hit, critical: e.critical,
    resources: e.resource_changes?.map(c => ({...c,
      combatant_instance_id: actors.get(c.combatant_instance_id) ?? null})),
    statuses: e.statuses_applied, outcomes: e.outcomes}));
}

try {
  browser = await chromium.launch(options);
  let baseline, baselineResult;
  for (const [width, height] of [[1280, 720], [800, 450], [2048, 922]]) {
    for (const mode of ["legacy", "portable"]) {
      const context = await browser.newContext({viewport: {width, height}, deviceScaleFactor: 1,
        locale: "en-US", reducedMotion: "no-preference"});
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", error => errors.push(String(error)));
      const portable = mode === "portable";
      const control = id => portable
        ? page.locator(`[data-portable-ui-id="${id}"]`)
        : page.locator(`#woodland-battle [data-choice="${id}"]`);
      const action = (shared, legacy) => control(portable ? shared : legacy);
      const captures = {};
      const capture = async stage => {
        await page.evaluate(async () => {
          await document.fonts.ready;
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        });
        const metrics = await page.evaluate(async () => {
          const {getPortableUiHost} = await import("/woodland/portable_ui_surface.mjs");
          const frame = getPortableUiHost()?.getFrame();
          const selectors = ["#woodland-battle", ".woodland-field", ".woodland-viewport",
            ".woodland-upper", ".woodland-status", ".woodland-controls", ".woodland-command-panel",
            ".woodland-control-heading", ".woodland-command-content", ".woodland-command-row",
            ".woodland-choices", ".woodland-ability-layout", ".woodland-ability-grid",
            ".woodland-ability-side", ".woodland-float", ".woodland-markers",
            ".portable-ui-surface", ".portable-ui-canvas", "#woodland-battle button"];
          const measure = element => {
            const r = element.getBoundingClientRect(), s = getComputedStyle(element);
            return {tag: element.tagName, id: element.id, choice: element.dataset.choice ?? element.dataset.portableUiId ?? null,
              text: element.textContent.trim(), aria: element.getAttribute("aria-label"),
              rect: [r.x, r.y, r.width, r.height], client: [element.clientWidth, element.clientHeight],
              scroll: [element.scrollWidth, element.scrollHeight], disabled: element.disabled ?? false,
              style: Object.fromEntries(["display", "visibility", "opacity", "fontFamily", "fontSize", "fontWeight",
                "lineHeight", "color", "backgroundColor", "overflowX", "overflowY", "textOverflow"].map(k => [k, s[k]]))};
          };
          return {viewport: [innerWidth, innerHeight], dpr: devicePixelRatio,
            stage: document.querySelector("#woodland-battle")?.dataset.stage,
            nameplates: document.querySelectorAll(".woodland-marker, [data-hit-kind='nameplate']").length,
            sceneRing: document.querySelector(".woodland-world .woodland-target-ring")?.dataset.actor ?? null,
            elements: Object.fromEntries(selectors.map(s => [s, Array.from(document.querySelectorAll(s), measure)])),
            portable: frame ? {layout: frame.battle_layout, nodes: frame.nodes,
              text: frame.draw.filter(op => op.type === "text").map(({text, x, y, size, font, weight}) =>
                ({text, x, y, size, font, weight}))} : null,
            impact: window.__u4PlaybackEvent ?? null};
        });
        assert.equal(Boolean(metrics.portable), portable, "The requested host must own the HUD");
        assert.equal(metrics.nameplates, 0, "Combat has no floating actor nameplates");
        assert.equal(Boolean(metrics.sceneRing), ["targeting", "abilities"].includes(stage),
          "Only targeting and ability selection show the scene ring");
        const name = `${mode}-${width}x${height}-${stage}.png`;
        const bytes = await page.screenshot({path: path.join(output, name), caret: "hide"});
        captures[stage] = {image: name, sha256: digest(bytes), ...metrics};
      };
      try {
        const url = new URL(server.url);
        url.search = `?graphics=approach${portable ? "&portable_ui=1" : ""}`;
        await page.goto(url.href, {waitUntil: "domcontentloaded", timeout: 60000});
        await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 180000});
        if (portable) {
          for (const id of ["startup:start_flow", "drifter:branoc", "startup:start", "context:enter_encounter"])
            await control(id).click({timeout: 60000});
        } else {
          await page.getByRole("button", {name: "Start", exact: true}).click();
          await page.locator('#drifter-options [data-drifter-id="branoc"]').click();
          await page.getByRole("button", {name: "Enter Battle", exact: true}).click();
        }
        await action("battle:move", "move").waitFor({timeout: 60000});
        const battle = await page.evaluate(() => window.__u4Eligibility());
        const {actors, key} = encounterKey(battle);
        if (baseline) assert.deepEqual(key, baseline, "Both hosts must start from the same seeded encounter");
        else baseline = key;
        const target = battle.combatants.find(a => a.side === "enemy" && battle.offers.some(o =>
          o.enabled && o.resource_type !== "super" && o.intent.action === "move" && o.intent.target_instance_id === a.instance_id));
        assert.ok(target, "An enabled ordinary enemy move is required");
        await capture("commands");
        await action("battle:items", "items").click();
        await capture("items");
        await action("battle:back", "back").click();
        await action("battle:move", "move").click();
        await capture("targeting");
        if (!portable) {
          const body = page.locator(`.woodland-target-body[data-actor="${target.instance_id}"]`);
          await body.click();
          await page.locator(".woodland-target-ring").waitFor({state: "attached"});
          assert.equal(await page.locator(".woodland-target-ring").getAttribute("data-actor"), target.instance_id);
          await action("battle:back", "back").click();
        }
        await action(`battle:target:${target.instance_id}`, target.instance_id).click();
        await capture("abilities");
        await page.evaluate(() => {
          window.__u4HoldPlayback = (event, signal) => {
            if (window.__u4PlaybackEvent || signal.aborted) return;
            window.__u4FrozenSceneTime = performance.now();
            return new Promise(resolve => {
              const finish = () => { delete window.__u4FrozenSceneTime; resolve(); };
              signal.addEventListener("abort", finish, {once: true});
              window.__u4PlaybackEvent = structuredClone(event);
              document.querySelectorAll(".woodland-float").forEach(node => {
                for (const animation of node.getAnimations()) { animation.pause(); animation.currentTime = 120; }
              });
            });
          };
        });
        const offer = portable ? page.locator('[data-portable-ui-id^="battle:offer:"]:not(:disabled)').first()
          : page.locator('#woodland-battle button[data-choice^="offer-"]:not(:disabled)').first();
        await offer.click();
        await page.waitForFunction(() => window.__u4PlaybackEvent, null, {timeout: 60000});
        const submissions = await page.evaluate(() => window.__u4VisualResults);
        assert.equal(submissions.length, 1);
        assert.equal(submissions[0].accepted, true);
        const resolved = resultKey(submissions[0].batch, actors);
        if (baselineResult) assert.deepEqual(resolved, baselineResult, "Both hosts must resolve the same seeded action");
        else baselineResult = resolved;
        await capture("playback");
        await action("battle:skip", "skip").click({timeout: 15000});
        await action("battle:move", "move").waitFor({timeout: 60000});
        assert.deepEqual(errors, []);
        if (portable) {
          const reference = results.find(r => r.mode === "legacy" && r.viewport[0] === width && r.viewport[1] === height);
          assert.ok(reference, "Missing matched graphical reference");
          const close = (a, b, tolerance = 1) => Math.abs(a - b) <= tolerance;
          for (const stage of ["commands", "targeting", "abilities", "items", "playback"]) {
            const layout = captures[stage].portable.layout;
            if (stage === "playback") {
              assert.equal(layout.playback.scene_feedback, true);
              assert.ok(captures[stage].elements[".woodland-float"].length > 0, "Scene feedback at impact");
              assert.ok(reference.captures[stage].elements[".woodland-float"].length > 0, "Legacy scene feedback at impact");
              continue;
            }
            const panels = reference.captures[stage].elements[".woodland-command-panel"];
            const panel = panels.find(element => element.rect[2] > 0)?.rect;
            assert.ok(panel, "Missing graphical reference panel: " + stage);
            const rail = layout.rail;
            assert.ok(close(rail[0], panel[0]) && close(rail[2], panel[2]), "Rail width: " + stage);
            assert.ok(close(rail[1] + rail[3], panel[1] + panel[3]), "Rail bottom: " + stage);
            assert.ok(close(rail[3], panel[3], 5), "Rail height: " + stage);
            assert.ok(close(layout.turn[0], 4) && close(layout.turn[1], 4), "Turn HUD edge: " + stage);
            assert.ok(close(layout.party[0] + layout.party[2], width - 4), "Party HUD edge: " + stage);
            assert.ok(layout.turn[2] < width * .25 && layout.party[2] < width * .25, "Compact HUDs");
            assert.equal(Boolean(layout.target_ring), ["targeting", "abilities"].includes(stage), "Target ring: " + stage);
            if (stage === "abilities") {
              for (const key of ["offers", "details", "active_card", "target_card", "super"])
                assert.ok(layout[key], "Missing ability composition: " + key);
            }
          }
        }
        results.push({mode, viewport: [width, height], encounter: key, result: resolved, captures});
        console.log(`DD_UI|U4_VISUAL|${mode}|${width}x${height}|PASS`);
      } finally { await context.close(); }
    }
  }
  await writeFile(path.join(output, "u4-visual-reference.json"), JSON.stringify({schema: 1, seed: 431,
    browser: browser.version(), scale: 1, locale: "en-US", reducedMotion: "no-preference", results}, null, 2) + "\n");
} finally {
  await browser?.close();
  await server.close();
}
