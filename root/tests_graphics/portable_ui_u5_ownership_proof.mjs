import assert from "node:assert/strict";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

const [site] = process.argv.slice(2);
assert.ok(site, "Usage: node portable_ui_u5_ownership_proof.mjs <built-site>");
const server = await startProofServer(site, {battleFixture: true});
const options = {headless: true};
if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
  options.executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
}
const browser = await chromium.launch(options);
try {
  for (const failShared of [false, true]) {
    const page = await browser.newPage({viewport: {width: 1280, height: 720}});
    await page.addInitScript(() => {
      let factory;
      window.__u5ClassicRenders = 0;
      Object.defineProperty(window, "DDBattleRendererFactory", {
        configurable: true,
        get: () => factory,
        set(original) {
          factory = (...args) => {
            const renderer = original(...args);
            return {...renderer, renderBattle(...view) {
              ++window.__u5ClassicRenders;
              return renderer.renderBattle(...view);
            }};
          };
        },
      });
    });
    const control = id => page.locator(`[data-portable-ui-id="${id}"]`);
    await page.goto(server.url);
    await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 90000});
    await control("startup:start_flow").click();
    await control("drifter:branoc").click();
    await control("startup:start").click();
    await control("context:enter_encounter").waitFor({timeout: 45000});
    if (failShared) await page.route("**/portable-ui/ui.wasm", route => route.abort());
    await control("context:enter_encounter").click();
    if (failShared) {
      await page.locator('#woodland-battle[data-stage="commands"]').waitFor({timeout: 45000});
      await page.locator("#portable-ui-fallback").waitFor({state: "visible"});
      assert.match(await page.locator("#portable-ui-fallback").innerText(), /compatibility/i);
      assert.equal(await page.locator(".woodland-field[data-portable-battle]").count(), 0);
      await page.locator('#woodland-battle [data-choice="classic"]').click();
    } else {
      await control("battle:move").waitFor({timeout: 45000});
      assert.equal(await page.evaluate(() => window.__u5ClassicRenders), 0,
        "The Classic renderer must not build hidden controls under the shared UI");
      await control("battle:move").click();
      await control("battle:back").click();
      assert.equal(await page.evaluate(() => window.__u5ClassicRenders), 0);
      await control("battle:classic").click();
    }
    await page.locator("#battle-screen").waitFor({state: "visible", timeout: 15000});
    assert.ok(await page.evaluate(() => window.__u5ClassicRenders > 0),
      "Classic is rendered when explicitly selected");
    assert.equal(await page.evaluate(() => window.__portableUiFaults.submissions), 0,
      "Changing presentation must not submit a combat action");
    await page.close();
  }
  console.log("DD_UI|U5_OWNERSHIP|PASS");
} finally {
  await browser.close();
  await server.close();
}
