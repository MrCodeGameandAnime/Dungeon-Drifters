
import assert from "node:assert/strict";
import {readFile, mkdir} from "node:fs/promises";
import path from "node:path";
import {chromium} from "playwright";
import {diagnostics} from "./diagnostics.mjs";

const base = process.argv[2];
if (!base) throw new Error("Usage: node presentation_startup.mjs <built-site-url> [evidence]");
const evidence = process.argv[3];
if (evidence) await mkdir(evidence, {recursive: true});
const log = diagnostics(evidence);
const catalog = JSON.parse(await readFile(new URL("../web/play/woodland/catalog.json", import.meta.url), "utf8"));
const drifters = ["branoc", "azhvielle", "zhaivra", "joruun"];
const profileKey = "dungeon-drifters.profile.v1.d4d4d4d4-0000-4000-8000-000000000001";
const timeout = {timeout: 30000};
const preview = new URL(base);
preview.searchParams.set("graphics", "woodland");
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
const browser = await chromium.launch(executablePath ? {executablePath} : {});

const options = page => page.getByRole("dialog", {name:"Options", exact:true});
const command = (page, name) => page.locator("#woodland-overworld-bar")
  .getByRole("button", {name, exact:true});
const screenshot = (page, name) => evidence
  ? page.screenshot({path:path.join(evidence, name + ".png")}) : undefined;

async function boot(page, url = preview) {
  await page.goto(url.href, {waitUntil:"domcontentloaded"});
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:120000});
  await page.getByRole("button", {name:"Start",exact:true}).click(timeout);
}

async function holdIdleSheet(page, drifter) {
  const file = catalog.clips[catalog.actors[drifter].idle].path;
  const matches = url => decodeURIComponent(url.pathname).endsWith("/assets/woodland/" + file);
  let release;
  const hold = new Promise(resolve => { release = resolve; });
  await page.route(matches, async route => {
    await hold;
    await route.continue();
  }, {times:1});
  return {matches, release};
}

async function watchReveal(page) {
  await page.evaluate(() => {
    const frames = [];
    const sample = () => {
      const world = document.querySelector("#overworld-screen");
      if (!world.hidden && getComputedStyle(world).visibility === "visible") {
        const sampleMode = world.hasAttribute("data-woodland-main") ? "graphics" : "classic";
        if (frames.at(-1) !== sampleMode) frames.push(sampleMode);
      }
      window.presentationProbe.frame = requestAnimationFrame(sample);
    };
    window.presentationProbe = {frames, frame: requestAnimationFrame(sample)};
  });
}

async function verifyReveal(page, drifter, activate, label, capture = false) {
  const held = await holdIdleSheet(page, drifter);
  await watchReveal(page);
  try {
    await Promise.all([
      page.waitForRequest(request => held.matches(new URL(request.url())), timeout),
      activate(),
    ]);
    const world = page.locator("#overworld-screen");
    assert.equal(await world.isVisible(), false, "The overworld must remain hidden while its sprite is pending");
    await page.locator("#woodland-preparation").waitFor(timeout);
    assert.equal(await page.locator("#selection-portal .woodland-world").count(), 0);
    assert.ok(!(await page.locator("#battle-screen").isVisible()));
    assert.ok(!(await world.evaluate(element => element.hasAttribute("data-woodland-main"))));
    if (capture) await screenshot(page, label + "-preparing");
  } finally {
    held.release();
  }
  await page.locator('#overworld-screen[data-woodland-main] [data-layer="explorer"][data-clip="' +
    catalog.actors[drifter].idle + '"]').waitFor(timeout);
  await command(page, "Enter Battle").waitFor(timeout);
  assert.equal(await page.locator("#woodland-preparation").isVisible(), false);
  await page.waitForFunction(() => window.presentationProbe.frames.at(-1) === "graphics", null, timeout);
  assert.deepEqual(await page.evaluate(() => {
    const probe = window.presentationProbe;
    cancelAnimationFrame(probe.frame);
    return probe.frames;
  }), ["graphics"], "Classic appeared in a rendered frame");
  if (capture) await screenshot(page, label + "-ready");
  console.log("PRESENTATION|" + label + "|PASS");
}

async function checkSelectionViewport(page, device) {
  const selection = page.locator("#selection-screen");
  const cards = selection.locator("button[data-drifter-id]");
  await selection.waitFor(timeout);
  assert.equal(await cards.count(), drifters.length);
  await page.waitForFunction(() =>
    [...document.querySelectorAll("#drifter-options img")].every(image => image.complete && image.naturalWidth),
    null, timeout);
  const viewport = selection.locator(".selection-content");
  const frame = await viewport.boundingBox();
  const allocated = await selection.boundingBox();
  assert.ok(Math.abs(frame.width - allocated.width) < 1);
  assert.ok(Math.abs(frame.height - allocated.height) < 1);
  const bounds = await Promise.all((await cards.all()).map(card => card.boundingBox()));
  for (const card of bounds) {
    assert.ok(card.x >= frame.x && card.x + card.width <= frame.x + frame.width);
    assert.ok(card.y >= frame.y && card.y + card.height <= frame.y + frame.height);
    assert.ok(Math.abs(card.y - bounds[0].y) < 1, "Landscape shows all four Drifters in one row");
  }
  const trigger = selection.getByRole("button", {name:"Options",exact:true});
  assert.equal(await page.getByRole("button", {name:"Options",exact:true}).count(), 1);
  await trigger.press("Enter");
  const dialog = options(page);
  await dialog.waitFor(timeout);
  assert.deepEqual(await viewport.boundingBox(), frame);
  await page.keyboard.press("Escape");
  await dialog.waitFor({state:"hidden", ...timeout});
  assert.ok(await trigger.evaluate(button => button === document.activeElement));
  const portal = selection.locator("#selection-portal");
  const current = portal.locator('[data-layer="portal-current"] img');
  await current.waitFor(timeout);
  await portal.locator('[data-layer="portal-motes"] img').waitFor(timeout);
  const frameOffset = await current.evaluate(image => image.style.transform);
  await page.waitForFunction(offset => document.querySelector(
    '#selection-portal [data-layer="portal-current"] img')?.style.transform !== offset, frameOffset, timeout);
  await screenshot(page, device + "-drifter-selection");
  if (device === "desktop") {
    await page.emulateMedia({reducedMotion:"reduce"});
    const still = portal.locator('[data-layer="portal-master"] img');
    await still.waitFor(timeout);
    assert.equal(await portal.locator('[data-layer="portal-current"], [data-layer="portal-motes"]').count(), 0);
    assert.ok(await still.evaluate(image => image.complete && image.naturalWidth > 0));
    const pose = await still.evaluate(image => image.style.transform);
    await page.waitForTimeout(250);
    assert.equal(await still.evaluate(image => image.style.transform), pose, "Reduced motion keeps the portal still");
    await page.emulateMedia({reducedMotion:"no-preference"});
    await current.waitFor(timeout);
  }
  return frame;
}

async function restart(page) {
  await command(page, "Options").click(timeout);
  await options(page).getByRole("button", {name:"Restart",exact:true}).click(timeout);
  const selection = page.locator("#selection-screen");
  const confirmation = page.locator("#save-replacement-dialog");
  await page.locator("#selection-screen:visible, #save-replacement-dialog[open]").waitFor(timeout);
  if (await confirmation.isVisible()) await page.locator("#confirm-new-game").click(timeout);
  await selection.waitFor(timeout);
}

async function save(page) {
  await command(page, "Options").click(timeout);
  const dialog = options(page);
  await dialog.getByRole("button", {name:"Save",exact:true}).click(timeout);
  await dialog.getByText("Game saved.", {exact:true}).waitFor(timeout);
  await dialog.getByRole("button", {name:"Close",exact:true}).click(timeout);
  await dialog.waitFor({state:"hidden", ...timeout});
  const envelope = await page.evaluate(key => localStorage.getItem(key), profileKey);
  assert.ok(envelope);
  return envelope;
}

try {
  for (const [device, settings] of [
    ["desktop", {viewport:{width:1440,height:900}}],
    ["mobile", {viewport:{width:667,height:375}, isMobile:true, hasTouch:true}],
  ]) {
    const context = await browser.newContext(settings);
    const page = await context.newPage();
    log.watch(page, device);
    await boot(page);
    const selectionFrame = await checkSelectionViewport(page, device);
    let branocSave;
    for (const drifter of drifters) {
      if (drifter !== "branoc") await restart(page);
      const picker = page.locator('#drifter-options [data-drifter-id="' + drifter + '"]');
      await verifyReveal(page, drifter, () =>
        device === "mobile" ? picker.tap(timeout) :
          drifter === "branoc" ? picker.press("Enter") : picker.click(timeout),
        device + "-" + (drifter === "branoc" ? "selection-" : "restart-") + drifter,
        drifter === "branoc");
      if (drifter === "branoc") {
        const overworldFrame = await page.locator("#route-panel").boundingBox();
        for (const dimension of ["x", "y", "width", "height"]) {
          assert.ok(Math.abs(selectionFrame[dimension] - overworldFrame[dimension]) < 1.5,
            "Selection and overworld must share viewport geometry");
        }
        branocSave = await save(page);
      }
    }
    await save(page);
    await boot(page);
    await verifyReveal(page, "joruun", () => page.locator("#continue-saved-game").click(timeout),
      device + "-continue");
    await page.evaluate(({key, envelope}) => localStorage.setItem(key, envelope),
      {key:profileKey, envelope:branocSave});
    await command(page, "Options").click(timeout);
    const dialog = options(page);
    await dialog.getByRole("button", {name:"Load",exact:true}).click(timeout);
    await verifyReveal(page, "branoc", () => dialog.getByRole("button", {name:"Confirm",exact:true}).click(timeout),
      device + "-load");
    await context.close();
  }

  const classic = await browser.newPage();
  log.watch(classic, "classic");
  const classicUrl = new URL(preview);
  classicUrl.searchParams.set("overworld", "classic");
  await boot(classic, classicUrl);
  await classic.locator('#drifter-options [data-drifter-id="branoc"]').click(timeout);
  await classic.locator("#overworld-options").getByRole("button", {name:"Items", exact:true}).waitFor(timeout);
  assert.equal(await classic.locator("[data-woodland-main]").count(), 0);
  assert.equal(await classic.locator("#woodland-preparation").isVisible(), false);
  console.log("PRESENTATION|intentional-classic|PASS");
  await log.save();
} catch (error) {
  await log.save(error);
  throw error;
} finally {
  await browser.close();
}
