// Capture the pinned browser painter, not a candidate evaluator's output.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {createServer} from "node:http";
import {readFile, writeFile, mkdir} from "node:fs/promises";
import path from "node:path";
import {chromium} from "playwright";

const [siteArg, outputArg, revision, mode] = process.argv.slice(2);
if (!siteArg || !outputArg || !revision || !/^[a-f0-9]{40}$/.test(revision) ||
    !["--record", "--verify", "--catalog", "--frames"].includes(mode)) {
  throw new Error("Usage: node presentation_reference.mjs <built-site> <fixture.json> <source-sha> --record|--verify|--catalog|--frames");
}
const site = path.resolve(siteArg);
const output = path.resolve(outputArg);
assert.equal(path.extname(output), ".json", "Fixture output must be a JSON file");
const inputFile = output.slice(0, -5) + ".inputs.json";
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const mime = {".html":"text/html", ".js":"text/javascript", ".mjs":"text/javascript",
  ".json":"application/json", ".css":"text/css", ".png":"image/png", ".webp":"image/webp",
  ".zip":"application/zip", ".py":"text/plain", ".wasm":"application/wasm", ".m4a":"audio/mp4",
  ".svg":"image/svg+xml", ".ttf":"font/ttf"};

const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url, "http://127.0.0.1");
    if (url.pathname === "/__presentation_reference__") {
      res.writeHead(200, {"Content-Type":"text/html"});
      res.end("<!doctype html><html><body></body></html>");
      return;
    }
    const name = decodeURIComponent(url.pathname).replace(/^\/+/, "") || "index.html";
    const file = path.resolve(site, name);
    const relative = path.relative(site, file);
    if (relative.startsWith("..") || path.isAbsolute(relative)) throw new Error("Invalid path");
    const bytes = await readFile(file);
    res.writeHead(200, {"Content-Type":mime[path.extname(file)] ?? "application/octet-stream"});
    res.end(bytes);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
const base = `http://127.0.0.1:${server.address().port}/`;
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
let browser;

function replaceOnce(source, from, to) {
  assert.equal(source.split(from).length, 2, `Reference hook changed: ${from}`);
  return source.replace(from, to);
}

// Only the served test copy is instrumented. Production source and clocks stay intact.
function instrument(source) {
  const start = source.indexOf("function wait(ms, signal) {");
  const end = source.indexOf("export function createScene", start);
  assert.ok(start >= 0 && end > start);
  source = source.slice(0, start) +
    "function wait(ms, signal) { return globalThis.__proofClock.wait(ms, signal); }\n\n" +
    source.slice(end);
  source = source.replaceAll("performance.now()", "globalThis.__proofClock.now");
  source = source.replaceAll("requestAnimationFrame(draw)", "globalThis.__proofClock.raf(draw)");
  source = source.replaceAll("cancelAnimationFrame(frame)", "globalThis.__proofClock.cancel(frame)");
  source = replaceOnce(source, "    paint(pictures);",
    "    paint(pictures);\n    globalThis.__proofRaw = structuredClone(pictures);\n" +
    "    globalThis.__proofPaint = globalThis.__readPaint(world);");
  source = replaceOnce(source, "    sequence = {start:globalThis.__proofClock.now,event,action,approach,retreat,hit,lead,actionTime,end,route};",
    "    globalThis.__proofTiming = {lead, actionTime, visualImpact, end, approach, retreat, layers:action?.layers ?? []};\n" +
    "    sequence = {start:globalThis.__proofClock.now,event,action,approach,retreat,hit,lead,actionTime,end,route};");
  source = replaceOnce(source, "      terminalPose = {poses:ready,start:globalThis.__proofClock.now};",
    "      globalThis.__proofTiming = {lead:0, actionTime:0, visualImpact:0, " +
    "end:Math.max(420,...Array.from(ready.values(),duration)), approach:null, retreat:null, layers:[]};\n" +
    "      terminalPose = {poses:ready,start:globalThis.__proofClock.now};");
  return source;
}

async function liveCase(id, move) {
  const page = await browser.newPage({reducedMotion:"reduce", viewport:{width:1440,height:900}});
  try {
    await page.addInitScript(() => {
      window.__proofCues = [];
      document.addEventListener("woodland-result", event => window.__proofCues.push(event.detail), true);
    });
    await page.route("**/js/pyd4_runtime.js", async route => {
      const response = await route.fetch();
      const hook = `\n;(() => {
        const factory = window.DDPythonRuntimeFactory;
        window.DDPythonRuntimeFactory = () => {
          const runtime = factory();
          const submit = runtime.submitBattleIntent;
          runtime.submitBattleIntent = async intent => {
            const before = await runtime.combatEligibility();
            const result = await submit(intent);
            (window.__proofCommands ??= []).push({intent, before, accepted:result.accepted,
              batch:result.result_batch, view:result.view && {screen:result.view.screen,
                route_id:result.view.route_id, route_node_id:result.view.route_node_id,
                interaction_phase:result.view.interaction_phase, settlement_pending:result.view.settlement_pending}});
            return result;
          };
          return runtime;
        };
      })();`;
      await route.fulfill({response, body:(await response.text()) + hook});
    });
    await page.route("**/python/dd_bridge.py", async route => {
      const response = await route.fetch();
      await route.fulfill({response, body:(await response.text()) +
        "\nimport random as _proof_random\n_proof_random.seed(431)\n"});
    });
    await page.goto(base + "?graphics=approach", {waitUntil:"domcontentloaded"});
    await page.waitForFunction(() => window.__DD_BROWSER_READY__, null, {timeout:180000});
    await page.getByRole("button", {name:"Start", exact:true}).click();
    await page.locator(`#drifter-options [data-drifter-id="${id}"]`).click();
    await page.getByRole("button", {name:"Enter Battle", exact:true}).click();
    const battle = page.locator("#woodland-battle");
    const controls = page.locator(".woodland-controls");
    await page.locator('#woodland-battle[data-stage="commands"]').waitFor({timeout:30000});
    if (process.env.DD_PRESENTATION_EVIDENCE_DIR) {
      await mkdir(process.env.DD_PRESENTATION_EVIDENCE_DIR, {recursive:true});
      // The live page uses the unmodified painter; only the gameplay recorder is injected.
      await page.screenshot({path:path.join(process.env.DD_PRESENTATION_EVIDENCE_DIR, `${id}-live.png`)});
    }
    const opening = await page.evaluate(async () => ({
      eligibility:await window.DDCombatOperations.getEligibility(),
      batch:await window.DDCombatOperations.getResultBatch(),
    }));
    for (let turn = 0; turn < 20; turn++) {
      if (await battle.isHidden()) break;
      await controls.getByRole("button", {name:"Attack", exact:true}).click();
      await controls.locator("button[data-actor]:not(:disabled)").first().click();
      await controls.getByRole("button", {name:move, exact:true}).click();
      await page.waitForFunction(() => {
        const host = document.querySelector("#woodland-battle");
        return host.hidden || host.dataset.stage === "commands";
      }, null, {timeout:30000});
    }
    assert.ok(await battle.isHidden(), `${id} did not complete the real encounter`);
    const commands = await page.evaluate(() => window.__proofCommands);
    const cues = await page.evaluate(() => window.__proofCues);
    assert.ok(commands?.length && commands.every(item => item.accepted && item.batch));
    assert.ok(cues.length, `No live presentation feedback for ${id}`);
    const eventIds = new Set([opening.batch, ...commands.map(item => item.batch)]
      .flatMap(batch => batch?.events ?? []).map(event => event.event_id));
    assert.ok(cues.every(cue => eventIds.has(cue.eventId)), "Feedback must refer to a captured result event");
    return {id, opening, commands, cues};
  } finally { await page.close(); }
}

async function replay(input, sceneSource) {
  const page = await browser.newPage({viewport:{width:1920,height:1080}});
  try {
    const frameDir = mode === "--frames" ? process.env.DD_PRESENTATION_FRAME_DIR : null;
    if (frameDir) await page.exposeFunction("__captureProof", async time => {
      await page.screenshot({path:path.join(frameDir, `${input.name}-${time}.png`)});
    });
    await page.route("**/woodland/scene.mjs", route => route.fulfill({
      contentType:"text/javascript", body:instrument(sceneSource),
    }));
    await page.addInitScript(() => {
      let next = 1;
      const frames = new Map(), timers = [];
      window.__proofClock = {now:0, frames, timers,
        raf(fn) { const id = next++; frames.set(id, fn); return id; },
        cancel(id) { frames.delete(id); },
        wait(ms, signal) {
          return new Promise(resolve => {
            if (signal.aborted) { resolve(); return; }
            const timer = {at:this.now + ms, resolve};
            timers.push(timer);
            signal.addEventListener("abort", () => {
              const index = timers.indexOf(timer);
              if (index >= 0) timers.splice(index, 1);
              resolve();
            }, {once:true});
          });
        },
        async advance(time) {
          if (time < this.now) throw new Error("Clock cannot move backwards");
          while (true) {
            timers.sort((a,b) => a.at-b.at);
            if (!timers.length || timers[0].at > time) break;
            const timer = timers.shift();
            this.now = timer.at; timer.resolve();
            await new Promise(resolve => setTimeout(resolve, 0));
          }
          this.now = time;
          const pending = [...frames.values()]; frames.clear();
          for (const frame of pending) frame(time);
        },
      };
      window.__readPaint = world => Array.from(world.children, layer => {
        const image = layer.firstElementChild;
        const matrix = new DOMMatrixReadOnly(layer.style.transform);
        const source = new DOMMatrixReadOnly(image.style.transform);
        const w = parseFloat(layer.style.width), h = parseFloat(layer.style.height);
        return {id:layer.dataset.layer, clip:layer.dataset.clip,
          src:[-source.e || 0, -source.f || 0, w, h],
          rect:[matrix.e, matrix.f, w*matrix.a, h*matrix.d],
          opacity:Number(layer.style.opacity), order:Number(layer.style.zIndex)};
      }).sort((a,b) => a.order-b.order);
    });
    await page.goto(base + "__presentation_reference__");
    if (frameDir) {
      await page.addStyleTag({url:base + "woodland/woodland.css"});
      await page.evaluate(() => {
        document.body.style.cssText = "margin:0;background:#171b16";
      });
    }
    return await page.evaluate(async input => {
      const {createScene} = await import("/woodland/scene.mjs");
      const {actorLayout, woodlandExploration} = await import("/woodland/projection.mjs");
      const {catalog} = await import("/woodland/catalog.mjs");
      const clock = window.__proofClock;
      let sceneId, actors;
      if (input.rest) {
        const location = woodlandExploration({route_id:"surface",
          route_node_id:"surface_rest_after_warrior_solo", screen:"rest", lead_drifter_id:"branoc"});
        ({sceneId, actors} = location);
      } else {
        sceneId = catalog.battleScenes[input.node];
        actors = actorLayout({combatants:input.combatants});
      }
      actors = actors.map(({instance_id,content_id,side,alive,anchor}) =>
        ({instance_id,content_id,side,alive,anchor}));
      const viewport = document.createElement("div"); document.body.append(viewport);
      if (window.__captureProof) {
        viewport.className = "woodland-viewport";
        viewport.style.cssText = "position:relative;width:1920px;height:1080px;margin:0;border:0;overflow:hidden";
      }
      const scene = createScene(viewport, actors, sceneId);
      await scene.start();
      const cues = [];
      let playing;
      if (input.event) {
        playing = scene.play(input.event, () => cues.push({time:clock.now, id:input.event.event_id}),
          new AbortController().signal, false);
        let failure;
        playing.catch(error => { failure = error; });
        const deadline = performance.now() + 30000;
        while (!window.__proofTiming) {
          if (failure) throw new Error(`Reference playback failed: ${failure.stack ?? failure}`);
          if (performance.now() > deadline) throw new Error("Reference playback did not start");
          await new Promise(resolve => setTimeout(resolve, 5));
        }
      }
      const timing = window.__proofTiming ?? null;
      const times = new Set([0, 1, 79, 80, 239, 240, 1279, 1280, 5119, 5120]);
      function boundary(t) { if (Number.isFinite(t)) for (const d of [-1,0,1]) if (t+d >= 0) times.add(t+d); }
      if (timing) {
        for (const t of [timing.lead, timing.lead+timing.actionTime, timing.visualImpact, timing.end]) boundary(t);
        if (timing.approach) { boundary(timing.approach.entry); boundary(timing.approach.entry+timing.approach.travel); }
        if (timing.retreat) boundary(timing.lead+timing.actionTime+timing.retreat.entry+timing.retreat.travel);
        for (const layer of timing.layers) {
          boundary(timing.lead+layer.offset);
          if (layer.flight) {
            if (input.name.startsWith("catalog-")) boundary(timing.lead+layer.offset+Math.floor(layer.flight/2));
            boundary(timing.lead+layer.offset+layer.flight);
          }
        }
        if (input.name.startsWith("catalog-")) {
          const action = catalog.actions[input.event?.action_content_id];
          let t = timing.lead;
          for (const dt of catalog.clips[action?.clip]?.times ?? []) { boundary(t); t += dt; }
          const hit = catalog.actors[actors.find(a => a.instance_id === input.event?.target_instance_id)?.content_id]?.hit;
          t = timing.visualImpact;
          for (const dt of catalog.clips[hit]?.times ?? []) { boundary(t); t += dt; }
          for (const layer of timing.layers) {
            t = timing.lead+layer.offset;
            for (const dt of catalog.clips[layer.clip]?.times ?? []) { boundary(t); t += dt; }
          }
        }
      }
      const limit = timing ? timing.end+1 : 5120;
      const samples = [];
      if (window.__captureProof && timing) {
        const layerSamples = timing.layers.flatMap(layer => {
          const length = layer.flight ?? (catalog.clips[layer.clip]?.times ?? []).reduce((a,b) => a+b, 0);
          return [timing.lead+layer.offset, timing.lead+layer.offset+Math.floor(length/2),
            timing.lead+layer.offset+Math.max(0,length-1)];
        });
        const selected = [...new Set([0, Math.floor(timing.lead/2), timing.lead+Math.floor(timing.actionTime/2),
          Math.max(0,timing.visualImpact-1), timing.visualImpact, timing.visualImpact+100,
          Math.max(0,timing.end-1), ...layerSamples])]
          .filter(t => t < limit).sort((a,b) => a-b);
        for (const time of selected) { await clock.advance(time); await window.__captureProof(time); }
        await clock.advance(limit); await playing; scene.dispose();
        return {sceneId, actors, timing, frameTimes:selected};
      }
      for (const time of [...times].filter(t => t <= limit).sort((a,b) => a-b)) {
        await clock.advance(time);
        samples.push({time, raw:window.__proofRaw, pictures:window.__proofPaint});
      }
      if (playing) { await clock.advance(limit); await playing; }
      scene.dispose();
      return {sceneId, actors, timing, samples, cues};
    }, input);
  } finally { await page.close(); }
}

try {
  browser = await chromium.launch(executablePath ? {executablePath, args:["--ignore-certificate-errors"]} : {});
  const sceneSource = await readFile(path.join(site, "woodland", "scene.mjs"), "utf8");
  const catalog = await readFile(path.join(site, "woodland", "catalog.json"));
  const projection = await readFile(path.join(site, "woodland", "projection.mjs"));
  const catalogModule = await readFile(path.join(site, "woodland", "catalog.mjs"));
  const hashes = {scene:sha(sceneSource), projection:sha(projection), catalog:sha(catalog)};
  let inputs;
  let expected;
  let liveEvidence;
  if (mode === "--frames") {
    const frameDir = process.env.DD_PRESENTATION_FRAME_DIR;
    assert.ok(frameDir, "Set DD_PRESENTATION_FRAME_DIR to a new evidence directory");
    await mkdir(frameDir, {recursive:false});
    const fixture = JSON.parse(await readFile(inputFile, "utf8"));
    const defaultNames = ["catalog-branoc_starting_crestgrave_reaping-hit", "catalog-branoc_starting_crestgrave_reaping-miss",
      "catalog-zhaivra_starting_mournpoint_verdict-hit", "catalog-azhvielle_starting_mournglass_bloom-hit",
      "catalog-enemy_goblin_lord_move_black_banner_flame-hit"];
    const names = process.env.DD_PRESENTATION_FRAME_CASES?.split(",") ?? defaultNames;
    assert.ok(names.length && new Set(names).size === names.length && names.every(name => /^[a-z0-9_-]+$/.test(name)),
      "Frame case names must be unique safe identifiers");
    inputs = names.map(name => {
      const input = fixture.inputs.find(item => item.name === name);
      assert.ok(input, `Missing frame input ${name}`); return input;
    });
    const captures = [];
    for (const input of inputs) captures.push({name:input.name, ...await replay(input, sceneSource)});
    const inputs_sha256 = sha(await readFile(inputFile));
    const frames_sha256 = {};
    for (const capture of captures) for (const time of capture.frameTimes) {
      const name = `${capture.name}-${time}.png`;
      frames_sha256[name] = sha(await readFile(path.join(frameDir, name)));
    }
    await writeFile(path.join(frameDir, "manifest.json"), JSON.stringify({revision, hashes,
      catalog_module_sha256:sha(catalogModule), inputs_sha256, frames_sha256, captures}, null, 2) + "\n");
    console.log(`DD_PRESENTATION|FRAMES|PASS|${captures.length} sequences`);
  } else if (mode === "--catalog") {
    const catalog = JSON.parse(await readFile(path.join(site, "woodland", "catalog.json"), "utf8"));
    inputs = [];
    const nodes = {goblin:"surface_goblin_solo", goblin_warrior:"surface_warrior_solo",
      goblin_shaman:"surface_shaman_solo", goblin_elite:"surface_elite_patrol", goblin_lord:"surface_goblin_lord"};
    for (const key of Object.keys(catalog.actions)) {
      const owner = Object.keys(catalog.actors).find(id => key.startsWith(id + "_starting_") ||
        key.startsWith("enemy_" + id + "_move_"));
      assert.ok(owner, "Unmapped authored action: " + key);
      const enemy = owner.startsWith("goblin");
      const combatants = [
        {instance_id:"hero", content_id:enemy ? "branoc" : owner, side:"drifter", ordinal:1, alive:true},
        {instance_id:"foe", content_id:enemy ? owner : "goblin", side:"enemy", ordinal:1, alive:true},
      ];
      for (const hit of [true, false]) inputs.push({name:`catalog-${key}-${hit ? "hit" : "miss"}`,
        node:nodes[enemy ? owner : "goblin"], combatants, event:{event_id:key + (hit ? ":hit" : ":miss"),
          event_type:hit ? "damage" : "miss", actor_instance_id:enemy ? "foe" : "hero",
          target_instance_id:enemy ? "hero" : "foe", action_content_id:key, hit, damage:hit ? 1 : 0}});
    }
    const mixed = [
      {instance_id:"hero",content_id:"branoc",side:"drifter",ordinal:1,alive:true},
      {instance_id:"ally",content_id:"azhvielle",side:"drifter",ordinal:2,alive:true},
      {instance_id:"lord",content_id:"goblin_lord",side:"enemy",ordinal:1,alive:true},
      {instance_id:"guard",content_id:"goblin_warrior",side:"enemy",ordinal:2,alive:true},
      {instance_id:"goblin",content_id:"goblin",side:"enemy",ordinal:3,alive:true},
    ];
    for (const hit of [true,false]) inputs.push({name:`catalog-mixed-boss-${hit ? "hit" : "miss"}`,
      node:"surface_goblin_lord", combatants:mixed, event:{event_id:`boss:${hit}`, event_type:hit ? "damage" : "miss",
        actor_instance_id:"lord", target_instance_id:"ally", action_content_id:"enemy_goblin_lord_move_black_banner_flame",
        hit, damage:hit ? 1 : 0}});
    for (const outcome of ["victory","defeat"]) inputs.push({name:`catalog-mixed-${outcome}`,
      node:"surface_goblin_lord", combatants:mixed, event:{event_id:outcome,event_type:outcome}});
  } else if (mode === "--verify") {
    expected = JSON.parse(await readFile(output, "utf8"));
    assert.deepEqual(hashes, expected.reference_hashes, "Built reference differs from pinned fixture");
    const bytes = await readFile(inputFile);
    assert.equal(sha(bytes), expected.inputs_sha256, "Reference inputs changed");
    inputs = JSON.parse(bytes).inputs;
  } else {
    inputs = [];
    liveEvidence = [];
    for (const [id, move] of [["branoc","Crestgrave Reaping"],["zhaivra","Mournpoint Verdict"]]) {
      const live = await liveCase(id, move);
      console.log(`DD_PRESENTATION|LIVE|PASS|${id}|${live.commands.length} commands`);
      assert.ok(Array.isArray(live.opening.batch?.events), `Missing opening batch for ${id}`);
      const compact = value => ({battle_id:value.battle_id, revision:value.revision, route_id:value.route_id,
        route_node_id:value.route_node_id, encounter_id:value.encounter_id,
        actor_instance_id:value.actor_instance_id, combatants:value.combatants});
      liveEvidence.push({id, seed:431, cues:live.cues, opening:{eligibility:compact(live.opening.eligibility), batch:live.opening.batch},
        commands:live.commands.map(item => ({intent:item.intent, before:compact(item.before), batch:item.batch, view:item.view}))});
      const first = live.commands.find(item => item.batch.events.some(event => event.action_content_id &&
        event.actor_instance_id === item.before.actor_instance_id));
      assert.ok(first, `No authored player action for ${id}`);
      const action = first.batch.events.find(event => event.action_content_id && event.actor_instance_id === first.before.actor_instance_id);
      inputs.push({name:id, node:first.before.route_node_id, combatants:first.before.combatants,
        intent:first.intent, batch:first.batch, event:action});
      if (id === "branoc") {
        const last = live.commands.find(item => item.batch.events.some(event => ["victory","defeat"].includes(event.event_type)));
        assert.ok(last, "No terminal result in real Branoc encounter");
        const terminal = last.batch.events.find(event => ["victory","defeat"].includes(event.event_type));
        inputs.push({name:"terminal", node:last.before.route_node_id, combatants:last.before.combatants,
          intent:last.intent, batch:last.batch, event:terminal});
      }
    }
    inputs.push({name:"woodland-rest", rest:true});
  }
  if (mode === "--frames") {
    // Frame capture must not rewrite the reference fixture used to drive it.
  } else {
  const cases = [];
  for (const input of inputs) {
    console.log(`DD_PRESENTATION|REPLAY|${input.name}`);
    const first = await replay(input, sceneSource);
    if (mode !== "--catalog") {
      const second = await replay(input, sceneSource);
      assert.deepEqual(second, first, `Non-deterministic browser reference: ${input.name}`);
    }
    cases.push({name:input.name, ...first});
  }
  if (expected) {
    assert.equal(expected.source_revision, revision, "Reference revision differs");
    assert.deepEqual(JSON.parse(JSON.stringify(cases)), expected.cases, "Browser reference changed");
  } else {
    const source = JSON.stringify({schema:1, inputs, live_evidence:liveEvidence}, null, 2) + "\n";
    const fixture = {schema:2, source_revision:revision, reference_hashes:hashes, inputs_sha256:sha(source), cases};
    await mkdir(path.dirname(output), {recursive:true});
    await writeFile(inputFile, source);
    await writeFile(output, JSON.stringify(fixture, null, 2) + "\n");
  }
  console.log(`DD_PRESENTATION|REFERENCE|PASS|${cases.length} cases|${browser.version()}`);
  }
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.close(resolve));
}
