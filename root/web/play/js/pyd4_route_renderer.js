(function () {
  const createRouteRenderer = (context, shared) => {
    const { $, clear, setText, send } = context;
    const {
      appendBack,
      appendChoiceDetail,
      appendStatus,
      appendVisualAsset,
      makeButton,
      makeQuantityButton,
      makeQuantityInput,
      renderDetailOptions,
      renderEnemies,
      renderInventory,
      renderLog,
      renderOptions,
      renderPartyTargets,
      renderPlayer,
      renderTargets,
    } = shared;
  function renderCompanionChoices(view) {
    const section = $("companion-selection");
    const visible = view.screen === "companion_selection";
    section.hidden = !visible;
    if (!visible) return;
    setText(
      "companion-funds",
      view.recruitment_cost == null
        ? `Shared gold: ${view.shared_gold}`
        : `Shared gold: ${view.shared_gold} | Recruitment cost: ${view.recruitment_cost}`,
    );
    const container = $("companion-choices");
    clear(container);
    const candidates = view.companion_choices || [];
    if (candidates.length === 0) {
      container.textContent = "No companions are currently available to recruit.";
      return;
    }
    for (const candidate of candidates) {
      const button = makeButton(
        candidate.display_name,
        {
          kind: "companion",
          drifter_id: candidate.drifter_id,
          event_id: candidate.event_id,
        },
        candidate.enabled,
        candidate.disabled_reason,
        "companion-choice",
      );
      appendChoiceDetail(button, "companion-role", candidate.archetype_label);
      appendChoiceDetail(button, "companion-summary", candidate.summary);
      appendChoiceDetail(button, "companion-cost", `${candidate.cost} gold`);
      container.append(button);
    }
  }

  function renderActivePartyChoices(view) {
    const section = $("party-selection");
    const visible = view.screen === "party_selection";
    section.hidden = !visible;
    if (!visible) return;
    const container = $("party-pair-choices");
    clear(container);
    for (const choice of view.active_party_choices || []) {
      const button = makeButton(
        `${choice.display_names[0]} + ${choice.display_names[1]}`,
        { kind: "active_pair", drifter_ids: choice.drifter_ids },
        true,
        null,
        `party-pair-choice${choice.selected ? " is-selected" : ""}`,
      );
      container.append(button);
    }
  }

  function renderTemporaryBossHelperChoices(view) {
    const section = $("boss-helper-selection");
    const visible = view.screen === "floor_two_helper_selection";
    section.hidden = !visible;
    if (!visible) return;
    const container = $("boss-helper-choices");
    clear(container);
    for (const choice of view.temporary_helper_choices || []) {
      const button = makeButton(
        choice.display_name,
        { kind: "floor_two_boss_helper", drifter_id: choice.drifter_id },
        true,
        null,
        "party-pair-choice",
      );
      appendChoiceDetail(button, "companion-role", choice.archetype_label);
      appendChoiceDetail(button, "companion-summary", `Level ${choice.level} | Floor II boss only`);
      container.append(button);
    }
  }

  function renderDiscoveryChoices(view) {
    const section = $("discovery-selection");
    const searcherSelection = view.screen === "discovery_searchers";
    const targetSelection = view.screen === "discovery_targets";
    section.hidden = !(searcherSelection || targetSelection);
    clear($("discovery-choices"));
    if (section.hidden) return;
    setText("discovery-reward", view.discovery_reward_text);
    for (const choice of view.discovery_choices || []) {
      $("discovery-choices").append(makeButton(
        choice.display_name,
        {
          kind: searcherSelection ? "discovery_searcher" : "discovery_target",
          drifter_id: choice.drifter_id,
        },
        true,
        null,
        "discovery-choice",
      ));
    }
  }

  function renderExpeditions(view) {
    const active = view.expedition_status;
    const liveStatus = $("expedition-live-status");
    liveStatus.hidden = !active;
    if (active) {
      const remaining = active.remaining_seconds;
      const clock = remaining === 0
        ? "Complete; settles when the outing ends."
        : `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")} remaining`;
      liveStatus.textContent = `Expedition: ${active.category_label} | ${active.destination_floor_label} | ${clock} | ${active.expedition_member_names.join(" + ")}`;
    } else {
      liveStatus.textContent = "";
    }

    const section = $("expedition-panel");
    const visible = ["expeditions", "expedition_setup", "expedition_confirmation"].includes(view.screen);
    section.hidden = !visible;
    if (!visible) return;

    setText("expedition-energy", `Energy ${view.expedition_energy}/100 | Launch cost 10`);
    setText("expedition-panel-summary", view.adventure_text);
    const choices = $("expedition-choices");
    const reports = $("expedition-reports");
    const confirmation = $("expedition-confirmation-content");
    clear(choices);
    clear(reports);
    clear(confirmation);
    choices.hidden = view.screen !== "expedition_setup";
    reports.hidden = view.screen !== "expeditions";
    confirmation.hidden = view.screen !== "expedition_confirmation";

    if (view.screen === "expedition_setup") {
      for (const choice of view.expedition_choices || []) {
        const button = makeButton(
          `${choice.destination_floor_label} | ${choice.category_label}`,
          {
            kind: "expedition_plan",
            destination_floor_id: choice.destination_floor_id,
            category: choice.category,
          },
          choice.enabled,
          choice.disabled_reason,
          "expedition-choice",
        );
        if (!choice.enabled && !context.bindUnavailable) {
          appendChoiceDetail(button, "choice-summary", choice.disabled_reason);
        }
        choices.append(button);
      }
    }
    if (view.screen === "expeditions") {
      const unclaimed = (view.expedition_reports || []).filter((item) => !item.claimed);
      if (!view.expedition_reports || view.expedition_reports.length === 0) {
        const empty = document.createElement("p");
        empty.textContent = "No completed expedition reports.";
        reports.append(empty);
      }
      for (const report of view.expedition_reports || []) {
        const row = document.createElement("div");
        row.className = "expedition-report";
        const summary = document.createElement("p");
        summary.textContent = `${report.destination_floor_label} | ${report.category_label} | ${report.reward_summary}`;
        row.append(summary);
        if (report.claimed) {
          const claimed = document.createElement("span");
          claimed.textContent = "Claimed";
          row.append(claimed);
        } else {
          row.append(makeButton(
            "Claim report",
            { kind: "expedition_report", report_id: report.report_id },
            true,
            null,
            "overworld-option",
          ));
        }
        reports.append(row);
      }
      if (unclaimed.length === 0 && view.expedition_reports && view.expedition_reports.length) {
        const allClaimed = document.createElement("p");
        allClaimed.textContent = "All reports have been claimed.";
        reports.append(allClaimed);
      }
    }
    if (view.screen === "expedition_confirmation" && view.expedition_confirmation) {
      const details = view.expedition_confirmation;
      for (const line of [
        `Outing: ${details.outing_floor_label}`,
        `Destination: ${details.destination_floor_label}`,
        `Assignment: ${details.category_label}`,
        `Expedition pair: ${details.expedition_member_names.join(" + ")}`,
        `Energy: ${details.energy_cost} | Available: ${details.current_energy}`,
        "The 20-minute timer starts when confirmed.",
      ]) {
        const item = document.createElement("p");
        item.textContent = line;
        confirmation.append(item);
      }
    }
  }

  function renderRegions(view) {
    const section = $("region-panel");
    const visible = ["region_portal", "region_destinations"].includes(view.screen);
    section.hidden = !visible;
    if (!visible) return;

    setText("region-panel-summary", view.adventure_text);
    const choices = $("region-choices");
    const facts = $("region-facts");
    clear(choices);
    clear(facts);

    if (view.screen === "region_portal") {
      for (const region of view.region_choices || []) {
        const button = makeButton(
          region.display_name,
          { kind: "region", region_id: region.region_id },
          region.selectable,
          region.message,
          "region-choice",
        );
        if (region.message) appendChoiceDetail(button, "region-detail", region.message);
        choices.append(button);
      }
    } else {
      for (const destination of view.destination_choices || []) {
        const button = makeButton(
          destination.display_name,
          { kind: "destination", destination_id: destination.destination_id },
          destination.enabled,
          destination.disabled_reason,
          "region-choice",
        );
        if (destination.visual_asset_id) button.classList.add("has-region-art");
        appendVisualAsset(
          button,
          destination.visual_asset_id,
          "region-choice-art",
          () => button.classList.remove("has-region-art"),
        );
        if (destination.knowledge_status) {
          appendChoiceDetail(
            button,
            "region-detail",
            destination.knowledge_status[0].toUpperCase() + destination.knowledge_status.slice(1),
          );
        }
        choices.append(button);
      }
    }

    for (const fact of view.knowledge_facts || []) {
      const line = document.createElement("p");
      line.className = "region-fact";
      line.textContent = `${fact.label}: ${fact.status[0].toUpperCase()}${fact.status.slice(1)}`;
      facts.append(line);
    }
  }

  function renderOutingRewards(view) {
    const section = $("extraction-rewards");
    const rewards = view.screen === "extraction" ? view.outing_rewards : null;
    section.hidden = !rewards;
    clear(section);
    if (!rewards) return;
    const heading = document.createElement("h3");
    heading.textContent = "Pending rewards";
    const summary = document.createElement("p");
    summary.textContent = `${rewards.experience} EXP | ${rewards.gold} gold`;
    section.append(heading, summary);
    for (const item of rewards.items || []) {
      const line = document.createElement("p");
      line.textContent = `${item.quantity} x ${item.display_name || item.item_id}`;
      section.append(line);
    }
    if (!rewards.items || rewards.items.length === 0) {
      const line = document.createElement("p");
      line.textContent = "Items: none";
      section.append(line);
    }
  }

  const parchmentGlyphs = {Encounter: "\u2694\uFE0E", Rest: "", Boss: "\u2620\uFE0E", Dungeon: ""};

  function renderParchmentMap(view) {
    const trail = $("parchment-map-nodes");
    clear(trail);
    for (const location of view.route_map.nodes) {
      if (location.state !== "completed" && location.state !== "current") continue;
      const node = document.createElement("li");
      if (location.state === "current") node.setAttribute("aria-current", "location");
      const marker = document.createElement("span");
      marker.className = "parchment-marker";
      marker.dataset.kind = location.kind_label;
      marker.setAttribute("role", "img");
      marker.setAttribute("aria-label", location.kind_label);
      marker.textContent = parchmentGlyphs[location.kind_label] ?? "\u25C6";
      const name = document.createElement("span");
      name.textContent = location.display_label;
      node.append(marker, name);
      trail.append(node);
    }
  }

  function renderMapScreens(view) {
    const mapPanel = $("route-map-panel");
    const mapVisible = view.screen === "map";
    mapPanel.hidden = !mapVisible;
    if (mapVisible) {
      const list = $("route-map-nodes");
      clear(list);
      const stateLabels = {
        current: "Current",
        completed: "Completed",
        remaining: "Remaining",
      };
      for (const node of (view.route_map && view.route_map.nodes) || []) {
        const row = document.createElement("li");
        row.className = `route-map-node route-map-node-${node.state}`;
        const details = document.createElement("div");
        details.className = "route-map-node-details";
        const label = document.createElement("span");
        label.className = "route-map-node-label";
        label.textContent = node.display_label;
        const kind = document.createElement("span");
        kind.className = "route-map-node-kind";
        kind.textContent = node.kind_label;
        const status = document.createElement("span");
        status.className = "route-map-node-state";
        status.textContent = stateLabels[node.state] || "Unknown";
        details.append(label, kind);
        row.append(details, status);
        list.append(row);
      }
      if (!list.childElementCount) {
        const empty = document.createElement("li");
        empty.className = "route-map-empty";
        empty.textContent = "Route information is unavailable.";
        list.append(empty);
      }
    }

    const inspectionPanel = $("encounter-inspection-panel");
    const inspectionVisible = view.screen === "map_inspect";
    inspectionPanel.hidden = !inspectionVisible;
    if (!inspectionVisible) return;

    const inspection = view.encounter_inspection;
    setText(
      "encounter-inspection-name",
      inspection ? inspection.encounter_label : "No upcoming encounter",
    );
    setText(
      "encounter-inspection-kind",
      inspection ? (inspection.boss ? "Boss encounter" : "Encounter") : "",
    );
    const composition = $("encounter-inspection-composition");
    clear(composition);
    for (const enemy of (inspection && inspection.composition) || []) {
      const item = document.createElement("li");
      item.textContent = enemy;
      composition.append(item);
    }
  }

  function renderOverworldItems(view) {
    const inventory = view.inventory;
    const inspecting = view.screen === "item_inspect";
    const choosingHealingTarget = view.screen === "healing_targets";
    const list = $("items-list");
    const details = $("items-inspection");
    clear(list);
    details.hidden = !inspecting;
    const selectedItemId = inventory && inventory.selected_item_key
      ? inventory.selected_item_key.split(":").pop()
      : "healing_potion";
    const usingManaPotion = selectedItemId === "mana_potion";
    setText(
      "items-title",
      choosingHealingTarget
        ? `Choose a Drifter for ${usingManaPotion ? "Mana" : "HP"}`
        : "Items",
    );

    if (choosingHealingTarget) {
      for (const target of view.healing_targets || []) {
        list.append(makeButton(
          `${target.display_name} | ${usingManaPotion ? "Mana" : "HP"} ${usingManaPotion ? target.mana_current : target.hp_current}/${usingManaPotion ? target.mana_maximum : target.hp_maximum}`,
          { kind: "overworld_healing_target", drifter_id: target.drifter_id },
          true,
          null,
          "inventory-item-choice",
        ));
      }
    } else if (inspecting) {
      const item = inventory && inventory.inspected_item;
      setText("items-inspection-name", item ? item.display_name : "Item");
      setText(
        "items-inspection-quantity",
        item ? `Quantity: ${item.quantity} | ${item.location_label}` : "",
      );
      setText("items-inspection-description", item ? item.description : "");
    } else {
      for (const item of (inventory && inventory.items) || []) {
        const button = makeButton(
          `${item.display_name} x${item.quantity} | ${item.location_label}`,
          { kind: "overworld_item", selection_key: item.selection_key },
          true,
          null,
          inventory.selected_item_key === item.selection_key
            ? "inventory-item-choice selected"
            : "inventory-item-choice",
        );
        button.setAttribute(
          "aria-pressed",
          String(inventory.selected_item_key === item.selection_key),
        );
        list.append(button);
      }
      if (!list.childElementCount) {
        const empty = document.createElement("p");
        empty.className = "merchant-empty";
        empty.textContent = "No items are currently available.";
        list.append(empty);
      }
    }

    renderDetailOptions("items-options", view.options);
  }

    return { renderCompanionChoices, renderActivePartyChoices, renderTemporaryBossHelperChoices, renderDiscoveryChoices, renderExpeditions, renderRegions, renderOutingRewards, renderMapScreens, renderParchmentMap, renderOverworldItems };
  };

  window.DDRouteRendererFactory = createRouteRenderer;
})();
