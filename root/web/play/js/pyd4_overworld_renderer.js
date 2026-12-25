(function () {
  const createOverworldRenderer = (context, shared) => {
    const { $, clear, setText, send } = context;
    const {
      appendBack,
      appendChoiceDetail,
      appendStatus,
      appendVisualAsset,
      makeButton,
      makeQuantityButton,
      makeQuantityInput,
      renderEnemies,
      renderInventory,
      renderLog,
      renderOptions,
      renderPartyTargets,
      renderPlayer,
      renderTargets,
    } = shared;
  const characterScreens = window.DDCharacterRendererFactory(context, shared);
  const hubScreens = window.DDHubRendererFactory(context, shared);
  const routeScreens = window.DDRouteRendererFactory(context, shared);
  const {overworldPrototype, graphicalOptions, openBrowserOptions} = context;
  const submenuOptions = graphicalOptions ? element("button", "graphical-options-button") : null;
  if (submenuOptions) {
    submenuOptions.type = "button";
    submenuOptions.setAttribute("aria-label", "Options");
    submenuOptions.setAttribute("aria-haspopup", "dialog");
    submenuOptions.setAttribute("aria-controls", "options-dialog");
    submenuOptions.addEventListener("click", openBrowserOptions);
  }
  const previewScreens = new Set([
    "character", "skills", "respec_confirmation", "weapon", "equipment", "equipment_confirmation",
    "items", "item_inspect", "healing_targets",
  ]);
  const overworld = $("overworld-screen");
  let inExploration = false;
  let previewScreen = null;
  let skillSection = "attributes";
  let selectedSupply = null;
  let restoreMenuHeader;
  let woodlandHudMounted = false;
  let woodlandContextKey;
  let battleResultsCopy;
  let portableHudOwned = false;

  function element(tag, className, content) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content) node.textContent = content;
    return node;
  }

  function markBattleResults(view) {
    battleResultsCopy = view?.adventure_text
      ? [view.route_node_id, view.adventure_text]
      : null;
  }

  function setWoodlandHud(view) {
    const bar = $("woodland-overworld-bar");
    const panel = $("woodland-context");
    const adventure = $("adventure-text");
    const notice = $("notice");
    const browserOptions = $("open-options");
    if (!view) {
      if (browserOptions.parentElement === bar) {
        document.querySelector(".header-actions").append(browserOptions);
      }
      if (woodlandHudMounted) {
        $("expedition-live-status").before(adventure);
        $("hub-shared-gold").before($("route-actions"));
        $("overworld-settings").before($("overworld-options"));
        bar.before(notice);
        woodlandHudMounted = false;
      }
      bar.hidden = true;
      panel.hidden = true;
      return;
    }
    if (!woodlandHudMounted) {
      bar.append($("route-actions"), $("overworld-options"));
      $("woodland-context-copy").append(adventure, notice);
      woodlandHudMounted = true;
    }
    if (view.screen === "rest" &&
        !view.options?.some(option =>
          option.action === "options" && option.enabled)) {
      bar.append(browserOptions);
    }
    bar.hidden = false;
    const routeNode = view.route_node_id;
    const heading = battleResultsCopy && battleResultsCopy[0] === routeNode && battleResultsCopy[1] === view.adventure_text
      ? "Battle Results" : "";
    setText("woodland-context-title", heading);
    $("woodland-context-toggle").setAttribute("aria-label", heading || "Route information");
    const key = JSON.stringify([routeNode, view.adventure_text, view.notice, heading]);
    if (key !== woodlandContextKey) {
      woodlandContextKey = key;
      panel.open = true;
      $("woodland-context-copy").scrollTop = 0;
    }
    panel.hidden = !view.adventure_text?.trim() && !view.notice?.trim();
  }

  function setPortableHud(owned) {
    if (portableHudOwned === owned) return;
    portableHudOwned = owned;
    if (owned) {
      setWoodlandHud(null);
      clear($("route-actions"));
      clear($("overworld-options"));
      $("route-actions").hidden = true;
      $("overworld-options").hidden = true;
      $("notice").hidden = true;
    }
    $("adventure-text").hidden = owned;
  }

  function updatePreviewScope(screen) {
    if (!overworldPrototype) return;
    if (!previewScreens.has(screen)) inExploration = screen === "main" || screen === "rest";
    previewScreen = inExploration && previewScreens.has(screen) ? screen : null;
    if (previewScreen) overworld.dataset.overworldPrototype = previewScreen;
    else delete overworld.dataset.overworldPrototype;
    const detailOverWoodland = Boolean(previewScreen) && overworld.hasAttribute("data-woodland-main");
    overworld.toggleAttribute("data-woodland-detail", detailOverWoodland);
    $("route-panel").inert = Boolean(previewScreen);
  }

  function renderPortrait(character) {
    let portrait = $("prototype-portrait");
    if (!portrait) {
      portrait = element("img", "prototype-portrait");
      portrait.id = "prototype-portrait";
      portrait.alt = "";
      $("character-name").before(portrait);
    }
    const id = character?.selected_target_id;
    const sprite = ["branoc", "azhvielle", "zhaivra", "joruun"].includes(id)
      ? "assets/drifters/"+id+".png" : null;
    if (sprite && portrait.getAttribute("src") !== sprite) portrait.src = sprite;
    portrait.hidden = !previewScreen || !sprite;
  }

  const skillGroups = {
    attributes: ["growth-message", "skill-stats"],
    advancement: ["skill-advancement"],
    loadout: ["skill-loadout", "skill-available-moves", "skill-attacks"],
  };

  function renderSkillSections() {
    let choices = $("prototype-skill-sections");
    const active = previewScreen === "skills";
    if (!choices && !active) return;
    if (!choices) {
      choices = element("div", "prototype-skill-sections");
      choices.id = "prototype-skill-sections";
      choices.setAttribute("role", "group");
      choices.setAttribute("aria-label", "Skill sections");
      for (const [value, label] of [["attributes","Attributes"],["advancement","Advancement"],["loadout","Loadout"]]) {
        const button = element("button", "", label);
        button.type = "button";
        button.dataset.skillSection = value;
        button.addEventListener("click", () => {
          skillSection = value;
          renderSkillSections();
          choices.closest(".detail-page-content").scrollTop = 0;
        });
        choices.append(button);
      }
      $("growth-summary").after(choices);
    }
    choices.hidden = !active;
    for (const button of choices.children) {
      button.setAttribute("aria-pressed", String(button.dataset.skillSection === skillSection));
    }
    for (const [group, ids] of Object.entries(skillGroups)) {
      for (const id of ids) {
        const section = $(id);
        section.hidden = active && group !== skillSection;
        if (section.previousElementSibling?.matches(".detail-heading")) {
          section.previousElementSibling.hidden = section.hidden;
        }
      }
    }
  }

  function equipmentCard(label, item) {
    const card = element("section", "prototype-gear-card");
    card.setAttribute("aria-label", label);
    card.append(element("h4", "", label),
      element("strong", "", item?.display_name ?? "Empty slot"));
    if (item) {
      card.append(element("p", "", [
        item.slot_id, item.rarity && item.rarity+" +"+item.upgrade_rank,
        item.secured ? "Secured" : "Unsecured",
      ].filter(Boolean).join(" · ")));
      if (item.equipped_by_name) card.append(element("p", "", "Equipped by "+item.equipped_by_name));
      const details = element("ul");
      for (const summary of [...item.stat_summary, ...item.modifier_summary]) {
        details.append(element("li", "", summary));
      }
      if (details.childElementCount) card.append(details);
    }
    return card;
  }

  function renderComparison(equipment) {
    let comparison = $("equipment-comparison");
    const selected = previewScreen === "equipment" && equipment?.instances.find(
      item => item.instance_id === equipment.selected_instance_id,
    );
    if (!selected) {
      if (comparison) comparison.hidden = true;
      return;
    }
    if (!comparison) {
      comparison = element("div", "prototype-equipment-comparison");
      comparison.id = "equipment-comparison";
      comparison.setAttribute("aria-live", "polite");
      $("equipment-inspection").prepend(comparison);
    }
    const current = equipment.instances.find(item =>
      item.slot_id === selected.slot_id &&
      item.equipped_by_drifter_id === equipment.selected_target_id);
    comparison.replaceChildren(equipmentCard("Equipped in this slot", current),
      equipmentCard("Selected item", selected));
    comparison.hidden = false;
  }

  function mountMenuHeader(panel) {
    const title = $(panel.getAttribute("aria-labelledby"));
    const actions = panel.querySelector(":scope > :is(.character-options, .detail-options):not([hidden])");
    if (!title || !actions) return;
    const header = element("header", "prototype-menu-header");
    const titlePosition = document.createComment("Menu title position");
    const actionPosition = document.createComment("Menu actions position");
    title.before(titlePosition);
    actions.before(actionPosition);
    header.append(title, actions);
    panel.prepend(header);
    restoreMenuHeader = () => {
      titlePosition.replaceWith(title);
      actionPosition.replaceWith(actions);
      header.remove();
    };
  }

  function finishPreview(view, previousScreen, previousFocus, previousItem) {
    if (view.screen !== "skills" && view.screen !== "respec_confirmation") skillSection = "attributes";
    renderSkillSections();
    if (previewScreen === "character" || $("prototype-portrait")) renderPortrait(view.character);
    renderComparison(view.equipment);
    if (view.screen === "items" || view.screen === "healing_targets") {
      selectedSupply = view.inventory?.selected_item_key;
    }
    const active = overworld.querySelector(".overworld-detail-panel:not([hidden])");
    if (!previewScreen || !active) {
      const supply = $("prototype-use-supply");
      if (supply) supply.hidden = true;
      const notice = $("prototype-menu-notice");
      if (notice) notice.hidden = true;
      if (previousScreen && inExploration) {
        const action = ["items","item_inspect","healing_targets"].includes(previousScreen) ? "items" : "character";
        focusCommand($("overworld-options"), {kind:"overworld_action", action});
      }
      return;
    }
    const notice = $("prototype-menu-notice") ?? element("p", "prototype-menu-notice");
    notice.id = "prototype-menu-notice";
    notice.setAttribute("role", "status");
    notice.textContent = view.notice || "";
    notice.hidden = !view.notice;
    active.querySelector(".detail-page-content").after(notice);

    let supply = $("prototype-use-supply");
    if (previewScreen === "healing_targets") {
      if (!supply) {
        supply = element("p", "prototype-use-supply");
        supply.id = "prototype-use-supply";
        $("items-title").after(supply);
      }
      const item = view.inventory?.items.find(entry => entry.selection_key === selectedSupply);
      supply.textContent = item ? item.display_name+" · "+item.quantity+" in "+item.location_label : "";
    }
    if (supply) supply.hidden = previewScreen !== "healing_targets" || !supply.textContent;

    if (previewScreen === "healing_targets") {
      const back = commandButton(active, {kind:"overworld_action", action:"back"});
      const label = back?.querySelector(".choice-label");
      if (label) label.textContent = "Cancel";
    }
    if (!restoreMenuHeader) mountMenuHeader(active);
    const back = commandButton(active, {kind:"overworld_action", action:"back"});
    const cancel = commandButton(active, {kind:"overworld_action", action:"cancel"}) ??
      commandButton(active, {kind:"equipment_confirmation", confirmed:false});
    back?.classList.add("prototype-return");
    cancel?.classList.add("prototype-return");
    const body = active.querySelector(".detail-page-content");
    if (previousScreen !== previewScreen) {
      body.scrollTop = 0;
      if (previewScreen === "items" && previousItem &&
          focusCommand(active, {kind:"overworld_item", selection_key:previousItem})) return;
      if (previewScreen === "character" && ["skills", "equipment", "weapon"].includes(previousScreen) &&
          focusCommand(active, {kind:"overworld_action", action:previousScreen})) return;
      const heading = $(active.getAttribute("aria-labelledby"));
      heading.tabIndex = -1;
      heading.focus({preventScroll:true});
    } else if (previousFocus) {
      restoreFocus(active, previousFocus);
    }
  }

  function placeSubmenuOptions() {
    if (!submenuOptions) return;
    const panel = overworld.querySelector(".overworld-detail-panel:not([hidden])");
    const actions = panel?.querySelector(
      ":is(.prototype-menu-header, .overworld-detail-panel) > :is(.character-options, .detail-options):not([hidden])",
    );
    overworld.toggleAttribute("data-graphical-submenu", Boolean(actions));
    if (actions) actions.append(submenuOptions);
    else submenuOptions.remove();
  }

  function commandButton(scope, command) {
    return buttonForKey(scope, JSON.stringify(command));
  }

  function buttonForKey(scope, key) {
    return Array.from(scope.querySelectorAll("button[data-command]:enabled:not([aria-disabled=true])"))
      .find(button => button.dataset.command === key);
  }

  function restoreFocus(scope, key) {
    const button = buttonForKey(scope, key);
    button?.focus({preventScroll:true});
    return Boolean(button);
  }

  function focusCommand(scope, command) {
    return restoreFocus(scope, JSON.stringify(command));
  }

  if (overworldPrototype) {
    overworld.addEventListener("keydown", event => {
      if (event.key !== "Escape" || !previewScreen) return;
      const active = overworld.querySelector(".overworld-detail-panel:not([hidden])");
      const exit = active && (commandButton(active, {kind:"overworld_action", action:"cancel"}) ??
        commandButton(active, {kind:"equipment_confirmation", confirmed:false}) ??
        commandButton(active, {kind:"overworld_action", action:"back"}));
      if (exit) {
        event.preventDefault();
        exit.click();
      }
    });
  }
  function renderOverworldRoute(view, characterMenuActive, mainScreen) {
    const screenLabels = {
      companion_selection: "RECRUITMENT",
      party_selection: "PARTY SELECTION",
      discovery_searchers: "SEARCH SITE",
      discovery_targets: "CLAIM DISCOVERY",
      discovery_confirmation: "CONFIRM DISCOVERY",
      party_ready: "PARTY READY",
      extraction: "EXTRACTION",
      map: "ROUTE MAP",
      map_inspect: "ENCOUNTER INSPECTION",
      region_portal: "REGION PORTAL",
      region_destinations: "DESTINATIONS",
      story_scene: "STORY",
    };
    setText("screen-badge", characterMenuActive || mainScreen
      ? "OVERWORLD"
      : (screenLabels[view.screen] || view.screen.toUpperCase()));
    setText("location-label", view.location_label);
    setText("adventure-text", view.adventure_text);
    const hubBalance = $("hub-shared-gold");
    const showHubBalance = ["hub", "party_ready"].includes(view.screen) &&
      view.shared_gold != null;
    hubBalance.hidden = !showHubBalance;
    hubBalance.textContent = showHubBalance ? `Shared gold: ${view.shared_gold}` : "";

    const portable = portableHudOwned && (mainScreen || view.screen === "rest");
    $("route-actions").hidden = characterMenuActive || portable;
    $("overworld-options").hidden = characterMenuActive || portable;
    $("adventure-text").hidden = portable;
    if (!portable) renderOptions(
      $("route-actions"),
      characterMenuActive || !view.contextual_route_option ? [] : [view.contextual_route_option],
      (option) => ({ kind: "overworld_action", action: option.action }),
      (option) => option.action === "enter_encounter" ? "Enter Battle" : option.label,
      "overworld-option",
    );
    routeScreens.renderCompanionChoices(view);
    routeScreens.renderActivePartyChoices(view);
    routeScreens.renderTemporaryBossHelperChoices(view);
    routeScreens.renderDiscoveryChoices(view);
    routeScreens.renderExpeditions(view);
    routeScreens.renderRegions(view);
    routeScreens.renderOutingRewards(view);
    routeScreens.renderMapScreens(view);
    if (!portable) renderOptions(
      $("overworld-options"),
      view.options,
      (option) => ({ kind: "overworld_action", action: option.action }),
      (option) => option.label,
      "overworld-option",
    );

    if (overworldPrototype) {
      const map = commandButton($("overworld-options"), {kind:"overworld_action", action:"map"});
      map?.setAttribute("aria-controls", "parchment-map");
      map?.setAttribute("aria-expanded", "false");
    }
    if (overworldPrototype &&
        (mainScreen || view.screen === "rest")) {
      const options = commandButton($("overworld-options"), {kind:"overworld_action", action:"options"});
      if (options) {
        options.classList.add("woodland-options-trigger");
        options.setAttribute("aria-label", options.textContent.trim());
      }
    }
    const notice = $("notice");
    notice.hidden = portable || !view.notice;
    notice.textContent = view.notice || "";
  }

  function renderOverworld(view) {
    const previousScreen = previewScreen;
    const previousFocus = document.activeElement?.dataset.command;
    const previousItem = previousScreen === "healing_targets" ? selectedSupply : null;
    updatePreviewScope(view.screen);
    if (previousScreen !== previewScreen && restoreMenuHeader) {
      restoreMenuHeader();
      restoreMenuHeader = undefined;
    }
    const characterMenuScreens = [
      "character", "skills", "respec_confirmation", "weapon", "equipment", "equipment_confirmation", "alchemy_confirmation", "vendors", "merchant", "hub_inventory", "blacksmith", "enchanter", "alchemist", "items", "item_inspect", "healing_targets",
    ];
    const characterMenuActive = characterMenuScreens.includes(view.screen);
    const mainScreen = view.screen === "main";
    if (characterMenuActive) {
      $("overworld-screen").dataset.detailScreen = view.screen;
    } else {
      delete $("overworld-screen").dataset.detailScreen;
    }
    if (!overworld.hasAttribute("data-woodland-detail")) {
      renderOverworldRoute(view, characterMenuActive, mainScreen);
    }
    renderPlayer(view.character);
    renderEnemies([]);
    renderLog([]);

    $("character-panel").hidden = view.screen !== "character";
    $("skills-panel").hidden = view.screen !== "skills";
    $("respec-panel").hidden = view.screen !== "respec_confirmation";
    $("weapon-panel").hidden = view.screen !== "weapon";
    $("equipment-panel").hidden = !["equipment", "equipment_confirmation", "blacksmith", "enchanter"].includes(view.screen);
    $("items-panel").hidden = !["items", "item_inspect", "healing_targets"].includes(view.screen);
    $("vendors-panel").hidden = view.screen !== "vendors";
    $("hub-economy-panel").hidden = !["merchant", "hub_inventory", "blacksmith", "alchemist", "alchemy_confirmation"].includes(view.screen);
    $("merchant-panel").hidden = view.screen !== "blacksmith";
    if (view.screen === "character") characterScreens.renderCharacter(view);
    else if (view.screen === "skills") characterScreens.renderSkills(view);
    else if (view.screen === "respec_confirmation") characterScreens.renderRespec(view);
    else if (view.screen === "weapon") characterScreens.renderWeapon(view);
    else if (view.screen === "blacksmith") {
      characterScreens.renderEquipment(view);
      hubScreens.renderMerchant(view);
      hubScreens.renderHubEconomy(view);
    }
    else if (["equipment", "equipment_confirmation", "enchanter"].includes(view.screen)) characterScreens.renderEquipment(view);
    else if (["items", "item_inspect", "healing_targets"].includes(view.screen)) routeScreens.renderOverworldItems(view);
    else if (view.screen === "vendors") hubScreens.renderVendorDirectory(view);
    else if (["merchant", "hub_inventory", "alchemist", "alchemy_confirmation"].includes(view.screen)) hubScreens.renderHubEconomy(view);

    renderInventory($("inventory"), view);
    clear($("actions"));
    clear($("moves"));
    clear($("targets"));
    if (overworldPrototype) finishPreview(view, previousScreen, previousFocus, previousItem);
    placeSubmenuOptions();
  }
    return { renderOverworld, setWoodlandHud, setPortableHud, markBattleResults, renderParchmentMap: routeScreens.renderParchmentMap };
  };

  window.DDOverworldRendererFactory = createOverworldRenderer;
})();
