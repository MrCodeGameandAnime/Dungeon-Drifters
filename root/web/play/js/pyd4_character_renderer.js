(function () {
  const createCharacterRenderer = (context, shared) => {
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
  function renderCharacter(view) {
    const character = view.character;
    if (!character) return;
    setText("character-name", character.display_name);
    setText("character-archetype", character.archetype_label);
    renderPartyTargets("character-targets", character.targets);

    const stats = $("character-stats");
    clear(stats);
    for (const stat of character.stats || []) {
      const line = document.createElement("div");
      line.className = "character-stat";
      line.dataset.statName = stat.stat_name;
      line.textContent = `${stat.label}: ${stat.value}`;
      stats.append(line);
    }

    setText("character-level", `Level ${character.level}`);
    const resources = $("character-resources");
    clear(resources);
    appendStatus(resources, "HP", `${character.hp_current}/${character.hp_maximum}`);
    appendStatus(resources, "Mana", `${character.mana_current}/${character.mana_maximum}`);
    appendStatus(resources, "Super", `${character.super_current}/${character.super_maximum}`);
    const experience = character.exp_threshold == null
      ? "MAX LEVEL"
      : `${character.exp_current} / ${character.exp_threshold}`;
    setText("experience-value", experience);
    $("experience-progress").hidden = character.exp_threshold == null;
    $("experience-progress").value = character.exp_fill_bps;
    $("experience-progress").setAttribute("aria-valuetext", experience);
    renderOptions(
      $("character-options"),
      view.options,
      (option) => ({ kind: "overworld_action", action: option.action }),
      (option) => option.label,
      "overworld-option",
    );
  }

  function disabledStatLabel(reason) {
    if (reason === "no_growth_points") return "[No Growth Points]";
    if (reason === "stat_at_maximum") return "[Maximum]";
    return "[Unavailable]";
  }

  function renderSkills(view) {
    const skills = view.skills;
    if (!skills) return;
    renderPartyTargets("skills-targets", skills.targets);
    setText("growth-summary", `Growth Points: ${skills.growth_points_available}`);
    setText("growth-message", skills.growth_message);

    const stats = $("skill-stats");
    clear(stats);
    for (const [index, stat] of (skills.stats || []).entries()) {
      const row = document.createElement("div");
      row.className = "skill-stat";
      const number = document.createElement("span");
      number.className = "skill-number";
      number.textContent = `${index + 1}.`;
      const label = document.createElement("span");
      label.className = "skill-label";
      label.textContent = stat.label;
      const value = document.createElement("span");
      value.className = "skill-value";
      value.textContent = String(stat.value);
      row.append(number, label, value);
      if (stat.increase_visible) {
        row.append(makeButton(
          stat.increase_enabled || context.bindUnavailable ? "[+1]" : disabledStatLabel(stat.disabled_reason),
          stat.increase_enabled ? { kind: "stat_increase", stat_name: stat.stat_name } : null,
          stat.increase_enabled,
          context.bindUnavailable ? stat.disabled_reason : null,
          "stat-increase",
        ));
      }
      stats.append(row);
    }

    const attacks = $("skill-attacks");
    clear(attacks);
    for (const move of skills.moves || []) {
      const line = document.createElement("article");
      line.className = "skill-attack";
      const name = document.createElement("strong");
      name.textContent = move.name;
      const description = document.createElement("p");
      description.textContent = move.description;
      const resource = move.resource_type === "none" || !move.resource_cost
        ? "No resource cost"
        : `${String(move.resource_type).toUpperCase()} ${move.resource_cost}`;
      const values = document.createElement("p");
      values.className = "skill-attack-values";
      values.textContent = `Power ${move.power} | ${move.accuracy}% accuracy | ${resource} | ${move.damage_type}`;
      line.append(name, description, values);
      attacks.append(line);
    }

    const advancement = $("skill-advancement");
    const grouped = $("overworld-screen").dataset.overworldPrototype === "skills";
    const openTiers = new Set(Array.from(advancement.querySelectorAll("details[open]"),
      section => Number(section.dataset.tier)));
    const tiers = new Map();
    clear(advancement);
    for (const skill of skills.advancement_options || []) {
      let group = advancement;
      if (grouped) {
        group = tiers.get(skill.tier);
        if (!group) {
          group = document.createElement("details");
          group.className = "prototype-advancement-tier";
          group.dataset.tier = skill.tier;
          group.open = openTiers.has(skill.tier);
          const header = document.createElement("summary");
          const tier = document.createElement("strong");
          tier.textContent = "Tier "+skill.tier;
          const requirement = document.createElement("span");
          requirement.className = "prototype-tier-requirement";
          requirement.textContent = "Requires Level "+skill.minimum_level;
          header.append(tier,requirement);
          group.append(header);
          advancement.append(group);
          tiers.set(skill.tier,group);
        }
      }
      const row = document.createElement("article");
      row.className = "skill-advancement-row";
      row.dataset.skillId = skill.skill_id;
      const details = document.createElement("div");
      details.className = "skill-advancement-description";
      const title = document.createElement("strong");
      title.textContent = grouped ? skill.name + " · " + skill.kind.replaceAll("_"," ")
        : `${skill.name} | Tier ${skill.tier} ${skill.kind}`;
      const purpose = document.createElement("span");
      purpose.textContent = skill.purpose;
      const stateLine = document.createElement("span");
      stateLine.className = "skill-advancement-state";
      stateLine.textContent = skill.purchased
        ? "Purchased"
        : (skill.blocked_reason || `Level ${skill.minimum_level} | ${skill.gp_cost} GP`);
      details.append(title, purpose, stateLine);
      row.append(details);
      if (!skill.purchased) {
        row.append(makeButton(
          `Purchase · ${skill.gp_cost} GP`,
          skill.can_purchase
            ? {
                kind: "advancement_purchase",
                drifter_id: skills.selected_target_id,
                skill_id: skill.skill_id,
              }
            : null,
          skill.can_purchase,
          skill.blocked_reason,
          "skill-advancement-purchase",
        ));
      }
      group.append(row);
    }

    const loadout = $("skill-loadout");
    clear(loadout);
    const availableMoves = skills.available_moves || [];
    for (const slot of skills.loadout || []) {
      const row = document.createElement("label");
      row.className = "skill-loadout-row";
      row.dataset.slot = String(slot.slot);
      const slotName = document.createElement("span");
      slotName.textContent = `Slot ${slot.slot + 1}`;
      const select = document.createElement("select");
      select.className = "skill-loadout-select";
      select.dataset.slot = String(slot.slot);
      select.setAttribute("aria-label", `Normal move slot ${slot.slot + 1}`);
      for (const move of availableMoves) {
        const option = document.createElement("option");
        option.value = move.move_id;
        option.textContent = move.name;
        option.selected = move.move_id === slot.move.move_id;
        select.append(option);
      }
      select.disabled = availableMoves.length < 1;
      select.addEventListener("change", () => send({
        kind: "advancement_equip",
        drifter_id: skills.selected_target_id,
        move_id: select.value,
        slot: slot.slot,
      }));
      row.append(slotName, select);
      loadout.append(row);
    }

    const movePool = $("skill-available-moves");
    clear(movePool);
    for (const move of availableMoves) {
      const line = document.createElement("article");
      line.className = "skill-available-move";
      const name = document.createElement("strong");
      name.textContent = move.name;
      const summary = document.createElement("span");
      const resource = move.resource_type === "none" || !move.resource_cost
        ? "No resource cost"
        : `${String(move.resource_type).toUpperCase()} ${move.resource_cost}`;
      summary.textContent = `${resource} | ${move.damage_type || "utility"}`;
      line.append(name, summary);
      movePool.append(line);
    }
    renderOptions(
      $("skills-options"),
      view.options,
      (option) => ({ kind: "overworld_action", action: option.action }),
      (option) => option.label,
      "overworld-option",
    );
  }

  function renderRespec(view) {
    const preview = view.respec_preview;
    if (!preview) return;
    setText("respec-target", preview.display_name);
    setText(
      "respec-cost",
      preview.first_respec
        ? "First respec: no Revision Parchment required."
        : `Cost: ${preview.revision_parchment_cost} Revision Parchment.`,
    );
    setText(
      "respec-refund",
      `Growth Points: ${preview.current_growth_points} now | ${preview.growth_points_refunded} refunded | ${preview.resulting_growth_points} after respec`,
    );
    const renderLines = (id, values, format) => {
      const container = $(id);
      clear(container);
      for (const value of values || []) {
        const line = document.createElement("div");
        line.textContent = format(value);
        container.append(line);
      }
      if (!container.childElementCount) {
        const line = document.createElement("div");
        line.className = "merchant-empty";
        line.textContent = "None";
        container.append(line);
      }
    };
    renderLines(
      "respec-stat-points",
      preview.removed_stat_points,
      ([name, amount]) => `${name}: -${amount}`,
    );
    renderLines("respec-skills", preview.removed_skills, (skill) => skill);
    renderLines(
      "respec-result-stats",
      preview.resulting_stats,
      (stat) => `${stat.label}: ${stat.value}`,
    );
    renderDetailOptions("respec-options", view.options);
  }

  function renderWeapon(view) {
    const weapon = view.weapon;
    if (!weapon) return;
    setText("weapon-name", weapon.name);
    setText("weapon-type", weapon.weapon_type);
    setText("weapon-wielder", `Wielder: ${weapon.intended_wielder}`);

    const targets = $("weapon-targets");
    clear(targets);
    for (const target of weapon.targets || []) {
      const button = makeButton(
        target.display_name,
        { kind: "weapon_target", drifter_id: target.drifter_id },
        true,
        null,
        target.selected ? "merchant-target selected" : "merchant-target",
      );
      button.setAttribute("aria-pressed", String(target.selected));
      targets.append(button);
    }
    setText(
      "weapon-identities",
      `Physical identity: ${weapon.physical_identity || "None"} | Mystical identity: ${weapon.mystical_identity || "None"}`,
    );

    const components = $("weapon-components");
    clear(components);
    for (const slot of weapon.components || []) {
      const row = document.createElement("div");
      row.className = "weapon-component-slot merchant-row";
      const description = document.createElement("div");
      description.className = "merchant-row-description";
      const title = document.createElement("strong");
      title.textContent = slot.label;
      const installed = document.createElement("span");
      installed.className = "weapon-component-installed";
      installed.textContent = `Installed: ${slot.installed_component_name}`;
      description.append(title, installed);
      for (const effect of slot.installed_effect_summary || []) {
        const summary = document.createElement("span");
        summary.className = "weapon-effect-summary";
        summary.textContent = `Effect: ${effect}`;
        description.append(summary);
      }
      row.append(description);
      components.append(row);
    }

    const bonuses = $("weapon-bonuses");
    clear(bonuses);
    for (const bonus of weapon.bonuses || []) {
      const line = document.createElement("div");
      line.textContent = `${bonus.label} +${bonus.amount}`;
      bonuses.append(line);
    }
    setText("weapon-description", weapon.description);
    renderDetailOptions("weapon-options", view.options);
  }

  function renderEquipment(view) {
    const confirmation = view.screen === "equipment_confirmation";
    $("equipment-content").hidden = confirmation;
    $("equipment-confirmation-content").hidden = !confirmation;
    $("equipment-options").hidden = confirmation;
    $("equipment-confirmation-options").hidden = !confirmation;
    if (confirmation) {
      const preview = view.equipment_confirmation;
      setText("equipment-title", "Confirm Equipment Action");
      setText("equipment-confirmation-title", preview.title);
      const details = $("equipment-confirmation-details");
      clear(details);
      for (const detail of preview.details || []) {
        const line = document.createElement("div");
        line.textContent = detail;
        details.append(line);
      }
      renderOptions(
        $("equipment-confirmation-options"),
        view.options,
        (option) => ({
          kind: "equipment_confirmation",
          confirmed: option.action === "confirm",
        }),
        (option) => option.label,
        "overworld-option",
      );
      return;
    }

    const equipment = view.equipment;
    if (!equipment) return;
    setText(
      "equipment-title",
      view.screen === "blacksmith"
        ? "Blacksmith Services"
        : view.screen === "enchanter"
          ? "Enchanter Services"
          : "Equipment",
    );
    renderPartyTargets("equipment-targets", equipment.targets);
    const enchantingProgress = $("enchanting-progress");
    enchantingProgress.hidden = view.screen !== "enchanter";
    enchantingProgress.textContent = view.screen === "enchanter"
      ? `Enchanting Level ${equipment.enchanting_level} | ${equipment.enchanting_experience} XP`
      : "";
    const knownAffixes = $("enchanting-known-affixes");
    knownAffixes.hidden = view.screen !== "enchanter";
    clear(knownAffixes);
    for (const affix of equipment.known_affixes || []) {
      const row = document.createElement("div");
      row.textContent = affix;
      knownAffixes.append(row);
    }
    if (!knownAffixes.childElementCount && view.screen === "enchanter") {
      const empty = document.createElement("div");
      empty.textContent = "No affix recipes discovered.";
      knownAffixes.append(empty);
    }

    const inventory = $("equipment-inventory");
    clear(inventory);
    for (const [index, item] of (equipment.instances || []).entries()) {
      const state = [
        item.slot_id,
        item.secured ? "Secured" : "Unsecured",
        item.rarity ? `${item.rarity} +${item.upgrade_rank}` : null,
        item.equipped_by_name ? `Equipped by ${item.equipped_by_name}` : null,
      ].filter(Boolean).join(" | ");
      const button = makeButton(
        `${index + 1}. ${item.display_name} | ${state}`,
        { kind: "equipment_instance", instance_id: item.instance_id },
        true,
        null,
        item.instance_id === equipment.selected_instance_id
          ? "inventory-item-choice selected equipment-choice"
          : "inventory-item-choice equipment-choice",
      );
      button.setAttribute(
        "aria-pressed",
        String(item.instance_id === equipment.selected_instance_id),
      );
      inventory.append(button);
    }
    if (!inventory.childElementCount) {
      const empty = document.createElement("p");
      empty.className = "merchant-empty";
      empty.textContent = "No owned armor or accessories.";
      inventory.append(empty);
    }

    const modifiers = $("equipment-modifiers");
    clear(modifiers);
    for (const [index, modifier] of (equipment.modifiers || []).entries()) {
      const row = document.createElement("div");
      row.className = "merchant-row-description equipment-modifier";
      const title = document.createElement("strong");
      title.textContent = `${index + 1}. ${modifier.display_name} | Grade ${modifier.grade}`;
      const state = document.createElement("span");
      state.textContent = modifier.secured ? "Secured" : "Unsecured";
      row.append(title, state);
      modifiers.append(row);
    }
    if (!modifiers.childElementCount) {
      const empty = document.createElement("p");
      empty.className = "merchant-empty";
      empty.textContent = "No available modifiers.";
      modifiers.append(empty);
    }

    const selected = (equipment.instances || []).find(
      (item) => item.instance_id === equipment.selected_instance_id,
    );
    const inspection = $("equipment-inspection");
    inspection.hidden = !selected;
    if (selected) {
      setText("equipment-inspection-name", selected.display_name);
      const owner = selected.equipped_by_name
        ? `Equipped by ${selected.equipped_by_name}`
        : "Not equipped";
      setText(
        "equipment-inspection-state",
        `${selected.secured ? "Secured" : "Unsecured"} | ${selected.slot_id} | ${owner}`,
      );
      const stats = $("equipment-inspection-stats");
      clear(stats);
      for (const value of selected.stat_summary || []) {
        const line = document.createElement("div");
        line.textContent = value;
        stats.append(line);
      }
      const modifiers = $("equipment-inspection-modifiers");
      clear(modifiers);
      for (const value of selected.modifier_summary || []) {
        const line = document.createElement("div");
        line.textContent = value;
        modifiers.append(line);
      }
      if (!(selected.modifier_summary || []).length) {
        const line = document.createElement("div");
        line.textContent = "No installed modifiers.";
        modifiers.append(line);
      }

      const actions = $("equipment-actions");
      clear(actions);
      for (const action of equipment.actions || []) {
        const button = makeButton(
          action.summary ? `${action.label} | ${action.summary}` : action.label,
          {
            kind: "equipment_action",
            target_drifter_id: equipment.selected_target_id,
            equipment_instance_id: selected.instance_id,
            operation: action.operation,
            ...(action.modifier_instance_id
              ? { modifier_instance_id: action.modifier_instance_id }
              : {}),
            ...(action.affix_id ? { affix_id: action.affix_id } : {}),
            expected_transaction_sequence: view.hub_transaction_sequence,
          },
          action.enabled,
          action.disabled_reason,
          "merchant-action equipment-action",
        );
        actions.append(button);
      }
    }

    const accessories = $("equipment-accessories");
    clear(accessories);
    for (const slot of [equipment.pendant, equipment.ring]) {
      const line = document.createElement("div");
      line.textContent = `${slot.label}: ${slot.item_name}`;
      accessories.append(line);
    }
    const benefits = $("equipment-benefits");
    clear(benefits);
    for (const benefit of equipment.benefits || []) {
      const line = document.createElement("div");
      line.textContent = benefit;
      benefits.append(line);
    }
    const blacksmithOwnsBack = view.screen === "blacksmith";
    $("equipment-options").hidden = blacksmithOwnsBack;
    if (!blacksmithOwnsBack) {
      renderDetailOptions("equipment-options", view.options);
    }
  }

    return { renderCharacter, renderSkills, renderRespec, renderWeapon, renderEquipment };
  };

  window.DDCharacterRendererFactory = createCharacterRenderer;
})();
