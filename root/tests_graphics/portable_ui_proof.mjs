import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {mkdir, readFile, writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";
import {glyphGeometry} from "./portable_ui_glyph_digest.mjs";
import {startProofServer} from "./portable_ui_proof_server.mjs";
import {verifyPortableStartup} from "./portable_ui_startup_proof.mjs";

const [site, outputArg, label = "baseline"] = process.argv.slice(2);
assert.ok(site && outputArg && /^[a-z0-9-]+$/.test(label),
  "Usage: node portable_ui_proof.mjs <built-site-with-pinned-package> <output-dir> [label]");
const output = path.resolve(outputArg);
await mkdir(output, {recursive:true});
const reference = JSON.parse(await readFile(fileURLToPath(new URL(
  "../../docs/current/native/portable-ui-reference/reference.json", import.meta.url)), "utf8"));
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const compactGlyphs = frame => {
  frame.glyphGeometry = glyphGeometry(frame.draw);
  frame.draw = frame.draw.map(({glyphs, ...op}) => ({...op, glyphCount:glyphs?.length}));
  return frame;
};
const server = await startProofServer(site);
const {url} = server;
const browser = await chromium.launch(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
  ? {executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH} : {});
const results = [];

try {
  if (label === "baseline") await verifyPortableStartup(browser, url);
  for (const [width, height] of label === "baseline" ? [[1280, 720], [800, 450]] : [[1280, 720]]) {
    const page = await browser.newPage({viewport:{width, height}, deviceScaleFactor:1,
      locale:"en-US", reducedMotion:"reduce"});
    const wasm = [], errors = [], reads = [];
    try {
      page.on("pageerror", error => errors.push(error.message));
      page.on("requestfailed", request => console.error("DD_UI|REQUEST_FAILED|", request.url(), request.failure()?.errorText));
      page.on("response", response => {
        if (/\/portable-ui\/[^/]+\.wasm(?:\?|$)/.test(response.url())) {
          reads.push(response.body().then(bytes => wasm.push({url:response.url(), sha256:digest(bytes)})));
        }
      });
      await page.goto(url, {waitUntil:"domcontentloaded"});
      console.log(`DD_UI|BROWSER|DOM|${width}x${height}`);
      await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:90000});
      console.log(`DD_UI|BROWSER|READY|${width}x${height}`);
      const startup = page.locator(".portable-startup-host .portable-ui-surface");
      const activateStartup = id => startup.locator(`[data-portable-ui-id="${id}"]`).click();
      await activateStartup("startup:start_flow");
      await activateStartup("drifter:branoc");
      await activateStartup("startup:start");
      const surface = page.locator(".portable-ui-surface");
      await surface.waitFor({state:"visible"});
      assert.equal(await surface.count(), 1);
      assert.equal(await page.locator("#woodland-overworld-bar").isVisible(), false,
        "Legacy rail must not remain visible under the portable surface");
      await Promise.all(reads);
      assert.ok(wasm.length, "No shared UI WASM was loaded");
      let nativeSmall;
      if (label === "baseline" && width === 800) {
        const nativeTrace = JSON.parse(await readFile(path.join(output,
          "native-baseline/native-ui-trace.json"), "utf8"));
        nativeSmall = nativeTrace.steps.find(s => s.step === "baseline" && s.width === width);
        assert.ok(nativeSmall, "Missing native baseline focus state");
        if (nativeSmall.focus) {
          await surface.locator(`[data-portable-ui-id=${JSON.stringify(nativeSmall.focus)}]`).focus();
          assert.equal(await page.evaluate(() => document.activeElement?.dataset.portableUiId), nativeSmall.focus,
            "The captured browser must have the native baseline focus");
        }
      }
      const snapshot = () => surface.locator("[data-portable-ui-id]").evaluateAll(nodes => nodes.map(node => {
        const rect = node.getBoundingClientRect();
        return {id:node.dataset.portableUiId, label:node.getAttribute("aria-label"),
          enabled:node.getAttribute("aria-disabled") !== "true", expanded:node.getAttribute("aria-expanded"),
          focused:node === document.activeElement, rect:[rect.x, rect.y, rect.width, rect.height]};
      }));
      const initial = await snapshot();
      const shared = await page.evaluate(async () => {
        const module = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
        const host = module.getPortableUiHost();
        if (!host) throw Error("No mounted portable UI host");
        const frame = host.getFrame();
        return {identity:host.identity, abi:frame.abi, focus:frame.focus, missingGlyphs:frame.missing_glyphs,
          nodes:frame.nodes, draw:frame.draw};
      });
      compactGlyphs(shared);
      let rasterSanity;
      if (label === "baseline" && width === 1280) {
        rasterSanity = await page.evaluate(async () => {
          const {paintPortableFrame} = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
          const canvas = document.createElement("canvas");
          canvas.width = 530; canvas.height = 13;
          const ctx = canvas.getContext("2d", {willReadFrequently:true});
          const draw = Array.from({length:16}, (_, i) => ({type:"fill", color:"#25231ADC",
            rect:[0.1875 + i * 26, 0, 26, 10]}));
          paintPortableFrame(ctx, {draw}, 424, 10, 530, 13, null);
          const row = ctx.getImageData(2, 5, 510, 1).data;
          const alpha = Array.from({length:row.length / 4}, (_, i) => row[i * 4 + 3]);
          return {minAlpha:Math.min(...alpha), maxAlpha:Math.max(...alpha), samples:alpha.length};
        });
        assert.equal(rasterSanity.minAlpha, 220, "Translucent panel bands must not leave pixel seams");
        assert.equal(rasterSanity.maxAlpha, 220);
      }
      let matchedNative;
      if (label === "baseline" && width === 800) {
        // SDL's physical-pixel rounding can yield a fractional logical height at
        // fractional DPI. Evaluate the same input through WASM as well.
        const {snapshot, focus} = nativeSmall;
        matchedNative = await page.evaluate(async ({snapshot, focus}) => {
          const ui = await import(new URL("woodland/portable_ui.mjs", location.href).href);
          const bridge = await ui.loadPortableUI();
          try {
            bridge.update(snapshot);
            if (focus) bridge.event({type:"focus", id:focus});
            const frame = bridge.frame();
            return {viewport:[snapshot.width, snapshot.height, snapshot.scale], focus:frame.focus, nodes:frame.nodes,
              draw:frame.draw};
          } finally { bridge.dispose(); }
        }, {snapshot, focus});
        compactGlyphs(matchedNative);
      }
      assert.equal(shared.abi, 1);
      assert.equal(shared.missingGlyphs, 0, "Reference copy must have complete glyph coverage");
      const ref = reference.results.find(item => item.viewport[0] === width && item.viewport[1] === height);
      const deltas = ref.baseline.elements["#woodland-overworld-bar button"].map(button => {
        const node = initial.find(item => item.label === button.text);
        assert.ok(node, `Missing reference control ${button.text}`);
        return {label:button.text, expected:button.rect, actual:node.rect,
          maxError:Math.max(...button.rect.map((n, i) => Math.abs(n - node.rect[i])))};
      });
      const name = `${label}-${width}x${height}`;
      await page.screenshot({path:path.join(output, `${name}.png`)});
      const expectedFocus = shared.nodes.filter(node => node.enabled).map(node => node.id);
      const focusOrder = [];
      await surface.locator("[data-portable-ui-id]").first().focus();
      for (const id of expectedFocus) {
        const actual = await page.evaluate(() => document.activeElement?.dataset.portableUiId);
        assert.equal(actual, id, "Keyboard focus must follow shared node order");
        focusOrder.push(actual);
        await page.keyboard.press("Tab");
      }
      const disclosure = surface.locator("[aria-expanded]");
      assert.equal(await disclosure.count(), 1);
      const beforeDisclosure = await disclosure.getAttribute("aria-expanded");
      await disclosure.focus();
      await page.keyboard.press("Enter");
      assert.notEqual(await disclosure.getAttribute("aria-expanded"), beforeDisclosure);
      await page.screenshot({path:path.join(output, `${name}-disclosure.png`)});
      await page.keyboard.press("Enter");
      assert.equal(await disclosure.getAttribute("aria-expanded"), beforeDisclosure);
      const map = surface.getByRole("button", {name:"Map", exact:true});
      const submissions = () => page.evaluate(() => window.__portableUiSubmissions);
      const countMap = values => values.filter(value => value?.kind === "overworld_action" && value.action === "map").length;
      const activate = async (name, screen) => {
        const button = surface.getByRole("button", {name, exact:true});
        for (let pageIndex = 0; !await button.count() && pageIndex < 100; pageIndex++) {
          const next = surface.getByRole("button", {name:"Next", exact:true});
          assert.ok(await next.count() && await next.isEnabled(), `${name} is not reachable`);
          await next.click();
        }
        const before = await page.evaluate(() => window.__portableUiResults.length);
        await button.click();
        await page.waitForFunction(count => window.__portableUiResults.length > count, before);
        assert.equal(await page.evaluate(() => window.__portableUiResults.at(-1).accepted), true);
        await page.waitForFunction(async () => {
          const module = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
          const frame = module.getPortableUiHost()?.getFrame();
          return frame && !frame.command_token;
        });
        assert.equal((await page.evaluate(() => window.__portableUiCurrentView())).screen, screen);
        assert.equal(await page.locator("#parchment-map").isVisible(), false);
        assert.equal(await page.locator(".overworld-detail-panel:visible").count(), 0);
        assert.equal(await page.locator("#options-dialog").isVisible(), false);
      };
      const box = await map.boundingBox();
      assert.ok(box);
      const before = countMap(await submissions());
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.down();
      await page.mouse.move(2, 2);
      await page.mouse.up();
      assert.equal(countMap(await submissions()), before, "A pointer release outside must not activate Map");
      await map.focus();
      const focused = await snapshot();
      await activate("Map", "map");
      assert.equal(countMap(await submissions()), before + 1, "Map must submit exactly once");
      await activate("Inspect", "map_inspect");
      await activate("Back", "map");
      await activate("Back", "main");
      await map.waitFor();
      assert.ok(await map.evaluate(node => node === document.activeElement), "Map focus must be restored");
      assert.equal(countMap(await submissions()), before + 1);
      await activate("Options", "options");
      await activate("Quit", "quit_confirmation");
      await activate("Cancel", "options");
      await activate("Back", "main");
      const character = surface.getByRole("button", {name:"Character", exact:true});
      await activate("Character", "character");
      await activate("Back", "main");
      await surface.waitFor({state:"visible"});
      assert.ok(await character.evaluate(node => node === document.activeElement),
        "Returning from Character must restore its originating control");
      if (label === "baseline" && width === 1280) {
        // Advance the real session without refreshing the displayed view.
        await page.evaluate(() => window.__portableUiAdvance());
        await map.click();
        await page.waitForFunction(() => window.__portableUiResults.at(-1)?.reason === "stale_state");
        await page.waitForFunction(async () => {
          const module = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
          return Boolean(module.getPortableUiHost()) && !module.getPortableUiHost().getFrame().command_token;
        });
        await surface.waitFor({state:"visible"});
        await activate("Map", "map");
        await activate("Back", "main");
      }
      let noticeFixture;
      if (width === 1280 && ["baseline", "visibility"].includes(label)) {
        // The handoff permits an isolated UI-only empty/context variant. It never
        // changes the real Python session or supplies a synthetic gameplay command.
        noticeFixture = await page.evaluate(async () => {
          const module = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
          const original = document.querySelector(".portable-ui-surface");
          const parent = original.parentElement;
          const display = original.style.display;
          original.style.display = "none";
          const controls = module.getPortableUiHost().getFrame().nodes.filter(node => node.role === "button");
          const option = node => ({action:node.id.slice(node.id.indexOf(":") + 1),
            label:node.label, enabled:node.enabled});
          const context = controls.find(node => node.id.startsWith("context:"));
          const options = controls.filter(node => node.id.startsWith("option:")).map(option);
          const fixture = await module.createPortableHud({onCommand:() => { throw Error("Unexpected command"); },
            onOptions:() => { throw Error("Unexpected options"); }, onError:error => { throw error; }});
          fixture.mount(parent, {screen:"main", route_node_id:"u1-proof-notice-only", adventure_text:"",
            notice:"A notice-only context for the U1 visibility witness.",
            contextual_route_option:context ? option(context) : null, options});
          window.__portableUiFixture = {fixture, original, display};
          const frame = module.getPortableUiHost().getFrame();
          return {nodes:frame.nodes, draw:frame.draw};
        });
        compactGlyphs(noticeFixture);
        assert.equal(noticeFixture.nodes.some(node => node.role === "disclosure"), label === "baseline",
          "Notice-only visibility must follow the shared policy");
        await page.screenshot({path:path.join(output, `${name}-notice-only.png`)});
        await page.evaluate(() => {
          window.__portableUiFixture.fixture.dispose();
          window.__portableUiFixture.original.style.display = window.__portableUiFixture.display;
          delete window.__portableUiFixture;
        });
      }
      let performanceSanity;
      if (label === "baseline" && width === 1280) {
        performanceSanity = await page.evaluate(async nodes => {
          const ui = await import(new URL("woodland/portable_ui.mjs", location.href).href);
          const painter = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
          const live = {nodes};
          const option = node => ({action:node.id.slice(node.id.indexOf(":") + 1),
            label:node.label, enabled:node.enabled});
          const actions = live.nodes.filter(n => n.role === "button");
          const view = {screen:"main", route_node_id:"ui-timing-sample",
            adventure_text:live.nodes.find(n => n.role === "disclosure")?.description ?? "",
            contextual_route_option:option(actions.find(n => n.id.startsWith("context:"))),
            options:actions.filter(n => n.id.startsWith("option:")).map(option)};
          const bridge = await ui.loadPortableUI();
          const palette = painter.createAtlasPalette(bridge.atlases);
          const canvas = document.createElement("canvas");
          canvas.width = 1280; canvas.height = 720;
          const ctx = canvas.getContext("2d");
          const update = [], paint = [];
          const stats = values => {
            values.sort((a, b) => a - b);
            return {count:values.length, median_ms:values[Math.floor(values.length / 2)],
              p95_ms:values[Math.ceil(values.length * 0.95) - 1], max_ms:values.at(-1)};
          };
          try {
            for (let i = 0; i < 64; ++i) {
              view.notice = i % 2 ? "" : "UI timing sample";
              const snapshot = ui.overworldSnapshot(view, {width:1280, height:720, scale:1, insets:[0,0,0,0]});
              const start = performance.now();
              bridge.update(snapshot);
              const frame = bridge.frame();
              const updated = performance.now();
              painter.paintPortableFrame(ctx, frame, 1280, 720, 1280, 720, palette);
              const painted = performance.now();
              update.push(updated - start); paint.push(painted - updated);
            }
          } finally { palette.dispose(); bridge.dispose(); }
          return {update:stats(update), paint_submission:stats(paint)};
        }, shared.nodes);
      }
      assert.deepEqual(errors, []);
      results.push({viewport:[width, height], wasm, initial, focused, returned:await snapshot(),
        shared, frameSha256:digest(JSON.stringify(shared)), noticeFixture, matchedNative,
        referenceDeltas:deltas, focusOrder, performanceSanity, rasterSanity, submissions:await submissions()});
      console.log(`DD_UI|BROWSER|PASS|${label}|${width}x${height}`);
    } finally { await page.close(); }
  }
  await writeFile(path.join(output, `${label}-browser.json`), JSON.stringify({
    schema:1, label, browser:browser.version(), runtimeIdentity:server.runtimeIdentity,
    referenceSource:reference.pagesSource, results,
  }, null, 2) + "\n");
} finally { await browser.close(); await server.close(); }
