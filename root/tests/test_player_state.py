import pytest

from app.content.catalog import create_drifter, get_weapon_spec
from app.content.catalog import create_weapon
from app.combat.passive_effect import PassiveCombatEffect, PassiveEffectKind
from app.items.weapon import Weapon
from app.combat.move import DamageType
from app.player.inventory import Inventory
from app.player.player_state import PlayerState


DRIFTER_IDS = ("branoc", "azhvielle", "zhaivra", "joruun")


def test_player_state_wraps_all_playable_classes():
    for drifter_id in DRIFTER_IDS:
        character = create_drifter(drifter_id)
        player_state = PlayerState(character)

        assert player_state.character is character


def test_character_and_inventory_are_read_only_properties():
    character = create_drifter("branoc")
    player_state = PlayerState(character)

    assert player_state.character is character
    assert isinstance(player_state.inventory, Inventory)
    with pytest.raises(AttributeError):
        setattr(player_state, "character", create_drifter("azhvielle"))
    with pytest.raises(AttributeError):
        setattr(player_state, "inventory", Inventory())


def test_default_and_explicit_gold_values():
    assert PlayerState(create_drifter("branoc")).gold == 0
    assert PlayerState(create_drifter("branoc"), gold=25).gold == 25


def test_default_inventory_is_empty():
    player_state = PlayerState(create_drifter("branoc"))

    assert player_state.inventory.items == ()


def test_equipment_slots_exist_and_start_empty():
    player_state = PlayerState(create_drifter("branoc"))

    assert tuple(player_state.equipment.keys()) == PlayerState.EQUIPMENT_SLOTS
    assert player_state.get_equipped("weapon").item_id == "sunder_spire"
    assert all(
        item is None
        for slot, item in player_state.equipment.items()
        if slot != "weapon"
    )


def test_armor_and_accessory_references_are_separate_from_legacy_equipment():
    player_state = PlayerState(create_drifter("branoc"))

    expected = {
        "helm": None,
        "chest": None,
        "gloves": None,
        "boots": None,
        "ring": None,
        "pendant": None,
    }
    assert getattr(player_state, "equipped_equipment_ids", None) == expected
    assert player_state.snapshot()["equipment_refs"] == expected
    assert player_state.get_equipped("weapon").item_id == "sunder_spire"


def test_foreign_equipped_weapon_keeps_moves_unmodified_by_signature_components():
    player_state = PlayerState(create_drifter("branoc"))
    baseline_moves = player_state.character.combat_moves
    foreign_weapon = create_weapon("sky_needle")
    player_state.inventory.add_item(foreign_weapon)
    player_state.equip("weapon", foreign_weapon)

    assert player_state.combat_moves == baseline_moves


def test_player_states_do_not_share_inventory_or_equipment():
    first_player = PlayerState(create_drifter("branoc"))
    second_player = PlayerState(create_drifter("branoc"))
    item = object()

    first_player.inventory.add_item(item)
    first_equipment = first_player.equipment
    first_equipment["weapon"] = item

    assert first_player.inventory is not second_player.inventory
    assert first_player.inventory.items == (item,)
    assert second_player.inventory.items == ()
    assert first_player.equipment["weapon"].item_id == "sunder_spire"
    assert second_player.equipment["weapon"].item_id == "sunder_spire"
    assert first_player.equipment["weapon"] is not second_player.equipment["weapon"]


def test_signature_weapon_progress_is_initialized_and_owned_per_drifter():
    first = PlayerState(create_drifter("branoc"))
    second = PlayerState(create_drifter("branoc"))

    assert first.signature_weapon_state.weapon_id == "sunder_spire"
    assert first.signature_weapon_state.slot_progress == {
        "blade_guard": 0,
        "grip_binding": 0,
        "hilt_handle": 0,
        "crest_core": 0,
    }
    assert first.signature_weapon_state.components == {
        "blade_guard": "sunder_spire_blade",
        "grip_binding": "sunder_spire_grip",
        "hilt_handle": "sunder_spire_hilt",
        "crest_core": "sunder_spire_crest",
    }
    assert first.signature_weapon_state.tier_v_success is False
    first.signature_weapon_state.set_slot_progress("blade_guard", 12)
    assert second.signature_weapon_state.slot_progress["blade_guard"] == 0


def test_signature_weapon_progress_is_included_in_player_snapshot():
    player = PlayerState(create_drifter("joruun"))
    player.signature_weapon_state.set_slot_progress("shaft", 25)

    assert player.snapshot()["signature_weapon"] == {
        "weapon_id": "sky_needle",
        "slot_progress": {
            "striking_head": 0,
            "binding_grip": 0,
            "shaft": 25,
            "focus_collar": 0,
        },
        "learned_technique_ids": [],
        "components": {
            "striking_head": "sky_needle_head",
            "binding_grip": "sky_needle_binding",
            "shaft": "sky_needle_shaft",
            "focus_collar": "sky_needle_focus",
        },
        "tier_v_success": False,
    }


def test_signature_weapon_tier_five_success_is_source_state():
    player = PlayerState(create_drifter("branoc"))
    player.signature_weapon_state.mark_tier_v_success()

    assert player.signature_weapon_state.tier_v_success is True
    assert player.snapshot()["signature_weapon"]["tier_v_success"] is True


def test_signature_weapon_snapshot_rejects_non_boolean_tier_five_state():
    player = PlayerState(create_drifter("branoc"))
    snapshot = player.snapshot()["signature_weapon"]
    snapshot["tier_v_success"] = 1

    with pytest.raises(ValueError, match="tier_v_success"):
        type(player.signature_weapon_state).from_snapshot(
            snapshot,
            get_weapon_spec("sunder_spire").progression,
        )


def test_invalid_character_raises_type_error():
    with pytest.raises(TypeError):
        PlayerState(object())
    with pytest.raises(TypeError):
        PlayerState(None)


def test_character_state_delegation_returns_authoritative_objects():
    character = create_drifter("joruun")
    player_state = PlayerState(character)

    assert player_state.health is character.health
    assert player_state.mana_resource is character.mana_resource
    assert player_state.level_state is character.level_state
    assert player_state.exp_state is character.exp_state
    assert player_state.stats is character.stats
    assert player_state.combat_moves is character.combat_moves
    assert player_state.class_mechanic is character.class_mechanic


def test_super_resource_is_owned_by_player_state_not_character():
    character = create_drifter("joruun")
    player_state = PlayerState(character)

    assert player_state.super_resource.current == 0
    assert player_state.super_resource.maximum == 100
    assert not hasattr(character, "super_resource")


def test_player_state_can_defend_with_effective_stat_scaled_reductions():
    player_state = PlayerState(create_drifter("branoc"))

    assert player_state.can_defend is True
    assert player_state.defend_reduction_percent(DamageType.PHYSICAL) == 48
    assert player_state.defend_reduction_percent(DamageType.MAGICAL) == 26
    assert player_state.defend_reduction_percent(DamageType.HYBRID) == 20
    assert player_state.defend_reduction_percent(DamageType.HEALING) == 0

    player_state = PlayerState(create_drifter("azhvielle"))
    assert player_state.defend_reduction_percent(DamageType.PHYSICAL) <= 70
    assert player_state.defend_reduction_percent(DamageType.MAGICAL) <= 60
    assert player_state.defend_reduction_percent(DamageType.HYBRID) <= 50


def test_player_states_do_not_share_super_resources():
    first_player = PlayerState(create_drifter("joruun"))
    second_player = PlayerState(create_drifter("joruun"))

    first_player.super_resource.gain(100)

    assert first_player.super_resource.current == 100
    assert second_player.super_resource.current == 0


def test_mutating_delegated_health_updates_wrapped_character():
    character = create_drifter("branoc")
    player_state = PlayerState(character)

    player_state.health.take_damage(5)

    assert character.health.current == player_state.health.current
    assert character.hp == player_state.health.current


def test_gold_can_be_added_and_returns_new_total():
    player_state = PlayerState(create_drifter("branoc"), gold=10)

    assert player_state.add_gold(5) == 15
    assert player_state.gold == 15
    assert player_state.add_gold(0) == 15


def test_gold_spending_and_affordability():
    player_state = PlayerState(create_drifter("branoc"), gold=10)

    assert player_state.can_afford(10)
    assert player_state.spend_gold(0)
    assert player_state.gold == 10
    assert player_state.spend_gold(5)
    assert player_state.gold == 5
    assert player_state.spend_gold(5)
    assert player_state.gold == 0
    assert not player_state.can_afford(1)
    assert not player_state.spend_gold(1)
    assert player_state.gold == 0


def test_gold_rejects_invalid_values():
    invalid_type_values = (True, False, 1.5, "10", None)

    with pytest.raises(ValueError):
        PlayerState(create_drifter("branoc"), gold=-1)
    for value in invalid_type_values:
        with pytest.raises(TypeError):
            PlayerState(create_drifter("branoc"), gold=value)
        with pytest.raises(TypeError):
            PlayerState(create_drifter("branoc")).add_gold(value)
        with pytest.raises(TypeError):
            PlayerState(create_drifter("branoc")).can_afford(value)
        with pytest.raises(TypeError):
            PlayerState(create_drifter("branoc")).spend_gold(value)

    with pytest.raises(ValueError):
        PlayerState(create_drifter("branoc")).add_gold(-1)
    with pytest.raises(ValueError):
        PlayerState(create_drifter("branoc")).can_afford(-1)
    with pytest.raises(ValueError):
        PlayerState(create_drifter("branoc")).spend_gold(-1)


def test_gold_has_no_public_setter():
    player_state = PlayerState(create_drifter("branoc"))

    with pytest.raises(AttributeError):
        setattr(player_state, "gold", -1)


def test_owned_item_can_be_equipped():
    player_state = PlayerState(create_drifter("branoc"))
    item = object()
    starting_weapon = player_state.get_equipped("weapon")
    player_state.inventory.add_item(item)

    assert player_state.equip("weapon", item) is starting_weapon
    assert player_state.get_equipped("weapon") is item
    assert not player_state.inventory.contains(item)
    assert player_state.inventory.contains(starting_weapon)


def test_replacing_equipment_preserves_items():
    player_state = PlayerState(create_drifter("branoc"))
    first_item = object()
    second_item = object()
    player_state.inventory.add_item(first_item)
    player_state.inventory.add_item(second_item)
    player_state.equip("weapon", first_item)

    assert player_state.equip("weapon", second_item) is first_item
    assert player_state.get_equipped("weapon") is second_item
    assert first_item in player_state.inventory.items


def test_unequipping_returns_item_to_inventory():
    player_state = PlayerState(create_drifter("branoc"))
    item = object()
    player_state.inventory.add_item(item)
    player_state.equip("weapon", item)

    assert player_state.unequip("weapon") is item
    assert player_state.get_equipped("weapon") is None
    assert item in player_state.inventory.items
    assert player_state.unequip("weapon") is None


def test_get_equipped_returns_empty_slot():
    player_state = PlayerState(create_drifter("branoc"))

    assert player_state.get_equipped("head") is None


def test_equipping_unowned_item_raises_and_preserves_state():
    player_state = PlayerState(create_drifter("branoc"))
    equipped_item = object()
    missing_item = object()
    player_state.inventory.add_item(equipped_item)
    player_state.equip("weapon", equipped_item)
    inventory_before = player_state.inventory.items

    with pytest.raises(ValueError):
        player_state.equip("weapon", missing_item)

    assert player_state.get_equipped("weapon") is equipped_item
    assert player_state.inventory.items == inventory_before


def test_equipping_none_raises_value_error():
    player_state = PlayerState(create_drifter("branoc"))

    with pytest.raises(ValueError):
        player_state.equip("weapon", None)


def test_invalid_slots_are_rejected():
    player_state = PlayerState(create_drifter("branoc"))
    item = object()
    player_state.inventory.add_item(item)

    with pytest.raises(ValueError):
        player_state.equip("invalid", item)
    with pytest.raises(ValueError):
        player_state.unequip("invalid")
    with pytest.raises(ValueError):
        player_state.get_equipped("invalid")
    with pytest.raises(ValueError):
        player_state.get_equipped(None)


def test_equipment_snapshot_cannot_mutate_internal_equipment():
    player_state = PlayerState(create_drifter("branoc"))
    item = object()

    equipment = player_state.equipment
    equipment["weapon"] = item
    equipment["new_slot"] = item

    assert player_state.get_equipped("weapon").item_id == "sunder_spire"
    assert "new_slot" not in player_state.equipment


def test_item_conservation_across_equip_replace_and_unequip():
    player_state = PlayerState(create_drifter("branoc"))
    first_item = object()
    second_item = object()
    player_state.inventory.add_item(first_item)
    player_state.inventory.add_item(second_item)

    player_state.equip("weapon", first_item)
    assert second_item in player_state.inventory.items

    player_state.equip("weapon", second_item)
    assert first_item in player_state.inventory.items

    player_state.unequip("weapon")
    assert player_state.get_equipped("weapon") is None
    assert first_item in player_state.inventory.items
    assert second_item in player_state.inventory.items


def test_playable_classes_start_with_named_weapons():
    expected_weapons = {
        "branoc": "sunder_spire",
        "azhvielle": "needle_of_plain_iron",
        "zhaivra": "sathren",
        "joruun": "sky_needle",
    }

    for drifter_id, item_id in expected_weapons.items():
        player_state = PlayerState(create_drifter(drifter_id))

        weapon = player_state.get_equipped("weapon")
        assert isinstance(weapon, Weapon)
        assert weapon.item_id == item_id


def test_equipped_weapon_contributes_to_effective_stats_without_mutating_permanent_stats():
    character = create_drifter("branoc")
    player_state = PlayerState(character)

    assert character.permanent_stats.as_dict()["strength"] == 15
    assert character.stats.effective_stat("strength") == 15
    assert player_state.effective_stat("strength") == 18
    assert player_state.effective_stat("constitution") == 15
    assert player_state.effective_stat("dexterity") == 10
    assert character.permanent_stats.as_dict()["strength"] == 15


def test_inventory_only_weapons_do_not_contribute_to_effective_stats():
    player_state = PlayerState(create_drifter("branoc"))
    player_state.unequip("weapon")
    player_state.inventory.add_item(create_weapon("sky_needle"))

    assert player_state.effective_stat("spirit") == 6
    assert player_state.effective_stat("dexterity") == 10


def test_replacing_and_unequipping_weapon_updates_effective_stats_once():
    player_state = PlayerState(create_drifter("branoc"))
    sky_needle = create_weapon("sky_needle")

    assert player_state.effective_stat("strength") == 18
    assert player_state.effective_stat("spirit") == 6

    player_state.inventory.add_item(sky_needle)
    player_state.equip("weapon", sky_needle)

    assert player_state.effective_stat("strength") == 15
    assert player_state.effective_stat("spirit") == 8
    assert player_state.effective_stat("spirit") == 8

    player_state.unequip("weapon")

    assert player_state.effective_stat("strength") == 15
    assert player_state.effective_stat("spirit") == 6


def test_player_state_applies_validated_equipment_projection():
    player_state = PlayerState(create_drifter("branoc"))
    effect = PassiveCombatEffect(kind=PassiveEffectKind.CRITICAL, value=2)
    constitution = player_state.effective_stat("constitution")
    maximum_hp = player_state.health.maximum

    player_state.apply_equipment_projection(
        {"constitution": 1},
        (effect,),
    )

    assert player_state.effective_stat("constitution") == constitution + 1
    assert player_state.health.maximum > maximum_hp
    assert player_state.combat_passive_effects[-1] is effect


def test_invalid_equipment_projection_does_not_partially_mutate_player_state():
    player_state = PlayerState(create_drifter("branoc"))
    constitution = player_state.effective_stat("constitution")
    maximum_hp = player_state.health.maximum

    with pytest.raises(TypeError, match="equipment combat effects"):
        player_state.apply_equipment_projection(
            {"constitution": 1},
            [object()],
        )

    assert player_state.effective_stat("constitution") == constitution
    assert player_state.health.maximum == maximum_hp
    assert player_state.combat_passive_effects == ()
