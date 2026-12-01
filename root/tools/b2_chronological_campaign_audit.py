"""Measure chronological starts by driving the authoritative game session."""

from __future__ import annotations

import argparse
import json
import random
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from itertools import count
from pathlib import Path
from uuid import UUID

SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from app.combat.battle import Battle
from app.combat.move import ResourceType
from app.commands.battle import (
    ActionIntent,
    ChooseAction,
    ChooseHealingTarget,
    ChooseMove,
    ChooseTarget,
)
from app.commands.overworld import (
    ChooseAdvancementEquip,
    ChooseAdvancementPurchase,
    ChooseCharacterTarget,
    ChooseCompanion,
    ChooseActivePair,
    ChooseDestination,
    ChooseEquipmentAction,
    ChooseEquipmentInstance,
    ChooseExpeditionPlan,
    ChooseExpeditionReport,
    ChooseFloorTwoBossHelper,
    ChooseHubSupplyAction,
    ChooseMerchantTarget,
    ChooseMerchantCraftComponent,
    ChooseOverworldAction,
    ChoosePermanentStatIncrease,
    ChooseRegion,
    EquipmentOperation,
    OverworldAction,
)
from app.content.catalog import create_enemy_state, get_route_node_spec
from app.game.new_game import create_new_game
from app.game.overworld_session import OverworldSession
from app.persistence.bootstrap import build_default_save_port
from app.presentation.battle_models import (
    BattleEventType,
    BattleView,
    InteractionPhase,
)
from app.presentation.overworld_models import OverworldScreen


QUALIFIED_B1_BASELINE_SHA = "0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf"
DRIFTER_IDS = ("branoc", "azhvielle", "zhaivra", "joruun")
ROLE_STAT_PRIORITIES = {
    "branoc": ("constitution", "strength", "dexterity", "spirit", "intuition", "intelligence"),
    "azhvielle": ("intelligence", "spirit", "constitution", "dexterity", "intuition", "strength"),
    "zhaivra": ("dexterity", "strength", "constitution", "intelligence", "intuition", "spirit"),
    "joruun": ("spirit", "intelligence", "constitution", "dexterity", "strength", "intuition"),
}
POLICY_IDS = ("burst", "cautious", "mana_saver")
ADVANCEMENT_POLICY_IDS = (
    "skills_first",
    "constitution_only",
    "attributes_first_specialist",
    "attributes_first_balanced",
)
GROWTH_PROFILE_IDS = (
    "specialist",
    "tempered",
    "constitution_first",
    "balanced",
)
TEMPERED_STAT_CYCLES = {
    "branoc": ("constitution", "constitution", "strength"),
    "azhvielle": ("intelligence", "intelligence", "constitution"),
    "zhaivra": ("dexterity", "dexterity", "constitution"),
    "joruun": ("spirit", "spirit", "constitution"),
}
BALANCED_STAT_CYCLES = {
    "branoc": ("constitution", "strength"),
    "azhvielle": ("constitution", "intelligence"),
    "zhaivra": ("constitution", "dexterity"),
    "joruun": ("constitution", "spirit"),
}


def _summary(game_state):
    snapshot = game_state.snapshot()
    player = snapshot["player"]
    party = snapshot["party"]
    return {
        "drifter_id": game_state.player_state.drifter_id,
        "level": player["progression"]["level"],
        "xp_into_level": player["progression"]["exp"],
        "growth_points": player["progression"]["growth_points"],
        "stats": player["attributes"],
        "health": player["resources"]["health"],
        "mana": player["resources"]["mana"],
        "player_gold": player["gold"],
        "shared_gold": party["shared_gold"],
        "shared_items": party["shared_items"],
        "carried_items": party["carried_items"],
        "inventory": player["inventory"],
        "equipment": player["equipment"],
        "signature_weapon": player["signature_weapon"],
        "advancement": player["advancement"],
        "recruited_drifter_ids": [
            member.drifter_id for member in game_state.recruited_members
        ],
        "active_drifter_ids": party["active_drifter_ids"],
        "outing_rewards": party["outing_rewards"],
        "active_route_id": snapshot["overworld"]["active_route_id"],
        "route_node_id": snapshot["overworld"]["current_route_node_id"],
    }


def _member_summaries(game_state):
    summaries = []
    for member in game_state.recruited_members:
        snapshot = member.snapshot()
        summaries.append(
            {
                "drifter_id": member.drifter_id,
                "level": snapshot["progression"]["level"],
                "xp_into_level": snapshot["progression"]["exp"],
                "growth_points": snapshot["progression"]["growth_points"],
                "attributes": snapshot["attributes"],
                "health": snapshot["resources"]["health"],
                "mana": snapshot["resources"]["mana"],
                "inventory": snapshot["inventory"],
                "equipment": snapshot["equipment"],
                "equipment_refs": snapshot["equipment_refs"],
                "signature_weapon": snapshot["signature_weapon"],
                "advancement": snapshot["advancement"],
            }
        )
    return summaries


def _record_winner(view):
    for entry in reversed(view.log_entries):
        if entry.event_type is BattleEventType.VICTORY:
            return "player"
        if entry.event_type is BattleEventType.DEFEAT:
            return "enemy"
    return None


def _battle_input(view, battle, action_counts, *, policy_id, is_boss):
    if view.interaction_phase is InteractionPhase.ACTIONS:
        options = {option.intent: option for option in view.action_options}
        player = battle.player_state
        hp_percent = player.health.current * 100 // max(1, player.health.maximum)
        active_enemies = sum(not enemy.defeated for enemy in view.enemies)
        if (
            options.get(ActionIntent.HEALING_POTION)
            and options[ActionIntent.HEALING_POTION].enabled
            and hp_percent <= (20 if policy_id == "burst" else 35)
        ):
            intent = ActionIntent.HEALING_POTION
        elif (
            options.get(ActionIntent.MANA_POTION)
            and options[ActionIntent.MANA_POTION].enabled
            and player.mana_resource.current * 100
            <= max(1, player.mana_resource.maximum)
            * (15 if policy_id == "mana_saver" else 25)
        ):
            intent = ActionIntent.MANA_POTION
        elif (
            view.super_meter.activation_offered
            and (
                policy_id == "burst"
                or (policy_id == "mana_saver" and active_enemies >= 3)
                or (policy_id == "cautious" and (hp_percent <= 55 or is_boss))
            )
        ):
            intent = ActionIntent.SUPER
        elif (
            options.get(ActionIntent.HEAL)
            and options[ActionIntent.HEAL].enabled
            and hp_percent <= (40 if policy_id == "mana_saver" else 55)
        ):
            intent = ActionIntent.HEAL
        elif (
            policy_id == "cautious"
            and options.get(ActionIntent.DEFEND)
            and options[ActionIntent.DEFEND].enabled
            and hp_percent <= 35
        ):
            intent = ActionIntent.DEFEND
        else:
            intent = ActionIntent.ATTACK
        action_counts[intent.value] = action_counts.get(intent.value, 0) + 1
        return ChooseAction(intent)

    if view.interaction_phase in {
        InteractionPhase.REGULAR_MOVES,
        InteractionPhase.SUPER_MOVES,
    }:
        moves = {move.name: move for move in battle.player_state.combat_moves}
        options = [option for option in view.move_options if option.enabled]
        if not options:
            raise RuntimeError("the campaign policy received no enabled move")

        def score(option):
            move = moves[option.selection_key]
            expected_power = move.power * move.accuracy
            if move.resource_type is ResourceType.MANA:
                if policy_id == "mana_saver":
                    return expected_power / max(1, move.resource_cost)
                if policy_id == "cautious":
                    return expected_power * 0.9
            return expected_power

        selected = max(options, key=score)
        action_counts[f"move:{selected.selection_key}"] = (
            action_counts.get(f"move:{selected.selection_key}", 0) + 1
        )
        return ChooseMove(selected.selection_key)

    if view.interaction_phase is InteractionPhase.TARGETS:
        enabled = [option for option in view.target_options if option.enabled]
        enemies = {enemy.target_id: enemy for enemy in view.enemies}
        selected = min(
            enabled,
            key=lambda option: (
                enemies[option.target_id].hp_current,
                option.target_id,
            ),
        )
        action_counts[f"target:{selected.target_id}"] = (
            action_counts.get(f"target:{selected.target_id}", 0) + 1
        )
        return ChooseTarget(selected.target_id)

    if view.interaction_phase is InteractionPhase.HEALING_TARGETS:
        targets = list(view.healing_target_options)
        members = {member.target_id: member for member in view.party_members}
        selected = min(
            targets,
            key=lambda option: (
                members[option.target_id].hp_current
                * 100
                // max(1, members[option.target_id].hp_maximum),
                option.target_id,
            ),
        )
        return ChooseHealingTarget(
            selected.target_id,
            item_id=view.healing_item_id,
        )

    if view.interaction_phase is InteractionPhase.HEALING_MOVES:
        moves = {move.name: move for move in battle.player_state.combat_moves}
        options = [option for option in view.move_options if option.enabled]
        selected = max(
            options,
            key=lambda option: moves[option.selection_key].power
            * moves[option.selection_key].accuracy,
        )
        return ChooseMove(selected.selection_key)

    raise RuntimeError(
        f"unsupported campaign battle phase: {view.interaction_phase.value}"
    )


def _settle_battle(
    session,
    view,
    action_counts,
    *,
    policy_id,
    is_boss,
):
    battle = session.active_battle
    encounter_label = (
        battle.encounter_label if battle is not None else view.encounter_label
    )
    node_id = session.game_state.overworld_state.current_route_node_id
    winner = None

    while view.interaction_phase is not InteractionPhase.COMPLETE:
        if battle is None:
            raise RuntimeError("battle view has no active battle before completion")
        view = session.submit(
            _battle_input(
                view,
                battle,
                action_counts,
                policy_id=policy_id,
                is_boss=is_boss,
            )
        )
        if type(view).__name__ != "BattleView":
            break

    if battle is not None:
        winner = battle.winner
    elif type(view).__name__ == "BattleView":
        winner = _record_winner(view)

    while type(view).__name__ == "BattleView":
        view = session.current_view()

    return view, winner, encounter_label, node_id


def _growth_stat_for_point(drifter_id, growth_profile, point_index, available_stats):
    if growth_profile not in GROWTH_PROFILE_IDS:
        raise ValueError(f"unknown growth profile: {growth_profile}")
    if isinstance(point_index, bool) or not isinstance(point_index, int) or point_index < 0:
        raise ValueError("point_index must be a nonnegative integer")

    priority = ROLE_STAT_PRIORITIES[drifter_id]
    if growth_profile == "specialist":
        candidates = priority
    elif growth_profile == "constitution_first":
        candidates = ("constitution",) + priority
    elif growth_profile == "balanced":
        cycle = BALANCED_STAT_CYCLES[drifter_id]
        offset = point_index % len(cycle)
        candidates = cycle[offset:] + cycle[:offset] + priority
    else:
        cycle = TEMPERED_STAT_CYCLES[drifter_id]
        offset = point_index % len(cycle)
        candidates = cycle[offset:] + cycle[:offset] + priority
    return next(
        (stat_name for stat_name in candidates if stat_name in available_stats),
        None,
    )


def _stat_for_advancement_policy(
    drifter_id,
    advancement_policy,
    point_index,
    available_stats,
    *,
    growth_profile="specialist",
):
    if advancement_policy not in ADVANCEMENT_POLICY_IDS:
        raise ValueError(f"unknown advancement policy: {advancement_policy}")
    if advancement_policy == "constitution_only":
        return "constitution" if "constitution" in available_stats else None
    if advancement_policy == "attributes_first_specialist":
        growth_profile = "specialist"
    elif advancement_policy == "attributes_first_balanced":
        growth_profile = "balanced"
    return _growth_stat_for_point(
        drifter_id,
        growth_profile,
        point_index,
        available_stats,
    )


def _spend_growth_points(
    session,
    drifter_id,
    events,
    *,
    growth_profile,
    advancement_policy="skills_first",
):
    player = next(
        member
        for member in session.game_state.recruited_members
        if member.drifter_id == drifter_id
    )
    if not player.growth_points:
        return
    if advancement_policy not in ADVANCEMENT_POLICY_IDS:
        raise ValueError(f"unknown advancement policy: {advancement_policy}")

    origin_screen = session.current_view().screen

    session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
    view = session.submit(ChooseOverworldAction(OverworldAction.SKILLS))
    if view.skills.selected_target_id != drifter_id:
        view = session.submit(ChooseCharacterTarget(drifter_id))
    if advancement_policy == "skills_first":
        for skill_id in (f"{drifter_id}_a01", f"{drifter_id}_p01"):
            view = session.current_view()
            option = next(
                (
                    entry
                    for entry in view.skills.advancement_options
                    if entry.skill_id == skill_id and entry.can_purchase
                ),
                None,
            )
            if option is None:
                continue
            before = _member_summaries(session.game_state)
            session.submit(ChooseAdvancementPurchase(drifter_id, skill_id))
            if skill_id.endswith("_a01"):
                session.submit(
                    ChooseAdvancementEquip(drifter_id, skill_id, slot=0)
                )
            events.append(
                {
                    "type": "skill_purchase",
                    "skill_id": skill_id,
                    "before": before,
                    "after": _member_summaries(session.game_state),
                }
            )

    point_index = sum(
        event["type"] == "stat_increase" for event in events
    )
    while player.growth_points:
        view = session.current_view()
        if view.skills is None:
            break
        stats = {row.stat_name: row for row in view.skills.stats}
        stat = _stat_for_advancement_policy(
            drifter_id,
            advancement_policy,
            point_index,
            {
                stat_name
                for stat_name, row in stats.items()
                if row.increase_enabled
            },
            growth_profile=growth_profile,
        )
        if stat is None:
            break
        before = _member_summaries(session.game_state)
        session.submit(ChoosePermanentStatIncrease(stat))
        events.append(
            {
                "type": "stat_increase",
                "stat": stat,
                "before": before,
                "after": _member_summaries(session.game_state),
            }
        )
        point_index += 1

    for _ in range(5):
        if session.current_view().screen is origin_screen:
            break
        session.submit(ChooseOverworldAction(OverworldAction.BACK))


def _build_save_port(storage_root, scenario_id):
    scenario_root = Path(storage_root) / scenario_id
    profile_id = UUID("00000000-0000-4000-8000-000000000001")
    client_save_ids = count(2)
    return build_default_save_port(
        storage_root=scenario_root / "profiles",
        legacy_path=scenario_root / "legacy.json",
        profile_id_factory=lambda: profile_id,
        client_save_id_factory=lambda: UUID(int=next(client_save_ids)),
    )


def _continue_after_surface_hub(
    session,
    save_port,
    *,
    battle_rng,
    run_event_rng,
    drifter_id,
    seed,
    policy_id,
    growth_profile,
    max_battle_attempts,
    max_failed_attempts_per_encounter,
    exercise_extraction_replay,
    continue_through_floor_five,
):
    campaign = {
        "surface_hub_state": _summary(session.game_state),
        "recruitment": {},
        "tutorial": {},
        "reload": {},
        "vendor_offers": {},
        "alchemist_purchase": {},
        "supply_pack": {},
        "floor_one": {
            "started": False,
            "battle_attempts": [],
            "rest_events": [],
            "progression_events": [],
            "end_members": [],
            "extraction_run": None,
            "replay_entry": None,
            "stop_reason": None,
        },
    }

    selection = session.submit(
        ChooseOverworldAction(OverworldAction.RECRUIT_COMPANION)
    )
    choices = tuple(selection.companion_choices)
    chosen = next(
        (choice for choice in choices if choice.drifter_id == "azhvielle"),
        choices[0] if choices else None,
    )
    if chosen is None:
        campaign["recruitment"]["stop_reason"] = "no_recruitment_offer"
        return campaign
    gold_before = session.game_state.party_state.shared_gold
    ready = session.submit(
        ChooseCompanion(chosen.drifter_id, chosen.event_id)
    )
    campaign["recruitment"] = {
        "selected_drifter_id": chosen.drifter_id,
        "event_id": chosen.event_id,
        "gold_before": gold_before,
        "gold_spent": gold_before - session.game_state.party_state.shared_gold,
        "gold_after": session.game_state.party_state.shared_gold,
        "recruited_drifter_ids": [
            member.drifter_id for member in session.game_state.recruited_members
        ],
        "members_after_recruitment": _member_summaries(session.game_state),
    }
    if ready.screen is not OverworldScreen.PARTY_READY:
        campaign["tutorial"]["stop_reason"] = "party_not_ready"
        return campaign

    tutorial_view = session.submit(
        ChooseOverworldAction(OverworldAction.READY)
    )
    if type(tutorial_view).__name__ != "BattleView":
        campaign["tutorial"]["stop_reason"] = "tutorial_battle_not_started"
        return campaign
    tutorial_actions = {}
    (
        tutorial_view,
        tutorial_winner,
        tutorial_label,
        tutorial_node_id,
    ) = _settle_battle(
        session,
        tutorial_view,
        tutorial_actions,
        policy_id=policy_id,
        is_boss=False,
    )
    campaign["tutorial"] = {
        "encounter_label": tutorial_label,
        "node_id": tutorial_node_id,
        "winner": tutorial_winner,
        "actions": tutorial_actions,
        "state_before_settlement": _summary(session.game_state),
        "members_before_settlement": _member_summaries(session.game_state),
    }
    if tutorial_winner != "player":
        campaign["tutorial"]["stop_reason"] = "tutorial_not_won"
        return campaign

    extraction_view = session.current_view()
    if extraction_view.screen is not OverworldScreen.EXTRACTION:
        campaign["tutorial"]["stop_reason"] = "tutorial_rewards_not_pending"
        return campaign
    receipt = extraction_view.outing_rewards
    if receipt is not None:
        campaign["tutorial"]["rewards"] = {
            "experience": receipt.experience,
            "gold": receipt.gold,
            "items": {
                item.item_id: item.quantity for item in receipt.items
            },
        }
    session.submit(ChooseOverworldAction(OverworldAction.RETURN_TO_HUB))
    campaign["tutorial"]["settled_state"] = _summary(session.game_state)
    campaign["tutorial"]["settled_members"] = _member_summaries(
        session.game_state
    )
    campaign["tutorial"]["completed"] = (
        session.game_state.party_state.tutorial_complete
    )

    loaded = save_port.load()
    campaign["reload"] = {
        "status": loaded.status.value,
        "game_state_restored": loaded.game_state is not None,
    }
    if loaded.game_state is None or loaded.status.value != "loaded":
        campaign["reload"]["stop_reason"] = "post_tutorial_reload_failed"
        return campaign

    session = OverworldSession(
        loaded.game_state,
        battle_factory=lambda player, enemies, **kwargs: Battle(
            player,
            enemies,
            rng=battle_rng,
            **kwargs,
        ),
        enemy_factory=create_enemy_state,
        save_port=save_port,
        run_event_rng=run_event_rng,
    )
    campaign["reload"]["state"] = _summary(session.game_state)
    campaign["reload"]["members"] = _member_summaries(session.game_state)

    session.submit(ChooseOverworldAction(OverworldAction.VENDORS))
    alchemist_view = session.submit(
        ChooseOverworldAction(OverworldAction.ALCHEMIST)
    )
    alchemist_offer = next(
        (item for item in alchemist_view.hub_economy.items
         if item.item_id == "healing_potion"),
        None,
    )
    campaign["vendor_offers"]["alchemist_healing_potion"] = (
        None if alchemist_offer is None else {
            "price": alchemist_offer.base_price,
            "stock": alchemist_offer.stock_quantity,
            "can_buy": alchemist_offer.can_buy,
        }
    )
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    merchant_view = session.submit(
        ChooseOverworldAction(OverworldAction.MERCHANT)
    )
    merchant_offer = next(
        (item for item in merchant_view.hub_economy.items
         if item.item_id == "healing_potion"),
        None,
    )
    campaign["vendor_offers"]["merchant_healing_potion"] = (
        None if merchant_offer is None else {
            "price": merchant_offer.base_price,
            "stock": merchant_offer.stock_quantity,
            "can_buy": merchant_offer.can_buy,
        }
    )
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.VENDORS))
    alchemist_view = session.submit(
        ChooseOverworldAction(OverworldAction.ALCHEMIST)
    )
    alchemist_offer = next(
        (item for item in alchemist_view.hub_economy.items
         if item.item_id == "healing_potion"),
        None,
    )
    if alchemist_offer is None or not alchemist_offer.can_buy:
        campaign["alchemist_purchase"]["stop_reason"] = "offer_unavailable"
        return campaign

    purchase_gold_before = session.game_state.party_state.shared_gold
    seq = session.game_state.party_state.hub_economy_state.transaction_sequence
    purchased = session.submit(
        ChooseHubSupplyAction("buy", "healing_potion", seq, 1)
    )
    stored_potions = session.game_state.party_state.shared_items.get(
        "healing_potion", 0
    )
    campaign["alchemist_purchase"] = {
        "unit_price": alchemist_offer.base_price,
        "stock_before": alchemist_offer.stock_quantity,
        "gold_before": purchase_gold_before,
        "gold_after": session.game_state.party_state.shared_gold,
        "stored_after": stored_potions,
        "save_notice": purchased.notice,
    }
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    inventory_view = session.submit(
        ChooseOverworldAction(OverworldAction.HUB_INVENTORY)
    )
    potion_row = next(
        (item for item in inventory_view.hub_economy.items
         if item.item_id == "healing_potion"),
        None,
    )
    if potion_row is None or not potion_row.can_load:
        campaign["supply_pack"]["stop_reason"] = "potion_not_loadable"
        return campaign
    seq = session.game_state.party_state.hub_economy_state.transaction_sequence
    session.submit(ChooseHubSupplyAction("load", "healing_potion", seq, 1))
    campaign["supply_pack"] = {
        "stored_healing_potions": session.game_state.party_state.shared_items.get(
            "healing_potion", 0
        ),
        "carried_healing_potions": session.game_state.party_state.carried_items.get(
            "healing_potion", 0
        ),
        "carried_units": sum(session.game_state.party_state.carried_items.values()),
        "capacity": inventory_view.hub_economy.carried_capacity,
    }

    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.OPTIONS))
    saved_pack = session.submit(ChooseOverworldAction(OverworldAction.SAVE))
    campaign["supply_pack"]["save_notice"] = saved_pack.notice
    packed_save = save_port.load()
    campaign["supply_pack"]["reload_status"] = packed_save.status.value
    if packed_save.game_state is None or packed_save.status.value != "loaded":
        campaign["supply_pack"]["stop_reason"] = "packed_inventory_reload_failed"
        return campaign
    session = OverworldSession(
        packed_save.game_state,
        battle_factory=lambda player, enemies, **kwargs: Battle(
            player,
            enemies,
            rng=battle_rng,
            **kwargs,
        ),
        enemy_factory=create_enemy_state,
        save_port=save_port,
        run_event_rng=run_event_rng,
    )
    campaign["supply_pack"]["reloaded_carried_items"] = dict(
        session.game_state.party_state.carried_items
    )

    session.submit(ChooseOverworldAction(OverworldAction.REGION_PORTAL))
    session.submit(ChooseRegion("region_1"))
    warning = session.submit(ChooseDestination("floor_one"))
    if warning.screen is not OverworldScreen.FLOOR_ONE_WARNING:
        campaign["floor_one"]["stop_reason"] = "floor_one_not_available"
        return campaign
    started = session.submit(ChooseOverworldAction(OverworldAction.SET_OUT))
    campaign["floor_one"]["started"] = (
        session.game_state.overworld_state.active_route_id == "floor_one"
    )
    current_node_id = session.game_state.overworld_state.current_route_node_id
    campaign["floor_one"]["first_node_id"] = current_node_id
    campaign["floor_one"]["first_encounter_id"] = (
        get_route_node_spec(current_node_id).encounter_id
    )
    campaign["floor_one"]["start_state"] = _summary(session.game_state)
    campaign["floor_one"]["start_members"] = _member_summaries(
        session.game_state
    )
    if not campaign["floor_one"]["started"]:
        campaign["floor_one"]["stop_reason"] = "floor_one_start_failed"
        return campaign

    attempt_counts = {}
    rested_nodes = set()
    extraction_replay_done = False
    floor = campaign["floor_one"]
    for _ in range(max_battle_attempts * 25):
        view = session.current_view()
        if type(view).__name__ == "BattleView":
            node_id = session.game_state.overworld_state.current_route_node_id
            node = get_route_node_spec(node_id)
            before = _summary(session.game_state)
            members_before = _member_summaries(session.game_state)
            actions = {}
            view, winner, label, battle_node_id = _settle_battle(
                session,
                view,
                actions,
                policy_id=policy_id,
                is_boss=node.kind.value == "boss",
            )
            attempts = attempt_counts.get(node_id, 0) + 1
            attempt_counts[node_id] = attempts
            floor["battle_attempts"].append(
                {
                    "node_id": battle_node_id,
                    "outing": "replay" if extraction_replay_done else "initial",
                    "encounter_id": node.encounter_id,
                    "encounter_label": label,
                    "attempt": attempts,
                    "winner": winner,
                    "actions": actions,
                    "before": before,
                    "after": _summary(session.game_state),
                    "members_before": members_before,
                    "members_after": _member_summaries(session.game_state),
                }
            )
            if winner == "enemy" and attempts >= max_failed_attempts_per_encounter:
                floor["stop_reason"] = f"retry_cap:{node_id}"
                break
            continue
        if view.screen is OverworldScreen.HUB:
            floor["stop_reason"] = "hub_reached"
            break
        if view.screen is OverworldScreen.EXTRACTION:
            session.submit(
                ChooseOverworldAction(OverworldAction.RETURN_TO_HUB)
            )
            floor["settlement_state"] = _summary(session.game_state)
            floor["settled_members"] = _member_summaries(session.game_state)
            floor["floor_one_cleared"] = (
                session.game_state.party_state.floor_one_cleared
            )
            floor["stop_reason"] = "extracted_to_hub"
            break
        if view.screen is OverworldScreen.REST:
            node_id = session.game_state.overworld_state.current_route_node_id
            before = _summary(session.game_state)
            members_before = _member_summaries(session.game_state)
            if node_id not in rested_nodes:
                session.submit(ChooseOverworldAction(OverworldAction.REST))
                rested_nodes.add(node_id)
                after = _summary(session.game_state)
                floor["rest_events"].append(
                    {
                        "outing": "replay" if extraction_replay_done else "initial",
                        "node_id": node_id,
                        "hp_before": before["health"]["current"],
                        "hp_after": after["health"]["current"],
                        "mana_before": before["mana"]["current"],
                        "mana_after": after["mana"]["current"],
                        "members_before": members_before,
                        "members_after": _member_summaries(session.game_state),
                    }
                )
                if exercise_extraction_replay and not extraction_replay_done:
                    extraction_view = session.submit(
                        ChooseOverworldAction(OverworldAction.EXTRACT)
                    )
                    if extraction_view.screen is not OverworldScreen.EXTRACTION:
                        floor["stop_reason"] = "rest_extraction_unavailable"
                        break
                    receipt = extraction_view.outing_rewards
                    floor["extraction_run"] = {
                        "rest_node_id": node_id,
                        "state_before_extraction": _summary(session.game_state),
                        "members_before_extraction": _member_summaries(
                            session.game_state
                        ),
                        "secured_rewards": {
                            "experience": receipt.experience,
                            "gold": receipt.gold,
                            "items": {
                                item.item_id: item.quantity
                                for item in receipt.items
                            },
                        },
                        "battle_attempts": list(floor["battle_attempts"]),
                    }
                    session.submit(
                        ChooseOverworldAction(OverworldAction.RETURN_TO_HUB)
                    )
                    floor["extraction_run"]["settled_state"] = _summary(
                        session.game_state
                    )
                    floor["extraction_run"]["settled_members"] = (
                        _member_summaries(session.game_state)
                    )
                    floor["extraction_run"]["floor_one_cleared"] = (
                        session.game_state.party_state.floor_one_cleared
                    )
                    extraction_reload = save_port.load()
                    floor["extraction_run"]["reload_status"] = (
                        extraction_reload.status.value
                    )
                    if (
                        extraction_reload.game_state is None
                        or extraction_reload.status.value != "loaded"
                    ):
                        floor["stop_reason"] = "extraction_reload_failed"
                        break
                    floor["extraction_run"]["reloaded_state"] = _summary(
                        extraction_reload.game_state
                    )
                    floor["extraction_run"]["reloaded_carried_items"] = dict(
                        extraction_reload.game_state.party_state.carried_items
                    )
                    floor["extraction_run"]["reloaded_shared_items"] = dict(
                        extraction_reload.game_state.party_state.shared_items
                    )
                    session = OverworldSession(
                        extraction_reload.game_state,
                        battle_factory=lambda player, enemies, **kwargs: Battle(
                            player,
                            enemies,
                            rng=battle_rng,
                            **kwargs,
                        ),
                        enemy_factory=create_enemy_state,
                        save_port=save_port,
                        run_event_rng=run_event_rng,
                    )
                    inventory_view = session.submit(
                        ChooseOverworldAction(OverworldAction.HUB_INVENTORY)
                    )
                    potion_row = next(
                        (
                            item
                            for item in inventory_view.hub_economy.items
                            if item.item_id == "healing_potion"
                        ),
                        None,
                    )
                    floor["extraction_run"]["supply_repack"] = {
                        "stored_before": session.game_state.party_state.shared_items.get(
                            "healing_potion", 0
                        ),
                        "carried_before": session.game_state.party_state.carried_items.get(
                            "healing_potion", 0
                        ),
                        "can_load": bool(potion_row and potion_row.can_load),
                    }
                    if potion_row is not None and potion_row.can_load:
                        load_sequence = (
                            session.game_state.party_state.hub_economy_state.transaction_sequence
                        )
                        session.submit(
                            ChooseHubSupplyAction(
                                "load", "healing_potion", load_sequence, 1
                            )
                        )
                    floor["extraction_run"]["supply_repack"][
                        "stored_after"
                    ] = session.game_state.party_state.shared_items.get(
                        "healing_potion", 0
                    )
                    floor["extraction_run"]["supply_repack"][
                        "carried_after"
                    ] = session.game_state.party_state.carried_items.get(
                        "healing_potion", 0
                    )
                    session.submit(ChooseOverworldAction(OverworldAction.BACK))
                    session.submit(ChooseOverworldAction(OverworldAction.OPTIONS))
                    repack_save = session.submit(
                        ChooseOverworldAction(OverworldAction.SAVE)
                    )
                    floor["extraction_run"]["supply_repack"]["save_notice"] = (
                        repack_save.notice
                    )
                    repack_reload = save_port.load()
                    floor["extraction_run"]["supply_repack"]["reload_status"] = (
                        repack_reload.status.value
                    )
                    if (
                        repack_reload.game_state is None
                        or repack_reload.status.value != "loaded"
                    ):
                        floor["stop_reason"] = "extraction_repack_reload_failed"
                        break
                    session = OverworldSession(
                        repack_reload.game_state,
                        battle_factory=lambda player, enemies, **kwargs: Battle(
                            player,
                            enemies,
                            rng=battle_rng,
                            **kwargs,
                        ),
                        enemy_factory=create_enemy_state,
                        save_port=save_port,
                        run_event_rng=run_event_rng,
                    )
                    session.submit(
                        ChooseOverworldAction(OverworldAction.REGION_PORTAL)
                    )
                    session.submit(ChooseRegion("region_1"))
                    replay_warning = session.submit(
                        ChooseDestination("floor_one")
                    )
                    if replay_warning.screen is not OverworldScreen.FLOOR_ONE_WARNING:
                        floor["stop_reason"] = "floor_one_replay_unavailable"
                        break
                    session.submit(
                        ChooseOverworldAction(OverworldAction.SET_OUT)
                    )
                    floor["replay_entry"] = {
                        "route_id": session.game_state.overworld_state.active_route_id,
                        "node_id": session.game_state.overworld_state.current_route_node_id,
                        "state": _summary(session.game_state),
                        "members": _member_summaries(session.game_state),
                    }
                    floor["battle_attempts"] = []
                    attempt_counts.clear()
                    rested_nodes.clear()
                    extraction_replay_done = True
                    continue
            else:
                session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
                rested_nodes.remove(node_id)
            continue

        if view.screen is OverworldScreen.MAIN:
            for member in session.game_state.active_party_members:
                if member.growth_points:
                    _spend_growth_points(
                        session,
                        member.character.profile.drifter_id,
                        floor["progression_events"],
                        growth_profile=growth_profile,
                    )
            view = session.current_view()

        route_option = view.contextual_route_option
        action = route_option.action if route_option is not None else None
        if action is OverworldAction.REST:
            session.submit(ChooseOverworldAction(action))
            continue
        if action not in {OverworldAction.ENTER_ENCOUNTER, OverworldAction.RETRY}:
            floor["stop_reason"] = (
                f"no_contextual_action:{view.screen.value}"
                if action is None
                else f"unexpected_action:{action.value}"
            )
            break
        if len(floor["battle_attempts"]) >= max_battle_attempts:
            floor["stop_reason"] = "battle_attempt_limit"
            break
        node_id = session.game_state.overworld_state.current_route_node_id
        node = get_route_node_spec(node_id)
        battle_view = session.submit(ChooseOverworldAction(action))
        if type(battle_view).__name__ != "BattleView":
            floor["stop_reason"] = "encounter_not_started"
            break
    if floor["stop_reason"] is None:
        floor["stop_reason"] = "step_limit"
    floor["end"] = _summary(session.game_state)
    floor["end_members"] = _member_summaries(session.game_state)
    floor["floor_one_cleared"] = session.game_state.party_state.floor_one_cleared
    floor["carried_healing_potions"] = session.game_state.party_state.carried_items.get(
        "healing_potion", 0
    )
    floor["save_calls"] = save_port.calls
    if (
        floor["floor_one_cleared"]
        and session.current_view().screen is OverworldScreen.HUB
    ):
        floor["growth_point_spending"] = []
        for member in session.game_state.recruited_members:
            if member.growth_points:
                _spend_growth_points(
                    session,
                    member.drifter_id,
                    floor["growth_point_spending"],
                    growth_profile=growth_profile,
                )
        floor["post_clear_members"] = _member_summaries(session.game_state)
        session.submit(ChooseOverworldAction(OverworldAction.OPTIONS))
        saved = session.submit(ChooseOverworldAction(OverworldAction.SAVE))
        floor["post_clear_save_notice"] = saved.notice
        reloaded = save_port.load()
        floor["post_clear_reload_status"] = reloaded.status.value
        if reloaded.game_state is not None and reloaded.status.value == "loaded":
            floor["post_clear_reloaded_state"] = _summary(reloaded.game_state)
            floor["post_clear_reloaded_members"] = _member_summaries(
                reloaded.game_state
            )
        else:
            floor["post_clear_reloaded_state"] = None
            floor["post_clear_reloaded_members"] = []
        session.submit(ChooseOverworldAction(OverworldAction.BACK))
        next_recruitment = session.submit(
            ChooseOverworldAction(OverworldAction.RECRUIT_COMPANION)
        )
        floor["post_floor_one_recruitment"] = {
            "screen": next_recruitment.screen.value,
            "notice": next_recruitment.notice,
            "recruited_drifter_ids": [
                member.drifter_id for member in session.game_state.recruited_members
            ],
        }
        session.submit(ChooseOverworldAction(OverworldAction.VENDORS))
        blacksmith = session.submit(
            ChooseOverworldAction(OverworldAction.BLACKSMITH)
        )
        floor["blacksmith_assessment"] = {
            "crafting_level": blacksmith.merchant.crafting_level,
            "crafting_experience": blacksmith.merchant.crafting_experience,
            "materials": [
                {
                    "item_id": material.item_id,
                    "display_name": material.display_name,
                    "quantity": material.quantity,
                }
                for material in blacksmith.merchant.materials
            ],
            "component_recipes": [
                {
                    "component_id": recipe.component_id,
                    "display_name": recipe.display_name,
                    "slot_id": recipe.slot_id,
                    "material_name": recipe.material_name,
                    "material_cost": recipe.material_cost,
                    "material_quantity": recipe.material_quantity,
                    "can_craft": recipe.can_craft,
                    "blocked_reason": recipe.blocked_reason,
                }
                for recipe in blacksmith.merchant.component_recipes
            ],
            "slot_improvements": [
                {
                    "slot_id": slot.slot_id,
                    "progress": slot.progress,
                    "material_id": slot.material_id,
                    "material_cost": slot.material_cost,
                    "material_quantity": slot.material_quantity,
                    "can_improve": slot.can_improve,
                    "blocked_reason": slot.blocked_reason,
                }
                for slot in blacksmith.merchant.slots
            ],
            "equipment_merchandise": [
                {
                    "item_id": item.item_id,
                    "display_name": item.display_name,
                    "base_price": item.base_price,
                    "stock_quantity": item.stock_quantity,
                    "can_buy": item.can_buy,
                    "vendor_id": item.vendor_id,
                    "is_component": item.is_component,
                }
                for item in blacksmith.hub_economy.items
                if item.vendor_id == "blacksmith"
                and (item.stock_quantity > 0 or item.can_buy)
            ],
        }
        session.submit(ChooseMerchantTarget("azhvielle"))
        focus_recipe = next(
            (
                recipe
                for recipe in session.current_view().merchant.component_recipes
                if recipe.component_id == "needle_focus_fitted"
            ),
            None,
        )
        if focus_recipe is not None and focus_recipe.can_craft:
            craft_before_members = _member_summaries(session.game_state)
            craft_before_materials = dict(
                session.game_state.party_state.shared_items
            )
            craft_before_xp = session.current_view().merchant.crafting_experience
            component_seq = (
                session.game_state.party_state.hub_economy_state.transaction_sequence
            )
            crafted = session.submit(
                ChooseMerchantCraftComponent(
                    "azhvielle",
                    "needle_focus_fitted",
                    component_seq,
                )
            )
            floor["component_improvement"] = {
                "target_drifter_id": "azhvielle",
                "component_id": "needle_focus_fitted",
                "material_id": "grade_i_metal",
                "material_quantity_before": craft_before_materials.get(
                    "grade_i_metal", 0
                ),
                "material_quantity_after": session.game_state.party_state.shared_items.get(
                    "grade_i_metal", 0
                ),
                "crafting_experience_before": craft_before_xp,
                "crafting_experience_after": crafted.merchant.crafting_experience,
                "effect_summary": list(focus_recipe.effect_summary),
                "members_before": craft_before_members,
                "members_after": _member_summaries(session.game_state),
                "installed_component_id": session.game_state.member_for_drifter_id(
                    "azhvielle"
                ).signature_weapon_state.components.get("focus_fittings"),
                "notice": crafted.notice,
            }

        helm_offer = next(
            (
                item
                for item in session.current_view().hub_economy.items
                if item.item_id == "field_helm"
            ),
            None,
        )
        if helm_offer is not None and helm_offer.can_buy:
            gold_before = session.game_state.party_state.shared_gold
            helm_seq = (
                session.game_state.party_state.hub_economy_state.transaction_sequence
            )
            bought = session.submit(
                ChooseHubSupplyAction("buy", "field_helm", helm_seq, 1)
            )
            helm = next(
                item
                for item in session.game_state.party_state.equipment_instances
                if item.definition_id == "field_helm"
            )
            floor["equipment_purchase"] = {
                "item_id": "field_helm",
                "price": helm_offer.base_price,
                "gold_before": gold_before,
                "gold_after": session.game_state.party_state.shared_gold,
                "instance_id": helm.instance_id,
                "definition_id": helm.definition_id,
                "secured": helm.secured,
                "stat_bonuses": dict(helm.stat_bonuses),
                "notice": bought.notice,
            }
            session.submit(ChooseOverworldAction(OverworldAction.BACK))
            session.submit(ChooseOverworldAction(OverworldAction.BACK))
            session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
            equipment = session.submit(
                ChooseOverworldAction(OverworldAction.EQUIPMENT)
            )
            equipment = session.submit(ChooseCharacterTarget("branoc"))
            inspected = session.submit(ChooseEquipmentInstance(helm.instance_id))
            before_equip = _member_summaries(session.game_state)
            equipped = session.submit(
                ChooseEquipmentAction(
                    target_drifter_id="branoc",
                    equipment_instance_id=helm.instance_id,
                    operation=EquipmentOperation.EQUIP,
                )
            )
            floor["equipment_purchase"]["equipped_by_drifter_id"] = "branoc"
            floor["equipment_purchase"]["selected_target_id"] = (
                inspected.equipment.selected_target_id
            )
            floor["equipment_purchase"]["equipment_screen"] = equipment.screen.value
            floor["equipment_purchase"]["selected_instance_id"] = (
                inspected.equipment.selected_instance_id
            )
            floor["equipment_purchase"]["selected_equipment"] = [
                {
                    "instance_id": item.instance_id,
                    "definition_id": item.category,
                    "equipped_by_drifter_id": item.equipped_by_drifter_id,
                    "secured": item.secured,
                }
                for item in inspected.equipment.instances
                if item.instance_id == helm.instance_id
            ]
            floor["equipment_purchase"]["available_actions"] = [
                {
                    "operation": action.operation,
                    "enabled": action.enabled,
                    "disabled_reason": action.disabled_reason,
                }
                for action in inspected.equipment.actions
            ]
            floor["equipment_purchase"]["equip_notice"] = equipped.notice
            floor["equipment_purchase"]["members_before_equip"] = before_equip
            floor["equipment_purchase"]["members_after_equip"] = _member_summaries(
                session.game_state
            )
            session.submit(ChooseOverworldAction(OverworldAction.BACK))
            session.submit(ChooseOverworldAction(OverworldAction.BACK))
            session.submit(ChooseOverworldAction(OverworldAction.OPTIONS))
            equipment_save = session.submit(
                ChooseOverworldAction(OverworldAction.SAVE)
            )
            floor["equipment_purchase"]["save_notice"] = equipment_save.notice
            equipment_reload = save_port.load()
            floor["equipment_purchase"]["reload_status"] = (
                equipment_reload.status.value
            )
            floor["post_equipment_reloaded_state"] = None
            floor["post_equipment_reloaded_members"] = []
            floor["equipment_purchase"]["reloaded_instance_id"] = None
            floor["equipment_purchase"]["reloaded_equipped_by_drifter_id"] = None
            if equipment_reload.game_state is not None:
                floor["post_equipment_reloaded_state"] = _summary(
                    equipment_reload.game_state
                )
                floor["post_equipment_reloaded_members"] = _member_summaries(
                    equipment_reload.game_state
                )
                restored_helm = next(
                    (
                        item
                        for item in equipment_reload.game_state.party_state.equipment_instances
                        if item.instance_id == helm.instance_id
                    ),
                    None,
                )
                if restored_helm is not None:
                    floor["equipment_purchase"]["reloaded_instance_id"] = (
                        restored_helm.instance_id
                    )
                    restored_equipped_id = equipment_reload.game_state.member_for_drifter_id(
                        "branoc"
                    ).equipped_equipment_ids.get("helm")
                    floor["equipment_purchase"][
                        "reloaded_equipped_by_drifter_id"
                    ] = "branoc" if restored_equipped_id == helm.instance_id else None
    if continue_through_floor_five:
        campaign["later_floors"] = _continue_through_floor_five(
            save_port,
            battle_rng=battle_rng,
            run_event_rng=run_event_rng,
            seed=seed,
            policy_id=policy_id,
            growth_profile=growth_profile,
            max_battle_attempts=max_battle_attempts,
            max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
        )
    return campaign


class _RecordingSavePort:
    def __init__(self, save_port):
        self._save_port = save_port
        self.calls = []

    def inspect(self):
        result = self._save_port.inspect()
        self.calls.append({"operation": "inspect", "status": result.status.value})
        return result

    def load(self):
        result = self._save_port.load()
        self.calls.append({"operation": "load", "status": result.status.value})
        return result

    def save(self, game_state):
        result = self._save_port.save(game_state)
        self.calls.append({"operation": "save", "status": result.status.value})
        return result


def _campaign_session(game_state, save_port, battle_rng, run_event_rng, now_factory=None):
    return OverworldSession(
        game_state,
        battle_factory=lambda player, enemies, **kwargs: Battle(
            player,
            enemies,
            rng=battle_rng,
            **kwargs,
        ),
        enemy_factory=create_enemy_state,
        save_port=save_port,
        run_event_rng=run_event_rng,
        now_factory=now_factory,
    )


def _choose_campaign_pair(session, desired_ids):
    view = session.submit(ChooseOverworldAction(OverworldAction.SELECT_PARTY))
    selected = next(
        (
            choice.drifter_ids
            for choice in view.active_party_choices
            if set(choice.drifter_ids) == set(desired_ids)
        ),
        None,
    )
    if selected is None:
        return {"selected": False, "available": [
            list(choice.drifter_ids) for choice in view.active_party_choices
        ]}
    result = session.submit(ChooseActivePair(selected))
    return {
        "selected": result.screen is OverworldScreen.HUB,
        "active_drifter_ids": list(session.game_state.party_state.active_drifter_ids),
    }


def _enter_campaign_destination(session, destination_id):
    session.submit(ChooseOverworldAction(OverworldAction.REGION_PORTAL))
    region_view = session.current_view()
    region = next(
        (
            choice
            for choice in region_view.region_choices
            if choice.region_id == "region_1" and choice.selectable
        ),
        None,
    )
    if region is None:
        return None
    session.submit(ChooseRegion(region.region_id))
    return session.submit(ChooseDestination(destination_id))


def _campaign_pending_action(game_state):
    pending = (
        (game_state.floor_two_boss_settlement_pending, OverworldAction.FINALIZE_FLOOR_TWO_CLEAR),
        (game_state.floor_three_boss_settlement_pending, OverworldAction.FINALIZE_FLOOR_THREE_CLEAR),
        (game_state.floor_four_boss_settlement_pending, OverworldAction.FINALIZE_FLOOR_FOUR_CLEAR),
        (game_state.floor_five_approach_settlement_pending, OverworldAction.FINALIZE_FLOOR_FIVE_APPROACH),
        (game_state.floor_five_reunion_settlement_pending, OverworldAction.FINALIZE_FLOOR_FIVE_REUNION),
    )
    return next((action for active, action in pending if active), None)


def _drive_campaign_route(
    session,
    route_id,
    *,
    policy_id,
    growth_profile,
    max_battle_attempts,
    max_failed_attempts_per_encounter,
):
    result = {
        "route_id": route_id,
        "start": _summary(session.game_state),
        "start_members": _member_summaries(session.game_state),
        "battle_attempts": [],
        "rest_events": [],
        "progression_events": [],
        "settlements": [],
        "stop_reason": None,
    }
    attempts_by_node = {}
    for _ in range(max_battle_attempts * 35):
        view = session.current_view()
        pending_action = _campaign_pending_action(session.game_state)
        if pending_action is not None:
            session.submit(ChooseOverworldAction(pending_action))
            result["settlements"].append({
                "action": pending_action.value,
                "state": _summary(session.game_state),
                "notice": session.current_view().notice,
            })
            continue
        if isinstance(view, BattleView):
            node_id = session.game_state.overworld_state.current_route_node_id
            node = get_route_node_spec(node_id)
            before = _summary(session.game_state)
            members_before = _member_summaries(session.game_state)
            actions = {}
            view, winner, label, battle_node_id = _settle_battle(
                session,
                view,
                actions,
                policy_id=policy_id,
                is_boss=node.kind.value == "boss",
            )
            attempt = attempts_by_node.get(node_id, 0) + 1
            attempts_by_node[node_id] = attempt
            result["battle_attempts"].append({
                "node_id": battle_node_id,
                "encounter_id": node.encounter_id,
                "encounter_label": label,
                "attempt": attempt,
                "winner": winner,
                "actions": actions,
                "before": before,
                "after": _summary(session.game_state),
                "members_before": members_before,
                "members_after": _member_summaries(session.game_state),
            })
            if winner == "enemy" and attempt >= max_failed_attempts_per_encounter:
                result["stop_reason"] = f"retry_cap:{node_id}"
                break
            continue
        if view.screen is OverworldScreen.HUB:
            result["stop_reason"] = "hub_reached"
            break
        if view.screen is OverworldScreen.REST:
            node_id = session.game_state.overworld_state.current_route_node_id
            helper = None
            if (
                route_id == "floor_two"
                and node_id == "floor_two_pre_boss_rest"
                and session.game_state.party_state.floor_two_boss_helper_id is None
            ):
                session.submit(
                    ChooseOverworldAction(OverworldAction.CHOOSE_FLOOR_TWO_HELPER)
                )
                helper_view = session.current_view()
                choices = tuple(helper_view.temporary_helper_choices)
                selected_helper = next(
                    (choice.drifter_id for choice in choices if choice.drifter_id == "joruun"),
                    choices[0].drifter_id if choices else None,
                )
                if selected_helper is None:
                    result["stop_reason"] = "floor_two_helper_unavailable"
                    break
                session.submit(ChooseFloorTwoBossHelper(selected_helper))
                helper = selected_helper
            growth_before = []
            for member in session.game_state.active_party_members:
                if member.growth_points:
                    _spend_growth_points(
                        session,
                        member.drifter_id,
                        result["progression_events"],
                        growth_profile=growth_profile,
                    )
                    growth_before.append(member.drifter_id)
            before = _member_summaries(session.game_state)
            session.submit(ChooseOverworldAction(OverworldAction.REST))
            after_recovery = _member_summaries(session.game_state)
            if session.current_view().screen is OverworldScreen.REST:
                session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
            result["rest_events"].append({
                "node_id": node_id,
                "temporary_helper": helper,
                "growth_spent_for": growth_before,
                "members_before": before,
                "members_after_recovery": after_recovery,
                "members_after_advance": _member_summaries(session.game_state),
            })
            continue
        if view.screen is OverworldScreen.EXTRACTION:
            session.submit(ChooseOverworldAction(OverworldAction.RETURN_TO_HUB))
            result["stop_reason"] = "extracted_to_hub"
            break
        if view.screen is OverworldScreen.MAIN:
            for member in session.game_state.active_party_members:
                if member.growth_points:
                    _spend_growth_points(
                        session,
                        member.drifter_id,
                        result["progression_events"],
                        growth_profile=growth_profile,
                    )
            view = session.current_view()
            option = view.contextual_route_option
            action = option.action if option is not None else None
            if action is None:
                result["stop_reason"] = "no_contextual_action:main"
                break
            if action in {OverworldAction.ENTER_ENCOUNTER, OverworldAction.RETRY}:
                if len(result["battle_attempts"]) >= max_battle_attempts:
                    result["stop_reason"] = "battle_attempt_limit"
                    break
                session.submit(ChooseOverworldAction(action))
                continue
            if action is OverworldAction.REST:
                session.submit(ChooseOverworldAction(action))
                continue
            result["stop_reason"] = f"unexpected_action:{action.value}"
            break
        result["stop_reason"] = f"unexpected_screen:{view.screen.value}"
        break
    if result["stop_reason"] is None:
        result["stop_reason"] = "step_limit"
    result["end"] = _summary(session.game_state)
    result["end_members"] = _member_summaries(session.game_state)
    result["floor_clear_flags"] = {
        "floor_two": session.game_state.party_state.floor_two_cleared,
        "floor_three": session.game_state.party_state.floor_three_cleared,
        "floor_four": session.game_state.party_state.floor_four_cleared,
        "floor_five": session.game_state.party_state.floor_five_cleared,
        "region_two_unlocked": session.game_state.party_state.region_two_unlocked,
    }
    result["failed_attempts"] = sum(
        row["winner"] == "enemy" for row in result["battle_attempts"]
    )
    return result


def _continue_through_floor_five(
    save_port,
    *,
    battle_rng,
    run_event_rng,
    seed,
    policy_id,
    growth_profile,
    max_battle_attempts,
    max_failed_attempts_per_encounter,
):
    clock = [datetime(2026, 12, 1, tzinfo=timezone.utc)]
    now_factory = lambda: clock[0]
    result = {
        "measurement_boundary": (
            "Elapsed time is controlled by the audit clock; gameplay outcomes, "
            "rewards, purchases, and progression use authoritative services."
        ),
        "seed": seed,
        "recruitment": [],
        "intermediate_outings": [],
        "routes": {},
        "expedition": {},
        "stop_reason": None,
    }
    loaded = save_port.load()
    result["surface_clear_reload_status"] = loaded.status.value
    if loaded.game_state is None or loaded.status.value != "loaded":
        result["stop_reason"] = "surface_clear_reload_failed"
        return result
    session = _campaign_session(
        loaded.game_state,
        save_port,
        battle_rng,
        run_event_rng,
        now_factory,
    )
    if not session.game_state.party_state.floor_one_cleared:
        result["stop_reason"] = "surface_clear_not_persisted"
        return result

    def start_destination(destination_id):
        view = _enter_campaign_destination(session, destination_id)
        if (
            view is not None
            and getattr(view, "screen", None) is OverworldScreen.FLOOR_ONE_WARNING
        ):
            return session.submit(ChooseOverworldAction(OverworldAction.SET_OUT))
        return view

    floor_two = start_destination("floor_two")
    if session.game_state.overworld_state.active_route_id != "floor_two":
        result["routes"]["floor_two"] = {
            "start_notice": getattr(floor_two, "notice", None),
            "stop_reason": "floor_two_start_failed",
            "state": _summary(session.game_state),
        }
        result["stop_reason"] = "floor_two_start_failed"
        return result
    result["routes"]["floor_two"] = _drive_campaign_route(
        session,
        "floor_two",
        policy_id=policy_id,
        growth_profile=growth_profile,
        max_battle_attempts=max_battle_attempts,
        max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
    )
    if result["routes"]["floor_two"]["stop_reason"] != "hub_reached":
        result["stop_reason"] = "floor_two:" + result["routes"]["floor_two"]["stop_reason"]
        return result

    for drifter_id in ("zhaivra", "joruun"):
        selection = session.submit(
            ChooseOverworldAction(OverworldAction.RECRUIT_COMPANION)
        )
        choice = next(
            (item for item in selection.companion_choices if item.drifter_id == drifter_id),
            None,
        )
        if choice is None:
            result["recruitment"].append({
                "drifter_id": drifter_id,
                "available": False,
                "gold_before": session.game_state.party_state.shared_gold,
            })
            result["stop_reason"] = f"recruitment_unavailable:{drifter_id}"
            return result
        gold_before = session.game_state.party_state.shared_gold
        recruited = session.submit(
            ChooseCompanion(drifter_id, "floor_two_hub_recruitment")
        )
        result["recruitment"].append({
            "drifter_id": drifter_id,
            "available": True,
            "gold_before": gold_before,
            "gold_after": session.game_state.party_state.shared_gold,
            "gold_spent": gold_before - session.game_state.party_state.shared_gold,
            "level": session.game_state.member_for_drifter_id(drifter_id).level_state.current,
            "notice": recruited.notice,
            "recruited": drifter_id in {
                member.drifter_id for member in session.game_state.recruited_members
            },
        })
        if drifter_id not in {
            member.drifter_id for member in session.game_state.recruited_members
        }:
            result["stop_reason"] = f"recruitment_failed:{drifter_id}"
            return result

    recruitment_reload = save_port.load()
    result["recruitment_reload_status"] = recruitment_reload.status.value
    if recruitment_reload.game_state is None:
        result["stop_reason"] = "recruitment_reload_failed"
        return result
    session = _campaign_session(
        recruitment_reload.game_state,
        save_port,
        battle_rng,
        run_event_rng,
        now_factory,
    )
    result["roster_after_recruitment"] = _member_summaries(session.game_state)

    pair = _choose_campaign_pair(session, ("zhaivra", "joruun"))
    result["floor_one_replay_pair"] = pair
    if not pair["selected"]:
        result["stop_reason"] = "newcomer_pair_unavailable_for_replay"
        return result
    start_destination("floor_one")
    if session.game_state.overworld_state.active_route_id != "floor_one":
        result["stop_reason"] = "floor_one_replay_start_failed"
        return result
    result["routes"]["newcomer_floor_one_replay"] = _drive_campaign_route(
        session,
        "floor_one",
        policy_id=policy_id,
        growth_profile=growth_profile,
        max_battle_attempts=max_battle_attempts,
        max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
    )
    if result["routes"]["newcomer_floor_one_replay"]["stop_reason"] != "hub_reached":
        result["stop_reason"] = "newcomer_floor_one_replay:" + result["routes"]["newcomer_floor_one_replay"]["stop_reason"]
        return result
    replay_reload = save_port.load()
    result["newcomer_replay_reload_status"] = replay_reload.status.value
    if replay_reload.game_state is None:
        result["stop_reason"] = "newcomer_replay_reload_failed"
        return result
    session = _campaign_session(
        replay_reload.game_state,
        save_port,
        battle_rng,
        run_event_rng,
        now_factory,
    )

    pair = _choose_campaign_pair(session, ("branoc", "azhvielle"))
    result["floor_three_pair"] = pair
    if not pair["selected"]:
        result["stop_reason"] = "floor_three_pair_unavailable"
        return result
    floor_three = start_destination("floor_three")
    if session.game_state.overworld_state.active_route_id != "floor_three":
        result["routes"]["floor_three"] = {
            "start_notice": getattr(floor_three, "notice", None),
            "stop_reason": "floor_three_start_failed",
            "state": _summary(session.game_state),
        }
        result["stop_reason"] = "floor_three_start_failed"
        return result
    result["routes"]["floor_three"] = _drive_campaign_route(
        session,
        "floor_three",
        policy_id=policy_id,
        growth_profile=growth_profile,
        max_battle_attempts=max_battle_attempts,
        max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
    )
    if result["routes"]["floor_three"]["stop_reason"] != "hub_reached":
        result["stop_reason"] = "floor_three:" + result["routes"]["floor_three"]["stop_reason"]
        return result

    session.submit(
        ChooseOverworldAction(OverworldAction.DROWNED_RELIQUARY_BRIEFING)
    )
    result["drowned_reliquary_briefing"] = {
        "completed": "m8_drowned_reliquary_briefing"
        in session.game_state.story_state.completed_events,
        "knowledge_status": session.game_state.story_state.knowledge_status(
            "m8_fact_drowned_reliquary"
        ).value,
        "notice": session.current_view().notice,
    }
    floor_four_setup = session.submit(ChooseOverworldAction(OverworldAction.EXPEDITIONS))
    if floor_four_setup.screen is not OverworldScreen.EXPEDITIONS:
        result["stop_reason"] = "expedition_screen_unavailable"
        return result
    setup_view = session.submit(
        ChooseOverworldAction(OverworldAction.PREPARE_EXPEDITION_FLOOR_FOUR)
    )
    result["expedition"]["setup_screen"] = setup_view.screen.value
    result["expedition"]["available_plans"] = [
        {
            "destination_floor_id": choice.destination_floor_id,
            "category": choice.category,
            "enabled": choice.enabled,
            "disabled_reason": choice.disabled_reason,
        }
        for choice in setup_view.expedition_choices
    ]
    plan_view = session.submit(ChooseExpeditionPlan("floor_one", "training"))
    result["expedition"]["plan_screen"] = plan_view.screen.value
    result["expedition"]["plan_notice"] = plan_view.notice
    confirmation = session.current_view()
    if confirmation.screen is not OverworldScreen.EXPEDITION_CONFIRMATION:
        result["expedition"]["stop_reason"] = "training_plan_unavailable"
        result["stop_reason"] = "training_plan_unavailable"
        return result
    energy_before = session.game_state.expedition_state.energy
    assignment_view = session.submit(ChooseOverworldAction(OverworldAction.CONFIRM))
    assignment = session.game_state.expedition_state.active_assignment
    if assignment is None or session.game_state.overworld_state.active_route_id != "floor_four":
        result["expedition"]["stop_reason"] = "floor_four_training_launch_failed"
        result["expedition"]["notice"] = getattr(assignment_view, "notice", None)
        result["stop_reason"] = "floor_four_training_launch_failed"
        return result
    result["expedition"]["launch"] = {
        "assignment": assignment,
        "energy_before": energy_before,
        "energy_after_launch": session.game_state.expedition_state.energy,
        "active_pair": list(session.game_state.party_state.active_drifter_ids),
        "expedition_pair": assignment["expedition_drifter_ids"],
        "start_time": clock[0].isoformat(),
        "initial_remaining_seconds": session.game_state.expedition_state.assignment_remaining_seconds(clock[0]),
    }
    clock[0] += timedelta(minutes=20)
    result["expedition"]["time_after_elapsed"] = clock[0].isoformat()

    result["routes"]["floor_four"] = _drive_campaign_route(
        session,
        "floor_four",
        policy_id=policy_id,
        growth_profile=growth_profile,
        max_battle_attempts=max_battle_attempts,
        max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
    )
    if result["routes"]["floor_four"]["stop_reason"] != "hub_reached":
        result["stop_reason"] = "floor_four:" + result["routes"]["floor_four"]["stop_reason"]
        return result
    reports = session.game_state.expedition_state.reports
    report = next((item for item in reports if item["report_id"] == assignment["assignment_id"]), None)
    result["expedition"]["settled_report"] = report
    if report is None:
        result["expedition"]["stop_reason"] = "completed_assignment_report_missing"
        result["stop_reason"] = "completed_assignment_report_missing"
        return result
    session.submit(ChooseOverworldAction(OverworldAction.EXPEDITIONS))
    report_view = next(
        (item for item in session.current_view().expedition_reports if item.report_id == report["report_id"]),
        None,
    )
    if report_view is None:
        result["stop_reason"] = "training_report_not_presented"
        return result
    session.submit(ChooseExpeditionReport(report_view.report_id))
    result["expedition"]["report_after_claim"] = next(
        item for item in session.game_state.expedition_state.reports
        if item["report_id"] == report_view.report_id
    )
    result["expedition"]["claimed_notice"] = session.current_view().notice
    claimed_reload = save_port.load()
    result["expedition"]["reload_status"] = claimed_reload.status.value
    if claimed_reload.game_state is None:
        result["stop_reason"] = "training_claim_reload_failed"
        return result
    session = _campaign_session(
        claimed_reload.game_state,
        save_port,
        battle_rng,
        run_event_rng,
        now_factory,
    )

    approach = _enter_campaign_destination(session, "ashen_vault")
    if session.game_state.overworld_state.active_route_id != "floor_five_approach":
        result["routes"]["floor_five_approach"] = {
            "start_notice": getattr(approach, "notice", None),
            "stop_reason": "floor_five_approach_start_failed",
            "state": _summary(session.game_state),
        }
        result["stop_reason"] = "floor_five_approach_start_failed"
        return result
    result["routes"]["floor_five_approach"] = _drive_campaign_route(
        session,
        "floor_five_approach",
        policy_id=policy_id,
        growth_profile=growth_profile,
        max_battle_attempts=max_battle_attempts,
        max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
    )
    if result["routes"]["floor_five_approach"]["stop_reason"] != "hub_reached":
        result["stop_reason"] = "floor_five_approach:" + result["routes"]["floor_five_approach"]["stop_reason"]
        return result
    approach_reload = save_port.load()
    result["floor_five_approach_reload_status"] = approach_reload.status.value
    if approach_reload.game_state is None:
        result["stop_reason"] = "floor_five_approach_reload_failed"
        return result
    session = _campaign_session(
        approach_reload.game_state,
        save_port,
        battle_rng,
        run_event_rng,
        now_factory,
    )
    reunion_view = session.submit(
        ChooseOverworldAction(OverworldAction.CHALLENGE_ASHEN_REGENT)
    )
    if session.game_state.overworld_state.active_route_id != "floor_five_reunion":
        result["routes"]["floor_five_reunion"] = {
            "start_notice": getattr(reunion_view, "notice", None),
            "stop_reason": "reunion_boss_start_failed",
            "state": _summary(session.game_state),
        }
        result["stop_reason"] = "reunion_boss_start_failed"
        return result
    result["routes"]["floor_five_reunion"] = _drive_campaign_route(
        session,
        "floor_five_reunion",
        policy_id=policy_id,
        growth_profile=growth_profile,
        max_battle_attempts=max_battle_attempts,
        max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
    )
    final = result["routes"]["floor_five_reunion"]
    result["campaign_complete"] = bool(
        final["stop_reason"] == "hub_reached"
        and final["floor_clear_flags"]["floor_five"]
        and final["floor_clear_flags"]["region_two_unlocked"]
    )
    result["stop_reason"] = (
        "campaign_completed_through_region_two_unlock"
        if result["campaign_complete"]
        else "floor_five_reunion:" + final["stop_reason"]
    )
    result["final_state"] = _summary(session.game_state)
    result["final_members"] = _member_summaries(session.game_state)
    result["outing_count_after_surface"] = sum(
        route.get("stop_reason") in {"hub_reached", "extracted_to_hub"}
        for route in result["routes"].values()
    )
    return result


def run_chronological_scenario(
    drifter_id,
    *,
    seed,
    policy_id="mana_saver",
    max_battle_attempts=120,
    max_failed_attempts_per_encounter=15,
    growth_profile="specialist",
    continue_after_hub=False,
    exercise_extraction_replay=False,
    continue_through_floor_five=False,
    storage_root,
):
    if drifter_id not in DRIFTER_IDS:
        raise ValueError(f"unknown starting Drifter: {drifter_id}")
    if policy_id not in POLICY_IDS:
        raise ValueError(f"unknown campaign policy: {policy_id}")
    if growth_profile not in GROWTH_PROFILE_IDS:
        raise ValueError(f"unknown growth profile: {growth_profile}")
    if not isinstance(continue_after_hub, bool):
        raise TypeError("continue_after_hub must be a bool")
    if not isinstance(exercise_extraction_replay, bool):
        raise TypeError("exercise_extraction_replay must be a bool")
    if not isinstance(continue_through_floor_five, bool):
        raise TypeError("continue_through_floor_five must be a bool")
    if exercise_extraction_replay and not continue_after_hub:
        raise ValueError("extraction/replay exercise requires Hub continuation")
    if continue_through_floor_five and not continue_after_hub:
        raise ValueError("Floor V continuation requires continue_after_hub")
    for name, value in (
        ("seed", seed),
        ("max_battle_attempts", max_battle_attempts),
        ("max_failed_attempts_per_encounter", max_failed_attempts_per_encounter),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer")
        if name != "seed" and value <= 0:
            raise ValueError(f"{name} must be positive")

    game_state = create_new_game(drifter_id)
    battle_rng = random.Random(seed)
    run_event_rng = random.Random(seed ^ 0xB202612)
    scenario_id = f"{drifter_id}-{policy_id}-{seed}"
    save_port = _RecordingSavePort(_build_save_port(storage_root, scenario_id))
    session = OverworldSession(
        game_state,
        battle_factory=lambda player, enemies, **kwargs: Battle(
            player,
            enemies,
            rng=battle_rng,
            **kwargs,
        ),
        enemy_factory=create_enemy_state,
        save_port=save_port,
        run_event_rng=run_event_rng,
    )

    result = {
        "scenario_id": scenario_id,
        "baseline_sha": QUALIFIED_B1_BASELINE_SHA,
        "policy_id": policy_id,
        "growth_profile": growth_profile,
        "exercise_extraction_replay": exercise_extraction_replay,
        "seed": seed,
        "start": {
            "source": "create_new_game",
            **_summary(game_state),
        },
        "battle_attempts": [],
        "rest_events": [],
        "progression_events": [],
        "growth_profile": growth_profile,
        "stop_reason": None,
    }
    encounter_attempts = {}

    for _ in range(max_battle_attempts * 20):
        view = session.current_view()
        if view.screen is OverworldScreen.HUB:
            result["stop_reason"] = "hub_reached"
            break

        if view.screen is OverworldScreen.REST:
            before = _summary(session.game_state)
            view = session.submit(
                ChooseOverworldAction(OverworldAction.REST)
            )
            after = _summary(session.game_state)
            result["rest_events"].append(
                {
                    "action": "rest",
                    "location": before["route_node_id"],
                    "hp_before": before["health"]["current"],
                    "hp_after": after["health"]["current"],
                    "mana_before": before["mana"]["current"],
                    "mana_after": after["mana"]["current"],
                }
            )
            continue

        if (
            view.screen is OverworldScreen.MAIN
            and session.game_state.player_state.growth_points
        ):
            _spend_growth_points(
                session,
                drifter_id,
                result["progression_events"],
                growth_profile=growth_profile,
            )
            view = session.current_view()

        route_option = view.contextual_route_option
        action = route_option.action if route_option is not None else None
        if action is None:
            result["stop_reason"] = f"no_contextual_action:{view.screen.value}"
            break

        node_id = session.game_state.overworld_state.current_route_node_id
        if action in {OverworldAction.ENTER_ENCOUNTER, OverworldAction.RETRY}:
            if len(result["battle_attempts"]) >= max_battle_attempts:
                result["stop_reason"] = "battle_attempt_limit"
                break
            before = _summary(session.game_state)
            node_spec = get_route_node_spec(node_id)
            action_counts = {}
            view = session.submit(ChooseOverworldAction(action))
            if type(view).__name__ != "BattleView":
                result["stop_reason"] = "encounter_not_started"
                result["encounter_start_notice"] = getattr(view, "notice", None)
                break
            view, winner, label, battle_node_id = _settle_battle(
                session,
                view,
                action_counts,
                policy_id=policy_id,
                is_boss=node_spec.kind.value == "boss",
            )
            after = _summary(session.game_state)
            attempts = encounter_attempts.get(node_spec.node_id, 0) + 1
            encounter_attempts[node_spec.node_id] = attempts
            result["battle_attempts"].append(
                {
                    "node_id": battle_node_id,
                    "encounter_id": node_spec.encounter_id,
                    "encounter_label": label,
                    "attempt": attempts,
                    "winner": winner,
                    "actions": action_counts,
                    "before": before,
                    "after": after,
                }
            )
            if winner == "enemy" and attempts >= max_failed_attempts_per_encounter:
                result["stop_reason"] = f"retry_cap:{node_spec.node_id}"
                break
            continue

        view = session.submit(ChooseOverworldAction(action))

    if result["stop_reason"] is None:
        result["stop_reason"] = "step_limit"
    result["end"] = _summary(session.game_state)
    save_status = save_port.inspect()
    result["save_status"] = getattr(save_status.status, "value", str(save_status.status))
    result["save_calls"] = save_port.calls
    if continue_after_hub and result["stop_reason"] == "hub_reached":
        result["post_hub_campaign"] = _continue_after_surface_hub(
            session,
            save_port,
            battle_rng=battle_rng,
            run_event_rng=run_event_rng,
            drifter_id=drifter_id,
            seed=seed,
            policy_id=policy_id,
            growth_profile=growth_profile,
            max_battle_attempts=max_battle_attempts,
            max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
            exercise_extraction_replay=exercise_extraction_replay,
            continue_through_floor_five=continue_through_floor_five,
        )
    return result


def run_matrix(
    *,
    seeds,
    drifter_ids=DRIFTER_IDS,
    policy_ids=POLICY_IDS,
    max_battle_attempts=120,
    max_failed_attempts_per_encounter=15,
    growth_profile="specialist",
    continue_after_hub=False,
    exercise_extraction_replay=False,
    continue_through_floor_five=False,
    storage_root,
):
    return {
        "baseline_sha": QUALIFIED_B1_BASELINE_SHA,
        "runtime_tree": "authoritative Python gameplay services via OverworldSession",
        "seed_policy": "one campaign-scoped random stream per scenario",
        "growth_profile": growth_profile,
        "continue_after_hub": continue_after_hub,
        "exercise_extraction_replay": exercise_extraction_replay,
        "continue_through_floor_five": continue_through_floor_five,
        "scenarios": [
            run_chronological_scenario(
                drifter_id,
                seed=seed,
                policy_id=policy_id,
                max_battle_attempts=max_battle_attempts,
                max_failed_attempts_per_encounter=max_failed_attempts_per_encounter,
                growth_profile=growth_profile,
                continue_after_hub=continue_after_hub,
                exercise_extraction_replay=exercise_extraction_replay,
                continue_through_floor_five=continue_through_floor_five,
                storage_root=storage_root,
            )
            for policy_id in policy_ids
            for drifter_id in drifter_ids
            for seed in seeds
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="20261201,20261202,20261203")
    parser.add_argument("--drifters", default=",".join(DRIFTER_IDS))
    parser.add_argument("--policies", default=",".join(POLICY_IDS))
    parser.add_argument("--max-battle-attempts", type=int, default=120)
    parser.add_argument("--retry-cap", type=int, default=15)
    parser.add_argument("--growth-profile", choices=GROWTH_PROFILE_IDS, default="specialist")
    parser.add_argument("--continue-after-hub", action="store_true")
    parser.add_argument("--exercise-extraction-replay", action="store_true")
    parser.add_argument("--continue-through-floor-five", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    seeds = tuple(int(value.strip()) for value in args.seeds.split(","))
    drifters = tuple(value.strip() for value in args.drifters.split(","))
    policies = tuple(value.strip() for value in args.policies.split(","))
    with tempfile.TemporaryDirectory(prefix="dd-b2-chronological-") as temporary:
        result = run_matrix(
            seeds=seeds,
            drifter_ids=drifters,
            policy_ids=policies,
            max_battle_attempts=args.max_battle_attempts,
            max_failed_attempts_per_encounter=args.retry_cap,
            growth_profile=args.growth_profile,
            continue_after_hub=args.continue_after_hub,
            exercise_extraction_replay=args.exercise_extraction_replay,
            continue_through_floor_five=args.continue_through_floor_five,
            storage_root=temporary,
        )
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)


if __name__ == "__main__":
    main()
