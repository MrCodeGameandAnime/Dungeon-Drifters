import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const base = process.argv[2];
if (!base) throw new Error("Usage: node production_entry_smoke.mjs <built-site-url>");
const entry = new URL(base);
entry.search = "";
entry.hash = "";
const timeout = {timeout: 30000};
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
const browser = await chromium.launch(executablePath ? {executablePath} : {});
const profileKey = "dungeon-drifters.profile.v1.d4d4d4d4-0000-4000-8000-000000000001";

async function boot(page, url = entry) {
  await page.goto(url.href, {waitUntil: "domcontentloaded"});
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 120000});
}

async function start(page, touch = false) {
  const button = page.getByRole("button", {name: "Start", exact: true});
  if (touch) await button.tap();
  else await button.click();
}

async function choose(page, id, touch = false) {
  const card = page.locator(`#drifter-options [data-drifter-id="${id}"]`);
  if (touch) await card.tap();
  else await card.click();
  await page.locator("#overworld-screen[data-woodland-main]").waitFor(timeout);
}

async function winOpening(page) {
  await page.getByRole("button", {name: "Enter Battle", exact: true}).click();
  const battle = page.locator("#woodland-battle");
  const controls = battle.locator(".woodland-controls");
  await page.locator('#woodland-battle[data-stage="commands"]').waitFor(timeout);
  for (let turn = 0; turn < 20 && !await battle.isHidden(); turn++) {
    await controls.getByRole("button", {name: "Attack", exact: true}).click();
    await controls.locator("button[data-actor]:not(:disabled)").first().click();
    await controls.getByRole("button", {name: "Crestgrave Reaping", exact: true}).click();
    await page.waitForFunction(() => {
      const host = document.querySelector("#woodland-battle");
      return host.hidden || host.dataset.stage === "commands";
    }, null, timeout);
  }
  assert.ok(await battle.isHidden(), "Opening battle did not finish");
  await page.locator("#overworld-screen[data-woodland-main]").waitFor(timeout);
}

async function mapRoundTrip(page, touch = false) {
  const mapButton = page.locator("#woodland-overworld-bar").getByRole("button", {name: "Map", exact: true});
  if (touch) await mapButton.tap();
  else await mapButton.press("Enter");
  const map = page.locator("#parchment-map");
  await map.waitFor(timeout);
  if (touch) await map.getByRole("button", {name: "Close Map"}).tap();
  else await page.keyboard.press("Escape");
  await map.waitFor({state: "hidden", ...timeout});
}

try {
  const desktop = await browser.newContext({viewport: {width: 1440, height: 900}, reducedMotion: "reduce"});
  const page = await desktop.newPage();
  await boot(page);
  assert.equal(new URL(page.url()).search, "");
  assert.ok(await page.getByRole("link", {name: "Classic presentation"}).isVisible());
  await start(page);
  await page.locator("#app[data-graphical-selection] #selection-screen").waitFor(timeout);
  await choose(page, "branoc");
  await page.evaluate(async () => { if (document.fullscreenElement) await document.exitFullscreen(); });
  await mapRoundTrip(page);
  await winOpening(page);
  await page.waitForFunction(() => document.querySelector("#location-label").textContent.trim() === "Goblin Pair", null, timeout);
  await page.locator("#woodland-overworld-bar").getByRole("button", {name: "Options", exact: true}).click();
  const options = page.getByRole("dialog", {name: "Options", exact: true});
  await options.getByRole("button", {name: "Save", exact: true}).click();
  await options.getByText("Game saved.", {exact: true}).waitFor(timeout);
  await options.getByRole("button", {name: "Close", exact: true}).click();
  assert.ok(await page.evaluate(() => Object.keys(localStorage).some(key => key.startsWith("dungeon-drifters.profile.v1."))));
  await page.reload({waitUntil: "domcontentloaded"});
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 120000});
  await start(page);
  await page.locator("#continue-saved-game").click();
  await page.locator("#overworld-screen[data-woodland-main]").waitFor(timeout);
  assert.equal(await page.locator("#location-label").innerText(), "Goblin Pair");
  console.log("M9_ENTRY|DEFAULT_DESKTOP_COMBAT_SAVE_CONTINUE|PASS");

  await page.goto(entry.href, {waitUntil: "domcontentloaded"});
  await page.getByRole("link", {name: "Classic presentation"}).click();
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 120000});
  assert.equal(new URL(page.url()).searchParams.get("graphics"), "classic");
  assert.ok(await page.getByRole("link", {name: "Graphical presentation"}).isVisible());
  await start(page);
  await page.locator("#continue-saved-game").click();
  await page.locator("#overworld-screen:visible").waitFor(timeout);
  assert.equal(await page.locator("#overworld-screen[data-woodland-main]").count(), 0);
  assert.equal(await page.locator("#location-label").innerText(), "Goblin Pair");
  console.log("M9_ENTRY|DISCOVERABLE_CLASSIC_CONTINUE|PASS");
  await desktop.close();

  const mobile = await browser.newContext({
    viewport: {width: 844, height: 390}, isMobile: true, hasTouch: true,
    deviceScaleFactor: 2, reducedMotion: "reduce",
  });
  const touch = await mobile.newPage();
  await boot(touch);
  await start(touch, true);
  await choose(touch, "azhvielle", true);
  await touch.evaluate(async () => { if (document.fullscreenElement) await document.exitFullscreen(); });
  await mapRoundTrip(touch, true);
  await touch.locator("#woodland-overworld-bar").getByRole("button", {name: "Options", exact: true}).tap();
  const touchOptions = touch.getByRole("dialog", {name: "Options", exact: true});
  await touchOptions.getByRole("button", {name: "Fullscreen", exact: true}).tap();
  await touch.waitForFunction(() => Boolean(document.fullscreenElement), null, timeout);
  await touchOptions.getByRole("button", {name: "Close", exact: true}).tap();
  await mapRoundTrip(touch, true);
  console.log("M9_ENTRY|DEFAULT_LANDSCAPE_TOUCH_FULLSCREEN|PASS");
  await mobile.close();

  const config = await browser.newPage();
  await config.route("**/pyodide.js", route => route.fulfill({
    contentType: "application/javascript", body: "window.loadPyodide = () => new Promise(() => {});",
  }));
  for (const [query, graphicalOptions, graphicalSelection] of [
    ["graphics=approach", true, true], ["graphics=woodland", true, true],
    ["graphics=classic", false, false], ["overworld=classic", true, false],
  ]) {
    const url = new URL(entry);
    url.search = query;
    await config.goto(url.href, {waitUntil: "domcontentloaded"});
    const app = config.locator("#app");
    assert.equal(await app.getAttribute("data-graphical-options") !== null, graphicalOptions, query);
    assert.equal(await app.getAttribute("data-graphical-selection") !== null, graphicalSelection, query);
  }
  await config.close();
  console.log("M9_ENTRY|PREVIEW_AND_CLASSIC_OVERRIDES|PASS");

  const fixture = fileURLToPath(new URL("../web_tests/m5_browser_save_fixtures.py", import.meta.url));
  const envelope = JSON.parse(execFileSync(process.env.DD_TEST_PYTHON ?? "python", [fixture], {
    encoding: "utf8", maxBuffer: 1024 * 1024,
  })).outing;
  const fallback = await browser.newContext({viewport: {width: 1440, height: 900}, reducedMotion: "reduce"});
  await fallback.addInitScript(({key, value}) => localStorage.setItem(key, value), {key: profileKey, value: envelope});
  const later = await fallback.newPage();
  await boot(later);
  await start(later);
  await later.locator("#continue-saved-game").click();
  await later.locator("#overworld-screen:visible").waitFor(timeout);
  assert.equal(await later.locator("#location-label").innerText(), "Pre-Boss Rest");
  assert.equal(await later.locator("#overworld-screen[data-woodland-main]").count(), 0);
  await later.locator("#overworld-options").getByRole("button", {name: "Recover", exact: true}).click();
  await later.locator("#overworld-options").getByRole("button", {name: "Choose Boss Helper"}).click();
  await later.locator("#boss-helper-choices button").first().click();
  await later.locator("#route-actions").getByRole("button", {name: "Continue Without Rest"}).click();
  await later.locator("#route-actions").getByRole("button", {name: "Enter Battle"}).click();
  await later.locator("#battle-screen:visible").waitFor(timeout);
  assert.ok(await later.locator("#woodland-battle").isHidden());
  console.log("M9_ENTRY|UNSUPPORTED_ROUTE_CLASSIC_FALLBACK|PASS");
  await fallback.close();
} finally {
  await browser.close();
}
