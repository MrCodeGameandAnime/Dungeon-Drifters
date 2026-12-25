import assert from "node:assert/strict";
import {mkdir, writeFile} from "node:fs/promises";
import path from "node:path";
import {chromium} from "playwright";

// Captures the deployed reference, not a recreation of its UI.
const [outputArg, revision] = process.argv.slice(2);
assert.ok(outputArg && /^[a-f0-9]{40}$/.test(revision ?? ""),
  "Usage: node portable_ui_reference.mjs <output-directory> <pages-source-sha>");
const output = path.resolve(outputArg);
await mkdir(output, {recursive:true});
const url = "https://mrcodegameandanime.github.io/Dungeon-Drifters/play/?graphics=approach";
const browser = await chromium.launch();
const results = [];

try {
  for (const [width, height] of [[1280, 720], [800, 450]]) {
    const page = await browser.newPage({viewport:{width, height}, deviceScaleFactor:1,
      locale:"en-US", reducedMotion:"reduce"});
    try {
      const response = await page.goto(url, {waitUntil:"domcontentloaded", timeout:60000});
      assert.equal(response.status(), 200);
      await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:180000});
      await page.getByRole("button", {name:"Start", exact:true}).click();
      await page.locator('#drifter-options [data-drifter-id="branoc"]').click();
      const bar = page.locator("#woodland-overworld-bar");
      await bar.getByRole("button", {name:"Map", exact:true}).waitFor();
      const inspect = () => page.evaluate(() => {
        const selectors = ["#woodland-overworld-bar", "#route-actions", "#overworld-options",
          "#woodland-context", "#woodland-context-toggle", "#woodland-context-copy",
          "#adventure-text", "#notice", "#woodland-overworld-bar button", "#open-options"];
        const measure = element => {
          const rect = element.getBoundingClientRect(), style = getComputedStyle(element);
          const properties = ["fontFamily", "fontSize", "fontWeight", "lineHeight", "color",
            "backgroundColor", "borderColor", "borderWidth", "borderRadius", "padding",
            "gap", "opacity", "display", "visibility"];
          return {tag:element.tagName, text:element.textContent.trim(),
            rect:[rect.x, rect.y, rect.width, rect.height],
            style:Object.fromEntries(properties.map(key => [key, style[key]])),
            disabled:element.disabled ?? false, open:element.open ?? null};
        };
        return {active:{tag:document.activeElement?.tagName, id:document.activeElement?.id,
          label:document.activeElement?.getAttribute("aria-label") ??
            (document.activeElement?.tagName === "BUTTON" ? document.activeElement.textContent.trim() : null)},
          elements:Object.fromEntries(selectors.map(selector =>
            [selector, Array.from(document.querySelectorAll(selector), measure)]))};
      });
      const cdp = await page.context().newCDPSession(page);
      await cdp.send("DOM.enable");
      await cdp.send("CSS.enable");
      const {root} = await cdp.send("DOM.getDocument");
      const fonts = {};
      for (const selector of ["#overworld-options button", "#woodland-context-toggle",
        "#woodland-context-copy .adventure-text"]) {
        const {nodeId} = await cdp.send("DOM.querySelector", {nodeId:root.nodeId, selector});
        if (nodeId) fonts[selector] = (await cdp.send("CSS.getPlatformFontsForNode", {nodeId})).fonts;
      }
      await cdp.detach();
      const baseline = await inspect();
      const name = `${width}x${height}`;
      await page.screenshot({path:path.join(output, `${name}-overworld.png`)});
      const map = bar.getByRole("button", {name:"Map", exact:true});
      assert.ok(await map.isEnabled());
      await map.focus();
      const focused = await inspect();
      await page.screenshot({path:path.join(output, `${name}-focus.png`)});
      await map.press("Enter");
      await page.locator("#parchment-map").waitFor({state:"visible"});
      const mapView = await inspect();
      if (width === 1280) await page.screenshot({path:path.join(output, `${name}-map.png`)});
      await page.locator("#close-parchment-map").click();
      await page.locator("#parchment-map").waitFor({state:"hidden"});
      await bar.getByRole("button", {name:"Map", exact:true}).waitFor();
      assert.ok(await map.evaluate(button => button === document.activeElement));
      results.push({viewport:[width, height], fonts, baseline, focused, mapView, returned:await inspect()});
    } finally { await page.close(); }
  }
  await writeFile(path.join(output, "reference.json"), JSON.stringify({schema:1, url,
    pagesSource:revision, browser:browser.version(), scale:1, locale:"en-US", reducedMotion:"reduce", results}, null, 2) + "\n");
} finally { await browser.close(); }
