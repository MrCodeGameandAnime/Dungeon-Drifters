(function () {
  "use strict";

  const PYODIDE_VERSION = "314.0.7";
  const INDEX_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;

  window.DDPythonRuntimeFactory = function () {
    let pyodide = null;

    function unwrap(proxy) {
      const value = proxy && typeof proxy.toJs === "function" ? proxy.toJs() : proxy;
      if (proxy && typeof proxy.destroy === "function") proxy.destroy();
      return value;
    }

    async function pythonJson(expression) {
      const result = unwrap(await pyodide.runPythonAsync(expression));
      return JSON.parse(result);
    }

    function set(name, value) {
      pyodide.globals.set(name, value);
    }

    return {
      isReady() {
        return pyodide !== null;
      },
      async boot() {
        if (typeof loadPyodide !== "function") {
          throw new Error("Pyodide loader did not initialize");
        }
        pyodide = await loadPyodide({ indexURL: INDEX_URL });
        const archiveResponse = await fetch("game/dd_runtime.zip");
        if (!archiveResponse.ok) {
          throw new Error(`game/dd_runtime.zip returned HTTP ${archiveResponse.status}`);
        }
        pyodide.FS.writeFile(
          "/dd_runtime.zip",
          new Uint8Array(await archiveResponse.arrayBuffer()),
        );
        pyodide.runPython("import sys\nsys.path.insert(0, '/')\nsys.path.insert(0, '/dd_runtime.zip')");
        const bridgeResponse = await fetch("python/dd_bridge.py");
        if (!bridgeResponse.ok) {
          throw new Error(`python/dd_bridge.py returned HTTP ${bridgeResponse.status}`);
        }
        pyodide.FS.writeFile("/dd_bridge.py", await bridgeResponse.text());
        const bootResponse = await fetch("python/boot.py");
        if (!bootResponse.ok) {
          throw new Error(`python/boot.py returned HTTP ${bootResponse.status}`);
        }
        await pyodide.runPythonAsync(await bootResponse.text());
        return pythonJson("boot()");
      },
      call: pythonJson,
      set,
      startupStatus() {
        return pythonJson("startup_status_json()");
      },
      requestNewGame() {
        return pythonJson("request_new_game_json()");
      },
      continueGame() {
        return pythonJson("continue_game_json()");
      },
      confirmNewGame(confirmed) {
        set("_confirmed_new_game_json", confirmed ? "true" : "false");
        return pythonJson("confirm_new_game_json(_confirmed_new_game_json)");
      },
      startGame(drifterId) {
        set("_selected_drifter_id", drifterId);
        return pythonJson("start_game_json(_selected_drifter_id)");
      },
      loadScenario(code) {
        set("_shortcut_code", code);
        return pythonJson("load_scenario_json(_shortcut_code)");
      },
      currentView() {
        return pythonJson("current_view_json()");
      },
      combatEligibility() {
        return pythonJson("combat_eligibility_json()");
      },
      combatResultBatch() {
        return pythonJson("combat_result_batch_json()");
      },
      currentExpeditionClockText() {
        return pythonJson("current_expedition_clock_text_json()");
      },
      submit(command) {
        set("_browser_command_json", JSON.stringify(command));
        return pythonJson("submit_json(_browser_command_json)");
      },
      submitAcknowledged(command, expectedState) {
        set("_browser_command_json", JSON.stringify({command, expected_state: expectedState}));
        return pythonJson("submit_acknowledged_json(_browser_command_json)");
      },
      submitBattleIntent(intent) {
        set("_battle_intent_json", JSON.stringify(intent));
        return pythonJson("submit_battle_intent_json(_battle_intent_json)");
      },
      recoverBattleSettlement() {
        return pythonJson("recover_battle_settlement_json()");
      },
    };
  };
})();
