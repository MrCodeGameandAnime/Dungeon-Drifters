import assert from "node:assert/strict";
import path from "node:path";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

const [site] = process.argv.slice(2);
assert.ok(site, "Usage: portable_ui_u4_combat_proof.mjs <built-site>");
const server = await startProofServer(site, {battleFixture: true});
const options = {headless: true};
if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
  options.executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
}
const browser = await chromium.launch(options);
try {
// Set each viewport at creation so maximized windows cannot interfere.
for (const [width, height] of [[1280, 720], [800, 450], [2048, 922]]) {
const context = await browser.newContext({viewport: {width, height}, hasTouch: true});
const page = await context.newPage();
const errors = [];
const diagnostics = [];
page.on("pageerror", error => errors.push(String(error)));
page.on("console", message => {
  if (["warning", "error"].includes(message.type())) diagnostics.push(message.text());
});
page.on("requestfailed", request => diagnostics.push(`${request.url()}: ${request.failure()?.errorText}`));
page.on("response", response => {
  if (response.status() >= 400) diagnostics.push(`${response.status()} ${response.url()}`);
});
const control = id => page.locator(`[data-portable-ui-id="${id}"]`);
const click = id => control(id).click();
const capture = name => process.env.DD_U4_CAPTURE
  ? page.screenshot({path: path.join(process.env.DD_U4_CAPTURE, `${width}x${height}-${name}.png`)}) : Promise.resolve();
const frame = () => page.evaluate(async () => {
  const {getPortableUiHost} = await import("/woodland/portable_ui_surface.mjs");
  return getPortableUiHost()?.getFrame();
});
const centerOf = async (kind, id) => {
  const current = await frame();
  const marker = current.battle_layout.target_markers[id];
  assert.ok(marker, "The authoritative target has body geometry");
  assert.equal(kind, "body");
  assert.equal(marker.rect, undefined, "No floating nameplate hit geometry");
  const rect = marker.body_rect;
  assert.ok(rect, "The shared evaluator supplies the hit geometry");
  const surface = await page.locator(".portable-ui-surface").boundingBox();
  const region = await page.locator(`.portable-ui-hit-region[data-hit-kind="${kind}"][data-target-id="${id}"]`).boundingBox();
  assert.ok(surface && region);
  for (const [actual, expected] of [[region.x, surface.x + rect[0]], [region.y, surface.y + rect[1]],
    [region.width, rect[2]], [region.height, rect[3]]])
    assert.ok(Math.abs(actual - expected) < 1, "Hit geometry matches the shared drawing");
  return {x: region.x + region.width / 2, y: region.y + region.height / 2};
};
const checkRing = async id => {
  const current = await frame(), ring = current.battle_layout?.target_ring;
  assert.equal(ring?.id, id);
  const drawn = page.locator(".woodland-target-ring");
  assert.equal(await drawn.getAttribute("data-actor"), id);
  const box = await drawn.boundingBox(), surface = await page.locator(".portable-ui-surface").boundingBox();
  assert.ok(box && surface);
  const [x, y, w, h] = ring.rect;
  for (const [actual, expected] of [[box.x, surface.x + x], [box.y, surface.y + y],
    [box.width, w], [box.height, h]])
    assert.ok(Math.abs(actual - expected) < 1.5, "Ring follows the shared scene anchor");
  assert.ok(await drawn.evaluate(node => !!node.closest(".woodland-world")),
    "The ring belongs to the scene in both targeting and abilities");
  assert.ok(!current.draw.some(op => op.type === "ellipse_stroke"),
    "The shared HUD must not redraw the ring over the panel");
};
const rememberBattleSnapshot = async () => {
  const snapshot = await page.evaluate(async () => {
    const {getPortableUiHost} = await import("/woodland/portable_ui_surface.mjs");
    window.__u4Snapshot = getPortableUiHost()?.getSnapshot();
    return window.__u4Snapshot;
  });
  assert.equal(snapshot?.screen, "battle");
  assert.equal(snapshot.width, width);
  assert.equal(snapshot.height, height);
};
const checkMultipleTargets = async targetId => {
  const second = await page.evaluate(async id => {
    const [{loadPortableUI}, {createPortableSurface}] = await Promise.all([
      import("/woodland/portable_ui.mjs"), import("/woodland/portable_ui_surface.mjs"),
    ]);
    const snapshot = structuredClone(window.__u4Snapshot), battle = snapshot.battle;
    const second = id + "-fixture";
    const actor = battle.combatants.find(a => a.instance_id === id);
    const state = battle.combatant_states.find(a => a.instance_id === id);
    if (!actor || !state) throw Error("Missing authoritative target fixture");
    battle.combatants.push({...actor, instance_id: second, ordinal: 2});
    battle.combatant_states.push({...state, instance_id: second});
    snapshot.platform.actor_anchors[second] = [1500, 748];
    const offers = battle.offers.filter(o => o.intent.action === "move" && o.intent.target_instance_id === id);
    if (!offers.length) throw Error("Missing authoritative move offers");
    const copies = offers.map(o => ({...structuredClone(o), intent: {...o.intent, target_instance_id: second}}));
    const enabled = copies.map(o => o.enabled);
    copies.forEach(o => { o.enabled = false; o.disabled_reason = "Fixture unavailable"; });
    battle.offers.push(...copies);
    const host = document.createElement("div");
    host.dataset.u4TargetFixture = "";
    Object.assign(host.style, {position: "fixed", inset: "0", zIndex: "10000", background: "#171b16"});
    document.body.append(host);
    const fixture = {host, snapshot, frame: null, submissions: 0};
    const core = await loadPortableUI();
    const surface = createPortableSurface(core, {
      snapshotFor: state => state, onFrame: frame => { fixture.frame = frame; },
      onCommand: () => { ++fixture.submissions; return {accepted: false}; },
      onError: error => { throw error; },
    });
    fixture.surface = surface;
    fixture.enable = () => {
      copies.forEach((o, i) => { o.enabled = enabled[i]; });
      surface.mount(host, snapshot);
    };
    window.__u4TargetFixture = fixture;
    surface.mount(host, snapshot);
    if (!surface.activateId("battle:move")) throw Error("Cannot enter targeting fixture");
    return second;
  }, targetId);
  const host = page.locator("[data-u4-target-fixture]");
  const tapCenter = async locator => {
    const box = await locator.boundingBox();
    assert.ok(box);
    await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2);
  };
  const region = kind => host.locator(`.portable-ui-hit-region[data-hit-kind="${kind}"][data-target-id="${second}"]`);
  const rail = host.locator(`[data-portable-ui-id="battle:target:${second}"]`);
  const state = () => page.evaluate(() => {
    const {frame, submissions} = window.__u4TargetFixture;
    return {stage: frame.battle_stage, target: frame.battle_target, ring: frame.battle_layout?.target_ring?.id, submissions};
  });
  assert.equal(await rail.isDisabled(), true);
  assert.equal(await region("nameplate").count(), 0);
  for (const item of [region("body"), rail]) {
    await tapCenter(item);
    assert.equal((await state()).stage, 1, "Disabled targets cannot be selected");
  }
  await page.evaluate(() => window.__u4TargetFixture.enable());
  assert.equal(await rail.isEnabled(), true);
  for (const item of [region("body"), rail]) {
    await tapCenter(item);
    const selected = await state();
    assert.equal(selected.stage, 2);
    assert.equal(selected.target, second);
    assert.equal(selected.ring, second);
    assert.equal(selected.submissions, 0);
    await host.locator('[data-portable-ui-id="battle:back"]').tap();
    assert.equal((await state()).stage, 1);
  }
  await page.evaluate(() => {
    const fixture = window.__u4TargetFixture;
    fixture.surface.dispose();
    fixture.host.remove();
    delete window.__u4TargetFixture;
    delete window.__u4Snapshot;
  });
};
const checkLayout = (current, mode) => {
  const layout = current.battle_layout;
  assert.equal(layout.mode, mode);
  assert.ok(layout.heading[1] + layout.heading[3] < layout.rail[1]);
  if (mode !== "abilities") {
    assert.ok(layout.rail[3] <= 60, "Commands and targets use a compact rail");
    return;
  }
  assert.ok(layout.rail[3] > 60);
  assert.ok(layout.offers[0] + layout.offers[2] <= layout.details[0]);
  assert.equal(layout.marker, undefined, "No floating selected-actor nameplate");
  for (const key of ["active_card", "target_card", ...(layout.super ? ["super"] : [])]) {
    const [x, y, w, h] = layout[key], [dx, dy, dw, dh] = layout.details;
    assert.ok(x >= dx && y >= dy && x + w <= dx + dw + .1 && y + h <= dy + dh + .1);
  }
  // An empty Super gauge still has its background, but no filled segment.
  for (const color of ["#9BB68CFF", "#82B1DCFF", "#514B3EFF"])
    assert.ok(current.draw.some(op => op.type === "fill" && op.color === color), color);
};
  await page.addInitScript(() => {
    new MutationObserver(records => {
      for (const record of records) for (const node of record.addedNodes) {
        if (window.__u4HoldFeedback && node.nodeType === 1 && node.matches(".woodland-float")) {
          window.__u4HoldFeedback = false;
          node.getAnimations().forEach(animation => animation.pause());
        }
      }
    }).observe(document, {childList: true, subtree: true});
  });
  await page.goto(server.url);
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 90000});
  const parity = await page.evaluate(async () => {
    const [{loadPortableUI}, {legacyFeedback}] = await Promise.all([
      import("/woodland/portable_ui.mjs"), import("/woodland/scene_feedback.mjs"),
    ]);
    const core = await loadPortableUI();
    const anchors = {hero:[530,829], enemy:[1340,829], second:[1715,748]};
    const hit = {event_id:"b:1", actor_instance_id:"hero", target_instance_id:"enemy",
      accepted:true, hit:true, event_type:"damage", damage:27, action_resource_type:"none"};
    const events = [hit, {...hit, action_resource_type:"mana"}, {...hit, action_resource_type:"super"}, {...hit, hit:false, damage:0},
      {...hit, target_instance_id:"second"}, {...hit, outcomes:[
        {outcome_type:"backlash_damage", target:"actor", amount:4}]},
      {...hit, damage:0, healing:6, event_type:"mana_restoration"}, {...hit, accepted:false}];
    try { return events.map(event => [core.feedback(event, anchors), legacyFeedback(event, anchors)]); }
    finally { core.dispose(); }
  });
  for (const [shared, legacy] of parity)
    assert.deepEqual(shared, legacy, "Legacy browser and shared WASM feedback projections agree");
  await click("startup:start_flow");
  await click("drifter:branoc");
  await click("startup:start");
  await click("context:enter_encounter");
  try {
    await control("battle:move").waitFor({timeout: 45000});
  } catch (error) {
    console.error("U4 battle startup:", await page.evaluate(async () => {
      const {getPortableUiHost} = await import("/woodland/portable_ui_surface.mjs");
      return {stage: document.querySelector("#woodland-battle")?.dataset.stage,
        frame: getPortableUiHost()?.getFrame()?.battle_layout?.mode,
        text: document.body.innerText.slice(-1200)};
    }), errors, diagnostics);
    await capture("startup-failure");
    throw error;
  }
  assert.equal((await frame()).backdrop, "battle");
  checkLayout(await frame(), "commands");
  const hudText = (await frame()).draw.filter(op => op.type === "text").map(op => op.text);
  assert.ok(hudText.some(text => text.includes("HP 115/116")),
    `The browser witness matches the native witness's HP and Heal eligibility: ${hudText.join(" | ")}`);
  assert.ok((await frame()).draw.some(op => op.type === "text" && op.text.includes("Ser Branoc")),
    "The shared UI uses the canonical actor label");
  await capture("commands");
  await control("battle:items").tap();
  const items = await frame();
  assert.equal(items.battle_layout.mode, "abilities");
  assert.ok(!items.battle_layout.details && !items.battle_layout.super,
    "An empty pack shows its message without unrelated combat controls");
  assert.ok(items.draw.some(op => op.type === "text" && op.text.includes("No items are currently available.")));
  assert.ok(items.bindings.some(b => b.id === "battle:back" && b.enabled));
  await capture("items");
  await control("battle:back").tap();
  assert.equal((await frame()).battle_stage, 0);
  await click("battle:move");
  let current = await frame();
  assert.equal(current.battle_stage, 1);
  checkLayout(current, "targeting");
  const target = current.bindings.find(b => b.enabled && b.id.startsWith("battle:target:") &&
    b.id.includes(":enemy:"));
  assert.ok(target, "An enemy target is offered");
  const targetId = target.id.slice("battle:target:".length);
  await rememberBattleSnapshot();
  await checkRing(targetId);
  await capture("targeting");
  // A captured press released elsewhere must not select the target.
  const body = await centerOf("body", targetId);
  await page.mouse.move(body.x, body.y);
  await page.mouse.down();
  await page.mouse.move(4, 4);
  await page.mouse.up();
  assert.equal((await frame()).battle_stage, 1);
  // Select the same target by touch, mouse and its named rail control.
  await page.touchscreen.tap(body.x, body.y);
  assert.equal((await frame()).battle_stage, 2);
  await checkRing(targetId);
  assert.equal((await frame()).battle_layout.marker, undefined);
  assert.equal((await frame()).battle_layout.target_markers[targetId].selected, true);
  await control("battle:back").press("Escape");
  assert.equal((await frame()).battle_stage, 1);
  await page.mouse.click(body.x, body.y);
  assert.equal((await frame()).battle_stage, 2);
  await checkRing(targetId);
  await control("battle:back").tap();
  assert.equal((await frame()).battle_stage, 1);
  await click(target.id);
  current = await frame();
  checkLayout(current, "abilities");
  await checkRing(targetId);
  assert.ok(current.battle_layout.super, "The ability view has an independent Super strip");
  assert.equal(await control("battle:super").evaluate(node => getComputedStyle(node).opacity), "0",
    "Disabled input proxies must not obscure the shared canvas");
  const offer = current.bindings.find(b => b.enabled && b.command?.kind === "battle_intent");
  assert.ok(offer, "A complete authoritative intent is offered");
  await capture("abilities");
  await page.evaluate(() => { window.__u4HoldFeedback = true; });
  await click(offer.id);
  const feedback = page.locator(".woodland-float");
  await feedback.first().waitFor({state:"attached", timeout:15000});
  const shown = await feedback.first().evaluate(node => ({
    eventId:node.dataset.eventId, targetId:node.dataset.targetId, kind:node.dataset.kind
  }));
  assert.ok(shown.eventId && shown.targetId, "Impact feedback identifies its result and recipient");
  assert.ok(["damage", "mana_damage", "super_damage", "miss", "status"].includes(shown.kind));
  assert.equal(await page.locator(".woodland-impact").count(), 0, "No dedicated result bar");
  await capture("playback-feedback");
  await feedback.first().evaluate(node => node.getAnimations().forEach(animation => animation.play()));
  await control("battle:skip").click({timeout: 15000});
  await control("battle:move").waitFor({timeout: 90000});
  await feedback.first().waitFor({state:"detached", timeout:3000});
  assert.equal((await frame()).battle_stage, 0, "A resolved action returns to commands");
  await click("battle:move");
  current = await frame();
  const retryTarget = current.bindings.find(b => b.enabled && b.id.startsWith("battle:target:") &&
    b.id.includes(":enemy:"));
  assert.ok(retryTarget, "A live enemy remains for the failure-path check");
  await click(retryTarget.id);
  current = await frame();
  const retryOffer = current.bindings.find(b => b.enabled && b.command?.kind === "battle_intent");
  assert.ok(retryOffer);
  const before = await page.evaluate(() => {
    const faults = window.__portableUiFaults;
    // The authority accepts the action, but both responses are lost.
    faults.battle = "after";
    faults.view = true;
    return faults.submissions;
  });
  await click(retryOffer.id);
  const classic = page.locator('#woodland-battle [data-choice="classic"]');
  await classic.waitFor({state: "visible", timeout: 15000});
  assert.equal(await page.locator('#woodland-battle').getAttribute("data-stage"), "error");
  assert.match(await page.locator('#woodland-battle').innerText(), /could not be confirmed/i);
  assert.match(await page.locator('#woodland-battle').innerText(), /current state could not be refreshed/i);
  const faults = await page.evaluate(() => {
    const faults = window.__portableUiFaults;
    faults.battle = faults.view = false;
    return {submissions: faults.submissions, viewFailures: faults.viewFailures,
      acceptedBeforeFailure: faults.acceptedBeforeFailure};
  });
  assert.equal(faults.submissions, before + 1, "Uncertain actions are not resubmitted");
  assert.equal(faults.viewFailures, 1, "State recovery was attempted once");
  assert.equal(faults.acceptedBeforeFailure, 1, "The authority processed the action exactly once");
  await classic.click();
  await page.locator("#battle-screen").waitFor({state: "visible", timeout: 15000});
  assert.equal(await page.evaluate(() => window.__portableUiFaults.submissions), before + 1);
  await checkMultipleTargets(targetId);
  assert.deepEqual(errors, []);
  await context.close();
}
  console.log("DD_UI|U4_BROWSER_COMBAT|PASS");
} finally {
  await browser.close();
  await server.close();
}
