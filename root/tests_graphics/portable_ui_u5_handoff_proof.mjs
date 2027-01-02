import assert from "node:assert/strict";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

const [site] = process.argv.slice(2);
assert.ok(site, "Usage: node portable_ui_u5_handoff_proof.mjs <built-site>");
const server = await startProofServer(site, {battleFixture: true, storyFixture: true});
const options = {headless: true};
if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
  options.executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
}
const browser = await chromium.launch(options);
const control = id => `[data-portable-ui-id="${id}"]`;
try {
  let page = await browser.newPage({viewport: {width: 1280, height: 720}});
  const installFault = page => page.addInitScript(() => {
    const clear = CanvasRenderingContext2D.prototype.clearRect;
    CanvasRenderingContext2D.prototype.clearRect = function (...args) {
      if (window.__u5FailPaint && this.canvas.classList.contains("portable-ui-canvas")) {
        window.__u5FailPaint = false;
        throw Error("Injected shared UI paint failure");
      }
      return clear.apply(this, args);
    };
  });
  await installFault(page);
  const snapshot = () => page.evaluate(() => ({
    submissions: window.__portableUiSubmissions.length,
    battle: window.__portableUiFaults.submissions,
    writes: structuredClone(window.__portableUiWrites),
    storage: Object.entries(localStorage).sort(([a], [b]) => a.localeCompare(b)),
  }));
  const center = async locator => {
    const box = await locator.boundingBox();
    assert.ok(box, "Control has a visible hit area");
    return {x: box.x + box.width / 2, y: box.y + box.height / 2};
  };
  const interrupt = async (pressed, fallback, area) => {
    const p = await center(pressed);
    await page.mouse.move(p.x, p.y);
    await page.mouse.down();
    // Change only the surface snapshot. Real window resizing can be rejected
    // by Chromium when the host window is maximized or fullscreen.
    await pressed.evaluate(button => {
      const surface = button.closest(".portable-ui-surface");
      if (!surface) throw Error("Portable surface is unavailable");
      const inset = parseFloat(getComputedStyle(surface).paddingLeft) || 0;
      window.__u5FailPaint = true;
      surface.style.paddingLeft = `${inset + 1}px`;
      window.dispatchEvent(new Event("resize"));
      if (window.__u5FailPaint) throw Error("Shared surface did not repaint");
    });
    const notice = page.locator("#portable-ui-fallback");
    await notice.waitFor({state: "visible", timeout: 15000});
    assert.equal(await notice.getAttribute("data-area"), area);
    await fallback.waitFor({state: "visible"});
    await fallback.scrollIntoViewIfNeeded();
    const q = await center(fallback);
    await page.mouse.move(q.x, q.y);
    await page.mouse.up();
  };
  await page.goto(server.url);
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 90000});
  const beforeStartup = await snapshot();
  await interrupt(page.locator(control("startup:start_flow")), page.locator("#start"), "startup");
  assert.deepEqual(await snapshot(), beforeStartup, "Interrupted startup must not submit or change a profile");
  assert.equal(await page.locator("#start-screen").isVisible(), true);
  await page.locator("#start").click();
  await page.locator("#drifter-options button").first().click();
  await page.locator(control("context:enter_encounter")).waitFor({timeout: 45000});
  assert.equal(await page.locator("#portable-ui-fallback").isVisible(), false,
    "A healthy shared overworld clears the startup notice");
  await page.locator(control("context:enter_encounter")).click();
  await page.locator(control("battle:move")).waitFor({timeout: 45000});
  const beforeBattle = await snapshot();
  const legacy = key => page.locator(`#woodland-battle [data-choice="${key}"]`);
  await interrupt(page.locator(control("battle:move")), legacy("defend"), "combat");
  assert.deepEqual(await snapshot(), beforeBattle, "Interrupted combat must not submit or change a profile");
  await legacy("move").click();
  await legacy("back").click();
  assert.deepEqual(await snapshot(), beforeBattle, "Compatibility navigation must not submit combat");
  await legacy("defend").click();
  await page.waitForFunction(n => window.__portableUiFaults.submissions === n + 1,
    beforeBattle.battle, {timeout: 15000});
  await page.waitForTimeout(500);
  assert.equal((await snapshot()).battle, beforeBattle.battle + 1, "The deliberate action submits once");
  const skip = legacy("skip");
  if (await skip.isVisible()) await skip.click();
  await legacy("classic").waitFor({timeout: 30000});
  await legacy("classic").click();
  await page.locator("#battle-screen").waitFor({state: "visible"});
  assert.equal(await page.locator("#portable-ui-fallback").isVisible(), false,
    "Leaving the failed combat surface clears its notice");
  assert.equal((await snapshot()).battle, beforeBattle.battle + 1);

  // Joruun starts the isolated Hub fixture with an available authored story.
  page = await browser.newPage({viewport: {width: 1280, height: 720}});
  await installFault(page);
  await page.goto(server.url);
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 90000});
  await page.locator(control("startup:start_flow")).click();
  await page.locator(control("drifter:joruun")).click();
  await page.locator(control("startup:start")).click();
  const hub = page.locator("#route-panel .portable-ui-surface");
  await hub.waitFor({state: "visible", timeout: 45000});
  const story = page.locator('#overworld-options button[data-command*="open_reliquary_echo"]');
  const beforeHub = await snapshot();
  await interrupt(hub.locator("button:not([disabled])").first(), story, "overworld");
  assert.deepEqual(await snapshot(), beforeHub, "Interrupted overworld gesture must not submit");
  await story.click();
  const leave = page.getByRole("button", {name: "Leave Scene", exact: true});
  await leave.waitFor({state: "visible", timeout: 15000});
  assert.equal(await page.locator("#portable-ui-fallback").isVisible(), false,
    "An intentional story renderer must not show an overworld failure notice");
  await leave.click();
  await story.waitFor({state: "visible", timeout: 15000});
  const notice = page.locator("#portable-ui-fallback");
  await notice.waitFor({state: "visible", timeout: 15000});
  assert.equal(await notice.getAttribute("data-area"), "overworld",
    "Returning to the still-latched fallback restores its notice");
  const afterStory = await snapshot();
  assert.deepEqual(afterStory.writes, beforeHub.writes);
  assert.deepEqual(afterStory.storage, beforeHub.storage);
  console.log("DD_UI|U5_HANDOFF|PASS|startup,combat,story|pointer,notice,profile,exact-once,classic");
} finally {
  await browser.close();
  await server.close();
}
