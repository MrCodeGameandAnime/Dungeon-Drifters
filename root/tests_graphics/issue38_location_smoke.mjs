import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {mkdir} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const [base, evidence] = process.argv.slice(2);
if (!base) throw new Error("Usage: node issue38_location_smoke.mjs <built-site-url> [evidence]");
if (evidence) await mkdir(evidence, {recursive:true});
const fixturePath = fileURLToPath(new URL("./issue38_location_fixtures.py", import.meta.url));
const python = process.env.DD_TEST_PYTHON ?? "python";
const fixtures = JSON.parse(execFileSync(python, [fixturePath], {encoding:"utf8"}));
const browserPath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
const browser = await chromium.launch(browserPath ? {executablePath:browserPath} : {});
const url = new URL(base);
url.searchParams.set("graphics", "approach");
const timeout = {timeout:60000};

async function bootAndContinue(page) {
  await page.goto(url.href, {waitUntil:"domcontentloaded"});
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:120000});
  await page.getByRole("button", {name:"Start", exact:true}).click(timeout);
  await page.getByRole("button", {name:"Continue", exact:true}).click(timeout);
  await page.locator("#overworld-screen:visible").waitFor(timeout);
}

async function verifyLocation(page, location, device, captureName) {
  const scene = page.locator(`.woodland-route-scene [data-scene="${location.scene_id}"]`);
  await scene.locator(".woodland-layer").first().waitFor(timeout);
  await page.waitForFunction(sceneId => {
    const frames = [...document.querySelectorAll(".woodland-route-scene [data-scene]")];
    if (frames.length !== 1 || frames[0].dataset.scene !== sceneId) return false;
    const image = frames[0].querySelector(".woodland-layer img");
    return image?.complete && image.naturalWidth > 0;
  }, location.scene_id, timeout);
  assert.equal(await page.locator("#location-label").innerText(), location.location_label);
  if (location.scene_id.endsWith("-rest")) {
    for (const clip of ["cflame", "csmoke", "cembers"]) {
      const image = scene.locator('[data-clip="' + clip + '"] img');
      await image.waitFor(timeout);
      const frame = await image.evaluate(node => node.style.transform);
      await page.waitForFunction(({id, clip, frame}) => {
        const image = document.querySelector('[data-scene="' + id + '"] [data-clip="' + clip + '"] img');
        return image && image.style.transform !== frame;
      }, {id:location.scene_id, clip, frame}, timeout);
    }
    const bar = page.locator("#woodland-overworld-bar");
    const rest = bar.getByRole("button", {name:"Rest", exact:true});
    await rest.waitFor(timeout);
    assert.ok(await rest.evaluate(button => {
      const rect = button.getBoundingClientRect();
      return rect.top >= 0 && rect.bottom <= innerHeight &&
        button.contains(document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2));
    }), "Rest is available inside the initial viewport");
  }
  if (evidence && captureName) {
    await page.screenshot({
      path:path.join(evidence, captureName + ".jpg"),
      type:"jpeg",
      quality:75,
    });
  }
  console.log(`ISSUE38|${location.route_node_id}|${device}|PASS`);
}

try {
  const mobileNodes = new Set([
    "surface_rest_after_warrior_solo",
    "surface_rest_after_shaman_pair",
    "surface_rest_before_goblin_lord",
    "surface_dungeon_entrance",
  ]);
  for (const location of fixtures.locations) {
    for (const device of ["desktop", ...(mobileNodes.has(location.route_node_id) ? ["mobile-landscape"] : [])]) {
      const settings = device === "desktop"
        ? {viewport:{width:1440,height:900}}
        : {viewport:{width:667,height:375}, isMobile:true, hasTouch:true, deviceScaleFactor:2};
      const context = await browser.newContext(settings);
      const page = await context.newPage();
      await page.addInitScript(({key, value}) => {
        if (location.origin !== "null") localStorage.setItem(key, value);
      }, {key:location.key, value:location.value});
      await bootAndContinue(page);
      assert.equal(await page.locator("#screen-badge").innerText(), location.screen.toUpperCase());
      await verifyLocation(page, location, device, `${location.route_node_id}-${device}-continue`);

      await page.reload({waitUntil:"domcontentloaded"});
      await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:120000});
      await page.getByRole("button", {name:"Start", exact:true}).click(timeout);
      await page.getByRole("button", {name:"Continue", exact:true}).click(timeout);
      await page.locator("#overworld-screen:visible").waitFor(timeout);
      assert.equal(await page.locator("#screen-badge").innerText(), location.screen.toUpperCase());
      await verifyLocation(page, location, device, null);
      await context.close();
    }
  }
  const classic = fixtures.locations[0];
  const classicContext = await browser.newContext({viewport:{width:1440,height:900}});
  const classicPage = await classicContext.newPage();
  url.searchParams.set("overworld", "classic");
  await classicPage.addInitScript(({key, value}) => {
    if (location.origin !== "null") localStorage.setItem(key, value);
  }, {key:classic.key, value:classic.value});
  await bootAndContinue(classicPage);
  assert.equal(await classicPage.locator("#location-label").innerText(), classic.location_label);
  assert.equal(await classicPage.locator(".woodland-route-scene").count(), 0);
  console.log("ISSUE38|CLASSIC_REST_FALLBACK|PASS");
  await classicContext.close();
  console.log("M9|ISSUE38|STANDALONE_RESTS_CONTINUE_RELOAD_AND_HUB|PASS");
} finally {
  await browser.close();
}
