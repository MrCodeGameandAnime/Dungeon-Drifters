(function () {
  const createHubRenderer = (context, shared) => {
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
  function renderMerchant(view) {
    const merchant = view.merchant;
    if (!merchant) return;
    setText("merchant-title", "Blacksmith");
    setText(
      "merchant-crafting",
      `Crafting Level ${merchant.crafting_level} | ${merchant.crafting_experience} XP`,
    );
    setText("merchant-weapon-name", merchant.weapon_name);

    const targets = $("merchant-targets");
    clear(targets);
    for (const target of merchant.targets || []) {
      const button = makeButton(
        target.display_name,
        { kind: "merchant_target", drifter_id: target.drifter_id },
        true,
        null,
        target.selected ? "merchant-target selected" : "merchant-target",
      );
      button.setAttribute("aria-pressed", String(target.selected));
      targets.append(button);
    }

    const slots = $("merchant-slots");
    clear(slots);
    for (const [index, slot] of (merchant.slots || []).entries()) {
      const row = document.createElement("div");
      row.className = "merchant-row";
      const description = document.createElement("div");
      description.className = "merchant-row-description";
      const title = document.createElement("strong");
      title.textContent = `${index + 1}. ${slot.label} ${slot.progress}/100`;
      const requirement = document.createElement("span");
      requirement.textContent = `${slot.material_name} x${slot.material_cost} | Have ${slot.material_quantity}`;
      description.append(title, requirement);
      row.append(description, makeButton(
        "Improve",
        {
          kind: "merchant_improve",
          target_drifter_id: merchant.selected_target_id,
          slot_id: slot.slot_id,
          expected_transaction_sequence: view.hub_transaction_sequence,
        },
        slot.can_improve,
        slot.blocked_reason,
        "merchant-action",
      ));
      slots.append(row);
    }

    const materials = $("merchant-materials");
    clear(materials);
    for (const material of merchant.materials || []) {
      const line = document.createElement("div");
      line.className = "merchant-material";
      line.textContent = `${material.display_name}: ${material.quantity}`;
      materials.append(line);
    }

    const dismantle = $("merchant-dismantle");
    clear(dismantle);
    const items = merchant.dismantle_items || [];
    if (!items.length) {
      const empty = document.createElement("p");
      empty.className = "merchant-empty";
      empty.textContent = "No dismantlable items.";
      dismantle.append(empty);
    }
    for (const item of items) {
      const row = document.createElement("div");
      row.className = "merchant-row";
      const description = document.createElement("span");
      description.textContent = `${item.display_name} x${item.quantity}`;
      row.append(description, makeButton(
        "Dismantle",
        {
          kind: "merchant_dismantle",
          target_drifter_id: merchant.selected_target_id,
          item_id: item.item_id,
          expected_transaction_sequence: view.hub_transaction_sequence,
        },
        true,
        null,
        "merchant-action",
      ));
      dismantle.append(row);
    }

    const componentRecipes = $("merchant-component-recipes");
    clear(componentRecipes);
    for (const recipe of merchant.component_recipes || []) {
      const row = document.createElement("div");
      row.className = "merchant-row";
      const description = document.createElement("div");
      description.className = "merchant-row-description";
      const title = document.createElement("strong");
      title.textContent = `${recipe.display_name} | ${recipe.slot_label}`;
      const requirement = document.createElement("span");
      requirement.textContent = `${recipe.material_name} x${recipe.material_cost} | Crafting +${recipe.crafting_award}`;
      description.append(title, requirement);
      if (recipe.effect_summary && recipe.effect_summary.length) {
        const effect = document.createElement("span");
        effect.className = "weapon-effect-summary";
        effect.textContent = `Effect: ${recipe.effect_summary.join("; ")}`;
        description.append(effect);
      }
      row.append(description, makeButton(
        "Craft & Install",
        {
          kind: "merchant_craft_component",
          target_drifter_id: merchant.selected_target_id,
          component_id: recipe.component_id,
          expected_transaction_sequence: view.hub_transaction_sequence,
        },
        recipe.can_craft,
        recipe.blocked_reason,
        "merchant-action",
      ));
      componentRecipes.append(row);
    }
    if (!(merchant.component_recipes || []).length) {
      const empty = document.createElement("p");
      empty.className = "merchant-empty";
      empty.textContent = "No component recipes for this weapon.";
      componentRecipes.append(empty);
    }
    const tierV = merchant.tier_v;
    const tierVPanel = $("merchant-tier-v");
    clear(tierVPanel);
    const tierVStatus = document.createElement("p");
    tierVStatus.className = "merchant-empty";
    tierVStatus.textContent = tierV.completed
      ? "Tier V complete."
      : tierV.can_attempt
        ? `Attempt chance: ${tierV.success_chance_percent}%.`
        : `Unavailable: ${String(tierV.blocked_reason).replace(/_/g, " ")}.`;
    tierVPanel.append(tierVStatus);
    for (const material of tierV.materials || []) {
      const line = document.createElement("p");
      line.className = "merchant-material";
      line.textContent = `${material.display_name}: ${material.available}/${material.required}`;
      tierVPanel.append(line);
    }
    tierVPanel.append(makeButton(
      "Attempt Tier V",
      {
        kind: "merchant_tier_v",
        target_drifter_id: merchant.selected_target_id,
        expected_transaction_sequence: view.hub_transaction_sequence,
      },
      tierV.can_attempt,
      tierV.blocked_reason || (tierV.completed ? "already_complete" : null),
      "merchant-action",
    ));
    renderDetailOptions("merchant-options", view.options);
  }

  function renderVendorDirectory(view) {
    renderDetailOptions("vendors-options", view.options);
  }

  function renderHubEconomy(view) {
    const economy = view.hub_economy;
    const title = {
      merchant: "Merchant",
      blacksmith: "Blacksmith",
      hub_inventory: "Hub Inventory",
      alchemist: "Alchemist",
      alchemy_confirmation: "Confirm Alchemy Craft",
    }[view.screen] || "Hub Services";
    setText("hub-economy-title", title);
    const summary = $("merchant-storage-summary");
    const supplies = $("merchant-supplies");
    const recipes = $("merchant-alchemy-recipes");
    const alchemySection = $("hub-alchemy-section");
    const buybackSection = $("hub-buyback-section");
    const buybackList = $("hub-buyback-list");
    const alchemist = view.screen === "alchemist";
    supplies.hidden = false;
    alchemySection.hidden = !alchemist;
    $("alchemy-progress").textContent = alchemist
      ? `Alchemy Level ${economy?.alchemy_level ?? 1} | ${economy?.alchemy_experience ?? 0} XP`
      : "";
    clear(supplies);
    clear(recipes);
    clear(buybackList);
    if (!economy) {
      summary.textContent = "";
      buybackSection.hidden = true;
      renderDetailOptions("hub-economy-options", view.options);
      return;
    }
    summary.textContent = `Shared gold: ${economy.shared_gold} | Carried supplies: ${economy.carried_units}/${economy.carried_capacity}`;
    for (const item of economy.items || []) {
      const row = document.createElement("div");
      row.className = "merchant-row hub-supply-row";
      const description = document.createElement("div");
      description.className = "merchant-row-description";
      const title = document.createElement("strong");
      title.textContent = item.display_name;
      const quantity = document.createElement("span");
      quantity.textContent = `Stored ${item.stored_quantity} | Carried ${item.carried_quantity}${item.shop_stocked ? ` | Stock ${item.stock_quantity} | ${item.base_price} gold` : ""}`;
      const detail = document.createElement("span");
      detail.textContent = item.description;
      description.append(title, quantity, detail);
      const actions = document.createElement("div");
      actions.className = "merchant-row-actions";
      if (item.shop_stocked) {
        const quantityInput = makeQuantityInput(
          item.max_buy_quantity,
          `${item.display_name} purchase`,
        );
        actions.append(quantityInput, makeQuantityButton(
          "Buy",
          {
            kind: "hub_supply",
            operation: "buy",
            item_id: item.item_id,
            expected_transaction_sequence: view.hub_transaction_sequence,
          },
          quantityInput,
          item.can_buy,
          item.can_buy ? null : "insufficient_gold",
        ));
      }
      if (item.sellable) {
        const quantityInput = makeQuantityInput(
          item.max_sell_quantity,
          `${item.display_name} sale`,
        );
        actions.append(quantityInput, makeQuantityButton(
          `Sell ${item.resale_price}g`,
          {
            kind: "hub_supply",
            operation: "sell",
            item_id: item.item_id,
            expected_transaction_sequence: view.hub_transaction_sequence,
          },
          quantityInput,
          item.can_sell,
          item.can_sell ? null : "not_in_storage",
        ));
      }
      if (item.is_component && item.stored_quantity > 0) {
        actions.append(makeButton(
          "Install",
          {
            kind: "blacksmith_install_component",
            target_drifter_id: view.merchant?.selected_target_id,
            component_id: item.item_id,
            expected_transaction_sequence: view.hub_transaction_sequence,
          },
          item.can_install_component,
          item.can_install_component ? null : "incompatible_or_already_installed",
          "merchant-action",
        ));
      }
      if (item.carryable) {
        const loadInput = makeQuantityInput(
          Math.min(item.stored_quantity, economy.carried_capacity - economy.carried_units),
          `${item.display_name} load`,
        );
        actions.append(loadInput, makeQuantityButton(
          "Load",
          {
            kind: "hub_supply",
            operation: "load",
            item_id: item.item_id,
            expected_transaction_sequence: view.hub_transaction_sequence,
          },
          loadInput,
          item.can_load,
          item.can_load ? null : (item.stored_quantity ? "pack_full" : "not_in_storage"),
        ));
        const unloadInput = makeQuantityInput(
          item.carried_quantity,
          `${item.display_name} unload`,
        );
        actions.append(unloadInput, makeQuantityButton(
          "Unload",
          {
            kind: "hub_supply",
            operation: "unload",
            item_id: item.item_id,
            expected_transaction_sequence: view.hub_transaction_sequence,
          },
          unloadInput,
          item.can_unload,
          item.can_unload ? null : "not_in_pack",
        ));
      }
      row.append(description, actions);
      supplies.append(row);
    }
    if (!alchemist && !(economy.items || []).length) {
      const empty = document.createElement("p");
      empty.className = "merchant-empty";
      empty.textContent = "No eligible goods are available.";
      supplies.append(empty);
    }
    for (const recipe of economy.recipes || []) {
      const row = document.createElement("div");
      row.className = "merchant-row";
      const description = document.createElement("div");
      description.className = "merchant-row-description";
      const title = document.createElement("strong");
      title.textContent = recipe.display_name;
      const ingredients = document.createElement("span");
      ingredients.textContent = `${recipe.ingredient_summary.join(" + ")} -> ${recipe.output_summary.join(" + ")}`;
      const details = document.createElement("span");
      details.textContent = `${recipe.experience_award} Alchemy XP${recipe.requires_confirmation ? " | Confirmation required" : ""}`;
      description.append(title, ingredients, details);
      row.append(description, makeButton(
        "Craft",
        {
          kind: "alchemy_recipe",
          recipe_id: recipe.recipe_id,
          expected_transaction_sequence: view.hub_transaction_sequence,
        },
        recipe.can_craft,
        recipe.can_craft ? null : "missing_ingredients",
        "merchant-action",
      ));
      recipes.append(row);
    }
    const buybacks = economy.buybacks || [];
    buybackSection.hidden = buybacks.length === 0;
    for (const offer of buybacks) {
      const row = document.createElement("div");
      row.className = "merchant-row";
      const description = document.createElement("div");
      description.className = "merchant-row-description";
      const title = document.createElement("strong");
      title.textContent = offer.display_name;
      const details = document.createElement("span");
      details.textContent = offer.is_unique_equipment
        ? `Unique item | Buy back for ${offer.unit_price} gold`
        : `${offer.remaining_quantity} available | ${offer.unit_price} gold each`;
      description.append(title, details);
      const actions = document.createElement("div");
      actions.className = "merchant-row-actions";
      const quantityInput = makeQuantityInput(
        offer.remaining_quantity,
        `${offer.display_name} buyback`,
      );
      if (offer.is_unique_equipment) {
        quantityInput.hidden = true;
      } else {
        actions.append(quantityInput);
      }
      actions.append(makeQuantityButton(
        "Buy Back",
        {
          kind: "hub_buyback",
          sale_id: offer.sale_id,
          expected_transaction_sequence: view.hub_transaction_sequence,
        },
        quantityInput,
        offer.can_recover,
        offer.can_recover ? null : "insufficient_gold",
      ));
      row.append(description, actions);
      buybackList.append(row);
    }
    renderDetailOptions("hub-economy-options", view.options);
  }

    return { renderMerchant, renderVendorDirectory, renderHubEconomy };
  };

  window.DDHubRendererFactory = createHubRenderer;
})();
