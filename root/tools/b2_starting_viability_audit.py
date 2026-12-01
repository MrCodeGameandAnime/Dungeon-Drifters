"""Bounded, character-specific Surface viability search on the real game runtime."""

from __future__ import annotations

import argparse
import gzip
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
from app.combat.move import ResourceType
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
from app.content.catalog import create_enemy_state, get_route_node_spec
from app.game.new_game import create_new_game
from app.game.overworld_session import OverworldSession
from app.persistence.bootstrap import build_default_save_port
from app.player.progression import xp_required_for_next_level
from app.player.run_items import InventoryCommand
from app.presentation.battle_models import BattleEventType, BattleView, InteractionPhase
from app.presentation.overworld_models import OverworldScreen


BASELINE_SHA = chronological.QUALIFIED_B1_BASELINE_SHA
STRATEGIES = {
    "branoc": ("reference",),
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
MAX_TURN_COMMANDS = 16


def choose_strategy_move(drifter_id, strategy_id, battle, view, target_policy="threat_rank", move_counts=None):
    """Choose an authored move using that Drifter's actual combat state."""
    enabled = [option for option in view.move_options if option.enabled]
    if not enabled:
        raise RuntimeError("strategy received no enabled combat move")
    enabled_names = {option.selection_key for option in enabled}
    player = battle.player_state
    moves = {move.name: move for move in player.combat_moves}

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


def _cumulative_experience(player):
    level = player.level_state.current
    earned_before_level = sum(
        xp_required_for_next_level(previous_level)
        for previous_level in range(1, level)
    )
    return earned_before_level + player.exp_state.current


def run_surface_viability_scenario(
    drifter_id,
    strategy_id,
    *,
    seed,
    growth_profile="specialist",
    target_policy="threat_rank",
    action_policy="guarded",
    boss_composition="authored",
    max_battle_attempts=100,
    max_failures_per_encounter=8,
    storage_root,
):
    if drifter_id not in STRATEGIES or strategy_id not in STRATEGIES[drifter_id]:
        raise ValueError(f"unsupported strategy {strategy_id!r} for {drifter_id!r}")
    scenario_id = f"{drifter_id}-{strategy_id}-{seed}"
    game_state = create_new_game(drifter_id)
    battle_rng = random.Random(seed)
    run_event_rng = random.Random(seed ^ 0xB202612)
    save_port = _save_port(storage_root, scenario_id)

    battle_launch_profiles = []
    battle_objects = []

    def tracked_battle_factory(player, enemies, **kwargs):
        launch_profile = {
            "player": _serialize_combatant(player),
            "enemies": _enemy_composition(enemies),
        }
        battle = Battle(player, enemies, rng=battle_rng, **kwargs)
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
    result = {
        "scenario_id": scenario_id,
        "baseline_sha": BASELINE_SHA,
        "runtime": "authoritative Python session, Battle, resolver, progression, and settlement",
        "seed": seed,
        "drifter_id": drifter_id,
        "strategy_id": strategy_id,
        "target_policy": target_policy,
        "action_policy": action_policy,
        "boss_composition": boss_composition,
        "growth_profile": growth_profile,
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
            if node_id == "surface_goblin_lord" and boss_composition != "authored":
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
                "state_before": state_before,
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
    result["end"] = chronological._summary(session.game_state)
    result["end_member"] = _serialize_combatant(session.game_state.player_state)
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
                        target_policy=target_policy,
                        action_policy=action_policy,
                        boss_composition=composition,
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
    parser.add_argument("--seeds", default="20261201,20261202,20261203")
    parser.add_argument("--growth-profile", choices=chronological.GROWTH_PROFILE_IDS, default="specialist")
    parser.add_argument("--retry-cap", type=int, default=8)
    parser.add_argument("--compositions", default="authored,lord_plus_goblin,lord_only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    seeds = tuple(int(value.strip()) for value in args.seeds.split(","))
    compositions = tuple(value.strip() for value in args.compositions.split(","))
    with tempfile.TemporaryDirectory(prefix="dd-b2-starting-viability-") as temporary:
        result = run_character_viability_study(
            seeds=seeds,
            compositions=compositions,
            growth_profile=args.growth_profile,
            max_failures_per_encounter=args.retry_cap,
            storage_root=temporary,
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(args.output, "wt", encoding="utf-8", compresslevel=9) as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
