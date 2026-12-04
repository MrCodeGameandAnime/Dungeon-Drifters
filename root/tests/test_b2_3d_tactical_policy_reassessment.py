import random
from types import SimpleNamespace

import b2_3d_tactical_policy_reassessment as study
from app.combat.battle import Battle
from app.combat.move import ResourceType
from app.content.catalog import create_drifter, create_enemy_state
from app.commands.battle import ActionIntent
from app.presentation.battle_models import InteractionPhase
from app.player.player_state import PlayerState


def _battle(drifter_id, enemy_ids=("goblin",), *, seed=9):
    player = PlayerState(create_drifter(drifter_id))
    enemies = [create_enemy_state(enemy_id) for enemy_id in enemy_ids]
    return Battle(
        player,
        enemies,
        rng=random.Random(seed),
        defer_start=True,
    )


def _moves(*names):
    return tuple(
        SimpleNamespace(selection_key=name, enabled=True)
        for name in names
    )


def test_free_accurate_finisher_beats_unnecessary_mana_spend():
    battle = _battle("zhaivra")
    battle.enemies[0].health.current = 1

    selected, alternatives = study.choose_move(
        battle,
        _moves("Mournpoint Verdict", "Hollowstring Trine"),
    )

    assert selected["move"] == "Mournpoint Verdict"
    assert selected["target_id"] == "enemy_1"
    assert alternatives[0]["move"] == selected["move"]
    assert alternatives[0]["score"] >= alternatives[1]["score"]


def test_branoc_does_not_brace_when_an_immediate_elimination_is_available():
    battle = _battle("branoc")
    battle.enemies[0].health.current = 1

    selected, _ = study.choose_move(
        battle,
        _moves("Brace", "Crestgrave Reaping", "Ironwake Dismemberment"),
    )

    assert selected["move"] == "Crestgrave Reaping"
    assert selected["reason"] == "reliable_immediate_elimination"


def test_branoc_can_choose_brace_for_authored_physical_pressure():
    battle = _battle("branoc", ("goblin_warrior", "goblin_warrior"))
    battle.player_state.health.current = 10

    selected, _ = study.choose_move(
        battle,
        _moves("Brace", "Crestgrave Reaping", "Ironwake Dismemberment"),
    )

    assert selected["move"] == "Brace"
    assert "physical" in selected["reason"]


def test_branoc_uses_active_brace_heavy_payoff_instead_of_rebracing():
    battle = _battle("branoc", ("goblin_warrior",))
    actor = battle.player_state
    target = battle.enemies[0]
    battle.combat_state.activate_brace(actor)
    ironwake = next(move for move in actor.combat_moves if move.name == "Ironwake Dismemberment")
    base_damage = study._resolved_damage(actor, target, ironwake, battle, follow_up=0)["on_hit_damage"]
    payoff_damage = study._resolved_damage(actor, target, ironwake, battle)["on_hit_damage"]

    selected, _ = study.choose_move(
        battle,
        _moves("Brace", "Ironwake Dismemberment", "Crestgrave Reaping"),
    )

    assert selected["move"] == "Ironwake Dismemberment"
    assert payoff_damage > base_damage


def test_branoc_does_not_value_brace_for_magical_pressure_alone():
    battle = _battle("branoc", ("goblin_shaman",))

    selected, ranked = study.choose_move(
        battle,
        _moves("Brace", "Ironwake Dismemberment"),
    )
    brace = next(row for row in ranked if row["move"] == "Brace")

    assert selected["move"] == "Ironwake Dismemberment"
    assert brace["score_components"]["physical_pressure"] < brace["score_components"]["magical_pressure"]


def test_azh_frost_policy_has_no_cast_budget_and_finishes_pending_control():
    battle = _battle("azhvielle", ("goblin_warrior",))
    enemy = battle.enemies[0]
    battle.combat_state.apply_frost_charge(battle.player_state, enemy)
    battle.combat_state.apply_frost_charge(battle.player_state, enemy)

    selected, _ = study.choose_move(
        battle,
        _moves("Mournglass Bloom", "Scepter Sweep", "Gloamweight Sepulcher"),
    )

    assert selected["move"] == "Mournglass Bloom"
    assert selected["reason"] == "complete_frost_control"


def test_azh_fourth_mournglass_choice_is_not_limited_by_historical_cast_count():
    viability = study.viability
    battle = _battle("azhvielle", ("goblin_warrior",))
    enemy = battle.enemies[0]
    battle.combat_state.apply_frost_charge(battle.player_state, enemy)
    battle.combat_state.apply_frost_charge(battle.player_state, enemy)
    view = SimpleNamespace(
        interaction_phase=InteractionPhase.REGULAR_MOVES,
        move_options=_moves("Mournglass Bloom", "Gloamweight Sepulcher", "Scepter Sweep"),
    )

    with study.tactical_policy_scope(100):
        command, decision = viability._choose_input(
            view,
            battle,
            "azhvielle",
            study.STRATEGY_IDS["azhvielle"],
            "tactical_resolved_value",
            "state_aware",
            {"Mournglass Bloom": 3},
        )

    assert command.move_key == "Mournglass Bloom"
    assert decision["candidate"]["reason"] == "complete_frost_control"


def test_azh_frozen_target_gets_no_additional_frost_control_value():
    battle = _battle("azhvielle")
    actor = battle.player_state
    enemy = battle.enemies[0]
    battle.combat_state.apply_frozen(actor, enemy)
    bloom = next(move for move in actor.combat_moves if move.name == "Mournglass Bloom")

    candidate = study.evaluate_move_target(battle, bloom, enemy)

    assert candidate["statuses"]["frozen"] is True
    assert candidate["score_components"]["status_value"] == 0


def test_azh_scepter_sweep_remains_a_legal_free_attack_when_mana_is_empty():
    battle = _battle("azhvielle")
    battle.player_state.mana_resource.current = 0
    battle.enemies[0].health.current = 1

    selected, _ = study.choose_move(battle, _moves("Scepter Sweep"))

    assert selected["move"] == "Scepter Sweep"
    assert selected["reason"] == "reliable_immediate_elimination"


def test_azh_arcane_candidate_accounts_for_authored_overcharge_and_break():
    battle = _battle("azhvielle")
    enemy = battle.enemies[0]
    battle.combat_state.activate_arcane_overcharge(
        battle.player_state,
        broken_target=enemy,
    )

    candidate = study.evaluate_move_target(
        battle,
        battle.player_state.combat_moves[
            next(
                index
                for index, move in enumerate(battle.player_state.combat_moves)
                if move.name == "Gloamweight Sepulcher"
            )
        ],
        enemy,
    )

    assert candidate["arcane_overcharge"] is True
    assert candidate["gravemantle_break"] is True
    assert candidate["estimated_damage"] > 0


def test_azh_arcane_setup_and_payoff_are_both_scored_without_state_mutation():
    battle = _battle("azhvielle", ("goblin_lord",))
    actor = battle.player_state
    enemy = battle.enemies[0]
    rupture = next(move for move in actor.combat_moves if move.mechanic == "gravemantle_rupture")

    setup = study.evaluate_move_target(battle, rupture, enemy)
    battle.combat_state.activate_arcane_overcharge(actor, broken_target=enemy)
    payoff = study.evaluate_move_target(
        battle,
        next(move for move in actor.combat_moves if move.name == "Gloamweight Sepulcher"),
        enemy,
    )

    assert setup["score_components"]["setup_value"] > 0
    assert payoff["arcane_overcharge"] is True
    assert payoff["gravemantle_break"] is True


def test_azh_spell_accounts_for_abandoning_a_different_break_target():
    battle = _battle("azhvielle", ("goblin_lord", "goblin"))
    actor = battle.player_state
    broken_target = battle.enemies[0]
    other_target = battle.enemies[1]
    battle.combat_state.activate_arcane_overcharge(actor, broken_target=broken_target)
    spell = next(move for move in actor.combat_moves if move.name == "Gloamweight Sepulcher")

    on_break_target = study.evaluate_move_target(battle, spell, broken_target)
    away_from_break_target = study.evaluate_move_target(battle, spell, other_target)

    assert on_break_target["score_components"]["unused_arcane_break_value"] == 0
    assert away_from_break_target["score_components"]["unused_arcane_break_value"] > 0
    assert away_from_break_target["reason"] == "preserve_arcane_break_target"


def test_azh_arcane_payoff_keeps_target_specific_break_when_candidates_are_equal():
    battle = _battle("azhvielle", ("goblin_lord", "goblin_lord"))
    actor = battle.player_state
    battle.combat_state.activate_arcane_overcharge(
        actor,
        broken_target=battle.enemies[1],
    )

    selected, _ = study.choose_move(
        battle,
        _moves("Gloamweight Sepulcher"),
    )

    assert selected["target_id"] == "enemy_2"
    assert selected["gravemantle_break"] is True


def test_zhaivra_infusion_selection_uses_effective_authored_status_values():
    battle = _battle("zhaivra", ("goblin_lord",))

    infusion, scores = study.choose_infusion(battle)

    assert infusion == max(
        scores,
        key=lambda kind: scores[kind]["two_action_net_advantage"],
    )
    assert scores["fire"]["status_projection"]["new_damage_per_tick"] > 0
    assert scores["poison"]["status_projection"]["new_damage_per_tick"] > 0
    battle.combat_state.apply_burn(battle.player_state, battle.enemies[0])
    reduced_fire, revised_scores = study.choose_infusion(battle)
    assert revised_scores["fire"]["expected_status_damage"] < scores["fire"]["expected_status_damage"]
    assert revised_scores["poison"]["expected_status_damage"] > revised_scores["fire"]["expected_status_damage"]
    assert reduced_fire == "poison"


def test_zhaivra_does_not_refresh_status_with_more_remaining_value():
    battle = _battle("zhaivra", ("goblin_lord",))
    enemy = battle.enemies[0]
    battle.combat_state.apply_poison(battle.player_state, enemy)
    battle.combat_state.apply_burn(battle.player_state, enemy)

    selected, _ = study.choose_move(
        battle,
        _moves("Infused Barb", "Mournpoint Verdict"),
    )

    assert selected["move"] != "Infused Barb"


def test_emergency_healing_precedes_optional_infusion_preparation():
    battle = _battle("zhaivra", ("goblin_lord",))
    battle.player_state.health.take_damage(battle.player_state.health.current - 2)
    view = SimpleNamespace(
        action_options=(
            SimpleNamespace(intent=ActionIntent.ATTACK, enabled=True),
            SimpleNamespace(intent=ActionIntent.HEAL, enabled=True),
            SimpleNamespace(intent=ActionIntent.DEFEND, enabled=True),
            SimpleNamespace(intent=ActionIntent.ITEMS, enabled=True),
        ),
        super_meter=SimpleNamespace(activation_offered=False),
    )

    intent, decision = study.choose_action(battle, view)

    assert intent is ActionIntent.HEAL
    assert decision["reason"] == "survival_before_preparation"


def test_zhaivra_can_prepare_an_infusion_for_an_ordinary_encounter():
    battle = _battle("zhaivra", ("goblin",))
    view = SimpleNamespace(
        action_options=(
            SimpleNamespace(intent=ActionIntent.ATTACK, enabled=True),
            SimpleNamespace(intent=ActionIntent.ITEMS, enabled=True),
            SimpleNamespace(intent=ActionIntent.DEFEND, enabled=True),
        ),
        super_meter=SimpleNamespace(activation_offered=False),
    )

    intent, decision = study.choose_action(battle, view)

    assert intent is ActionIntent.ITEMS
    assert decision["action"] == "prepare_infusion"
    assert decision["infusion"] in {"fire", "poison"}


def test_zhaivra_retains_defend_during_lord_fight_when_healing_is_unavailable():
    battle = _battle("zhaivra", ("goblin_lord", "goblin", "goblin_warrior"))
    battle.player_state.health.current = 21
    view = SimpleNamespace(
        action_options=(
            SimpleNamespace(intent=ActionIntent.ATTACK, enabled=True),
            SimpleNamespace(intent=ActionIntent.DEFEND, enabled=True),
        ),
        super_meter=SimpleNamespace(activation_offered=False),
    )

    intent, decision = study.choose_action(battle, view)

    assert intent is ActionIntent.DEFEND
    assert decision["reason"] == "defend_prevents_expected_lethal_pressure"


def test_unaffordable_resource_moves_are_omitted_from_legal_offense():
    battle = _battle("joruun")
    battle.player_state.mana_resource.current = 0

    moves = study._best_available_moves(battle, super_only=False)

    assert all(
        battle.player_state.combat_moves[
            next(i for i, move in enumerate(battle.player_state.combat_moves) if move.name == option.selection_key)
        ].resource_type is not ResourceType.MANA
        for option in moves
    )


def test_joruun_selects_partial_and_full_storm_payoff_on_the_setup_target():
    battle = _battle("joruun", ("goblin", "goblin_shaman"))
    _, second = battle.enemies
    battle.combat_state.apply_conductive(battle.player_state, second)
    move, _ = study.choose_move(
        battle,
        _moves("Hydro Whip", "Tempest Surge", "Lightning Palm"),
    )

    assert move["move"] == "Lightning Palm"
    assert move["target_id"] == "enemy_2"
    target, _ = study.choose_target(
        battle,
        SimpleNamespace(target_options=(
            SimpleNamespace(target_id="enemy_1", enabled=True),
            SimpleNamespace(target_id="enemy_2", enabled=True),
        )),
        move,
    )
    assert target == "enemy_2"

    battle.combat_state.apply_turbulence(battle.player_state, second)
    full_storm, _ = study.choose_move(
        battle,
        _moves("Hydro Whip", "Tempest Surge", "Lightning Palm"),
    )
    assert full_storm["move"] == "Lightning Palm"
    assert full_storm["target_id"] == "enemy_2"
    assert full_storm["reason"] == "storm_payoff_on_setup_target"


def test_joruun_avoids_setup_when_a_free_attack_eliminates_the_target():
    battle = _battle("joruun", ("goblin",))
    battle.enemies[0].health.current = 1

    selected, _ = study.choose_move(
        battle,
        _moves("Bring the Horse to Water", "Hydro Whip", "Tempest Surge", "Lightning Palm"),
    )

    assert selected["move"] == "Bring the Horse to Water"
    assert selected["reason"] == "reliable_immediate_elimination"


def test_joruun_uses_conductive_setup_for_stun_payoff_when_target_can_survive():
    battle = _battle("joruun", ("goblin_shaman",))
    target = battle.enemies[0]
    battle.combat_state.apply_conductive(battle.player_state, target)

    selected, _ = study.choose_move(
        battle,
        _moves("Bring the Horse to Water", "Tempest Surge", "Lightning Palm"),
    )
    target_id, _ = study.choose_target(
        battle,
        SimpleNamespace(target_options=(SimpleNamespace(target_id="enemy_1", enabled=True),)),
        selected,
    )

    assert selected["move"] == "Lightning Palm"
    assert selected["target_id"] == target_id == "enemy_1"
    assert selected["reason"] == "storm_payoff_on_setup_target"
    assert selected["score_components"]["setup_value"] > 0


def test_joruun_storm_sequence_score_does_not_charge_setup_mana_twice():
    battle = _battle("joruun", ("goblin_shaman",))
    target = battle.enemies[0]
    battle.combat_state.apply_conductive(battle.player_state, target)
    setup_move = next(move for move in battle.player_state.combat_moves if move.name == "Tempest Surge")
    candidate = study.evaluate_move_target(battle, setup_move, target)
    sequence = study._storm_sequence_score(
        battle,
        setup_move,
        target,
        candidate["expected_damage"],
        candidate["hit_percent"],
    )

    assert sequence is not None
    assert candidate["reason"] == "storm_setup_same_target"
    assert abs(candidate["score"] - sequence) < 0.00001


def test_joruun_does_not_project_an_unaffordable_storm_payoff():
    battle = _battle("joruun", ("goblin_shaman",))
    target = battle.enemies[0]
    battle.combat_state.apply_conductive(battle.player_state, target)
    battle.player_state.mana_resource.current = 6
    setup_move = next(move for move in battle.player_state.combat_moves if move.name == "Tempest Surge")
    current_damage = study._resolved_damage(
        battle.player_state,
        target,
        setup_move,
        battle,
    )

    sequence = study._storm_sequence_score(
        battle,
        setup_move,
        target,
        current_damage["expected_damage"],
        current_damage["hit_percent"],
    )

    assert sequence is None


def test_available_super_is_selected_when_its_resolved_value_is_higher():
    battle = _battle("azhvielle", ("goblin_lord",))
    battle.player_state.super_resource.current = battle.player_state.super_resource.maximum
    view = SimpleNamespace(
        action_options=(
            SimpleNamespace(intent=ActionIntent.ATTACK, enabled=True),
            SimpleNamespace(intent=ActionIntent.SUPER, enabled=True),
        ),
        super_meter=SimpleNamespace(activation_offered=True),
    )

    intent, decision = study.choose_action(battle, view)

    assert intent is ActionIntent.SUPER
    assert decision["reason"] == "offered_super_has_highest_expected_tactical_value"


def test_tactical_evaluation_is_deterministic_and_does_not_mutate_or_roll_rng():
    battle = _battle("joruun", ("goblin", "goblin_shaman"), seed=77)
    rng_before = battle.rng.getstate()
    player_before = battle.player_state.snapshot()
    enemy_before = tuple(enemy.health.current for enemy in battle.enemies)
    status_state = battle.combat_state._status_state
    status_before = {
        name: tuple(value) if isinstance(value, (list, tuple)) else value
        for name, value in vars(status_state).items()
    }
    options = _moves("Bring the Horse to Water", "Hydro Whip", "Tempest Surge", "Lightning Palm")

    first, _ = study.choose_move(battle, options)
    second, _ = study.choose_move(battle, options)

    assert first == second
    assert battle.rng.getstate() == rng_before
    assert battle.player_state.snapshot() == player_before
    assert tuple(enemy.health.current for enemy in battle.enemies) == enemy_before
    assert {
        name: tuple(value) if isinstance(value, (list, tuple)) else value
        for name, value in vars(status_state).items()
    } == status_before


def test_negative_critical_chance_is_zero_probability_not_negative_damage():
    battle = _battle("joruun")
    actor = battle.player_state
    target = battle.enemies[0]
    move = next(move for move in actor.combat_moves if move.name == "Bring the Horse to Water")

    estimate = study._resolved_damage(actor, target, move, battle)

    assert estimate["critical_percent"] < 0
    assert estimate["expected_damage"] == estimate["on_hit_damage"] * estimate["hit_percent"] / 100


def test_policy_injection_restores_historical_globals_after_failure():
    viability = study.viability
    pressure = study.encounter_pressure

    original_input = viability._choose_input
    original_strategies = {key: viability.STRATEGIES[key] for key in study.DRIFTER_IDS}
    original_plans = {key: pressure.CHARACTER_PLANS[key] for key in study.DRIFTER_IDS}

    try:
        with study.tactical_policy_scope():
            assert viability._choose_input is not original_input
            raise RuntimeError("scope cleanup probe")
    except RuntimeError as error:
        assert str(error) == "scope cleanup probe"

    assert viability._choose_input is original_input
    assert {key: viability.STRATEGIES[key] for key in study.DRIFTER_IDS} == original_strategies
    assert {key: pressure.CHARACTER_PLANS[key] for key in study.DRIFTER_IDS} == original_plans


def test_campaign_summary_keeps_damage_and_status_totals_from_encounter_metrics():
    scenario = {
        "drifter_id": "branoc",
        "damage_percent": 65,
        "seed": 20261201,
        "hub_arrived": True,
        "defeats": 0,
        "stop_reason": "hub_reached",
        "first_recruitment": {"affordable": True},
        "battle_metrics": [
            {
                "node_id": "surface_goblin_lord",
                "winner": "player",
                "combat_metrics": {
                    "enemy_action_phases": 2,
                    "enemy_actions": 3,
                    "damage_received": 7,
                    "player_attack_actions": 2,
                    "damage_per_player_attack_action": 11.5,
                    "damage_per_enemy_action": 3.5,
                    "actions_to_first_enemy_defeat": 2,
                },
                "damage_dealt": 23,
                "player_attack_damage": 23,
                "player_actions": 1,
                "first_enemy_defeat_attack_actions": 2,
                "healing_amount": 4,
                "mana_spent": 5,
                "mana_depletion_events": 0,
                "insufficient_mana_events": 0,
                "healing_actions": 1,
                "mana_potion_actions": 0,
                "healing_potion_actions": 0,
                "super_actions": 0,
                "super_damage": 0,
                "defend_actions": 1,
                "preparation_actions": 0,
                "infusion_selections": {},
                "burn_tick_damage": 0,
                "poison_tick_damage": 0,
                "frostbite_tick_damage": 0,
                "enemy_action_opportunities_prevented_by_frost": 0,
                "outcome_hp": 20,
                "outcome_mana": 10,
                "move_counts": {"Ironwake Dismemberment": 1},
                "status_outcomes": {"frozen_triggered": 2},
                "damage_events_by_move": {"Ironwake Dismemberment": 1},
                "damage_by_move": {"Ironwake Dismemberment": 23},
                "mana_spent_by_move": {"Ironwake Dismemberment": 5},
                "commands": [{"action": "attack", "move": "Ironwake Dismemberment"}],
            }
        ],
    }

    summary = next(
        row for row in study.summarize([scenario])
        if row["drifter_id"] == "branoc" and row["damage_percent"] == 65
    )

    assert summary["player_damage_dealt"] == 23
    assert summary["enemy_hp_removed"] == 23
    assert summary["damage_received"] == 7
    assert summary["enemy_action_phases"] == 2
    assert summary["enemy_actions"] == 3
    assert summary["player_attack_actions"] == 2
    assert summary["damage_per_player_attack_action"] == 11.5
    assert summary["damage_per_player_action"] == 23
    assert summary["healing_amount"] == 4
    assert summary["first_enemy_defeat_attack_actions"] == [2]
    assert summary["status_outcomes"] == {"frozen_triggered": 2}
    assert summary["damage_by_move"] == {"Ironwake Dismemberment": 23}


def test_historical_comparison_uses_only_exact_seed_and_condition_matches():
    current = [
        {
            "case_id": "current-azh-65",
            "drifter_id": "azhvielle",
            "damage_percent": 65,
            "seed": 20261201,
            "hub_arrived": True,
            "defeats": 2,
            "stop_reason": "hub_reached",
            "first_recruitment": {"affordable": True},
            "battle_metrics": [{
                "mana_spent": 20,
                "healing_actions": 1,
                "combat_metrics": {"damage_received": 9},
            }],
        },
        {
            "case_id": "current-branoc-75",
            "drifter_id": "branoc",
            "damage_percent": 75,
            "seed": 20261202,
            "hub_arrived": False,
            "defeats": 3,
            "stop_reason": "retry_cap:surface_goblin_lord",
            "first_recruitment": {"affordable": False},
            "battle_metrics": [{
                "mana_spent": 0,
                "healing_actions": 2,
                "combat_metrics": {"damage_received": 30},
            }],
        },
    ]
    b2_3c = [
        {
            "profile_id": "moderate",
            "surface_damage_percent": 65,
            "seed": 20261201,
            "case_id": "wrong-profile",
        },
        {
            "profile_id": "control",
            "surface_damage_percent": 65,
            "seed": 20261201,
            "case_id": "matched-control",
            "strategy_id": "historical-azh-policy",
            "hub_arrived": True,
            "defeats": 1,
            "stop_reason": "hub_reached",
            "mana_spent": 24,
            "healing_actions": 2,
            "primary_frost_applications": 3,
            "primary_frost_triggers": 1,
            "frozen_enemies_peak": 1,
            "end_resources": {"hp": {"current": 30}, "mana": {"current": 12}},
        },
    ]
    b2_2g = [
        {
            "case_group": "sensitivity",
            "drifter_id": "branoc",
            "surface_damage_percent": 75,
            "surface_enemy_hp_percent": 100,
            "surface_momentum_enabled": False,
            "mana_cost_profile": "current",
            "advancement_policy": "skills_first",
            "growth_profile": "balanced",
            "seed": 20261202,
            "case_id": "wrong-group",
        },
        {
            "case_group": "core",
            "drifter_id": "branoc",
            "surface_damage_percent": 75,
            "surface_enemy_hp_percent": 100,
            "surface_momentum_enabled": False,
            "mana_cost_profile": "current",
            "advancement_policy": "skills_first",
            "growth_profile": "balanced",
            "seed": 20261202,
            "case_id": "matched-core",
            "strategy_id": "historical-branoc-policy",
            "hub_access": False,
            "total_defeats": 8,
            "stop_reason": "retry_cap:surface_goblin_lord",
            "recruitment_affordable": False,
            "healing_actions": 4,
            "healing_amount": 28,
            "enemy_damage_received": 40,
            "ending_hp": {"current": 1},
            "ending_mana": {"current": 0},
        },
    ]

    comparisons = study.matched_historical_comparisons(current, b2_3c, b2_2g)

    assert comparisons[0]["reference"] == "B2.3C single-target Control"
    assert comparisons[0]["reference_case_id"] == "matched-control"
    assert comparisons[0]["prior"]["mana_spent"] == 24
    assert comparisons[1]["reference"] == "B2.2G matched core scenario"
    assert comparisons[1]["reference_case_id"] == "matched-core"
    assert comparisons[1]["prior"]["hub_arrived"] is False
    assert "not an isolated causal estimate" in comparisons[1]["interpretation"]


def test_scenario_metrics_supplies_battle_outcome_to_reused_enrichment(monkeypatch):
    observed = {}

    def enrich(bridge, captured_battles):
        observed["winner"] = bridge["battle_metrics"][0]["winner"]
        row = bridge["battle_metrics"][0]
        row.update({
            "elimination": {"total_net_hp_removed_from_enemy_snapshots": 5, "enemies": []},
            "hp_at_outcome": 17,
            "mana_at_outcome": 8,
            "mana_spent_from_commands": 3,
            "mana_depletion_events": 0,
            "insufficient_mana_events": 0,
            "enemy_action_opportunities_prevented_by_frost": 0,
        })

    monkeypatch.setattr(study.azh_study, "enrich_scenario", enrich)
    battle = {
        "node_id": "surface_goblin_solo",
        "encounter_id": "surface_goblin_solo",
        "attempt": 1,
        "winner": "player",
        "turns": [{
            "commands": [
                {"action": "attack"},
                {"move": "Witchlight Bolt", "target_id": "enemy_1"},
                {"target": "enemy_1"},
            ],
            "events": [
                {
                    "actor": "Azhvielle",
                    "target": "Goblin",
                    "type": "damage",
                    "amount": 5,
                    "action": "Witchlight Bolt",
                    "mana_spent": 2,
                    "outcomes": [],
                },
                {
                    "actor": "Goblin",
                    "target": "Goblin",
                    "type": "status",
                    "amount": 0,
                    "outcomes": [{"type": "burn_tick", "amount": 6}],
                },
            ],
            "before": {"player": {"mana": 10}, "enemies": [{"hp": 10}]},
            "after": {"player": {"mana": 8}, "enemies": [{"hp": 5}]},
        }],
        "battle_start": {
            "enemy_labels": ["Goblin"],
            "enemies": [{"name": "Goblin", "hp": {"current": 10}}],
        },
        "driver_start": {"opening_events": []},
        "advancement_at_entry": {"level": 1, "growth_points": 0, "attributes": {}, "purchased_stat_points": {}, "active_skill_ids": [], "passive_skill_ids": []},
        "state_before": {"health": {"current": 20, "maximum": 20}, "mana": {"current": 10, "maximum": 10}},
        "state_after": {"health": {"current": 17, "maximum": 20}, "mana": {"current": 8, "maximum": 10}},
    }

    metrics = study._scenario_metrics({"battles": [battle]}, [object()])

    assert observed["winner"] == "player"
    assert metrics[0]["damage_dealt"] == 5
    assert metrics[0]["player_actions"] == 1
    assert metrics[0]["player_attack_damage"] == 5
    assert metrics[0]["mana_spent_by_move"] == {"Witchlight Bolt": 2}
    assert metrics[0]["burn_tick_damage"] == 6
    assert metrics[0]["outcome_hp"] == 17
    assert metrics[0]["outcome_mana"] == 8
