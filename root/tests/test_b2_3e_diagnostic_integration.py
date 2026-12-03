import pytest

from app.commands.battle import ActionIntent, ChooseAction, ChooseMove, ChooseTarget
from app.combat.battle import Battle
from app.combat.move import MoveKind, ResourceType
from app.content.catalog import create_drifter, create_enemy_definition
from app.enemies.state import EnemyState
from app.player.player_state import PlayerState
from app.presentation.battle_models import InteractionPhase
import b2_3e_diagnostic_integration as diagnostic
viability = diagnostic.viability


class DeterministicCombatRng:
    def randint(self, lower, upper):
        return lower

    def choice(self, values):
        return values[0]


def _battle(drifter_id, enemy_id="goblin"):
    player = PlayerState(create_drifter(drifter_id))
    player.health.set_maximum(100_000)
    player.health.heal(100_000)
    enemy = EnemyState(create_enemy_definition(enemy_id))
    enemy.health.set_maximum(100_000)
    enemy.health.heal(100_000)
    return Battle(player, (enemy,), rng=DeterministicCombatRng()), player, enemy


def _advance_with_basic_hit(battle, view):
    assert view.interaction_phase is InteractionPhase.ACTIONS
    view = battle.submit(ChooseAction(ActionIntent.ATTACK))
    assert view.interaction_phase is InteractionPhase.REGULAR_MOVES
    moves = {move.name: move for move in battle.player_state.combat_moves}
    option = next(
        option
        for option in view.move_options
        if option.enabled
        and moves[option.selection_key].kind is MoveKind.DAMAGE
        and moves[option.selection_key].resource_type is ResourceType.NONE
    )
    view = battle.submit(ChooseMove(option.selection_key))
    if view.interaction_phase is InteractionPhase.TARGETS:
        target = next(option for option in view.target_options if option.enabled)
        view = battle.submit(ChooseTarget(target.target_id))
    return view


@pytest.mark.parametrize("drifter_id", diagnostic.DRIFTER_IDS)
def test_each_reference_policy_uses_real_battle_super_offer_and_resolution(drifter_id):
    battle, player, enemy = _battle(drifter_id)
    with diagnostic.qualified_reference_policy_scope():
        view = battle.current_view()
        for _ in range(40):
            if view.super_meter.activation_offered:
                break
            view = _advance_with_basic_hit(battle, view)
        else:
            pytest.fail("real non-Super resolver hits did not fill the Super meter")

        assert player.super_resource.current >= 100
        assert view.super_meter.activation_offered is True
        assert ActionIntent.SUPER not in {
            option.intent for option in view.action_options
        }

        move_counts = {}
        command, decision = diagnostic.choose_reference_input(
            view,
            battle,
            drifter_id,
            move_counts,
        )
        assert command == ChooseAction(ActionIntent.SUPER)
        assert decision["super_offer"] == {
            "available": True,
            "selected": True,
            "not_selected_reason": None,
        }
        super_before = player.super_resource.current
        view = battle.submit(command)
        assert view.interaction_phase is InteractionPhase.SUPER_MOVES

        command, move_decision = diagnostic.choose_reference_input(
            view,
            battle,
            drifter_id,
            move_counts,
        )
        assert isinstance(command, ChooseMove)
        assert move_decision["move_context"] == InteractionPhase.SUPER_MOVES.value
        super_move = next(
            move for move in player.combat_moves if move.name == command.move_key
        )
        assert super_move.resource_type is ResourceType.SUPER
        view = battle.submit(command)
        if view.interaction_phase is InteractionPhase.TARGETS:
            command, target_decision = diagnostic.choose_reference_input(
                view,
                battle,
                drifter_id,
                move_counts,
            )
            assert isinstance(command, ChooseTarget)
            assert command.target_id in target_decision["available_targets"]
            view = battle.submit(command)

        assert player.super_resource.current == super_before - super_move.resource_cost
        resolved = [
            entry
            for entry in battle.presentation_session.entries
            if entry.action_name == super_move.name
        ]
        assert resolved
        assert resolved[-1].accepted is True
        assert resolved[-1].resource_spent == super_move.resource_cost
        assert enemy.health.current < enemy.health.maximum


def test_zhaivra_guarded_recovery_preempts_nonessential_poison_preparation():
    battle, player, _ = _battle("zhaivra", "goblin_lord")
    player.health.current = player.health.maximum // 4
    view = battle.current_view()
    with diagnostic.qualified_reference_policy_scope():
        assert viability._should_prepare_infusion(
            player,
            "prepared_poison",
            battle,
        )
        command, decision = diagnostic.choose_reference_input(
            view,
            battle,
            "zhaivra",
            {},
        )
    assert isinstance(command, ChooseAction)
    assert command.intent is ActionIntent.HEAL
    assert decision["action"] == "heal"


def test_zhaivra_defend_remains_available_when_heal_is_on_cooldown():
    battle, player, _ = _battle("zhaivra", "goblin_lord")
    player.health.current = player.health.maximum // 4
    battle.combat_state.start_heal_cooldown(player)
    view = battle.current_view()
    defend = next(option for option in view.action_options if option.intent is ActionIntent.DEFEND)
    assert defend.enabled
    with diagnostic.qualified_reference_policy_scope():
        command, decision = diagnostic.choose_reference_input(
            view,
            battle,
            "zhaivra",
            {},
        )
    assert isinstance(command, ChooseAction)
    assert command.intent is ActionIntent.DEFEND
    assert decision["action"] == "defend"


def test_damage_profile_is_bound_to_the_authored_surface_route_nodes():
    assert len(diagnostic.SURFACE_ORDINARY_NODE_IDS) == 7
    for node_id in diagnostic.SURFACE_ORDINARY_NODE_IDS:
        assert diagnostic.damage_percent_for("surface", node_id) == 65
    assert diagnostic.damage_percent_for("surface", "surface_goblin_lord") == 50
    assert diagnostic.damage_percent_for("floor_one", "floor_one_battle_01") == 100
    with pytest.raises(ValueError, match="unexpected Surface battle node"):
        diagnostic.damage_percent_for("surface", "surface_rest_before_goblin_lord")


@pytest.mark.parametrize(
    ("amount", "percent", "expected"),
    ((0, 65, 0), (20, 65, 13), (1, 50, 1), (0, 100, 0), (37, 100, 37)),
)
def test_resolved_damage_rounding_matches_the_authorized_order(amount, percent, expected):
    assert diagnostic.scale_resolved_damage(amount, percent) == expected


def test_transformed_lightning_storm_uses_the_authored_lightning_palm_cost_type():
    resource_types = {"Lightning Palm": "mana", "Storm Obsequy": "super"}
    assert diagnostic._player_action_resource_type(
        "Lightning Storm",
        ({"type": "lightning_storm_triggered"},),
        resource_types,
    ) == "mana"
    assert diagnostic._player_action_resource_type(
        "Storm Obsequy",
        (),
        resource_types,
    ) == "super"


def test_surface_momentum_overlay_keeps_both_factions_neutral():
    battle, _, _ = _battle("branoc")
    momentum = viability._momentum_for_experiment("surface", False)
    battle.combat_state.momentum = momentum
    view = battle.current_view()
    view = _advance_with_basic_hit(battle, view)
    assert viability._momentum_for_experiment("floor_one", False).position == 5
    assert view.interaction_phase is InteractionPhase.ACTIONS
    assert momentum.position == momentum.NEUTRAL_POSITION


@pytest.mark.parametrize(
    ("route_id", "node_id", "expected_percent", "enemy_id"),
    (
        ("surface", "surface_goblin_solo", 65, "goblin"),
        ("surface", "surface_goblin_lord", 50, "goblin_lord"),
        ("floor_one", "floor_one_battle_01", 100, "goblin"),
    ),
)
def test_localized_damage_scope_records_once_and_restores_hooks(
    route_id,
    node_id,
    expected_percent,
    enemy_id,
):
    battle, player, enemy = _battle("branoc", enemy_id)
    with diagnostic.localized_surface_damage_scope() as ledger:
        ledger.register_battle(battle, route_id, node_id)
        move = next(
            move
            for move in enemy.combat_moves
            if move.kind is MoveKind.DAMAGE
            and move.resource_type is ResourceType.NONE
        )
        result = battle.resolver.resolve_move(
            enemy,
            player,
            move.name,
            combat_state=battle.combat_state,
        )
        assert result.accepted and result.hit
        record = ledger.battles[0]
        assert record["retained_percent"] == expected_percent
        assert record["direct"]["events"] == 1
        assert record["direct"]["adjusted_damage"] == diagnostic.scale_resolved_damage(
            record["direct"]["resolved_damage"],
            expected_percent,
        )
        assert record["direct"]["hp_removed"] == record["direct"]["adjusted_damage"]

        battle.combat_state.apply_poison(enemy, player)
        health_before_tick = player.health.current
        battle._advance_start_turn_effects(player)
        assert record["status"]["events"] == 1
        assert record["status"]["resolved_damage"] > 0
        assert record["status"]["adjusted_damage"] == diagnostic.scale_resolved_damage(
            record["status"]["resolved_damage"],
            expected_percent,
        )
        assert health_before_tick - player.health.current == record["status"]["hp_removed"]

    assert ledger.cleanup["restored"]
    assert "take_damage" not in player.health.__dict__


def test_azh_resource_aware_policy_allows_a_fourth_real_mournglass_cast():
    battle, player, _ = _battle("azhvielle")
    starting_mana = player.mana_resource.current
    with diagnostic.qualified_reference_policy_scope():
        view = battle.current_view()
        for _ in range(4):
            assert view.interaction_phase is InteractionPhase.ACTIONS
            view = battle.submit(ChooseAction(ActionIntent.ATTACK))
            command, _ = diagnostic.choose_reference_input(
                view,
                battle,
                "azhvielle",
                {"Mournglass Bloom": 3},
            )
            assert isinstance(command, ChooseMove)
            assert command.move_key == "Mournglass Bloom"
            view = battle.submit(command)
            if view.interaction_phase is InteractionPhase.TARGETS:
                command, decision = diagnostic.choose_reference_input(
                    view,
                    battle,
                    "azhvielle",
                    {"Mournglass Bloom": 3},
                )
                assert isinstance(command, ChooseTarget)
                assert command.target_id in decision["available_targets"]
                view = battle.submit(command)
        assert player.mana_resource.current == starting_mana - 12


def test_campaign_policy_scope_restores_historical_globals():
    original_input = viability._choose_input
    original_plans = dict(__import__(
        "b2_2e_surface_encounter_pressure"
    ).CHARACTER_PLANS)
    with diagnostic.qualified_reference_policy_scope() as evidence:
        assert viability._choose_input is not original_input
        assert __import__("b2_2e_surface_encounter_pressure").CHARACTER_PLANS["zhaivra"][2] == "guarded"
    assert evidence["restored"]
    assert viability._choose_input is original_input
    assert __import__("b2_2e_surface_encounter_pressure").CHARACTER_PLANS == original_plans


def test_surface_damage_scope_does_not_scale_drifter_backlash():
    battle, player, enemy = _battle("azhvielle")
    health_before = player.health.current
    with diagnostic.localized_surface_damage_scope() as ledger:
        ledger.register_battle(battle, "surface", "surface_goblin_solo")
        result = battle.resolver.resolve_move(
            player,
            enemy,
            "Gravemantle Rupture",
            combat_state=battle.combat_state,
            character_run_state=player.character_run_state,
        )
        assert result.accepted and result.hit
        assert any(
            outcome.outcome_type.value == "backlash_damage"
            for outcome in result.outcomes
        )
        assert ledger.battles[0]["direct"]["events"] == 0
    backlash = next(
        outcome.amount
        for outcome in result.outcomes
        if outcome.outcome_type.value == "backlash_damage"
    )
    assert health_before - player.health.current == backlash
    assert ledger.cleanup["restored"]


def test_failed_session_battle_records_pre_restoration_combat_resources(tmp_path):
    with diagnostic.qualified_reference_policy_scope():
        with diagnostic.localized_surface_damage_scope() as ledger:
            scenario = viability.run_surface_viability_scenario(
                "zhaivra",
                "prepared_poison",
                seed=20261202,
                growth_profile="balanced",
                advancement_policy="skills_first",
                target_policy="boss_adds_first",
                action_policy="guarded",
                boss_composition="authored",
                surface_momentum_enabled=False,
                mana_cost_profile="current",
                surface_relic="none",
                surface_enemy_hp_percent=100,
                max_failures_per_encounter=1,
                storage_root=tmp_path,
            )
        diagnostic._attach_battle_evidence(scenario, ledger)

    failed_boss = next(
        battle
        for battle in scenario["battles"]
        if battle["node_id"] == diagnostic.GOBLIN_LORD_NODE_ID
    )
    assert failed_boss["winner"] == "enemy"
    assert failed_boss["battle_end_capture"] == (
        "Battle.submit_before_session_finalization"
    )
    assert failed_boss["battle_end"]["player"]["hp"] == 0
    assert failed_boss["battle_end"]["player"]["mana"] < failed_boss[
        "battle_start"
    ]["player"]["mana"]["current"]
    assert failed_boss["state_after"]["health"] == failed_boss["state_before"]["health"]
    assert failed_boss["state_after"]["mana"] == failed_boss["state_before"]["mana"]
    assert failed_boss["retry_available"] is True
    metrics = diagnostic.summarize([scenario])["journeys"][0]
    assert metrics["player_mana_spent_by_move"]["Hollowstring Trine"] > 0
    assert "Starless Meridian Obsequy" not in metrics["player_mana_spent_by_move"]
    assert metrics["player_super_spent_by_move"]["Starless Meridian Obsequy"] > 0
    assert "Black Banner Flame" not in metrics["player_mana_spent_by_move"]
    assert metrics["enemy_mana_spent_by_move"]["Black Banner Flame"] > 0
    assert metrics["unclassified_resource_spent_by_move"] == {}
