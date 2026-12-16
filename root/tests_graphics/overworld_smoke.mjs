import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {mkdir} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";
import {diagnostics} from "./diagnostics.mjs";

const [base, evidence] = process.argv.slice(2);
const url = new URL(base);
url.searchParams.set("graphics", "approach");
url.searchParams.delete("overworld");
if (evidence) await mkdir(evidence, {recursive:true});
const log = diagnostics(evidence);
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
const browser = await chromium.launch(executablePath
  ? {executablePath, args:["--ignore-certificate-errors"]} : {});
const timeout = {timeout:20000};
const click = (scope, name) => scope.getByRole("button", {name, exact:true}).click(timeout);
const shot = (page, name) => evidence
  ? page.screenshot({path:path.join(evidence, name+".png")}) : undefined;
const fixturePath = fileURLToPath(new URL("./overworld_fixture.py", import.meta.url));
function loadFixture(...args) {
  for (const python of [process.env.DD_TEST_PYTHON, "python3", "python"].filter(Boolean)) {
    try {
      return JSON.parse(execFileSync(python, [fixturePath, ...args], {encoding:"utf8"}));
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
  }
  throw new Error("Python 3 is required for the overworld browser fixture");
}
async function checkMenuSpace(panel, returnLabel = "Back") {
  const back = panel.locator(".prototype-menu-header").getByRole("button", {name:returnLabel, exact:true});
  await back.waitFor(timeout);
  const layout = await back.evaluate(button => {
    const header = button.closest(".prototype-menu-header");
    const screen = header.parentElement;
    const body = screen.querySelector(".detail-page-content");
    return {
      headerBottom: header.getBoundingClientRect().bottom,
      bodyTop: body.getBoundingClientRect().top,
      bodyBottom: body.getBoundingClientRect().bottom,
      panelBottom: screen.getBoundingClientRect().bottom,
      buttonHeight: button.getBoundingClientRect().height,
      background: getComputedStyle(header).backgroundColor,
    };
  });
  assert.ok(layout.headerBottom <= layout.bodyTop + 1);
  assert.ok(layout.panelBottom - layout.bodyBottom <= 2);
  assert.ok(layout.buttonHeight >= 44);
  assert.equal(layout.background, "rgba(0, 0, 0, 0)");
}

async function woodlandLayout(page, initial = false) {
  await page.locator('[data-woodland-main] .woodland-world [data-clip$="-idle"]').waitFor(timeout);
  if (initial) {
    await page.waitForFunction(() => {
      const world = document.querySelector("[data-woodland-main] .woodland-world");
      return world && Math.abs(world.getBoundingClientRect().width - Math.min(
        world.parentElement.clientWidth / .9, world.parentElement.clientHeight * 16 / 9)) < 1;
    }, null, timeout);
  }
  return page.evaluate(initial => {
    const scene = document.querySelector(".woodland-exploration-scene .woodland-viewport");
    const world = scene.querySelector(".woodland-world");
    const bar = document.querySelector("#woodland-overworld-bar");
    const route = document.querySelector("#route-panel");
    const menu = document.querySelector("[data-woodland-detail] > .overworld-detail-panel:not([hidden])");
    if (initial) window.woodlandMenuScene = world;
    const rect = node => {
      const {left,top,right,bottom} = node.getBoundingClientRect();
      return {left,top,right,bottom};
    };
    return {
      fixed: {scene:rect(scene),world:rect(world),bar:rect(bar),sameWorld:window.woodlandMenuScene === world},
      menu: menu && rect(menu),
      backgroundInert: route.inert,
    };
  }, initial);
}

async function checkWoodlandMenu(page, baseline, open) {
  await page.locator("[data-woodland-detail]").waitFor({state:open ? "visible" : "detached", ...timeout});
  const layout = await woodlandLayout(page);
  assert.deepEqual(layout.fixed, baseline.fixed);
  assert.equal(layout.backgroundInert, open);
  if (open) {
    assert.ok(layout.menu);
    const {scene, bar} = layout.fixed;
    assert.ok(layout.menu.left >= scene.left && layout.menu.right <= scene.right);
    assert.ok(layout.menu.top >= scene.top && layout.menu.bottom <= bar.top);
  } else {
    assert.equal(layout.menu, null);
  }
}

async function start(page, destination = url) {
  await page.goto(destination.href, {waitUntil:"domcontentloaded"});
  await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:120000});
  await click(page, "Start");
}

async function openMobileCharacter(viewport, diagnosticName, fixture) {
  const context = await browser.newContext({viewport, hasTouch:true, isMobile:true});
  const page = await context.newPage();
  log.watch(page, diagnosticName);
  await page.addInitScript(({key,value}) => localStorage.setItem(key,value), fixture);
  await start(page);
  await page.locator("#continue-saved-game").click(timeout);
  await click(page.locator("#overworld-options"), "Character");
  return page;
}

async function expectUnavailable(page, trigger, reason, input = "keyboard", screenshot) {
  assert.equal(await trigger.getAttribute("aria-disabled"), "true");
  assert.equal(await trigger.evaluate(button => button.disabled), false);
  if (input === "keyboard") await trigger.press("Enter");
  else {
    await trigger.scrollIntoViewIfNeeded();
    const {x,y,width,height} = await trigger.boundingBox();
    if (input === "touch") await page.touchscreen.tap(x + width / 2, y + height / 2);
    else await page.mouse.click(x + width / 2, y + height / 2);
  }
  const modal = page.getByRole("dialog", {name:"Unavailable",exact:true});
  await modal.getByText(reason, {exact:true}).waitFor(timeout);
  assert.equal(await modal.getByRole("button").count(), 1);
  assert.ok(await modal.evaluate(dialog => dialog.matches(":modal") &&
    getComputedStyle(dialog, "::backdrop").backgroundColor === "rgba(12, 10, 7, 0.62)"));
  if (screenshot) await shot(page, screenshot);
  const okay = modal.getByRole("button", {name:"OK",exact:true});
  if (input === "touch") await okay.tap(timeout);
  else if (input === "mouse") await okay.click(timeout);
  else await page.keyboard.press("Escape");
  await modal.waitFor({state:"hidden", ...timeout});
  assert.ok(await trigger.evaluate(button => button === document.activeElement));
}

async function checkOptions(page) {
  const actions = page.locator("#overworld-options");
  const options = page.getByRole("dialog", {name:"Options"});
  assert.equal(await options.isVisible(), false);
  assert.equal(await page.locator("#open-options").isVisible(), false);
  const baseline = await woodlandLayout(page, true);
  const opener = actions.getByRole("button", {name:"Options",exact:true});
  await opener.click(timeout);
  await options.locator('[data-options-action="save"]:enabled').waitFor(timeout);
  assert.deepEqual(await woodlandLayout(page), baseline);
  const load = options.getByRole("button", {name:"Load",exact:true});
  assert.ok(await load.isDisabled());
  await expectUnavailable(page, load, "No usable saved game is available.");
  assert.ok(await options.isVisible());
  await click(options, "Quit");
  await options.getByRole("button", {name:"Confirm",exact:true}).waitFor(timeout);
  await click(options, "Cancel");
  await options.locator('[data-options-action="save"]:enabled').waitFor(timeout);
  const slider = options.getByRole("slider", {name:"Music volume"});
  await slider.waitFor(timeout);
  const readVolume = () => page.locator("#theme-music").evaluate(audio => audio.volume);
  assert.equal(await slider.inputValue(), "30");
  assert.equal(await readVolume(), 0.3);
  assert.equal(await options.locator("#music-volume-value").innerText(), "30%");
  assert.ok(await options.getByRole("button", {name:"Restart", exact:true}).isVisible());
  await slider.press("End");
  assert.equal(await readVolume(), 1);
  await slider.press("Home");
  assert.equal(await readVolume(), 0);
  await slider.fill("45");
  await shot(page, "options-overworld-desktop");
  await click(options, "Save");
  await options.getByText("Game saved.", {exact:true}).waitFor(timeout);
  await options.locator('[data-options-action="load"]:enabled').waitFor(timeout);
  await click(options, "Load");
  await options.getByText("Load the saved session and replace the current session?", {exact:true}).waitFor(timeout);
  await click(options, "Cancel");
  await options.locator('[data-options-action="load"]:enabled').waitFor(timeout);
  await click(options, "Close");
  await options.waitFor({state:"hidden", ...timeout});
  assert.deepEqual(await woodlandLayout(page), baseline);
  assert.ok(await opener.evaluate(button => button === document.activeElement));
  await opener.click(timeout);
  await options.locator('[data-options-action="save"]:enabled').waitFor(timeout);
  assert.equal(await slider.inputValue(), "45");
  await click(options, "Close");
  await options.waitFor({state:"hidden", ...timeout});
}

async function checkSubmenuOptions(page, panel, screenshot, touch = false) {
  const opener = panel.getByRole("button", {name:"Options",exact:true});
  assert.equal(await opener.count(), 1);
  assert.equal(await page.locator("#open-options").isVisible(), false);
  assert.equal(await page.locator("#woodland-overworld-bar .woodland-options-trigger").isVisible(), false);
  const options = page.getByRole("dialog", {name:"Options"});
  if (touch) await opener.tap(timeout);
  else await opener.press("Enter");
  await options.waitFor(timeout);
  assert.ok(await panel.isVisible());
  for (const name of ["Save","Load","Quit"]) {
    assert.ok(await options.getByRole("button", {name,exact:true}).isDisabled());
  }
  if (screenshot) await shot(page, screenshot);
  if (touch) await options.getByRole("button", {name:"Close",exact:true}).tap(timeout);
  else await page.keyboard.press("Escape");
  await options.waitFor({state:"hidden", ...timeout});
  assert.ok(await opener.evaluate(button => button === document.activeElement));
}

async function checkEquipment(page, screenshot) {
  await click(page.locator("#character-options"), "Equipment");
  const equipment = page.locator("#equipment-panel");
  const helm = equipment.locator("#equipment-inventory button").nth(1);
  await helm.tap(timeout);
  const comparison = equipment.locator("#equipment-comparison");
  const current = comparison.getByRole("region", {name:"Equipped in this slot"});
  const selected = comparison.getByRole("region", {name:"Selected item"});
  await selected.getByText("Constitution +2", {exact:true}).waitFor(timeout);
  assert.match(await current.innerText(), /Constitution \+1/);
  assert.equal(await equipment.locator("#equipment-inventory button").nth(1).getAttribute("aria-pressed"), "true");
  assert.equal(await equipment.locator(".detail-page-content").evaluate(node => node.scrollWidth <= node.clientWidth+1), true);
  await comparison.scrollIntoViewIfNeeded(timeout);
  await checkMenuSpace(equipment);
  await checkSubmenuOptions(page, equipment, undefined, true);
  await shot(page, screenshot);
  return equipment;
}

try {
  const desktop = await browser.newPage({viewport:{width:1440,height:900}});
  log.watch(desktop, "desktop");
  const woodland = new URL(url);
  woodland.searchParams.set("graphics", "woodland");
  await start(desktop, woodland);
  await desktop.locator('#drifter-options [data-drifter-id="branoc"]').click(timeout);
  await desktop.locator("#overworld-options").getByRole("button", {name:"Character", exact:true}).waitFor(timeout);
  await checkOptions(desktop);
  const baseline = await woodlandLayout(desktop, true);
  await click(desktop.locator("#overworld-options"), "Character");
  const character = desktop.locator('#overworld-screen[data-overworld-prototype="character"]');
  await character.locator("#character-name").waitFor(timeout);
  assert.match(await character.locator("#character-name").innerText(), /Ser Branoc/);
  await checkMenuSpace(character.locator("#character-panel"));
  await checkWoodlandMenu(desktop, baseline, true);
  await checkSubmenuOptions(desktop, character.locator("#character-panel"), "options-character-desktop");
  await checkWoodlandMenu(desktop, baseline, true);
  await shot(desktop, "character-desktop");
  await click(character.locator("#character-options"), "Skills");
  const skills = desktop.locator("#skills-panel");
  await click(skills, "Loadout");
  assert.equal(await skills.locator("#skill-loadout").isVisible(), true);
  assert.equal(await skills.locator("#skill-advancement").isVisible(), false);
  await click(skills, "Advancement");
  assert.equal(await skills.locator("#skill-advancement").isVisible(), true);
  await checkMenuSpace(skills);
  await checkWoodlandMenu(desktop, baseline, true);
  await checkSubmenuOptions(desktop, skills);
  assert.ok(await skills.locator("#skill-advancement").isVisible());
  const tiers = skills.locator("#skill-advancement details");
  assert.deepEqual(await tiers.locator("summary").allTextContents(),
    ["Tier 1Requires Level 1","Tier 2Requires Level 25","Tier 3Requires Level 50",
      "Tier 4Requires Level 75","Tier 5Requires Level 100"]);
  const firstTier = tiers.first();
  const firstSkill = firstTier.locator("[data-skill-id=branoc_p01]");
  assert.equal(await firstSkill.isVisible(), false);
  await firstTier.locator("summary").press("Enter");
  await firstSkill.waitFor(timeout);
  await firstTier.locator("summary").press("Enter");
  assert.equal(await firstSkill.isVisible(), false);
  await shot(desktop, "skills-desktop");
  await firstTier.locator("summary").click(timeout);
  await firstSkill.waitFor(timeout);
  await shot(desktop, "advancement-expanded-desktop");
  await click(skills.locator("#skills-options"), "Back");
  await character.locator("#character-name").waitFor(timeout);
  await click(character.locator("#character-options"), "Back");
  await checkWoodlandMenu(desktop, baseline, false);
  assert.ok(await desktop.locator("#overworld-options").getByRole("button", {name:"Character",exact:true})
    .evaluate(button => button === document.activeElement));
  const desktopItems = desktop.locator("#items-panel");
  const desktopItemsTrigger = desktop.locator("#overworld-options").getByRole("button", {name:"Items",exact:true});
  await desktopItemsTrigger.press("Enter");
  await desktopItems.getByText("No items are currently available.", {exact:true}).waitFor(timeout);
  await checkWoodlandMenu(desktop, baseline, true);
  const itemOverlay = await woodlandLayout(desktop);
  const inspect = desktopItems.getByRole("button", {name:"Inspect",exact:true});
  await expectUnavailable(desktop, inspect, "No item is currently selected.", "keyboard", "unavailable-desktop");
  assert.deepEqual(await woodlandLayout(desktop), itemOverlay);
  await expectUnavailable(desktop, desktopItems.getByRole("button", {name:"Craft",exact:true}),
    "Crafting is unavailable here.", "mouse");
  await desktopItems.getByText("No items are currently available.", {exact:true}).waitFor(timeout);
  await shot(desktop, "woodland-items-desktop");
  await desktop.keyboard.press("Escape");
  await checkWoodlandMenu(desktop, baseline, false);
  assert.ok(await desktopItemsTrigger.evaluate(button => button === document.activeElement));

  const desktopOptions = desktop.getByRole("dialog", {name:"Options"});
  await click(desktop.locator("#overworld-options"), "Options");
  await desktopOptions.locator('[data-options-action="load"]:enabled').waitFor(timeout);
  await click(desktopOptions, "Load");
  await click(desktopOptions, "Confirm");
  await desktopOptions.waitFor({state:"hidden", ...timeout});
  await desktop.locator("#woodland-context").getByText("Saved session loaded.", {exact:true}).waitFor(timeout);

  await click(desktop.locator("#overworld-options"), "Options");
  await desktopOptions.locator('[data-options-action="quit"]:enabled').waitFor(timeout);
  await click(desktopOptions, "Quit");
  await click(desktopOptions, "Confirm");
  await desktop.getByRole("button", {name:"Start",exact:true}).waitFor(timeout);
  await desktopOptions.waitFor({state:"hidden", ...timeout});
  await desktop.close();

  const touch = await browser.newPage({viewport:{width:667,height:375},hasTouch:true,isMobile:true});
  log.watch(touch, "woodland-touch");
  await touch.addInitScript(({key,value}) => localStorage.setItem(key,value), loadFixture("--woodland"));
  await start(touch);
  await touch.locator("#continue-saved-game").tap(timeout);
  const touchBaseline = await woodlandLayout(touch, true);
  await touch.locator("#overworld-options").getByRole("button", {name:"Character",exact:true}).tap(timeout);
  const touchCharacter = touch.locator("#character-panel");
  await checkMenuSpace(touchCharacter);
  await checkWoodlandMenu(touch, touchBaseline, true);
  await checkSubmenuOptions(touch, touchCharacter, "options-character-mobile", true);
  await checkWoodlandMenu(touch, touchBaseline, true);
  await shot(touch, "woodland-character-mobile");
  await touchCharacter.getByRole("button", {name:"Back",exact:true}).tap(timeout);
  await checkWoodlandMenu(touch, touchBaseline, false);

  const touchItemsTrigger = touch.locator("#overworld-options").getByRole("button", {name:"Items",exact:true});
  const touchItems = touch.locator("#items-panel");
  const tapItemAction = name => touchItems.getByRole("button", {name,exact:true}).tap(timeout);
  await touchItemsTrigger.tap(timeout);
  await checkWoodlandMenu(touch, touchBaseline, true);
  const touchPotion = touchItems.getByRole("button", {name:/Healing Potion x2/i});
  await touchPotion.tap(timeout);
  await tapItemAction("Inspect");
  await touchItems.locator("#items-inspection").waitFor(timeout);
  await checkWoodlandMenu(touch, touchBaseline, true);
  await tapItemAction("Back");
  await touchPotion.waitFor(timeout);
  assert.equal(await touchPotion.getAttribute("aria-pressed"), "true");
  const beforeNotification = await woodlandLayout(touch);
  await expectUnavailable(touch, touchItems.getByRole("button", {name:"Use",exact:true}),
    "This item cannot be used at this location.", "touch", "unavailable-mobile");
  assert.deepEqual(await woodlandLayout(touch), beforeNotification);
  assert.equal(await touchPotion.getAttribute("aria-pressed"), "true");
  await checkMenuSpace(touchItems);
  await checkWoodlandMenu(touch, touchBaseline, true);
  await shot(touch, "woodland-items-mobile");
  await tapItemAction("Back");
  await checkWoodlandMenu(touch, touchBaseline, false);
  assert.ok(await touchItemsTrigger.evaluate(button => button === document.activeElement));
  await touch.close();

  const fixture = loadFixture();
  const mobile = await openMobileCharacter({width:667,height:375}, "mobile", fixture);
  await click(mobile.locator("#character-options"), "Skills");
  const growth = mobile.locator("#growth-summary");
  await growth.waitFor(timeout);
  const points = Number((await growth.innerText()).split(":").at(-1));
  assert.ok(points > 0);
  await mobile.locator("#skill-stats .stat-increase:enabled").first().tap(timeout);
  await growth.getByText("Growth Points: "+(points-1), {exact:true}).waitFor(timeout);
  await shot(mobile, "skills-mobile");
  await click(mobile.locator("#skills-panel"), "Advancement");
  const mobileTier = mobile.locator('#skill-advancement details[data-tier="1"]');
  await mobileTier.locator("summary").tap(timeout);
  const purchase = mobileTier.locator("[data-skill-id=branoc_p01]");
  await purchase.getByRole("button", {name:"Purchase · 2 GP", exact:true}).tap(timeout);
  await purchase.getByText("Purchased", {exact:true}).waitFor(timeout);
  assert.equal(await mobileTier.evaluate(tier => tier.open), true);
  await shot(mobile, "advancement-mobile");
  await click(mobile.locator("#skills-options"), "Back");
  const equipment = await checkEquipment(mobile, "equipment-mobile");
  await click(equipment.locator("#equipment-options"), "Back");
  await click(mobile.locator("#character-options"), "Back");
  await mobile.locator("#screen-badge").getByText("REST", {exact:true}).waitFor(timeout);
  await click(mobile.locator("#overworld-options"), "Items");
  const items = mobile.locator("#items-panel");
  const potion = items.getByRole("button", {name:/Healing Potion x2/i});
  await potion.tap(timeout);
  await checkSubmenuOptions(mobile, items, undefined, true);
  assert.equal(await potion.getAttribute("aria-pressed"), "true");
  await click(items.locator("#items-options"), "Use");
  const target = mobile.locator('#overworld-screen[data-overworld-prototype="healing_targets"] #items-list button').first();
  await target.waitFor(timeout);
  const resources = await target.innerText();
  await checkMenuSpace(items, "Cancel");
  await shot(mobile, "items-target-mobile");
  await click(items.locator("#items-options"), "Cancel");
  await potion.waitFor(timeout);
  assert.equal(await potion.getAttribute("aria-pressed"), "true");
  await click(items.locator("#items-options"), "Use");
  await target.waitFor(timeout);
  assert.equal(await target.innerText(), resources);
  await mobile.keyboard.press("Escape");
  await potion.waitFor(timeout);
  await click(items.locator("#items-options"), "Back");
  await mobile.locator("#screen-badge").getByText("REST", {exact:true}).waitFor(timeout);
  await mobile.context().close();

  const wideMobile = await openMobileCharacter({width:844,height:390}, "wide-mobile", fixture);
  await checkEquipment(wideMobile, "equipment-wide-mobile");
  await log.save();
  console.log("Overworld prototype passed desktop, 667x375 and 844x390 checks");
} catch (error) {
  await log.save(error);
  throw error;
} finally {
  await browser.close();
}
