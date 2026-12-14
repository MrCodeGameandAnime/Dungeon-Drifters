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
  function renderOverworld(view) {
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
    renderPlayer(view.character);
    renderEnemies([]);
    renderLog([]);
    const hubBalance = $("hub-shared-gold");
    const showHubBalance = ["hub", "party_ready"].includes(view.screen) &&
      view.shared_gold != null;
    hubBalance.hidden = !showHubBalance;
    hubBalance.textContent = showHubBalance ? `Shared gold: ${view.shared_gold}` : "";

    $("route-actions").hidden = characterMenuActive;
    $("overworld-options").hidden = characterMenuActive;
    renderOptions(
      $("route-actions"),
      characterMenuActive || !view.contextual_route_option ? [] : [view.contextual_route_option],
      (option) => ({ kind: "overworld_action", action: option.action }),
      (option) => option.label,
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
    renderOptions(
      $("overworld-options"),
      view.options,
      (option) => ({ kind: "overworld_action", action: option.action }),
      (option) => option.label,
      "overworld-option",
    );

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
    const notice = $("notice");
    notice.hidden = !view.notice;
    notice.textContent = view.notice || "";
  }
    return { renderOverworld };
  };

  window.DDOverworldRendererFactory = createOverworldRenderer;
})();
