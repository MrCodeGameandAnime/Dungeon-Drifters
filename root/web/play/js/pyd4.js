(function () {
  "use strict";

  let state = null;
  let drifters = [];
  let expeditionStatusRefreshInFlight = false;
  let portableExpeditionClock = null;
  let startup = null;
  const params = new URLSearchParams(window.location.search);
  const preview = params.get("graphics");
  const woodlandEnabled = preview === null || preview === "woodland" || preview === "approach";
  const overworldPrototype = woodlandEnabled && params.get("overworld") !== "classic";
  const portableEnabled = overworldPrototype && params.get("portable_ui") === "1";
  const presentationLink = document.getElementById("presentation-link");
  const presentationUrl = new URL(window.location.href);
  if (woodlandEnabled) {
    presentationUrl.searchParams.set("graphics", "classic");
  } else {
    presentationUrl.searchParams.delete("graphics");
    presentationUrl.searchParams.delete("overworld");
    presentationLink.textContent = "Graphical presentation";
  }
  presentationLink.href = presentationUrl.href;
  let routeScene = null;
  let routeSceneKey = null;
  let routeSceneVersion = 0;
  let exploration = null;
  let woodland = null;
  let woodlandVersion = 0;
  let classicUntilExit = false;
  let woodlandModule;
  let selectionBackdrop;
  let portableOwned = false;
  let portableHud = null;
  let portableLoad = null;
  let portableGeneration = 0;
  let portableFailed = false;
  let portableStartup = null;
  let portableStartupHost = null;
  let startupGeneration = 0;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function portableOverworldScreen(view) {
    return Boolean(view && typeof view.screen === "string" &&
      !view.interaction_phase && view.screen !== "story_scene");
  }

  function portableScope(view) {
    return portableEnabled && !portableFailed && portableOverworldScreen(view);
  }

  function setPortableOwner(owned) {
    if (portableOwned === owned) return;
    portableOwned = owned;
    const screen = $("overworld-screen");
    screen.toggleAttribute("data-portable-overworld", owned);
    if (!owned) {
      portableHud?.unmount();
    } else {
      screen.setAttribute("data-woodland-main", "");
      screen.removeAttribute("data-woodland-detail");
      $("route-panel").inert = false;
    }
    overworldRenderer.setPortableHud(owned);
  }

  function showPortableFallback(area) {
    const notice = $("portable-ui-fallback");
    notice.dataset.area = area;
    notice.hidden = false;
  }

  function clearPortableFallback(area) {
    const notice = $("portable-ui-fallback");
    if (area && notice.dataset.area !== area) return;
    notice.hidden = true;
    delete notice.dataset.area;
  }

  function reportPortableFallback(area, error) {
    showPortableFallback(area);
    console.warn(`Shared ${area} interface unavailable; using compatibility controls`, error);
  }

  function portableError(error) {
    if (!portableOwned || portableFailed) return;
    portableFailed = true;
    reportPortableFallback("overworld", error);
    // A core callback may still be on the stack when it reports failure.
    queueMicrotask(() => {
      disposePortableHud();
      clearRouteScene();
      clearExploration();
      if (state) render();
    });
  }

  async function showPortableHud(view) {
    try {
      if (!portableLoad) {
        const generation = portableGeneration;
        portableLoad = import("../woodland/portable_ui_surface.mjs")
          .then(module => module.createPortableHud({
            runtime, onView: presentSessionView, platform: browserPlatform, onError: portableError,
          }))
          .then(hud => {
            if (generation !== portableGeneration) { hud.dispose(); return null; }
            portableHud = hud;
            return hud;
          });
      }
      const hud = portableHud ?? await portableLoad;
      if (!hud || state !== view || !portableOwned) return;
      hud.mount($("route-panel"), portableExpeditionClock?.view === view
        ? {...view, expedition_clock: portableExpeditionClock.clock} : view);
      if (hud.healthy && !portableFailed) clearPortableFallback();
    } catch (error) {
      if (state === view) portableError(error);
    }
  }

  function disposePortableHud() {
    setPortableOwner(false);
    portableGeneration++;
    portableHud?.dispose();
    portableHud = null;
    portableLoad = null;
    clearPortableFallback("overworld");
  }

  function clearPortableStartup() {
    ++startupGeneration;
    portableStartup?.dispose();
    portableStartup = null;
    portableStartupHost?.remove();
    portableStartupHost = null;
    const app = $("app");
    if (app.hasAttribute("data-portable-startup")) {
      app.removeAttribute("data-portable-startup");
      delete app.dataset.portableBackdrop;
      setSelectionVisible(false);
    }
  }

  async function showPortableStartup(newGame = false) {
    if (!portableEnabled) return false;
    clearPortableStartup();
    const generation = startupGeneration;
    try {
      const {createPortableStartup} = await import("../woodland/portable_ui_surface.mjs");
      const adapter = await createPortableStartup({
        runtime, drifters, logoUrl: $("start-logo").src,
        beforeAction(command) {
          if (command.action === "start_flow" || command.action === "continue") {
            audio.start();
            void viewport.requestImmersion();
          }
        },
        onEnter(view) {
          if (generation !== startupGeneration) return;
          clearPortableStartup();
          void presentSessionView(view);
        },
        onOptions() {
          if (generation === startupGeneration) void openBrowserOptions();
        },
        onBackdrop(backdrop) {
          if (generation !== startupGeneration || !["title", "selection"].includes(backdrop)) return;
          const app = $("app");
          if (app.dataset.portableBackdrop === backdrop) return;
          app.dataset.portableBackdrop = backdrop;
          setSelectionVisible(backdrop === "selection");
        },
        onError(error) {
          if (generation !== startupGeneration) return;
          reportPortableFallback("startup", error);
          queueMicrotask(() => {
            if (generation !== startupGeneration) return;
            clearPortableStartup();
            startup.returnToTitle();
            console.warn("Portable startup unavailable; using Classic startup", error);
          });
        },
      });
      if (generation !== startupGeneration) { adapter.dispose(); return false; }
      portableStartup = adapter;
      state = null;
      disposePortableHud();
      clearWoodland();
      clearRouteScene();
      clearExploration();
      startup.closeSaveDialogs();
      showApp();
      const app = $("app");
      app.setAttribute("data-portable-startup", "");
      $("overworld-screen").hidden = true;
      $("battle-screen").hidden = true;
      portableStartupHost = document.createElement("section");
      portableStartupHost.className = "portable-startup-host";
      portableStartupHost.setAttribute("aria-label", "Dungeon Drifters startup");
      const classic = presentationLink.cloneNode(true);
      classic.removeAttribute("id");
      classic.classList.add("portable-startup-classic");
      portableStartupHost.append(classic);
      app.append(portableStartupHost);
      adapter.mount(portableStartupHost);
      if (adapter.healthy) {
        portableFailed = false;
        clearPortableFallback();
      }
      if (newGame) adapter.newGame();
      return true;
    } catch (error) {
      if (generation === startupGeneration) {
        clearPortableStartup();
        reportPortableFallback("startup", error);
      }
      return false;
    }
  }

  function setWoodlandPreparing(preparing) {
    $("app").toggleAttribute("data-woodland-preparing", preparing);
    $("woodland-preparation").hidden = !preparing;
  }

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
    clearPortableFallback("combat");
  }

  function clearRouteScene() {
    routeSceneVersion++;
    routeScene?.dispose();
    routeScene = null;
    routeSceneKey = null;
  }

  async function renderRouteScene(view) {
    if (!overworldPrototype) {
      clearRouteScene();
      return;
    }
    try {
      const module = await (woodlandModule ??= import("../woodland/battle.mjs"));
      if (state !== view) return;

      const usesExploration =
        (view.screen === "main" || view.screen === "rest") &&
        module.woodlandExploration(view);

      if (usesExploration ||
          $("overworld-screen").hasAttribute("data-woodland-detail")) {
        clearRouteScene();
        return;
      }
      const sceneId = module.routeSceneForLocation(view);
      if (sceneId === routeSceneKey) return;
      const version = ++routeSceneVersion;
      routeScene?.dispose();
      routeScene = null;
      routeSceneKey = null;
      if (!sceneId) return;
      const scene = module.mountRouteScene($("route-panel"), sceneId);
      routeScene = scene;
      routeSceneKey = sceneId;
      const ready = await scene.ready;
      if (state !== view || version !== routeSceneVersion || routeScene !== scene) return;
      if (!ready) {
        routeScene = null;
        routeSceneKey = null;
      }
    } catch (error) {
      if (state !== view) return;
      clearRouteScene();
      console.warn("Route artwork could not load", error);
    }
  }

  function clearExploration() {
    exploration?.scene.dispose();
    exploration = null;
    $("overworld-screen").removeAttribute("data-woodland-main");
    $("overworld-screen").removeAttribute("data-woodland-detail");
    overworldRenderer.setWoodlandHud(null);
  }

  async function renderPortableBackdrop(view) {
    try {
      const module = await (woodlandModule ??= import("../woodland/battle.mjs"));
      if (state !== view || !portableOwned) return;
      const projection = module.woodlandExploration(view);
      const sceneId = projection?.sceneId ?? module.routeSceneForLocation(view);
      const locationKey = JSON.stringify([view.route_id, view.route_node_id, view.lead_drifter_id]);
      const key = JSON.stringify([sceneId, projection?.actors[0]?.content_id ?? null]);
      if (exploration?.portable && ((sceneId && exploration.key === key) ||
          (!sceneId && exploration.locationKey === locationKey))) {
        exploration.locationKey = locationKey;
        await exploration.scene.ready;
        return;
      }

      clearRouteScene();
      clearExploration();
      $("overworld-screen").setAttribute("data-woodland-main", "");
      if (!sceneId) return;
      const scene = module.mountRouteScene($("route-panel"), sceneId, projection?.actors ?? []);
      exploration = {key, locationKey, scene, portable: true};
      if (!await scene.ready && exploration?.scene === scene) exploration = null;
    } catch (error) {
      if (state === view) console.warn("Overworld backdrop could not load", error);
    }
  }

  async function renderExploration(view) {
      const graphicalScreen =
        view.screen === "main" || view.screen === "rest";

      const screen = $("overworld-screen");

      if (screen.hasAttribute("data-woodland-detail")) return;

      if (!graphicalScreen) {
        screen.removeAttribute("data-woodland-main");
        overworldRenderer.setWoodlandHud(null);
      }

      if (!overworldPrototype || !view.route_id || !view.route_node_id ||
          !view.lead_drifter_id || (!graphicalScreen && !exploration)) {
        clearExploration();
        return;
      }

      try {
        const module = await (woodlandModule ??= import("../woodland/battle.mjs"));

        if (state !== view) return;

        const projection = module.woodlandExploration(view);

        if (!projection) {
          clearExploration();
          if (portableOwned && state === view) {
            setPortableOwner(false);
            placeBrowserSettings(view);
            overworldRenderer.renderOverworld(view);
          }
          return;
        }

        const key = [projection.sceneId, projection.actors[0].content_id].join(":");

        if (exploration?.key !== key) {
          clearExploration();

          const scene = module.mountRouteScene(
            $("route-panel"),
            projection.sceneId,
            projection.actors
          );

          exploration = {key, scene};
        }

        const {scene} = exploration;
        const ready = await scene.ready;

        if (state !== view || exploration?.scene !== scene) return;

        if (ready) {
          exploration.location = {
            route_id: view.route_id,
            route_node_id: view.route_node_id,
            lead_drifter_id: view.lead_drifter_id,
          };

          screen.toggleAttribute("data-woodland-main", graphicalScreen);
          overworldRenderer.setWoodlandHud(graphicalScreen ? view : null);

        } else {
          clearExploration();
          if (portableOwned) portableError(Error("The overworld scene could not load"));
        }

      } catch (error) {
        if (state !== view) return;

        clearExploration();
        if (portableOwned) portableError(error);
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
        let portableCore = null, portableSurface = null;
        if (portableEnabled) {
          try {
            const [ui, surface] = await Promise.all([
              import("../woodland/portable_ui.mjs"),
              import("../woodland/portable_ui_surface.mjs"),
            ]);
            portableCore = await ui.loadPortableUI();
            portableSurface = surface.createPortableSurface;
          } catch (error) {
            if (current()) reportPortableFallback("combat", error);
          }
          if (!current()) return;
        }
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
          state = next;
          render();
        };
        woodland = module.mountWoodland({
          host, runtime, eligibility, openingBatch, view, portableCore, portableSurface,
          onView: next => { state = next; },
          onExit: next => exit(next, false),
          onClassic: next => exit(next, true),
          onReady: revealWoodland,
          onOptions: openBrowserOptions,
          onPortableError: error => {
            if (version === woodlandVersion) reportPortableFallback("combat", error);
          },
          onPortableReady: () => {
            if (version === woodlandVersion) clearPortableFallback();
          },
          bindUnavailable,
          showUnavailable,
        });
        return;
      }
    } catch (error) {
      if (!current()) return;
      if (portableEnabled) reportPortableFallback("combat", error);
      else console.warn("Woodland Road could not start", error);
    }
    if (!current()) return;
    revealWoodland();
    host.hidden = true;
    host.removeAttribute("aria-busy");
    battleRenderer.renderBattle(view);
    legacy.inert = false;
    legacy.hidden = false;
    classicUntilExit = true;
  }
  const runtime = window.DDPythonRuntimeFactory();
  const audio = window.DDAudio;
  const viewport = window.DDViewport;

  const $ = (id) => document.getElementById(id);
  const browserPlatform = {
    read() {
      return {
        sound_enabled: $("sound-toggle").getAttribute("aria-pressed") === "true",
        fullscreen: Boolean(document.fullscreenElement),
        volume: $("music-volume").valueAsNumber,
      };
    },
    toggleSound: () => audio.toggle(),
    toggleFullscreen: () => viewport.toggleImmersion(),
    setVolume(value) {
      const slider = $("music-volume");
      slider.value = String(value);
      slider.dispatchEvent(new Event("input", {bubbles: true}));
    },
  };
  $("app").toggleAttribute("data-graphical-options", woodlandEnabled);
  $("app").toggleAttribute("data-graphical-selection", overworldPrototype);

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
    setWoodlandPreparing(false);
    setSelectionVisible(false);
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

  function placeBrowserSettings(view, selecting = false) {
    const worldSettings = $("overworld-settings");
    const inOptions = !woodlandEnabled && !view?.interaction_phase && view?.screen === "options";
    const offersOptions = !view?.interaction_phase &&
      view?.options?.some(option => option.action === "options" && option.enabled);
    const settings = $("browser-settings");
    const container = inOptions ? worldSettings : $("options-dialog");
    if (settings.parentElement !== container) container.append(settings);
    worldSettings.hidden = !inOptions;
    const trigger = $("open-options");
    const triggerHost = overworldPrototype && selecting
      ? document.querySelector(".selection-heading")
      : document.querySelector(".header-actions");
    if (trigger.parentElement !== triggerHost) triggerHost.append(trigger);
    trigger.hidden = inOptions || Boolean(offersOptions) || portableOwned;
  }

  async function refreshSelectionBackdrop() {
    const host = $("selection-portal");
    selectionBackdrop?.scene?.dispose();
    selectionBackdrop = null;
    host.hidden = true;
    if (!overworldPrototype || $("selection-screen").hidden) return;

    const backdrop = {};
    selectionBackdrop = backdrop;
    try {
      const {createScene} = await import("../woodland/scene.mjs");
      if (selectionBackdrop !== backdrop) return;
      backdrop.scene = createScene(host, [], "hub-portal", {reducedMotion:reducedMotion.matches});
      await backdrop.scene.start();
      if (selectionBackdrop === backdrop) host.hidden = false;
    } catch (error) {
      if (selectionBackdrop !== backdrop) return;
      backdrop.scene?.dispose();
      selectionBackdrop = null;
      console.warn("The animated Hub portal could not load", error);
    }
  }

  function setSelectionVisible(visible) {
    $("selection-screen").hidden = !visible;
    void refreshSelectionBackdrop();
  }

  reducedMotion.addEventListener("change", () => void refreshSelectionBackdrop());

  function showDrifterSelection() {
    setWoodlandPreparing(false);
    finishWoodlandHandoff();
    placeBrowserSettings(null, true);
    overworldRenderer.markBattleResults(null);
    clearWoodland();
    clearRouteScene();
    clearExploration();
    setPortableOwner(false);
    classicUntilExit = false;
    state = null;
    if (startup) startup.closeSaveDialogs();
    if ($("shortcut-dialog").open) $("shortcut-dialog").close();
    showApp();
    setSelectionVisible(true);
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

  const rendererContext = {
    $, clear, setText, send, overworldPrototype, graphicalOptions: woodlandEnabled, openBrowserOptions,
    bindUnavailable: overworldPrototype ? bindUnavailable : null,
  };
  const rendererShared = window.DDRendererSharedFactory(rendererContext);
  const overworldRenderer = window.DDOverworldRendererFactory(
    rendererContext,
    rendererShared,
  );
  const battleRenderer = window.DDBattleRendererFactory(
    { $, clear, setText },
    overworldPrototype
      ? window.DDRendererSharedFactory({...rendererContext, bindUnavailable: null})
      : rendererShared,
  );

  function render() {
    if (!state) return;
    const battle = Boolean(state.interaction_phase);
    setPortableOwner(!battle && portableScope(state));
    if (portableEnabled && portableFailed && portableOverworldScreen(state)) showPortableFallback("overworld");
    else clearPortableFallback("overworld");
    const location = state.route_id && state.route_node_id && state.lead_drifter_id;
    const mountedLocation = exploration?.location;
    const sameLocation = $("overworld-screen").hasAttribute("data-woodland-main") &&
      mountedLocation && location &&
      mountedLocation.route_id === state.route_id &&
      mountedLocation.route_node_id === state.route_node_id &&
      mountedLocation.lead_drifter_id === state.lead_drifter_id;
    // Mount the scene at its destination size while keeping the unfinished overworld out of view.
    setWoodlandPreparing(
      !battle && !portableOwned && overworldPrototype &&
      (state.screen === "main" ||
        (state.screen === "rest" && state.route_id === "surface")) &&
      Boolean(location) && !sameLocation &&
      $("app").dataset.woodlandHandoff !== "overworld"
    );
    showApp();
    setSelectionVisible(false);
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
      if (beginCombat) {
        void showWoodland(state);
      } else if (woodland) {
        $("battle-screen").hidden = true;
      } else {
        battleRenderer.renderBattle(state);
      }
    } else {
      if (handoff !== "overworld") clearWoodland();
      classicUntilExit = false;
      $("app").removeAttribute("data-interaction-phase");
      $("battle-screen").removeAttribute("data-interaction-phase");
      const view = state;
      let presentation;
      if (portableOwned) {
        $("route-panel").inert = false;
        presentation = [showPortableHud(view), renderPortableBackdrop(view)];
      } else {
        overworldRenderer.renderOverworld(view);
        presentation = [renderRouteScene(view), renderExploration(view)];
      }
      void Promise.all(presentation).then(() => {
        if (state !== view) return;
        if (handoff === "overworld") {
          clearWoodland();
          finishWoodlandHandoff();
        }
        setWoodlandPreparing(false);
      });
    }
  }

  startup = window.DDStartupFactory({
    $,
    setText,
    setState: (nextState) => {
      if (!nextState) {
        portableFailed = false;
        setWoodlandPreparing(false);
        overworldRenderer.markBattleResults(null);
        finishWoodlandHandoff();
        clearExploration();
        disposePortableHud();
      } else {
        clearPortableFallback("startup");
      }
      state = nextState;
    },
    showApp,
    showDrifterSelection,
    setSelectionVisible,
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
    const portableClock = portableOwned && !currentState.interaction_phase &&
      ["main", "hub", "rest", "expeditions", "expedition_setup", "expedition_confirmation"].includes(currentState.screen);
    const statusElement = portableClock ? null : currentState.interaction_phase
      ? $("battle-expedition-status")
      : $("expedition-live-status");
    if (!portableClock && (!statusElement || statusElement.hidden)) return;

    expeditionStatusRefreshInFlight = true;
    try {
      const clock = await runtime.currentExpeditionClockText();
      if (state !== currentState || typeof clock !== "string") return;
      if (portableClock) {
        if (!portableOwned || !portableHud?.mounted) return;
        if (portableExpeditionClock?.view === currentState && portableExpeditionClock.clock === clock) return;
        portableExpeditionClock = {view: currentState, clock};
        portableHud.mount($("route-panel"), {...currentState, expedition_clock: clock});
        return;
      }
      if (statusElement.hidden) return;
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
    if (state !== view) portableExpeditionClock = null;
    state = view;
    if (state === "select_drifter") {
      await startup.openNewGameFlow();
      return;
    }
    if (state === "quit") {
      state = null;
      setWoodlandPreparing(false);
      finishWoodlandHandoff();
      clearWoodland();
      clearRouteScene();
      clearExploration();
      disposePortableHud();
      overworldRenderer.markBattleResults(null);
      if (!(await showPortableStartup())) startup.returnToTitle();
      return;
    }
    if (state && state.interaction_phase === "complete") state = await runtime.currentView();
    render();
  }

  async function send(command, acknowledge = false, stateToken = null) {
    if (mapRequestInFlight) return false;
    if (mapView) {
      if (command?.kind === "overworld_action" && command.action === "map") return await toggleParchmentMap();
      return false;
    }
    if (overworldPrototype && command?.kind === "overworld_action" && command.action === "map") {
      return await toggleParchmentMap(stateToken);
    }
    if (woodlandEnabled && command?.kind === "overworld_action" && command.action === "options") {
      return await openBrowserOptions(stateToken);
    }
    try {
      if (acknowledge) {
        const result = await runtime.submitAcknowledged(command, stateToken);
        await presentSessionView(result.view);
        return result.accepted === true;
      }
      await presentSessionView(command?.kind === "recover_battle_settlement"
        ? await runtime.recoverBattleSettlement()
        : await runtime.submit(command));
      return true;
    } catch (error) {
      showError(error);
      console.error(error);
      return false;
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
      if (!(await showPortableStartup(true))) await startup.openNewGameFlow();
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
    if (portableEnabled && !(await showPortableStartup())) startup.returnToTitle();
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

  const unavailableDialog = $("unavailable-dialog");
  const unavailableReasons = {
    no_item_selected: "No item is currently selected.",
    no_overworld_use: "This item cannot be used at this location.",
    craft_unavailable: "Crafting is unavailable here.",
    save_unavailable: "Saving is unavailable here.",
    load_unavailable: "No usable saved game is available.",
    no_growth_points: "You have no Growth Points to spend.",
    growth_unavailable: "You cannot spend Growth Points here.",
    stat_at_maximum: "This stat is already at its maximum.",
    insufficient_mana: "You do not have enough Mana.",
    insufficient_super: "You do not have enough Super.",
    super_unavailable: "Super cannot be activated right now.",
    full_hp: "This Drifter's HP is already full.",
    full_mana: "This Drifter's Mana is already full.",
    heal_cooldown: "Heal is still on cooldown.",
    defend_not_available: "This combatant cannot defend right now.",
    no_carried_supply: "The carried pack has none of this item.",
    wrong_actor: "It is no longer this combatant's turn.",
    invalid_intent: "This command is no longer offered.",
    stale_revision: "The battle has changed. Choose an action again.",
    insufficient_gold: "You do not have enough gold.",
    insufficient_shared_gold: "The party does not have enough shared gold.",
    insufficient_materials: "You do not have the required materials.",
    insufficient_expedition_energy: "The party does not have enough expedition energy.",
    target_unavailable: "This target is no longer available.",
    encounter_inspection_unavailable: "There is no encounter to inspect here.",
    floor_two_replay_requires_available_helper:
      "Choose an active pair that leaves a Drifter available to help with the Floor II boss.",
    floor_three_requires_full_roster: "Recruit all four Drifters before entering Floor III.",
    requires_floor_two_cleared: "Complete Floor II to unlock this component.",
    requires_floor_three_cleared: "Complete Floor III to unlock this component.",
    requires_floor_four_cleared: "Complete Floor IV to unlock this component.",
  };

  function showUnavailable(reason, trigger) {
    if (unavailableDialog.open) return;
    const label = reason?.trim();
    const fallback = label && /^[a-z][a-z_]+_[a-z_]+$/.test(label)
      ? label[0].toUpperCase() + label.slice(1).replaceAll("_", " ") + "."
      : label || "This action is unavailable right now.";
    $("unavailable-message").textContent = Object.hasOwn(unavailableReasons, label)
      ? unavailableReasons[label] : fallback;
    trigger?.focus({preventScroll: true});
    unavailableDialog.showModal();
  }

  function bindUnavailable(button, reason) {
    button.setAttribute("aria-disabled", "true");
    button.setAttribute("aria-haspopup", "dialog");
    button.dataset.unavailableAction = "";
    button.addEventListener("click", () => showUnavailable(reason, button));
  }

  const options = $("options-dialog");
  const optionsActions = $("options-game-actions");
  const optionsConfirmations = new Set(["load_confirmation", "quit_confirmation"]);
  let optionsView = null;
  let optionsBusy = false;
  const offered = (view, action) => view?.options?.find(option => option.action === action);
  async function submitOverworldAction(action, expectedState) {
    const command = {kind:"overworld_action", action};
    if (typeof expectedState !== "string" || !expectedState) throw Error("Missing gameplay state token");
    const result = await runtime.submitAcknowledged(command, expectedState);
    if (!result.accepted) {
      if (mapView) hideParchmentMap();
      if (options.open) { options.close(); optionsView = null; }
      await presentSessionView(result.view);
      const error = Error(`Action unavailable: ${result.reason}`);
      error.recoverable = true;
      throw error;
    }
    return result.view;
  }

  const parchmentMap = $("parchment-map");
  const closeMapButton = $("close-parchment-map");
  let mapView = null;
  let mapRequestInFlight = false;
  let mapTrigger;
  let mapUsesPortable = false;
  let pausedMapControls = [];

  function hideParchmentMap() {
    parchmentMap.hidden = true;
    $("route-panel").append(parchmentMap);
    $("overworld-screen").removeAttribute("data-parchment-map-open");
    for (const control of pausedMapControls) control.inert = false;
    pausedMapControls = [];
    mapView = null;
    if (mapUsesPortable) portableHud?.suspend(false);
    mapUsesPortable = false;
    mapTrigger?.setAttribute("aria-expanded", "false");
  }

  async function toggleParchmentMap(expectedState) {
    if (mapRequestInFlight || options.open) return false;
    const action = mapView ? "back" : "map";
    const offer = offered(mapView ?? state, action) ??
      (!mapView && state?.contextual_route_option?.action === action ? state.contextual_route_option : null);
    if (!offer?.enabled) return false;
    mapRequestInFlight = true;
    closeMapButton.setAttribute("aria-disabled", "true");
    try {
      const token = typeof expectedState === "string" ? expectedState : (mapView ?? state)?.ui_state_token;
      const view = await submitOverworldAction(action, token);
      if (view.screen === "map") {
        if (action === "back") return;
        mapView = view;
        const commands = $("overworld-options");
        mapUsesPortable = portableOwned && portableHud?.mounted;
        if (mapUsesPortable) {
          portableHud.suspend(true);
        } else {
          mapTrigger = Array.from(commands.querySelectorAll("button[data-command]"))
            .find(button => button.dataset.command === JSON.stringify({kind:"overworld_action", action:"map"}));
          pausedMapControls = [...$("route-actions").querySelectorAll("button"), ...commands.querySelectorAll("button"),
            $("open-options"), $("woodland-context-toggle")].filter(control => control !== mapTrigger && !control.inert);
          for (const control of pausedMapControls) control.inert = true;
          mapTrigger?.setAttribute("aria-expanded", "true");
        }
        overworldRenderer.renderParchmentMap(view);
        (mapUsesPortable ? $("route-panel") : commands).append(parchmentMap);
        $("overworld-screen").setAttribute("data-parchment-map-open", "");
        parchmentMap.hidden = false;
        const trail = $("parchment-map-nodes");
        const current = trail.querySelector('[aria-current="location"]');
        trail.scrollTop = current ? current.offsetTop - trail.clientHeight / 2 : 0;
        closeMapButton.focus({preventScroll: true});
      } else {
        if (view.screen === state?.screen) {
          state = view;
          if (mapUsesPortable) portableHud?.mount($("route-panel"), view);
        }
        hideParchmentMap();
        if (view.screen === state?.screen) {
          mapTrigger?.focus({preventScroll: true});
        } else await presentSessionView(view);
        mapTrigger = null;
      }
      return true;
    } catch (error) {
      if (error.recoverable) console.warn(error.message);
      else { showError(error); console.error(error); }
      return false;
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
      if (choice.enabled) {
        button.addEventListener("click", () => void chooseOptionsAction(choice.action));
      } else {
        bindUnavailable(button, choice.disabled_reason);
      }
      row.append(button);
      optionsActions.append(row);
    }
    optionsActions.hidden = !view;
    $("restart").hidden = !view;
    $("browser-settings").hidden = confirming;
    const message = $("options-notice");
    message.textContent = confirming ? view.adventure_text : optionsView?.notice ?? "";
    message.hidden = !message.textContent;
  }

  async function runOptionsTask(task) {
    if (optionsBusy || !options.open) return false;
    optionsBusy = true;
    optionsActions.disabled = true;
    $("close-options").disabled = true;
    $("restart").disabled = true;
    try {
      await task();
      return true;
    } catch (error) {
      options.close();
      if (error.recoverable) console.warn(error.message);
      else { showError(error); console.error(error); }
      return false;
    } finally {
      optionsBusy = false;
      optionsActions.disabled = false;
      $("close-options").disabled = false;
      $("restart").disabled = false;
      if (options.open && !options.contains(document.activeElement)) $("close-options").focus({preventScroll:true});
    }
  }

  async function openBrowserOptions(expectedState) {
    if (options.open || mapView || mapRequestInFlight) return false;
    optionsView = null;
    if (woodlandEnabled) renderOptionsPopup();
    options.showModal();
    if (!woodlandEnabled || !offered(state, "options")?.enabled) return true;
    return await runOptionsTask(async () => {
      const token = typeof expectedState === "string" ? expectedState : state?.ui_state_token;
      const view = await submitOverworldAction("options", token);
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
      const view = await submitOverworldAction(action, (optionsView ?? state)?.ui_state_token);
      if (view.screen === "options" || optionsConfirmations.has(view.screen) ||
          (view.screen === state?.screen && ["save", "cancel"].includes(action))) {
        optionsView = view;
        renderOptionsPopup();
        // The fieldset is enabled after the action, so queue focus on the new controls.
        requestAnimationFrame(() => {
          if (!options.open) return;
          const target = optionsConfirmations.has(view.screen) ? "cancel" : action;
          (optionsActions.querySelector(`[data-options-action="${target}"]:enabled:not([aria-disabled="true"])`) ?? $("close-options"))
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
        view = await submitOverworldAction("cancel", view.ui_state_token);
      }
      if (view?.screen === "options" && offered(view, "back")?.enabled) {
        view = await submitOverworldAction("back", view.ui_state_token);
      }
      options.close();
      if (!view) return;
      if (view.screen === state?.screen) {
        state = view;
        if (portableOwned && portableHud?.mounted) portableHud.mount($("route-panel"), view);
      }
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
  document.addEventListener("fullscreenchange", () => portableHud?.refresh());
  $("theme-music").addEventListener("volumechange", () => portableHud?.refresh());
  new MutationObserver(() => portableHud?.refresh()).observe($("sound-toggle"), {
    attributes: true, attributeFilter: ["aria-pressed"],
  });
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
