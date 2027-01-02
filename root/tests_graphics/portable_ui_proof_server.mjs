import {createHash} from "node:crypto";
import {createReadStream} from "node:fs";
import {readFile, stat} from "node:fs/promises";
import {createServer} from "node:http";
import path from "node:path";

const types = {".html":"text/html", ".js":"text/javascript", ".mjs":"text/javascript",
  ".css":"text/css", ".json":"application/json", ".wasm":"application/wasm",
  ".png":"image/png", ".webp":"image/webp", ".m4a":"audio/mp4", ".zip":"application/zip",
  ".py":"text/plain"};
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const pinned = {
  "pyodide.js":"3141b814715a72e59b51b1b18b9ceae5bf19f7c852417e431bb0a34feadf825c",
  "pyodide.asm.mjs":"f7cdc8ece80678ceb712f8e65ebe6d3a83203a180c399865f49612a051693635",
  "pyodide.asm.wasm":"cc36e3cab04fdfc9a63ff13eb52eae2b911bf46c025cc7b281f394bd3de1d5e6",
  "python_stdlib.zip":"fa1957e5777068fc4f7437f96d860ae2fbe9c19732ba06c84e004ec16dd7dd7a",
};

export async function startProofServer(directory, {battleFixture = false, u4Visual = false, storyFixture = false} = {}) {
  const root = path.resolve(directory);
  const pkg = JSON.parse(await readFile(path.join(root, "package/package.json"), "utf8"));
  if (pkg.version !== "314.0.7") throw Error("Proof requires the pinned Pyodide 314.0.7 package");
  const runtimeIdentity = {};
  for (const name of Object.keys(pinned)) {
    runtimeIdentity[name] = digest(await readFile(path.join(root, "package", name)));
    if (runtimeIdentity[name] !== pinned[name]) throw Error(`Unexpected pinned Pyodide resource: ${name}`);
  }
  const html = await readFile(path.join(root, "index.html"), "utf8");
  const runtime = await readFile(path.join(root, "js/pyd4_runtime.js"), "utf8");
  const cdn = "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/";
  const index = "https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/";
  if (!html.includes(cdn) || !runtime.includes(index)) throw Error("Unexpected Pyodide URLs");
  const hook = `
;(() => {
  const factory = window.DDPythonRuntimeFactory;
  ${u4Visual ? "window.__u4VisualResults = [];" : ""}
  window.__portableUiSubmissions = [];
  window.__portableUiResults = [];
  window.__portableUiWrites = [];
  const faults = window.__portableUiFaults = {
    battle: false, view: false, submissions: 0, viewFailures: 0, acceptedBeforeFailure: 0,
  };
  window.DDPythonRuntimeFactory = () => {
    const runtime = factory();
    ${storyFixture ? 'const startGame = runtime.startGame.bind(runtime); runtime.startGame = id => id === "joruun" ? runtime.loadScenario("H01B") : startGame(id);' : ""}
    for (const name of ["startGame", "confirmNewGame", "continueGame", "recoverBattleSettlement"]) {
      const original = runtime[name].bind(runtime);
      runtime[name] = (...args) => {
        window.__portableUiWrites.push({name, args: structuredClone(args)});
        return original(...args);
      };
    }
    ${u4Visual ? "window.__u4Eligibility = () => runtime.combatEligibility();" : ""}
    const submitBattle = runtime.submitBattleIntent.bind(runtime);
    const currentView = runtime.currentView.bind(runtime);
    runtime.submitBattleIntent = (...args) => {
      ++faults.submissions;
      if (faults.battle === "after") return submitBattle(...args).then(result => {
        if (result.accepted) ++faults.acceptedBeforeFailure;
        throw Error("Injected lost battle response");
      });
      if (faults.battle) return Promise.reject(Error("Injected battle transport failure"));
      const result = submitBattle(...args);
      ${u4Visual ? `return result.then(value => {
        window.__u4VisualResults.push({intent:structuredClone(args[0]), accepted:value.accepted,
          batch:structuredClone(value.result_batch ?? null)});
        return value;
      });` : "return result;"}
    };
    runtime.currentView = (...args) => {
      if (faults.view) {
        ++faults.viewFailures;
        return Promise.reject(Error("Injected view transport failure"));
      }
      return currentView(...args);
    };
    const submit = runtime.submit.bind(runtime);
    runtime.submit = (payload, ...args) => {
      window.__portableUiSubmissions.push(structuredClone(payload));
      return submit(payload, ...args);
    };
    const submitAcknowledged = runtime.submitAcknowledged.bind(runtime);
    window.__portableUiCurrentView = () => runtime.currentView();
    window.__portableUiAdvance = async () => {
      await submit({kind:"overworld_action", action:"options"});
      return submit({kind:"overworld_action", action:"back"});
    };
    runtime.submitAcknowledged = async (payload, ...args) => {
      window.__portableUiSubmissions.push(structuredClone(payload));
      const result = await submitAcknowledged(payload, ...args);
      window.__portableUiResults.push({accepted:result.accepted, reason:result.reason});
      return result;
    };
    return runtime;
  };
})();`;
  const server = createServer(async (request, response) => {
    try {
      const pathname = decodeURIComponent(new URL(request.url, "http://localhost").pathname);
      const relative = pathname === "/" ? "index.html" : pathname.slice(1);
      const filename = path.resolve(root, relative);
      if (!filename.startsWith(root + path.sep)) throw Error("Invalid path");
      const type = types[path.extname(filename)] || "application/octet-stream";
      response.setHeader("Content-Type", type);
      response.setHeader("Cache-Control", "no-store");
      if (relative === "index.html") return response.end(html.replace(cdn, "/package/"));
      if (relative === "js/pyd4_runtime.js") return response.end(runtime.replace(index, "/package/") + hook);
      if (u4Visual && relative === "woodland/scene.mjs") {
        const scene = await readFile(filename, "utf8");
        const draw = "function draw(now) {";
        const impact = "if (!disposed && !signal.aborted) feedback();";
        const terminal = "await wait(Math.max(420,...Array.from(ready.values(),duration)),signal);";
        if (!scene.includes(draw) || !scene.includes(impact) || !scene.includes(terminal))
          throw Error("Unexpected U4 scene capture hooks");
        return response.end(scene.replace(draw, `${draw}\n    now = globalThis.__u4FrozenSceneTime ?? now;`)
          .replace(impact, `${impact}\n    if (!disposed && !signal.aborted) await globalThis.__u4HoldPlayback?.(event, signal);`)
          .replace(terminal, `await globalThis.__u4HoldPlayback?.(event, signal);\n      ${terminal}`));
      }
      if ((battleFixture || u4Visual || storyFixture) && relative === "python/dd_bridge.py") {
        // Normalize the isolated U4 witness after opening actions have resolved.
        const bridge = await readFile(filename, "utf8");
        const storyHook = storyFixture ? [
          "",
          "_story_load_scenario = BrowserRuntime.load_scenario",
          "def _story_fixture_load(self, code):",
          "    _story_load_scenario(self, code)",
          '    self._game.story_state.complete_event("m8_story_reliquary_echo")',
          "    return self.current_view()",
          "BrowserRuntime.load_scenario = _story_fixture_load",
          "",
        ].join("\n") : "";
        return response.end(bridge + storyHook + `\n_u4_initialize_battle = OverworldSession._initialize_active_battle_view\n` +
          `def _u4_initialize_fixture(self, battle):\n` +
          `    view = _u4_initialize_battle(self, battle)\n` +
          `    if (self.game_state.player_state.drifter_id == "branoc"\n` +
          `            and not getattr(self, "_u4_normalized", False)):\n` +
          `        self._u4_normalized = True\n` +
          `        health = self.game_state.player_state.health\n` +
          `        health.current = health.maximum - 1\n` +
          `        view = self.current_view()\n` +
          `    return view\n` +
          `OverworldSession._initialize_active_battle_view = _u4_initialize_fixture\n` +
          (u4Visual ? `\nimport random as _u4_random\n_u4_random.seed(431)\n` : ""));
      }
      if (!(await stat(filename)).isFile()) throw Error("Not a file");
      createReadStream(filename).on("error", () => response.destroy()).pipe(response);
    } catch {
      response.writeHead(404).end();
    }
  });
  await new Promise((resolve, reject) => server.once("error", reject).listen(0, "127.0.0.1", resolve));
  return {url:`http://127.0.0.1:${server.address().port}/?portable_ui=1`, runtimeIdentity,
    close:() => new Promise(resolve => server.close(resolve))};
}
