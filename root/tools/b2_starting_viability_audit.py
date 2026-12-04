"""Bounded, character-specific Surface viability search on the real game runtime."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import replace
import gzip
import hashlib
import io
import json
import random
import sys
import tempfile
from pathlib import Path
from uuid import UUID

TOOL_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOL_DIR.parent
SOURCE_ROOT = ROOT_DIR / "src"
for path in (TOOL_DIR, SOURCE_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import b2_chronological_campaign_audit as chronological
from app.combat.battle import Battle
from app.combat.combatant import is_enemy_combatant
from app.combat.move import ResourceType
from app.combat.momentum import MomentumState
from app.combat import resolver as combat_resolver
from app.combat.status_state import StatusState
from app.commands.battle import (
    ActionIntent,
    ChooseAction,
    ChooseHealingTarget,
    ChooseInventoryCommand,
    ChooseInventoryCompanion,
    ChooseInventoryItem,
    ChooseMove,
    ChooseTarget,
    ConfirmInventoryUse,
    GoBack,
)
from app.commands.overworld import ChooseOverworldAction, OverworldAction
from app.content.catalog import (
    create_enemy_state,
    get_route_node_spec,
    get_route_spec,
)
from app.game.new_game import create_new_game
from app.game.recruitment import available_recruitment_event
from app.game.overworld_session import OverworldSession
from app.persistence.bootstrap import build_default_save_port
from app.player.progression import xp_required_for_next_level
from app.player.run_items import InventoryCommand
from app.presentation.battle_models import BattleEventType, BattleView, InteractionPhase
from app.presentation.overworld_models import OverworldScreen


BASELINE_SHA = chronological.QUALIFIED_B1_BASELINE_SHA
STRATEGIES = {
    "branoc": ("reference", "brace_ironwake"),
    "azhvielle": ("freeze_control", "freeze_budgeted", "arcane_loop", "freeze_cycle"),
    "zhaivra": ("prepared_poison", "prepared_fire"),
    "joruun": ("storm_single", "storm_full"),
}
CHARACTER_STRATEGY_PLANS = {
    "branoc": ("reference", "threat_rank", "boss_pressure"),
    "azhvielle": ("freeze_budgeted", "boss_adds_first", "control_first"),
    "zhaivra": ("prepared_poison", "boss_adds_first", "boss_pressure"),
    "joruun": ("storm_full", "boss_lord_first", "control_first"),
}
EXPERIMENT_STRATEGY_PLANS = {
    **CHARACTER_STRATEGY_PLANS,
    "azhvielle": (
        CHARACTER_STRATEGY_PLANS["azhvielle"],
        ("arcane_loop", "boss_adds_first", "control_first"),
    ),
}
MAX_TURN_COMMANDS = 16
EXPERIMENT_CONFIGS = {
    "C0": {"surface_momentum_enabled": True, "mana_cost_profile": "current"},
    "C1": {"surface_momentum_enabled": False, "mana_cost_profile": "current"},
    "C2": {"surface_momentum_enabled": True, "mana_cost_profile": "experimental"},
    "C3": {"surface_momentum_enabled": False, "mana_cost_profile": "experimental"},
}
EXPERIMENT_GROWTH_PROFILES = (
    "constitution_first",
    "specialist",
    "balanced",
)
AZHVIELLE_EXPERIMENTAL_MANA_COSTS = {
    "Gloamweight Sepulcher": 3,
    "Mournglass Bloom": 2,
    "Gravemantle Rupture": 5,
}
AZHVIELLE_MANA_MOVE_NAMES = frozenset(AZHVIELLE_EXPERIMENTAL_MANA_COSTS)
SURFACE_RELICS = {
    "none": {"max_hp": 0, "damage_reduction_percent": 0, "max_mana": 0},
    "vitality": {"max_hp": 30, "damage_reduction_percent": 0, "max_mana": 0},
    "protection": {"max_hp": 0, "damage_reduction_percent": 20, "max_mana": 0},
    "arcane_reserve": {"max_hp": 0, "damage_reduction_percent": 0, "max_mana": 40},
    "vitality_protection": {
        "max_hp": 30,
        "damage_reduction_percent": 20,
        "max_mana": 0,
    },
}


class _SurfaceRelicOverlay:
    """Test-only, nonpersistent Surface sensitivity overlay."""

    def __init__(self, relic_id):
        if relic_id not in SURFACE_RELICS:
            raise ValueError(f"unknown Surface relic experiment: {relic_id!r}")
        self.relic_id = relic_id
        self.values = SURFACE_RELICS[relic_id]
        self.player = None
        self.active = False
        self._original_recalculate = None
        self.damage = {
            "opposing_damage_before": 0,
            "opposing_damage_after": 0,
            "direct_hit_count": 0,
            "status_tick_count": 0,
        }
        self.removal_reason = None

    def attach(self, player):
        self.player = player
        self.active = self.relic_id != "none"
        if not self.active:
            return
        self._original_recalculate = player._recalculate_resource_maximums
        original = self._original_recalculate
        overlay = self

        def recalculate(*, increase_current=False):
            original(increase_current=increase_current)
            if not overlay.active:
                return
            hp_bonus = overlay.values["max_hp"]
            mana_bonus = overlay.values["max_mana"]
            if hp_bonus:
                player.health.maximum += hp_bonus
            if mana_bonus:
                player.mana_resource.maximum += mana_bonus

        player._recalculate_resource_maximums = recalculate
        hp_bonus = self.values["max_hp"]
        mana_bonus = self.values["max_mana"]
        if hp_bonus:
            player.health.maximum += hp_bonus
            player.health.current += hp_bonus
        if mana_bonus:
            player.mana_resource.maximum += mana_bonus
            player.mana_resource.current += mana_bonus

    def protect_damage(self, target, damage, *, source_kind):
        if not self.active or target is not self.player or not damage:
            return damage
        reduction = self.values["damage_reduction_percent"]
        if not reduction:
            return damage
        mitigated = max(1, damage * (100 - reduction) // 100)
        self.damage["opposing_damage_before"] += damage
        self.damage["opposing_damage_after"] += mitigated
        self.damage["direct_hit_count" if source_kind == "direct" else "status_tick_count"] += 1
        return mitigated

    def remove(self, reason):
        if not self.active:
            self.removal_reason = self.removal_reason or reason
            return
        self.active = False
        if self.player is not None and self._original_recalculate is not None:
            if "_recalculate_resource_maximums" in self.player.__dict__:
                del self.player._recalculate_resource_maximums
            self._original_recalculate(increase_current=False)
        self.removal_reason = reason

    def close(self):
        self.remove("scenario_end")

    def report(self):
        return {
            "relic_id": self.relic_id,
            "diagnostic_only": True,
            "persistent_bonus_state_changed": False,
            "resource_snapshot_temporarily_differs": self.relic_id != "none",
            "permanent_attributes_changed": False,
            "active_at_stop": self.active,
            "removal_reason": self.removal_reason,
            "values": dict(self.values),
            "protection_accounting": dict(self.damage),
        }


@contextmanager
def _surface_relic_scope(relic_id):
    overlay = _SurfaceRelicOverlay(relic_id)
    original_mitigation = combat_resolver._momentum_incoming_mitigation
    original_status_methods = {
        name: getattr(StatusState, name)
        for name in ("_advance_burn", "_advance_poison", "_advance_frostbite")
    }

    def protected_mitigation(target, damage, combat_state, *, minimum_damage):
        resolved = original_mitigation(
            target,
            damage,
            combat_state,
            minimum_damage=minimum_damage,
        )
        return overlay.protect_damage(target, resolved, source_kind="direct")

    combat_resolver._momentum_incoming_mitigation = protected_mitigation

    for name, original in original_status_methods.items():
        def status_tick(status_state, actor, *, _name=name, _original=original):
            finder = {
                "_advance_burn": status_state._find_burn,
                "_advance_poison": status_state._find_poison,
                "_advance_frostbite": status_state._find_frostbite,
            }[_name]
            status = finder(actor)
            if (
                actor is not overlay.player
                or status is None
                or not is_enemy_combatant(status.source)
                or not overlay.active
            ):
                return _original(status_state, actor)
            health = actor.health
            original_take_damage = health.take_damage

            def protected_tick_damage(amount):
                adjusted = overlay.protect_damage(
                    actor,
                    amount,
                    source_kind="status",
                )
                return original_take_damage(adjusted)

            health.take_damage = protected_tick_damage
            try:
                return _original(status_state, actor)
            finally:
                del health.take_damage

        setattr(StatusState, name, status_tick)

    try:
        yield overlay
    finally:
        overlay.close()
        combat_resolver._momentum_incoming_mitigation = original_mitigation
        for name, original in original_status_methods.items():
            setattr(StatusState, name, original)


def _momentum_for_experiment(route_id, surface_momentum_enabled):
    if not isinstance(surface_momentum_enabled, bool):
        raise TypeError("surface_momentum_enabled must be a bool")
    return MomentumState(
        enabled=(
            surface_momentum_enabled
            if route_id == "surface"
            else True
        )
    )


def _apply_mana_cost_profile(player_state, profile_id):
    if profile_id not in {"current", "experimental"}:
        raise ValueError(f"unknown Mana cost profile: {profile_id!r}")
    if profile_id == "current" or player_state.drifter_id != "azhvielle":
        return None

    original_moves = tuple(player_state.character.combat_moves)
    player_state.character.combat_moves = [
        replace(move, resource_cost=AZHVIELLE_EXPERIMENTAL_MANA_COSTS[move.name])
        if move.name in AZHVIELLE_EXPERIMENTAL_MANA_COSTS
        else move
        for move in original_moves
    ]
    return original_moves


def _restore_mana_cost_profile(player_state, original_moves):
    if original_moves is not None:
        player_state.character.combat_moves = list(original_moves)


def _resolve_experiment_id(surface_momentum_enabled, mana_cost_profile):
    for experiment_id, config in EXPERIMENT_CONFIGS.items():
        if config == {
            "surface_momentum_enabled": surface_momentum_enabled,
            "mana_cost_profile": mana_cost_profile,
        }:
            return experiment_id
    raise ValueError("Surface Momentum and Mana settings must match C0-C3")


def _momentum_snapshot(trace, mode, positions_at_start):
    positions = list(positions_at_start)
    for turn in trace:
        positions.extend((turn["before"]["momentum"], turn["after"]["momentum"]))
    compact = []
    for position in positions:
        if not compact or compact[-1] != position:
            compact.append(position)
    return {"mode": mode, "positions": compact}


def _spell_resource_summary(turns):
    summary = {name: {"casts": 0, "mana_spent": 0} for name in AZHVIELLE_MANA_MOVE_NAMES}
    for turn in turns:
        for command in turn.get("commands", ()):
            move_name = command.get("move")
            if move_name in summary:
                summary[move_name]["casts"] += 1
        for event in turn.get("events", ()):
            if event.get("action") not in summary or not event.get("accepted"):
                continue
            summary[event["action"]]["mana_spent"] += event.get("mana_spent", 0)
    return summary


def choose_strategy_move(drifter_id, strategy_id, battle, view, target_policy="threat_rank", move_counts=None):
    """Choose an authored move using that Drifter's actual combat state."""
    enabled = [option for option in view.move_options if option.enabled]
    if not enabled:
        raise RuntimeError("strategy received no enabled combat move")
    enabled_names = {option.selection_key for option in enabled}
    player = battle.player_state
    moves = {move.name: move for move in player.combat_moves}

    if drifter_id == "branoc" and strategy_id == "brace_ironwake":
        if battle.combat_state.brace_incoming_protection_active(player):
            heavy_follow_up = next(
                (
                    option.selection_key
                    for option in enabled
                    if getattr(moves.get(option.selection_key), "mechanic", None)
                    == "heavy_attack"
                    and battle.combat_state.brace_follow_up_damage_bonus_percent(
                        player,
                        moves[option.selection_key].mechanic,
                    )
                ),
                None,
            )
            if heavy_follow_up is not None:
                return heavy_follow_up
        brace_move = next(
            (
                option.selection_key
                for option in enabled
                if getattr(moves.get(option.selection_key), "mechanic", None)
                == "brace"
            ),
            None,
        )
        if brace_move is not None:
            return brace_move

    if drifter_id == "azhvielle" and strategy_id == "freeze_budgeted":
        used = (move_counts or {}).get("Mournglass Bloom", 0)
        frost_move = next(
            (
                option.selection_key
                for option in enabled
                if getattr(moves.get(option.selection_key), "mechanic", None)
                == "frost_attack"
                or option.selection_key == "Mournglass Bloom"
            ),
            None,
        )
        if frost_move is not None and used < 3:
            return frost_move
        free_moves = [
            option
            for option in enabled
            if moves.get(option.selection_key) is not None
            and moves[option.selection_key].resource_type is ResourceType.NONE
        ]
        return _highest_value_move(free_moves or enabled, moves)

    if drifter_id == "azhvielle" and strategy_id == "freeze_control":
        frost_move = next(
            (
                option.selection_key
                for option in enabled
                if getattr(moves.get(option.selection_key), "mechanic", None)
                == "frost_attack"
                or option.selection_key in {"Mournglass Bloom", "Court Without Dawn"}
            ),
            None,
        )
        if frost_move is not None:
            return frost_move

    if drifter_id == "azhvielle" and strategy_id == "freeze_cycle":
        frost_move = next(
            (
                option.selection_key
                for option in enabled
                if getattr(moves.get(option.selection_key), "mechanic", None)
                == "frost_attack"
                or option.selection_key == "Mournglass Bloom"
            ),
            None,
        )
        has_charged_target = any(
            battle.combat_state.frost_charge_count(player, enemy) >= 3
            for enemy in battle.enemies
            if enemy.is_alive()
        )
        if frost_move is not None and not has_charged_target:
            return frost_move
        non_frost_moves = [
            option
            for option in enabled
            if moves.get(option.selection_key) is not None
            and getattr(moves[option.selection_key], "mechanic", None)
            != "frost_attack"
        ]
        if non_frost_moves:
            return _highest_value_move(
                non_frost_moves,
                moves,
                favor_damage=True,
            )
        if frost_move is not None:
            return frost_move

    if drifter_id == "azhvielle" and strategy_id == "arcane_loop":
        rupture = next(
            (name for name in ("Gravemantle Rupture", "Sepulcher Convergence") if name in enabled_names),
            None,
        )
        if rupture is not None and not battle.combat_state.arcane_overcharge_active(player):
            return rupture
        if battle.combat_state.arcane_overcharge_active(player):
            spells = [
                option
                for option in enabled
                if getattr(moves.get(option.selection_key), "is_spell", False)
                and getattr(moves.get(option.selection_key), "mechanic", None)
                != "gravemantle_rupture"
            ]
            if spells:
                return _highest_value_move(
                    spells,
                    moves,
                    exclude_mechanics={"gravemantle_rupture"},
                    favor_damage=True,
                )

    if drifter_id == "zhaivra" and strategy_id in {"prepared_poison", "prepared_fire"}:
        if player.character_run_state.prepared_infusion() is not None:
            infused = next(
                (name for name in enabled_names if getattr(moves.get(name), "mechanic", None) == "infused_barb"),
                None,
            )
            if infused is not None:
                return infused

    if drifter_id == "joruun" and strategy_id in {"storm_single", "storm_full"}:
        target = _preferred_enemy(battle, strategy_id, target_policy)
        if target is not None and _storm_setup_is_worthwhile(target):
            conductive = battle.combat_state.conductive_active(player, target)
            turbulence = battle.combat_state.turbulence_active(player, target)
            if conductive and turbulence:
                payoff = next((name for name in ("Lightning Palm", "Thunder Through the Staff", "Three Currents, One Sky") if name in enabled_names), None)
                if payoff is not None:
                    return payoff
            if strategy_id == "storm_full":
                if not conductive:
                    setup = next((name for name in ("Hydro Whip", "Floodgate Turn") if name in enabled_names), None)
                    if setup is not None:
                        return setup
                if not turbulence:
                    setup = next((name for name in ("Tempest Surge", "Gale-Split Current", "Horizon-Breaking Torrent") if name in enabled_names), None)
                    if setup is not None:
                        return setup
            else:
                if not turbulence:
                    setup = next((name for name in ("Tempest Surge", "Gale-Split Current", "Horizon-Breaking Torrent") if name in enabled_names), None)
                    if setup is not None:
                        return setup
            payoff = next((name for name in ("Lightning Palm", "Thunder Through the Staff", "Three Currents, One Sky") if name in enabled_names), None)
            if payoff is not None:
                return payoff

    return _highest_value_move(
        enabled,
        moves,
        favor_damage=drifter_id in {"zhaivra", "joruun"},
    )


def choose_strategy_target(battle, view, strategy_id, target_policy="threat_rank"):
    options = [option for option in view.target_options if option.enabled]
    if not options:
        raise RuntimeError("strategy received no enabled enemy target")
    enemies = battle.enemies
    candidates = []
    for option in options:
        index = int(option.target_id.rsplit("_", 1)[1]) - 1
        enemy = enemies[index]
        candidates.append((option, enemy))

    if strategy_id == "freeze_cycle":
        charging = [
            pair
            for pair in candidates
            if 0 < battle.combat_state.frost_charge_count(
                battle.player_state,
                pair[1],
            ) < 3
        ]
        if charging:
            return min(
                charging,
                key=lambda pair: (
                    -battle.combat_state.frost_charge_count(
                        battle.player_state,
                        pair[1],
                    ),
                    _threat_rank(pair[1]),
                    -pair[1].health.current,
                    pair[0].target_id,
                ),
            )[0].target_id
        non_frozen = [
            pair
            for pair in candidates
            if not battle.combat_state.frozen_active(pair[1])
        ]
        if non_frozen:
            candidates = non_frozen

    if strategy_id in {"freeze_control", "freeze_budgeted"}:
        charged = [
            pair
            for pair in candidates
            if battle.combat_state.frost_charge_count(battle.player_state, pair[1])
        ]
        if charged:
            return min(
                charged,
                key=lambda pair: (
                    -battle.combat_state.frost_charge_count(battle.player_state, pair[1]),
                    _threat_rank(pair[1]),
                    pair[0].target_id,
                ),
            )[0].target_id

    setup_candidates = []
    if battle.player_state.drifter_id == "joruun":
        for option, enemy in candidates:
            if (
                battle.combat_state.conductive_active(battle.player_state, enemy)
                and battle.combat_state.turbulence_active(battle.player_state, enemy)
            ):
                return option.target_id
            conductive = battle.combat_state.conductive_active(battle.player_state, enemy)
            turbulence = battle.combat_state.turbulence_active(battle.player_state, enemy)
            if conductive != turbulence:
                setup_candidates.append((option, enemy))
    if setup_candidates:
        return min(
            setup_candidates,
            key=lambda pair: (
                _threat_rank(pair[1]),
                -pair[1].health.current,
                pair[0].target_id,
            ),
        )[0].target_id

    if strategy_id in {"prepared_poison", "prepared_fire"}:
        status_active = (
            battle.combat_state.poison_active
            if strategy_id == "prepared_poison"
            else battle.combat_state.burn_active
        )
        marked = [pair for pair in candidates if status_active(pair[1])]
        if marked:
            return min(marked, key=lambda pair: (pair[1].health.current, pair[0].target_id))[0].target_id

    if any(enemy.archetype_id == "goblin_lord" for _, enemy in candidates):
        if target_policy == "boss_lord_first":
            lord = next((option for option, enemy in candidates if enemy.archetype_id == "goblin_lord"), None)
            if lord is not None:
                return lord.target_id
        elif target_policy == "boss_adds_first":
            adds = [pair for pair in candidates if pair[1].archetype_id != "goblin_lord"]
            if adds:
                return min(adds, key=lambda pair: (pair[1].health.current, _threat_rank(pair[1]), pair[0].target_id))[0].target_id
        status_target = min(
            candidates,
            key=lambda pair: (
                _threat_rank(pair[1]),
                pair[1].health.current,
                pair[0].target_id,
            ),
        )
        return status_target[0].target_id

    return min(
        candidates,
        key=lambda pair: (
            _threat_rank(pair[1]),
            pair[1].health.current,
            pair[0].target_id,
        ),
    )[0].target_id


def _threat_rank(enemy):
    return {
        "goblin_shaman": 0,
        "goblin_elite": 1,
        "goblin_warrior": 2,
        "goblin": 3,
        "goblin_lord": 4,
    }.get(enemy.archetype_id, 5)


def _preferred_enemy(battle, strategy_id, target_policy="threat_rank"):
    living = [enemy for enemy in battle.enemies if enemy.is_alive()]
    if not living:
        return None
    if battle.player_state.drifter_id == "joruun":
        partial = [
            enemy
            for enemy in living
            if battle.combat_state.conductive_active(battle.player_state, enemy)
            != battle.combat_state.turbulence_active(battle.player_state, enemy)
        ]
        if partial:
            return min(partial, key=lambda enemy: (_threat_rank(enemy), -enemy.health.current))
    lord = next((enemy for enemy in living if enemy.archetype_id == "goblin_lord"), None)
    if lord is not None and target_policy == "boss_lord_first":
        return lord
    if lord is not None and target_policy == "boss_adds_first":
        adds = [enemy for enemy in living if enemy.archetype_id != "goblin_lord"]
        if adds:
            return min(adds, key=lambda enemy: (enemy.health.current, _threat_rank(enemy)))
    return min(living, key=lambda enemy: (_threat_rank(enemy), enemy.health.current))


def _storm_setup_is_worthwhile(enemy):
    return enemy.archetype_id == "goblin_shaman" or enemy.health.current >= 65


def _highest_value_move(options, moves, *, exclude_mechanics=(), favor_damage=False):
    candidates = []
    for option in options:
        move = moves.get(option.selection_key)
        if move is None:
            continue
        if getattr(move, "mechanic", None) in exclude_mechanics:
            continue
        expected = move.power * move.accuracy
        if move.resource_type is ResourceType.MANA and not favor_damage:
            expected = expected / max(1, move.resource_cost)
        candidates.append((expected, option.selection_key))
    if not candidates:
        return options[0].selection_key
    return max(candidates, key=lambda pair: (pair[0], pair[1]))[1]


def _should_prepare_infusion(player, strategy_id, battle):
    if player.drifter_id != "zhaivra" or strategy_id not in {"prepared_poison", "prepared_fire"}:
        return False
    if not any(enemy.archetype_id == "goblin_lord" for enemy in battle.enemies):
        return False
    run_state = player.character_run_state
    if not run_state.supports_payload("infused_barb") or run_state.prepared_infusion() is not None:
        return False
    if strategy_id == "prepared_poison":
        requirements = {"deep_coal": 1, "night_berry": 1}
    else:
        requirements = {"ember_shard": 1, "deep_coal": 1}
    return run_state.has_items(requirements)


def _choose_player_action(view, battle, strategy_id, action_policy="guarded"):
    if action_policy == "boss_pressure":
        action_policy = (
            "pressure"
            if any(enemy.archetype_id == "goblin_lord" for enemy in battle.enemies)
            else "guarded"
        )
    options = {option.intent: option for option in view.action_options}
    player = battle.player_state
    hp_percent = player.health.current * 100 // max(1, player.health.maximum)
    if action_policy == "control_first" and hp_percent > 20:
        if player.drifter_id == "azhvielle" and strategy_id in {"freeze_control", "freeze_budgeted"}:
            frost_ready = any(
                battle.combat_state.frost_charge_count(player, enemy) >= 2
                for enemy in battle.enemies
                if enemy.is_alive()
            )
            frost_available = any(
                getattr(move, "mechanic", None) == "frost_attack"
                for move in player.combat_moves
            )
            if frost_ready and frost_available:
                return ChooseAction(ActionIntent.ATTACK), {"action": "complete_frost_control"}
        if player.drifter_id == "joruun" and strategy_id in {"storm_single", "storm_full"}:
            storm_ready = any(
                battle.combat_state.conductive_active(player, enemy)
                and battle.combat_state.turbulence_active(player, enemy)
                for enemy in battle.enemies
                if enemy.is_alive()
            )
            if storm_ready:
                return ChooseAction(ActionIntent.ATTACK), {"action": "complete_storm_sequence"}
    if _should_prepare_infusion(player, strategy_id, battle) and options.get(ActionIntent.ITEMS, None) and options[ActionIntent.ITEMS].enabled:
        return ChooseAction(ActionIntent.ITEMS), {"action": "prepare_infusion"}
    if options.get(ActionIntent.HEALING_POTION) and options[ActionIntent.HEALING_POTION].enabled and hp_percent <= 45:
        return ChooseAction(ActionIntent.HEALING_POTION), {"action": "healing_potion"}
    if options.get(ActionIntent.MANA_POTION) and options[ActionIntent.MANA_POTION].enabled and player.mana_resource.current * 100 <= max(1, player.mana_resource.maximum) * 25:
        return ChooseAction(ActionIntent.MANA_POTION), {"action": "mana_potion"}
    if view.super_meter.activation_offered:
        return ChooseAction(ActionIntent.SUPER), {"action": "super"}
    heal_threshold = 30 if action_policy == "pressure" else 52
    if options.get(ActionIntent.HEAL) and options[ActionIntent.HEAL].enabled and hp_percent <= heal_threshold:
        return ChooseAction(ActionIntent.HEAL), {"action": "heal"}
    if action_policy != "pressure" and options.get(ActionIntent.DEFEND) and options[ActionIntent.DEFEND].enabled and hp_percent <= 38:
        return ChooseAction(ActionIntent.DEFEND), {"action": "defend"}
    return ChooseAction(ActionIntent.ATTACK), {"action": "attack"}


def _choose_input(view, battle, drifter_id, strategy_id, target_policy, action_policy, move_counts):
    phase = view.interaction_phase
    if phase is InteractionPhase.ACTIONS:
        return _choose_player_action(view, battle, strategy_id, action_policy)
    if phase in {InteractionPhase.REGULAR_MOVES, InteractionPhase.SUPER_MOVES, InteractionPhase.HEALING_MOVES}:
        move = choose_strategy_move(drifter_id, strategy_id, battle, view, target_policy, move_counts)
        return ChooseMove(move), {"move": move}
    if phase is InteractionPhase.TARGETS:
        target = choose_strategy_target(battle, view, strategy_id, target_policy)
        return ChooseTarget(target), {"target": target}
    if phase is InteractionPhase.HEALING_TARGETS:
        target = min(view.healing_target_options, key=lambda option: (option.hp_current * 100 // max(1, option.hp_maximum), option.target_id))
        return ChooseHealingTarget(target.target_id, item_id=view.healing_item_id), {"healing_target": target.target_id}
    if phase is InteractionPhase.INVENTORY:
        desired = ("deep_coal", "night_berry") if strategy_id == "prepared_poison" else ("ember_shard", "deep_coal")
        item = next((option for item_id in desired for option in view.inventory_items if option.item_id == item_id and option.enabled), None)
        if item is None:
            return GoBack(), {"inventory": "cancel_no_recipe"}
        return ChooseInventoryItem(item.item_id), {"inventory_item": item.item_id}
    if phase is InteractionPhase.INVENTORY_ITEM:
        use = next((option for option in view.inventory_commands if option.command is InventoryCommand.USE and option.enabled), None)
        if use is None:
            return GoBack(), {"inventory": "cancel_use_unavailable"}
        return ChooseInventoryCommand(InventoryCommand.USE), {"inventory_command": "use"}
    if phase is InteractionPhase.INVENTORY_COMBINATION:
        desired = ("night_berry", "deep_coal") if strategy_id == "prepared_poison" else ("deep_coal", "ember_shard")
        companion = next((option for item_id in desired for option in view.inventory_companions if option.item_id == item_id and option.enabled), None)
        if companion is None:
            return GoBack(), {"inventory": "cancel_no_companion"}
        return ChooseInventoryCompanion(companion.item_id), {"inventory_companion": companion.item_id}
    if phase is InteractionPhase.INVENTORY_CONFIRMATION:
        return ConfirmInventoryUse(True), {"inventory_confirmed": True}
    raise RuntimeError(f"unsupported starting-viability phase: {phase.value}")


def _serialize_combatant(member):
    return {
        "drifter_id": member.drifter_id,
        "level": member.level_state.current,
        "hp": {"current": member.health.current, "maximum": member.health.maximum},
        "mana": {"current": member.mana_resource.current, "maximum": member.mana_resource.maximum},
        "attributes": member.stats.as_dict(),
        "effective_attributes": {
            name: member.effective_stat(name)
            for name in member.stats.as_dict()
        },
        "equipment": {
            slot: None if item is None else {
                "item_id": item.item_id,
                "name": getattr(item, "display_name", getattr(item, "name", item.item_id)),
                "stat_bonuses": dict(getattr(item, "stat_bonuses", {}) or {}),
            }
            for slot, item in member.equipment.items()
        },
        "equipment_refs": member.equipped_equipment_ids,
        "signature_weapon": member.signature_weapon_state.snapshot(),
        "active_skills": list(member.purchased_active_skill_ids),
        "passive_skills": list(member.purchased_passive_skill_ids),
        "equipped_normal_move_ids": list(member.equipped_normal_move_ids),
        "available_normal_move_ids": list(member.available_normal_move_ids),
        "available_super_move_ids": list(member.available_super_move_ids),
        "growth_points": member.growth_points,
        "character_run_state": member.character_run_state.snapshot(),
        "moves": [
            {
                "name": move.name,
                "mechanic": move.mechanic,
                "power": move.power,
                "accuracy": move.accuracy,
                "resource_type": move.resource_type.value,
                "resource_cost": move.resource_cost,
            }
            for move in member.combat_moves
        ],
    }


def _enemy_composition(enemies):
    return [
        {
            "target_id": f"enemy_{index}",
            "archetype_id": enemy.archetype_id,
            "name": enemy.display_name,
            "tier": enemy.tier,
            "rank": enemy.rank.value,
            "hp": {"current": enemy.health.current, "maximum": enemy.health.maximum},
            "mana": {"current": enemy.mana_resource.current, "maximum": enemy.mana_resource.maximum},
            "attributes": enemy.stats.as_dict(),
            "moves": [
                {"name": move.name, "power": move.power, "accuracy": move.accuracy, "resource_cost": move.resource_cost}
                for move in enemy.combat_moves
            ],
        }
        for index, enemy in enumerate(enemies, start=1)
    ]


def _status_snapshot(battle, actor, target):
    state = battle.combat_state
    return {
        "burn": state.burn_active(target),
        "poison": state.poison_active(target),
        "frost_charges": state.frost_charge_count(actor, target),
        "frozen": state.frozen_active(target),
        "frostbite": state.frostbite_active(target),
        "conductive": state.conductive_active(actor, target),
        "turbulence": state.turbulence_active(actor, target),
        "stunned": state.stun_active(target),
    }


def _combat_snapshot(battle):
    actor = battle.player_state
    return {
        "player": {
            "hp": actor.health.current,
            "mana": actor.mana_resource.current,
            "super": actor.super_resource.current,
        },
        "enemies": [
            {
                "target_id": f"enemy_{index}",
                "archetype_id": enemy.archetype_id,
                "hp": enemy.health.current,
                "statuses": _status_snapshot(battle, actor, enemy),
            }
            for index, enemy in enumerate(battle.enemies, start=1)
        ],
        "momentum": battle.combat_state.momentum.position,
    }


def _serialize_log(entry):
    return {
        "type": entry.event_type.value,
        "actor": entry.actor_name,
        "target": entry.target_name,
        "action": entry.action_name,
        "reason": entry.reason,
        "rejection_reason": (
            entry.rejection_reason.value
            if entry.rejection_reason is not None
            else None
        ),
        "accepted": entry.accepted,
        "hit": entry.hit,
        "amount": entry.amount,
        "critical": entry.critical,
        "mana_spent": entry.resource_spent,
        "statuses": list(entry.statuses_applied),
        "outcomes": [
            {
                "type": outcome.outcome_type.value,
                "target": outcome.target.value,
                "amount": outcome.amount,
                "charge_count": outcome.charge_count,
            }
            for outcome in entry.outcomes
        ],
    }


def _play_battle(
    session,
    view,
    *,
    drifter_id,
    strategy_id,
    target_policy,
    action_policy,
    battle=None,
):
    battle = session.active_battle or battle
    if battle is None:
        raise RuntimeError("battle view has no active battle")
    entry = {
        "player": _serialize_combatant(battle.player_state),
        "enemies": _enemy_composition(battle.enemies),
        "opening_events": [_serialize_log(row) for row in view.log_entries],
    }
    trace = []
    move_counts = {}
    turn = None
    command_count = 0
    while isinstance(view, BattleView) and view.interaction_phase is not InteractionPhase.COMPLETE:
        if view.interaction_phase is InteractionPhase.ACTIONS:
            if turn is not None:
                turn["after"] = _combat_snapshot(battle)
                turn["events"] = [_serialize_log(row) for row in view.log_entries]
                trace.append(turn)
            turn = {
                "before": _combat_snapshot(battle),
                "commands": [],
            }
        command, decision = _choose_input(view, battle, drifter_id, strategy_id, target_policy, action_policy, move_counts)
        turn["commands"].append(decision)
        if decision.get("move") is not None:
            move_counts[decision["move"]] = move_counts.get(decision["move"], 0) + 1
        command_count += 1
        if command_count > MAX_TURN_COMMANDS * max(1, len(battle.enemies)) * 100:
            raise RuntimeError("combat driver exceeded its bounded command guard")
        view = session.submit(command)
    if turn is not None:
        turn["after"] = _combat_snapshot(battle)
        final_view = view if isinstance(view, BattleView) else battle.current_view()
        turn["events"] = [_serialize_log(row) for row in final_view.log_entries]
        trace.append(turn)

    if battle is not None:
        winner = battle.winner
    else:
        winner = None
    while isinstance(view, BattleView):
        view = session.current_view()
    return view, winner, entry, trace


def _save_port(storage_root, scenario_id):
    scenario_root = Path(storage_root) / scenario_id
    profile_id = UUID("00000000-0000-4000-8000-000000000001")
    return build_default_save_port(
        storage_root=scenario_root / "profiles",
        legacy_path=scenario_root / "legacy.json",
        profile_id_factory=lambda: profile_id,
        client_save_id_factory=lambda: UUID(int=2),
    )


def _counterfactual_boss_enemies(enemies, composition_policy):
    if composition_policy == "authored":
        return tuple(enemies)
    if composition_policy == "lord_plus_goblin":
        return tuple(enemy for enemy in enemies if enemy.archetype_id != "goblin_warrior")
    if composition_policy == "lord_plus_warrior":
        return tuple(enemy for enemy in enemies if enemy.archetype_id != "goblin")
    if composition_policy == "lord_only":
        return tuple(enemy for enemy in enemies if enemy.archetype_id == "goblin_lord")
    raise ValueError(f"unknown Surface boss composition: {composition_policy}")


def _counterfactual_encounter_enemies(enemies, archetype_ids):
    if not isinstance(archetype_ids, (tuple, list)):
        raise TypeError("counterfactual archetype IDs must be a sequence")
    remaining = list(enumerate(enemies))
    adjusted = []
    for index, archetype_id in enumerate(archetype_ids):
        match = next(
            (
                position
                for position, (original_index, enemy) in enumerate(remaining)
                if original_index == index and enemy.archetype_id == archetype_id
            ),
            None,
        )
        if match is None:
            match = next(
                (
                    position
                    for position, (_, enemy) in enumerate(remaining)
                    if enemy.archetype_id == archetype_id
                ),
                None,
            )
        if match is not None:
            _, enemy = remaining.pop(match)
            adjusted.append(enemy)
            continue
        tier_source = enemies[min(index, len(enemies) - 1)] if enemies else None
        adjusted.append(
            create_enemy_state(
                archetype_id,
                tier=tier_source.tier if tier_source is not None else 0,
            )
        )
    return tuple(adjusted)


def scale_surface_enemy_health(enemies, percent):
    """Scale per-battle enemy instances for a diagnostic Surface scenario."""
    if isinstance(percent, bool) or not isinstance(percent, int) or not 1 <= percent <= 100:
        raise ValueError("Surface enemy HP percent must be an integer from 1 to 100")

    evidence = []
    for enemy in enemies:
        before = {
            "current": enemy.health.current,
            "maximum": enemy.health.maximum,
        }
        maximum = max(1, before["maximum"] * percent // 100)
        current = (
            0
            if before["current"] <= 0
            else min(maximum, max(1, before["current"] * percent // 100))
        )
        enemy.health.maximum = maximum
        enemy.health.current = current
        evidence.append({
            "archetype_id": enemy.archetype_id,
            "before": before,
            "after": {"current": current, "maximum": maximum},
        })
    return evidence


def _cumulative_experience(player):
    level = player.level_state.current
    earned_before_level = sum(
        xp_required_for_next_level(previous_level)
        for previous_level in range(1, level)
    )
    return earned_before_level + player.exp_state.current


def _run_surface_viability_scenario(
    drifter_id,
    strategy_id,
    *,
    seed,
    growth_profile="specialist",
    advancement_policy="skills_first",
    target_policy="threat_rank",
    action_policy="guarded",
    boss_composition="authored",
    encounter_composition_overrides=None,
    experiment_id=None,
    surface_momentum_enabled=True,
    mana_cost_profile="current",
    surface_relic="none",
    surface_enemy_hp_percent=100,
    production_configuration=False,
    battle_class=None,
    max_battle_attempts=100,
    max_failures_per_encounter=8,
    storage_root,
    _relic_overlay,
):
    if drifter_id not in STRATEGIES or strategy_id not in STRATEGIES[drifter_id]:
        raise ValueError(f"unsupported strategy {strategy_id!r} for {drifter_id!r}")
    if advancement_policy not in chronological.ADVANCEMENT_POLICY_IDS:
        raise ValueError(f"unknown advancement policy: {advancement_policy}")
    if not isinstance(production_configuration, bool):
        raise TypeError("production_configuration must be a boolean")
    if battle_class is not None and not callable(battle_class):
        raise TypeError("battle_class must be callable")
    if production_configuration and (
        experiment_id is not None
        or not surface_momentum_enabled
        or mana_cost_profile != "current"
        or surface_relic != "none"
        or surface_enemy_hp_percent != 100
        or boss_composition != "authored"
        or encounter_composition_overrides
        or battle_class is None
    ):
        raise ValueError(
            "production qualification cannot use diagnostic combat overrides"
        )
    if (
        isinstance(surface_enemy_hp_percent, bool)
        or not isinstance(surface_enemy_hp_percent, int)
        or not 1 <= surface_enemy_hp_percent <= 100
    ):
        raise ValueError("Surface enemy HP percent must be an integer from 1 to 100")
    resolved_experiment_id = (
        "production_authored_route_configuration"
        if production_configuration
        else _resolve_experiment_id(
            surface_momentum_enabled,
            mana_cost_profile,
        )
    )
    if experiment_id is not None and experiment_id != resolved_experiment_id:
        raise ValueError("experiment_id does not match its Surface settings")
    experiment_id = resolved_experiment_id
    encounter_composition_overrides = dict(encounter_composition_overrides or {})
    for encounter_id, archetype_ids in encounter_composition_overrides.items():
        if encounter_id not in {
            "surface_warrior_pair",
            "surface_shaman_pair",
            "surface_goblin_lord",
        }:
            raise ValueError(
                f"unsupported Surface encounter override: {encounter_id!r}"
            )
        if not isinstance(archetype_ids, (tuple, list)):
            raise TypeError("counterfactual archetype IDs must be a sequence")
        if not all(isinstance(value, str) for value in archetype_ids):
            raise TypeError("counterfactual archetype IDs must be strings")
        allowed_overrides = {
            "surface_warrior_pair": {("goblin", "goblin_warrior")},
            "surface_shaman_pair": {("goblin", "goblin_shaman")},
            "surface_goblin_lord": {("goblin_lord", "goblin")},
        }
        if tuple(archetype_ids) not in allowed_overrides[encounter_id]:
            raise ValueError(
                f"unsupported counterfactual roster for {encounter_id!r}"
            )
    scenario_id = f"{drifter_id}-{strategy_id}-{seed}"
    game_state = create_new_game(drifter_id)
    _relic_overlay.attach(game_state.player_state)
    original_moves = (
        None
        if production_configuration
        else _apply_mana_cost_profile(game_state.player_state, mana_cost_profile)
    )
    battle_rng = random.Random(seed)
    run_event_rng = random.Random(seed ^ 0xB202612)
    save_port = _save_port(storage_root, scenario_id)

    battle_launch_profiles = []
    battle_objects = []
    session_ref = [None]

    def tracked_battle_factory(player, enemies, **kwargs):
        route_id = session_ref[0].game_state.overworld_state.active_route_id
        route_node_id = session_ref[0].game_state.overworld_state.current_route_node_id
        enemy_hp_scale = [] if production_configuration else (
            scale_surface_enemy_health(enemies, surface_enemy_hp_percent)
            if route_id == "surface"
            else []
        )
        momentum = None if production_configuration else _momentum_for_experiment(
            route_id,
            surface_momentum_enabled,
        )
        if not production_configuration:
            # Historical balance studies own their experimental settings;
            # do not compound them with the newly authored production route.
            kwargs["enemy_damage_retained_percent"] = 100
            kwargs["momentum_enabled"] = momentum.enabled
        kwargs["defer_start"] = True
        launch_profile = {
            "route_id": route_id,
            "player": _serialize_combatant(player),
            "relevant_move_costs": {
                move.name: move.resource_cost
                for move in player.character.combat_moves
                if move.name in AZHVIELLE_MANA_MOVE_NAMES
            },
            "enemies": _enemy_composition(enemies),
            "surface_enemy_hp_percent": (
                surface_enemy_hp_percent if route_id == "surface" else 100
            ),
            "enemy_hp_scale": enemy_hp_scale,
        }
        battle = (battle_class or Battle)(player, enemies, rng=battle_rng, **kwargs)
        launch_profile["enemy_labels"] = list(battle.enemy_display_labels)
        if production_configuration:
            authored = get_route_spec(route_id).combat_configuration_for(
                route_node_id
            )
            expected = authored if authored is not None else (100, True)
            actual = (
                battle.combat_state.enemy_damage_retained_percent,
                battle.combat_state.momentum.enabled,
            )
            if actual != expected:
                raise RuntimeError(
                    "production Battle configuration diverged from authored route content"
                )
            launch_profile["route_node_id"] = route_node_id
            launch_profile["enemy_damage_retained_percent"] = actual[0]
            launch_profile["momentum_enabled"] = actual[1]
            momentum = battle.combat_state.momentum
        else:
            momentum = battle.combat_state.momentum
        launch_profile["momentum_mode"] = (
            "enabled"
            if getattr(momentum, "enabled", type(momentum) is MomentumState)
            else "disabled"
        )
        launch_profile["momentum_before_start"] = momentum.position
        battle.current_view()
        launch_profile["momentum_after_start"] = momentum.position
        battle_launch_profiles.append(launch_profile)
        battle_objects.append(battle)
        return battle

    session = OverworldSession(
        game_state,
        battle_factory=tracked_battle_factory,
        enemy_factory=create_enemy_state,
        save_port=save_port,
        run_event_rng=run_event_rng,
    )
    session_ref[0] = session
    result = {
        "scenario_id": scenario_id,
        "experiment_id": experiment_id,
        "production_configuration": production_configuration,
        "surface_momentum_enabled": (
            None if production_configuration else surface_momentum_enabled
        ),
        "mana_cost_profile": (
            "canonical" if production_configuration else mana_cost_profile
        ),
        "surface_relic": surface_relic,
        "surface_enemy_hp_percent": surface_enemy_hp_percent,
        "experimental_azh_mana_costs": (
            dict(AZHVIELLE_EXPERIMENTAL_MANA_COSTS)
            if drifter_id == "azhvielle" and mana_cost_profile == "experimental"
            else None
        ),
        "baseline_sha": BASELINE_SHA,
        "runtime": "authoritative Python session, Battle, resolver, progression, and settlement",
        "seed": seed,
        "drifter_id": drifter_id,
        "strategy_id": strategy_id,
        "target_policy": target_policy,
        "action_policy": action_policy,
        "boss_composition": boss_composition,
        "encounter_composition_overrides": {
            key: list(value)
            for key, value in encounter_composition_overrides.items()
        },
        "growth_profile": growth_profile,
        "advancement_policy": advancement_policy,
        "start": {"source": "create_new_game", **chronological._summary(game_state)},
        "start_member": _serialize_combatant(game_state.player_state),
        "battles": [],
        "rests": [],
        "progression_events": [],
        "stop_reason": None,
    }
    attempts_by_node = {}
    for _ in range(max_battle_attempts * 20):
        view = session.current_view()
        if view.screen is OverworldScreen.HUB:
            _relic_overlay.remove("surface_completed_hub_return")
            result["stop_reason"] = "hub_reached"
            break
        if view.screen is OverworldScreen.REST:
            before = chronological._summary(session.game_state)
            session.submit(ChooseOverworldAction(OverworldAction.REST))
            after = chronological._summary(session.game_state)
            result["rests"].append({
                "node_id": before["route_node_id"],
                "hp_before": before["health"]["current"],
                "hp_after": after["health"]["current"],
                "mana_before": before["mana"]["current"],
                "mana_after": after["mana"]["current"],
            })
            continue
        if view.screen is OverworldScreen.MAIN:
            if session.game_state.player_state.growth_points:
                chronological._spend_growth_points(
                    session,
                    drifter_id,
                    result["progression_events"],
                    growth_profile=growth_profile,
                    advancement_policy=advancement_policy,
                )
                view = session.current_view()
        option = view.contextual_route_option
        action = option.action if option is not None else None
        if action in {OverworldAction.ENTER_ENCOUNTER, OverworldAction.RETRY}:
            if len(result["battles"]) >= max_battle_attempts:
                result["stop_reason"] = "battle_attempt_limit"
                break
            node_id = session.game_state.overworld_state.current_route_node_id
            node = get_route_node_spec(node_id)
            state_before = chronological._summary(session.game_state)
            xp_before = _cumulative_experience(session.game_state.player_state)
            gold_before = session.game_state.player_state.gold
            original_battle_factory = session._battle_factory
            launch_profile_index = len(battle_launch_profiles)
            override_ids = encounter_composition_overrides.get(node.encounter_id)
            if override_ids is not None:
                def counterfactual_factory(player, enemies, **kwargs):
                    return original_battle_factory(
                        player,
                        _counterfactual_encounter_enemies(enemies, override_ids),
                        **kwargs,
                    )

                session._battle_factory = counterfactual_factory
            elif node_id == "surface_goblin_lord" and boss_composition != "authored":
                def counterfactual_factory(player, enemies, **kwargs):
                    return original_battle_factory(
                        player,
                        _counterfactual_boss_enemies(enemies, boss_composition),
                        **kwargs,
                    )

                session._battle_factory = counterfactual_factory
            try:
                battle_view = session.submit(ChooseOverworldAction(action))
            finally:
                session._battle_factory = original_battle_factory
            if not isinstance(battle_view, BattleView):
                result["stop_reason"] = f"encounter_start_failed:{node_id}"
                break
            if len(battle_launch_profiles) != launch_profile_index + 1:
                raise RuntimeError("encounter launch did not record exactly one battle profile")
            if len(battle_objects) != launch_profile_index + 1:
                raise RuntimeError("encounter launch did not retain exactly one battle")
            battle_start = battle_launch_profiles[launch_profile_index]
            battle = battle_objects[launch_profile_index]
            attempt = attempts_by_node.get(node_id, 0) + 1
            attempts_by_node[node_id] = attempt
            battle_view, winner, entry, trace = _play_battle(
                session,
                battle_view,
                drifter_id=drifter_id,
                strategy_id=strategy_id,
                target_policy=target_policy,
                action_policy=action_policy,
                battle=battle,
            )
            state_after = chronological._summary(session.game_state)
            row = {
                "node_id": node_id,
                "encounter_id": node.encounter_id,
                "encounter_kind": node.kind.value,
                "attempt": attempt,
                "winner": winner,
                "battle_start": battle_start,
                "driver_start": entry,
                "turns": trace,
                "momentum": _momentum_snapshot(
                    trace,
                    battle_start["momentum_mode"],
                    [
                        battle_start["momentum_before_start"],
                        battle_start["momentum_after_start"],
                    ],
                ),
                "state_before": state_before,
                "advancement_at_entry": {
                    "level": state_before["level"],
                    "growth_points": state_before["growth_points"],
                    "attributes": dict(state_before["stats"]),
                    "purchased_stat_points": dict(
                        state_before["advancement"]["purchased_stat_points"]
                    ),
                    "active_skill_ids": list(
                        state_before["advancement"]["purchased_active_skill_ids"]
                    ),
                    "passive_skill_ids": list(
                        state_before["advancement"]["purchased_passive_skill_ids"]
                    ),
                },
                "state_after": state_after,
                "xp_delta": _cumulative_experience(session.game_state.player_state) - xp_before,
                "gold_delta": session.game_state.player_state.gold - gold_before,
                "retry_available": (
                    session.current_view().contextual_route_option.action is OverworldAction.RETRY
                    if session.current_view().contextual_route_option is not None
                    else False
                ),
                "retry_restored_entry_resources": (
                    winner != "enemy"
                    or (
                        state_after["health"] == state_before["health"]
                        and state_after["mana"] == state_before["mana"]
                    )
                ),
            }
            if production_configuration:
                completion = getattr(battle, "qualification_completion", None)
                if completion is None:
                    raise RuntimeError(
                        "production qualification Battle did not capture its completed state"
                    )
                row["battle_end"] = completion["snapshot"]
                row["battle_end_capture"] = (
                    "Battle.submit_before_session_finalization"
                )
                if trace:
                    trace[-1]["after"] = completion["snapshot"]
                    trace[-1]["events"] = completion["events"]
            result["battles"].append(row)
            if winner == "enemy" and attempt >= max_failures_per_encounter:
                result["stop_reason"] = f"retry_cap:{node_id}"
                break
            continue
        if action is None:
            result["stop_reason"] = f"no_contextual_action:{view.screen.value}"
            break
        session.submit(ChooseOverworldAction(action))
    if result["stop_reason"] is None:
        result["stop_reason"] = "step_limit"
    _restore_mana_cost_profile(session.game_state.player_state, original_moves)
    result["mana_cost_override_restored"] = (
        tuple(session.game_state.player_state.character.combat_moves)
        == tuple(original_moves)
        if original_moves is not None
        else True
    )
    result["spell_usage"] = _spell_resource_summary(
        turn
        for battle in result["battles"]
        for turn in battle["turns"]
    )
    result["spell_costs_seen"] = {
        move_name: next(
            (
                profile["relevant_move_costs"][move_name]
                for profile in battle_launch_profiles
                if move_name in profile["relevant_move_costs"]
            ),
            None,
        )
        for move_name in AZHVIELLE_MANA_MOVE_NAMES
        if any(move_name in profile["relevant_move_costs"] for profile in battle_launch_profiles)
    }
    result["end"] = chronological._summary(session.game_state)
    first_recruitment_offer = available_recruitment_event(session.game_state)
    shared_gold = result["end"]["shared_gold"]
    result["first_recruitment"] = {
        "event_id": (
            first_recruitment_offer.event_id
            if first_recruitment_offer is not None
            else None
        ),
        "offered": first_recruitment_offer is not None,
        "cost": (
            first_recruitment_offer.cost
            if first_recruitment_offer is not None
            else None
        ),
        "shared_gold": shared_gold,
        "affordable": (
            first_recruitment_offer is not None
            and shared_gold >= first_recruitment_offer.cost
        ),
    }
    result["end_member"] = _serialize_combatant(session.game_state.player_state)
    result["surface_relic_evidence"] = _relic_overlay.report()
    result["level_events"] = [
        {
            "node_id": row["node_id"],
            "winner": row["winner"],
            "level_before": row["state_before"]["level"],
            "level_after": row["state_after"]["level"],
            "xp_delta": row["xp_delta"],
            "growth_points": row["state_after"]["growth_points"],
        }
        for row in result["battles"]
    ]
    return result


def run_surface_viability_scenario(
    drifter_id,
    strategy_id,
    *,
    surface_relic="none",
    **scenario_options,
):
    with _surface_relic_scope(surface_relic) as overlay:
        result = _run_surface_viability_scenario(
            drifter_id,
            strategy_id,
            surface_relic=surface_relic,
            _relic_overlay=overlay,
            **scenario_options,
        )
    result["surface_relic_evidence"]["active_after_scenario"] = overlay.active
    result["surface_relic_evidence"]["overlay_restored_after_scenario"] = not overlay.active
    result["surface_relic_evidence"]["removal_reason_after_scenario"] = overlay.removal_reason
    return result


def run_strategy_search(*, seeds, drifter_ids=None, max_failures_per_encounter=8, target_policy="threat_rank", action_policy="guarded", boss_composition="authored", storage_root):
    selected = tuple(drifter_ids or STRATEGIES)
    scenarios = []
    for drifter_id in selected:
        for strategy_id in STRATEGIES[drifter_id]:
            for seed in seeds:
                scenarios.append(
                    run_surface_viability_scenario(
                        drifter_id,
                        strategy_id,
                        seed=seed,
                        max_failures_per_encounter=max_failures_per_encounter,
                        target_policy=target_policy,
                        action_policy=action_policy,
                        boss_composition=boss_composition,
                        storage_root=storage_root,
                    )
                )
    return {
        "format": "dd-b2-starting-viability-evidence-v1",
        "baseline_sha": BASELINE_SHA,
        "qualification_scope": "Surface starting-character viability only",
        "failure_cap_per_node": max_failures_per_encounter,
        "seeds": list(seeds),
        "scenarios": scenarios,
    }


def run_momentum_mana_experiment(
    *,
    seeds,
    growth_profiles,
    max_failures_per_encounter=8,
    storage_root,
):
    seeds = tuple(seeds)
    growth_profiles = tuple(growth_profiles)
    if not seeds or not growth_profiles:
        raise ValueError("the experiment requires at least one seed and growth profile")
    unknown_profiles = set(growth_profiles) - set(chronological.GROWTH_PROFILE_IDS)
    if unknown_profiles:
        raise ValueError("unknown Growth Point profiles: {}".format(sorted(unknown_profiles)))

    scenarios = []
    for experiment_id, config in EXPERIMENT_CONFIGS.items():
        for drifter_id, plan_set in EXPERIMENT_STRATEGY_PLANS.items():
            if drifter_id in CHARACTER_STRATEGY_PLANS and isinstance(plan_set[0], str):
                plan_set = (plan_set,)
            for strategy_id, target_policy, action_policy in plan_set:
                for growth_profile in growth_profiles:
                    for seed in seeds:
                        scenario_storage = (
                            Path(storage_root)
                            / experiment_id
                            / drifter_id
                            / strategy_id
                            / growth_profile
                            / str(seed)
                        )
                        scenario = run_surface_viability_scenario(
                            drifter_id,
                            strategy_id,
                            seed=seed,
                            growth_profile=growth_profile,
                            target_policy=target_policy,
                            action_policy=action_policy,
                            experiment_id=experiment_id,
                            surface_momentum_enabled=config["surface_momentum_enabled"],
                            mana_cost_profile=config["mana_cost_profile"],
                            max_failures_per_encounter=max_failures_per_encounter,
                            storage_root=scenario_storage,
                        )
                        scenarios.append(scenario)
    return {
        "format": "dd-b2-surface-momentum-mana-experiment-v1",
        "baseline_sha": BASELINE_SHA,
        "measurement_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "chronological_tool_sha256": hashlib.sha256(
            Path(chronological.__file__).read_bytes()
        ).hexdigest(),
        "python_runtime": sys.version,
        "command": list(sys.argv),
        "runtime": "authoritative New Game, OverworldSession, Battle, combat resolver, progression, inventory, and settlement",
        "scope": "Surface starting viability; diagnostic-only Momentum and Azhvielle Mana-cost overlays",
        "paired_comparison": True,
        "surface_momentum_scope": "disabled only for route_id=surface; standard MomentumState is restored on every later route",
        "growth_profiles": list(growth_profiles),
        "seeds": list(seeds),
        "failure_cap_per_encounter": max_failures_per_encounter,
        "configs": {key: dict(value) for key, value in EXPERIMENT_CONFIGS.items()},
        "strategy_plans": {
            drifter_id: [
                {
                    "strategy_id": strategy_id,
                    "target_policy": target_policy,
                    "action_policy": action_policy,
                }
                for strategy_id, target_policy, action_policy in (
                    (plan_set,) if isinstance(plan_set[0], str) else plan_set
                )
            ]
            for drifter_id, plan_set in EXPERIMENT_STRATEGY_PLANS.items()
        },
        "experimental_azh_mana_costs": dict(AZHVIELLE_EXPERIMENTAL_MANA_COSTS),
        "scenarios": scenarios,
    }


def _decision_counts(turns):
    counts = {}
    for turn in turns:
        for decision in turn["commands"]:
            for key, value in decision.items():
                if value is None:
                    continue
                label = "{}={}".format(key, value)
                counts[label] = counts.get(label, 0) + 1
    return counts


def _summarize_scenario(scenario):
    encounters = {}
    for battle in scenario["battles"]:
        encounter = encounters.get(battle["node_id"])
        if encounter is None:
            encounter = {
                "node_id": battle["node_id"],
                "encounter_id": battle["encounter_id"],
                "enemy_composition": battle["battle_start"]["enemies"],
                "attempts": [],
            }
            encounters[battle["node_id"]] = encounter
        encounter["attempts"].append(
            {
                "attempt": battle["attempt"],
                "winner": battle["winner"],
                "battle_start": battle["battle_start"],
                "driver_start": battle["driver_start"],
                "state_before": battle["state_before"],
                "state_after": battle["state_after"],
                "xp_delta": battle["xp_delta"],
                "gold_delta": battle["gold_delta"],
                "retry_available": battle["retry_available"],
                "retry_restored_entry_resources": battle[
                    "retry_restored_entry_resources"
                ],
                "decision_counts": _decision_counts(battle["turns"]),
            }
        )
    return {
        "scenario_id": scenario["scenario_id"],
        "seed": scenario["seed"],
        "drifter_id": scenario["drifter_id"],
        "strategy_id": scenario["strategy_id"],
        "growth_profile": scenario["growth_profile"],
        "target_policy": scenario["target_policy"],
        "action_policy": scenario["action_policy"],
        "boss_composition": scenario["boss_composition"],
        "stop_reason": scenario["stop_reason"],
        "reached_hub": scenario["stop_reason"] == "hub_reached",
        "start_member": scenario["start_member"],
        "end_member": scenario["end_member"],
        "rests": scenario["rests"],
        "progression_events": scenario["progression_events"],
        "encounters": list(encounters.values()),
    }


def run_strategy_grid(
    *,
    cases,
    seeds,
    max_failures_per_encounter=8,
    storage_root,
):
    case_definitions = [dict(case) for case in cases]
    results = []
    for case_index, case in enumerate(case_definitions, start=1):
        for seed in seeds:
            scenario = run_surface_viability_scenario(
                case["drifter_id"],
                case["strategy_id"],
                seed=seed,
                growth_profile=case["growth_profile"],
                target_policy=case["target_policy"],
                action_policy=case["action_policy"],
                boss_composition=case["boss_composition"],
                max_failures_per_encounter=max_failures_per_encounter,
                storage_root=(
                    Path(storage_root)
                    / "{}-{}".format(case_index, seed)
                ),
            )
            summary = _summarize_scenario(scenario)
            summary["case_id"] = case["case_id"]
            results.append(summary)
    return {
        "format": "dd-b2-starting-viability-policy-grid-v1",
        "baseline_sha": BASELINE_SHA,
        "runtime": "authoritative Python session, Battle, resolver, progression, and settlement",
        "scope": "bounded character-specific Surface decision search",
        "failure_cap_per_encounter": max_failures_per_encounter,
        "seeds": list(seeds),
        "case_definitions": case_definitions,
        "results": results,
    }


def run_character_viability_study(
    *,
    seeds,
    compositions,
    growth_profile="specialist",
    advancement_policy="skills_first",
    surface_relic="none",
    max_failures_per_encounter=8,
    storage_root,
):
    scenarios = []
    for composition in compositions:
        for drifter_id, (strategy_id, target_policy, action_policy) in CHARACTER_STRATEGY_PLANS.items():
            for seed in seeds:
                scenarios.append(
                    run_surface_viability_scenario(
                        drifter_id,
                        strategy_id,
                        seed=seed,
                        growth_profile=growth_profile,
                        advancement_policy=advancement_policy,
                        target_policy=target_policy,
                        action_policy=action_policy,
                        boss_composition=composition,
                        surface_relic=surface_relic,
                        max_failures_per_encounter=max_failures_per_encounter,
                        storage_root=storage_root,
                    )
                )
    return {
        "format": "dd-b2-starting-viability-study-v1",
        "baseline_sha": BASELINE_SHA,
        "runtime": "authoritative Python session, Battle, resolver, progression, and settlement",
        "scope": "Surface starting-character viability and explicitly labeled boss-only counterfactuals",
        "growth_profile": growth_profile,
        "advancement_policy": advancement_policy,
        "surface_relic": surface_relic,
        "action_policies": {
            drifter_id: action_policy
            for drifter_id, (_, _, action_policy) in CHARACTER_STRATEGY_PLANS.items()
        },
        "failure_cap_per_encounter": max_failures_per_encounter,
        "seeds": list(seeds),
        "compositions": list(compositions),
        "strategy_plans": {
            drifter_id: {"strategy_id": strategy_id, "target_policy": target_policy}
            for drifter_id, (strategy_id, target_policy, _) in CHARACTER_STRATEGY_PLANS.items()
        },
        "scenarios": scenarios,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", action="store_true")
    parser.add_argument("--seeds", default="20261201,20261202,20261203")
    parser.add_argument("--growth-profile", choices=chronological.GROWTH_PROFILE_IDS, default="specialist")
    parser.add_argument(
        "--advancement-policy",
        choices=chronological.ADVANCEMENT_POLICY_IDS,
        default="skills_first",
    )
    parser.add_argument(
        "--surface-relic",
        choices=tuple(SURFACE_RELICS),
        default="none",
    )
    parser.add_argument(
        "--growth-profiles",
        default=",".join(EXPERIMENT_GROWTH_PROFILES),
        help="comma-separated profiles used with --experiment",
    )
    parser.add_argument("--retry-cap", type=int, default=8)
    parser.add_argument("--compositions", default="authored,lord_plus_goblin,lord_only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    seeds = tuple(int(value.strip()) for value in args.seeds.split(","))
    compositions = tuple(value.strip() for value in args.compositions.split(","))
    with tempfile.TemporaryDirectory(prefix="dd-b2-starting-viability-") as temporary:
        if args.experiment:
            growth_profiles = tuple(
                value.strip() for value in args.growth_profiles.split(",")
            )
            result = run_momentum_mana_experiment(
                seeds=seeds,
                growth_profiles=growth_profiles,
                max_failures_per_encounter=args.retry_cap,
                storage_root=temporary,
            )
        else:
            result = run_character_viability_study(
                seeds=seeds,
                compositions=compositions,
                growth_profile=args.growth_profile,
                advancement_policy=args.advancement_policy,
                surface_relic=args.surface_relic,
                max_failures_per_encounter=args.retry_cap,
                storage_root=temporary,
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as raw_output:
        with gzip.GzipFile(
            fileobj=raw_output,
            mode="wb",
            compresslevel=9,
            mtime=0,
        ) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8") as stream:
                json.dump(result, stream, indent=2, sort_keys=True)
                stream.write("\n")


if __name__ == "__main__":
    main()
