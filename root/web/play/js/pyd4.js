(function () {
  "use strict";

  let state = null;
  let drifters = [];
  let expeditionStatusRefreshInFlight = false;
  let startup = null;
  const params = new URLSearchParams(window.location.search);
  const preview = params.get("graphics");
  const woodlandEnabled = preview === "woodland" || preview === "approach";
  const overworldPrototype = woodlandEnabled && params.get("overworld") !== "classic";
  let routeScene = null;
  let routeDestination = null;
  let exploration = null;
  let woodland = null;
  let woodlandVersion = 0;
  let classicUntilExit = false;
  let woodlandModule;

  function beginWoodlandHandoff(destination) {
    $("app").dataset.woodlandHandoff = destination;
    $(destination === "combat" ? "overworld-screen" : "woodland-battle").inert = true;
  }

  function finishWoodlandHandoff() {
    delete $("app").dataset.woodlandHandoff;
    $("overworld-screen").inert = false;
    $("woodland-battle").inert = false;
  }

  function revealWoodland() {
    if ($("app").dataset.woodlandHandoff !== "combat") return;
    $("overworld-screen").hidden = true;
    clearExploration();
    finishWoodlandHandoff();
  }

  function clearWoodland() {
    woodlandVersion++;
    woodland?.dispose();
    woodland = null;
    const host = $("woodland-battle");
    host.hidden = true;
    host.removeAttribute("aria-busy");
    $("battle-screen").inert = false;
  }

  function clearRouteScene() {
    routeScene?.dispose();
    routeScene = null;
    routeDestination = null;
  }

  function renderRouteScene(view) {
    const menuOverRest = routeDestination?.screen === "rest" && $("overworld-screen").hasAttribute("data-overworld-prototype");
    if (routeDestination?.screen !== view.screen && !menuOverRest) {
      clearRouteScene();
    } else if (routeDestination && !routeScene) {
      const {module, sceneId} = routeDestination;
      routeScene = module.mountRouteScene($("route-panel"), sceneId);
    }
  }

  function clearExploration() {
    exploration?.scene.dispose();
    exploration = null;
    $("overworld-screen").removeAttribute("data-woodland-main");
    $("overworld-screen").removeAttribute("data-woodland-character");
    overworldRenderer.setWoodlandHud(null);
  }

  async function renderExploration(view) {
    const main = view.screen === "main";
    const screen = $("overworld-screen");
    if (screen.hasAttribute("data-woodland-character")) return;
    if (!main) {
      screen.removeAttribute("data-woodland-main");
      overworldRenderer.setWoodlandHud(null);
    }
    if (!overworldPrototype || !view.route_location || (!main && !exploration)) {
      clearExploration();
      return;
    }
    try {
      const module = await (woodlandModule ??= import("../woodland/battle.mjs"));
      if (state !== view) return;
      const projection = module.woodlandExploration(view);
      if (!projection) {
        clearExploration();
        return;
      }
      const key = [projection.sceneId, projection.actors[0].content_id].join(":");
      if (exploration?.key !== key) {
        clearExploration();
        const scene = module.mountRouteScene($("route-panel"), projection.sceneId, projection.actors);
        exploration = {key, scene};
      }
      const {scene} = exploration;
      const ready = await scene.ready;
      if (state !== view || exploration?.scene !== scene) return;
      if (ready) {
        screen.toggleAttribute("data-woodland-main", main);
        overworldRenderer.setWoodlandHud(main ? view : null);
      } else clearExploration();
    } catch (error) {
      if (state !== view) return;
      clearExploration();
      console.warn("Woodland exploration artwork could not load", error);
    }
  }

  async function showWoodland(view) {
    const version = ++woodlandVersion;
    const host = $("woodland-battle");
    const legacy = $("battle-screen");
    legacy.inert = true;
    legacy.hidden = true;
    host.hidden = false;
    host.setAttribute("aria-busy", "true");
    host.textContent = "Preparing the battlefield…";
    const current = () => version === woodlandVersion && state === view;
    try {
      const module = await (woodlandModule ??= import("../woodland/battle.mjs"));
      if (!current()) return;
      const eligibility = await runtime.combatEligibility();
      if (!current()) return;
      if (module.sceneAvailable(eligibility) &&
          (eligibility.action_opportunity || view.settlement_pending)) {
        const openingBatch = await window.DDCombatOperations.getResultBatch();
        if (!current()) return;
        host.removeAttribute("aria-busy");
        const exit = (next, classic) => {
          if (!classic && next.screen === "main") overworldRenderer.markBattleResults(next);
          // Keep the settled frame visible while its same-location replacement is decoded.
          const sameScene = !classic && overworldPrototype && next.screen === "main" &&
            module.woodlandExploration(next)?.sceneId === host.querySelector(".woodland-viewport")?.dataset.scene;
          if (sameScene) beginWoodlandHandoff("overworld");
          else clearWoodland();
          classicUntilExit = classic;
          const sceneId = classic ? null : module.routeSceneAfter(eligibility, next);
          if (sceneId) routeDestination = {module, sceneId, screen: next.screen};
          state = next;
          render();
        };
        woodland = module.mountWoodland({
          host, runtime, eligibility, openingBatch, view,
          onView: next => { state = next; },
          onExit: next => exit(next, false),
          onClassic: next => exit(next, true),
          onReady: revealWoodland,
          onOptions: openBrowserOptions,
        });
        return;
      }
    } catch (error) {
      if (!current()) return;
      console.warn("Woodland Road could not start", error);
    }
    revealWoodland();
    host.hidden = true;
    host.removeAttribute("aria-busy");
    legacy.inert = false;
    legacy.hidden = false;
    classicUntilExit = true;
  }
  const runtime = window.DDPythonRuntimeFactory();
  const audio = window.DDAudio;
  const viewport = window.DDViewport;

  const $ = (id) => document.getElementById(id);
  $("app").toggleAttribute("data-graphical-options", woodlandEnabled);

  function setText(id, value) {
    $(id).textContent = value == null ? "" : String(value);
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function showLoading(visible) {
    $("start").disabled = visible;
    setText("start", visible ? "Loading..." : "Start");
    setText("start-status", visible
      ? "Starting the Python runtime..."
      : "Python runtime ready.");
  }

  function showError(error) {
    $("start-screen").hidden = true;
    $("app").hidden = true;
    $("error").hidden = false;
    setText("error-message", `${error.name || "Error"}: ${error.message || error}`);
  }

  function showApp() {
    $("start-screen").hidden = true;
    $("error").hidden = true;
    $("app").hidden = false;
  }

  function placeBrowserSettings(view) {
    const worldSettings = $("overworld-settings");
    const inOptions = !woodlandEnabled && !view?.interaction_phase && view?.screen === "options";
    const offersOptions = !view?.interaction_phase &&
      view?.options?.some(option => option.action === "options" && option.enabled);
    const settings = $("browser-settings");
    const container = inOptions ? worldSettings : $("options-dialog");
    if (settings.parentElement !== container) container.append(settings);
    worldSettings.hidden = !inOptions;
    $("open-options").hidden = inOptions || Boolean(offersOptions);
  }

  function showDrifterSelection() {
    finishWoodlandHandoff();
    placeBrowserSettings(null);
    overworldRenderer.markBattleResults(null);
    clearWoodland();
    clearRouteScene();
    clearExploration();
    classicUntilExit = false;
    state = null;
    if (startup) startup.closeSaveDialogs();
    if ($("shortcut-dialog").open) $("shortcut-dialog").close();
    showApp();
    $("selection-screen").hidden = false;
    $("overworld-screen").hidden = true;
    $("battle-screen").hidden = true;
    $("app").removeAttribute("data-interaction-phase");
    $("battle-screen").removeAttribute("data-interaction-phase");
    renderDrifterSelection();
  }

  function renderDrifterSelection() {
    const container = $("drifter-options");
    clear(container);
    for (const profile of drifters) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "drifter-option";
      button.dataset.drifterId = profile.drifter_id;

      const image = document.createElement("img");
      image.className = "drifter-option-sprite";
      image.src = profile.sprite_url;
      image.alt = "";

      const name = document.createElement("span");
      name.className = "drifter-option-name";
      name.textContent = profile.short_name;
      const role = document.createElement("span");
      role.className = "drifter-option-role";
      role.textContent = `${profile.archetype_name} | ${profile.combat_role}`;
      const summary = document.createElement("span");
      summary.className = "drifter-option-summary";
      summary.textContent = profile.selection_summary;
      button.append(image, name, role, summary);
      button.addEventListener("click", () => selectDrifter(profile.drifter_id));
      container.append(button);
    }
  }

  const rendererContext = { $, clear, setText, send, overworldPrototype, graphicalOptions: woodlandEnabled, openBrowserOptions };
  const rendererShared = window.DDRendererSharedFactory(rendererContext);
  const overworldRenderer = window.DDOverworldRendererFactory(
    rendererContext,
    rendererShared,
  );
  const battleRenderer = window.DDBattleRendererFactory(
    { $, clear, setText },
    rendererShared,
  );

  function render() {
    if (!state) return;
    showApp();
    $("selection-screen").hidden = true;
    const battle = Boolean(state.interaction_phase);
    placeBrowserSettings(state);
    const beginCombat = battle && woodlandEnabled && !classicUntilExit && !woodland &&
      (state.interaction_phase === "actions" || state.settlement_pending);
    if (beginCombat && $("overworld-screen").hasAttribute("data-woodland-main")) {
      beginWoodlandHandoff("combat");
    }
    const handoff = $("app").dataset.woodlandHandoff;
    $("overworld-screen").hidden = battle && handoff !== "combat";
    $("battle-screen").hidden = !battle;
    if (battle) {
      clearRouteScene();
      if (handoff !== "combat") clearExploration();
      battleRenderer.renderBattle(state);
      if (beginCombat) {
        void showWoodland(state);
      } else if (woodland) {
        $("battle-screen").hidden = true;
      }
    } else {
      if (handoff !== "overworld") clearWoodland();
      classicUntilExit = false;
      $("app").removeAttribute("data-interaction-phase");
      $("battle-screen").removeAttribute("data-interaction-phase");
      overworldRenderer.renderOverworld(state);
      renderRouteScene(state);
      const view = state;
      void renderExploration(view).then(() => {
        if (handoff === "overworld" && state === view) {
          clearWoodland();
          finishWoodlandHandoff();
        }
      });
    }
  }

  startup = window.DDStartupFactory({
    $,
    setText,
    setState: (nextState) => {
      if (!nextState) {
        overworldRenderer.markBattleResults(null);
        finishWoodlandHandoff();
        clearExploration();
      }
      state = nextState;
    },
    showApp,
    showDrifterSelection,
    showError,
    render,
    runtime,
  });

  async function refreshExpeditionStatus() {
    const currentState = state;
    if (
      !runtime.isReady() || !currentState || !currentState.expedition_status ||
      expeditionStatusRefreshInFlight
    ) return;
    const statusElement = currentState.interaction_phase
      ? $("battle-expedition-status")
      : $("expedition-live-status");
    if (!statusElement || statusElement.hidden) return;

    expeditionStatusRefreshInFlight = true;
    try {
      const clock = await runtime.currentExpeditionClockText();
      if (state !== currentState || statusElement.hidden || typeof clock !== "string") return;
      const currentText = statusElement.textContent;
      const updatedText = currentText.replace(
        /\d+:\d{2} remaining|complete; settles when the outing ends\.?/i,
        clock,
      );
      if (updatedText !== currentText) statusElement.textContent = updatedText;
    } catch (error) {
      console.warn("Expedition status refresh failed", error);
    } finally {
      expeditionStatusRefreshInFlight = false;
    }
  }

  async function presentSessionView(view) {
    state = view;
    if (state === "select_drifter") {
      await startup.openNewGameFlow();
      return;
    }
    if (state === "quit") {
      state = null;
      finishWoodlandHandoff();
      clearWoodland();
      clearRouteScene();
      clearExploration();
      overworldRenderer.markBattleResults(null);
      startup.returnToTitle();
      return;
    }
    if (state && state.interaction_phase === "complete") state = await runtime.currentView();
    render();
  }

  async function send(command) {
    if (mapRequestInFlight) return;
    if (mapView) {
      if (command?.kind === "overworld_action" && command.action === "map") await toggleParchmentMap();
      return;
    }
    if (overworldPrototype && command?.kind === "overworld_action" && command.action === "map") {
      await toggleParchmentMap();
      return;
    }
    if (woodlandEnabled && command?.kind === "overworld_action" && command.action === "options") {
      await openBrowserOptions();
      return;
    }
    try {
      await presentSessionView(command?.kind === "recover_battle_settlement"
        ? await runtime.recoverBattleSettlement()
        : await runtime.submit(command));
    } catch (error) {
      showError(error);
      console.error(error);
    }
  }

  window.DDCombatOperations = Object.freeze({
    getEligibility: () => runtime.combatEligibility(),
    getResultBatch: () => runtime.combatResultBatch(),
    submit: async (intent) => {
      const result = await runtime.submitBattleIntent({
        kind: "battle_intent",
        ...intent,
      });
      if (result && result.view) {
        state = result.view;
        render();
      }
      return result;
    },
  });

  async function selectDrifter(drifterId) {
    try {
      for (const button of $("drifter-options").querySelectorAll("button")) button.disabled = true;
      state = await runtime.startGame(drifterId);
      render();
    } catch (error) {
      try {
        const status = await runtime.startupStatus();
        if (status.status === "valid") {
          startup.showStartupDialog("saved-game-dialog");
        } else if (status.status === "invalid") {
          startup.showSaveUnavailable(status.error);
        } else {
          showError(error);
        }
      } catch (statusError) {
        showError(statusError);
      }
      console.error(error);
    }
  }

  async function restart() {
    try {
      await viewport.requestImmersion();
      clearWoodland();
      classicUntilExit = false;
      await startup.openNewGameFlow();
    } catch (error) {
      showError(error);
      console.error(error);
    }
  }

  async function boot() {
    showLoading(true);
    drifters = await runtime.boot();
    if (!Array.isArray(drifters) || drifters.length === 0) {
      throw new Error("The Drifter roster is empty");
    }
    renderDrifterSelection();
    showLoading(false);
    window.__DD_BROWSER_READY__ = true;
    window.setInterval(refreshExpeditionStatus, 1000);
  }

  $("start").addEventListener("click", async function () {
    if (drifters.length === 0) return;
    $("start").disabled = true;
    audio.start();
    await viewport.requestImmersion();
    await startup.openStartupFlow();
  });

  $("continue-saved-game").addEventListener("click", startup.continueSavedGame);
  $("start-new-game").addEventListener("click", startup.openNewGameFlow);
  $("cancel-save-choice").addEventListener("click", startup.returnToTitle);
  $("confirm-new-game").addEventListener("click", startup.confirmNewGame);
  $("cancel-replacement").addEventListener("click", startup.cancelNewGameConfirmation);
  $("retry-save-detection").addEventListener("click", startup.retrySaveDetection);
  $("close-save-unavailable").addEventListener("click", startup.returnToTitle);

  const options = $("options-dialog");
  const optionsActions = $("options-game-actions");
  const optionsConfirmations = new Set(["load_confirmation", "quit_confirmation"]);
  let optionsView = null;
  let optionsBusy = false;
  const offered = (view, action) => view?.options?.find(option => option.action === action);
  const submitOverworldAction = action => runtime.submit({kind:"overworld_action", action});

  const parchmentMap = $("parchment-map");
  const closeMapButton = $("close-parchment-map");
  let mapView = null;
  let mapRequestInFlight = false;
  let mapTrigger;
  let pausedMapControls = [];

  async function toggleParchmentMap() {
    if (mapRequestInFlight || options.open) return;
    const action = mapView ? "back" : "map";
    if (!offered(mapView ?? state, action)?.enabled) return;
    mapRequestInFlight = true;
    closeMapButton.setAttribute("aria-disabled", "true");
    try {
      const view = await submitOverworldAction(action);
      if (view.screen === "map") {
        if (action === "back") return;
        mapView = view;
        const commands = $("overworld-options");
        mapTrigger = Array.from(commands.querySelectorAll("button[data-command]"))
          .find(button => button.dataset.command === JSON.stringify({kind:"overworld_action", action:"map"}));
        pausedMapControls = [...$("route-actions").querySelectorAll("button"), ...commands.querySelectorAll("button"),
          $("open-options"), $("woodland-context-toggle")].filter(control => control !== mapTrigger && !control.inert);
        for (const control of pausedMapControls) control.inert = true;
        mapTrigger?.setAttribute("aria-expanded", "true");
        overworldRenderer.renderParchmentMap(view);
        commands.append(parchmentMap);
        $("overworld-screen").setAttribute("data-parchment-map-open", "");
        parchmentMap.hidden = false;
        const trail = $("parchment-map-nodes");
        const current = trail.querySelector('[aria-current="location"]');
        trail.scrollTop = current ? current.offsetTop - trail.clientHeight / 2 : 0;
        closeMapButton.focus({preventScroll: true});
      } else {
        parchmentMap.hidden = true;
        $("route-panel").append(parchmentMap);
        $("overworld-screen").removeAttribute("data-parchment-map-open");
        for (const control of pausedMapControls) control.inert = false;
        pausedMapControls = [];
        mapView = null;
        mapTrigger?.setAttribute("aria-expanded", "false");
        if (view.screen === state?.screen) {
          mapTrigger?.focus({preventScroll: true});
        } else await presentSessionView(view);
        mapTrigger = null;
      }
    } catch (error) {
      showError(error);
      console.error(error);
    } finally {
      mapRequestInFlight = false;
      closeMapButton.removeAttribute("aria-disabled");
    }
  }

  closeMapButton.addEventListener("click", toggleParchmentMap);
  document.addEventListener("keydown", event => {
    if (event.key !== "Escape" || !mapView) return;
    event.preventDefault();
    void toggleParchmentMap();
  });

  function renderOptionsPopup() {
    const view = optionsView ?? state;
    const confirming = optionsConfirmations.has(view?.screen) && optionsView !== null;
    const choices = confirming ? view.options : [
      {action:"save",label:"Save"}, {action:"load",label:"Load"}, {action:"quit",label:"Quit"},
    ].map(option => offered(view, option.action) ?? option);
    optionsActions.replaceChildren();
    for (const choice of choices) {
      const row = document.createElement("div");
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.optionsAction = choice.action;
      button.textContent = choice.label;
      button.disabled = !choice.enabled;
      button.addEventListener("click", () => void chooseOptionsAction(choice.action));
      row.append(button);
      if (!choice.enabled) {
        const reason = document.createElement("small");
        reason.id = "options-reason-" + choice.action;
        const reasons = {
          save_unavailable: "Saving is unavailable here.",
          load_unavailable: "No usable saved game is available.",
        };
        reason.textContent = reasons[choice.disabled_reason] ?? "Unavailable on this screen.";
        button.setAttribute("aria-describedby", reason.id);
        row.append(reason);
      }
      optionsActions.append(row);
    }
    optionsActions.hidden = false;
    $("browser-settings").hidden = confirming;
    const message = $("options-notice");
    message.textContent = confirming ? view.adventure_text : optionsView?.notice ?? "";
    message.hidden = !message.textContent;
  }

  async function runOptionsTask(task) {
    if (optionsBusy || !options.open) return;
    optionsBusy = true;
    optionsActions.disabled = true;
    $("close-options").disabled = true;
    $("restart").disabled = true;
    try {
      await task();
    } catch (error) {
      options.close();
      showError(error);
      console.error(error);
    } finally {
      optionsBusy = false;
      optionsActions.disabled = false;
      $("close-options").disabled = false;
      $("restart").disabled = false;
      if (options.open && !options.contains(document.activeElement)) $("close-options").focus({preventScroll:true});
    }
  }

  async function openBrowserOptions() {
    if (options.open || mapView || mapRequestInFlight) return;
    optionsView = null;
    if (woodlandEnabled) renderOptionsPopup();
    options.showModal();
    if (!woodlandEnabled || !offered(state, "options")?.enabled) return;
    await runOptionsTask(async () => {
      const view = await submitOverworldAction("options");
      if (view.screen === "options") {
        optionsView = view;
        renderOptionsPopup();
      } else {
        options.close();
        await presentSessionView(view);
      }
    });
  }

  async function chooseOptionsAction(action) {
    if (!offered(optionsView ?? state, action)?.enabled) return;
    await runOptionsTask(async () => {
      const view = await submitOverworldAction(action);
      if (view.screen === "options" || optionsConfirmations.has(view.screen) ||
          (view.screen === state?.screen && ["save", "cancel"].includes(action))) {
        optionsView = view;
        renderOptionsPopup();
        // The fieldset is enabled after the action, so queue focus on the new controls.
        requestAnimationFrame(() => {
          if (!options.open) return;
          const target = optionsConfirmations.has(view.screen) ? "cancel" : action;
          (optionsActions.querySelector(`[data-options-action="${target}"]:enabled`) ?? $("close-options"))
            .focus({preventScroll:true});
        });
      } else {
        options.close();
        await presentSessionView(view);
      }
    });
  }

  async function closeGraphicalOptions() {
    await runOptionsTask(async () => {
      let view = optionsView;
      if (optionsConfirmations.has(view?.screen) && offered(view, "cancel")?.enabled) {
        view = await submitOverworldAction("cancel");
      }
      if (view?.screen === "options" && offered(view, "back")?.enabled) {
        view = await submitOverworldAction("back");
      }
      options.close();
      if (!view) return;
      if (view.screen === state?.screen) state = view;
      else await presentSessionView(view);
    });
  }

  options.addEventListener("submit", event => {
    if (!woodlandEnabled) return;
    event.preventDefault();
    void closeGraphicalOptions();
  });
  options.addEventListener("cancel", event => {
    if (!woodlandEnabled) return;
    event.preventDefault();
    void closeGraphicalOptions();
  });

  if (woodlandEnabled) {
    const trigger = $("open-options");
    trigger.classList.add("graphical-options-button");
    trigger.setAttribute("aria-label", "Options");
    trigger.textContent = "";
  }
  $("open-options").addEventListener("click", openBrowserOptions);
  $("sound-toggle").addEventListener("click", audio.toggle);
  audio.bindVolume();

  $("restart").addEventListener("click", async function () {
    if (optionsBusy) return;
    if (options.open) options.close();
    await restart();
  });
  document.addEventListener("keydown", function (event) {
    if (
      event.key.toLowerCase() !== "c" ||
      !event.shiftKey ||
      !event.altKey ||
      event.ctrlKey ||
      event.metaKey ||
      $("selection-screen").hidden ||
      options.open ||
      $("shortcut-dialog").open
    ) return;
    event.preventDefault();
    $("shortcut-error").hidden = true;
    $("shortcut-code").value = "";
    $("shortcut-dialog").showModal();
    $("shortcut-code").focus();
  }, true);
  $("shortcut-cancel").addEventListener("click", function () {
    $("shortcut-dialog").close();
  });
  $("shortcut-form").addEventListener("submit", async function (event) {
    event.preventDefault();
    try {
      state = await runtime.loadScenario($("shortcut-code").value);
      $("shortcut-dialog").close();
      render();
    } catch (_error) {
      setText("shortcut-error", "That code did not match.");
      $("shortcut-error").hidden = false;
      $("shortcut-code").select();
    }
  });
  $("immersive").addEventListener("click", viewport.toggleImmersion);
  document.addEventListener("fullscreenchange", viewport.updateFullscreenButton);
  viewport.updateFullscreenButton();
  $("retry").addEventListener("click", function () {
    window.location.reload();
  });

  viewport.bind();
  boot().catch(function (error) {
    showError(error);
    console.error(error);
  });
})();
