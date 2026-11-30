"""Renderer-neutral hubview view projections."""

from app.content.catalog import DRIFTER_SPECS, get_weapon_spec
from app.content.equipment_spec import get_equipment_template
from app.content.hub_economy import ALCHEMY_RECIPES, SUPPLY_ITEMS, get_supply_item
from app.content.vendor_catalog import VENDOR_MERCHANDISE
from app.content.weapon_progression_spec import DISMANTLE_SPECS, MATERIAL_SPECS, TIER_V_ATTEMPT_SPEC, component_required_clear_flag, get_improvement_recipe, get_material_spec, get_weapon_component_spec
from app.game.alchemy import AlchemyService, AlchemyStatus
from app.iteration import first_or_none
from app.presentation.overworld_models import HubAlchemyRecipeView, HubBuybackView, HubEconomyView, HubSupplyItemView, MerchantComponentRecipeView, MerchantDismantleView, MerchantMaterialView, MerchantSlotView, MerchantTargetView, MerchantTierVMaterialView, MerchantTierVView, MerchantView, OverworldScreen

from app.presentation.overworld_view_support import (
    _component_effect_summary,
    _display_item_name,
    _member_drifter_spec,
    _shared_item_display_name,
)


class HubViewBuilder:
    def _merchant_view(self, game_state, selected_target_id):
        party = game_state.party_state
        members = game_state.members_available_to_party
        target_specs = tuple(
            (
                member,
                _member_drifter_spec(member),
            )
            for member in members
        )
        target_ids = {spec.drifter_id for _member, spec in target_specs}
        if selected_target_id is None:
            selected_target_id = target_specs[0][1].drifter_id
        elif selected_target_id not in target_ids:
            raise ValueError("selected Drifter is not available in this phase")
        target_member = next(
            member
            for member, spec in target_specs
            if spec.drifter_id == selected_target_id
        )
        weapon_state = target_member.signature_weapon_state
        weapon_spec = get_weapon_spec(weapon_state.weapon_id)
        target_views = tuple(
            MerchantTargetView(
                drifter_id=spec.drifter_id,
                display_name=member.character.full_display_name,
                selected=spec.drifter_id == selected_target_id,
            )
            for member, spec in target_specs
        )

        slots = []
        for slot in weapon_spec.progression.slots:
            current = weapon_state.slot_progress[slot.slot_id]
            grade = min(4, current // 25 + 1)
            material_id = f"grade_{('i', 'ii', 'iii', 'iv')[grade - 1]}_{slot.material_family}"
            recipe = get_improvement_recipe(material_id)
            quantity = party.shared_items.get(material_id, 0)
            gate = current // 25 * 25
            tier_locked = bool(
                gate
                and (
                    not all(
                        value >= gate
                        for value in weapon_state.slot_progress.values()
                    )
                    or party.crafting_level < gate
                )
            )
            blocked_reason = (
                "maximum_progress"
                if current >= 100
                else (
                    "tier_locked"
                    if tier_locked
                    else "insufficient_materials"
                    if quantity < recipe.material_cost
                    else None
                )
            )
            slots.append(
                MerchantSlotView(
                    slot_id=slot.slot_id,
                    label=slot.label,
                    material_family=slot.material_family,
                    progress=current,
                    material_id=material_id,
                    material_name=get_material_spec(material_id).display_name,
                    material_cost=recipe.material_cost,
                    material_quantity=quantity,
                    can_improve=blocked_reason is None,
                    blocked_reason=blocked_reason,
                )
            )

        stock_by_id = dict(party.shared_items)
        material_ids = {
            spec.item_id for spec in MATERIAL_SPECS if spec.grade == 1
        }
        known_material_ids = {spec.item_id for spec in MATERIAL_SPECS}
        material_ids.update(
            item_id for item_id in stock_by_id if item_id in known_material_ids
        )
        materials = tuple(
            MerchantMaterialView(
                item_id=item_id,
                display_name=get_material_spec(item_id).display_name,
                quantity=stock_by_id.get(item_id, 0),
            )
            for item_id in sorted(material_ids)
        )
        dismantle_items = tuple(
            MerchantDismantleView(
                item_id=spec.item_id,
                display_name=_shared_item_display_name(spec.item_id),
                quantity=stock_by_id[spec.item_id],
                output_material_names=tuple(
                    get_material_spec(item_id).display_name
                    for item_id in spec.output_material_ids
                ),
                maximum_yield=spec.maximum_yield,
            )
            for spec in DISMANTLE_SPECS
            if stock_by_id.get(spec.item_id, 0) > 0
        )
        component_recipes = tuple(
            MerchantComponentRecipeView(
                component_id=component.component_id,
                display_name=component.display_name,
                slot_id=component.slot_id,
                slot_label=next(
                    slot.label
                    for slot in weapon_spec.progression.slots
                    if slot.slot_id == component.slot_id
                ),
                material_name=get_material_spec(component.recipe_material_id).display_name,
                material_cost=component.recipe_cost,
                material_quantity=stock_by_id.get(component.recipe_material_id, 0),
                crafting_award=component.crafting_award,
                can_craft=blocked_reason is None,
                effect_summary=_component_effect_summary(component),
                blocked_reason=blocked_reason,
            )
            for component in weapon_spec.progression.components
            if not component.is_starting
            and weapon_state.components[component.slot_id] != component.component_id
            for blocked_reason in (
                self._component_recipe_blocked_reason(
                    component,
                    party,
                    stock_by_id.get(component.recipe_material_id, 0),
                ),
            )
        )
        tier_v_materials = tuple(
            MerchantTierVMaterialView(
                item_id=material_id,
                display_name=get_material_spec(material_id).display_name,
                required=quantity,
                available=stock_by_id.get(material_id, 0),
            )
            for material_id, quantity in TIER_V_ATTEMPT_SPEC.material_costs
        )
        tier_v_completed = weapon_state.tier_v_success
        tier_v_locked = (
            any(value < 100 for value in weapon_state.slot_progress.values())
            or party.crafting_level < 100
        )
        tier_v_materials_missing = any(
            material.available < material.required
            for material in tier_v_materials
        )
        tier_v_blocked_reason = (
            None
            if tier_v_completed
            else "tier_locked"
            if tier_v_locked
            else "insufficient_materials"
            if tier_v_materials_missing
            else None
        )
        tier_v = MerchantTierVView(
            success_chance_percent=TIER_V_ATTEMPT_SPEC.success_chance_percent,
            materials=tier_v_materials,
            can_attempt=(
                not tier_v_completed and tier_v_blocked_reason is None
            ),
            completed=tier_v_completed,
            blocked_reason=tier_v_blocked_reason,
        )
        return MerchantView(
            crafting_level=party.crafting_level,
            crafting_experience=party.crafting_experience,
            targets=target_views,
            selected_target_id=selected_target_id,
            weapon_name=weapon_spec.name,
            slots=tuple(slots),
            materials=materials,
            dismantle_items=dismantle_items,
            component_recipes=component_recipes,
            tier_v=tier_v,
        )

    @staticmethod
    def _hub_economy_view(game_state, screen, *, selected_target_id=None):
        party = game_state.party_state
        screen = OverworldScreen(screen)
        vendor_id = {
            OverworldScreen.MERCHANT: "merchant",
            OverworldScreen.BLACKSMITH: "blacksmith",
            OverworldScreen.ALCHEMIST: "alchemist",
        }.get(screen)
        if screen is OverworldScreen.BLACKSMITH:
            available_members = game_state.members_available_to_party
            if selected_target_id is None:
                selected_target_id = _member_drifter_spec(
                    available_members[0]
                ).drifter_id
            target = game_state.member_for_drifter_id(selected_target_id)
            target_weapon = get_weapon_spec(target.signature_weapon_state.weapon_id)
        else:
            target = None
            target_weapon = None
        economy_state = party.hub_economy_state
        component_stacks = economy_state.snapshot()["component_stacks"]
        authored_ids = {item.item_id for item in SUPPLY_ITEMS}
        item_ids = [item.item_id for item in SUPPLY_ITEMS]
        if vendor_id is not None:
            item_ids.extend(
                item.item_id
                for item in VENDOR_MERCHANDISE
                if any(offer.vendor_id == vendor_id for offer in item.offers)
                and item.item_id not in authored_ids
            )
        item_ids.extend(sorted(
            (set(party.shared_items) | set(party.carried_items)
             | set(component_stacks))
            - set(item_ids)
        ))
        items = []
        for item_id in item_ids:
            spec = get_supply_item(item_id)
            merchandise = first_or_none(
                row for row in VENDOR_MERCHANDISE if row.item_id == item_id
            )
            offer = (
                None
                if merchandise is None or vendor_id is None
                else first_or_none(
                    row for row in merchandise.offers if row.vendor_id == vendor_id
                )
            )
            stored = (
                component_stacks.get(item_id, 0)
                if merchandise is not None and merchandise.category == "component"
                else party.shared_items.get(item_id, 0)
            )
            carried = party.carried_items.get(item_id, 0)
            if spec is None:
                display_name = _shared_item_display_name(item_id)
                description = (
                    "Blacksmith component"
                    if merchandise is not None and merchandise.category == "component"
                    else "Authored vendor merchandise"
                )
                base_price = (
                    merchandise.base_price if merchandise is not None else 0
                )
                carryable = False
            else:
                display_name = spec.display_name
                description = spec.description
                base_price = spec.base_price
                carryable = (
                    screen is OverworldScreen.HUB_INVENTORY and spec.carryable
                )
            if offer is not None:
                base_price = offer.unit_price
            shop_stocked = offer is not None
            stock_quantity = (
                economy_state.vendor_stock_quantity(vendor_id, item_id)
                if shop_stocked
                else 0
            )
            sellable = (
                merchandise is not None
                and merchandise.sale_vendor_id == vendor_id
                and merchandise.resale_price is not None
                and merchandise.category not in {"armor", "accessory"}
            )
            is_component = (
                merchandise is not None and merchandise.category == "component"
            )
            can_install_component = False
            if is_component and target_weapon is not None and stored:
                try:
                    component = get_weapon_component_spec(
                        target_weapon.progression,
                        item_id,
                    )
                except (TypeError, ValueError):
                    pass
                else:
                    can_install_component = (
                        target.signature_weapon_state.components[component.slot_id]
                        != component.component_id
                    )
            if vendor_id is not None and not (
                shop_stocked or sellable or stored or carried
            ):
                continue
            items.append(
                HubSupplyItemView(
                    item_id=item_id,
                    display_name=display_name,
                    description=description,
                    base_price=base_price,
                    stored_quantity=stored,
                    carried_quantity=carried,
                    shop_stocked=shop_stocked,
                    sellable=sellable,
                    carryable=carryable,
                    can_buy=(
                        shop_stocked
                        and min(
                            stock_quantity,
                            party.shared_gold // base_price
                            if base_price
                            else stock_quantity,
                        ) > 0
                    ),
                    can_sell=sellable and stored > 0,
                    can_load=carryable and stored > 0 and party.carried_item_units < 6,
                    can_unload=carryable and carried > 0,
                    vendor_id=vendor_id,
                    stock_quantity=stock_quantity,
                    resale_price=(
                        merchandise.resale_price
                        if sellable and merchandise is not None
                        else 0
                    ),
                    is_component=is_component,
                    can_install_component=can_install_component,
                    max_buy_quantity=(
                        min(
                            stock_quantity,
                            party.shared_gold // base_price
                            if base_price
                            else stock_quantity,
                        )
                        if shop_stocked
                        else 0
                    ),
                    max_sell_quantity=stored if sellable else 0,
                )
            )

        names = {item.item_id: item.display_name for item in SUPPLY_ITEMS}
        recipes = []
        recipe_specs = (
            ALCHEMY_RECIPES if screen is OverworldScreen.ALCHEMIST else ()
        )
        for recipe in recipe_specs:
            preview = AlchemyService.preview_recipe(
                game_state,
                recipe_id=recipe.recipe_id,
                expected_transaction_sequence=economy_state.transaction_sequence,
            )
            recipes.append(
                HubAlchemyRecipeView(
                    recipe_id=recipe.recipe_id,
                    display_name=recipe.display_name,
                    ingredient_summary=tuple(
                        f"{_display_item_name(item_id, names)} x{quantity}"
                        for item_id, quantity in recipe.ingredient_costs
                    ),
                    output_summary=tuple(
                        f"{_display_item_name(item_id, names)} x{quantity}"
                        for item_id, quantity in preview.outputs
                    ),
                    can_craft=preview.status is AlchemyStatus.READY,
                    experience_award=preview.experience_award,
                    requires_confirmation=preview.requires_confirmation,
                )
            )
        buybacks = []
        visit_id = economy_state.current_hub_visit_id
        if vendor_id is not None and visit_id is not None:
            for record in party.hub_economy["buyback_records"]:
                if (
                    record["vendor_id"] != vendor_id
                    or record["visit_id"] != visit_id
                ):
                    continue
                unique_equipment = "equipment_snapshot" in record
                supply = get_supply_item(record["item_id"])
                display_name = (
                    get_equipment_template(record["item_id"]).name
                    if unique_equipment
                    else supply.display_name
                    if supply is not None
                    else _shared_item_display_name(record["item_id"])
                )
                buybacks.append(
                    HubBuybackView(
                        sale_id=record["sale_id"],
                        item_id=record["item_id"],
                        display_name=display_name,
                        remaining_quantity=(
                            1
                            if unique_equipment
                            else record["remaining_quantity"]
                        ),
                        unit_price=record["original_unit_payout"],
                        is_unique_equipment=unique_equipment,
                        can_recover=(
                            party.shared_gold >= record["original_unit_payout"]
                        ),
                    )
                )
        return HubEconomyView(
            shared_gold=party.shared_gold,
            carried_units=party.carried_item_units,
            carried_capacity=6,
            items=tuple(items),
            recipes=tuple(recipes),
            buybacks=tuple(buybacks),
            alchemy_level=economy_state.alchemy_level,
            alchemy_experience=economy_state.alchemy_experience,
        )

    @staticmethod
    def _component_recipe_blocked_reason(component, party, material_quantity):
        required_clear_flag = component_required_clear_flag(component)
        if (
            required_clear_flag is not None
            and not getattr(party, required_clear_flag)
        ):
            return f"requires_{required_clear_flag}"
        if material_quantity < component.recipe_cost:
            return "insufficient_materials"
        return None
