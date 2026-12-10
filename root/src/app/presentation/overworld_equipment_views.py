"""Renderer-neutral equipmentview view projections."""

from app.content.armor_spec import get_armor_modifier, get_armor_rarity
from app.content.equipment_spec import get_equipment_template
from app.game.alchemist import AlchemistService
from app.game.armor_progression import ArmorProgressionService
from app.game.equipment import can_manage_equipment_target, equipment_target_members
from app.iteration import first_or_none
from app.presentation.overworld_models import AccessorySlotView, EquipmentActionView, EquipmentInstanceView, EquipmentModifierView, EquipmentView, MerchantTargetView, OverworldScreen

from app.presentation.overworld_view_support import (
    _equipment_action,
    _member_drifter_spec,
)


class EquipmentViewBuilder:
    @staticmethod
    def _equipment_view(
        game_state,
        selected_target_id,
        selected_instance_id=None,
        *,
        action_scope=OverworldScreen.EQUIPMENT,
    ):
        action_scope = OverworldScreen(action_scope)
        member_specs = tuple(
            (member, _member_drifter_spec(member))
            for member in equipment_target_members(game_state)
        )
        target_ids = {spec.drifter_id for _member, spec in member_specs}
        if selected_target_id not in target_ids:
            selected_target_id = member_specs[0][1].drifter_id
        member = next(
            member
            for member, spec in member_specs
            if spec.drifter_id == selected_target_id
        )
        targets = tuple(
            MerchantTargetView(
                drifter_id=spec.drifter_id,
                display_name=member.character.full_display_name,
                selected=spec.drifter_id == selected_target_id,
            )
            for member, spec in member_specs
        )
        target_can_manage = can_manage_equipment_target(
            game_state,
            selected_target_id,
        )
        owner_by_instance = {}
        for owner in game_state.recruited_members:
            owner_id = _member_drifter_spec(owner).drifter_id
            for slot_id, instance_id in owner.equipped_equipment_ids.items():
                if instance_id is not None:
                    owner_by_instance[instance_id] = (
                        owner_id,
                        owner.character.full_display_name,
                    )
        instances = tuple(
            EquipmentInstanceView(
                instance_id=instance.instance_id,
                display_name=get_equipment_template(instance.definition_id).name,
                slot_id=instance.slot_id,
                category=instance.category,
                rarity=(
                    get_armor_rarity(instance.rarity).rarity_id
                    if instance.rarity is not None
                    else None
                ),
                upgrade_rank=instance.upgrade_rank,
                secured=instance.secured,
                stat_summary=tuple(
                    f"{name.replace('_', ' ').title()} {value:+d}"
                    for name, value in sorted(instance.stat_bonuses.items())
                ),
                modifier_summary=tuple(
                    f"Grade {grade}: {get_armor_modifier(modifier_id).name}"
                    for grade, modifier_id in instance.modifier_slots.items()
                ),
                equipped_by_drifter_id=owner_by_instance.get(
                    instance.instance_id, (None, None)
                )[0],
                equipped_by_name=owner_by_instance.get(
                    instance.instance_id, (None, None)
                )[1],
            )
            for instance in game_state.party_state.equipment_instances
        )
        if selected_instance_id is None and instances:
            selected_instance_id = instances[0].instance_id
        if selected_instance_id is not None and not any(
            item.instance_id == selected_instance_id for item in instances
        ):
            selected_instance_id = None
        selected_item = first_or_none(
            (item for item in instances if item.instance_id == selected_instance_id),
        )
        equipped = member.equipped_equipment_ids
        instance_by_id = {
            item.instance_id: item for item in game_state.party_state.equipment_instances
        }
        pendant = instance_by_id.get(equipped.get("pendant"))
        ring = instance_by_id.get(equipped.get("ring"))
        equipped_bonuses = {}
        for instance_id in equipped.values():
            if instance_id is None:
                continue
            for stat, bonus in instance_by_id[instance_id].stat_bonuses.items():
                equipped_bonuses[stat] = equipped_bonuses.get(stat, 0) + bonus
        benefits = (
            selected_item.stat_summary
            if selected_item is not None and selected_item.equipped_by_drifter_id == selected_target_id
            else tuple(
                f"{name.replace('_', ' ').title()} {value:+d}"
                for name, value in sorted(equipped_bonuses.items())
            ) or ("None",)
        )
        actions = ()
        if selected_item is not None:
            item = game_state.party_state.equipment_instance(
                selected_item.instance_id
            )
            already_equipped = (
                equipped.get(selected_item.slot_id) == selected_item.instance_id
            )
            action_rows = []
            if action_scope is OverworldScreen.EQUIPMENT:
                action_rows.append(
                    EquipmentActionView(
                        operation="equip",
                        label="Equip",
                        enabled=not already_equipped and target_can_manage,
                        disabled_reason=(
                            "already_equipped"
                            if already_equipped
                            else (
                                None
                                if target_can_manage
                                else "save_checkpoint_required"
                            )
                        ),
                        summary=f"Equip on {member.character.full_display_name}",
                    )
                )
            if item.category == "armor":
                if action_scope is OverworldScreen.BLACKSMITH:
                    action_rows.extend((
                        _equipment_action(
                            "upgrade",
                            "Upgrade",
                            ArmorProgressionService.preview_stat_upgrade(
                                game_state,
                                instance_id=item.instance_id,
                            ),
                        ),
                        _equipment_action(
                            "advance_rarity",
                            "Advance Rarity",
                            ArmorProgressionService.preview_rarity_advance(
                                game_state,
                                instance_id=item.instance_id,
                            ),
                        ),
                        _equipment_action(
                            "sell",
                            "Sell",
                            AlchemistService.preview_sale(
                                game_state,
                                instance_id=item.instance_id,
                            ),
                        ),
                        _equipment_action(
                            "dismantle",
                            "Dismantle",
                            AlchemistService.preview_dismantle(
                                game_state,
                                instance_id=item.instance_id,
                            ),
                        ),
                    ))
                elif action_scope is OverworldScreen.ENCHANTER:
                    action_rows.append(
                        _equipment_action(
                            "extract",
                            "Extract Modifiers",
                            AlchemistService.preview_extraction(
                                game_state,
                                instance_id=item.instance_id,
                            ),
                        )
                    )
                    action_rows.extend(
                        _equipment_action(
                            "affix",
                            f"Affix {get_armor_modifier(modifier.definition_id).name}",
                            AlchemistService.preview_affix(
                                game_state,
                                instance_id=item.instance_id,
                                modifier_instance_id=modifier.instance_id,
                            ),
                            modifier_instance_id=modifier.instance_id,
                        )
                        for modifier in game_state.party_state.modifier_instances
                    )
                    action_rows.extend(
                        _equipment_action(
                            "apply_learned_affix",
                            f"Apply Learned {get_armor_modifier(modifier_id).name}",
                            AlchemistService.preview_learned_affix(
                                game_state,
                                instance_id=item.instance_id,
                                modifier_id=modifier_id,
                            ),
                            affix_id=modifier_id,
                        )
                        for modifier_id in game_state.party_state.hub_economy_state.known_affix_ids
                    )
            actions = tuple(action_rows)
        return EquipmentView(
            pendant=AccessorySlotView(
                "Pendant",
                get_equipment_template(pendant.definition_id).name if pendant else "Empty",
            ),
            ring=AccessorySlotView(
                "Ring",
                get_equipment_template(ring.definition_id).name if ring else "Empty",
            ),
            benefits=benefits,
            targets=targets,
            selected_target_id=selected_target_id,
            instances=instances,
            selected_instance_id=selected_instance_id,
            modifiers=tuple(
                EquipmentModifierView(
                    instance_id=modifier.instance_id,
                    display_name=get_armor_modifier(
                        modifier.definition_id
                    ).name,
                    grade=get_armor_modifier(
                        modifier.definition_id
                    ).grade,
                    secured=modifier.secured,
                )
                for modifier in game_state.party_state.modifier_instances
            ),
            actions=actions,
            enchanting_level=game_state.party_state.hub_economy_state.enchanting_level,
            enchanting_experience=game_state.party_state.hub_economy_state.enchanting_experience,
            known_affixes=tuple(
                f"{get_armor_modifier(modifier_id).name} | Grade {get_armor_modifier(modifier_id).grade}"
                for modifier_id in game_state.party_state.hub_economy_state.known_affix_ids
            ),
        )
