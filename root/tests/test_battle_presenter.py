from dataclasses import fields

import pytest

from app.content.catalog import create_drifter
from app.combat.combat_state import CombatState
from app.combat.resolver import CombatResolver
from app.combat.move import (
    DamageType,
    Move,
    MoveKind,
    ResourceType,
    ScalingAttribute,
    TargetType,
)
from app.content.catalog import create_enemy_definition
from app.browser.projection import project
from app.enemies.state import EnemyState
from app.player.player_state import PlayerState
from app.player.inventory_action import InventoryActionResolver
from app.player.run_items import InventoryCommand
from app.presentation.battle_models import (
    ActionAvailabilityReason,
    ActionIntent,
    BattleEventType,
    BattleLogEntry,
    BattleView,
    CombatantView,
    InteractionPhase,
    MoveAvailabilityReason,
)
from app.presentation.battle_presenter import BattlePresenter


def _battle_values(character=None):
    player = PlayerState(character or create_drifter("branoc"))
    enemy = EnemyState(create_enemy_definition("goblin"))
    combat_state = CombatState()
    return player, enemy, combat_state


def _build(character=None, phase=InteractionPhase.ACTIONS, log_entries=()):
    player, enemy, combat_state = _battle_values(character)
    view = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        log_entries=log_entries,
        interaction_phase=phase,
    )
    return view, player, enemy, combat_state


def _option(view, intent):
    return next(option for option in view.action_options if option.intent == intent)


def _move(view, name):
    return next(move for move in view.move_options if move.name == name)


def test_disabled_momentum_is_exposed_authoritatively_to_browser_projection():
    view = BattlePresenter().build(
        player=PlayerState(create_drifter("branoc")),
        enemy=EnemyState(create_enemy_definition("goblin")),
        combat_state=CombatState(momentum_enabled=False),
        log_entries=(),
        interaction_phase=InteractionPhase.ACTIONS,
    )

    projected = project(view)
    assert projected["momentum"]["enabled"] is False
    assert projected["momentum"]["position"] == 5


def test_presenter_rejects_mismatched_enemy_target_ids_before_zipping():
    player, enemy, combat_state = _battle_values()
    second_enemy = EnemyState(create_enemy_definition("goblin_warrior"))

    with pytest.raises(
        ValueError,
        match="enemy_target_ids must align with enemies",
    ):
        BattlePresenter().build(
            player=player,
            enemies=(enemy, second_enemy),
            enemy_target_ids=("enemy_1",),
            combat_state=combat_state,
        )


def test_single_player_battle_models_do_not_allocate_party_projection_fields():
    view, _, _, _ = _build()

    assert {field.name for field in fields(CombatantView)}.isdisjoint(
        {"target_id", "active"}
    )
    battle_fields = {field.name for field in fields(BattleView)}
    assert "party_members" in battle_fields
    assert "active_player_id" not in battle_fields
    assert view.player.target_id is None
    assert view.party_members == ()
    assert view.active_player_id is None


def test_presenter_rejects_mismatched_enemy_display_labels_before_zipping():
    player, enemy, combat_state = _battle_values()
    second_enemy = EnemyState(create_enemy_definition("goblin_warrior"))

    with pytest.raises(
        ValueError,
        match="enemy_display_labels must align with enemies",
    ):
        BattlePresenter().build(
            player=player,
            enemies=(enemy, second_enemy),
            enemy_display_labels=("Goblin",),
            combat_state=combat_state,
        )


class FixedRng:
    def __init__(self, *rolls):
        self.rolls = list(rolls)

    def randint(self, _start, _end):
        return self.rolls.pop(0)


def test_presenter_builds_resource_and_temporary_state_views():
    player, enemy, combat_state = _battle_values()
    combat_state.activate_defend(player)
    combat_state.activate_brace(player)

    view = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
    )

    assert (view.player.hp_current, view.player.hp_maximum) == (116, 116)
    assert (view.player.mana_current, view.player.mana_maximum) == (46, 46)
    assert (view.player.super_current, view.player.super_maximum) == (0, 100)
    assert view.player.defending is True
    assert view.player.temporary_labels == ("Defending", "Brace")


def test_presenter_associates_only_authored_m8_enemy_portraits():
    player, _, combat_state = _battle_values()
    sentinel = EnemyState(create_enemy_definition("reliquary_sentinel", tier=3))
    goblin = EnemyState(create_enemy_definition("goblin"))

    sentinel_view = BattlePresenter().build(
        player=player,
        enemy=sentinel,
        combat_state=combat_state,
    ).enemy
    goblin_view = BattlePresenter().build(
        player=player,
        enemy=goblin,
        combat_state=combat_state,
    ).enemy

    assert sentinel_view.visual_asset_id == "m8_portrait_reliquary_sentinel"
    assert goblin_view.visual_asset_id is None


@pytest.mark.parametrize(
    "position, expected_label, expected_critical, expected_damage",
    (
        (5, "Neutral", 0, 0),
        (2, "Enemies +3", 6, 5),
        (0, "Enemies +5", 10, 10),
        (8, "Drifters +3", 6, 5),
        (10, "Drifters +5", 10, 10),
    ),
)
def test_presenter_projects_shared_momentum_and_active_advantages(
    position,
    expected_label,
    expected_critical,
    expected_damage,
):
    player, enemy, combat_state = _battle_values()
    combat_state.momentum.shift(position - 5)

    view = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
    )

    assert view.momentum.position == position
    assert view.momentum.control_label == expected_label
    assert view.momentum.critical_bonus_percent_points == expected_critical
    assert view.momentum.outgoing_damage_bonus_percent == expected_damage
    assert view.momentum.incoming_mitigation_percent == expected_damage
    assert (view.enemy.hp_current, view.enemy.hp_maximum) == (60, 60)
    assert view.enemy.mana_current is None
    assert view.enemy.super_current is None


def test_presenter_builds_seven_ordinary_action_options():
    view, _, _, _ = _build()

    assert tuple(option.intent for option in view.action_options) == (
        ActionIntent.ATTACK,
        ActionIntent.DEFEND,
        ActionIntent.HEAL,
        ActionIntent.ITEMS,
        ActionIntent.HEALING_POTION,
        ActionIntent.MANA_POTION,
        ActionIntent.ESCAPE,
    )
    assert tuple(option.number for option in view.action_options) == (1, 2, 3, 4, 5, 6, 7)
    assert _option(view, ActionIntent.ATTACK).enabled is True
    assert _option(view, ActionIntent.DEFEND).enabled is True
    assert _option(view, ActionIntent.HEAL).label == "Heal - Full HP"
    assert _option(view, ActionIntent.HEAL).disabled_reason == ActionAvailabilityReason.FULL_HP
    assert _option(view, ActionIntent.ITEMS).enabled is True
    assert _option(view, ActionIntent.ITEMS).disabled_reason is None
    assert _option(view, ActionIntent.MANA_POTION).enabled is False
    assert _option(view, ActionIntent.MANA_POTION).disabled_reason == ActionAvailabilityReason.NO_CARRIED_SUPPLY
    assert _option(view, ActionIntent.ESCAPE).disabled_reason == ActionAvailabilityReason.NOT_IMPLEMENTED


def test_items_action_is_enabled_for_every_empty_personal_inventory():
    for character in (create_drifter("branoc"), create_drifter("azhvielle"), create_drifter("joruun")):
        player, enemy, combat_state = _battle_values(character)
        view = BattlePresenter().build(
            player=player,
            enemy=enemy,
            combat_state=combat_state,
        )
        items = _option(view, ActionIntent.ITEMS)
        assert items.enabled is True
        assert items.disabled_reason is None


def test_zhaivra_items_open_personal_inventory_without_mutating_run_state():
    player, enemy, combat_state = _battle_values(create_drifter("zhaivra"))
    before = player.character_run_state.snapshot()
    presenter = BattlePresenter()

    actions = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
    )
    inventory = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.INVENTORY,
    )
    repeated = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.INVENTORY,
    )

    assert _option(actions, ActionIntent.ITEMS).enabled is True
    assert inventory.move_options == ()
    assert tuple(
        (item.item_id, item.display_name, item.quantity)
        for item in inventory.inventory_items
    ) == (
        ("ember_shard", "Ember Shard", 1),
        ("deep_coal", "Deep Coal", 1),
        ("night_berry", "Night Berry", 1),
    )
    assert tuple(
        item.number for item in inventory.inventory_items
    ) == (1, 2, 3)
    assert all(item.enabled for item in inventory.inventory_items)
    assert all(item.item_id != "prepare_fire_infusion" for item in inventory.inventory_items)
    assert inventory == repeated
    assert player.character_run_state.snapshot() == before


def test_consumed_compounds_leave_unrelated_items_available_without_presenter_mutation():
    player, enemy, combat_state = _battle_values(create_drifter("zhaivra"))
    InventoryActionResolver().resolve("prepare_fire_infusion", player.character_run_state)
    before = player.character_run_state.snapshot()

    actions = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
    )
    view = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.INVENTORY,
    )

    assert _option(actions, ActionIntent.ITEMS).enabled is True
    assert tuple(item.item_id for item in view.inventory_items) == ("night_berry",)
    assert player.character_run_state.snapshot() == before


def test_infused_barb_move_readiness_is_dynamic_typed_and_non_consuming():
    player, enemy, combat_state = _battle_values(create_drifter("zhaivra"))
    presenter = BattlePresenter()

    unprepared = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )
    unprepared_option = _move(unprepared, "Infused Barb")

    assert unprepared_option.tags == (
        "Normal",
        "Requires Prepared Infusion",
        "5 Mana",
    )
    assert unprepared_option.enabled is False
    assert (
        unprepared_option.disabled_reason
        == MoveAvailabilityReason.REQUIRES_PREPARED_PAYLOAD
    )

    InventoryActionResolver().resolve(
        "prepare_fire_infusion",
        player.character_run_state,
    )
    prepared_before = player.character_run_state.snapshot()
    prepared = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )
    repeated = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )
    prepared_option = _move(prepared, "Infused Barb")

    assert prepared_option.tags == ("Normal", "Ready: Fire", "5 Mana")
    assert prepared_option.enabled is True
    assert prepared_option.disabled_reason is None
    assert prepared == repeated
    assert player.character_run_state.snapshot() == prepared_before


def test_missing_companion_disables_use_but_keeps_owned_item_visible():
    character = create_drifter("zhaivra")
    character.starting_run_inventory = {"ember_shard": 1}
    player = PlayerState(character)
    enemy = EnemyState(create_enemy_definition("goblin"))
    combat_state = CombatState()

    actions = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
    )
    inventory = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.INVENTORY,
    )
    item_view = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.INVENTORY_ITEM,
        selected_inventory_item_id="ember_shard",
    )

    assert _option(actions, ActionIntent.ITEMS).enabled is True
    assert tuple(item.item_id for item in inventory.inventory_items) == (
        "ember_shard",
    )
    assert item_view.selected_inventory_item.item_id == "ember_shard"
    assert tuple(command.command for command in item_view.inventory_commands) == (
        InventoryCommand.INSPECT,
        InventoryCommand.USE,
    )
    use = item_view.inventory_commands[1]
    assert use.enabled is False
    assert use.disabled_reason.value == "missing_companion"


def test_universal_heal_is_not_an_authored_move_submenu():
    view, player, _, combat_state = _build()
    player.health.take_damage(10)

    view = BattlePresenter().build(
        player=player,
        enemy=EnemyState(create_enemy_definition("goblin")),
        combat_state=combat_state,
    )

    assert _option(view, ActionIntent.HEAL).enabled is True
    assert view.move_options == ()


def test_interaction_phase_filters_move_categories():
    actions, _, _, _ = _build(phase=InteractionPhase.ACTIONS)
    regular, _, _, _ = _build(phase=InteractionPhase.REGULAR_MOVES)
    healing, _, _, _ = _build(phase=InteractionPhase.HEALING_MOVES)
    super_moves, _, _, _ = _build(phase=InteractionPhase.SUPER_MOVES)

    assert actions.move_options == ()
    assert tuple(move.name for move in regular.move_options) == (
        "Crestgrave Reaping",
        "Cinderlung Vesper",
        "Brace",
        "Ironwake Dismemberment",
    )
    assert healing.move_options == ()
    assert tuple(move.name for move in super_moves.move_options) == (
        "Third Gate Obsequy",
    )


def test_presenter_composes_authored_tags_summary_and_resource_labels():
    view, _, _, _ = _build(phase=InteractionPhase.REGULAR_MOVES)

    assert _move(view, "Crestgrave Reaping").tags == ("Normal",)
    assert _move(view, "Cinderlung Vesper").tags == ("Fire Magic", "3 Mana")
    assert _move(view, "Brace").tags == ("Utility", "5 Mana")
    assert _move(view, "Brace").rules_summary == (
        "Brace against the next enemy action, reducing physical damage by 40%, "
        "and empower your next Heavy attack by 30%."
    )
    ironwake = _move(view, "Ironwake Dismemberment")
    assert ironwake.tags == ("Heavy",)
    assert ironwake.rules_summary == "A crushing Sunder-Spire strike."
    assert _move(view, "Crestgrave Reaping").rules_summary.startswith("Sunder-Spire")


def test_generic_move_metadata_has_deterministic_fallback():
    view, _, _, _ = _build(create_drifter("azhvielle"), InteractionPhase.REGULAR_MOVES)

    scepter = _move(view, "Scepter Sweep")
    gloamweight = _move(view, "Gloamweight Sepulcher")
    assert scepter.tags == ("Normal",)
    assert scepter.rules_summary == "A direct scepter strike aimed at the target."
    assert gloamweight.tags == ("Normal", "4 Mana")


def test_unaffordable_moves_are_disabled_without_hiding_them():
    player, enemy, combat_state = _battle_values()
    player.mana_resource.spend(player.mana_resource.current)

    view = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )

    assert _move(view, "Crestgrave Reaping").enabled is True
    assert _move(view, "Cinderlung Vesper").disabled_reason == MoveAvailabilityReason.INSUFFICIENT_RESOURCE
    assert _move(view, "Brace").disabled_reason == MoveAvailabilityReason.INSUFFICIENT_RESOURCE


def test_super_meter_is_persistent_and_ready_only_when_affordable():
    view, player, enemy, combat_state = _build()

    assert (view.super_meter.current, view.super_meter.maximum) == (0, 100)
    assert view.super_meter.fill_bps == 0
    assert view.super_meter.ready is False
    assert view.super_meter.activation_offered is False

    player.super_resource.gain(100)
    ready = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )
    assert ready.super_meter.fill_bps == 10_000
    assert ready.super_meter.ready is True
    assert ready.super_meter.activation_key == "S"
    assert ready.super_meter.activation_offered is True


def test_brace_follow_up_tag_is_dynamic_non_consuming_and_ordered():
    player, enemy, combat_state = _battle_values()
    combat_state.activate_brace(player)
    presenter = BattlePresenter()

    first = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )
    second = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )

    assert _move(first, "Ironwake Dismemberment").tags == ("Heavy", "Empowered +30%")
    assert first == second
    assert combat_state.brace_follow_up_damage_bonus_percent(player, "heavy_attack") == 30


def test_accepted_heavy_hit_and_miss_remove_empowered_tag():
    for rolls in ((1, 100), (100,)):
        player, enemy, combat_state = _battle_values()
        combat_state.activate_brace(player)
        result = CombatResolver(rng=FixedRng(*rolls)).resolve_move(
            player,
            enemy,
            "Ironwake Dismemberment",
            combat_state=combat_state,
        )

        view = BattlePresenter().build(
            player=player,
            enemy=enemy,
            combat_state=combat_state,
            interaction_phase=InteractionPhase.REGULAR_MOVES,
        )

        assert result.accepted is True
        assert "Empowered +30%" not in _move(view, "Ironwake Dismemberment").tags


def test_rejected_heavy_and_nonmatching_move_preserve_empowered_tag():
    player, enemy, combat_state = _battle_values()
    combat_state.activate_brace(player)
    enemy.health.take_damage(enemy.health.maximum)
    rejected = CombatResolver(rng=FixedRng()).resolve_move(
        player,
        enemy,
        "Ironwake Dismemberment",
        combat_state=combat_state,
    )

    rejected_view = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )

    assert rejected.accepted is False
    assert "Empowered +30%" in _move(rejected_view, "Ironwake Dismemberment").tags

    player, enemy, combat_state = _battle_values()
    combat_state.activate_brace(player)
    nonmatching = CombatResolver(rng=FixedRng(1, 100)).resolve_move(
        player,
        enemy,
        "Crestgrave Reaping",
        combat_state=combat_state,
    )
    nonmatching_view = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )

    assert nonmatching.accepted is True
    assert "Empowered +30%" in _move(nonmatching_view, "Ironwake Dismemberment").tags


def test_presenter_preserves_log_snapshot_and_has_no_retained_state():
    entry = BattleLogEntry(BattleEventType.ENCOUNTER_START)
    presenter = BattlePresenter()
    player, enemy, combat_state = _battle_values()

    view = presenter.build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        log_entries=(entry,),
    )

    assert view.log_entries == (entry,)
    assert vars(presenter) == {}


def test_presenter_build_does_not_mutate_domain_state():
    player, enemy, combat_state = _battle_values()
    before = (
        player.health.current,
        player.mana_resource.current,
        player.super_resource.current,
        enemy.health.current,
        combat_state.turn_count,
    )

    BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
        interaction_phase=InteractionPhase.REGULAR_MOVES,
    )

    after = (
        player.health.current,
        player.mana_resource.current,
        player.super_resource.current,
        enemy.health.current,
        combat_state.turn_count,
    )
    assert after == before


def test_presenter_observes_burn_without_advancing_or_consuming_it():
    player, enemy, combat_state = _battle_values(create_drifter("zhaivra"))
    combat_state.apply_burn(player, enemy)
    before_hp = enemy.health.current
    before_status = combat_state.burn_status(enemy)

    first = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
    )
    second = BattlePresenter().build(
        player=player,
        enemy=enemy,
        combat_state=combat_state,
    )

    assert "Burn" in first.enemy.temporary_labels
    assert first == second
    assert enemy.health.current == before_hp
    assert combat_state.burn_status(enemy) == before_status
