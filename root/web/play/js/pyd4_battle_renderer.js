(function () {
  const createBattleRenderer = (context, shared) => {
    const { $, clear, setText } = context;
    const {
      appendBack,
      makeButton,
      renderEnemies,
      renderInventory,
      renderLog,
      renderMoveOptions,
      renderOptions,
      renderPlayer,
      renderTargets,
    } = shared;
  function renderSuperMeter(meter) {
    const current = meter ? meter.current : 0;
    const maximum = meter ? meter.maximum : 0;
    const fill = meter ? meter.fill_bps : 0;
    $("super-progress").value = fill;
    $("super-progress").setAttribute("aria-valuetext", `${current} / ${maximum}`);
    setText("super-value", `${current} / ${maximum}`);
    $("super-ready").hidden = !(meter && meter.activation_offered);
  }

  function renderMomentumMeter(momentum) {
    const enabled = momentum.enabled !== false;
    const activeBonuses = [];
    if (momentum.critical_bonus_percent_points) {
      activeBonuses.push(
        `Critical chance +${momentum.critical_bonus_percent_points} percentage points`,
      );
    }
    if (momentum.outgoing_damage_bonus_percent) {
      activeBonuses.push(
        `Outgoing damage +${momentum.outgoing_damage_bonus_percent}%`,
      );
    }
    if (momentum.incoming_mitigation_percent) {
      activeBonuses.push(
        `Incoming mitigation +${momentum.incoming_mitigation_percent}%`,
      );
    }
    const bonusText = !enabled
      ? "No Momentum bonuses active"
      : activeBonuses.length
      ? activeBonuses.join("; ")
      : "No Momentum bonuses active";
    setText(
      "momentum-control",
      enabled
        ? `Momentum ${momentum.position}/10 - ${momentum.control_label}`
        : `Momentum ${momentum.position}/10 - Disabled`,
    );
    setText("momentum-bonuses", bonusText);
    const track = $("momentum-track");
    track.dataset.enabled = String(enabled);
    track.setAttribute("aria-valuenow", String(momentum.position));
    track.setAttribute(
      "aria-valuetext",
      enabled ? `${momentum.control_label}. ${bonusText}` : "Momentum disabled",
    );
    track.style.setProperty("--momentum-position", String(momentum.position));
  }

  function renderPartyMembers(members) {
    const container = $("party-members");
    clear(container);
    for (const member of members || []) {
      const card = document.createElement("article");
      card.className = `party-member${member.active ? " is-active" : ""}`;
      card.dataset.targetId = member.target_id;
      const heading = document.createElement("h3");
      heading.textContent = member.display_name;
      if (member.active) {
        const marker = document.createElement("span");
        marker.className = "active-actor";
        marker.textContent = "Active";
        heading.append(" ", marker);
      }
      card.append(heading);
      const lines = [
        `HP ${member.hp_current}/${member.hp_maximum}`,
      ];
      if (member.mana_current != null) {
        lines.push(`Mana ${member.mana_current}/${member.mana_maximum}`);
      }
      if (member.super_current != null) {
        lines.push(`Super ${member.super_current}/${member.super_maximum}`);
      }
      if (member.defending) lines.push("Guarding");
      if (member.temporary_labels && member.temporary_labels.length) {
        lines.push(member.temporary_labels.join(", "));
      }
      const status = document.createElement("div");
      status.className = "party-member-status";
      status.textContent = lines.join(" | ");
      card.append(status);
      container.append(card);
    }
  }

  function renderBattle(view) {
    const phase = view.interaction_phase;
    $("app").dataset.interactionPhase = phase;
    $("battle-screen").dataset.interactionPhase = phase;
    const matchupPlayer = view.party_members && view.party_members.length
      ? view.party_members.map((member) =>
        `${member.display_name}${member.active ? " (Active)" : ""}`).join(" / ")
      : (view.visual && view.visual.player_lines && view.visual.player_lines.length
        ? view.visual.player_lines.join(" ")
        : view.player.display_name);
    setText("battle-matchup", `[ ${matchupPlayer} ]   VS   [ ${view.encounter_label} ]`);
    const expeditionStatus = $("battle-expedition-status");
    expeditionStatus.hidden = !view.expedition_status;
    expeditionStatus.textContent = view.expedition_status || "";
    const hasParty = Boolean(view.party_members && view.party_members.length);
    $("player-panel").hidden = hasParty;
    $("party-panel").hidden = !hasParty;
    if (hasParty) renderPartyMembers(view.party_members);
    renderPlayer(view.player);
    renderEnemies(view.enemies);
    renderLog(view.log_entries);
    renderMomentumMeter(view.momentum);
    renderSuperMeter(view.super_meter);

    const actions = $("actions");
    const moves = $("moves");
    const targets = $("targets");
    const inventory = $("inventory");
    clear(actions);
    clear(moves);
    clear(targets);
    clear(inventory);

    if (phase === "actions") {
      setText("controls-title", "Actions");
      renderOptions(
        actions,
        view.action_options,
        (option) => ({ kind: "action", intent: option.intent }),
        (option) => option.label,
      );
      if (view.super_meter.activation_offered) {
        actions.append(makeButton("Super", { kind: "action", intent: "super" }, true, null, "battle-option action-option"));
      }
    } else if (phase === "regular_moves" || phase === "healing_moves" || phase === "super_moves") {
      setText("controls-title", phase === "super_moves" ? "Choose a Super:" : "Choose a move:");
      renderMoveOptions(moves, view.move_options, "move");
    } else if (phase === "targets") {
      setText("controls-title", "Choose a target:");
      renderTargets(targets, view.target_options);
    } else if (phase === "healing_targets") {
      const isManaPotion = view.healing_item_id === "mana_potion";
      setText("controls-title", isManaPotion ? "Use Mana Potion on:" : "Use Healing Potion on:");
      renderOptions(
        targets,
        view.healing_target_options,
        (option) => ({ kind: "healing_target", target_id: option.target_id, item_id: view.healing_item_id }),
        (option) => `${option.number}. ${option.display_label} | ${isManaPotion ? "Mana" : "HP"} ${isManaPotion ? option.mana_current : option.hp_current}/${isManaPotion ? option.mana_maximum : option.hp_maximum}`,
        "battle-option target-choice",
      );
      appendBack(targets);
    } else if (phase === "complete" && view.settlement_pending) {
      setText("controls-title", "The result could not be saved");
      inventory.append(makeButton(
        "Retry saving result",
        { kind: "recover_battle_settlement" },
        true,
        null,
        "battle-option action-option",
      ));
    } else {
      const headings = {
        inventory: "Items",
        inventory_item: "Item actions",
        inventory_inspect: "Item details",
        inventory_combination: "Combine items",
        inventory_confirmation: "Confirm combination",
        healing_targets: "Choose a Drifter to heal",
        complete: "Battle complete",
      };
      setText("controls-title", headings[phase] || "Battle");
      renderInventory(inventory, view);
    }
  }
    return { renderBattle };
  };

  window.DDBattleRendererFactory = createBattleRenderer;
})();
