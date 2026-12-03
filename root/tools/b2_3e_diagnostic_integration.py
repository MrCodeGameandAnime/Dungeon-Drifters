"""Qualified diagnostic adapters and one fixed B2.3E Surface cohort."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
import gzip
import hashlib
import io
import json
from pathlib import Path
import platform
import sys

TOOL_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOL_DIR.parent
SOURCE_ROOT = ROOT_DIR / "src"
for path in (TOOL_DIR, SOURCE_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import b2_2e_surface_encounter_pressure as encounter_pressure
import b2_3c_mournglass_policy_reassessment as azh_policy
import b2_starting_viability_audit as viability
from app.commands.battle import ActionIntent, ChooseAction
from app.commands.overworld import ChooseOverworldAction, OverworldAction
from app.combat import resolver
from app.combat.battle import Battle
from app.combat.combatant import is_enemy_combatant
from app.combat.move import MoveKind, ResourceType
from app.combat.status_state import StatusState
from app.content.route_spec import RouteNodeKind
from app.content.routes.surface.route import ROUTE as SURFACE_ROUTE
from app.game.overworld_session import OverworldSession


BASELINE_SHA = "611dbd4ca78a20eda4be1a225c0667ed41036467"
SEEDS = (20261201, 20261202, 20261203)
DRIFTER_IDS = ("branoc", "azhvielle", "zhaivra", "joruun")
FAILURE_CAP_PER_ENCOUNTER = 8
ORDINARY_SURFACE_DAMAGE_PERCENT = 65
GOBLIN_LORD_DAMAGE_PERCENT = 50
NON_SURFACE_DAMAGE_PERCENT = 100
GOBLIN_LORD_NODE_ID = "surface_goblin_lord"

REFERENCE_PLANS = {
    "branoc": ("brace_ironwake", "threat_rank", "guarded"),
    "azhvielle": (azh_policy.RESOURCE_AWARE_STRATEGY, "boss_adds_first", "control_first"),
    "zhaivra": ("prepared_poison", "boss_adds_first", "guarded"),
    "joruun": ("storm_full", "boss_lord_first", "control_first"),
}
POLICY_DECISION_RULES = {
    "shared": (
        "Use enabled options from the current BattleView; select targets only from its enabled target list. "
        "Super is considered from super_meter.activation_offered, never from ordinary action_options. "
        "Zhaivra first consults the existing guarded action selector and lets Heal, either offered potion, "
        "Defend, or an offered Super preempt nonessential preparation. No policy reads RNG state."
    ),
    "branoc": (
        "Use the historical brace_ironwake move choice, threat-rank target choice, and guarded action choice. "
        "The existing strategy distinguishes active Brace protection from the heavy follow-up payoff."
    ),
    "azhvielle": (
        "Use B2.3C freeze_resource_aware: no cast ceiling or fixed Mana reserve; complete useful Frost "
        "sequences, use Scepter Sweep for the established finisher/all-frozen cases, otherwise use the "
        "existing affordable-move fallback. Select charged living targets first. Retain canonical 4/3/6 costs."
    ),
    "zhaivra": (
        "Use historical prepared_poison and boss-adds-first target choices with guarded recovery. "
        "The existing inventory view, combination, confirmation, and use commands prepare and consume Poison. "
        "There is no Fire-versus-Poison comparison or new survival scoring."
    ),
    "joruun": (
        "Use historical storm_full with boss-lord-first targeting and control-first action selection. "
        "The existing strategy completes affordable Conductive/Turbulence setup on the selected target and "
        "uses canonical Lightning Palm resolution; no hit or stun is assumed."
    ),
}
RECOVERY_ACTIONS = frozenset({
    "heal",
    "healing_potion",
    "mana_potion",
    "defend",
    "super",
})
STATUS_TICK_METHODS = {
    "_advance_burn": "_find_burn",
    "_advance_poison": "_find_poison",
    "_advance_frostbite": "_find_frostbite",
}

SURFACE_ORDINARY_NODE_IDS = tuple(
    node.node_id
    for node in SURFACE_ROUTE.nodes
    if node.kind is RouteNodeKind.COMBAT
)
SURFACE_BOSS_NODE_IDS = tuple(
    node.node_id
    for node in SURFACE_ROUTE.nodes
    if node.kind is RouteNodeKind.BOSS
)
if len(SURFACE_ORDINARY_NODE_IDS) != 7 or SURFACE_BOSS_NODE_IDS != (GOBLIN_LORD_NODE_ID,):
    raise RuntimeError("the authored Surface route no longer matches the B2.3E scope")

_ACTIVE_DAMAGE_LEDGER = ContextVar("b2_3e_active_damage_ledger", default=None)
_ACTIVE_ENCOUNTER = ContextVar("b2_3e_active_encounter", default=None)


def damage_percent_for(route_id, node_id):
    """Resolve the predeclared damage factor from the live authored route node."""
    if route_id != "surface":
        return NON_SURFACE_DAMAGE_PERCENT
    if node_id == GOBLIN_LORD_NODE_ID:
        return GOBLIN_LORD_DAMAGE_PERCENT
    if node_id in SURFACE_ORDINARY_NODE_IDS:
        return ORDINARY_SURFACE_DAMAGE_PERCENT
    raise ValueError(f"unexpected Surface battle node for B2.3E: {node_id!r}")


def scale_resolved_damage(amount, retained_percent):
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise ValueError("resolved damage must be a nonnegative integer")
    if (
        isinstance(retained_percent, bool)
        or not isinstance(retained_percent, int)
        or not 1 <= retained_percent <= 100
    ):
        raise ValueError("retained percent must be an integer from 1 to 100")
    if amount == 0:
        return 0
    return max(1, amount * retained_percent // 100)


def _damage_bucket():
    return {
        "events": 0,
        "resolved_damage": 0,
        "adjusted_damage": 0,
        "hp_removed": 0,
    }


class DamageLedger:
    def __init__(self):
        self.battles = []
        self.completed_battles = {}
        self.cleanup = {"restored": False}

    def register_battle(self, battle, route_id, node_id):
        percent = damage_percent_for(route_id, node_id)
        self.battles.append({
            "battle": battle,
            "route_id": route_id,
            "node_id": node_id,
            "retained_percent": percent,
            "player": battle.player_state,
            "enemies": tuple(battle.enemies),
            "direct": _damage_bucket(),
            "status": _damage_bucket(),
        })

    def record_completion(self, battle, view):
        self.completed_battles[id(battle)] = {
            "snapshot": viability._combat_snapshot(battle),
            "events": [viability._serialize_log(row) for row in view.log_entries],
        }

    def completion_for(self, battle):
        return self.completed_battles.get(id(battle))

    def record_for_direct(self, actor, target):
        for record in reversed(self.battles):
            if record["player"] is target and any(enemy is actor for enemy in record["enemies"]):
                return record
        return None

    def record_for_status(self, source, target):
        if not is_enemy_combatant(source):
            return None
        for record in reversed(self.battles):
            if record["player"] is target and any(enemy is source for enemy in record["enemies"]):
                return record
        return None

    @staticmethod
    def snapshot(record):
        return {
            "route_id": record["route_id"],
            "node_id": record["node_id"],
            "retained_percent": record["retained_percent"],
            "direct": dict(record["direct"]),
            "status": dict(record["status"]),
        }


def _take_damage_with_evidence(
    health,
    amount,
    retained_percent,
    bucket,
    original_take_damage,
):
    adjusted = scale_resolved_damage(amount, retained_percent)
    before = health.current
    result = original_take_damage(adjusted)
    bucket["events"] += 1
    bucket["resolved_damage"] += amount
    bucket["adjusted_damage"] += adjusted
    bucket["hp_removed"] += before - health.current
    return result


def _install_damage_intercept(actor, record, bucket, original):
    health = actor.health
    original_take_damage = health.take_damage
    had_override = "take_damage" in getattr(health, "__dict__", {})

    def scaled_take_damage(amount):
        return _take_damage_with_evidence(
            health,
            amount,
            record["retained_percent"],
            bucket,
            original_take_damage,
        )

    health.take_damage = scaled_take_damage
    try:
        return original()
    finally:
        if had_override:
            health.take_damage = original_take_damage
        else:
            del health.take_damage


@contextmanager
def localized_surface_damage_scope():
    """Scale only registered enemy-to-Drifter damage for the current route node."""
    if _ACTIVE_DAMAGE_LEDGER.get() is not None:
        raise RuntimeError("B2.3E damage scopes cannot be nested")
    ledger = DamageLedger()
    ledger_token = _ACTIVE_DAMAGE_LEDGER.set(ledger)
    original_submit = OverworldSession.submit
    original_battle_factory = viability.Battle
    original_battle_submit = Battle.submit
    original_apply_damage = resolver._apply_damage
    original_status_methods = {
        name: getattr(StatusState, name)
        for name in STATUS_TICK_METHODS
    }

    def scoped_submit(session, command):
        is_encounter_launch = (
            isinstance(command, ChooseOverworldAction)
            and command.action in {OverworldAction.ENTER_ENCOUNTER, OverworldAction.RETRY}
        )
        if not is_encounter_launch:
            return original_submit(session, command)
        state = session.game_state.overworld_state
        token = _ACTIVE_ENCOUNTER.set((state.active_route_id, state.current_route_node_id))
        try:
            return original_submit(session, command)
        finally:
            _ACTIVE_ENCOUNTER.reset(token)

    def registered_battle(*args, **kwargs):
        battle = original_battle_factory(*args, **kwargs)
        encounter = _ACTIVE_ENCOUNTER.get()
        if encounter is not None:
            ledger.register_battle(battle, *encounter)
        return battle

    def capture_battle_completion(battle, command):
        view = original_battle_submit(battle, command)
        if battle.is_complete:
            ledger.record_completion(battle, view)
        return view

    def scaled_apply_damage(actor, target, move, *args, **kwargs):
        if not is_enemy_combatant(actor) or is_enemy_combatant(target):
            return original_apply_damage(actor, target, move, *args, **kwargs)
        record = ledger.record_for_direct(actor, target)
        if record is None:
            return original_apply_damage(actor, target, move, *args, **kwargs)
        return _install_damage_intercept(
            target,
            record,
            record["direct"],
            lambda: original_apply_damage(actor, target, move, *args, **kwargs),
        )

    def wrap_status_tick(original, finder_name):
        def scaled_status_tick(status_state, actor, *args, **kwargs):
            status = getattr(status_state, finder_name)(actor)
            if status is None:
                return original(status_state, actor, *args, **kwargs)
            record = ledger.record_for_status(status.source, actor)
            if record is None:
                return original(status_state, actor, *args, **kwargs)
            return _install_damage_intercept(
                actor,
                record,
                record["status"],
                lambda: original(status_state, actor, *args, **kwargs),
            )
        return scaled_status_tick

    OverworldSession.submit = scoped_submit
    viability.Battle = registered_battle
    Battle.submit = capture_battle_completion
    resolver._apply_damage = scaled_apply_damage
    for method_name, finder_name in STATUS_TICK_METHODS.items():
        setattr(
            StatusState,
            method_name,
            wrap_status_tick(original_status_methods[method_name], finder_name),
        )

    try:
        yield ledger
    finally:
        OverworldSession.submit = original_submit
        viability.Battle = original_battle_factory
        Battle.submit = original_battle_submit
        resolver._apply_damage = original_apply_damage
        for method_name, original in original_status_methods.items():
            setattr(StatusState, method_name, original)
        _ACTIVE_DAMAGE_LEDGER.reset(ledger_token)
        ledger.cleanup["restored"] = (
            OverworldSession.submit is original_submit
            and viability.Battle is original_battle_factory
            and Battle.submit is original_battle_submit
            and resolver._apply_damage is original_apply_damage
            and all(getattr(StatusState, name) is original for name, original in original_status_methods.items())
        )


def _annotate_decision(view, command, decision, *, drifter_id, strategy_id):
    decision = dict(decision)
    decision["reference_strategy"] = strategy_id
    is_action_phase = getattr(view.interaction_phase, "value", None) == "actions"
    if is_action_phase:
        decision["available_actions"] = [
            option.intent.value for option in view.action_options if option.enabled
        ]
        offered = bool(view.super_meter.activation_offered)
        selected_super = (
            isinstance(command, ChooseAction)
            and command.intent is ActionIntent.SUPER
        )
        decision["super_offer"] = {
            "available": offered,
            "selected": selected_super,
            "not_selected_reason": (
                None
                if not offered or selected_super
                else "reference_action_priority:{}".format(decision.get("action", "other"))
            ),
        }
    if getattr(view.interaction_phase, "value", None) in {
        "regular_moves",
        "super_moves",
        "healing_moves",
    }:
        decision["move_context"] = view.interaction_phase.value
        decision["available_moves"] = [
            option.selection_key for option in view.move_options if option.enabled
        ]
    if getattr(view.interaction_phase, "value", None) == "targets":
        decision["available_targets"] = [
            option.target_id for option in view.target_options if option.enabled
        ]
    if getattr(view.interaction_phase, "value", None) == "healing_targets":
        decision["available_healing_targets"] = [
            option.target_id for option in view.healing_target_options if option.enabled
        ]
    decision["drifter_id"] = drifter_id
    return decision


def _choose_reference_input(delegate, view, battle, drifter_id, move_counts):
    """Use the separately identified, character-specific B2.3E reference policy."""
    try:
        strategy_id, target_policy, action_policy = REFERENCE_PLANS[drifter_id]
    except KeyError as error:
        raise ValueError(f"unknown B2.3E starting Drifter: {drifter_id!r}") from error

    if drifter_id == "zhaivra" and getattr(view.interaction_phase, "value", None) == "actions":
        guarded, guarded_decision = viability._choose_player_action(
            view,
            battle,
            "reference",
            "guarded",
        )
        if guarded_decision.get("action") in RECOVERY_ACTIONS:
            command, decision = guarded, guarded_decision
        else:
            command, decision = delegate(
                view,
                battle,
                drifter_id,
                strategy_id,
                target_policy,
                action_policy,
                move_counts,
            )
    else:
        command, decision = delegate(
            view,
            battle,
            drifter_id,
            strategy_id,
            target_policy,
            action_policy,
            move_counts,
        )
    return command, _annotate_decision(
        view,
        command,
        decision,
        drifter_id=drifter_id,
        strategy_id=strategy_id,
    )


def choose_reference_input(view, battle, drifter_id, move_counts):
    strategy_id, target_policy, action_policy = REFERENCE_PLANS[drifter_id]
    return viability._choose_input(
        view,
        battle,
        drifter_id,
        strategy_id,
        target_policy,
        action_policy,
        move_counts,
    )


@contextmanager
def qualified_reference_policy_scope():
    """Install the approved adapters without rewriting historical policies."""
    original_input = viability._choose_input
    original_plans = dict(encounter_pressure.CHARACTER_PLANS)
    evidence = {"installed": True, "restored": False}
    with azh_policy.resource_aware_policy_scope():
        installed_input = viability._choose_input
        installed_plans = dict(encounter_pressure.CHARACTER_PLANS)

        def adapted_input(
            view,
            battle,
            drifter_id,
            strategy_id,
            target_policy,
            action_policy,
            move_counts,
        ):
            return _choose_reference_input(
                installed_input,
                view,
                battle,
                drifter_id,
                move_counts,
            )

        try:
            encounter_pressure.CHARACTER_PLANS.update(REFERENCE_PLANS)
            viability._choose_input = adapted_input
            yield evidence
        finally:
            viability._choose_input = installed_input
            encounter_pressure.CHARACTER_PLANS.clear()
            encounter_pressure.CHARACTER_PLANS.update(installed_plans)
    evidence["restored"] = (
        viability._choose_input is original_input
        and encounter_pressure.CHARACTER_PLANS == original_plans
    )


def _battle_actual_hp_removed(battle):
    removed = 0
    elimination_actions = {}
    for turn_number, turn in enumerate(battle.get("turns", ()), start=1):
        before = {
            enemy["target_id"]: enemy["hp"]
            for enemy in turn["before"]["enemies"]
        }
        after = {
            enemy["target_id"]: enemy["hp"]
            for enemy in turn["after"]["enemies"]
        }
        for target_id, hp_before in before.items():
            hp_after = after.get(target_id, hp_before)
            removed += max(0, hp_before - hp_after)
            if hp_before > 0 and hp_after == 0 and target_id not in elimination_actions:
                elimination_actions[target_id] = turn_number
    return removed, elimination_actions


def _player_action_resource_type(action_name, outcomes, player_resource_types):
    if action_name == "Lightning Storm" and any(
        outcome.get("type") == "lightning_storm_triggered"
        for outcome in outcomes
    ):
        return player_resource_types.get("Lightning Palm")
    return player_resource_types.get(action_name)


def _scenario_metrics(scenario):
    battles = scenario["battles"]
    defeat_by_node = Counter(
        battle["node_id"] for battle in battles if battle["winner"] == "enemy"
    )
    node_attempts = Counter(battle["node_id"] for battle in battles)
    action_counts = Counter()
    move_counts = Counter()
    player_mana_spent = Counter()
    player_super_spent = Counter()
    enemy_mana_spent = Counter()
    unclassified_resource_spent = Counter()
    super_offers = 0
    super_activations = 0
    super_resolutions = 0
    status_applications = Counter()
    actual_enemy_hp_removed = 0
    incoming = {"direct": 0, "status": 0}
    eliminations = {}
    healing_amount = 0
    for battle in battles:
        enemy_names = {enemy["name"] for enemy in battle["driver_start"]["enemies"]}
        player_resource_types = {
            move["name"]: move.get("resource_type")
            for move in battle["driver_start"]["player"]["moves"]
        }
        battle_removed, battle_eliminations = _battle_actual_hp_removed(battle)
        actual_enemy_hp_removed += battle_removed
        eliminations[battle["node_id"]] = battle_eliminations
        incoming["direct"] += battle["diagnostic_damage"]["direct"]["hp_removed"]
        incoming["status"] += battle["diagnostic_damage"]["status"]["hp_removed"]
        for turn in battle["turns"]:
            action = next(
                (command.get("action") for command in turn["commands"] if command.get("action")),
                None,
            )
            if action:
                action_counts[action] += 1
            for command in turn["commands"]:
                if command.get("move"):
                    move_counts[command["move"]] += 1
                offer = command.get("super_offer")
                if offer is not None:
                    super_offers += int(offer.get("available", False))
                    super_activations += int(offer.get("selected", False))
            if action == "super":
                super_resolutions += int(any(
                    event.get("accepted")
                    and event.get("action")
                    and event.get("action") in {
                        command.get("move")
                        for command in turn["commands"]
                        if command.get("move_context") == "super_moves"
                    }
                    for event in turn["events"]
                ))
            for event in turn["events"]:
                for status in event.get("statuses", ()):
                    status_applications[status] += 1
                for outcome in event.get("outcomes", ()):
                    if outcome.get("type") in {"frost_charge_applied", "frost_applied"}:
                        status_applications[outcome["type"]] += 1
                if event.get("type") in {"heal", "healing"}:
                    healing_amount += event.get("amount", 0)
                if event.get("mana_spent", 0) > 0:
                    actor = event.get("actor")
                    action_name = event.get("action") or "unknown"
                    is_enemy_actor = bool(actor) and (
                        actor in enemy_names
                        or any(actor.startswith(name + " ") for name in enemy_names)
                    )
                    resource_type = _player_action_resource_type(
                        action_name,
                        event.get("outcomes", ()),
                        player_resource_types,
                    )
                    if is_enemy_actor:
                        enemy_mana_spent[action_name] += event["mana_spent"]
                    elif actor and resource_type == "mana":
                        player_mana_spent[action_name] += event["mana_spent"]
                    elif actor and resource_type == "super":
                        player_super_spent[action_name] += event["mana_spent"]
                    else:
                        unclassified_resource_spent[action_name] += event[
                            "mana_spent"
                        ]

    hub = scenario["stop_reason"] == "hub_reached"
    boss = [battle for battle in battles if battle["node_id"] == GOBLIN_LORD_NODE_ID]
    return {
        "scenario_id": scenario["scenario_id"],
        "drifter_id": scenario["drifter_id"],
        "seed": scenario["seed"],
        "strategy_id": scenario["strategy_id"],
        "target_policy": scenario["target_policy"],
        "action_policy": scenario["action_policy"],
        "hub_arrived": hub,
        "stop_reason": scenario["stop_reason"],
        "first_recruitment": dict(scenario["first_recruitment"]),
        "encounters_attempted": len(battles),
        "encounters_completed": sum(battle["winner"] == "player" for battle in battles),
        "total_defeats": sum(defeat_by_node.values()),
        "max_defeats_one_encounter": max(defeat_by_node.values(), default=0),
        "retry_cap_reached": str(scenario["stop_reason"]).startswith("retry_cap:"),
        "boss_attempts": len(boss),
        "boss_victories": sum(battle["winner"] == "player" for battle in boss),
        "defeats_by_encounter": dict(sorted(defeat_by_node.items())),
        "attempts_by_encounter": dict(sorted(node_attempts.items())),
        "actions": dict(sorted(action_counts.items())),
        "moves": dict(sorted(move_counts.items())),
        "player_mana_spent_by_move": dict(sorted(player_mana_spent.items())),
        "player_super_spent_by_move": dict(sorted(player_super_spent.items())),
        "enemy_mana_spent_by_move": dict(sorted(enemy_mana_spent.items())),
        "unclassified_resource_spent_by_move": dict(
            sorted(unclassified_resource_spent.items())
        ),
        "healing_amount_logged": healing_amount,
        "super_offers": super_offers,
        "super_activations": super_activations,
        "super_resolutions": super_resolutions,
        "status_applications": dict(sorted(status_applications.items())),
        "actual_enemy_hp_removed": actual_enemy_hp_removed,
        "incoming_hp_removed": incoming,
        "ending_hp_mana": {
            "hp": scenario["end"]["health"],
            "mana": scenario["end"]["mana"],
        },
        "battle_end_before_settlement": {
            battle["node_id"] + "#" + str(battle["attempt"]): battle["battle_end"]["player"]
            for battle in battles
        },
        "battle_end_capture": {
            battle["node_id"] + "#" + str(battle["attempt"]): battle[
                "battle_end_capture"
            ]
            for battle in battles
        },
        "enemy_elimination_actions": eliminations,
        "rest_events": list(scenario["rests"]),
        "progression_events": list(scenario["progression_events"]),
        "damage_profiles": [
            {
                "node_id": battle["node_id"],
                "attempt": battle["attempt"],
                "retained_percent": battle["diagnostic_damage"]["retained_percent"],
                "direct_hp_removed": battle["diagnostic_damage"]["direct"]["hp_removed"],
                "status_hp_removed": battle["diagnostic_damage"]["status"]["hp_removed"],
            }
            for battle in battles
        ],
    }


def summarize(scenarios):
    journey_rows = [_scenario_metrics(row) for row in scenarios]
    by_drifter = []
    for drifter_id in DRIFTER_IDS:
        group = [row for row in journey_rows if row["drifter_id"] == drifter_id]
        by_drifter.append({
            "drifter_id": drifter_id,
            "journeys": len(group),
            "hub_arrivals": sum(row["hub_arrived"] for row in group),
            "affordable_recruitment": sum(
                row["first_recruitment"]["affordable"] for row in group
            ),
            "total_defeats": sum(row["total_defeats"] for row in group),
            "maximum_defeats_one_encounter": max(
                (row["max_defeats_one_encounter"] for row in group),
                default=0,
            ),
            "goblin_lord_attempts": sum(row["boss_attempts"] for row in group),
            "goblin_lord_victories": sum(row["boss_victories"] for row in group),
            "actual_enemy_hp_removed": sum(row["actual_enemy_hp_removed"] for row in group),
            "incoming_hp_removed": {
                source: sum(row["incoming_hp_removed"][source] for row in group)
                for source in ("direct", "status")
            },
            "super_offers": sum(row["super_offers"] for row in group),
            "super_activations": sum(row["super_activations"] for row in group),
            "super_resolutions": sum(row["super_resolutions"] for row in group),
            "stop_reasons": dict(sorted(Counter(row["stop_reason"] for row in group).items())),
        })
    return {"journey_count": len(journey_rows), "journeys": journey_rows, "by_drifter": by_drifter}


def _attach_battle_evidence(scenario, ledger):
    if len(ledger.battles) != len(scenario["battles"]):
        raise RuntimeError("diagnostic encounter registration did not match actual battles")
    for row, record in zip(scenario["battles"], ledger.battles):
        if record["node_id"] != row["node_id"]:
            raise RuntimeError("registered damage scope does not match the actual route node")
        completion = ledger.completion_for(record["battle"])
        if completion is None:
            raise RuntimeError("completed battle is missing its pre-finalization snapshot")
        row["diagnostic_damage"] = DamageLedger.snapshot(record)
        row["battle_end"] = completion["snapshot"]
        row["battle_end_capture"] = "Battle.submit_before_session_finalization"
        if row["turns"]:
            row["turns"][-1]["after"] = completion["snapshot"]
            row["turns"][-1]["events"] = completion["events"]
    scenario["damage_scope_cleanup"] = dict(ledger.cleanup)
    return scenario


def run_fixed_cohort(storage_root, *, seeds=SEEDS):
    seeds = tuple(seeds)
    if seeds != SEEDS:
        raise ValueError("B2.3E uses only its fixed three-seed cohort")
    storage_root = Path(storage_root)
    scenarios = []
    with qualified_reference_policy_scope() as policy_scope:
        for drifter_id in DRIFTER_IDS:
            strategy_id, target_policy, action_policy = REFERENCE_PLANS[drifter_id]
            for seed in SEEDS:
                with localized_surface_damage_scope() as ledger:
                    scenario = viability.run_surface_viability_scenario(
                        drifter_id,
                        strategy_id,
                        seed=seed,
                        growth_profile="balanced",
                        advancement_policy="skills_first",
                        target_policy=target_policy,
                        action_policy=action_policy,
                        boss_composition="authored",
                        surface_momentum_enabled=False,
                        mana_cost_profile="current",
                        surface_relic="none",
                        surface_enemy_hp_percent=100,
                        max_battle_attempts=100,
                        max_failures_per_encounter=FAILURE_CAP_PER_ENCOUNTER,
                        storage_root=storage_root,
                    )
                _attach_battle_evidence(scenario, ledger)
                scenarios.append(scenario)
    if not policy_scope["restored"]:
        raise RuntimeError("B2.3E policy adapters were not restored")
    if any(not scenario["damage_scope_cleanup"]["restored"] for scenario in scenarios):
        raise RuntimeError("B2.3E damage injection was not restored")
    return scenarios, {"policy": policy_scope, "damage": "restored after every journey"}


def _source_fingerprints():
    paths = (
        "root/tools/b2_3e_diagnostic_integration.py",
        "root/tools/b2_starting_viability_audit.py",
        "root/tools/b2_3c_mournglass_policy_reassessment.py",
        "root/tools/b2_2e_surface_encounter_pressure.py",
        "root/src/app/combat/battle.py",
        "root/src/app/combat/resolver.py",
        "root/src/app/combat/status_state.py",
        "root/src/app/game/overworld_session.py",
        "root/src/app/content/routes/surface/route.py",
        "root/tests/test_b2_3e_diagnostic_integration.py",
    )
    return {
        path: hashlib.sha256((ROOT_DIR.parent / path).read_bytes()).hexdigest().upper()
        for path in paths
    }


def build_archive_payload(scenarios, policy_evidence):
    if len(scenarios) != 12:
        raise ValueError("B2.3E archive requires exactly twelve journeys")
    expected = [(drifter, seed) for drifter in DRIFTER_IDS for seed in SEEDS]
    actual = [(row["drifter_id"], row["seed"]) for row in scenarios]
    if actual != expected:
        raise ValueError("B2.3E journey identities or order differ from the fixed cohort")
    return {
        "format": "dd-b2-3e-localized-surface-evaluation-v1",
        "baseline_sha": BASELINE_SHA,
        "runtime": {
            "python": platform.python_version(),
            "gameplay": "authoritative OverworldSession, Battle, BattleView, resolver, progression and settlement",
        },
        "methodology": {
            "seeds": list(SEEDS),
            "drifters": list(DRIFTER_IDS),
            "surface_momentum": "disabled for both factions throughout the Surface route",
            "ordinary_surface_damage_percent": ORDINARY_SURFACE_DAMAGE_PERCENT,
            "goblin_lord_damage_percent": GOBLIN_LORD_DAMAGE_PERCENT,
            "non_surface_damage_percent": NON_SURFACE_DAMAGE_PERCENT,
            "enemy_hp_and_composition": "authored 100 percent",
            "growth_profile": "balanced",
            "advancement_policy": "skills_first; A01/P01 then existing Constitution/role-stat cycle via session service",
            "failure_cap_per_encounter": FAILURE_CAP_PER_ENCOUNTER,
            "mana_costs": "canonical B2.3A",
            "relics": "none",
            "experimental_aoe": "disabled",
            "decision_rules": dict(REFERENCE_PLANS),
            "policy_decision_rules": dict(POLICY_DECISION_RULES),
            "policy_scope_evidence": policy_evidence,
            "damage_application": "post-resolution, pre-HP-removal; max(1, resolved * percent // 100) for positive damage; zero remains zero; enemy source and registered Surface node only",
            "battle_end": "captured from the completed Battle.submit result before OverworldSession settlement or retry restoration",
            "resource_accounting": "player Mana and Super costs are separated by authored resource type; transformed Lightning Storm uses Lightning Palm's Mana type; enemy and unclassified costs are recorded separately",
        },
        "source_sha256": _source_fingerprints(),
        "summary": summarize(scenarios),
        "scenarios": scenarios,
    }


def write_deterministic_archive(payload, output_path):
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as archive:
        archive.write(raw)
    data = buffer.getvalue()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(data)
    return {
        "path": str(output_path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest().upper(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--storage-root", type=Path)
    args = parser.parse_args(argv)
    if args.storage_root is None:
        import tempfile

        with tempfile.TemporaryDirectory(prefix="dd-b2-3e-") as temporary:
            scenarios, policy_evidence = run_fixed_cohort(temporary)
    else:
        scenarios, policy_evidence = run_fixed_cohort(args.storage_root)
    payload = build_archive_payload(scenarios, policy_evidence)
    result = write_deterministic_archive(payload, args.output)
    print(json.dumps({**result, "summary": payload["summary"]}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
