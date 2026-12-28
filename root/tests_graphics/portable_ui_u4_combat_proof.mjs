import assert from "node:assert/strict";
import path from "node:path";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

const [site] = process.argv.slice(2);
assert.ok(site, "Usage: portable_ui_u4_combat_proof.mjs <built-site>");
const server = await startProofServer(site);
const options = {headless: true};
if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
  options.executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
}
const browser = await chromium.launch(options);
// Set the compact viewport at creation: Windows runners can start maximized
// and Chromium rejects resizing a maximized window mid-test.
const context = await browser.newContext({viewport: {width: 800, height: 450}, hasTouch: true});
const page = await context.newPage();
const errors = [];
page.on("pageerror", error => errors.push(String(error)));
const control = id => page.locator(`[data-portable-ui-id="${id}"]`);
const click = id => control(id).click();
const capture = name => process.env.DD_U4_CAPTURE
  ? page.screenshot({path: path.join(process.env.DD_U4_CAPTURE, name + ".png")}) : Promise.resolve();
const frame = () => page.evaluate(async () => {
  const {getPortableUiHost} = await import("/woodland/portable_ui_surface.mjs");
  return getPortableUiHost()?.getFrame();
});
try {
  await page.goto(server.url);
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 90000});
  await click("startup:start_flow");
  await click("drifter:branoc");
  await click("startup:start");
  await click("context:enter_encounter");
  await control("battle:move").waitFor({timeout: 90000});
  assert.equal((await frame()).backdrop, "battle");
  assert.ok((await frame()).draw.some(op => op.type === "text" && op.text.includes("Turn order")));
  await capture("commands");
  await click("battle:move");
  let current = await frame();
  assert.equal(current.battle_stage, 1);
  const target = current.bindings.find(b => b.enabled && b.id.startsWith("battle:target:") &&
    b.id.includes(":enemy:"));
  assert.ok(target, "An enemy target is offered");
  await capture("targeting");
  // Exercise the scene marker, then the shared Back operation.
  await page.locator(`.woodland-marker[data-actor="${target.id.slice("battle:target:".length)}"]`).click();
  assert.equal((await frame()).battle_stage, 2);
  await control("battle:back").press("Escape");
  assert.equal((await frame()).battle_stage, 1);
  await click(target.id);
  current = await frame();
  const offer = current.bindings.find(b => b.enabled && b.command?.kind === "battle_intent");
  assert.ok(offer, "A complete authoritative intent is offered");
  await capture("abilities");
  await click(offer.id);
  await control("battle:skip").click({timeout: 15000});
  await control("battle:move").waitFor({timeout: 90000});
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
  assert.deepEqual(errors, []);
  console.log("DD_UI|U4_BROWSER_COMBAT|PASS");
} finally {
  await context.close();
  await browser.close();
  await server.close();
}
