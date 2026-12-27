import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";
import {startProofServer} from "./portable_ui_proof_server.mjs";

const [site] = process.argv.slice(2);
assert.ok(site, "Usage: node portable_ui_u3_revision_proof.mjs <built-site>");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const fixtures = JSON.parse(execFileSync(process.env.PYTHON || "python", [
  "-B", path.join(root, "tests_graphics/u3_revision_views.py"),
], {encoding: "utf8"}));
const server = await startProofServer(site);
const launch = {headless: true};
if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
  launch.executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
}
const browser = await chromium.launch(launch);
try {
  const page = await browser.newPage();
  await page.goto(new URL("/package/package.json", server.url).href);
  const result = await page.evaluate(async data => {
    const {loadPortableUI, overworldSnapshot} = await import("/woodland/portable_ui.mjs");
    const ui = await loadPortableUI();
    const check = (condition, message) => { if (!condition) throw Error(message); };
    const snapshot = view => overworldSnapshot(view, {
      width: 800, height: 450, scale: 1, insets: [0, 0, 0, 0],
    });
    const update = view => { ui.update(snapshot(view)); return ui.frame(); };
    const text = frame => frame.draw.filter(op => op.type === "text").map(op => op.text).join("\n");
    try {
      const item = data.merchant.hub_economy.items.find(i => i.item_id === "return_talisman");
      check(item?.base_price === 100 && item.stock_quantity > 0, "Invalid merchant fixture");
      let frame = update(data.merchant);
      for (let i = 0; i < 100; ++i) {
        if (frame.bindings.some(b => b.command?.kind === "hub_supply" &&
            b.command.operation === "buy" && b.command.item_id === item.item_id)) break;
        const next = frame.bindings.find(b => b.enabled && b.command?.kind === "portable_local" &&
          b.command.action === "page" && b.command.delta === 1);
        check(next, "Return Talisman offer not found");
        ui.event({type: "activate", id: next.id});
        frame = ui.frame();
      }
      const buy = frame.bindings.find(b => b.command?.kind === "hub_supply" &&
        b.command.operation === "buy" && b.command.item_id === item.item_id);
      check(buy?.enabled, "Missing enabled Return Talisman purchase");
      check(text(frame).includes("Unit price 100 gold") &&
        text(frame).includes("Stock " + item.stock_quantity) && text(frame).includes(item.description),
        "Merchant price, stock or description not drawn");
      const buyNode = frame.nodes.find(n => n.id === buy.id);
      check(buyNode?.description.includes("Unit price 100 gold") &&
        buyNode.description.includes(item.description), "Merchant details unavailable to accessibility");
      frame = update(data.confirmation);
      const cancel = frame.bindings.find(b => b.command?.kind === "equipment_confirmation" &&
        b.command.confirmed === false);
      check(cancel?.enabled, "Missing equipment cancellation");
      check(ui.event({type: "activate", id: cancel.id}) === 1, "Click cancellation did not emit");
      frame = ui.frame();
      const click = frame.bindings.find(b => b.id === frame.command)?.command;
      ui.event({type: "ack", token: frame.command_token, outcome: "accepted"});
      check(ui.event({type: "back"}) === 1, "Back cancellation did not emit");
      frame = ui.frame();
      const back = frame.bindings.find(b => b.id === frame.command)?.command;
      check(JSON.stringify(click) === JSON.stringify(back) && back?.confirmed === false,
        "Back must emit the same cancellation as clicking Cancel");
      ui.event({type: "ack", token: frame.command_token, outcome: "accepted"});
      frame = update(data.expedition);
      const status = data.expedition.expedition_status;
      check(status && data.clock === "19:00 remaining", "Invalid expedition fixture");
      check(text(frame).includes("Expedition energy") &&
        text(frame).includes(data.expedition.expedition_energy + "/100") &&
        text(frame).includes(status.category_label) && text(frame).includes(status.destination_floor_label) &&
        text(frame).includes("19:00 remaining") &&
        status.expedition_member_names.every(name => text(frame).includes(name)), "Expedition panel missing status");
      frame = update(data.outing);
      check(text(frame).includes("19:00 remaining"), "Outing status missing");
      const control = frame.nodes.find(n => n.enabled && n.role === "button" &&
        frame.bindings.some(b => b.id === n.id && b.command?.kind === "overworld_action"));
      check(control, "Missing outing control");
      const [x, y, w, h] = control.rect;
      ui.event({type: "pointer_down", x: x + w / 2, y: y + h / 2});
      frame = update({...data.outing, expedition_clock: data.later_clock});
      check(data.later_clock === "18:59 remaining" && text(frame).includes(data.later_clock), "Clock refresh not drawn");
      check(ui.event({type: "pointer_up", x: x + w / 2, y: y + h / 2}) === 1,
        "Clock-only refresh cancelled a held control");
      return "PASS";
    } finally { ui.dispose(); }
  }, fixtures);
  assert.equal(result, "PASS");
  const profile = JSON.parse(execFileSync(process.env.PYTHON || "python", [
    "-B", path.join(root, "tests_graphics/u3_revision_views.py"), "--live-profile",
  ], {encoding: "utf8"}));
  const context = await browser.newContext({viewport: {width: 800, height: 450}});
  await context.addInitScript(value => localStorage.setItem(
    "dungeon-drifters.profile.v1.d4d4d4d4-0000-4000-8000-000000000001", value), profile);
  const live = await context.newPage();
  try {
    await live.goto(server.url);
    await live.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout: 90000});
    await live.locator('[data-portable-ui-id="startup:start_flow"]').click();
    await live.locator('[data-portable-ui-id="startup:continue"]').click();
    await live.locator("#route-panel .portable-ui-surface").waitFor();
    await live.evaluate(async () => {
      const module = await import("/woodland/portable_ui_surface.mjs");
      window.__u3Host = module.getPortableUiHost();
    });
    const clockText = () => window.__u3Host?.getFrame().draw
      .filter(op => op.type === "text").map(op => op.text).find(t => /\d+:\d{2} remaining/.test(t));
    const initial = await live.evaluate(clockText);
    assert.ok(initial, "Live outing clock must be visible");
    const submissions = await live.evaluate(() => window.__portableUiSubmissions.length);
    await live.waitForFunction(previous => {
      const text = window.__u3Host?.getFrame().draw.filter(op => op.type === "text")
        .map(op => op.text).find(t => /\d+:\d{2} remaining/.test(t));
      return text && text !== previous;
    }, initial, {timeout: 10000});
    assert.equal(await live.evaluate(() => window.__portableUiSubmissions.length), submissions,
      "Clock refresh must not submit gameplay commands");
  } finally { await context.close(); }
  console.log("U3 real-view merchant, cancellation, expedition and clock checks: PASS");
} finally {
  await browser.close();
  await server.close();
}
