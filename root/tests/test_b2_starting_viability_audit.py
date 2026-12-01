from types import SimpleNamespace

import importlib.util
import sys
from pathlib import Path


TOOL_PATH = Path(__file__).parents[1] / "tools" / "b2_starting_viability_audit.py"
SPEC = importlib.util.spec_from_file_location(
    "b2_starting_viability_audit",
    TOOL_PATH,
)
b2_starting_viability_audit = importlib.util.module_from_spec(SPEC)
sys.modules["b2_starting_viability_audit"] = b2_starting_viability_audit
SPEC.loader.exec_module(b2_starting_viability_audit)


def _battle(drifter_id, *, conductive=(), turbulence=(), frost=()):
    frost = frost or {}
    actor = SimpleNamespace(
        drifter_id=drifter_id,
        combat_moves=(),
        character_run_state=SimpleNamespace(prepared_infusion=lambda: None),
    )
    enemies = [
        SimpleNamespace(
            archetype_id=archetype_id,
            display_name=archetype_id.replace("_", " ").title(),
            health=SimpleNamespace(current=hp),
            is_alive=lambda: True,
        )
        for archetype_id, hp in (
            ("goblin", 60),
            ("goblin_shaman", 65),
        )
    ]
    state = SimpleNamespace(
        conductive_active=lambda source, target: target in conductive,
        turbulence_active=lambda source, target: target in turbulence,
        frost_charge_count=lambda source, target: next(
            (count for candidate, count in frost.items() if candidate is target),
            0,
        ),
        frozen_active=lambda target: False,
        arcane_overcharge_active=lambda source: False,
        poison_active=lambda target: False,
        burn_active=lambda target: False,
    )
    return SimpleNamespace(player_state=actor, enemies=enemies, combat_state=state)


def _options(*names):
    return SimpleNamespace(
        move_options=tuple(
            SimpleNamespace(selection_key=name, enabled=True) for name in names
        )
    )


def test_joruun_single_setup_policy_uses_turbulence_then_lightning_payoff():
    battle = _battle("joruun")

    assert b2_starting_viability_audit.choose_strategy_move(
        "joruun", "storm_single", battle, _options("Tempest Surge", "Lightning Palm")
    ) == "Tempest Surge"

    battle.combat_state.turbulence_active = lambda source, target: True
    assert b2_starting_viability_audit.choose_strategy_move(
        "joruun", "storm_single", battle, _options("Tempest Surge", "Lightning Palm")
    ) == "Lightning Palm"


def test_branoc_brace_policy_sets_up_defense_and_ironwake_follow_up():
    from app.combat.move import ResourceType

    battle = _battle("branoc")
    battle.player_state.combat_moves = (
        SimpleNamespace(
            name="Brace",
            mechanic="brace",
            resource_type=ResourceType.MANA,
            resource_cost=5,
            power=0,
            accuracy=100,
        ),
        SimpleNamespace(
            name="Ironwake Dismemberment",
            mechanic="heavy_attack",
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=14,
            accuracy=82,
        ),
    )
    battle.combat_state.brace_incoming_protection_active = lambda actor: False
    battle.combat_state.brace_follow_up_damage_bonus_percent = lambda actor, mechanic: 0

    assert b2_starting_viability_audit.choose_strategy_move(
        "branoc",
        "brace_ironwake",
        battle,
        _options("Brace", "Ironwake Dismemberment"),
    ) == "Brace"

    battle.combat_state.brace_incoming_protection_active = lambda actor: True
    battle.combat_state.brace_follow_up_damage_bonus_percent = lambda actor, mechanic: (
        30 if mechanic == "heavy_attack" else 0
    )
    assert b2_starting_viability_audit.choose_strategy_move(
        "branoc",
        "brace_ironwake",
        battle,
        _options("Brace", "Ironwake Dismemberment"),
    ) == "Ironwake Dismemberment"


def test_joruun_full_storm_policy_builds_both_statuses_before_payoff():
    battle = _battle("joruun")
    choices = lambda: b2_starting_viability_audit.choose_strategy_move(
        "joruun",
        "storm_full",
        battle,
        _options("Hydro Whip", "Tempest Surge", "Lightning Palm"),
    )

    assert choices() == "Hydro Whip"
    battle.combat_state.conductive_active = lambda source, target: True
    assert choices() == "Tempest Surge"
    battle.combat_state.turbulence_active = lambda source, target: True
    assert choices() == "Lightning Palm"


def test_azh_vielle_freeze_policy_selects_authored_frost_move():
    battle = _battle("azhvielle")

    assert b2_starting_viability_audit.choose_strategy_move(
        "azhvielle",
        "freeze_control",
        battle,
        _options("Mournglass Bloom", "Gloamweight Sepulcher"),
    ) == "Mournglass Bloom"


def test_azh_freeze_cycle_builds_control_then_uses_a_frozen_window():
    from app.combat.move import ResourceType

    battle = _battle("azhvielle")
    frozen_target = battle.enemies[0]
    battle.player_state.combat_moves = (
        SimpleNamespace(
            name="Mournglass Bloom",
            mechanic="frost_attack",
            resource_type=ResourceType.MANA,
            resource_cost=6,
            power=12,
            accuracy=90,
        ),
        SimpleNamespace(
            name="Witchlight Bolt",
            mechanic=None,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=9,
            accuracy=100,
        ),
    )
    battle.combat_state.frost_charge_count = lambda source, target: (
        3 if target is frozen_target else 0
    )
    battle.combat_state.frozen_active = lambda target: target is frozen_target

    assert b2_starting_viability_audit.choose_strategy_move(
        "azhvielle",
        "freeze_cycle",
        battle,
        _options("Mournglass Bloom", "Witchlight Bolt"),
    ) == "Witchlight Bolt"

    battle.combat_state.frozen_active = lambda _target: False
    battle.combat_state.frost_charge_count = lambda source, target: (
        2 if target is frozen_target else 0
    )
    assert b2_starting_viability_audit.choose_strategy_move(
        "azhvielle",
        "freeze_cycle",
        battle,
        _options("Mournglass Bloom", "Witchlight Bolt"),
    ) == "Mournglass Bloom"


def test_azh_freeze_cycle_switches_off_a_frozen_boss_to_remove_an_add():
    battle = _battle("azhvielle")
    boss, add = battle.enemies
    boss.archetype_id = "goblin_lord"
    add.archetype_id = "goblin_warrior"
    battle.combat_state.frozen_active = lambda target: target is boss
    view = SimpleNamespace(
        target_options=(
            SimpleNamespace(target_id="enemy_1", enabled=True),
            SimpleNamespace(target_id="enemy_2", enabled=True),
        )
    )

    assert b2_starting_viability_audit.choose_strategy_target(
        battle,
        view,
        "freeze_cycle",
        "boss_lord_first",
    ) == "enemy_2"

    battle.combat_state.frost_charge_count = lambda source, target: (
        2 if target is add else 0
    )
    assert b2_starting_viability_audit.choose_strategy_target(
        battle,
        view,
        "freeze_cycle",
        "boss_lord_first",
    ) == "enemy_2"


def test_azhvielles_budgeted_frost_policy_reserves_mana_after_three_casts():
    from app.combat.move import ResourceType

    battle = _battle("azhvielle")
    battle.player_state.combat_moves = (
        SimpleNamespace(name="Mournglass Bloom", mechanic="frost_attack", is_spell=True, resource_type=ResourceType.MANA, power=12, accuracy=90),
        SimpleNamespace(name="Scepter Sweep", mechanic=None, is_spell=False, resource_type=ResourceType.NONE, power=6, accuracy=95),
    )
    options = _options("Mournglass Bloom", "Scepter Sweep")

    assert b2_starting_viability_audit.choose_strategy_move(
        "azhvielle", "freeze_budgeted", battle, options, move_counts={}
    ) == "Mournglass Bloom"
    assert b2_starting_viability_audit.choose_strategy_move(
        "azhvielle", "freeze_budgeted", battle, options, move_counts={"Mournglass Bloom": 3}
    ) == "Scepter Sweep"


def test_zhaivra_prepared_strategy_selects_authored_infused_shot():
    battle = _battle("zhaivra")
    battle.player_state.character_run_state.prepared_infusion = lambda: "poison"

    assert b2_starting_viability_audit.choose_strategy_move(
        "zhaivra",
        "prepared_poison",
        battle,
        _options("Infused Barb", "Hollowstring Trine"),
    ) == "Infused Barb"


def test_threat_targeting_prefers_shaman_to_ordinary_goblin():
    battle = _battle("zhaivra")
    view = SimpleNamespace(
        target_options=(
            SimpleNamespace(target_id="enemy_1", enabled=True),
            SimpleNamespace(target_id="enemy_2", enabled=True),
        )
    )

    assert b2_starting_viability_audit.choose_strategy_target(
        battle, view, "threat_first"
    ) == "enemy_2"


def test_zhaivra_prepared_strategy_focuses_damage_instead_of_splitting_targets():
    battle = _battle("zhaivra")
    battle.enemies[0].archetype_id = "goblin_warrior"
    battle.enemies[0].health.current = 35
    battle.enemies[1].archetype_id = "goblin_warrior"
    battle.enemies[1].health.current = 68
    view = SimpleNamespace(
        target_options=(
            SimpleNamespace(target_id="enemy_1", enabled=True),
            SimpleNamespace(target_id="enemy_2", enabled=True),
        )
    )

    assert b2_starting_viability_audit.choose_strategy_target(
        battle, view, "prepared_poison"
    ) == "enemy_1"


def test_zhaivra_keeps_focusing_the_enemy_already_burning():
    battle = _battle("zhaivra")
    battle.enemies[0].archetype_id = "goblin_warrior"
    battle.enemies[0].health.current = 70
    battle.enemies[1].archetype_id = "goblin_warrior"
    battle.enemies[1].health.current = 40
    battle.combat_state.burn_active = lambda target: target is battle.enemies[0]
    view = SimpleNamespace(
        target_options=(
            SimpleNamespace(target_id="enemy_1", enabled=True),
            SimpleNamespace(target_id="enemy_2", enabled=True),
        )
    )

    assert b2_starting_viability_audit.choose_strategy_target(
        battle, view, "prepared_fire"
    ) == "enemy_1"


def test_boss_target_search_can_compare_adds_first_and_lord_first():
    battle = _battle("branoc")
    battle.enemies[0].health.current = 60
    battle.enemies[1].archetype_id = "goblin_lord"
    battle.enemies[1].health.current = 220
    view = SimpleNamespace(
        target_options=(
            SimpleNamespace(target_id="enemy_1", enabled=True),
            SimpleNamespace(target_id="enemy_2", enabled=True),
        )
    )

    assert b2_starting_viability_audit.choose_strategy_target(
        battle, view, "reference", "boss_adds_first"
    ) == "enemy_1"
    assert b2_starting_viability_audit.choose_strategy_target(
        battle, view, "reference", "boss_lord_first"
    ) == "enemy_2"


def test_surface_boss_counterfactual_compositions_are_test_only_and_exact():
    enemies = [
        SimpleNamespace(archetype_id="goblin_lord"),
        SimpleNamespace(archetype_id="goblin"),
        SimpleNamespace(archetype_id="goblin_warrior"),
    ]

    assert [enemy.archetype_id for enemy in b2_starting_viability_audit._counterfactual_boss_enemies(enemies, "authored")] == [
        "goblin_lord", "goblin", "goblin_warrior"
    ]
    assert [enemy.archetype_id for enemy in b2_starting_viability_audit._counterfactual_boss_enemies(enemies, "lord_plus_goblin")] == [
        "goblin_lord", "goblin"
    ]
    assert [enemy.archetype_id for enemy in b2_starting_viability_audit._counterfactual_boss_enemies(enemies, "lord_plus_warrior")] == [
        "goblin_lord", "goblin_warrior"
    ]
    assert [enemy.archetype_id for enemy in b2_starting_viability_audit._counterfactual_boss_enemies(enemies, "lord_only")] == [
        "goblin_lord"
    ]


def test_surface_encounter_override_replaces_only_requested_enemy_states():
    from app.content.catalog import create_enemy_state

    authored = (
        create_enemy_state("goblin_warrior"),
        create_enemy_state("goblin_warrior"),
    )

    adjusted = b2_starting_viability_audit._counterfactual_encounter_enemies(
        authored,
        ("goblin", "goblin_warrior"),
    )

    assert tuple(enemy.archetype_id for enemy in adjusted) == (
        "goblin",
        "goblin_warrior",
    )
    assert adjusted[1] is authored[1]
    assert adjusted[0] is not authored[0]
    assert tuple(enemy.archetype_id for enemy in authored) == (
        "goblin_warrior",
        "goblin_warrior",
    )
    assert adjusted[0].tier == authored[0].tier


def test_surface_lord_counterfactual_removes_only_the_authored_warrior():
    from app.content.catalog import create_enemy_state

    authored = (
        create_enemy_state("goblin_lord"),
        create_enemy_state("goblin"),
        create_enemy_state("goblin_warrior"),
    )

    adjusted = b2_starting_viability_audit._counterfactual_encounter_enemies(
        authored,
        ("goblin_lord", "goblin"),
    )

    assert tuple(enemy.archetype_id for enemy in adjusted) == (
        "goblin_lord",
        "goblin",
    )
    assert adjusted == authored[:2]
    assert adjusted[0] is authored[0]
    assert adjusted[1] is authored[1]
    assert tuple(enemy.archetype_id for enemy in authored) == (
        "goblin_lord",
        "goblin",
        "goblin_warrior",
    )


def test_viability_study_uses_authored_character_specific_plans(monkeypatch, tmp_path):
    calls = []

    def run_scenario(drifter_id, strategy_id, **kwargs):
        calls.append((drifter_id, strategy_id, kwargs))
        return {"drifter_id": drifter_id, "seed": kwargs["seed"]}

    monkeypatch.setattr(
        b2_starting_viability_audit,
        "run_surface_viability_scenario",
        run_scenario,
    )
    result = b2_starting_viability_audit.run_character_viability_study(
        seeds=(101, 202),
        compositions=("authored",),
        advancement_policy="attributes_first_balanced",
        surface_relic="vitality",
        storage_root=tmp_path,
    )

    assert len(calls) == 8
    assert calls[0][0:2] == ("branoc", "reference")
    assert calls[2][0:2] == ("azhvielle", "freeze_budgeted")
    assert calls[2][2]["target_policy"] == "boss_adds_first"
    assert calls[0][2]["advancement_policy"] == "attributes_first_balanced"
    assert calls[0][2]["surface_relic"] == "vitality"
    assert calls[4][0:2] == ("zhaivra", "prepared_poison")
    assert calls[6][0:2] == ("joruun", "storm_full")
    assert calls[6][2]["target_policy"] == "boss_lord_first"
    assert result["runtime"].startswith("authoritative Python")


def test_policy_grid_records_authoritative_encounter_and_decision_summaries(monkeypatch, tmp_path):
    calls = []

    def run_scenario(drifter_id, strategy_id, **kwargs):
        calls.append((drifter_id, strategy_id, kwargs))
        return {
            "scenario_id": "scenario-{}".format(kwargs["seed"]),
            "drifter_id": drifter_id,
            "strategy_id": strategy_id,
            "seed": kwargs["seed"],
            "growth_profile": kwargs["growth_profile"],
            "target_policy": kwargs["target_policy"],
            "action_policy": kwargs["action_policy"],
            "boss_composition": kwargs["boss_composition"],
            "stop_reason": "retry_cap:surface_goblin_pair",
            "start_member": {"level": 1, "hp": {"current": 91, "maximum": 91}},
            "end_member": {"level": 2, "hp": {"current": 68, "maximum": 100}},
            "rests": [],
            "progression_events": [{"type": "stat_increase", "stat": "constitution"}],
            "battles": [
                {
                    "node_id": "surface_goblin_pair",
                    "encounter_id": "surface-goblins",
                    "attempt": 1,
                    "winner": "enemy",
                        "battle_start": {
                            "player": {"level": 2, "hp": {"current": 100, "maximum": 100}},
                            "enemies": [{"archetype_id": "goblin", "hp": {"current": 60, "maximum": 60}}],
                        },
                        "driver_start": {
                        "player": {"level": 2, "hp": {"current": 100, "maximum": 100}},
                        "enemies": [{"archetype_id": "goblin", "hp": {"current": 60, "maximum": 60}}],
                            "opening_events": [],
                    },
                    "state_before": {"level": 2, "health": {"current": 100, "maximum": 100}, "mana": {"current": 42, "maximum": 56}},
                    "state_after": {"level": 2, "health": {"current": 100, "maximum": 100}, "mana": {"current": 42, "maximum": 56}},
                    "xp_delta": 0,
                    "gold_delta": 0,
                    "retry_available": True,
                    "retry_restored_entry_resources": True,
                    "turns": [{"commands": [{"action": "attack"}, {"move": "Mournglass Bloom"}, {"target": "enemy_1"}]}],
                }
            ],
        }

    monkeypatch.setattr(
        b2_starting_viability_audit,
        "run_surface_viability_scenario",
        run_scenario,
    )
    cases = ({
        "case_id": "azh-control-constitution",
        "drifter_id": "azhvielle",
        "strategy_id": "freeze_control",
        "growth_profile": "constitution_first",
        "target_policy": "boss_adds_first",
        "action_policy": "boss_pressure",
        "boss_composition": "authored",
    },)

    result = b2_starting_viability_audit.run_strategy_grid(
        cases=cases,
        seeds=(11, 22),
        max_failures_per_encounter=4,
        storage_root=tmp_path,
    )

    assert len(calls) == 2
    assert calls[0][0:2] == ("azhvielle", "freeze_control")
    assert calls[0][2]["growth_profile"] == "constitution_first"
    assert calls[0][2]["target_policy"] == "boss_adds_first"
    assert calls[0][2]["action_policy"] == "boss_pressure"
    assert calls[0][2]["max_failures_per_encounter"] == 4
    assert calls[0][2]["storage_root"] != calls[1][2]["storage_root"]
    assert result["baseline_sha"] == b2_starting_viability_audit.BASELINE_SHA
    assert len(result["results"]) == 2
    encounter = result["results"][0]["encounters"][0]
    assert encounter["node_id"] == "surface_goblin_pair"
    assert encounter["enemy_composition"][0]["archetype_id"] == "goblin"
    assert encounter["attempts"][0]["retry_restored_entry_resources"]
    assert encounter["attempts"][0]["decision_counts"] == {
        "action=attack": 1,
        "move=Mournglass Bloom": 1,
        "target=enemy_1": 1,
    }


def test_actual_surface_defeat_restores_entry_resources_for_retry(tmp_path):
    result = b2_starting_viability_audit.run_surface_viability_scenario(
        "azhvielle",
        "freeze_budgeted",
        seed=20261201,
        max_failures_per_encounter=8,
        storage_root=tmp_path,
    )

    loss_index = next(
        index
        for index, battle in enumerate(result["battles"])
        if battle["winner"] == "enemy" and battle["retry_available"]
    )
    loss = result["battles"][loss_index]
    retry = next(
        battle
        for battle in result["battles"][loss_index + 1 :]
        if battle["node_id"] == loss["node_id"]
    )

    assert loss["xp_delta"] == 0
    assert loss["gold_delta"] == 0
    assert loss["retry_restored_entry_resources"]
    assert loss["state_after"]["health"] == loss["state_before"]["health"]
    assert loss["state_after"]["mana"] == loss["state_before"]["mana"]
    assert retry["attempt"] == loss["attempt"] + 1
    assert retry["state_before"]["health"] == loss["state_before"]["health"]
    assert retry["state_before"]["mana"] == loss["state_before"]["mana"]
    assert loss["battle_start"]["player"]["hp"] == loss["state_before"]["health"]
    assert loss["driver_start"]["player"]["hp"]["current"] < loss["battle_start"]["player"]["hp"]["current"]
    assert any(
        event["actor"] is not None and event["actor"].startswith("Goblin")
        for event in loss["driver_start"]["opening_events"]
    )


def test_opening_initiative_defeat_is_recorded_without_a_player_command(tmp_path):
    result = b2_starting_viability_audit.run_surface_viability_scenario(
        "zhaivra",
        "prepared_poison",
        seed=20261202,
        growth_profile="specialist",
        target_policy="boss_adds_first",
        action_policy="pressure",
        max_failures_per_encounter=8,
        storage_root=tmp_path,
    )

    opening_defeats = [
        battle
        for battle in result["battles"]
        if battle["winner"] == "enemy" and not battle["turns"]
    ]

    assert opening_defeats
    defeated = opening_defeats[0]
    assert defeated["battle_start"]["player"]["hp"] == defeated["state_before"]["health"]
    assert defeated["driver_start"]["player"]["hp"] == defeated["state_after"]["health"]
    assert sum(
        event["amount"]
        for event in defeated["driver_start"]["opening_events"]
        if event["type"] == "damage"
    ) >= defeated["battle_start"]["player"]["hp"]["current"]
    assert any(
        event["type"] == "defeat"
        for event in defeated["driver_start"]["opening_events"]
    )
    assert defeated["xp_delta"] == 0
    assert defeated["gold_delta"] == 0
    assert defeated["retry_available"]
    assert defeated["state_after"]["health"] == defeated["state_before"]["health"]


def test_combatant_evidence_separates_base_and_effective_attributes():
    from app.game.new_game import create_new_game

    member = create_new_game("azhvielle").player_state
    profile = b2_starting_viability_audit._serialize_combatant(member)
    weapon = member.get_equipped("weapon")

    assert profile["attributes"] == member.stats.as_dict()
    assert profile["effective_attributes"] == {
        name: member.effective_stat(name)
        for name in member.stats.as_dict()
    }
    assert profile["equipment"]["weapon"]["stat_bonuses"] == weapon.stat_bonuses
    assert profile["effective_attributes"]["intelligence"] == (
        profile["attributes"]["intelligence"]
        + weapon.stat_bonuses.get("intelligence", 0)
    )


def test_surface_vitality_overlay_is_temporary_and_does_not_change_attributes():
    from app.game.new_game import create_new_game

    player = create_new_game("azhvielle").player_state
    original_stats = player.stats.as_dict()
    original_hp = (player.health.current, player.health.maximum)
    original_bonus = player.character.permanent_max_hp_bonus
    overlay = b2_starting_viability_audit._SurfaceRelicOverlay("vitality")

    overlay.attach(player)
    assert (player.health.current, player.health.maximum) == (
        original_hp[0] + 30,
        original_hp[1] + 30,
    )
    player._recalculate_resource_maximums(increase_current=True)
    assert player.health.maximum == original_hp[1] + 30
    assert player.stats.as_dict() == original_stats
    assert player.character.permanent_max_hp_bonus == original_bonus

    overlay.remove("surface_completed_hub_return")

    assert player.health.maximum == original_hp[1]
    assert player.health.current <= player.health.maximum
    assert player.stats.as_dict() == original_stats
    assert player.character.permanent_max_hp_bonus == original_bonus
    assert overlay.report()["active_at_stop"] is False


def test_surface_scenario_restores_relic_overlay_after_bounded_exit(tmp_path):
    from app.game.new_game import create_new_game

    original = create_new_game("branoc").player_state
    result = b2_starting_viability_audit.run_surface_viability_scenario(
        "branoc",
        "reference",
        seed=20261201,
        surface_relic="vitality",
        max_battle_attempts=1,
        storage_root=tmp_path,
    )

    assert result["start_member"]["hp"]["maximum"] == original.health.maximum + 30
    assert result["start_member"]["attributes"] == original.stats.as_dict()
    assert result["surface_relic_evidence"]["active_at_stop"] is True
    assert result["surface_relic_evidence"]["active_after_scenario"] is False
    assert result["surface_relic_evidence"]["overlay_restored_after_scenario"] is True
    assert result["surface_relic_evidence"]["removal_reason_after_scenario"] == "scenario_end"


def test_surface_arcane_reserve_and_protection_overlays_use_authored_values():
    from app.game.new_game import create_new_game

    player = create_new_game("joruun").player_state
    original_mana_max = player.mana_resource.maximum
    arcane = b2_starting_viability_audit._SurfaceRelicOverlay("arcane_reserve")
    arcane.attach(player)
    assert player.mana_resource.maximum == original_mana_max + 40
    assert player.mana_resource.current == original_mana_max + 40
    arcane.remove("test")
    assert player.mana_resource.maximum == original_mana_max

    protection = b2_starting_viability_audit._SurfaceRelicOverlay("protection")
    protection.attach(player)
    assert protection.protect_damage(player, 20, source_kind="direct") == 16
    assert protection.protect_damage(player, 4, source_kind="status") == 3
    assert protection.damage == {
        "opposing_damage_before": 24,
        "opposing_damage_after": 19,
        "direct_hit_count": 1,
        "status_tick_count": 1,
    }
    protection.remove("test")
    assert protection.protect_damage(player, 20, source_kind="direct") == 20


def test_surface_vitality_protection_overlay_combines_only_diagnostic_benefits():
    from app.game.new_game import create_new_game

    player = create_new_game("azhvielle").player_state
    original_stats = player.stats.as_dict()
    original_hp = (player.health.current, player.health.maximum)
    original_bonus = player.character.permanent_max_hp_bonus
    overlay = b2_starting_viability_audit._SurfaceRelicOverlay(
        "vitality_protection"
    )

    overlay.attach(player)

    assert overlay.protect_damage(player, 20, source_kind="direct") == 16
    assert (player.health.current, player.health.maximum) == (
        original_hp[0] + 30,
        original_hp[1] + 30,
    )
    assert overlay.report()["values"] == {
        "max_hp": 30,
        "damage_reduction_percent": 20,
        "max_mana": 0,
    }
    overlay.remove("surface_completed_hub_return")

    assert player.health.maximum == original_hp[1]
    assert player.stats.as_dict() == original_stats
    assert player.character.permanent_max_hp_bonus == original_bonus


def test_zhaivra_uses_ready_super_while_infusion_is_prepared():
    from app.commands.battle import ActionIntent

    player = SimpleNamespace(
        drifter_id="zhaivra",
        health=SimpleNamespace(current=80, maximum=100),
        mana_resource=SimpleNamespace(current=30, maximum=50),
        character_run_state=SimpleNamespace(
            prepared_infusion=lambda: "poison",
            supports_payload=lambda payload_id: True,
        ),
    )
    view = SimpleNamespace(
        action_options=(),
        super_meter=SimpleNamespace(activation_offered=True),
    )
    battle = SimpleNamespace(
        player_state=player,
        enemies=[SimpleNamespace(archetype_id="goblin_lord")],
    )

    command, decision = b2_starting_viability_audit._choose_player_action(
        view, battle, "prepared_poison"
    )

    assert command.intent is ActionIntent.SUPER
    assert decision == {"action": "super"}


def test_zhaivra_reserves_one_prepared_infusion_for_the_surface_boss():
    player = SimpleNamespace(
        drifter_id="zhaivra",
        character_run_state=SimpleNamespace(
            supports_payload=lambda payload_id: True,
            prepared_infusion=lambda: None,
            has_items=lambda requirements: True,
        ),
    )
    ordinary_battle = SimpleNamespace(
        enemies=[SimpleNamespace(archetype_id="goblin_warrior")]
    )
    boss_battle = SimpleNamespace(
        enemies=[SimpleNamespace(archetype_id="goblin_lord")]
    )

    assert not b2_starting_viability_audit._should_prepare_infusion(
        player, "prepared_poison", ordinary_battle
    )
    assert b2_starting_viability_audit._should_prepare_infusion(
        player, "prepared_poison", boss_battle
    )


def test_pressure_policy_does_not_loop_on_defend_when_heal_is_unavailable():
    from app.commands.battle import ActionIntent

    player = SimpleNamespace(
        drifter_id="branoc",
        health=SimpleNamespace(current=30, maximum=100),
        mana_resource=SimpleNamespace(current=20, maximum=40),
        character_run_state=SimpleNamespace(prepared_infusion=lambda: None),
    )
    options = (
        SimpleNamespace(intent=ActionIntent.HEAL, enabled=False),
        SimpleNamespace(intent=ActionIntent.DEFEND, enabled=True),
    )
    view = SimpleNamespace(
        action_options=options,
        super_meter=SimpleNamespace(activation_offered=False),
    )

    command, decision = b2_starting_viability_audit._choose_player_action(
        view, SimpleNamespace(player_state=player), "reference", action_policy="pressure"
    )

    assert command.intent is ActionIntent.ATTACK
    assert decision == {"action": "attack"}


def test_boss_pressure_policy_keeps_guarded_actions_until_lord_encounter():
    from app.commands.battle import ActionIntent

    player = SimpleNamespace(
        drifter_id="branoc",
        health=SimpleNamespace(current=30, maximum=100),
        mana_resource=SimpleNamespace(current=20, maximum=40),
        character_run_state=SimpleNamespace(prepared_infusion=lambda: None),
    )
    options = (
        SimpleNamespace(intent=ActionIntent.HEAL, enabled=False),
        SimpleNamespace(intent=ActionIntent.DEFEND, enabled=True),
    )
    view = SimpleNamespace(
        action_options=options,
        super_meter=SimpleNamespace(activation_offered=False),
    )
    battle = SimpleNamespace(
        player_state=player,
        enemies=[SimpleNamespace(archetype_id="goblin_warrior")],
    )

    command, _ = b2_starting_viability_audit._choose_player_action(
        view, battle, "reference", action_policy="boss_pressure"
    )

    assert command.intent is ActionIntent.DEFEND

    battle.enemies = [SimpleNamespace(archetype_id="goblin_lord")]
    command, _ = b2_starting_viability_audit._choose_player_action(
        view, battle, "reference", action_policy="boss_pressure"
    )

    assert command.intent is ActionIntent.ATTACK


def test_control_first_policy_finishes_azhvielles_near_ready_freeze_before_healing():
    from app.commands.battle import ActionIntent

    enemy = SimpleNamespace(is_alive=lambda: True)
    player = SimpleNamespace(
        drifter_id="azhvielle",
        health=SimpleNamespace(current=40, maximum=100),
        mana_resource=SimpleNamespace(current=20, maximum=50),
        combat_moves=(SimpleNamespace(mechanic="frost_attack"),),
        character_run_state=SimpleNamespace(prepared_infusion=lambda: None),
    )
    battle = SimpleNamespace(
        player_state=player,
        enemies=[enemy],
        combat_state=SimpleNamespace(frost_charge_count=lambda actor, target: 2),
    )
    view = SimpleNamespace(
        action_options=(
            SimpleNamespace(intent=ActionIntent.HEAL, enabled=True),
            SimpleNamespace(intent=ActionIntent.ATTACK, enabled=True),
        ),
        super_meter=SimpleNamespace(activation_offered=False),
    )

    command, decision = b2_starting_viability_audit._choose_player_action(
        view, battle, "freeze_control", action_policy="control_first"
    )

    assert command.intent is ActionIntent.ATTACK
    assert decision == {"action": "complete_frost_control"}


def test_control_first_policy_finishes_joruuns_storm_before_healing():
    from app.commands.battle import ActionIntent

    enemy = SimpleNamespace(is_alive=lambda: True)
    player = SimpleNamespace(
        drifter_id="joruun",
        health=SimpleNamespace(current=40, maximum=100),
        mana_resource=SimpleNamespace(current=20, maximum=50),
        combat_moves=(),
        character_run_state=SimpleNamespace(prepared_infusion=lambda: None),
    )
    battle = SimpleNamespace(
        player_state=player,
        enemies=[enemy],
        combat_state=SimpleNamespace(
            conductive_active=lambda actor, target: True,
            turbulence_active=lambda actor, target: True,
        ),
    )
    view = SimpleNamespace(
        action_options=(
            SimpleNamespace(intent=ActionIntent.HEAL, enabled=True),
            SimpleNamespace(intent=ActionIntent.ATTACK, enabled=True),
        ),
        super_meter=SimpleNamespace(activation_offered=False),
    )

    command, decision = b2_starting_viability_audit._choose_player_action(
        view, battle, "storm_full", action_policy="control_first"
    )

    assert command.intent is ActionIntent.ATTACK
    assert decision == {"action": "complete_storm_sequence"}


def test_cumulative_experience_uses_authoritative_curve_across_level_boundary():
    from app.game.new_game import create_new_game
    from app.player.progression import xp_required_for_next_level

    member = create_new_game("branoc").player_state
    level_one_threshold = xp_required_for_next_level(1)
    member.gain_experience(level_one_threshold + 7)

    assert member.level_state.current == 2
    assert member.exp_state.current == 7
    assert b2_starting_viability_audit._cumulative_experience(member) == level_one_threshold + 7
