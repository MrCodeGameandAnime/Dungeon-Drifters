import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

const profileKey = "dungeon-drifters.profile.v1.d4d4d4d4-0000-4000-8000-000000000001";

export async function verifyPortableStartup(browser, url) {
  const context = await browser.newContext({viewport:{width:1280, height:720}, reducedMotion:"reduce"});
  const page = await context.newPage();
  const errors = [], warnings = [];
  page.setDefaultTimeout(12000);
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => {
    if (["warning", "error"].includes(message.type())) warnings.push(message.text());
  });
  const ready = () => page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:90000});
  const startup = page.locator(".portable-startup-host .portable-ui-surface");
  const control = id => startup.locator(`[data-portable-ui-id="${id}"]`);
  const click = async id => { await control(id).waitFor(); await control(id).click(); };
  const stored = () => page.evaluate(key => localStorage.getItem(key), profileKey);
  const currentView = () => page.evaluate(() => window.__portableUiCurrentView());
  const setStored = value => page.evaluate(({key, value}) => localStorage.setItem(key, value), {key:profileKey, value});
  const removeStored = () => page.evaluate(key => localStorage.removeItem(key), profileKey);
  try {
    const classic = new URL(url);
    classic.searchParams.delete("portable_ui");
    await page.goto(classic.href);
    await ready();
    assert.equal(await startup.count(), 0, "Portable startup must be opt-in");
    await page.getByRole("button", {name:"Start", exact:true}).waitFor();
    classic.searchParams.set("graphics", "classic");
    classic.searchParams.set("portable_ui", "1");
    await page.goto(classic.href);
    await ready();
    assert.equal(await startup.count(), 0, "Explicit Classic must not mount portable startup");
    await page.getByRole("button", {name:"Start", exact:true}).waitFor();

    await page.goto(url);
    await ready();
    await click("startup:options");
    await page.locator("#options-dialog").waitFor({state:"visible"});
    assert.equal(await page.locator("#options-game-actions").isVisible(), false);
    assert.equal(await page.locator("#browser-settings").isVisible(), true);
    await page.locator("#close-options").click();
    await click("startup:start_flow");
    await click("startup:cancel_new");
    await click("startup:start_flow");
    await click("drifter:zhaivra");
    assert.equal(await control("drifter:zhaivra").getAttribute("aria-pressed"), "true");
    await click("startup:start");
    await page.locator("#route-panel .portable-ui-surface").waitFor({state:"visible"});
    assert.equal(await startup.count(), 0);
    assert.equal((await currentView()).lead_drifter_id, "zhaivra", "Selected Drifter must reach the engine");
    // Save through the actual overworld options transaction.
    const game = page.locator("#route-panel .portable-ui-surface");
    await game.getByRole("button", {name:"Options", exact:true}).click();
    await game.getByRole("button", {name:"Save", exact:true}).click();
    await page.waitForFunction(key => Boolean(localStorage.getItem(key)), profileKey);
    const original = await stored();
    assert.ok(original, "The save must be present");
    assert.equal(await page.locator("#options-dialog").isVisible(), false);
    await game.getByRole("button", {name:"Back", exact:true}).click();

    await page.reload();
    await ready();
    await click("startup:start_flow");
    // The inspected save can disappear or become invalid before activation.
    await setStored("not a valid save");
    await click("startup:continue");
    await control("startup:retry").waitFor();
    await setStored(original);
    await click("startup:retry");
    await removeStored();
    await click("startup:continue");
    await control("startup:start").waitFor();
    await setStored(original);
    await click("startup:cancel_new");
    await click("startup:new_game");
    await removeStored();
    await click("startup:confirm_new");
    await control("startup:start").waitFor();
    await setStored(original);
    await click("startup:cancel_new");
    await click("startup:new_game");
    await setStored("not a valid save");
    await click("startup:confirm_new");
    await control("startup:retry").waitFor();
    await setStored(original);
    await click("startup:retry");
    await click("startup:new_game");
    await click("startup:cancel_new");
    await click("startup:continue");
    await page.locator("#route-panel .portable-ui-surface").waitFor({state:"visible"});
    assert.equal((await currentView()).lead_drifter_id, "zhaivra", "Continue must restore the selected Drifter");
    assert.equal(await stored(), original, "Continue and cancel must not overwrite the save");

    await page.reload();
    await ready();
    await click("startup:start_flow");
    await click("startup:new_game");
    await click("startup:confirm_new");
    await click("startup:cancel_new");
    assert.equal(await stored(), original, "Cancelling confirmed replacement must preserve the save");
    await click("startup:new_game");
    await click("startup:confirm_new");
    await click("drifter:joruun");
    await click("startup:start");
    await page.locator("#route-panel .portable-ui-surface").waitFor({state:"visible"});
    assert.equal((await currentView()).lead_drifter_id, "joruun", "Replacement must use the selected Drifter");
    assert.equal(await stored(), original, "Confirmed replacement remains unsaved until a successful save");

    await setStored("not a valid save");
    await page.reload();
    await ready();
    await click("startup:start_flow");
    await control("startup:retry").waitFor();
    assert.equal(await stored(), "not a valid save", "Invalid save must not be overwritten");
    await setStored(original);
    await click("startup:retry");
    // Retry must re-inspect the actual save, not dismiss the error optimistically.
    await control("startup:continue").waitFor();
    await click("startup:continue");
    await page.locator("#route-panel .portable-ui-surface").waitFor({state:"visible"});
    assert.equal((await currentView()).lead_drifter_id, "zhaivra", "Retry and Continue must restore the original");
    assert.deepEqual(errors, []);
    const fallbackContext = await browser.newContext();
    const fallback = await fallbackContext.newPage();
    try {
      await fallback.route("**/portable-ui/manifest.json", route => route.abort());
      await fallback.goto(url);
      await fallback.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:90000});
      await fallback.getByRole("button", {name:"Start", exact:true}).click();
      await fallback.locator('#drifter-options [data-drifter-id="branoc"]').waitFor({state:"visible"});
      assert.equal(await fallback.locator(".portable-startup-host").count(), 0);
    } finally { await fallbackContext.close(); }
    console.log("DD_UI|STARTUP|PASS|opt-in,options,new,selection,save,continue,cancel,confirm,invalid,retry,fallback");
  } catch (error) {
    const state = await page.evaluate(async () => {
      const {getPortableUiHost} = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
      const frame = getPortableUiHost()?.getFrame();
      return {backdrop:frame?.backdrop, nodes:frame?.nodes, command:frame?.command,
        startup:document.querySelector("#app")?.dataset.portableBackdrop,
        error:document.querySelector("#error-message")?.textContent};
    }).catch(() => null);
    console.error("DD_UI|STARTUP|FAIL", JSON.stringify({state, errors, warnings}));
    throw error;
  } finally {
    await context.close();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [site] = process.argv.slice(2);
  assert.ok(site, "Usage: node portable_ui_startup_proof.mjs <built-site-with-pinned-package>");
  const server = await startProofServer(site);
  const browser = await chromium.launch(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
    ? {executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH} : {});
  try { await verifyPortableStartup(browser, server.url); }
  finally { await browser.close(); await server.close(); }
}
