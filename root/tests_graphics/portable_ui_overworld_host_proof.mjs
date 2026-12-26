import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

const [site] = process.argv.slice(2);
assert.ok(site, "Usage: node portable_ui_overworld_host_proof.mjs <built-site-with-pinned-package>");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const profileKey = "dungeon-drifters.profile.v1.d4d4d4d4-0000-4000-8000-000000000001";
const hubProfile = JSON.parse(execFileSync(process.env.PYTHON || "python", [
  "-B", path.join(root, "web_tests/m5_browser_save_fixtures.py"),
], {encoding:"utf8"})).hub;
const restProfile = execFileSync(process.env.PYTHON || "python", ["-B", "-c", `
import sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root / "web_tests"))
from m5_browser_save_fixtures import _envelope
from game_test_support import floor_one_rest_game
print(_envelope(floor_one_rest_game(), "d4d4d4d4-0000-4000-8000-000000000001", "e5000000-0000-4000-8000-000000000005"))
`, root], {encoding:"utf8"}).trim();
const server = await startProofServer(site);
const launch = {headless:true};
if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
  launch.executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
}
const browser = await chromium.launch(launch);

async function journey(profile = null, initialScreen = null) {
  const context = await browser.newContext({viewport:{width:800, height:450}, reducedMotion:"reduce"});
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  if (profile) await page.addInitScript(({key, value}) => localStorage.setItem(key, value),
    {key:profileKey, value:profile});
  const surface = page.locator("#route-panel .portable-ui-surface");
  const startup = page.locator(".portable-startup-host");
  const view = () => page.evaluate(() => window.__portableUiCurrentView());
  const bindings = () => page.evaluate(async () => {
    const module = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
    return module.getPortableUiHost()?.getFrame().bindings ?? [];
  });
  const action = name => command => command?.kind === "overworld_action" && command.action === name;
  const local = name => command => command?.kind === "portable_local" && command.action === name;
  const setting = name => command => command?.kind === "platform_setting" && command.action === name;
  const idle = async () => {
    const deadline = Date.now() + 30000;
    while (Date.now() < deadline) {
      const ready = await page.evaluate(async () => {
        const module = await import(new URL("woodland/portable_ui_surface.mjs", location.href).href);
        const frame = module.getPortableUiHost()?.getFrame();
        return Boolean(frame && !frame.command_token);
      });
      if (ready) return;
      await page.waitForTimeout(20);
    }
    assert.fail("Portable UI did not finish its command");
  };
  async function activateLocal(match) {
    const binding = (await bindings()).find(item => item.enabled && match(item.command));
    assert.ok(binding, `Missing local binding: ${JSON.stringify(await bindings())}`);
    const before = await page.evaluate(() => window.__portableUiSubmissions.length);
    await surface.locator(`[data-portable-ui-id=${JSON.stringify(binding.id)}]`).click();
    await idle();
    assert.equal(await page.evaluate(() => window.__portableUiSubmissions.length), before,
      "Platform and local navigation must not submit gameplay");
    assert.equal(await page.locator("#options-dialog").isVisible(), false);
    return binding.id;
  }
  async function verifySettings(screen) {
    const originId = await activateLocal(local("settings"));
    assert.equal((await view()).screen, screen);
    const volume = () => page.locator("#music-volume").inputValue();
    const initialVolume = Number(await volume());
    assert.ok(initialVolume > 0 && initialVolume < 100);
    await activateLocal(setting("volume_up"));
    assert.equal(Number(await volume()), initialVolume + 10);
    assert.ok((await bindings()).some(item => item.label?.includes(`${initialVolume + 10}%`)));
    await activateLocal(setting("volume_down"));
    assert.equal(Number(await volume()), initialVolume);
    const sound = () => page.locator("#sound-toggle").getAttribute("aria-pressed");
    const initialSound = await sound();
    await activateLocal(setting("sound"));
    assert.notEqual(await sound(), initialSound);
    await activateLocal(setting("sound"));
    assert.equal(await sound(), initialSound);
    const fullscreen = () => page.evaluate(() => Boolean(document.fullscreenElement));
    const waitFullscreen = async expected => {
      await page.waitForFunction(value => Boolean(document.fullscreenElement) === value, expected);
      await surface.getByRole("button", {name: expected ? "Exit fullscreen" : "Enter fullscreen",
        exact: true}).waitFor();
      await idle();
    };
    const initialFullscreen = await fullscreen();
    if (await page.evaluate(() => document.fullscreenEnabled)) {
      await activateLocal(setting("fullscreen"));
      await waitFullscreen(!initialFullscreen);
      assert.notEqual(await fullscreen(), initialFullscreen);
      await activateLocal(setting("fullscreen"));
      await waitFullscreen(initialFullscreen);
      assert.equal(await fullscreen(), initialFullscreen);
    }
    await activateLocal(local("settings_back"));
    assert.equal((await view()).screen, screen);
    assert.equal(await page.evaluate(() => document.activeElement?.dataset.portableUiId), originId,
      "Returning from settings restores its originating control");
  }
  async function activate(match, screen) {
    let items = await bindings();
    let binding = items.find(item => item.enabled && match(item.command));
    for (let pageIndex = 0; !binding && pageIndex < 100; pageIndex++) {
      const next = items.find(item => item.enabled && item.command?.kind === "portable_local" &&
        item.command.action === "page" && item.command.delta === 1);
      if (!next) break;
      await surface.locator(`[data-portable-ui-id=${JSON.stringify(next.id)}]`).click();
      items = await bindings();
      binding = items.find(item => item.enabled && match(item.command));
    }
    assert.ok(binding, `No enabled binding for ${screen}: ${JSON.stringify({
      screen:(await view()).screen, options:(await view()).options, bindings:await bindings(),
    })}`);
    const button = surface.locator(`[data-portable-ui-id=${JSON.stringify(binding.id)}]`);
    const before = await page.evaluate(() => window.__portableUiResults.length);
    await button.click();
    await page.waitForFunction(count => window.__portableUiResults.length > count, before);
    assert.equal(await page.evaluate(() => window.__portableUiResults.at(-1).accepted), true,
      "The engine must accept the offered command");
    await idle();
    assert.equal((await view()).screen, screen);
    assert.equal(await page.locator("#options-dialog").isVisible(), false, "Gameplay options use the shared view");
    assert.equal(await page.locator(".overworld-detail-panel:visible").count(), 0);
    assert.equal(await page.locator("#parchment-map").isVisible(), false);
    assert.equal(await surface.isVisible(), true);
    return binding.id;
  }
  try {
    await page.goto(server.url);
    await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:90000});
    await startup.locator('[data-portable-ui-id="startup:start_flow"]').click();
    if (profile) {
      await startup.locator('[data-portable-ui-id="startup:continue"]').click();
    } else {
      await startup.locator('[data-portable-ui-id="drifter:branoc"]').click();
      await startup.locator('[data-portable-ui-id="startup:start"]').click();
    }
    await surface.waitFor();
    if (initialScreen === "rest") {
      assert.equal((await view()).screen, "rest");
      await verifySettings("rest");
      assert.deepEqual(errors, []);
      return;
    } else if (!profile) {
      assert.equal((await view()).screen, "main");
      const mapId = await activate(action("map"), "map");
      await activate(action("inspect"), "map_inspect");
      await activate(action("back"), "map");
      await activate(action("back"), "main");
      assert.equal(await page.evaluate(() => document.activeElement?.dataset.portableUiId), mapId,
        "Returning from inspection restores the originating control");
      await activate(action("character"), "character");
      await activate(action("back"), "main");
      await activate(action("items"), "items");
      await activate(action("back"), "main");
    } else {
      assert.equal((await view()).screen, "hub");
      await activate(action("character"), "character");
      const selected = (await view()).character?.selected_target_id;
      const target = (await bindings()).find(item => item.enabled && item.command?.kind === "character_target" &&
        item.command.drifter_id !== selected);
      assert.ok(target, "Hub character targets must be available");
      await activate(command => command?.kind === "character_target" &&
        command.drifter_id === target.command.drifter_id, "character");
      await activate(action("back"), "hub");
      await activate(action("items"), "items");
      const item = (await bindings()).find(entry => entry.enabled && entry.command?.kind === "overworld_item");
      assert.ok(item, "Hub inventory must expose typed item bindings");
      await activate(command => command?.kind === "overworld_item" &&
        command.selection_key === item.command.selection_key, "items");
      const selectedItem = (await bindings()).find(entry =>
        entry.command?.kind === "overworld_item" && entry.command.selection_key === item.command.selection_key);
      assert.ok(selectedItem?.label.endsWith(" (selected)"), "The selected item must be visible");
      await activate(action("inspect"), "item_inspect");
      await activate(action("back"), "items");
      await activate(action("back"), "hub");
    }
    const origin = (await view()).screen;
    await activate(action("options"), "options");
    await verifySettings("options");
    await activate(action("quit"), "quit_confirmation");
    await activate(action("cancel"), "options");
    await activate(action("back"), origin);
    assert.deepEqual(errors, []);
  } finally {
    await context.close();
  }
}

try {
  await journey();
  await journey(hubProfile);
  await journey(restProfile, "rest");
  console.log("DD_UI|U3_BROWSER|PASS|map,inspection,character,inventory,options,confirmation,settings,rest,focus");
} finally {
  await browser.close();
  await server.close();
}
