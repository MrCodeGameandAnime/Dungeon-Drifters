"""Shared pure formatting helpers for overworld view builders."""

from app.content.catalog import DRIFTER_SPECS, get_drifter_spec_by_choice, get_weapon_spec
from app.content.armor_spec import get_armor_modifier
from app.content.weapon_progression_spec import get_material_spec
from app.content.hub_economy import get_supply_item
from app.items.weapon import Weapon
from app.presentation.overworld_models import EquipmentActionView


STAT_ORDER = (
    ("strength", "Strength"),
    ("constitution", "Constitution"),
    ("intelligence", "Intelligence"),
    ("spirit", "Spirit"),
    ("dexterity", "Dexterity"),
    ("intuition", "Intuition"),
)


def _display_item_name(item_id, authored_names):
    display_name = authored_names.get(item_id)
    if display_name is not None:
        return display_name
    return " ".join(
        part[:1].upper() + part[1:]
        for part in item_id.replace("_", " ").split()
    )


def _equipment_action(
    operation,
    label,
    preview,
    *,
    modifier_instance_id=None,
    affix_id=None,
):
    details = []
    if preview.gold_cost:
        details.append(f"Cost: {preview.gold_cost} gold")
    gold_award = getattr(preview, "gold_award", 0)
    if gold_award:
        details.append(f"Gain: {gold_award} gold")
    material_costs = getattr(preview, "material_costs", ())
    if not material_costs and getattr(preview, "material_id", None) is not None:
        material_costs = ((preview.material_id, preview.material_quantity),)
    if material_costs:
        details.append(
            "Materials: "
            + ", ".join(
                f"{quantity} {get_material_spec(item_id).display_name}"
                if _is_weapon_material(item_id)
                else f"{quantity} {get_supply_item(item_id).display_name}"
                if get_supply_item(item_id) is not None
                else f"{quantity} {item_id.replace('_', ' ')}"
                for item_id, quantity in material_costs
            )
        )
    material_yields = getattr(preview, "material_yields", ())
    if material_yields:
        details.append(
            "Salvage: "
            + ", ".join(
                f"{quantity} {get_material_spec(item_id).display_name}"
                for item_id, quantity in material_yields
            )
        )
    if preview.action == "stat_upgrade" and preview.projected_stat_bonuses:
        details.append(
            "Next stats: "
            + ", ".join(
                f"{name.title()} {value:+d}"
                for name, value in preview.projected_stat_bonuses
            )
        )
    next_rarity = getattr(preview, "next_rarity", None)
    current_rarity = getattr(preview, "current_rarity", None)
    if next_rarity is not None and next_rarity != current_rarity:
        details.append(f"Rarity: {current_rarity} -> {next_rarity}")
    incoming_modifier = getattr(preview, "incoming_modifier", None)
    if incoming_modifier is not None:
        name = get_armor_modifier(incoming_modifier).name
        details.append(f"Incoming modifier consumed: {name}")
    destroyed_modifiers = getattr(preview, "destroyed_modifiers", ())
    if destroyed_modifiers and preview.action != "sell":
        names = ", ".join(
            get_armor_modifier(modifier_id).name
            for modifier_id in destroyed_modifiers
        )
        details.append(f"Permanently destroyed modifiers: {names}")
    extracted_modifiers = getattr(preview, "extracted_modifiers", ())
    if extracted_modifiers:
        names = ", ".join(
            get_armor_modifier(modifier_id).name
            for modifier_id in extracted_modifiers
        )
        details.append(f"Modifiers recovered: {names}")
    if getattr(preview, "destroys_equipment", False):
        details.append("Donor armor will be destroyed.")
    if preview.action == "sell":
        details.append(
            "Only authored gold is awarded. Exact armor and modifiers remain "
            "available for buyback during this Hub visit; anything not recovered "
            "is discarded when the visit ends."
        )
    elif preview.action == "dismantle":
        details.append(
            "Only authored salvage is awarded; installed modifiers are not returned."
        )
    elif preview.action == "extract":
        details.append("Modifiers are recovered by sacrificing the donor armor.")
    elif preview.action == "affix":
        details.append("The incoming modifier and listed costs will be consumed.")
        if getattr(preview, "displaced_modifiers", ()):
            details.append("The displaced modifier will be permanently destroyed.")
    return EquipmentActionView(
        operation=operation,
        label=label,
        enabled=preview.can_apply,
        disabled_reason=None if preview.can_apply else preview.status.value,
        summary="; ".join(details) or preview.status.value.replace("_", " "),
        modifier_instance_id=modifier_instance_id,
        affix_id=affix_id,
    )


def _is_weapon_material(item_id):
    try:
        get_material_spec(item_id)
    except ValueError:
        return False
    return True


def _adjacent_run_counts(values):
    groups = []
    for value in values:
        if groups and groups[-1][0] == value:
            previous_value, count = groups[-1]
            groups[-1] = (previous_value, count + 1)
        else:
            groups.append((value, 1))
    return tuple(groups)


def _member_drifter_spec(member):
    profile = member.character.profile
    if profile is not None:
        return get_drifter_spec_by_choice(profile.choice)
    weapon = member.get_equipped("weapon")
    weapon_id = weapon.item_id if isinstance(weapon, Weapon) else None
    return next(
        spec
        for spec in DRIFTER_SPECS
        if spec.starting_weapon_id == weapon_id
    )


def _component_effect_summary(component):
    effects = []
    for modifier in component.move_modifiers:
        changes = []
        if modifier.power_delta:
            changes.append(f"Power {modifier.power_delta:+d}")
        if modifier.accuracy_delta:
            changes.append(f"Accuracy {modifier.accuracy_delta:+d}")
        if modifier.resource_cost_delta:
            changes.append(f"Resource cost {modifier.resource_cost_delta:+d}")
        if modifier.damage_type is not None:
            changes.append(f"Damage type {modifier.damage_type.title()}")
        effects.append(f"{modifier.move_name}: {', '.join(changes)}")
    if component.physical_identity is not None:
        effects.append(
            f"{component.physical_identity} identity +{component.physical_points}"
        )
    if component.mystical_identity is not None:
        effects.append(
            f"{component.mystical_identity} identity +{component.mystical_points}"
        )
    return tuple(effects)


def _shared_item_display_name(item_id):
    try:
        return get_material_spec(item_id).display_name
    except ValueError:
        pass
    for drifter in DRIFTER_SPECS:
        progression = get_weapon_spec(drifter.starting_weapon_id).progression
        for component in progression.components:
            if component.component_id == item_id:
                return component.display_name
    return " ".join(
        part[:1].upper() + part[1:]
        for part in item_id.split("_")
    )
