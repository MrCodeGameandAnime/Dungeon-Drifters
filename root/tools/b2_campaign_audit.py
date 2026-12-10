"""Deterministic, non-invasive B2 campaign measurement harness.

This module reads authored runtime content and drives the real Battle and
CombatResolver. It does not create, save, or mutate persistent game profiles.
"""

from __future__ import annotations

import random
import argparse
import hashlib
import json
import sys
import tempfile
from dataclasses import asdict, dataclass
from itertools import combinations
from pathlib import Path

from app.combat.battle import Battle
from app.combat.momentum import MomentumState
from app.combat.move import MoveKind, ResourceType
from app.combat.resolver import CombatResolver
from app.commands.battle import ActionIntent, ChooseAction, ChooseMove, ChooseTarget, GoBack
from app.content.catalog import (
    DRIFTER_SPECS,
    ENEMY_SPECS,
    ROUTE_SPECS,
    create_enemy_state,
    get_encounter_item_drop_tables,
    get_encounter_item_rewards,
    get_encounter_rewards,
    get_drifter_spec,
    get_encounter_spec,
    get_route_spec,
)
from app.content.equipment_spec import get_equipment_template
from app.content.route_spec import RouteNodeKind
from app.enemies.state import EnemyState
from app.game.floor_two_boss_helper import create_floor_two_boss_helper
from app.player.player_state import PlayerState
from app.presentation.battle_models import BattleEventType, InteractionPhase
from app.presentation.battle_session import BattlePresentationSession


PERMANENT_ROSTER = ("branoc", "azhvielle", "zhaivra", "joruun")
PAIRINGS = tuple(combinations(PERMANENT_ROSTER, 2))
ROUTE_TIERS = {
    "surface": 0,
    "floor_one": 0,
    "floor_two": 1,
    "floor_three": 2,
    "floor_four": 3,
    "floor_five_approach": 3,
    "floor_five_reunion": 3,
}
SUPPORTED_POLICIES = ("burst", "mana_saver", "cautious")
SUPPORTED_PROFILES = {
    "level_1_unarmored": (1, False, False, False),
    "level_1_field_armor_min": (1, True, False, False),
    "level_25_role_build_field_armor_min": (25, True, True, False),
    "level_25_all_unlocked_skills_role_build_field_armor_min": (25, True, True, True),
    "level_75_all_unlocked_skills_role_build_field_armor_min": (75, True, True, True),
    "level_100_all_unlocked_skills_role_build_field_armor_min": (100, True, True, True),
    "level_250_all_unlocked_skills_role_build_field_armor_min": (250, True, True, True),
}
QUALIFIED_B1_BASELINE_SHA = "0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf"
ROLE_STAT_PRIORITIES = {
    "branoc": ("constitution", "strength", "dexterity", "spirit", "intuition", "intelligence"),
    "azhvielle": ("intelligence", "spirit", "constitution", "dexterity", "intuition", "strength"),
    "zhaivra": ("dexterity", "strength", "constitution", "intelligence", "intuition", "spirit"),
    "joruun": ("spirit", "intelligence", "constitution", "dexterity", "intuition", "strength"),
}
FIELD_ARMOR_TEMPLATE_IDS = ("field_helm", "field_chest", "field_gloves", "field_boots")


@dataclass(frozen=True)
class CampaignFight:
    route_id: str
    floor_id: str
    node_id: str
    encounter_id: str
    display_label: str
    tier: int
    kind: str
    enemy_ids: tuple[str, ...]
    cave_in_power: int | None

    @property
    def is_boss(self):
        return self.kind == RouteNodeKind.BOSS.value


@dataclass(frozen=True)
class Deployment:
    drifter_ids: tuple[str, ...]
    helper_id: str | None = None

    @property
    def deployment_id(self):
        base = "+".join(self.drifter_ids)
        return f"{base}+helper:{self.helper_id}" if self.helper_id else base


class AuditBattleSession(BattlePresentationSession):
    def __init__(self):
        super().__init__(max_entries=12)
        self.audit_entries = []

    def begin_player_turn(self):
        # Preserve the combat's normal visible history while retaining a
        # separate diagnostic trace for post-battle aggregation.
        self._transient_rejection = None

    def record(self, entry):
        self.audit_entries.append(entry)
        super().record(entry)


class AuditMomentumState(MomentumState):
    def __init__(self):
        super().__init__()
        self.shifts = []

    def shift(self, delta):
        before = self.position
        after = super().shift(delta)
        self.shifts.append({"delta": delta, "before": before, "after": after})
        return after


class PolicyUI:
    def __init__(self, policy_id, *, is_boss=False):
        if policy_id not in SUPPORTED_POLICIES:
            raise ValueError(f"unknown audit policy: {policy_id}")
        self.policy_id = policy_id
        self.is_boss = is_boss
        self.battle = None
        self.input_count = 0

    def render(self, _view):
        return None

    def read_input(self, view):
        self.input_count += 1
        if view.interaction_phase is InteractionPhase.ACTIONS:
            enabled = {option.intent for option in view.action_options if option.enabled}
            player = self.battle.player_state
            if view.super_meter.activation_offered and self._use_super(view):
                return ChooseAction(ActionIntent.SUPER)
            if (
                self.policy_id == "cautious"
                and ActionIntent.DEFEND in enabled
                and player.health.current * 100 <= player.health.maximum * 35
            ):
                return ChooseAction(ActionIntent.DEFEND)
            if ActionIntent.ATTACK in enabled:
                return ChooseAction(ActionIntent.ATTACK)
            if ActionIntent.HEAL in enabled:
                return ChooseAction(ActionIntent.HEAL)
            if ActionIntent.DEFEND in enabled:
                return ChooseAction(ActionIntent.DEFEND)
            raise RuntimeError("audit policy found no enabled combat action")

        if view.interaction_phase in {
            InteractionPhase.REGULAR_MOVES,
            InteractionPhase.SUPER_MOVES,
        }:
            moves = {
                move.name: move
                for move in self.battle.player_state.combat_moves
            }
            options = [option for option in view.move_options if option.enabled]
            if not options:
                return GoBack()
            selected = max(
                options,
                key=lambda option: self._move_score(moves[option.selection_key]),
            )
            return ChooseMove(selected.selection_key)

        if view.interaction_phase is InteractionPhase.TARGETS:
            enabled = [target for target in view.target_options if target.enabled]
            if not enabled:
                return GoBack()
            enemies = {enemy.target_id: enemy for enemy in view.enemies}
            target = min(
                enabled,
                key=lambda option: (
                    enemies[option.target_id].hp_current,
                    option.target_id,
                ),
            )
            return ChooseTarget(target.target_id)

        return GoBack()

    def _use_super(self, view):
        if self.policy_id == "burst":
            return True
        if self.policy_id == "mana_saver":
            return len([enemy for enemy in view.enemies if not enemy.defeated]) >= 3
        return (
            self.battle.player_state.health.current * 100
            <= self.battle.player_state.health.maximum * 55
            or self.is_boss
        )

    def _move_score(self, move):
        expected_power = move.power * move.accuracy
        if self.policy_id == "mana_saver" and move.resource_type is ResourceType.MANA:
            return expected_power / max(1, move.resource_cost)
        if self.policy_id == "cautious" and move.resource_type is ResourceType.MANA:
            return expected_power * 0.9
        return expected_power


def campaign_fights():
    fights = []
    for route in ROUTE_SPECS:
        tier = ROUTE_TIERS[route.route_id]
        for node in route.nodes:
            if node.kind not in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}:
                continue
            encounter = get_encounter_spec(node.encounter_id)
            fights.append(
                CampaignFight(
                    route_id=route.route_id,
                    floor_id=("floor_five" if route.route_id.startswith("floor_five") else route.route_id),
                    node_id=node.node_id,
                    encounter_id=encounter.encounter_id,
                    display_label=node.display_label,
                    tier=tier,
                    kind=node.kind.value,
                    enemy_ids=encounter.enemy_archetype_ids,
                    cave_in_power=encounter.cave_in_power,
                )
            )
    return tuple(fights)


def deployments_for(fight):
    if fight.route_id == "surface":
        return tuple(Deployment((drifter_id,)) for drifter_id in PERMANENT_ROSTER)
    if fight.route_id == "floor_three" and fight.is_boss:
        return (Deployment(PERMANENT_ROSTER),)
    if fight.route_id == "floor_five_reunion":
        return (Deployment(PERMANENT_ROSTER),)
    if fight.route_id == "floor_two" and fight.is_boss:
        deployments = []
        for pair in PAIRINGS:
            for helper_id in ("zhaivra", "joruun"):
                if helper_id not in pair:
                    deployments.append(Deployment(pair, helper_id))
        return tuple(deployments)
    if fight.route_id == "floor_two":
        return tuple(
            Deployment(pair)
            for pair in PAIRINGS
            if not {"zhaivra", "joruun"}.issubset(pair)
        )
    return tuple(Deployment(pair) for pair in PAIRINGS)


def create_profile_player(drifter_id, profile_id):
    try:
        level, minimum_field_armor, invest_growth_points, invest_skills = SUPPORTED_PROFILES[profile_id]
    except KeyError as error:
        raise ValueError(f"unknown audit profile: {profile_id}") from error
    player = PlayerState(get_drifter_spec(drifter_id).create_character())
    if level > 1:
        from app.player.progression import xp_required_for_next_level

        required = sum(xp_required_for_next_level(value) for value in range(1, level))
        player.gain_experience(required)
    if invest_skills:
        from app.content.advancement_spec import AdvancementSkillKind
        from app.content.advancement_spec import get_drifter_advancement_skills

        eligible_skills = get_drifter_advancement_skills(drifter_id)
        for skill in eligible_skills:
            if skill.minimum_level <= player.level_state.current:
                player.purchase_advancement(skill.skill_id)
        free_move = next(
            (
                skill
                for skill in eligible_skills
                if skill.minimum_level <= player.level_state.current
                and skill.kind is AdvancementSkillKind.NORMAL_MOVE
            ),
            None,
        )
        mana_moves = [
            skill
            for skill in eligible_skills
            if skill.minimum_level <= player.level_state.current
            and skill.kind is AdvancementSkillKind.MANA_MOVE
        ]
        selected_moves = ([] if free_move is None else [free_move]) + mana_moves[-3:]
        for slot, skill in enumerate(selected_moves):
            player.equip_normal_move(skill.skill_id, slot=slot)
    if invest_growth_points:
        priority = ROLE_STAT_PRIORITIES[drifter_id]
        while player.growth_points:
            spent = False
            for stat_name in priority:
                if not player.growth_points:
                    break
                if player.character.permanent_stats.get_stat(stat_name) < 100:
                    player.increase_permanent_stat(stat_name)
                    spent = True
            if not spent:
                break
    if minimum_field_armor:
        bonuses = {}
        for template_id in FIELD_ARMOR_TEMPLATE_IDS:
            spec = get_equipment_template(template_id)
            for stat_name, minimum, _maximum in spec.stat_ranges:
                bonuses[stat_name] = bonuses.get(stat_name, 0) + minimum
        player.apply_equipment_projection(bonuses, ())
    return player


def _build_deployment_players(deployment, profile_id):
    players = [create_profile_player(drifter_id, profile_id) for drifter_id in deployment.drifter_ids]
    if deployment.helper_id is not None:
        target_level = min(member.level_state.current for member in players)
        helper = create_floor_two_boss_helper(deployment.helper_id, target_level)
        if profile_id.endswith("field_armor_min"):
            bonuses = {}
            for template_id in FIELD_ARMOR_TEMPLATE_IDS:
                for stat_name, minimum, _maximum in get_equipment_template(template_id).stat_ranges:
                    bonuses[stat_name] = bonuses.get(stat_name, 0) + minimum
            helper.apply_equipment_projection(bonuses, ())
        players.append(helper)
    return players


def simulate_fight(fight, deployment, *, seed, policy_id, profile_id):
    players = _build_deployment_players(deployment, profile_id)
    return _run_battle(fight, deployment, players, seed=seed, policy_id=policy_id, profile_id=profile_id)


def _run_battle(fight, deployment, players, *, seed, policy_id, profile_id):
    rng = random.Random(seed)
    ui = PolicyUI(policy_id, is_boss=fight.is_boss)
    session = AuditBattleSession()
    party_hp_start = {member.drifter_id: member.health.current for member in players}
    party_mana_start = {member.drifter_id: member.mana_resource.current for member in players}
    enemies = tuple(
        create_enemy_state(archetype_id, tier=fight.tier)
        for archetype_id in fight.enemy_ids
    )
    battle = Battle(
        players[0],
        enemies,
        ui=ui,
        resolver=CombatResolver(rng=rng),
        rng=rng,
        encounter_label=fight.display_label,
        presentation_session=session,
        party=tuple(players[1:]),
        cave_in_power=fight.cave_in_power,
    )
    momentum = AuditMomentumState()
    battle.combat_state.momentum = momentum
    ui.battle = battle
    winner = battle.run()
    player_names = {member.display_name for member in players}
    player_entries = [entry for entry in session.audit_entries if entry.actor_name in player_names]
    enemy_entries = [entry for entry in session.audit_entries if entry.actor_name not in player_names]
    damage_entries = [entry for entry in session.audit_entries if entry.event_type is BattleEventType.DAMAGE]
    miss_entries = [entry for entry in session.audit_entries if entry.event_type is BattleEventType.MISS]
    action_event_types = {
        BattleEventType.DAMAGE,
        BattleEventType.MISS,
        BattleEventType.HEALING,
        BattleEventType.MANA_RESTORATION,
        BattleEventType.DEFEND,
        BattleEventType.UTILITY,
        BattleEventType.INVENTORY,
        BattleEventType.ESCAPE,
    }
    action_events = [
        entry for entry in session.audit_entries
        if entry.event_type in action_event_types
    ]
    move_by_name = {
        move.name: move
        for member in players
        for move in member.combat_moves
    }
    super_moves = {name for name, move in move_by_name.items() if move.resource_type is ResourceType.SUPER}
    momentum_positions = [MomentumState.NEUTRAL_POSITION] + [
        shift["after"] for shift in momentum.shifts
    ]
    return {
        "route_id": fight.route_id,
        "node_id": fight.node_id,
        "encounter_id": fight.encounter_id,
        "tier": fight.tier,
        "enemy_ids": list(fight.enemy_ids),
        "deployment_id": deployment.deployment_id,
        "drifter_ids": [member.drifter_id for member in players],
        "temporary_helper_id": deployment.helper_id,
        "profile_id": profile_id,
        "policy_id": policy_id,
        "seed": seed,
        "winner": winner,
        "input_count": ui.input_count,
        "action_events": len(action_events),
        "attack_events": len(damage_entries) + len(miss_entries),
        "hit_events": len(damage_entries),
        "miss_events": len(miss_entries),
        "observed_hit_rate_percent": round(100 * len(damage_entries) / max(1, len(damage_entries) + len(miss_entries)), 2),
        "drifter_resource_spent": sum(entry.resource_spent for entry in player_entries),
        "enemy_resource_spent": sum(entry.resource_spent for entry in enemy_entries),
        "drifter_supers_used": sum(entry.action_name in super_moves for entry in player_entries),
        "drifter_healing_events": sum(entry.event_type is BattleEventType.HEALING for entry in player_entries),
        "drifter_defense_events": sum(entry.event_type is BattleEventType.DEFEND for entry in player_entries),
        "party_hp_start": party_hp_start,
        "party_hp_end": {member.drifter_id: member.health.current for member in players},
        "party_mana_start": party_mana_start,
        "party_mana_end": {member.drifter_id: member.mana_resource.current for member in players},
        "enemy_hp_start": [enemy.health.maximum for enemy in enemies],
        "enemy_hp_end": [enemy.health.current for enemy in enemies],
        "enemy_hp_removed": sum(enemy.health.maximum - enemy.health.current for enemy in enemies),
        "momentum_shift_count": len(momentum.shifts),
        "momentum_shifts": momentum.shifts,
        "momentum_end_position": momentum.position,
        "maximum_drifter_advantage": max(
            (max(0, position - MomentumState.NEUTRAL_POSITION) for position in momentum_positions),
            default=0,
        ),
        "maximum_enemy_advantage": max(
            (max(0, MomentumState.NEUTRAL_POSITION - position) for position in momentum_positions),
            default=0,
        ),
        "event_counts": _event_counts(session.audit_entries),
    }


def _event_counts(entries):
    counts = {}
    for entry in entries:
        key = entry.event_type.value
        counts[key] = counts.get(key, 0) + 1
    return counts


def simulate_campaign_matrix(
    *,
    seeds=(20261130,),
    policies=SUPPORTED_POLICIES,
    profile_id="level_1_unarmored",
    fight_node_ids=None,
    deployment_ids=None,
):
    results = []
    for fight in campaign_fights():
        if fight_node_ids is not None and fight.node_id not in fight_node_ids:
            continue
        for deployment in deployments_for(fight):
            if deployment_ids is not None and deployment.deployment_id not in deployment_ids:
                continue
            for policy_id in policies:
                for seed_index, seed in enumerate(seeds):
                    actual_seed = _case_seed(
                        seed, fight.node_id, deployment.deployment_id, seed_index
                    )
                    results.append(
                        simulate_fight(
                            fight,
                            deployment,
                            seed=actual_seed,
                            policy_id=policy_id,
                            profile_id=profile_id,
                        )
                    )
    return results


def _case_seed(base_seed, *parts):
    value = base_seed & 0x7FFFFFFF
    for part in parts:
        for character in str(part):
            value = (value * 131 + ord(character)) & 0x7FFFFFFF
    return value


def simulate_route(route_id, deployment, *, seed, policy_id, profile_id):
    """Drive one authored route, restoring resources only at its Rest nodes."""
    if route_id == "floor_two" and {"zhaivra", "joruun"}.issubset(
        deployment.drifter_ids
    ):
        raise ValueError("Floor II replay pair must leave D3 or D4 available")
    route = get_route_spec(route_id)
    players = _build_deployment_players(deployment, profile_id)
    player_by_id = {member.drifter_id: member for member in players}
    fights_by_node = {fight.node_id: fight for fight in campaign_fights()}
    results = []
    rests = []
    for node_index, node in enumerate(route.nodes):
        if node.kind is RouteNodeKind.REST:
            before = {
                drifter_id: {
                    "hp": player.health.current,
                    "mana": player.mana_resource.current,
                }
                for drifter_id, player in player_by_id.items()
            }
            for player in player_by_id.values():
                player.health.heal(player.health.maximum)
                player.mana_resource.restore(player.mana_resource.maximum)
            rests.append({
                "node_id": node.node_id,
                "before": before,
                "after": {
                    drifter_id: {
                        "hp": player.health.current,
                        "mana": player.mana_resource.current,
                    }
                    for drifter_id, player in player_by_id.items()
                },
            })
            continue
        if node.kind is RouteNodeKind.DUNGEON_ENTRANCE:
            continue

        fight = fights_by_node[node.node_id]
        fight_deployment = deployment
        participants = [player_by_id[drifter_id] for drifter_id in deployment.drifter_ids]
        if route_id == "floor_three" and fight.is_boss:
            for drifter_id in PERMANENT_ROSTER:
                if drifter_id not in player_by_id:
                    player_by_id[drifter_id] = create_profile_player(
                        drifter_id,
                        profile_id,
                    )
            participants = [player_by_id[drifter_id] for drifter_id in PERMANENT_ROSTER]
            fight_deployment = Deployment(PERMANENT_ROSTER)
        elif route_id == "floor_five_reunion":
            participants = [player_by_id[drifter_id] for drifter_id in PERMANENT_ROSTER]
            fight_deployment = Deployment(PERMANENT_ROSTER)
        elif route_id == "floor_two" and fight.is_boss:
            helper_id = deployment.helper_id
            if helper_id is None:
                helper_id = next(
                    candidate
                    for candidate in ("zhaivra", "joruun")
                    if candidate not in deployment.drifter_ids
                )
            if helper_id in deployment.drifter_ids:
                raise ValueError("Floor II boss helper cannot duplicate an active Drifter")
            target_level = min(player.level_state.current for player in participants)
            helper = create_floor_two_boss_helper(helper_id, target_level)
            if profile_id.endswith("field_armor_min"):
                bonuses = _minimum_field_armor_bonuses()
                helper.apply_equipment_projection(bonuses, ())
            participants = participants + [helper]
            fight_deployment = Deployment(deployment.drifter_ids, helper_id)

        result = _run_battle(
            fight,
            fight_deployment,
            participants,
            seed=_case_seed(seed, node.node_id, deployment.deployment_id, node_index),
            policy_id=policy_id,
            profile_id=profile_id,
        )
        results.append(result)
        if result["winner"] != "player":
            break

    return {
        "route_id": route_id,
        "deployment_id": deployment.deployment_id,
        "profile_id": profile_id,
        "policy_id": policy_id,
        "base_seed": seed,
        "route_completed": len(results) == sum(
            node.kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}
            for node in route.nodes
        ) and all(result["winner"] == "player" for result in results),
        "encounters_completed": sum(result["winner"] == "player" for result in results),
        "encounters_attempted": len(results),
        "encounters": results,
        "rests": rests,
        "party_final": {
            drifter_id: {
                "level": player.level_state.current,
                "hp": player.health.current,
                "hp_max": player.health.maximum,
                "mana": player.mana_resource.current,
                "mana_max": player.mana_resource.maximum,
                "growth_points_unspent": player.growth_points,
            }
            for drifter_id, player in player_by_id.items()
        },
    }


def _minimum_field_armor_bonuses():
    bonuses = {}
    for template_id in FIELD_ARMOR_TEMPLATE_IDS:
        for stat_name, minimum, _maximum in get_equipment_template(template_id).stat_ranges:
            bonuses[stat_name] = bonuses.get(stat_name, 0) + minimum
    return bonuses


def summarize_simulations(results):
    by_route_policy = {}
    for result in results:
        key = (result["route_id"], result["policy_id"])
        summary = by_route_policy.setdefault(
            key,
            {"battles": 0, "player_wins": 0, "enemy_wins": 0, "draw_or_escape": 0, "damage_taken": 0, "damage_dealt": 0, "mana_spent": 0, "attacks": 0, "hits": 0, "supers": 0},
        )
        summary["battles"] += 1
        if result["winner"] == "player":
            summary["player_wins"] += 1
        elif result["winner"] == "enemy":
            summary["enemy_wins"] += 1
        else:
            summary["draw_or_escape"] += 1
        summary["damage_taken"] += sum(
            result["party_hp_start"][drifter_id] - result["party_hp_end"][drifter_id]
            for drifter_id in result["drifter_ids"]
        )
        summary["damage_dealt"] += result["enemy_hp_removed"]
        summary["mana_spent"] += result["drifter_resource_spent"]
        summary["attacks"] += result["attack_events"]
        summary["hits"] += result["hit_events"]
        summary["supers"] += result["drifter_supers_used"]
    return {
        f"{route_id}:{policy_id}": {
            **values,
            "win_rate_percent": round(100 * values["player_wins"] / values["battles"], 2),
            "mean_damage_taken": round(values["damage_taken"] / values["battles"], 2),
            "mean_damage_dealt": round(values["damage_dealt"] / values["battles"], 2),
            "hit_rate_percent": round(100 * values["hits"] / max(1, values["attacks"]), 2),
        }
        for (route_id, policy_id), values in sorted(by_route_policy.items())
    }


def authored_manifest_summary():
    fights = campaign_fights()
    return {
        "route_count": len(ROUTE_SPECS),
        "active_fight_count": len(fights),
        "ordinary_fight_count": sum(not fight.is_boss for fight in fights),
        "boss_count": sum(fight.is_boss for fight in fights),
        "enemy_archetype_count": len(ENEMY_SPECS),
        "enemy_tier_profile_count": sum(1 + len(enemy.tier_profiles) for enemy in ENEMY_SPECS),
        "deployment_instances_per_seed": sum(len(deployments_for(fight)) for fight in fights),
        "bosses": [
            {"route_id": fight.route_id, "node_id": fight.node_id, "encounter_id": fight.encounter_id, "enemy_ids": list(fight.enemy_ids), "tier": fight.tier}
            for fight in fights
            if fight.is_boss
        ],
        "fight_roster": [asdict(fight) for fight in fights],
    }


def route_deployments_for(route_id):
    if route_id == "surface":
        return tuple(Deployment((drifter_id,)) for drifter_id in PERMANENT_ROSTER)
    if route_id == "floor_five_reunion":
        return (Deployment(PERMANENT_ROSTER),)
    if route_id == "floor_two":
        return tuple(
            Deployment(pair, helper_id)
            for pair in PAIRINGS
            if not {"zhaivra", "joruun"}.issubset(pair)
            for helper_id in ("zhaivra", "joruun")
            if helper_id not in pair
        )
    return tuple(Deployment(pair) for pair in PAIRINGS)


def simulate_route_matrix(
    *,
    seeds=(20261130,),
    policies=SUPPORTED_POLICIES,
    profile_ids=("level_1_field_armor_min",),
    route_ids=None,
):
    results = []
    selected_routes = (
        tuple(route.route_id for route in ROUTE_SPECS)
        if route_ids is None
        else tuple(route_ids)
    )
    for route_id in selected_routes:
        for deployment in route_deployments_for(route_id):
            for profile_id in profile_ids:
                for policy_id in policies:
                    for replicate, seed in enumerate(seeds):
                        actual_seed = _case_seed(
                            seed, route_id, deployment.deployment_id, profile_id, replicate
                        )
                        results.append(
                            simulate_route(
                                route_id,
                                deployment,
                                seed=actual_seed,
                                policy_id=policy_id,
                                profile_id=profile_id,
                            )
                        )
    return results


def aggregate_by(results, fields):
    grouped = {}
    for result in results:
        key = tuple(result[field] for field in fields)
        grouped.setdefault(key, []).append(result)
    output = []
    for key, cases in sorted(grouped.items(), key=lambda pair: tuple(map(str, pair[0]))):
        wins = sum(case["winner"] == "player" for case in cases)
        losses = sum(case["winner"] == "enemy" for case in cases)
        attack_events = sum(case["attack_events"] for case in cases)
        hit_events = sum(case["hit_events"] for case in cases)
        output.append({
            **dict(zip(fields, key)),
            "battles": len(cases),
            "player_wins": wins,
            "enemy_wins": losses,
            "other_results": len(cases) - wins - losses,
            "win_rate_percent": round(wins * 100 / len(cases), 2),
            "mean_action_events": round(
                sum(case["action_events"] for case in cases) / len(cases), 2
            ),
            "mean_damage_taken": round(
                sum(
                    sum(case["party_hp_start"][drifter_id] - case["party_hp_end"][drifter_id]
                        for drifter_id in case["drifter_ids"])
                    for case in cases
                ) / len(cases),
                2,
            ),
            "mean_damage_dealt": round(
                sum(case["enemy_hp_removed"] for case in cases) / len(cases), 2
            ),
            "mean_resource_spent": round(
                sum(case["drifter_resource_spent"] for case in cases) / len(cases), 2
            ),
            "mean_hit_rate_percent": round(100 * hit_events / max(1, attack_events), 2),
            "cases_reaching_drifter_plus_3": sum(
                case["maximum_drifter_advantage"] >= 3 for case in cases
            ),
            "cases_reaching_drifter_plus_5": sum(
                case["maximum_drifter_advantage"] >= 5 for case in cases
            ),
            "cases_reaching_enemy_plus_3": sum(
                case["maximum_enemy_advantage"] >= 3 for case in cases
            ),
            "cases_reaching_enemy_plus_5": sum(
                case["maximum_enemy_advantage"] >= 5 for case in cases
            ),
        })
    return output


def _stats_dict(stats):
    return {
        name: getattr(stats, name)
        for name in ("constitution", "spirit", "intelligence", "strength", "dexterity", "intuition")
    }


def _move_dict(move):
    return {
        "name": move.name,
        "kind": move.kind.value,
        "resource_type": move.resource_type.value,
        "resource_cost": move.resource_cost,
        "power": move.power,
        "accuracy": move.accuracy,
        "scales_with": [attribute.value for attribute in move.scales_with],
        "damage_type": move.damage_type.value,
        "mechanic": move.mechanic,
        "components": [
            {
                "identity": component.identity.value,
                "defense_class": component.defense_class.value,
                "power": component.power,
            }
            for component in move.damage_components
        ],
    }


def authored_balance_baseline_summary():
    """Return compact, machine-readable authored inputs for B2 comparisons."""
    from app.content.advancement_spec import ADVANCEMENT_SLOT_RULES
    from app.content.armor_progression_spec import (
        ARMOR_UPGRADE_STEPS,
        RARITY_ADVANCEMENT_SPECS,
    )
    from app.content.armor_spec import FLOOR_RARITY_POLICIES, MODIFIER_DEFINITIONS
    from app.content.catalog import (
        ARMOR_REWARD_SOURCES,
        FIXED_ITEM_REWARD_SOURCES,
        PERMANENT_DISCOVERY_SOURCES,
        WEAPON_SPECS,
        get_drifter_spec,
    )
    from app.content.hub_economy import ALCHEMY_RECIPES, SUPPLY_ITEMS
    from app.content.vendor_catalog import FIRST_CLEAR_REWARDS, VENDOR_MERCHANDISE
    from app.content.weapon_progression_spec import (
        CRAFTING_LEVEL_THRESHOLDS,
        IMPROVEMENT_RECIPE_SPECS,
        MATERIAL_SPECS,
        TIER_V_ATTEMPT_SPEC,
    )
    from app.game.expedition_state import (
        EXPEDITION_DURATION_SECONDS,
        EXPEDITION_LAUNCH_COST,
        EXPEDITION_REGENERATION_SECONDS,
        MAX_EXPEDITION_ENERGY,
    )
    from app.player.progression import GROWTH_POINTS_PER_LEVEL, xp_required_for_next_level

    routes = []
    expected_drops_by_route = {}
    for route in ROUTE_SPECS:
        route_fights = [fight for fight in campaign_fights() if fight.route_id == route.route_id]
        nodes = []
        route_xp = route_gold = 0
        route_drops = {}
        for node in route.nodes:
            fight = next((fight for fight in route_fights if fight.node_id == node.node_id), None)
            if fight is None:
                nodes.append({"node_id": node.node_id, "kind": node.kind.value})
                continue
            exp_reward, gold_reward = get_encounter_rewards(fight.encounter_id)
            route_xp += exp_reward
            route_gold += gold_reward
            drop_rows = []
            if fight.tier == 0:
                for item_id, quantity in get_encounter_item_rewards(fight.encounter_id):
                    drop_rows.append({
                        "item_id": item_id,
                        "quantity": quantity,
                        "chance_bps": 10000,
                        "expected_quantity": quantity,
                    })
                    route_drops[item_id] = route_drops.get(item_id, 0.0) + quantity
            else:
                for enemy_id, drop_table in zip(
                    fight.enemy_ids,
                    get_encounter_item_drop_tables(fight.encounter_id, tier=fight.tier),
                ):
                    for drop in drop_table:
                        drop_rows.append({
                            "enemy_id": enemy_id,
                            "item_id": drop.item_id,
                            "quantity": drop.quantity,
                            "chance_bps": drop.chance_bps,
                            "source_id": drop.source_id,
                            "expected_quantity": round(drop.quantity * drop.chance_bps / 10000, 4),
                        })
                        route_drops[drop.item_id] = route_drops.get(drop.item_id, 0.0) + (
                            drop.quantity * drop.chance_bps / 10000
                        )
            nodes.append({
                "node_id": node.node_id,
                "kind": node.kind.value,
                "encounter_id": fight.encounter_id,
                "enemy_ids": list(fight.enemy_ids),
                "tier": fight.tier,
                "raw_xp": exp_reward,
                "raw_gold": gold_reward,
                "drop_rows": drop_rows,
            })
        expected_drops_by_route[route.route_id] = {
            item_id: round(quantity, 4)
            for item_id, quantity in sorted(route_drops.items())
        }
        routes.append({
            "route_id": route.route_id,
            "nodes": nodes,
            "full_route_raw_xp_if_all_victories": route_xp,
            "full_route_raw_gold_if_all_victories": route_gold,
        })

    enemies = []
    for spec in ENEMY_SPECS:
        enemies.append({
            "archetype_id": spec.archetype_id,
            "name": spec.name,
            "rank": spec.rank.value,
            "role": spec.role.value,
            "behavior": spec.behavior.value,
            "base": {
                "stats": _stats_dict(spec.stats),
                "hp": spec.hp,
                "mana": spec.mana,
                "xp": spec.exp_reward,
                "gold": spec.gold_reward,
            },
            "moves": [_move_dict(move) for move in spec.moves],
            "tier_profiles": [
                {
                    "tier": profile.tier,
                    "stats": _stats_dict(profile.stats),
                    "hp": profile.hp,
                    "mana": profile.mana,
                    "drops": [
                        {
                            "item_id": drop.item_id,
                            "quantity": drop.quantity,
                            "chance_bps": drop.chance_bps,
                            "source_id": drop.source_id,
                        }
                        for drop in profile.item_drops
                    ],
                }
                for profile in spec.tier_profiles
            ],
        })

    drifters = []
    for drifter_id in PERMANENT_ROSTER:
        spec = get_drifter_spec(drifter_id)
        drifters.append({
            "drifter_id": drifter_id,
            "name": spec.short_name,
            "stats": _stats_dict(spec.stats),
            "role": spec.combat_role,
            "starting_weapon_id": spec.starting_weapon_id,
            "moves": [_move_dict(move) for move in spec.combat_moves],
        })

    weapon_rows = []
    for weapon in WEAPON_SPECS:
        weapon_rows.append({
            "weapon_id": weapon.item_id,
            "intended_wielder": weapon.intended_wielder,
            "stat_bonuses": dict(weapon.stat_bonuses),
            "components": [
                {
                    "component_id": component.component_id,
                    "slot_id": component.slot_id,
                    "grade_material_id": component.recipe_material_id,
                    "material_quantity": component.recipe_cost,
                    "crafting_xp": component.crafting_award,
                    "physical_identity": component.physical_identity,
                    "physical_points": component.physical_points,
                    "mystical_identity": component.mystical_identity,
                    "mystical_points": component.mystical_points,
                    "move_modifiers": [
                        {
                            "move_name": modifier.move_name,
                            "power_delta": modifier.power_delta,
                            "resource_cost_delta": modifier.resource_cost_delta,
                            "accuracy_delta": modifier.accuracy_delta,
                        }
                        for modifier in component.move_modifiers
                    ],
                }
                for component in weapon.progression.components
            ],
        })

    level_curve = []
    for target_level in (25, 75, 100, 250):
        xp_to_level = sum(
            xp_required_for_next_level(level)
            for level in range(1, target_level)
        )
        level_curve.append({
            "level": target_level,
            "cumulative_xp_to_level": xp_to_level,
            "growth_points_earned": (target_level - 1) * GROWTH_POINTS_PER_LEVEL,
            "xp_to_next_level": xp_required_for_next_level(target_level),
        })

    return {
        "content_counts": authored_manifest_summary(),
        "drifters": drifters,
        "enemies": enemies,
        "weapons": weapon_rows,
        "routes": routes,
        "expected_drop_quantities_per_full_clear_before_replay_rules": expected_drops_by_route,
        "level_curve": level_curve,
        "advancement_slot_rules": {
            slot_id: {
                "tier": rule[0],
                "minimum_level": rule[1],
                "kind": rule[2].value,
                "gp_cost": rule[3],
            }
            for slot_id, rule in ADVANCEMENT_SLOT_RULES.items()
        },
        "materials": [
            {"item_id": item.item_id, "family": item.family, "grade": item.grade}
            for item in MATERIAL_SPECS
        ],
        "weapon_improvement_recipes": [
            {"recipe_id": recipe.recipe_id, "material_id": recipe.material_id,
             "material_cost": recipe.material_cost, "crafting_xp": recipe.crafting_award}
            for recipe in IMPROVEMENT_RECIPE_SPECS
        ],
        "tier_v_attempt": {
            "material_costs": dict(TIER_V_ATTEMPT_SPEC.material_costs),
            "success_chance_percent": TIER_V_ATTEMPT_SPEC.success_chance_percent,
            "expected_attempts_geometric": 100 / TIER_V_ATTEMPT_SPEC.success_chance_percent,
            "success_probability_by_attempt_count_percent": {
                str(attempts): round(
                    100 * (1 - (1 - TIER_V_ATTEMPT_SPEC.success_chance_percent / 100) ** attempts),
                    4,
                )
                for attempts in (1, 3, 5, 10, 20)
            },
        },
        "armor_progression": {
            "rarity_policies": [
                {"floor": policy.floor, "rarity_weights_bps": dict(policy.rarity_weights_bps),
                 "modifier_chance_percent": policy.modifier_chance_percent}
                for policy in FLOOR_RARITY_POLICIES
            ],
            "upgrade_steps": [asdict(step) for step in ARMOR_UPGRADE_STEPS],
            "rarity_advancements": [asdict(step) for step in RARITY_ADVANCEMENT_SPECS],
        },
        "modifiers": [
            {"modifier_id": modifier.modifier_id, "grade": modifier.grade,
             "compatible_slots": list(modifier.compatible_slots),
             "extraction_gold": modifier.extraction_gold_cost,
             "extraction_materials": dict(modifier.extraction_material_costs),
             "affix_gold": modifier.affix_gold_cost,
             "affix_materials": dict(modifier.affix_material_costs)}
            for modifier in MODIFIER_DEFINITIONS
        ],
        "supplies": [
            {"item_id": item.item_id, "base_price": item.base_price,
             "shop_stocked": item.shop_stocked, "carryable": item.carryable,
             "healing_percent": item.healing_percent,
             "mana_restore_percent": item.mana_restore_percent}
            for item in SUPPLY_ITEMS
        ],
        "alchemy_recipes": [
            {"recipe_id": recipe.recipe_id,
             "ingredient_costs": dict(recipe.ingredient_costs),
             "outputs": dict(recipe.outputs),
             "alchemy_xp": recipe.experience_award,
             "mastery_output": recipe.mastery_output}
            for recipe in ALCHEMY_RECIPES
        ],
        "crafting_progression": {
            "level_thresholds": list(CRAFTING_LEVEL_THRESHOLDS),
            "max_experience": CRAFTING_LEVEL_THRESHOLDS[-1],
        },
        "first_clear_rewards": [asdict(reward) for reward in FIRST_CLEAR_REWARDS],
        "armor_reward_sources": [asdict(source) for source in ARMOR_REWARD_SOURCES],
        "fixed_item_reward_sources": [asdict(source) for source in FIXED_ITEM_REWARD_SOURCES],
        "permanent_discovery_sources": [asdict(source) for source in PERMANENT_DISCOVERY_SOURCES],
        "vendor_merchandise": [
            {"item_id": merchandise.item_id, "category": merchandise.category,
             "base_price": merchandise.base_price,
             "resale_price": merchandise.resale_price,
             "future_stock_eligible": merchandise.future_stock_eligible,
             "offers": [asdict(offer) for offer in merchandise.offers]}
            for merchandise in VENDOR_MERCHANDISE
        ],
        "expedition_contract": {
            "max_energy": MAX_EXPEDITION_ENERGY,
            "launch_cost": EXPEDITION_LAUNCH_COST,
            "regeneration_seconds_per_energy": EXPEDITION_REGENERATION_SECONDS,
            "duration_seconds": EXPEDITION_DURATION_SECONDS,
            "training_pool_percent_secured_base_xp": 20,
            "training_example_pool_at_100_secured_xp": 20,
        },
    }


def _compact_battle_result(result):
    return {
        key: result[key]
        for key in (
            "route_id", "node_id", "encounter_id", "tier", "enemy_ids",
            "deployment_id", "drifter_ids", "temporary_helper_id", "profile_id",
            "policy_id", "seed", "winner", "action_events", "attack_events",
            "hit_events", "miss_events", "observed_hit_rate_percent",
            "drifter_resource_spent", "drifter_supers_used",
            "drifter_healing_events", "drifter_defense_events", "party_hp_start",
            "party_hp_end", "party_mana_start", "party_mana_end",
            "enemy_hp_start", "enemy_hp_end", "enemy_hp_removed",
            "momentum_shift_count", "momentum_end_position",
            "maximum_drifter_advantage", "maximum_enemy_advantage", "event_counts",
        )
    }


def _summarize_route_sequences(cases):
    grouped = {}
    for case in cases:
        key = (case["route_id"], case["profile_id"], case["policy_id"])
        grouped.setdefault(key, []).append(case)
    summaries = []
    for (route_id, profile_id, policy_id), rows in sorted(grouped.items()):
        summaries.append({
            "route_id": route_id,
            "profile_id": profile_id,
            "policy_id": policy_id,
            "runs": len(rows),
            "completed_runs": sum(row["route_completed"] for row in rows),
            "completion_rate_percent": round(
                100 * sum(row["route_completed"] for row in rows) / len(rows), 2
            ),
            "mean_encounters_completed": round(
                sum(row["encounters_completed"] for row in rows) / len(rows), 2
            ),
            "mean_encounters_attempted": round(
                sum(row["encounters_attempted"] for row in rows) / len(rows), 2
            ),
        })
    return summaries


def run_full_measurement(
    *,
    seeds=(20261130, 20261131, 20261132),
    checkpoint_path=None,
    progress=None,
):
    seeds = tuple(seeds)
    tool_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    checkpoint_identity = {
        "baseline_sha": QUALIFIED_B1_BASELINE_SHA,
        "seeds": list(seeds),
        "tool_sha256": tool_sha256,
    }
    checkpoint = {}
    if checkpoint_path is not None:
        checkpoint_path = Path(checkpoint_path)
        if checkpoint_path.exists():
            try:
                candidate = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                if all(candidate.get(key) == value for key, value in checkpoint_identity.items()):
                    checkpoint = candidate
            except (OSError, ValueError, TypeError):
                checkpoint = {}

    def save_checkpoint(stage, **values):
        if checkpoint_path is None:
            return
        checkpoint.update(checkpoint_identity)
        checkpoint["stage"] = stage
        checkpoint.update(values)
        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        checkpoint_path.write_text(
            json.dumps(checkpoint, ensure_ascii=True, separators=(",", ":")),
            encoding="utf-8",
        )

    def report_progress(message):
        if progress is not None:
            progress(message)

    primary_profiles = (
        "level_1_unarmored",
        "level_1_field_armor_min",
    )
    all_policies = SUPPORTED_POLICIES
    fights = campaign_fights()
    boss_node_ids = {fight.node_id for fight in fights if fight.is_boss}
    primary_results = checkpoint.get("primary_results")
    if primary_results is None:
        primary_results = [
            result
            for profile_id in primary_profiles
            for result in simulate_campaign_matrix(
                seeds=seeds,
                policies=all_policies,
                profile_id=profile_id,
            )
        ]
        save_checkpoint("primary", primary_results=primary_results)
    report_progress(f"primary encounter matrix complete: {len(primary_results)} battles")
    high_level_profile_ids = (
        "level_25_all_unlocked_skills_role_build_field_armor_min",
        "level_75_all_unlocked_skills_role_build_field_armor_min",
        "level_100_all_unlocked_skills_role_build_field_armor_min",
        "level_250_all_unlocked_skills_role_build_field_armor_min",
    )
    high_level_campaign_results = checkpoint.get("high_level_campaign_results")
    if high_level_campaign_results is None:
        high_level_campaign_results = [
            result
            for profile_id in high_level_profile_ids
            for result in simulate_campaign_matrix(
                seeds=seeds,
                policies=all_policies,
                profile_id=profile_id,
            )
        ]
        save_checkpoint(
            "high_level_campaign",
            primary_results=primary_results,
            high_level_campaign_results=high_level_campaign_results,
        )
    report_progress(
        f"high-level campaign matrix complete: {len(high_level_campaign_results)} battles"
    )
    boss_profile_ids = high_level_profile_ids
    high_level_boss_results = [
        result for result in high_level_campaign_results
        if result["node_id"] in boss_node_ids
    ]
    report_progress(f"high-level boss sweep complete: {len(high_level_boss_results)} battles")
    route_profile_ids = (
        "level_1_field_armor_min",
        "level_25_all_unlocked_skills_role_build_field_armor_min",
        "level_75_all_unlocked_skills_role_build_field_armor_min",
        "level_100_all_unlocked_skills_role_build_field_armor_min",
        "level_250_all_unlocked_skills_role_build_field_armor_min",
    )
    route_cases = checkpoint.get("route_cases")
    if route_cases is None:
        route_cases = simulate_route_matrix(
            seeds=(seeds[0],),
            policies=all_policies,
            profile_ids=route_profile_ids,
        )
        save_checkpoint(
            "routes",
            primary_results=primary_results,
            high_level_campaign_results=high_level_campaign_results,
            route_cases=route_cases,
        )
    report_progress(f"route attrition sequences complete: {len(route_cases)} runs")
    route_battles = []
    for case in route_cases:
        for encounter_index, battle in enumerate(case["encounters"], start=1):
            route_battles.append({
                **battle,
                "route_case_id": ":".join((
                    case["route_id"], case["deployment_id"],
                    case["profile_id"], case["policy_id"],
                )),
                "route_encounter_index": encounter_index,
                "route_completed": case["route_completed"],
            })

    primary_rows = [_compact_battle_result(result) for result in primary_results]
    boss_rows = [_compact_battle_result(result) for result in high_level_boss_results]
    route_battle_rows = [_compact_battle_result(result) for result in route_battles]
    route_run_rows = [
        {
            "route_id": case["route_id"],
            "deployment_id": case["deployment_id"],
            "profile_id": case["profile_id"],
            "policy_id": case["policy_id"],
            "seed": case["base_seed"],
            "route_completed": case["route_completed"],
            "encounters_completed": case["encounters_completed"],
            "encounters_attempted": case["encounters_attempted"],
            "rests": case["rests"],
            "party_final": case["party_final"],
        }
        for case in route_cases
    ]
    return {
        "baseline": {
            "qualified_b1_implementation_sha": QUALIFIED_B1_BASELINE_SHA,
            "measurement_source_sha": QUALIFIED_B1_BASELINE_SHA,
            "measurement_profiles": list(primary_profiles),
            "seeds": list(seeds),
            "policies": list(all_policies),
            "boss_level_profiles": list(boss_profile_ids),
            "boss_profile_seeds": list(seeds),
            "high_level_campaign_profiles": list(high_level_profile_ids),
            "high_level_campaign_seeds": list(seeds),
            "route_profile_ids": list(route_profile_ids),
            "route_seed": seeds[0],
            "seed_pairing": "Same authored encounter/deployment/profile/replicate seed across decision policies.",
            "policy_definitions": {
                "burst": "Use Super whenever enabled; otherwise choose the enabled move with highest power times accuracy.",
                "mana_saver": "Use Super against at least three living enemies; otherwise maximize power times accuracy per Mana when using Mana.",
                "cautious": "Use Super below 55% HP or in a boss fight; Defend at or below 35% HP; otherwise choose highest power times accuracy.",
            },
            "profiles": {
                "level_1_unarmored": "Canonical starting stats and starting signature weapon; no armor accessories/components.",
                "level_1_field_armor_min": "Canonical starting stats and weapon, four authored common field armor pieces at minimum stat rolls.",
                "role_build": "Level to target with the authored XP curve, buy every level-eligible M3 advancement in slot order when enabled, spend remaining GP using documented role priorities, and equip minimum-stat common field armor.",
            "skill_loadout": "For advancement-enabled profiles, retain the first eligible authored non-Mana A01 move and equip up to the three highest-slot eligible Mana moves; all purchased passive and Super skills remain available under the existing PlayerState rules.",
            },
            "limitations": [
                "Battle tests are real Battle/CombatResolver runs, but do not execute OverworldSession reward banking, save/load, or inventory transactions.",
                "The route sequence model preserves the same PlayerState through nodes and restores HP/Mana at authored Rest nodes; XP is not banked until outing settlement, so stats do not change mid-outing.",
                "The deterministic combat policies do not consume carried potions, smoke bombs, or return talismans; consumable value is separately reported from authored availability and costs.",
                "High-level role builds are transparent comparison loadouts, not a claim of an optimal player build. They buy all currently level-eligible authored advancements and use role-priority stats, with no upgraded armor, accessories, or non-starting components.",
                "Three paired seeds are scenario sampling, not a statistical proof of all possible random combat outcomes.",
            ],
        },
        "authored_baseline": authored_balance_baseline_summary(),
        "primary_encounter_matrix": {
            "battle_count": len(primary_rows),
            "by_route_profile_policy": aggregate_by(
                primary_results, ("route_id", "profile_id", "policy_id")
            ),
            "by_encounter_profile_policy": aggregate_by(
                primary_results, ("route_id", "node_id", "profile_id", "policy_id")
            ),
            "by_encounter_deployment_profile_policy": aggregate_by(
                primary_results,
                ("route_id", "node_id", "deployment_id", "profile_id", "policy_id"),
            ),
            "cases": primary_rows,
        },
        "high_level_campaign_matrix": {
            "battle_count": len(high_level_campaign_results),
            "by_route_profile_policy": aggregate_by(
                high_level_campaign_results,
                ("route_id", "profile_id", "policy_id"),
            ),
            "by_encounter_profile_policy": aggregate_by(
                high_level_campaign_results,
                ("route_id", "node_id", "profile_id", "policy_id"),
            ),
            "cases": [
                _compact_battle_result(result)
                for result in high_level_campaign_results
            ],
        },
        "boss_level_sweep": {
            "battle_count": len(boss_rows),
            "by_boss_profile_policy": aggregate_by(
                high_level_boss_results,
                ("node_id", "profile_id", "policy_id"),
            ),
            "by_boss_deployment_profile_policy": aggregate_by(
                high_level_boss_results,
                ("node_id", "deployment_id", "profile_id", "policy_id"),
            ),
            "cases": boss_rows,
        },
        "route_attrition_sequences": {
            "run_count": len(route_run_rows),
            "summaries": _summarize_route_sequences(route_cases),
            "runs": route_run_rows,
            "battles": route_battle_rows,
            "battle_groups": aggregate_by(
                route_battles,
                ("route_id", "node_id", "deployment_id", "profile_id", "policy_id"),
            ),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Destination for the deterministic JSON baseline evidence.",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        nargs=3,
        default=(20261130, 20261131, 20261132),
        help="Three paired deterministic simulation seeds.",
    )
    args = parser.parse_args(argv)
    checkpoint_path = Path(tempfile.gettempdir()) / (
        f"dd-b2-baseline-{QUALIFIED_B1_BASELINE_SHA[:12]}.json"
    )
    evidence = run_full_measurement(
        seeds=tuple(args.seeds),
        checkpoint_path=checkpoint_path,
        progress=lambda message: print(f"B2 measurement: {message}", flush=True),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(evidence, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "primary_battles": evidence["primary_encounter_matrix"]["battle_count"],
        "high_level_boss_battles": evidence["boss_level_sweep"]["battle_count"],
        "route_runs": evidence["route_attrition_sequences"]["run_count"],
    }, sort_keys=True))
    checkpoint_path.unlink(missing_ok=True)
    return 0


__all__ = [
    "CampaignFight",
    "Deployment",
    "ENEMY_SPECS",
    "PAIRINGS",
    "PERMANENT_ROSTER",
    "SUPPORTED_POLICIES",
    "SUPPORTED_PROFILES",
    "authored_manifest_summary",
    "authored_balance_baseline_summary",
    "aggregate_by",
    "campaign_fights",
    "create_profile_player",
    "deployments_for",
    "simulate_campaign_matrix",
    "simulate_fight",
    "simulate_route",
    "simulate_route_matrix",
    "route_deployments_for",
    "summarize_simulations",
    "run_full_measurement",
    "main",
]


if __name__ == "__main__":
    raise SystemExit(main())
