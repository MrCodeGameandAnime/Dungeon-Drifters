"""Lazily loaded Hub tutorial and extraction portion of the raw probe."""

import gc


_TUTORIAL_COMPOSITION = ("goblin", "goblin", "goblin")
_TUTORIAL_REWARDS = (120, 9)
_FLOOR_ONE_NODE_IDS = (
    "floor_one_battle_01",
    "floor_one_battle_02",
    "floor_one_battle_03",
    "floor_one_battle_04",
    "floor_one_battle_05",
    "floor_one_midway_rest",
    "floor_one_battle_06",
    "floor_one_battle_07",
    "floor_one_battle_08",
    "floor_one_battle_09",
    "floor_one_pre_boss_rest",
    "floor_one_battle_10",
)
_FLOOR_ONE_ENCOUNTER_NODE_IDS = (
    "floor_one_battle_01",
    "floor_one_battle_02",
    "floor_one_battle_03",
    "floor_one_battle_04",
    "floor_one_battle_05",
    "floor_one_battle_06",
    "floor_one_battle_07",
    "floor_one_battle_08",
    "floor_one_battle_09",
    "floor_one_battle_10",
)
_FLOOR_ONE_EXPECTED_REWARDS = (1700, 104)
_FLOOR_ONE_EXPECTED_REWARD_PER_DRIFTER = 850


def _recruit_companion(state):
    if (
        state["route_battle_factory"].battle_compositions
        or state["route_enemy_factory"].enemies
        or state["route_battle_factory"].completed_count
        or "route_initial_view" in state
    ):
        raise AssertionError("surface route evidence was retained into the Hub probe")

    from app.game.party_state import DungeonPhase
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseCompanion, ChooseOverworldAction

    game = state["route_game"]
    session = state["route_session"]
    if session.current_view().screen is not OverworldScreen.HUB:
        raise AssertionError("tutorial recruitment did not begin at the Hub")
    selection = session.submit(
        ChooseOverworldAction(OverworldAction.RECRUIT_COMPANION)
    )
    if selection.screen is not OverworldScreen.COMPANION_SELECTION:
        raise AssertionError("Hub did not open companion selection")
    ready = session.submit(
        ChooseCompanion("azhvielle", "floor_one_d2_recruitment")
    )
    if ready.screen is not OverworldScreen.PARTY_READY:
        raise AssertionError("companion recruitment did not ready the party")
    if game.party_state.phase is not DungeonPhase.PARTY_READY:
        raise AssertionError("recruitment did not enter PARTY_READY")
    if game.party_state.shared_gold != 10:
        raise AssertionError("recruitment did not spend 65 of the Hub's 75 gold")
    if tuple(
        member.character.profile.drifter_id
        for member in game.party_state.companions
    ) != ("azhvielle",):
        raise AssertionError("the tutorial companion was not recruited")
    if not any(
        option.action.value == "ready" and option.enabled
        for option in ready.options
    ):
        raise AssertionError("the recruited party was not offered Ready")


def _assert_initial_roster(state):
    game = state["route_game"]
    roster_ids = tuple(
        member.character.profile.drifter_id
        for member in game.recruited_members
    )
    if roster_ids != ("branoc",):
        raise AssertionError("Drifter was recruited before its authored event")
    if game.party_state.active_drifter_ids != ("branoc",):
        raise AssertionError("a new game did not deploy only its starting Drifter")
    if "floor_one_d2_recruitment" in game.story_state.completed_events:
        raise AssertionError("the D2 recruitment event completed before the Hub")


def _select_and_roundtrip_active_pair(state):
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseActivePair, ChooseOverworldAction

    game = state["route_game"]
    recruited_ids = tuple(
        member.character.profile.drifter_id
        for member in game.recruited_members
    )
    if recruited_ids != ("branoc", "azhvielle"):
        raise AssertionError("Hub recruitment changed the M1 roster")

    # Simulate a later authored recruitment only in an isolated probe game.
    from app.player.player_state import PlayerState

    controlled_game = game.clone()
    controlled_member = PlayerState(
        state["catalog"].get_drifter_spec("zhaivra").create_character()
    )
    if not controlled_game.party_state.recruit_companion(
        controlled_game.player_state,
        controlled_member,
        cost=0,
    ):
        raise AssertionError("controlled third-member roster setup failed")
    pair_session = state["route_session"].__class__(
        controlled_game,
        battle_factory=state["route_battle_factory"].__class__(),
        enemy_factory=lambda archetype_id, tier=0: state["catalog"].create_enemy_state(
            archetype_id, tier=tier
        ),
    )

    selection = pair_session.submit(
        ChooseOverworldAction(OverworldAction.SELECT_PARTY)
    )
    if selection.screen is not OverworldScreen.PARTY_SELECTION:
        raise AssertionError("the Hub did not open active-party selection")
    offered_pairs = tuple(choice.drifter_ids for choice in selection.active_party_choices)
    if len(offered_pairs) != 6 or any(
        drifter_id not in ("branoc", "azhvielle", "zhaivra")
        for pair in offered_pairs
        for drifter_id in pair
    ):
        raise AssertionError("pair selection offered an unrecruited Drifter")

    selected = pair_session.submit(
        ChooseActivePair(("zhaivra", "azhvielle"))
    )
    if selected.screen is not OverworldScreen.HUB:
        raise AssertionError("selecting the reversed pair did not return to the Hub")
    if controlled_game.party_state.active_drifter_ids != ("zhaivra", "azhvielle"):
        raise AssertionError("active-party order was not persisted")
    active_members = controlled_game.active_party_members
    if active_members != (
        controlled_game.member_for_drifter_id("zhaivra"),
        controlled_game.member_for_drifter_id("azhvielle"),
    ):
        raise AssertionError("active IDs did not resolve canonical roster members")
    if game.player_state.character.profile.drifter_id != "branoc":
        raise AssertionError("active order changed the campaign identity")

    snapshot = controlled_game.snapshot()
    clone = controlled_game.clone()
    if clone.snapshot() != snapshot:
        raise AssertionError("roster snapshot round-trip changed persistent state")
    if clone.party_state.active_drifter_ids != ("zhaivra", "azhvielle"):
        raise AssertionError("snapshot round-trip changed active-party order")
    if clone.recruited_members[0] is controlled_game.recruited_members[0]:
        raise AssertionError("roster round-trip aliased members across games")
    if clone.active_party_members != (
        clone.member_for_drifter_id("zhaivra"),
        clone.member_for_drifter_id("azhvielle"),
    ):
        raise AssertionError("cloned active IDs did not resolve canonical members")
    if tuple(
        member.character.profile.drifter_id for member in clone.recruited_members
    ) != ("branoc", "azhvielle", "zhaivra"):
        raise AssertionError("snapshot round-trip changed the recruited roster")
    if tuple(
        member.character.profile.drifter_id for member in game.recruited_members
    ) != recruited_ids or game.party_state.active_drifter_ids != ("branoc", "azhvielle"):
        raise AssertionError("controlled pair selection mutated the live tutorial roster")


def _ready_party(state):
    from app.game.party_state import DungeonPhase
    from app.presentation.battle_models import BattleView
    from app.presentation.overworld_models import OverworldAction
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    session = state["route_session"]
    members = (game.player_state,) + game.party_state.companions
    if len(members) != 2:
        raise AssertionError("tutorial did not have a two-Drifter party")
    for member in members:
        if not member.is_alive():
            raise AssertionError("a Drifter was not alive at tutorial start")
        if member.health.current == member.health.maximum:
            member.health.take_damage(1)
        if member.mana_resource.current == member.mana_resource.maximum:
            member.mana_resource.spend(1)
        if member.health.current == member.health.maximum:
            raise AssertionError("tutorial did not begin with injured Drifters")
        if member.mana_resource.current == member.mana_resource.maximum:
            raise AssertionError("tutorial did not begin with spent Mana")

    state["hub_tutorial_xp_before"] = tuple(
        member.exp_state.current for member in members
    )
    battle_view = session.submit(ChooseOverworldAction(OverworldAction.READY))
    if not isinstance(battle_view, BattleView):
        raise AssertionError("Ready did not enter the tutorial Battle")
    if game.party_state.phase is not DungeonPhase.OUTING:
        raise AssertionError("Ready did not begin the tutorial outing")
    if len(battle_view.party_members) != 2:
        raise AssertionError("tutorial BattleView omitted a Drifter")
    battle_factory = state["route_battle_factory"]
    if battle_factory.battle_compositions[-1] != _TUTORIAL_COMPOSITION:
        raise AssertionError("tutorial encounter was not three Goblins")
    state["hub_tutorial_battle_view"] = battle_view


def _complete_tutorial_battle(state, complete_battle):
    from app.presentation.overworld_models import OverworldScreen

    battle_view = state.pop("hub_tutorial_battle_view")
    extraction = complete_battle(battle_view)
    if extraction.screen is not OverworldScreen.EXTRACTION:
        raise AssertionError("tutorial victory did not open Extraction")


def _assert_extraction_pending(state):
    from app.game.party_state import DungeonPhase
    from app.presentation.overworld_models import OverworldAction, OverworldScreen

    game = state["route_game"]
    session = state["route_session"]
    view = session.current_view()
    if view.screen is not OverworldScreen.EXTRACTION:
        raise AssertionError("tutorial rewards were not presented at Extraction")
    if game.party_state.phase is not DungeonPhase.EXTRACTION:
        raise AssertionError("party did not enter the Extraction phase")
    if (
        view.outing_rewards.experience,
        view.outing_rewards.gold,
    ) != _TUTORIAL_REWARDS:
        raise AssertionError("tutorial Extraction rewards changed")
    if tuple(
        (item.item_id, item.quantity) for item in view.outing_rewards.items
    ) != (("goblin_scrap", 3),):
        raise AssertionError("tutorial Goblin Scrap rewards changed")
    if game.party_state.shared_gold != 10:
        raise AssertionError("tutorial gold was banked before extraction")
    members = (game.player_state,) + game.party_state.companions
    if tuple(
        member.exp_state.current for member in members
    ) != state["hub_tutorial_xp_before"]:
        raise AssertionError("tutorial EXP was banked before extraction")
    enabled = tuple(
        option.action for option in view.options if option.enabled
    )
    if enabled != (OverworldAction.RETURN_TO_HUB,):
        raise AssertionError("Extraction did not offer only Return to Hub")


def _return_to_hub(state):
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseOverworldAction

    returned = state["route_session"].submit(
        ChooseOverworldAction(OverworldAction.RETURN_TO_HUB)
    )
    if returned.screen is not OverworldScreen.HUB:
        raise AssertionError("Extraction did not return the party to the Hub")


def _assert_final_state(state):
    from app.game.party_state import DungeonPhase
    from app.presentation.overworld_models import OverworldScreen

    game = state["route_game"]
    session = state["route_session"]
    party = game.party_state
    members = (game.player_state,) + party.companions
    if party.phase is not DungeonPhase.HUB or not party.tutorial_complete:
        raise AssertionError("tutorial extraction did not complete at the Hub")
    if len(members) != 2:
        raise AssertionError("tutorial extraction changed party membership")
    roster_ids = tuple(
        member.character.profile.drifter_id for member in game.recruited_members
    )
    if roster_ids != ("branoc", "azhvielle"):
        raise AssertionError("tutorial recruitment changed the permanent roster")
    if party.active_drifter_ids != ("branoc", "azhvielle"):
        raise AssertionError("tutorial extraction changed the deployed pair")
    if party.shared_gold != 19:
        raise AssertionError("tutorial gold was not secured exactly once")
    if party.shared_items != {
        "goblin_lord_core": 1,
        "goblin_scrap": 18,
    }:
        raise AssertionError("tutorial items were not secured exactly once")
    if (party.outing_rewards.experience, party.outing_rewards.gold) != (0, 0):
        raise AssertionError("tutorial rewards remained pending after extraction")
    if tuple(
        member.exp_state.current - previous
        for member, previous in zip(members, state["hub_tutorial_xp_before"])
    ) != (60, 60):
        raise AssertionError("tutorial EXP was not split evenly on extraction")
    for member in members:
        if member.health.current != member.health.maximum:
            raise AssertionError("extraction did not fully restore HP")
        if member.mana_resource.current != member.mana_resource.maximum:
            raise AssertionError("extraction did not fully restore Mana")
    if session.active_battle is not None:
        raise AssertionError("tutorial Battle remained active after extraction")
    battle_factory = state["route_battle_factory"]
    if battle_factory.completed_count != len(battle_factory.battle_compositions):
        raise AssertionError("tutorial Battle was not completed exactly once")
    if battle_factory.battle_compositions[-1] != _TUTORIAL_COMPOSITION:
        raise AssertionError("tutorial Battle composition evidence changed")
    if session.current_view().screen is not OverworldScreen.HUB:
        raise AssertionError("final tutorial view did not remain at the Hub")


def _total_experience(member):
    from app.player.progression import xp_required_for_next_level

    return sum(
        xp_required_for_next_level(level)
        for level in range(1, member.level_state.current)
    ) + member.exp_state.current


def _open_floor_one_warning(state):
    from app.game.party_state import DungeonPhase
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    session = state["route_session"]
    if session.current_view().screen is not OverworldScreen.HUB:
        raise AssertionError("Floor 1 did not begin from the Hub")
    if game.party_state.phase is not DungeonPhase.HUB:
        raise AssertionError("the tutorial party was not at the Hub")

    battle_factory = state["route_battle_factory"]
    battle_factory.battle_compositions[:] = []
    battle_factory.completed_count = 0
    state["route_enemy_factory"].enemies[:] = []
    gc.collect()

    route = state["catalog"].get_route_spec("floor_one")
    if tuple(node.node_id for node in route.nodes) != _FLOOR_ONE_NODE_IDS:
        raise AssertionError("Floor 1 route sequence changed")
    rewards = [
        state["catalog"].get_encounter_rewards(node.encounter_id)
        for node in route.nodes
        if node.encounter_id is not None
    ]
    total_rewards = (
        sum(reward[0] for reward in rewards),
        sum(reward[1] for reward in rewards),
    )
    if total_rewards != _FLOOR_ONE_EXPECTED_REWARDS:
        raise AssertionError("Floor 1 authored reward totals changed")

    party = game.party_state
    members = (game.player_state,) + party.companions
    state["floor_one_route"] = route
    state["floor_one_game_identity"] = game
    state["floor_one_party_identity"] = party
    state["floor_one_member_identities"] = members
    state["floor_one_world_identity"] = game.world_state
    state["floor_one_overworld_identity"] = game.overworld_state
    state["floor_one_battle_compositions"] = []
    state["floor_one_world_history"] = game.world_state.defeated_encounters
    state["floor_one_xp_before"] = tuple(
        _total_experience(member) for member in members
    )
    state["floor_one_gold_before"] = party.shared_gold
    state["floor_one_route_rewards"] = total_rewards

    warning = session.submit(
        ChooseOverworldAction(OverworldAction.START_FLOOR_ONE)
    )
    if warning.screen is not OverworldScreen.FLOOR_ONE_WARNING:
        raise AssertionError("Hub did not open the Floor 1 warning")
    if "Death means returning to the Hub" not in warning.adventure_text:
        raise AssertionError("Floor 1 warning omitted the death consequence")
    if tuple(option.action for option in warning.options) != (
        OverworldAction.SET_OUT,
        OverworldAction.BACK,
    ):
        raise AssertionError("Floor 1 warning offered an unexpected action")


def _set_out_floor_one(state):
    from app.game.party_state import DungeonPhase
    from app.presentation.battle_models import BattleView
    from app.presentation.overworld_models import OverworldAction
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    session = state["route_session"]
    battle_view = session.submit(
        ChooseOverworldAction(OverworldAction.SET_OUT)
    )
    if not isinstance(battle_view, BattleView):
        raise AssertionError("Set Out did not start the first Floor 1 battle")
    if session.game_state is not state["floor_one_game_identity"]:
        raise AssertionError("Set Out replaced the live GameState instance")
    if game.party_state is not state["floor_one_party_identity"]:
        raise AssertionError("Set Out replaced the live PartyState instance")
    live_members = (game.player_state,) + game.party_state.companions
    for member, original_member in zip(
        live_members,
        state["floor_one_member_identities"],
    ):
        if member is not original_member:
            raise AssertionError("Set Out replaced a live recruited Drifter")
    if game.world_state is not state["floor_one_world_identity"]:
        raise AssertionError("Set Out replaced the live WorldState instance")
    if game.overworld_state is not state["floor_one_overworld_identity"]:
        raise AssertionError("Set Out replaced the live OverworldState instance")
    if game.party_state.phase is not DungeonPhase.OUTING:
        raise AssertionError("Set Out did not begin a dangerous run")
    if game.party_state.outing_xp_multiplier_percent != 100:
        raise AssertionError("first Floor 1 run did not use full XP")
    if game.overworld_state.current_route_node_id != _FLOOR_ONE_NODE_IDS[0]:
        raise AssertionError("Floor 1 did not start at its first battle")
    state["floor_one_battle_view"] = battle_view


def _complete_floor_one_battle(state, complete_battle, battle_number):
    from app.presentation.battle_models import BattleView
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    session = state["route_session"]
    node_id = _FLOOR_ONE_ENCOUNTER_NODE_IDS[battle_number - 1]
    if battle_number > 1:
        view = session.current_view()
        if view.screen is not OverworldScreen.MAIN:
            raise AssertionError("Floor 1 encounter did not return to MAIN")
        if game.overworld_state.current_route_node_id != node_id:
            raise AssertionError("Floor 1 encounter cursor changed")
        if view.contextual_route_option.action is not OverworldAction.ENTER_ENCOUNTER:
            raise AssertionError("Floor 1 encounter did not offer Enter Encounter")
        battle_view = session.submit(
            ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
        )
    else:
        battle_view = state.pop("floor_one_battle_view")

    if not isinstance(battle_view, BattleView):
        raise AssertionError("Floor 1 route node did not start a Battle")
    node = state["catalog"].get_route_node_spec(node_id)
    encounter = state["catalog"].get_encounter_spec(node.encounter_id)
    composition = tuple(encounter.enemy_archetype_ids)
    if tuple(
        enemy.archetype_id for enemy in session.active_battle.enemies
    ) != composition:
        raise AssertionError("Floor 1 Battle composition changed")
    if len(battle_view.enemies) != len(composition):
        raise AssertionError("Floor 1 BattleView composition changed")
    if len(battle_view.party_members) != 2:
        raise AssertionError("Floor 1 Battle omitted a Drifter")

    state["floor_one_battle_compositions"].append(composition)
    if battle_number == 10:
        state["route_battle_factory"].capture_saved_game_state = True
    view = complete_battle(battle_view)
    state["route_battle_factory"].capture_saved_game_state = False
    if session.active_battle is not None:
        raise AssertionError("completed Floor 1 Battle remained active")
    if battle_number < 10:
        following = _FLOOR_ONE_NODE_IDS[
            _FLOOR_ONE_NODE_IDS.index(node_id) + 1
        ]
        if game.overworld_state.current_route_node_id != following:
            raise AssertionError("Floor 1 did not advance one authored node")
        expected_screen = (
            OverworldScreen.REST
            if following in ("floor_one_midway_rest", "floor_one_pre_boss_rest")
            else OverworldScreen.MAIN
        )
        if view.screen is not expected_screen:
            raise AssertionError("Floor 1 Battle returned an unexpected screen")
    elif view.screen is not OverworldScreen.HUB:
        raise AssertionError("Floor I boss victory did not return to the Hub")

    rewards = state["floor_one_route_rewards"]
    encounter_rewards = state["catalog"].get_encounter_rewards(node.encounter_id)
    party_rewards = game.party_state.outing_rewards
    if battle_number == 1:
        state["floor_one_pending_xp"] = 0
        state["floor_one_pending_gold"] = 0
    state["floor_one_pending_xp"] += encounter_rewards[0]
    state["floor_one_pending_gold"] += encounter_rewards[1]
    if battle_number < 10 and (
        party_rewards.experience != state["floor_one_pending_xp"]
        or party_rewards.gold != state["floor_one_pending_gold"]
    ):
        raise AssertionError("Floor 1 unsecured reward ledger changed")
    if battle_number == 10 and (
        state["floor_one_pending_xp"] != rewards[0]
        or state["floor_one_pending_gold"] != rewards[1]
    ):
        raise AssertionError("Floor 1 completed with unexpected reward totals")

    del state["route_enemy_factory"].enemies[:]
    gc.collect()


def _resolve_floor_one_midway_rest(state):
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    session = state["route_session"]
    view = session.current_view()
    if (
        view.screen is not OverworldScreen.REST
        or game.overworld_state.current_route_node_id != "floor_one_midway_rest"
    ):
        raise AssertionError("the first Floor 1 Rest is in the wrong location")
    for option in view.options:
        if option.action is OverworldAction.EXTRACT and not option.enabled:
            raise AssertionError("midway Rest disabled extraction")

    members = (game.player_state,) + game.party_state.companions
    for member in members:
        if member.health.current == member.health.maximum:
            member.health.take_damage(1)
        if member.mana_resource.current == member.mana_resource.maximum:
            member.mana_resource.spend(1)
    recovered = session.submit(ChooseOverworldAction(OverworldAction.REST))
    if recovered.screen is not OverworldScreen.REST:
        raise AssertionError("Recover did not leave the party at the Rest")
    if game.overworld_state.current_route_node_id != "floor_one_midway_rest":
        raise AssertionError("Recover advanced before the player chose")
    if "floor_one_midway_rest" in game.overworld_state.resolved_rest_node_ids:
        raise AssertionError("Recover resolved the Rest prematurely")
    if not any(
        option.action is OverworldAction.EXTRACT and option.enabled
        for option in recovered.options
    ):
        raise AssertionError("Extract was not available after Recover")
    for member in members:
        if member.health.current != member.health.maximum:
            raise AssertionError("midway Recover did not restore HP")
        if member.mana_resource.current != member.mana_resource.maximum:
            raise AssertionError("midway Recover did not restore Mana")
    state["route_battle_factory"].capture_saved_game_state = True
    session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    state["route_battle_factory"].capture_saved_game_state = False
    if session.current_view().screen is not OverworldScreen.MAIN:
        raise AssertionError("Continue Without Rest did not advance to battle six")
    _assert_rest_fallback(game, state)


def _resolve_floor_one_pre_boss_rest(state):
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    session = state["route_session"]
    view = session.current_view()
    if (
        view.screen is not OverworldScreen.REST
        or game.overworld_state.current_route_node_id != "floor_one_pre_boss_rest"
    ):
        raise AssertionError("the pre-boss Floor 1 Rest is in the wrong location")
    before = tuple(
        (member.health.current, member.mana_resource.current)
        for member in (game.player_state,) + game.party_state.companions
    )
    state["route_battle_factory"].capture_saved_game_state = True
    session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    state["route_battle_factory"].capture_saved_game_state = False
    if session.current_view().screen is not OverworldScreen.MAIN:
        raise AssertionError("Continue Without Rest did not advance to the boss")
    _assert_rest_fallback(game, state)
    after = tuple(
        (member.health.current, member.mana_resource.current)
        for member in (game.player_state,) + game.party_state.companions
    )
    if after != before:
        raise AssertionError("Continue Without Rest restored resources")


def _assert_rest_fallback(game, state):
    from app.game.party_state import DungeonPhase

    fallback = state["route_battle_factory"].saved_game_state
    if fallback is None or fallback is game:
        raise AssertionError("Rest exit did not save an independent fallback")
    if fallback.party_state.phase is not DungeonPhase.HUB:
        raise AssertionError("Rest fallback did not return to the Hub")
    if fallback.overworld_state.active_route_id != "surface":
        raise AssertionError("Rest fallback retained the Floor 1 route")
    if fallback.overworld_state.current_route_node_id != "surface_dungeon_entrance":
        raise AssertionError("Rest fallback returned to the wrong location")
    if (
        fallback.party_state.outing_rewards.experience
        or fallback.party_state.outing_rewards.gold
        or fallback.party_state.outing_rewards.items
    ):
        raise AssertionError("Rest fallback retained unsecured rewards")
    state["route_battle_factory"].saved_game_state = None


def _assert_floor_one_final_state(state):
    from app.game.party_state import DungeonPhase
    from app.presentation.overworld_models import OverworldScreen
    from app.player.scaling import secured_xp_bonus_bps_from_intuition

    game = state["route_game"]
    session = state["route_session"]
    party = game.party_state
    members = (game.player_state,) + party.companions
    if party.phase is not DungeonPhase.HUB or not party.floor_one_cleared:
        raise AssertionError("Floor I boss victory did not clear the floor")
    if party.floor_one_runs_started_after_clear != 0:
        raise AssertionError("the first Floor 1 clear counted as a replay")
    if party.outing_xp_multiplier_percent != 100:
        raise AssertionError("first clear changed the Floor 1 XP rate")
    if party.shared_gold != state["floor_one_gold_before"] + _FLOOR_ONE_EXPECTED_REWARDS[1]:
        raise AssertionError("Floor 1 gold was not fully secured")
    if state["route_battle_factory"].saved_game_state.snapshot() != game.snapshot():
        raise AssertionError("boss clear did not save the Hub outcome")
    if (
        party.outing_rewards.experience,
        party.outing_rewards.gold,
        party.outing_rewards.items,
    ) != (0, 0, {}):
        raise AssertionError("Floor 1 rewards remained unsecured after the boss")
    if game.world_state.defeated_encounters != state["floor_one_world_history"]:
        raise AssertionError("Floor 1 encounters changed Surface defeat history")
    if game.overworld_state.active_route_id != "surface":
        raise AssertionError("Floor 1 clear did not return to the Surface route")
    if game.overworld_state.current_route_node_id != "surface_dungeon_entrance":
        raise AssertionError("Floor 1 clear returned to the wrong location")
    if not game.overworld_state.route_complete or not game.overworld_state.dungeon_entrance_reached:
        raise AssertionError("Floor 1 clear changed Surface completion")
    xp_after = tuple(_total_experience(member) for member in members)
    expected_xp_awards = tuple(
        _FLOOR_ONE_EXPECTED_REWARD_PER_DRIFTER
        + _FLOOR_ONE_EXPECTED_REWARD_PER_DRIFTER
        * secured_xp_bonus_bps_from_intuition(
            member.effective_stat("intuition")
        )
        // 10000
        for member in members
    )
    if tuple(
        after - before
        for after, before in zip(xp_after, state["floor_one_xp_before"])
    ) != expected_xp_awards:
        raise AssertionError("Floor 1 personal secured-XP awards changed")
    if tuple(state["floor_one_battle_compositions"]) != tuple(
        tuple(
            state["catalog"].get_encounter_spec(node.encounter_id).enemy_archetype_ids
        )
        for node in state["floor_one_route"].nodes
        if node.encounter_id is not None
    ):
        raise AssertionError("Floor 1 composition sequence changed")
    if state["route_battle_factory"].completed_count != 10:
        raise AssertionError("not all ten Floor 1 battles completed")
    if session.active_battle is not None:
        raise AssertionError("Floor 1 left an active Battle after the boss")
    if session.current_view().screen is not OverworldScreen.HUB:
        raise AssertionError("Floor 1 final view did not remain at the Hub")
    for member in members:
        if member.health.current != member.health.maximum:
            raise AssertionError("Floor 1 boss clear did not restore HP")
        if member.mana_resource.current != member.mana_resource.maximum:
            raise AssertionError("Floor 1 boss clear did not restore Mana")
    state["route_battle_factory"].saved_game_state = None


def _dismantle_weapon_materials(state):
    from app.game.weapon_progression import WeaponProgressionService

    game = state["route_game"]
    if game.party_state.phase.value != "hub":
        raise AssertionError("weapon progression did not begin at the Hub")
    if game.party_state.shared_items.get("goblin_scrap", 0) < 2:
        raise AssertionError("Floor 1 did not secure enough Goblin Scrap")

    class ProbeRng:
        def randint(self, start, end):
            return end

        def choice(self, values):
            return values[0]

    service = WeaponProgressionService(game, rng=ProbeRng())
    result = service.dismantle(
        target_drifter_id="branoc",
        item_id="goblin_scrap",
        quantity=2,
    )
    if not result.success or result.materials != {"grade_i_metal": 2}:
        raise AssertionError("Goblin Scrap did not yield Grade-I Metal")
    state["weapon_progression_service"] = service


def _craft_weapon_component(state):
    party = state["route_game"].party_state
    metal_before = party.shared_items.get("grade_i_metal", 0)
    result = state["weapon_progression_service"].craft_component(
        target_drifter_id="branoc",
        component_id="sunder_spire_blade_reinforced",
    )
    if (
        not result.success
        or result.slot_id != "blade_guard"
        or result.material_id != "grade_i_metal"
        or metal_before - party.shared_items.get("grade_i_metal", 0) != 1
    ):
        raise AssertionError("the Grade-I weapon component could not be crafted")
    if state["route_game"].player_state.signature_weapon_state.components[
        "blade_guard"
    ] != "sunder_spire_blade_reinforced":
        raise AssertionError("component crafting did not install the crafted part")
    if state["route_game"].party_state.shared_items.get(
        "sunder_spire_blade_reinforced", 0
    ):
        raise AssertionError("crafted component was added to shared inventory")


def _improve_weapon_slot(state):
    result = state["weapon_progression_service"].improve_slot(
        target_drifter_id="branoc",
        slot_id="blade_guard",
    )
    if not result.success or result.slot_progress != 5:
        raise AssertionError("Grade-I weapon improvement did not resolve")
    if result.material_id != "grade_i_metal":
        raise AssertionError("weapon improvement used the wrong material family")


def _roundtrip_weapon_progression(state):
    game = state["route_game"]
    snapshot = game.snapshot()
    restored = game.clone()
    if restored.snapshot() != snapshot:
        raise AssertionError("weapon progression save round-trip changed its payload")
    state["weapon_progression_saved_snapshot"] = snapshot
    state["weapon_progression_restored_game"] = restored


def _assert_weapon_progression_final_state(state):
    game = state["route_game"]
    restored = state["weapon_progression_restored_game"]
    original_weapon = game.player_state.signature_weapon_state
    restored_weapon = restored.player_state.signature_weapon_state
    if original_weapon.components != restored_weapon.components:
        raise AssertionError("installed weapon component did not persist")
    if original_weapon.slot_progress != restored_weapon.slot_progress:
        raise AssertionError("weapon slot progress did not persist")
    if original_weapon.tier_v_success != restored_weapon.tier_v_success:
        raise AssertionError("Tier V state changed during save round-trip")
    if game.party_state.crafting_experience != restored.party_state.crafting_experience:
        raise AssertionError("shared Crafting progression did not persist")
    if game.party_state.shared_items != restored.party_state.shared_items:
        raise AssertionError("shared material inventory did not persist")
    if len(restored.party_state.companions) != 1:
        raise AssertionError("save round-trip lost the recruited Drifter")
    if (
        restored.party_state.companions[0].signature_weapon_state.weapon_id
        != game.party_state.companions[0].signature_weapon_state.weapon_id
    ):
        raise AssertionError("companion weapon state changed during save round-trip")
    state.pop("weapon_progression_saved_snapshot", None)
    state.pop("weapon_progression_restored_game", None)


def _prepare_m2_supplies(state):
    from app.game.hub_economy import HubEconomyService
    from app.game.weapon_progression import WeaponProgressionService
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import (
        ChooseAlchemyRecipe,
        ChooseHubSupplyAction,
        ChooseOverworldAction,
        HubSupplyOperation,
    )

    session = state["route_session"]
    game = session.game_state
    party = game.party_state
    session.submit(ChooseOverworldAction(OverworldAction.VENDORS))
    view = session.submit(ChooseOverworldAction(OverworldAction.ALCHEMIST))
    if view.screen is not OverworldScreen.ALCHEMIST:
        raise AssertionError("Hub did not open the Alchemist")
    for item_id, quantity in (
        ("medicinal_herb", 2),
        ("clean_water", 2),
        ("charcoal_dust", 2),
        ("sulfur", 2),
    ):
        view = session.current_view()
        result = session.submit(
            ChooseHubSupplyAction(
                HubSupplyOperation.BUY,
                item_id,
                expected_transaction_sequence=view.hub_transaction_sequence,
                quantity=quantity,
            )
        )
        if result.screen is not OverworldScreen.ALCHEMIST:
            raise AssertionError("Hub supplies could not be purchased")
    game = session.game_state
    party = game.party_state

    class FiberRng:
        def randint(self, start, end):
            return end

        def choice(self, values):
            for value in values:
                if value == "grade_i_fiber":
                    return value
            return values[0]

    salvage = WeaponProgressionService(game, rng=FiberRng())
    result = salvage.dismantle(
        target_drifter_id="branoc",
        item_id="goblin_scrap",
        quantity=5,
    )
    if not result.success or result.materials.get("grade_i_fiber") != 5:
        raise AssertionError("Floor I salvage did not supply Alchemy fiber")
    core = salvage.dismantle(
        target_drifter_id="branoc",
        item_id="goblin_lord_core",
        quantity=1,
    )
    if not core.success or core.materials != {"grade_i_cores": 1}:
        raise AssertionError("the Goblin Lord Core did not yield a Grade-I core")

    crafting_experience = party.crafting_experience
    for recipe_id in (
        "healing_potion",
        "healing_potion",
        "smoke_bomb",
        "smoke_bomb",
    ):
        view = session.current_view()
        result = session.submit(
            ChooseAlchemyRecipe(
                recipe_id,
                expected_transaction_sequence=view.hub_transaction_sequence,
            )
        )
        if result.screen is not OverworldScreen.ALCHEMIST:
            raise AssertionError("an approved M2 Alchemy recipe was rejected")
    game = session.game_state
    party = game.party_state
    if party.crafting_experience != crafting_experience:
        raise AssertionError("Alchemy awarded weapon Crafting experience")
    if party.hub_economy_state.alchemy_experience != 50:
        raise AssertionError("Alchemy progression did not award recipe XP")
    # Return behavior is qualified with a controlled item; rare acquisition is separate.
    party.add_shared_items({"return_talisman": 1})
    economy = HubEconomyService(game)
    for item_id, quantity in (
        ("healing_potion", 2),
        ("smoke_bomb", 2),
        ("return_talisman", 1),
    ):
        result = economy.load(item_id=item_id, quantity=quantity)
        if not result.success:
            raise AssertionError("a prepared supply could not be loaded")
    if party.carried_item_units != 5 or party.carried_items != {
        "healing_potion": 2,
        "smoke_bomb": 2,
        "return_talisman": 1,
    }:
        raise AssertionError("prepared supplies did not occupy five pack units")
    if party.shared_items.get("healing_potion", 0):
        raise AssertionError("loaded potions remained in Hub storage")

    snapshot = game.snapshot()
    restored = game.clone()
    if restored.snapshot() != snapshot:
        raise AssertionError("prepared supplies changed during save round-trip")
    state["m2_expected_shared_gold"] = party.shared_gold
    if party.shared_gold != 99:
        raise AssertionError("approved Slice A M2 supply prices changed")
    state["route_game"] = game
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    hub_view = session.submit(ChooseOverworldAction(OverworldAction.BACK))
    if hub_view.screen is not OverworldScreen.HUB:
        raise AssertionError("Alchemist preparation did not return to the Hub")


def _m2_healing_potion(state):
    from app.presentation.battle_models import ActionIntent, BattleEventType
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.battle_ui import ChooseAction, ChooseHealingTarget
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    party = game.party_state
    session = state["route_session"]
    target = game.member_for_drifter_id("azhvielle")
    target.health.take_damage(31)
    before_healing = target.health.current
    expected_healing = min(
        target.health.maximum - before_healing,
        target.health.maximum * 40 // 100,
    )

    warning = session.submit(
        ChooseOverworldAction(OverworldAction.START_FLOOR_ONE)
    )
    if warning.screen is not OverworldScreen.FLOOR_ONE_WARNING:
        raise AssertionError("M2 replay did not open its Floor I warning")
    first_view = session.submit(ChooseOverworldAction(OverworldAction.SET_OUT))
    if session.active_battle is None:
        raise AssertionError("M2 replay did not start its first encounter")
    if not any(
        option.intent is ActionIntent.HEALING_POTION and option.enabled
        for option in first_view.action_options
    ):
        raise AssertionError("the carried potion was not offered in combat")
    healing_targets = session.submit(
        ChooseAction(ActionIntent.HEALING_POTION)
    )
    if not any(
        option.target_id == "drifter_azhvielle"
        for option in healing_targets.healing_target_options
    ):
        raise AssertionError("combat potion did not offer the injured Drifter")
    battle_view = session.submit(ChooseHealingTarget("drifter_azhvielle"))
    if not any(
        entry.event_type is BattleEventType.HEALING
        and entry.target_name == target.display_name
        and entry.amount == expected_healing
        for entry in battle_view.log_entries
    ):
        raise AssertionError("combat potion did not report the capped healing")
    if party.carried_items.get("healing_potion", 0) != 1:
        raise AssertionError("combat potion did not consume exactly one unit")


def _m2_smoke_retry(state, complete_battle):
    from app.presentation.battle_models import ActionIntent, BattleEventType
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.battle_ui import ChooseAction
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    party = game.party_state
    session = state["route_session"]
    if session.active_battle is None:
        raise AssertionError("the prepared potion encounter was lost")
    route_node_id = game.overworld_state.current_route_node_id
    rewards_before_escape = party.outing_rewards.snapshot()
    resources_before_escape = tuple(
        (
            member.health.current,
            member.mana_resource.current,
            member.super_resource.current,
        )
        for member in game.active_party_members
    )
    first_enemies = tuple(session.active_battle.enemies)
    escape_view = session.submit(ChooseAction(ActionIntent.ESCAPE))
    main_view = session.current_view()
    if main_view.screen is not OverworldScreen.MAIN:
        raise AssertionError("Smoke Bomb did not exit only the encounter")
    if game.overworld_state.current_route_node_id != route_node_id:
        raise AssertionError("Smoke Bomb advanced the uncleared encounter")
    if party.outing_rewards.snapshot() != rewards_before_escape:
        raise AssertionError("Smoke Bomb granted or removed encounter rewards")
    if tuple(
        (
            member.health.current,
            member.mana_resource.current,
            member.super_resource.current,
        )
        for member in game.active_party_members
    ) != resources_before_escape:
        raise AssertionError("Smoke Bomb changed party HP, Mana, or Super")
    if party.carried_items.get("smoke_bomb", 0) != 1:
        raise AssertionError("Smoke Bomb did not consume exactly one unit")
    if not any(
        entry.event_type is BattleEventType.ESCAPE
        for entry in escape_view.log_entries
    ):
        raise AssertionError("Smoke Bomb escape evidence was not recorded")

    retry_view = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    retry_enemies = tuple(session.active_battle.enemies)
    if not retry_enemies or any(
        enemy is previous
        for enemy in retry_enemies
        for previous in first_enemies
    ):
        raise AssertionError("re-entering after Smoke reused enemy instances")
    complete_battle(retry_view)
    if game.overworld_state.current_route_node_id == route_node_id:
        raise AssertionError("winning the retry did not advance the route")
    del state["route_enemy_factory"].enemies[:]
    del first_enemies
    del retry_enemies
    gc.collect()

    next_node_id = game.overworld_state.current_route_node_id
    pending_rewards = party.outing_rewards.snapshot()
    next_view = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    if session.active_battle is None:
        raise AssertionError("the next encounter after the retry was unavailable")
    resources_before_second_escape = tuple(
        (
            member.health.current,
            member.mana_resource.current,
            member.super_resource.current,
        )
        for member in game.active_party_members
    )
    session.submit(ChooseAction(ActionIntent.ESCAPE))
    if session.current_view().screen is not OverworldScreen.MAIN:
        raise AssertionError("second Smoke Bomb did not return to the route")
    if game.overworld_state.current_route_node_id != next_node_id:
        raise AssertionError("second Smoke Bomb changed the route cursor")
    if party.outing_rewards.snapshot() != pending_rewards:
        raise AssertionError("second Smoke Bomb changed earned rewards")
    if tuple(
        (
            member.health.current,
            member.mana_resource.current,
            member.super_resource.current,
        )
        for member in game.active_party_members
    ) != resources_before_second_escape:
        raise AssertionError("second Smoke Bomb changed party resources")
    if party.carried_items.get("smoke_bomb", 0):
        raise AssertionError("second Smoke Bomb did not consume the last unit")
    del state["route_enemy_factory"].enemies[:]
    del next_view
    gc.collect()


def _m2_return_talisman(state):
    from app.game.party_state import DungeonPhase
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseOverworldAction

    game = state["route_game"]
    party = game.party_state
    session = state["route_session"]
    if session.current_view().screen is not OverworldScreen.MAIN:
        raise AssertionError("Return Talisman was not used outside combat")
    party_members = game.active_party_members
    before_xp = tuple(member.exp_state.current for member in party_members)
    adjusted_total = (
        party.outing_rewards.experience
        * party.outing_xp_multiplier_percent
        // (100 * len(party_members))
        * len(party_members)
    )
    expected_xp_each = adjusted_total // len(party_members)
    gold_before = party.shared_gold
    items_before = dict(party.shared_items)
    state["route_battle_factory"].capture_saved_game_state = True
    talisman = session.submit(
        ChooseOverworldAction(OverworldAction.RETURN_WITH_TALISMAN)
    )
    state["route_battle_factory"].capture_saved_game_state = False
    if talisman.screen is not OverworldScreen.HUB:
        raise AssertionError("Return Talisman did not return to the Hub")
    if tuple(
        member.exp_state.current - before
        for member, before in zip(party_members, before_xp)
    ) != (expected_xp_each,) * len(party_members):
        raise AssertionError("Return Talisman did not bank adjusted XP evenly")
    if party.shared_gold != gold_before:
        raise AssertionError("Return Talisman banked unsecured run gold")
    expected_items = dict(items_before)
    expected_items["healing_potion"] = expected_items.get("healing_potion", 0) + 1
    if party.shared_items != expected_items:
        raise AssertionError("Return Talisman banked loot or lost unused supplies")
    if party.carried_items or party.outing_rewards.snapshot() != {
        "experience": 0,
        "gold": 0,
        "items": {},
    }:
        raise AssertionError("Return Talisman retained carried items or run rewards")
    if party.phase is not DungeonPhase.HUB:
        raise AssertionError("Return Talisman did not finish the run at Hub")
    if game.overworld_state.current_route_node_id != "surface_dungeon_entrance":
        raise AssertionError("Return Talisman returned to the wrong route location")
    for member in game.recruited_members:
        if (
            member.health.current != member.health.maximum
            or member.mana_resource.current != member.mana_resource.maximum
        ):
            raise AssertionError("Talisman return did not restore recruited Drifters")
    saved = state["route_battle_factory"].saved_game_state
    if saved is None or saved is game:
        raise AssertionError("Talisman return did not durably save a fallback")
    if (
        saved.party_state.phase is not DungeonPhase.HUB
        or saved.party_state.carried_items
        or saved.party_state.shared_items != expected_items
        or saved.party_state.shared_gold != gold_before
    ):
        raise AssertionError("saved Talisman outcome differs from the accepted result")

    state["route_battle_factory"].saved_game_state = None


def _m3_purchase_advancement(state):
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import (
        ChooseAdvancementEquip,
        ChooseAdvancementPurchase,
        ChooseCharacterTarget,
        ChooseOverworldAction,
    )

    game = state["route_game"]
    session = state["route_session"]
    azhvielle = game.member_for_drifter_id("azhvielle")
    if session.current_view().screen is not OverworldScreen.HUB:
        raise AssertionError("M3 advancement probe did not begin at the Hub")
    if azhvielle.growth_points < 5:
        raise AssertionError("secured Floor I rewards did not fund the M3 probe")

    view = session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
    if view.screen is not OverworldScreen.CHARACTER:
        raise AssertionError("Hub did not open the Character screen")
    view = session.submit(ChooseOverworldAction(OverworldAction.SKILLS))
    if view.screen is not OverworldScreen.SKILLS:
        raise AssertionError("Hub did not open the Skills screen")
    view = session.submit(ChooseCharacterTarget("azhvielle"))
    if view.skills is None or view.skills.selected_target_id != "azhvielle":
        raise AssertionError("Skills screen did not target Azhvielle")

    starting_gp = azhvielle.growth_points
    for skill_id in ("azhvielle_p01", "azhvielle_a01"):
        view = session.submit(ChooseAdvancementPurchase("azhvielle", skill_id))
        if skill_id not in azhvielle.purchased_passive_skill_ids + azhvielle.purchased_active_skill_ids:
            raise AssertionError("authored M3 skill purchase was not recorded")
    view = session.submit(ChooseAdvancementEquip("azhvielle", "azhvielle_a01", 3))
    if not view.skills or view.skills.loadout[3].move.move_id != "azhvielle_a01":
        raise AssertionError("purchased M3 move was not equipped")
    if azhvielle.growth_points != starting_gp - 5:
        raise AssertionError("M3 skill purchases spent an unexpected GP amount")
    if not any(move.move_id == "azhvielle_a01" for move in view.skills.available_moves):
        raise AssertionError("purchased M3 move was absent from the available pool")
    state["m3_progression_snapshot"] = game.snapshot()
    state["m3_progression_gp"] = azhvielle.growth_points


def _m3_roundtrip_advancement(state):
    game = state["route_game"]
    snapshot = state["m3_progression_snapshot"]
    restored = game.clone()
    if restored.snapshot() != snapshot:
        raise AssertionError("M3 skill purchases or loadout changed on round-trip")
    member = restored.member_for_drifter_id("azhvielle")
    if (
        "azhvielle_p01" not in member.purchased_passive_skill_ids
        or "azhvielle_a01" not in member.purchased_active_skill_ids
        or member.equipped_normal_move_ids[3] != "azhvielle_a01"
    ):
        raise AssertionError("M3 advancement fields did not survive round-trip")
    state["m3_roundtrip_game"] = restored


def _m3_use_advancement_move(state):
    from app.combat.battle import Battle
    from app.ui.battle_ui import ChooseAction, ChooseMove, ChooseTarget

    class FirstRollRng:
        def randint(self, start, end):
            return start

        def choice(self, values):
            return values[0]

    combat_game = state["m3_roundtrip_game"].clone()
    azhvielle = combat_game.member_for_drifter_id("azhvielle")
    enemies = tuple(
        state["catalog"].create_enemy_state("goblin") for _ in range(3)
    )
    enemy = enemies[0]
    enemy_hp_before = enemy.health.current
    battle = Battle(
        azhvielle,
        enemies,
        rng=FirstRollRng(),
        encounter_label="M3 Advancement Probe",
    )
    view = battle.initialize()
    view = battle.submit(ChooseAction("attack"))
    move = None
    for option in view.move_options:
        if option.name == "Witchlight Bolt" and option.enabled:
            move = option
            break
    if move is None:
        raise AssertionError("Witchlight Bolt was not offered in the real Battle")
    view = battle.submit(ChooseMove(move.selection_key))
    if not view.target_options:
        raise AssertionError("Witchlight Bolt did not offer a legal target")
    view = battle.submit(ChooseTarget(view.target_options[0].target_id))
    if enemy.health.current >= enemy_hp_before:
        raise AssertionError("Witchlight Bolt did not damage the Goblin")
    state["m3_move_damage"] = enemy_hp_before - enemy.health.current


def _m3_assert_advancement_final_state(state):
    from app.presentation.overworld_models import OverworldScreen
    from app.ui.overworld_ui import ChooseOverworldAction
    from app.presentation.overworld_models import OverworldAction

    game = state["route_game"]
    restored = state["m3_roundtrip_game"]
    if game.snapshot() != state["m3_progression_snapshot"]:
        raise AssertionError("probe combat mutated the saved M3 progression state")
    if restored.snapshot() != state["m3_progression_snapshot"]:
        raise AssertionError("M3 round-trip state changed after combat proof")
    if state.get("m3_move_damage", 0) <= 0:
        raise AssertionError("M3 probe did not record positive move damage")
    session = state["route_session"]
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    if session.current_view().screen is not OverworldScreen.HUB:
        raise AssertionError("M3 probe did not restore the Hub route view")


def run(state, complete_battle, run_stage):
    run_stage("M1_INITIAL_ROSTER", lambda: _assert_initial_roster(state))
    run_stage("HUB_RECRUITMENT", lambda: _recruit_companion(state))
    run_stage("HUB_READY", lambda: _ready_party(state))
    run_stage(
        "HUB_TUTORIAL_BATTLE",
        lambda: _complete_tutorial_battle(state, complete_battle),
    )
    run_stage("HUB_EXTRACTION", lambda: _assert_extraction_pending(state))
    run_stage("HUB_RETURN", lambda: _return_to_hub(state))
    run_stage("HUB_FINAL_STATE", lambda: _assert_final_state(state))
    run_stage(
        "M1_ACTIVE_PAIR_ROUNDTRIP",
        lambda: _select_and_roundtrip_active_pair(state),
    )
    run_stage("FLOOR_ONE_WARNING", lambda: _open_floor_one_warning(state))
    run_stage("FLOOR_ONE_SET_OUT", lambda: _set_out_floor_one(state))
    run_stage(
        "FLOOR_ONE_BATTLE_01",
        lambda: _complete_floor_one_battle(state, complete_battle, 1),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_02",
        lambda: _complete_floor_one_battle(state, complete_battle, 2),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_03",
        lambda: _complete_floor_one_battle(state, complete_battle, 3),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_04",
        lambda: _complete_floor_one_battle(state, complete_battle, 4),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_05",
        lambda: _complete_floor_one_battle(state, complete_battle, 5),
    )
    run_stage(
        "FLOOR_ONE_MIDWAY_REST",
        lambda: _resolve_floor_one_midway_rest(state),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_06",
        lambda: _complete_floor_one_battle(state, complete_battle, 6),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_07",
        lambda: _complete_floor_one_battle(state, complete_battle, 7),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_08",
        lambda: _complete_floor_one_battle(state, complete_battle, 8),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_09",
        lambda: _complete_floor_one_battle(state, complete_battle, 9),
    )
    run_stage(
        "FLOOR_ONE_PRE_BOSS_REST",
        lambda: _resolve_floor_one_pre_boss_rest(state),
    )
    run_stage(
        "FLOOR_ONE_BATTLE_10",
        lambda: _complete_floor_one_battle(state, complete_battle, 10),
    )
    run_stage(
        "FLOOR_ONE_FINAL_STATE",
        lambda: _assert_floor_one_final_state(state),
    )
    run_stage(
        "WEAPON_PROGRESSION_DISMANTLE",
        lambda: _dismantle_weapon_materials(state),
    )
    run_stage(
        "WEAPON_PROGRESSION_CRAFT",
        lambda: _craft_weapon_component(state),
    )
    run_stage(
        "WEAPON_PROGRESSION_IMPROVE",
        lambda: _improve_weapon_slot(state),
    )
    run_stage(
        "WEAPON_PROGRESSION_SAVE_ROUNDTRIP",
        lambda: _roundtrip_weapon_progression(state),
    )
    run_stage(
        "WEAPON_PROGRESSION_FINAL_STATE",
        lambda: _assert_weapon_progression_final_state(state),
    )
    run_stage("M2_PREP_ALCHEMY", lambda: _prepare_m2_supplies(state))
    run_stage(
        "M2_HEALING_POTION",
        lambda: _m2_healing_potion(state),
    )
    run_stage(
        "M2_SMOKE_RETRY",
        lambda: _m2_smoke_retry(state, complete_battle),
    )
    run_stage("M2_TALISMAN_RETURN", lambda: _m2_return_talisman(state))
    run_stage("M3_ADVANCEMENT_PURCHASE", lambda: _m3_purchase_advancement(state))
    run_stage("M3_ADVANCEMENT_ROUNDTRIP", lambda: _m3_roundtrip_advancement(state))
    run_stage("M3_ADVANCEMENT_MOVE_EFFECT", lambda: _m3_use_advancement_move(state))
    run_stage("M3_ADVANCEMENT_FINAL_STATE", lambda: _m3_assert_advancement_final_state(state))
    catalog = state["catalog"]
    route_game = state["route_game"]
    route_session = state["route_session"]
    route_battle_factory = state["route_battle_factory"]
    route_enemy_factory = state["route_enemy_factory"]
    expected_shared_gold = state["m2_expected_shared_gold"]
    state.clear()
    state["catalog"] = catalog
    state["route_game"] = route_game
    state["route_session"] = route_session
    state["route_battle_factory"] = route_battle_factory
    state["route_enemy_factory"] = route_enemy_factory
    state["m2_expected_shared_gold"] = expected_shared_gold
