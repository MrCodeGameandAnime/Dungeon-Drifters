
import assert from "node:assert/strict";
import path from "node:path";
import {mkdir} from "node:fs/promises";
import {chromium} from "playwright";
import {diagnostics} from "./diagnostics.mjs";

const [base, evidence] = process.argv.slice(2);
if (!base) throw new Error("Usage: node responsive_viewport.mjs <built-site-url> [evidence]");
if (evidence) await mkdir(evidence, {recursive:true});
const log = diagnostics(evidence);
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
const browser = await chromium.launch(executablePath ? {executablePath} : {});
const timeout = {timeout:30000};
const desktopSizes = [[1920,1080],[2560,1440],[3440,1440],[1440,900]];
const landscapeSizes = [[844,390],[667,375],[960,432]];

async function verifyViewport(page, selector) {
  await page.locator(selector).waitFor(timeout);
  return page.locator(selector).evaluate(frame => {
    const rect = frame.getBoundingClientRect();
    const header = document.querySelector("#app > .app-header");
    const world = frame.querySelector(".woodland-world");
    return {
      edges: [rect.left, rect.top, innerWidth - rect.right, innerHeight - rect.bottom],
      classicHeaderVisible: header.getClientRects().length > 0,
      horizontalOverflow: document.documentElement.scrollWidth > innerWidth,
      world: world && {
        heightGap: rect.height - world.getBoundingClientRect().height,
        horizontal: world.getBoundingClientRect().width / 1920,
        vertical: world.getBoundingClientRect().height / 1080,
      },
    };
  });
}

function assertEdgeToEdge(layout, selector) {
  assert.ok(layout.edges.every(edge => Math.abs(edge) <= 1),
    `${selector} should reach all four viewport edges. Edge gaps: ${layout.edges.join(", ")}`);
  assert.equal(layout.classicHeaderVisible, false, "Classic header should not occupy the graphical viewport");
  assert.equal(layout.horizontalOverflow, false);
}

async function verifyProjection(page, selector) {
  await page.waitForFunction(selector => {
    const frame = document.querySelector(selector);
    const world = frame?.querySelector(".woodland-world");
    return world && Math.abs(frame.getBoundingClientRect().bottom - innerHeight) <= 1 &&
      Math.abs(world.getBoundingClientRect().width -
      Math.min(frame.clientWidth / .9, frame.clientHeight * 16 / 9)) < 2;
  }, selector, timeout);
  const layout = await verifyViewport(page, selector);
  assertEdgeToEdge(layout, selector);
  assert.ok(Math.abs(layout.world.heightGap) <= 1, "The scene should reach the top and bottom");
  assert.ok(Math.abs(layout.world.horizontal - layout.world.vertical) < .002, "The scene should scale uniformly");
}

async function open(page, touch) {
  await page.route("**/python/dd_bridge.py", async route => {
    const response = await route.fetch();
    // Guarantee authoritatively offered Super for the release layout regression.
    const fixture = "\n_m9_original = BrowserRuntime.start_game\n" +
      "def _m9_full_super(self, drifter_id='branoc'):\n" +
      "    _m9_original(self, drifter_id)\n" +
      "    self._game.player_state.super_resource.gain(100)\n" +
      "    return self.current_view()\nBrowserRuntime.start_game = _m9_full_super\n";
    await route.fulfill({response, body:(await response.text()) + fixture});
  });
  await page.goto(base, {waitUntil:"domcontentloaded"});
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:120000});
  await page.getByRole("button",{name:"Start",exact:true}).click(timeout);
  const selection = "#selection-screen .selection-content";
  const layout = await verifyViewport(page, selection);
  assertEdgeToEdge(layout, selection);
  if (evidence) await page.screenshot({path:path.join(evidence, touch ? "selection-mobile.png" : "selection-desktop.png")});
  const drifter = page.locator('#drifter-options [data-drifter-id="branoc"]');
  if (touch) await drifter.tap(timeout);
  else await drifter.press("Enter",timeout);
  const exploration = '[data-woodland-main] .woodland-exploration-scene .woodland-viewport';
  await verifyProjection(page, exploration);
  return exploration;
}

async function matrix(page, sizes, scope) {
  await page.evaluate(async () => {
    if (document.fullscreenElement) await document.exitFullscreen();
  });
  await page.waitForFunction(() => !document.fullscreenElement, null, timeout);
  for (const [width,height] of sizes) {
    await page.setViewportSize({width,height});
    await verifyProjection(page, scope);
    if (evidence) await page.screenshot({path:path.join(evidence, "viewport-" + width + "x" + height + ".png")});
    console.log("M9|RESPONSIVE|" + width + "x" + height + "|PASS");
  }
}

try {
  const desktop = await browser.newPage({viewport:{width:1440,height:900},reducedMotion:"reduce"});
  log.watch(desktop, "desktop");
  const exploration = await open(desktop,false);
  await matrix(desktop, desktopSizes, exploration);
  const opts = desktop.locator("#woodland-overworld-bar").getByRole("button",{name:"Options",exact:true});
  await opts.click(timeout);
  const settings = desktop.getByRole("dialog",{name:"Options",exact:true});
  for (const expected of [false,true,false]) {
    const current = await desktop.evaluate(() => Boolean(document.fullscreenElement));
    if (expected !== current) {
      await settings.getByRole("button",{name:expected ? "Fullscreen" : "Exit fullscreen",exact:true}).click(timeout);
    }
    await desktop.waitForFunction(state => Boolean(document.fullscreenElement) === state, expected, timeout);
    await verifyProjection(desktop, exploration);
  }
  await settings.getByRole("button",{name:"Close",exact:true}).click(timeout);
  await desktop.close();

  const mobile = await browser.newPage({viewport:{width:844,height:390},hasTouch:true,isMobile:true,reducedMotion:"reduce"});
  log.watch(mobile, "mobile");
  await open(mobile,true);
  await mobile.getByRole("button",{name:"Enter Battle",exact:true}).tap(timeout);
  await mobile.locator('#woodland-battle[data-stage="commands"]').waitFor(timeout);
  const combat = "#woodland-battle .woodland-viewport";
  await matrix(mobile, landscapeSizes, combat);
  await mobile.setViewportSize({width:844,height:390});
  await mobile.locator(".woodland-controls").getByRole("button",{name:"Attack",exact:true}).tap(timeout);
  const targetId = await mobile.locator(".woodland-controls").getByRole("button",{name:"Goblin",exact:true})
    .getAttribute("data-actor");
  assert.ok(targetId, "The target rail identifies the offered Goblin");
  const marker = mobile.locator(`.woodland-markers .woodland-target-body[data-actor="${targetId}"]`);
  await marker.waitFor(timeout);
  const hitGeometry = await marker.evaluate(button => {
    const viewport = button.closest(".woodland-viewport");
    const world = viewport.querySelector(".woodland-world").getBoundingClientRect();
    const pos = button.getBoundingClientRect();
    const fraction = Number.parseFloat(button.style.left) / 100;
    const hit = document.elementFromPoint(pos.left + pos.width / 2, pos.top + pos.height / 2);
    return {aligned: Math.abs(pos.left - world.left - fraction * world.width) < 2,
      reachable: button.contains(hit), hit: hit?.className,
      rect: [pos.left, pos.top, pos.width, pos.height]};
  });
  assert.ok(hitGeometry.aligned && hitGeometry.reachable, JSON.stringify(hitGeometry));
  await marker.tap(timeout);
  const control = mobile.locator(".woodland-controls").getByRole("button",{name:"Activate Super",exact:true});
  await control.waitFor(timeout);
  const eligibility = await mobile.evaluate(() => window.DDCombatOperations.getEligibility());
  assert.ok(eligibility.offers.some(offer => offer.resource_type === "super" && offer.enabled),
    "The full-Super fixture must supply an enabled Super offer");
  assert.equal(await control.isEnabled(),true);

  for (const [width,height] of landscapeSizes) {
    await mobile.setViewportSize({width,height});
    assert.ok(await control.evaluate(button => {
      const rect = button.getBoundingClientRect();
      const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
      return rect.top >= 0 && rect.bottom <= innerHeight && rect.height >= 43 && button.contains(hit)
        && document.scrollingElement.scrollTop === 0;
    }), "Super must be visible and touch-ready without scrolling at " + width + "x" + height);
  }
  if (evidence) await mobile.screenshot({path:path.join(evidence,"super-touch-ready.png")});
  await control.tap(timeout);
  const move = mobile.locator(".woodland-controls").getByRole("button",{name:"Third Gate Obsequy",exact:true});
  await move.tap(timeout);
  await mobile.waitForFunction(() => {
    const battle = document.querySelector("#woodland-battle");
    return battle.hidden || battle.dataset.stage === "commands";
  }, null, timeout);
  console.log("M9|ISSUE49|VISIBLE_AND_TOUCH_ACTIVATABLE|PASS");
  await log.save();
} catch (error) {
  await log.save(error);
  throw error;
} finally {
  await browser.close();
}
