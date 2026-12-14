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
function loadFixture() {
  for (const python of [process.env.DD_TEST_PYTHON, "python3", "python"].filter(Boolean)) {
    try {
      return JSON.parse(execFileSync(python, [fixturePath], {encoding:"utf8"}));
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

async function checkOptions(page) {
  const actions = page.locator("#overworld-options");
  const options = page.locator("#overworld-settings");
  assert.equal(await options.isVisible(), false);
  assert.equal(await page.locator("#open-options").isVisible(), false);
  await click(actions, "Options");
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
  await click(actions, "Back");
  await options.waitFor({state:"hidden", ...timeout});
  await click(actions, "Options");
  assert.equal(await slider.inputValue(), "45");
  assert.equal(await readVolume(), 0.45);
  assert.equal(await options.locator("#music-volume-value").innerText(), "45%");
  await shot(page, "options-desktop");
  await click(actions, "Back");
  await options.waitFor({state:"hidden", ...timeout});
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
  await click(desktop.locator("#overworld-options"), "Character");
  const character = desktop.locator('#overworld-screen[data-overworld-prototype="character"]');
  await character.locator("#character-name").waitFor(timeout);
  assert.match(await character.locator("#character-name").innerText(), /Ser Branoc/);
  await checkMenuSpace(character.locator("#character-panel"));
  await shot(desktop, "character-desktop");
  await click(character.locator("#character-options"), "Skills");
  const skills = desktop.locator("#skills-panel");
  await click(skills, "Loadout");
  assert.equal(await skills.locator("#skill-loadout").isVisible(), true);
  assert.equal(await skills.locator("#skill-advancement").isVisible(), false);
  await click(skills, "Advancement");
  assert.equal(await skills.locator("#skill-advancement").isVisible(), true);
  await checkMenuSpace(skills);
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
  await desktop.close();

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
