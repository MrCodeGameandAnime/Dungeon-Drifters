import importlib.util
import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

from app.commands.battle import ChooseMove
from app.presentation.battle_models import (
    BattleEventType,
    BattleLogEntry,
    InputRejectionReason,
    InteractionPhase,
)
from app.presentation.battle_session import BattlePresentationSession


TOOLS_DIR = Path(__file__).parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
TOOL_PATH = TOOLS_DIR / "b2_chronological_campaign_audit.py"
SPEC = importlib.util.spec_from_file_location(
    "b2_chronological_campaign_audit",
    TOOL_PATH,
)
chronological = importlib.util.module_from_spec(SPEC)
sys.modules["b2_chronological_campaign_audit"] = chronological
SPEC.loader.exec_module(chronological)

QUALIFICATION_PATH = TOOLS_DIR / "b2_4_integrated_campaign_qualification.py"
QUALIFICATION_SPEC = importlib.util.spec_from_file_location(
    "b2_4_integrated_campaign_qualification",
    QUALIFICATION_PATH,
)
qualification = importlib.util.module_from_spec(QUALIFICATION_SPEC)
sys.modules["b2_4_integrated_campaign_qualification"] = qualification
QUALIFICATION_SPEC.loader.exec_module(qualification)


def test_reference_policy_uses_the_current_drifter_and_tracks_selected_move(monkeypatch):
    import b2_3e_diagnostic_integration as reference

    calls = []

    def choose(_view, _battle, drifter_id, move_counts):
        calls.append((drifter_id, move_counts))
        return ChooseMove("Tempest Palm"), {"move": "Tempest Palm"}

    monkeypatch.setattr(reference, "choose_reference_input", choose)
    move_counts = {}
    action_counts = {}

    command = chronological._reference_policy_command(
        object(),
        SimpleNamespace(player_state=SimpleNamespace(drifter_id="joruun")),
        move_counts,
        action_counts,
    )

    assert command == ChooseMove("Tempest Palm")
    assert calls == [("joruun", move_counts)]
    assert move_counts == {"Tempest Palm": 1}
    assert action_counts == {"move:Tempest Palm": 1}


def test_reference_policy_annotation_accepts_authoritative_healing_targets():
    import b2_3e_diagnostic_integration as reference

    view = SimpleNamespace(
        interaction_phase=InteractionPhase.HEALING_TARGETS,
        healing_target_options=(SimpleNamespace(target_id="branoc"),),
    )

    decision = reference._annotate_decision(
        view,
        chronological.ChooseHealingTarget("branoc"),
        {"healing_target": "branoc"},
        drifter_id="branoc",
        strategy_id="reference",
    )

    assert decision["available_healing_targets"] == ["branoc"]


def test_requested_recruitment_partner_is_selected_without_fallback():
    choices = (
        SimpleNamespace(drifter_id="azhvielle", event_id="surface_recruit"),
        SimpleNamespace(drifter_id="joruun", event_id="surface_recruit"),
    )

    selected = chronological._choose_recruitment_choice(
        choices,
        starter_id="azhvielle",
        preferred_partner_id="joruun",
    )
    unavailable = chronological._choose_recruitment_choice(
        choices,
        starter_id="azhvielle",
        preferred_partner_id="zhaivra",
    )

    assert selected is choices[1]
    assert unavailable is None


def test_battle_configuration_reads_the_constructed_combat_state():
    battle = SimpleNamespace(
        combat_state=SimpleNamespace(
            enemy_damage_retained_percent=65,
            momentum=SimpleNamespace(enabled=False),
        )
    )

    assert chronological._battle_configuration(battle) == {
        "enemy_damage_retained_percent": 65,
        "momentum_enabled": False,
    }


def test_surface_retry_cap_remains_eight_and_dungeon_uses_predeclared_cap():
    assert chronological._failure_cap_for_route("surface", 20) == 8
    assert chronological._failure_cap_for_route("floor_four", 20) == 20


def test_blacksmith_target_order_uses_the_starter_before_other_recruits():
    targets = (
        SimpleNamespace(drifter_id="branoc"),
        SimpleNamespace(drifter_id="azhvielle"),
        SimpleNamespace(drifter_id="joruun"),
    )

    assert chronological._component_target_order(targets, "joruun") == [
        "joruun",
        "branoc",
        "azhvielle",
    ]


def test_recording_session_captures_real_input_and_state_transition():
    game = chronological.create_new_game("branoc")
    ledger = {"sessions": [], "events": []}
    session = chronological._campaign_session(
        game,
        None,
        random.Random(10),
        random.Random(11),
        event_ledger=ledger,
    )

    view = session.submit(
        chronological.ChooseOverworldAction(chronological.OverworldAction.OPTIONS)
    )

    assert ledger["sessions"][0]["session_id"] == 0
    assert ledger["events"]
    event = ledger["events"][-1]
    assert event["session_id"] == 0
    assert event["input"] == {
        "type": "ChooseOverworldAction",
        "fields": {"action": "options"},
    }
    assert event["screen_after"] == view.screen.value
    json.dumps(ledger, sort_keys=True)


def test_session_evidence_snapshot_avoids_full_persistence_snapshot(monkeypatch):
    game = chronological.create_new_game("branoc")

    def unexpected_full_snapshot():
        raise AssertionError("diagnostic input capture must not build a save snapshot")

    monkeypatch.setattr(game, "snapshot", unexpected_full_snapshot)

    evidence = chronological._session_evidence_snapshot(game)

    assert evidence["party"]["shared_gold"] == game.party_state.shared_gold
    assert evidence["party"]["resolved_run_event_count"] == 0
    assert [member["drifter_id"] for member in evidence["members"]] == ["branoc"]


def test_state_changes_records_only_appended_list_items():
    before = {"events": [{"event_key": "first"}]}
    after = {"events": [{"event_key": "first"}, {"event_key": "second"}]}

    assert chronological._state_changes(before, after) == [
        {
            "path": "events[1]",
            "before": None,
            "after": {"event_key": "second"},
        }
    ]


def test_battle_event_capture_retains_entries_beyond_the_bounded_view():
    presentation = BattlePresentationSession(max_entries=2)
    battle = SimpleNamespace(presentation_session=presentation)
    events = chronological._install_battle_event_capture(battle)
    presentation.begin_player_turn()
    expected = [
        BattleLogEntry(event_type=BattleEventType.UTILITY, action_name="Brace"),
        BattleLogEntry(event_type=BattleEventType.DAMAGE, amount=3),
        BattleLogEntry(event_type=BattleEventType.STATUS, action_name="Frost"),
    ]

    for event in expected:
        presentation.record(event)

    assert events == expected
    assert presentation.entries == tuple(expected[-2:])
    chronological._restore_battle_event_capture(battle)
    assert presentation.record.__self__ is presentation


def test_settle_battle_stops_after_repeated_rejected_policy_inputs(monkeypatch):
    class BattleView:
        def __init__(self, log_entries, phase=InteractionPhase.ACTIONS):
            self.interaction_phase = phase
            self.log_entries = log_entries

    class OverworldView:
        log_entries = ()

    class FakeSession:
        def __init__(self):
            self.active_battle = SimpleNamespace(
                player_state=SimpleNamespace(drifter_id="branoc"),
                combat_state=SimpleNamespace(
                    enemy_damage_retained_percent=100,
                    momentum=SimpleNamespace(enabled=True),
                ),
                encounter_label="Test battle",
                winner=None,
                presentation_session=BattlePresentationSession(),
            )
            self.game_state = SimpleNamespace(
                overworld_state=SimpleNamespace(
                    current_route_node_id="surface_goblin_solo"
                )
            )
            self.calls = 0
            self.view = BattleView(())

        def submit(self, _command):
            self.calls += 1
            rejection = BattleLogEntry(
                event_type=BattleEventType.INPUT_REJECTED,
                rejection_reason=InputRejectionReason.ACTION_UNAVAILABLE,
            )
            self.active_battle.presentation_session.record_transient_rejection(
                rejection
            )
            if self.calls >= 4:
                self.view = OverworldView()
            else:
                self.view = BattleView((*self.view.log_entries, rejection))
            return self.view

        def current_view(self):
            return self.view

    session = FakeSession()
    monkeypatch.setattr(chronological, "_battle_input", lambda *args, **kwargs: object())
    chronological._install_battle_event_capture(session.active_battle)

    try:
        chronological._settle_battle(
            session,
            session.view,
            {},
            policy_id="b2_3g_reference",
            is_boss=False,
        )
    except RuntimeError as error:
        assert "rejected three consecutive inputs" in str(error)
    else:
        raise AssertionError("repeated rejected inputs must stop the diagnostic driver")

    assert session.calls == 3


def test_fixed_cohort_has_four_predeclared_starters_partners_and_endpoints():
    plan = qualification.cohort_plan()

    assert [item["drifter_id"] for item in plan] == [
        "branoc",
        "azhvielle",
        "zhaivra",
        "joruun",
    ]
    assert {item["recruitment_partner_id"] for item in plan} == {
        "branoc",
        "azhvielle",
        "zhaivra",
        "joruun",
    }
    assert all(item["seed"] == 20261201 for item in plan)
    assert plan[0]["continue_through_floor_five"] is True
    assert all(item["continue_through_floor_five"] is False for item in plan[1:])
    assert all(item["max_battle_attempts_per_route"] == 120 for item in plan)
    assert all(item["subsequent_failed_attempts_per_encounter"] == 20 for item in plan)


def test_battle_rows_keep_chronological_route_order_independent_of_mapping_order():
    scenario = {
        "post_hub_campaign": {
            "later_floors": {
                "routes": {
                    "floor_five_reunion": {"battle_attempts": [{"node_id": "reunion"}]},
                    "floor_three": {"battle_attempts": [{"node_id": "floor_three"}]},
                    "newcomer_floor_one_replay": {"battle_attempts": [{"node_id": "replay"}]},
                    "floor_two": {"battle_attempts": [{"node_id": "floor_two"}]},
                }
            }
        }
    }

    assert [scope for scope, _ in qualification._battle_rows(scenario)] == [
        "floor_two",
        "newcomer_floor_one_replay",
        "floor_three",
        "floor_five_reunion",
    ]


def test_final_resource_checkpoint_uses_latest_successful_reload():
    scenario = {
        "post_hub_campaign": {
            "floor_one": {
                "end": {"shared_gold": 114},
                "post_clear_reloaded_state": {"shared_gold": 114},
                "post_equipment_reloaded_state": {"shared_gold": 90},
            }
        }
    }

    assert qualification._final_state(scenario) == {"shared_gold": 90}


def test_route_hub_return_requires_authoritative_completion_evidence():
    party = SimpleNamespace(
        floor_two_cleared=False,
        floor_three_cleared=False,
        floor_four_cleared=False,
        floor_five_cleared=False,
    )
    story = SimpleNamespace(completed_events=set())
    state = SimpleNamespace(party_state=party, story_state=story)

    assert chronological._route_completion_confirmed("floor_two", state) is False
    party.floor_two_cleared = True
    assert chronological._route_completion_confirmed("floor_two", state) is True
    assert chronological._route_completion_confirmed("floor_five_approach", state) is False
    story.completed_events.add("m8_ashen_arena_revealed")
    assert chronological._route_completion_confirmed("floor_five_approach", state) is True


def test_floor_one_replay_requires_its_own_boss_victory():
    party = SimpleNamespace(floor_one_cleared=True)
    state = SimpleNamespace(party_state=party, story_state=SimpleNamespace(completed_events=set()))
    attempts = [
        {"node_id": "floor_one_battle_09", "winner": "enemy"},
    ]

    assert chronological._route_completion_confirmed(
        "floor_one", state, battle_attempts=attempts
    ) is False

    attempts.append({"node_id": "floor_one_battle_10", "winner": "player"})
    assert chronological._route_completion_confirmed(
        "floor_one", state, battle_attempts=attempts
    ) is True


def test_failed_newcomer_replay_continues_only_from_a_prior_clear():
    route = {
        "stop_reason": "defeat_returned_to_hub",
        "floor_clear_flags": {"floor_one": True},
    }

    assert chronological._newcomer_replay_may_continue(route) is True
    route["floor_clear_flags"]["floor_one"] = False
    assert chronological._newcomer_replay_may_continue(route) is False
    route["stop_reason"] = "retry_cap:floor_one_battle_09"
    route["floor_clear_flags"]["floor_one"] = True
    assert chronological._newcomer_replay_may_continue(route) is False


def test_newcomer_replay_summary_preserves_defeat_and_prior_clear_reload():
    route = {
        "stop_reason": "defeat_returned_to_hub",
        "prior_clear_reload_verified": True,
        "battle_attempts": [
            {"node_id": f"floor_one_battle_{index:02d}", "winner": "player"}
            for index in range(1, 9)
        ] + [{"node_id": "floor_one_battle_09", "winner": "enemy"}],
    }

    assert qualification._newcomer_replay_summary(route) == {
        "stop_reason": "defeat_returned_to_hub",
        "battle_count": 9,
        "defeats": 1,
        "prior_clear_reload_verified": True,
    }


def test_route_deployment_summary_reads_actual_route_start_projection():
    route = {"start": {"active_drifter_ids": ["branoc", "azhvielle"]}}

    assert qualification._route_active_pair(route) == ["branoc", "azhvielle"]


def test_boss_deployment_summary_uses_authored_route_node_kind():
    route = {
        "battle_attempts": [{
            "node_id": "floor_two_battle_10",
            "encounter_id": "b1_floor_two_battle_10",
            "action_trace": [{
                "combat_before": {
                    "party": [
                        {"drifter_id": "branoc"},
                        {"drifter_id": "azhvielle"},
                        {"drifter_id": "joruun"},
                    ]
                }
            }],
        }]
    }

    assert qualification._boss_combatants(route) == [
        "branoc",
        "azhvielle",
        "joruun",
    ]


def test_resource_ledger_reconciles_authoritative_inventory_and_gold_deltas():
    scenario = {
        "start": {"shared_gold": 0, "shared_items": {}, "carried_items": {}},
        "post_hub_campaign": {
            "floor_one": {
                "end": {
                    "shared_gold": 5,
                    "shared_items": {"medicinal_herb": 2},
                    "carried_items": {"healing_potion": 1},
                }
            }
        },
        "session_ledger": {
            "events": [{
                "input": {"type": "TestTransaction", "fields": {}},
                "state_delta": [
                    {"path": "party.phase", "before": "hub", "after": "outing"},
                    {"path": "party.shared_gold", "before": 0, "after": 5},
                    {"path": "party.shared_items.medicinal_herb", "before": None, "after": 2},
                    {"path": "party.carried_items.healing_potion", "before": None, "after": 1},
                ],
            }]
        },
    }

    assert qualification.reconcile_resources(scenario)["reconciled_to_final_state"] is True


def test_surface_comparison_reports_resolved_event_mismatch():
    state = {
        "level": 1,
        "xp_into_level": 0,
        "growth_points": 0,
        "stats": {},
        "health": {"current": 10, "maximum": 10},
        "mana": {"current": 5, "maximum": 5},
        "shared_gold": 75,
        "shared_items": {},
        "carried_items": {},
        "advancement": {},
        "recruited_drifter_ids": ["branoc"],
        "active_drifter_ids": ["branoc"],
    }
    reference = {
        "scenario_id": "reference",
        "battles": [{
            "node_id": "surface_goblin_solo",
            "encounter_id": "surface_goblin_solo",
            "attempt": 1,
            "winner": "player",
            "battle_start": {
                "enemy_damage_retained_percent": 65,
                "momentum_enabled": False,
            },
            "state_before": state,
            "state_after": state,
            "turns": [{"events": [{"amount": 8}]}],
        }],
        "end": state,
    }
    current = {
        "drifter_id": "branoc",
        "seed": 20261201,
        "battle_attempts": [{
            "node_id": "surface_goblin_solo",
            "encounter_id": "surface_goblin_solo",
            "attempt": 1,
            "winner": "player",
            "battle_configuration": {
                "enemy_damage_retained_percent": 65,
                "momentum_enabled": False,
            },
            "before": state,
            "after": state,
            "action_trace": [{"new_events": [{"amount": 9}]}],
        }],
        "end": state,
    }

    comparison = qualification.compare_surface_to_b2_3g(current, reference)

    assert comparison["identical_surface_outcomes_and_resolved_events"] is False
    assert comparison["differences"][0]["field"] == "resolved_event_trace"


def test_surface_comparison_reads_drifter_from_existing_scenario_start_shape():
    state = {"drifter_id": "branoc"}

    comparison = qualification.compare_surface_to_b2_3g(
        {
            "seed": 20261201,
            "start": state,
            "battle_attempts": [],
            "end": state,
        },
        {"scenario_id": "reference", "battles": [], "end": state},
    )

    assert comparison["drifter_id"] == "branoc"
