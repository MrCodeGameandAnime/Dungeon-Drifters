import assert from "node:assert/strict";
import {mkdir} from "node:fs/promises";
import path from "node:path";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

const [site, output] = process.argv.slice(2);
assert.ok(site && output, "Usage: node portable_ui_viewport_proof.mjs <site> <capture-directory>");
await mkdir(output, {recursive:true});
const server = await startProofServer(site);
const browser = await chromium.launch(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
  ? {executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH} : {});
const sizes = [[1280,720], [1280,800], [2048,922]];
try {
  for (const portable of [false, true]) {
    const context = await browser.newContext({viewport:{width:1280,height:720}, reducedMotion:"no-preference"});
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const url = new URL(server.url);
    if (!portable) url.searchParams.delete("portable_ui");
    await page.goto(url.href);
    await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:90000});
    for (const [width,height] of sizes) {
      await page.setViewportSize({width,height});
      const label = (portable ? "portable" : "reference") + "-" + width + "x" + height;
      const control = id => page.locator(`.portable-startup-host [data-portable-ui-id="${id}"]`);
      await page.screenshot({path:path.join(output, label + "-title.png")});
      if (portable) await control("startup:start_flow").click();
      else await page.getByRole("button", {name:"Start",exact:true}).click();
      const portal = page.locator("#selection-portal");
      await portal.waitFor({state:"visible"});
      await page.waitForFunction(() => document.querySelectorAll(
        "#selection-portal .woodland-layer img").length >= 2);
      const animation = () => page.evaluate(() => ["portal-current", "portal-motes"].map(clip =>
        document.querySelector(`#selection-portal [data-clip="${clip}"] img`)?.style.transform));
      const first = await animation();
      assert.ok(first.every(Boolean), "both authored portal layers must be present");
      await page.screenshot({path:path.join(output, label + "-selection-a.png")});
      await page.waitForFunction(previous => {
        return ["portal-current", "portal-motes"].every((clip, index) => {
          const image = document.querySelector(`#selection-portal [data-clip="${clip}"] img`);
          return image && image.style.transform !== previous[index];
        });
      }, first);
      await page.screenshot({path:path.join(output, label + "-selection-b.png")});
      if (width === 2048) {
        const edges = await portal.locator(".woodland-bleed").evaluateAll(nodes =>
          nodes.map(node => { const r = node.getBoundingClientRect(); return {left:r.left,right:r.right}; }));
        const chamber = await portal.locator('[data-clip="portal-chamber"]').boundingBox();
        const host = await portal.boundingBox();
        assert.equal(edges.length, 2, "the full portal chamber must extend to both viewport edges");
        assert.ok(chamber && host && Math.abs(edges[0].right - chamber.x) < 2 &&
          Math.abs(edges[1].left - (chamber.x + chamber.width)) < 2 &&
          Math.abs(edges[0].left - host.x) < 2 &&
          Math.abs(edges[1].right - (host.x + host.width)) < 2, "bleed must meet the scene and viewport edges");
        await page.emulateMedia({reducedMotion:"reduce"});
        const still = portal.locator('[data-clip="portal-master"] img');
        await still.waitFor({state:"visible"});
        assert.equal(await portal.locator('[data-clip="portal-current"]').count(), 0);
        const pose = await still.evaluate(image => image.style.transform);
        await page.waitForTimeout(250);
        assert.equal(await still.evaluate(image => image.style.transform), pose);
        await page.emulateMedia({reducedMotion:"no-preference"});
        await portal.locator('[data-clip="portal-current"] img').waitFor({state:"visible"});
      }
      if (portable) {
        for (const id of ["branoc","azhvielle","zhaivra","joruun"]) {
          const card = control("drifter:" + id);
          const bounds = await card.boundingBox();
          assert.ok(bounds && bounds.x >= 0 && bounds.y >= 0 &&
            bounds.x + bounds.width <= width && bounds.y + bounds.height <= height);
          await card.click();
          assert.equal(await card.getAttribute("aria-pressed"), "true");
        }
        await control("startup:cancel_new").click();
      } else {
        await page.reload();
        await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:90000});
      }
    }
    assert.deepEqual(errors, []);
    await context.close();
  }
  console.log("DD_UI|VIEWPORT|PASS|reference,portable,16:9,16:10,20:9,animated-portal");
} finally {
  await browser.close();
  await server.close();
}
