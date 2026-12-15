  const VISUAL_ASSETS = Object.freeze({
    m8_art_drowned_reliquary: {
      src: "assets/m8/regions/drowned-reliquary.webp",
      alt: "Ruined pale-stone sanctuary partly flooded at low tide, with arches reflected in coastal water under a storm-gray sky.",
    },
    m8_art_ashen_vault: {
      src: "assets/m8/regions/ashen-vault.webp",
      alt: "Monumental stone doors set into an ash-coated cliff above a pale, windswept plain.",
    },
    m8_portrait_reliquary_sentinel: {
      src: "assets/m8/portraits/reliquary-sentinel.webp",
      alt: "Broad salt-worn armored guardian with a heavy shield in a flooded stone hall.",
    },
    m8_portrait_brine_oracle: {
      src: "assets/m8/portraits/brine-oracle.webp",
      alt: "Veiled figure in salt-crusted gray-green robes holding a small sphere of water before flooded arches.",
    },
    m8_portrait_drowned_stalker: {
      src: "assets/m8/portraits/drowned-stalker.webp",
      alt: "Lean hooded hunter in waterlogged wraps standing in a submerged stone corridor.",
    },
    m8_portrait_ashbound_hound: {
      src: "assets/m8/portraits/ashbound-hound.webp",
      alt: "Charcoal-gray hound dusted with ash, shown against dark stone.",
    },
    m8_portrait_tidebound_curator: {
      src: "assets/m8/portraits/tidebound-curator.webp",
      alt: "Ancient teal-armored keeper with a sea-worn bronze half-mask and closed book in flooded arches.",
    },
    m8_portrait_ashen_regent: {
      src: "assets/m8/portraits/ashen-regent.webp",
      alt: "Regal figure in dark ash-dusted armor and ridged helm against monumental stone.",
    },
  });

(function () {
  const createRendererShared = (context) => {
    const { $, clear, setText, send } = context;
  function appendStatus(container, label, value) {
    const line = document.createElement("div");
    line.className = "status-line";
    line.textContent = `${label} ${value == null ? "-" : value}`;
    container.append(line);
  }

  function makeButton(label, command, enabled, reason, className) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className || "battle-option";
    const text = document.createElement("span");
    text.className = "choice-label";
    text.textContent = label;
    button.append(text);
    const available = enabled !== false;
    if (!available && context.bindUnavailable) {
      context.bindUnavailable(button, reason);
      return button;
    }
    button.disabled = !available;
    button.setAttribute("aria-disabled", String(!available));
    if (!available && reason) {
      const detail = document.createElement("span");
      detail.className = "option-reason";
      const reasonText = {
        floor_two_replay_requires_available_helper:
          "Choose an active pair that leaves D3 or D4 available for the Floor II boss.",
        requires_floor_two_cleared: "Complete Floor II to unlock this component.",
        requires_floor_three_cleared: "Complete Floor III to unlock this component.",
        requires_floor_four_cleared: "Complete Floor IV to unlock this component.",
        insufficient_materials: "Not enough materials.",
      };
      detail.textContent = `Unavailable: ${reasonText[reason] || String(reason).replace(/_/g, " ")}`;
      button.title = detail.textContent;
      button.append(detail);
    }
    if (context.overworldPrototype && command) button.dataset.command = JSON.stringify(command);
    if (available && command) {
      button.addEventListener("click", () => send(command));
    }
    return button;
  }

  function makeQuantityInput(maximum, label) {
    const input = document.createElement("input");
    input.type = "number";
    input.min = "1";
    input.max = String(Math.max(1, maximum));
    input.step = "1";
    input.value = "1";
    input.inputMode = "numeric";
    input.className = "merchant-quantity";
    input.setAttribute("aria-label", `${label} quantity`);
    return input;
  }

  function makeQuantityButton(label, command, quantityInput, enabled, reason) {
    const button = makeButton(label, null, enabled, reason, "merchant-action");
    if (enabled) {
      button.addEventListener("click", () => {
        const quantity = Number(quantityInput.value);
        if (
          !Number.isInteger(quantity)
          || quantity < 1
          || quantity > Number(quantityInput.max)
        ) return;
        send({ ...command, quantity });
      });
    }
    return button;
  }

  function renderOptions(container, options, commandFactory, labelFactory, className) {
    clear(container);
    for (const option of options || []) {
      const label = labelFactory(option);
      container.append(
        makeButton(
          label,
          commandFactory(option),
          option.enabled,
          option.disabled_reason,
          className || "battle-option action-option",
        ),
      );
    }
  }

  function renderPartyTargets(containerId, targets) {
    const container = $(containerId);
    clear(container);
    for (const target of targets || []) {
      const button = makeButton(
        target.display_name,
        { kind: "character_target", drifter_id: target.drifter_id },
        true,
        null,
        target.selected ? "merchant-target selected" : "merchant-target",
      );
      button.setAttribute("aria-pressed", String(target.selected));
      container.append(button);
    }
  }

  function renderPlayer(player) {
    const stats = $("player-status");
    const details = $("player-details");
    clear(stats);
    clear(details);
    setText("player-title", player && player.display_name ? player.display_name : "Party");
    if (!player) {
      appendStatus(details, "Status", "Ready for the route");
      return;
    }
    appendStatus(stats, "HP", `${player.hp_current}/${player.hp_maximum}`);
    if (player.mana_current != null) appendStatus(stats, "Mana", `${player.mana_current}/${player.mana_maximum}`);
    if (player.defending) appendStatus(details, "Guarding", "Yes");
    if (player.temporary_labels && player.temporary_labels.length) {
      appendStatus(details, "State", player.temporary_labels.join(", "));
    }
  }

  function renderEnemies(enemies) {
    const container = $("enemies");
    clear(container);
    for (const enemy of enemies || []) {
      const card = document.createElement("div");
      card.className = `enemy${enemy.defeated ? " defeated" : ""}`;
      if (enemy.visual_asset_id) card.classList.add("has-portrait");
      appendVisualAsset(
        card,
        enemy.visual_asset_id,
        "enemy-portrait",
        () => card.classList.remove("has-portrait"),
      );
      const details = document.createElement("div");
      details.className = "enemy-details";
      const head = document.createElement("div");
      head.className = "enemy-head";
      const name = document.createElement("span");
      name.textContent = enemy.display_label;
      const hp = document.createElement("span");
      hp.textContent = `HP ${enemy.hp_current}/${enemy.hp_maximum}`;
      head.append(name, hp);
      details.append(head);
      if (enemy.temporary_labels && enemy.temporary_labels.length) {
        const meta = document.createElement("div");
        meta.className = "enemy-meta";
        meta.textContent = enemy.temporary_labels.join(", ");
        details.append(meta);
      }
      card.append(details);
      container.append(card);
    }
  }

  function formatLogEntry(entry) {
    const actor = entry.actor_name || "Combatant";
    const target = entry.target_name;
    const action = entry.action_name || "action";
    const targetContext = target && target !== actor ? ` against ${target}` : "";
    const lines = [];

    switch (entry.event_type) {
      case "encounter_start":
        lines.push(`A ${target || "foe"} blocks your path!`);
        break;
      case "initiative":
        lines.push(`${actor} will go first.`);
        break;
      case "damage":
        lines.push(`${actor} used ${action}${targetContext}.${entry.critical ? " Critical hit!" : ""} It dealt ${entry.amount} damage.`);
        break;
      case "miss":
        lines.push(`${actor} used ${action}${targetContext}, but missed.`);
        break;
      case "healing":
        lines.push(`${actor} used ${action}${targetContext}. It restored ${entry.amount} health.`);
        break;
      case "mana_restoration":
        lines.push(`${actor} used ${action}${targetContext}. It restored ${entry.amount} Mana.`);
        break;
      case "defend":
        lines.push(`${actor} used Defend.`);
        break;
      case "utility":
        lines.push(`${actor} used ${action}. It resolved.`);
        break;
      case "action_rejected":
        lines.push(`${actor} used ${action}${targetContext}, but it failed: ${entry.reason || "unavailable"}.`);
        break;
      case "input_rejected":
        lines.push(`That input is not available: ${String(entry.rejection_reason || "unknown").replace(/_/g, " ")}.`);
        break;
      case "victory":
        lines.push(`${actor} is victorious over ${target || "the enemy"}.`);
        break;
      case "defeat":
        lines.push(`${actor} was defeated by ${target || "the enemy"}.`);
        break;
      case "inventory":
        if (entry.accepted === false) lines.push("That inventory action is not available.");
        else if (entry.action_name) lines.push(`${actor} used ${entry.action_name}.`);
        break;
      case "status":
        break;
      case "hazard_warning":
        lines.push(entry.reason || "A hazard is imminent.");
        break;
      case "hazard_damage":
        lines.push(`Falling stone struck ${target || "the party"} for ${entry.amount} damage.`);
        break;
      default:
        lines.push(String(entry.event_type || "Battle event").replace(/_/g, " "));
    }

    if (entry.resource_spent) lines.push(`Resource spent: ${entry.resource_spent}.`);
    if (entry.statuses_applied && entry.statuses_applied.length) {
      lines.push(`Statuses applied: ${entry.statuses_applied.join(", ")}.`);
    }
    for (const outcome of entry.outcomes || []) {
      let detail = String(outcome.outcome_type).replace(/_/g, " ");
      if (outcome.charge_count != null) detail += ` (${outcome.charge_count}/3)`;
      if (outcome.amount) detail += ` (${outcome.amount})`;
      lines.push(detail.charAt(0).toUpperCase() + detail.slice(1) + ".");
    }
    return lines;
  }

  function renderLog(entries) {
    const container = $("battle-log");
    clear(container);
    for (const entry of entries || []) {
      for (const message of formatLogEntry(entry)) {
        const line = document.createElement("div");
        line.className = "log-entry";
        line.textContent = message;
        container.append(line);
      }
    }
  }

  function appendChoiceDetail(button, className, value) {
    if (!value) return;
    const detail = document.createElement("span");
    detail.className = className;
    detail.textContent = value;
    button.append(detail);
  }

  function appendVisualAsset(container, assetId, className, onMissing) {
    const asset = VISUAL_ASSETS[assetId];
    if (!asset) return null;
    const image = document.createElement("img");
    image.className = className;
    image.alt = asset.alt;
    image.dataset.visualAssetId = assetId;
    image.addEventListener("error", () => {
      container.dataset.visualAssetFallback = assetId;
      image.remove();
      if (onMissing) onMissing();
    }, { once: true });
    image.src = asset.src;
    container.insertBefore(image, container.firstChild);
    return image;
  }

  function renderMoveOptions(container, options, commandKind) {
    clear(container);
    for (const option of options || []) {
      const button = makeButton(
        `${option.number}. ${option.name}`,
        { kind: commandKind, key: option.selection_key },
        option.enabled,
        option.disabled_reason,
        "battle-option battle-choice move-choice",
      );
      const label = document.createElement("span");
      label.className = "choice-label";
      label.textContent = button.textContent;
      button.textContent = "";
      button.append(label);
      const tags = (option.tags || []).filter((tag) => tag !== option.resource_label);
      appendChoiceDetail(button, "choice-meta", tags.join(" | "));
      if (option.resource_label) appendChoiceDetail(button, "choice-cost", option.resource_label);
      appendChoiceDetail(button, "choice-summary", option.rules_summary);
      container.append(button);
    }
    appendBack(container);
  }

  function renderTargets(container, options) {
    clear(container);
    for (const option of options || []) {
      const button = makeButton(
        `${option.number}. ${option.display_label}`,
        { kind: "target", target_id: option.target_id },
        option.enabled,
        option.disabled_reason,
        "battle-option battle-choice target-choice",
      );
      appendChoiceDetail(button, "choice-meta", `HP ${option.hp_current}/${option.hp_maximum}`);
      appendChoiceDetail(button, "choice-state", (option.temporary_labels || []).join(", "));
      const preview = option.move_preview;
      if (preview) {
        const tags = (preview.tags || []).filter((tag) => tag !== preview.resource_label);
        const moveMeta = [tags.join(" | "), preview.resource_label].filter(Boolean).join(" · ");
        appendChoiceDetail(button, "choice-meta", `${preview.name}${moveMeta ? ` · ${moveMeta}` : ""}`);
        appendChoiceDetail(button, "choice-summary", preview.rules_summary);
      }
      container.append(button);
    }
    appendBack(container);
  }

  function appendBack(container) {
    container.append(makeButton("Back", { kind: "back" }, true, null, "battle-option back-option"));
  }

  function renderInventory(container, view) {
    clear(container);
    const phase = view.interaction_phase;
    const heading = document.createElement("h3");
    const message = document.createElement("p");

    if (phase === "inventory") {
      heading.textContent = "Choose an item:";
      container.append(heading);
      if (view.inventory_items && view.inventory_items.length) {
        renderOptions(
          container,
          view.inventory_items,
          (item) => ({ kind: "inventory_item", item_id: item.item_id }),
          (item) => `${item.number}. ${item.display_name} × ${item.quantity}`,
        );
      } else {
        message.textContent = "Your inventory is empty.";
        container.append(message);
      }
    } else if (phase === "inventory_item") {
      heading.textContent = view.selected_inventory_item
        ? `${view.selected_inventory_item.display_name} × ${view.selected_inventory_item.quantity}`
        : "Item";
      container.append(heading);
      renderOptions(
        container,
        view.inventory_commands,
        (option) => ({ kind: "inventory_command", command: option.command }),
        (option) => `${option.number}. ${option.label}`,
      );
    } else if (phase === "inventory_inspect") {
      const inspection = view.inventory_inspection;
      if (inspection) {
        heading.textContent = inspection.display_name;
        message.textContent = inspection.description;
        container.append(heading, message);
      }
    } else if (phase === "inventory_combination") {
      heading.textContent = "Choose a companion item:";
      container.append(heading);
      renderOptions(
        container,
        view.inventory_companions,
        (item) => ({ kind: "inventory_companion", item_id: item.item_id }),
        (item) => `${item.number}. ${item.display_name} × ${item.quantity}`,
      );
    } else if (phase === "inventory_confirmation") {
      const confirmation = view.inventory_confirmation;
      if (confirmation) {
        heading.textContent = `Combine ${confirmation.source_display_name} and ${confirmation.companion_display_name}`;
        message.textContent = `to prepare ${confirmation.result_display_name}?`;
        container.append(heading, message);
        container.append(
          makeButton("Yes", { kind: "inventory_confirm", confirmed: true }, true, null, "battle-option action-option"),
          makeButton("No", { kind: "inventory_confirm", confirmed: false }, true, null, "battle-option action-option"),
        );
      }
    } else {
      return;
    }

    appendBack(container);
  }
  function renderDetailOptions(containerId, options) {
    renderOptions(
      $(containerId),
      options,
      (option) => ({ kind: "overworld_action", action: option.action }),
      (option) => option.label,
      "overworld-option",
    );
  }

    return {
      appendBack,
      appendChoiceDetail,
      appendStatus,
      appendVisualAsset,
      clear,
      makeButton,
      makeQuantityButton,
      makeQuantityInput,
      renderDetailOptions,
      renderEnemies,
      renderInventory,
      renderLog,
      renderMoveOptions,
      renderOptions,
      renderPartyTargets,
      renderPlayer,
      renderTargets,
      setText,
    };
  };

  window.DDRendererSharedFactory = createRendererShared;
})();
