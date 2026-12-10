import pytest
from uuid import UUID

from app.combat.battle import Battle
from app.content.catalog import (
    create_enemy_state,
    get_drifter_spec,
    get_encounter_rewards,
    get_encounter_item_rewards,
    get_encounter_item_drop_tables,
    get_route_node_spec,
    get_route_spec,
)
from app.game.overworld_session import OverworldSession, OverworldSessionResult
from app.game.overworld_state import ContextualRoutePhase
from app.game.outing_rewards import secured_xp_awards
from app.persistence.ports import SaveLoadResult
from app.persistence.save_port_contract import SaveLoadStatus
from app.persistence.coordinator import SaveCoordinator
from app.persistence.local_store import LocalProfileStore
from app.persistence.save_document import build_save_document, reconstruct_game_state
from app.game.party_state import DungeonPhase, PartyState
from app.player.scaling import secured_xp_bonus_bps_from_intuition
from app.player.player_state import PlayerState
from app.presentation.battle_models import ActionIntent, BattleView
from app.presentation.overworld_models import (
    MapNodeState,
    OverworldAction,
    OverworldScreen,
)
from app.presentation.overworld_presenter import OverworldPresenter
from app.ui.battle_ui import ChooseAction, ChooseHealingTarget, GoBack
from app.ui.overworld_ui import (
    ChooseActivePair,
    ChooseCharacterTarget,
    ChooseCompanion,
    ChooseDiscoverySearcher,
    ChooseDiscoveryTarget,
    ChooseFloorTwoBossHelper,
    ChooseOverworldAction,
    ChooseOverworldItem,
)
from tests.game_test_support import (
    completed_hub_game as game_at_completed_hub,
    three_member_hub_game,
)
from tests.persistence_test_support import make_test_save_port


def completed_tutorial_party():
    lead = PlayerState(get_drifter_spec("branoc").create_character(), gold=75)
    companion = PlayerState(get_drifter_spec("azhvielle").create_character())
    party = PartyState()
    assert party.arrive_at_hub(lead)
    assert party.recruit_companion(lead, companion)
    assert party.begin_outing()
    assert party.begin_extraction(experience=0, gold=0)
    assert party.complete_extraction((lead, companion))
    return party, (lead, companion)


def clear_floor_one(party, party_members):
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(party_members)


def set_intuition(member, value):
    member.stats.permanent_stats.set_stat("intuition", value)


def progression_for(members):
    return tuple(
        (member.level_state.current, member.exp_state.current)
        for member in members
    )


def progression_after(members, awards):
    expected = tuple(member.clone() for member in members)
    for member, award in zip(expected, awards):
        member.gain_experience(award)
    return progression_for(expected)


class StableRng:
    def randint(self, _minimum, _maximum):
        return 1

    def choice(self, values):
        return values[0]


class RecordingSavePort:
    def __init__(self):
        self.saved_states = []
        self.save_attempts = []
        self.fail_next_save = False
        self.fail_on_attempts = set()

    def inspect(self):
        return SaveLoadResult(SaveLoadStatus.MISSING)

    def load(self):
        return SaveLoadResult(SaveLoadStatus.MISSING)

    def save(self, game_state):
        self.save_attempts.append(game_state)
        if self.fail_next_save or len(self.save_attempts) in self.fail_on_attempts:
            self.fail_next_save = False
            return SaveLoadResult(
                SaveLoadStatus.INVALID,
                error="The game could not be saved.",
            )
        self.saved_states.append(game_state)
        return SaveLoadResult(SaveLoadStatus.SAVED)


class FailNextSavePort:
    def __init__(self, save_port):
        self._save_port = save_port
        self.fail_next_save = False
        self.save_calls = 0

    def inspect(self):
        return self._save_port.inspect()

    def load(self):
        return self._save_port.load()

    def save(self, game_state):
        self.save_calls += 1
        if self.fail_next_save:
            self.fail_next_save = False
            return SaveLoadResult(
                SaveLoadStatus.INVALID,
                error="The game could not be saved.",
            )
        return self._save_port.save(game_state)


def make_session(game, save_port=None, *, run_event_rng=None):
    if save_port is None:
        save_port = RecordingSavePort()
    return OverworldSession(
        game,
        battle_factory=lambda player, enemies, **kwargs: Battle(
            player,
            enemies,
            rng=StableRng(),
            **kwargs,
        ),
        enemy_factory=create_enemy_state,
        save_port=save_port,
        run_event_rng=run_event_rng,
    )


def set_out(session):
    view = session.current_view()
    assert view.screen is OverworldScreen.HUB
    warning = session.submit(
        ChooseOverworldAction(OverworldAction.START_FLOOR_ONE)
    )
    assert warning.screen is OverworldScreen.FLOOR_ONE_WARNING
    return session.submit(ChooseOverworldAction(OverworldAction.SET_OUT))


def test_direct_extraction_cannot_settle_while_a_battle_is_active():
    game = game_at_completed_hub()
    save_port = RecordingSavePort()
    session = make_session(game, save_port)
    set_out(session)
    active_battle = session.active_battle
    before = game.snapshot()
    save_attempts = len(save_port.save_attempts)

    settled = session.settle_extraction()

    assert settled is False
    assert session._notice == "An encounter is already active."
    assert session.active_battle is active_battle
    assert game.snapshot() == before
    assert len(save_port.save_attempts) == save_attempts


def win_current_battle(session):
    for enemy in session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    session.submit(ChooseAction(ActionIntent.DEFEND))
    return session.current_view()


def reach_first_floor_one_rest(session):
    set_out(session)
    for battle_number in range(5):
        if battle_number:
            session.submit(
                ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
            )
        view = win_current_battle(session)
    return view


def reach_floor_two_midway_rest(session):
    session.submit(ChooseOverworldAction(OverworldAction.START_FLOOR_TWO))
    for battle_number in range(5):
        if battle_number:
            session.submit(
                ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
            )
        for enemy in session.active_battle.enemies:
            enemy.health.take_damage(enemy.health.current)
        session.submit(ChooseAction(ActionIntent.DEFEND))
        session.current_view()
    return session.current_view()


def floor_two_pre_boss_rest_game(*, carried_supplies=None):
    game = game_at_completed_hub()
    party = game.party_state
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(game.active_party_members)
    if carried_supplies:
        party.add_shared_items(carried_supplies)
        assert party.load_carried_supplies(carried_supplies)
    assert party.start_floor_two_run(
        run_id_factory=lambda: "floor-two-discovery-run"
    ) == 100
    party._hub_economy.mark_encounter_progress()
    game.overworld_state.begin_route("floor_two")
    for node in get_route_spec("floor_two").nodes[1:11]:
        current = get_route_node_spec(
            game.overworld_state.current_route_node_id
        )
        if current.kind.value == "rest":
            game.overworld_state.record_resolved_rest_node(current.node_id)
        game.overworld_state.advance_to(node.node_id)
    return game


def floor_two_boss_game(*, carried_supplies=None, boss_helper_id="zhaivra"):
    game = floor_two_pre_boss_rest_game(carried_supplies=carried_supplies)
    if boss_helper_id is not None:
        game.party_state.select_floor_two_boss_helper(
            boss_helper_id,
            node_id="floor_two_pre_boss_rest",
        )
    game.overworld_state.record_resolved_rest_node("floor_two_pre_boss_rest")
    game.overworld_state.advance_to(
        "floor_two_battle_10",
        contextual_phase=ContextualRoutePhase.ENTER_ENCOUNTER,
    )
    return game


def floor_two_replay_hub_game(*, active_drifter_ids):
    game = game_at_completed_hub()
    party = game.party_state
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(game.active_party_members)
    assert party.start_floor_two_run() == 100
    assert party.complete_floor_two_boss(game.active_party_members)
    game.overworld_state.return_to_surface_entrance()

    for drifter_id in ("zhaivra", "joruun"):
        companion = PlayerState(get_drifter_spec(drifter_id).create_character())
        assert party.recruit_companion(game.player_state, companion, cost=0)

    recruited_ids = tuple(
        member.character.profile.drifter_id
        for member in game.recruited_members
    )
    party.select_active_pair(active_drifter_ids, recruited_ids=recruited_ids)
    return game


def floor_two_boss_settlement_failure(*, carried_supplies=None):
    game = floor_two_boss_game(carried_supplies=carried_supplies)
    save_port = RecordingSavePort()
    save_port.fail_on_attempts.add(2)
    session = make_session(game, save_port, run_event_rng=StableRng())
    session._screen = OverworldScreen.MAIN
    battle = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    assert isinstance(battle, BattleView)
    win_current_battle(session)
    return game, save_port, session


def _committed_boss_reward_event(game_state):
    return tuple(
        event
        for event in game_state.party_state.resolved_run_events
        if event["node_id"] == "floor_two_battle_10"
        and event["kind"] == "encounter_rewards"
    )


def test_floor_two_boss_settlement_can_retry_without_refighting():
    game, save_port, session = floor_two_boss_settlement_failure()
    pending = save_port.saved_states[0]
    pending_rewards = pending.party_state.outing_rewards.snapshot()
    pending_gold = pending.party_state.shared_gold
    pending_xp = progression_for(pending.recruited_members)

    failed = session.current_view()
    finalize = next(
        option
        for option in failed.options
        if option.action is OverworldAction.FINALIZE_FLOOR_TWO_CLEAR
    )
    assert finalize.enabled
    assert failed.contextual_route_option is None
    assert len(_committed_boss_reward_event(pending)) == 1
    assert pending.party_state.phase is DungeonPhase.OUTING
    assert pending.party_state.outing_rewards.snapshot() == pending_rewards
    assert pending.party_state.shared_gold == pending_gold
    assert progression_for(pending.recruited_members) == pending_xp

    rejected_refight = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    assert rejected_refight.notice == "Finalize the pending route settlement before continuing."
    assert session.active_battle is None
    assert len(save_port.save_attempts) == 2

    expected = pending.clone()
    assert expected.party_state.complete_floor_two_boss(
        expected.active_party_members
    )
    completed = session.submit(
        ChooseOverworldAction(OverworldAction.FINALIZE_FLOOR_TWO_CLEAR)
    )

    assert completed.screen is OverworldScreen.HUB
    assert session.game_state.party_state.floor_two_cleared
    assert session.game_state.party_state.floor_two_run_id is None
    assert session.game_state.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert session.game_state.party_state.shared_gold == expected.party_state.shared_gold
    assert session.game_state.party_state.shared_items == expected.party_state.shared_items
    assert progression_for(session.game_state.recruited_members) == progression_for(
        expected.recruited_members
    )
    assert _committed_boss_reward_event(session.game_state) == ()
    assert len(save_port.saved_states) == 2
    assert len(save_port.save_attempts) == 3
    completed_progression = progression_for(session.game_state.recruited_members)
    duplicate = session.submit(
        ChooseOverworldAction(OverworldAction.FINALIZE_FLOOR_TWO_CLEAR)
    )
    assert duplicate.notice == "That option is not available."
    assert progression_for(session.game_state.recruited_members) == completed_progression
    assert len(save_port.save_attempts) == 3


def test_floor_two_boss_settlement_recovers_after_save_reload():
    _game, save_port, _session = floor_two_boss_settlement_failure()
    reloaded = reconstruct_game_state(build_save_document(save_port.saved_states[0]))
    retry_save = RecordingSavePort()
    resumed = make_session(reloaded, retry_save, run_event_rng=StableRng())

    view = resumed.current_view()
    finalize = next(
        option
        for option in view.options
        if option.action is OverworldAction.FINALIZE_FLOOR_TWO_CLEAR
    )
    assert view.screen is OverworldScreen.MAIN
    assert finalize.enabled
    assert view.contextual_route_option is None
    assert len(_committed_boss_reward_event(reloaded)) == 1
    rejected_refight = resumed.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    assert rejected_refight.notice == "Finalize the pending route settlement before continuing."
    assert resumed.active_battle is None
    before_xp = progression_for(reloaded.recruited_members)
    before_gold = reloaded.party_state.shared_gold
    pending_rewards = reloaded.party_state.outing_rewards.snapshot()
    expected = reloaded.clone()
    assert expected.party_state.complete_floor_two_boss(
        expected.active_party_members
    )

    completed = resumed.submit(
        ChooseOverworldAction(OverworldAction.FINALIZE_FLOOR_TWO_CLEAR)
    )

    assert completed.screen is OverworldScreen.HUB
    assert resumed.game_state.party_state.floor_two_cleared
    assert resumed.game_state.party_state.floor_two_run_id is None
    assert resumed.game_state.party_state.shared_gold == expected.party_state.shared_gold
    assert resumed.game_state.party_state.shared_gold == (
        before_gold + pending_rewards["gold"]
    )
    assert progression_for(resumed.game_state.recruited_members) == progression_for(
        expected.recruited_members
    )
    assert progression_for(resumed.game_state.recruited_members) != before_xp
    assert _committed_boss_reward_event(resumed.game_state) == ()
    assert len(retry_save.saved_states) == 1


def test_floor_two_boss_uses_three_combatants_but_only_active_pair_receive_xp():
    game = floor_two_boss_game(boss_helper_id="joruun")
    active_ids = game.party_state.active_drifter_ids
    active_members = game.active_party_members
    xp_before = tuple(member.exp_state.current for member in active_members)
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())
    session._screen = OverworldScreen.MAIN

    battle = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )

    assert isinstance(battle, BattleView)
    assert tuple(member.target_id.removeprefix("drifter_") for member in battle.party_members) == (
        *active_ids,
        "joruun",
    )
    helper = session.active_battle.party_states[-1]
    helper_level = helper.level_state.current
    helper_exp = helper.exp_state.current
    assert helper_level == min(member.level_state.current for member in active_members)
    assert "joruun" not in tuple(
        member.character.profile.drifter_id
        for member in session.game_state.recruited_members
    )

    for enemy in session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    session.submit(ChooseAction(ActionIntent.DEFEND))

    assert session.active_battle is None
    assert session.game_state.party_state.floor_two_cleared
    assert session.game_state.party_state.active_drifter_ids == active_ids
    assert all(
        member.exp_state.current != before or member.level_state.current > 1
        for member, before in zip(session.game_state.active_party_members, xp_before)
    )
    assert helper.level_state.current == helper_level
    assert helper.exp_state.current == helper_exp


def test_return_talisman_is_rejected_during_pending_boss_settlement():
    _game, save_port, session = floor_two_boss_settlement_failure(
        carried_supplies={"return_talisman": 1}
    )
    pending = session.game_state
    assert pending.floor_two_boss_settlement_pending

    before = pending.snapshot()
    saved_count = len(save_port.saved_states)
    attempts = len(save_port.save_attempts)
    view = session.current_view()
    assert {option.action for option in view.options} == {
        OverworldAction.FINALIZE_FLOOR_TWO_CLEAR
    }
    assert not any(
        option.action is OverworldAction.RETURN_WITH_TALISMAN
        for option in view.options
    )

    session.submit(ChooseOverworldAction(OverworldAction.OPTIONS))

    assert session.current_view().screen is OverworldScreen.MAIN
    assert pending.snapshot() == before
    assert len(save_port.saved_states) == saved_count
    assert len(save_port.save_attempts) == attempts

    rejected = session.submit(
        ChooseOverworldAction(OverworldAction.RETURN_WITH_TALISMAN)
    )

    assert rejected.notice == "Finalize the pending route settlement before continuing."
    assert pending.snapshot() == before
    assert len(save_port.saved_states) == saved_count
    assert len(save_port.save_attempts) == attempts
    assert pending.party_state.carried_items == {"return_talisman": 1}

    reloaded = reconstruct_game_state(
        build_save_document(save_port.saved_states[0])
    )
    retry_save = RecordingSavePort()
    resumed = make_session(reloaded, retry_save, run_event_rng=StableRng())
    resumed_before = reloaded.snapshot()
    resumed_view = resumed.current_view()
    assert not any(
        option.action is OverworldAction.RETURN_WITH_TALISMAN
        for option in resumed_view.options
    )

    rejected_after_reload = resumed.submit(
        ChooseOverworldAction(OverworldAction.RETURN_WITH_TALISMAN)
    )

    assert rejected_after_reload.notice == "Finalize the pending route settlement before continuing."
    assert reloaded.snapshot() == resumed_before
    assert retry_save.saved_states == []
    assert retry_save.save_attempts == []


def test_floor_two_pre_boss_rest_offers_search_site():
    session = make_session(
        floor_two_pre_boss_rest_game(),
        run_event_rng=StableRng(),
    )

    view = session.current_view()

    assert view.screen is OverworldScreen.REST
    assert view.location_label == "Pre-Boss Rest"
    assert any(option.label == "Search Site" for option in view.options)


def test_floor_two_boss_helper_selection_is_atomic_and_survives_reload():
    game = floor_two_pre_boss_rest_game()
    for member, target_level in zip(game.active_party_members, (5, 3)):
        while member.level_state.current < target_level:
            member.gain_experience(member.level_state.next_threshold)
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())

    rest = session.current_view()
    helper_action = next(
        option for option in rest.options
        if option.action is OverworldAction.CHOOSE_FLOOR_TWO_HELPER
    )
    assert helper_action.enabled
    assert "difficult battle lies ahead" in rest.adventure_text
    blocked_continue = session.submit(
        ChooseOverworldAction(OverworldAction.SKIP_REST)
    )
    assert blocked_continue.screen is OverworldScreen.REST
    assert blocked_continue.notice == "That Rest is not available."
    assert session.game_state.snapshot() == game.snapshot()
    assert session.game_state.overworld_state.current_route_node_id == (
        "floor_two_pre_boss_rest"
    )
    assert session.game_state.party_state.floor_two_boss_helper_id is None
    assert not any(
        event["kind"] == "boss_helper_selection"
        for event in session.game_state.party_state.resolved_run_events
    )
    before_internal_skip = session.game_state.snapshot()
    session.resolve_rest(recover=False)
    assert session.game_state.snapshot() == before_internal_skip
    assert session.current_view().notice == (
        "Choose D3 or D4 at the Pre-Boss Rest before continuing."
    )

    selection = session.submit(
        ChooseOverworldAction(OverworldAction.CHOOSE_FLOOR_TWO_HELPER)
    )
    assert selection.screen is OverworldScreen.FLOOR_TWO_HELPER_SELECTION
    assert "D3 and D4 warn" in selection.adventure_text
    assert tuple(choice.drifter_id for choice in selection.temporary_helper_choices) == (
        "zhaivra",
        "joruun",
    )
    assert all(choice.level == 3 for choice in selection.temporary_helper_choices)
    before_failed_save = session.game_state.snapshot()
    save_port.fail_next_save = True

    failed = session.submit(ChooseFloorTwoBossHelper("zhaivra"))

    assert failed.screen is OverworldScreen.FLOOR_TWO_HELPER_SELECTION
    assert failed.notice == "The helper choice could not be saved. Nothing changed."
    assert session.game_state.snapshot() == before_failed_save

    chosen = session.submit(ChooseFloorTwoBossHelper("zhaivra"))
    assert chosen.screen is OverworldScreen.REST
    assert session.game_state.party_state.floor_two_boss_helper_id == "zhaivra"
    assert len(save_port.saved_states) == 1

    restored = reconstruct_game_state(build_save_document(save_port.saved_states[-1]))
    resumed = make_session(restored, RecordingSavePort(), run_event_rng=StableRng())
    resumed_view = resumed.current_view()
    assert resumed_view.screen is OverworldScreen.REST
    assert not any(
        option.action is OverworldAction.CHOOSE_FLOOR_TWO_HELPER
        for option in resumed_view.options
    )
    assert restored.party_state.floor_two_boss_helper_id == "zhaivra"
    before_replay = restored.snapshot()
    rejected_repeat = resumed.submit(ChooseFloorTwoBossHelper("joruun"))
    assert rejected_repeat.screen is OverworldScreen.REST
    assert restored.snapshot() == before_replay


def test_floor_two_boss_entry_without_rest_helper_does_not_open_selection_at_boss():
    game = floor_two_boss_game(boss_helper_id=None)
    session = make_session(game)
    session._screen = OverworldScreen.MAIN
    before = game.snapshot()

    blocked = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )

    assert blocked.screen is OverworldScreen.MAIN
    assert blocked.notice == (
        "Choose D3 or D4 at the Pre-Boss Rest before entering this boss."
    )
    assert session.active_battle is None
    assert session.game_state.snapshot() == before
    assert session.game_state.party_state.floor_two_boss_helper_id is None
    assert not any(
        event["kind"] == "boss_helper_selection"
        for event in session.game_state.party_state.resolved_run_events
    )


def test_floor_two_helper_selection_rejects_boss_node_event():
    game = floor_two_boss_game(boss_helper_id=None)
    party = game.party_state
    before = party.snapshot()

    with pytest.raises(ValueError, match="pre-boss Rest"):
        party.select_floor_two_boss_helper(
            "zhaivra",
            node_id="floor_two_battle_10",
        )

    run_id = party.floor_two_run_id
    event = {
        "event_key": (
            f"floor_two:{run_id}:floor_two_battle_10:boss_helper_selection"
        ),
        "run_id": run_id,
        "floor_id": "floor_two",
        "node_id": "floor_two_battle_10",
        "kind": "boss_helper_selection",
        "position": None,
        "result": {"drifter_id": "zhaivra"},
    }
    with pytest.raises(ValueError, match="outside its route checkpoint"):
        party.record_run_event(event)

    assert party.snapshot() == before


def test_floor_two_replay_requires_d3_or_d4_outside_active_pair_before_start():
    game = floor_two_replay_hub_game(active_drifter_ids=("zhaivra", "joruun"))
    session = make_session(game)
    hub = session.current_view()
    start_floor_two = next(
        option for option in hub.options
        if option.action is OverworldAction.START_FLOOR_TWO
    )

    assert not start_floor_two.enabled
    assert start_floor_two.disabled_reason.value == (
        "floor_two_replay_requires_available_helper"
    )
    assert next(
        option for option in hub.options
        if option.action is OverworldAction.START_FLOOR_ONE
    ).enabled
    assert next(
        option for option in hub.options
        if option.action is OverworldAction.SELECT_PARTY
    ).enabled

    before = session.game_state.snapshot()
    with pytest.raises(ValueError, match="leaves D3 or D4 available"):
        session.game_state.party_state.start_floor_two_run()
    assert session.game_state.snapshot() == before

    blocked = session.submit(
        ChooseOverworldAction(OverworldAction.START_FLOOR_TWO)
    )

    assert blocked.notice == (
        "Choose an active pair that leaves D3 or D4 available for the Floor II boss."
    )
    assert session.game_state.snapshot() == before
    assert session.game_state.party_state.phase is DungeonPhase.HUB
    assert session.game_state.party_state.floor_two_run_id is None

    selection = session.submit(
        ChooseOverworldAction(OverworldAction.SELECT_PARTY)
    )
    assert selection.screen is OverworldScreen.PARTY_SELECTION
    assert ("zhaivra", "joruun") in tuple(
        choice.drifter_ids for choice in selection.active_party_choices
    )
    session.submit(ChooseActivePair(("branoc", "azhvielle")))

    available = session.current_view()
    assert next(
        option for option in available.options
        if option.action is OverworldAction.START_FLOOR_TWO
    ).enabled
    assert isinstance(
        session.submit(ChooseOverworldAction(OverworldAction.START_FLOOR_TWO)),
        BattleView,
    )


def test_floor_two_replay_pair_rule_does_not_restrict_floor_one_pair_selection():
    game = floor_two_replay_hub_game(active_drifter_ids=("zhaivra", "joruun"))
    session = make_session(game)

    assert next(
        option for option in session.current_view().options
        if option.action is OverworldAction.START_FLOOR_ONE
    ).enabled
    assert isinstance(set_out(session), BattleView)
    assert game.party_state.active_drifter_ids == ("zhaivra", "joruun")


def test_floor_two_search_site_selects_searcher_before_resolving():
    session = make_session(
        floor_two_pre_boss_rest_game(),
        run_event_rng=StableRng(),
    )

    selected = session.submit(
        ChooseOverworldAction(OverworldAction.SEARCH_SITE)
    )

    assert selected.screen is OverworldScreen.DISCOVERY_SEARCHERS
    assert selected.discovery_source_id == "ancient_well_floor2_01"
    assert selected.discovery_reward_text == "Ancient Well: +5 Max HP"
    assert tuple(
        choice.drifter_id for choice in selected.discovery_choices
    ) == session.game_state.party_state.active_drifter_ids


def test_floor_two_discovery_is_searchable_targeted_confirmed_and_persistent():
    game = floor_two_pre_boss_rest_game()
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())
    branoc = game.member_for_drifter_id("branoc")
    azhvielle = game.member_for_drifter_id("azhvielle")
    branoc_max_hp = branoc.health.maximum
    azhvielle_max_hp = azhvielle.health.maximum

    session.submit(ChooseOverworldAction(OverworldAction.SEARCH_SITE))
    found = session.submit(ChooseDiscoverySearcher("branoc"))

    assert found.screen is OverworldScreen.DISCOVERY_TARGETS
    assert session.game_state.world_state.discovered_permanent_discovery_sources == (
        "ancient_well_floor2_01",
    )
    assert session.game_state.world_state.permanent_discovery_claims == ()
    assert len(session.game_state.party_state.resolved_run_events) == 1

    confirmation = session.submit(ChooseDiscoveryTarget("azhvielle"))
    assert confirmation.screen is OverworldScreen.DISCOVERY_CONFIRMATION
    assert confirmation.discovery_target_id == "azhvielle"
    assert session.game_state.member_for_drifter_id("azhvielle").health.maximum == (
        azhvielle_max_hp
    )

    cancelled = session.submit(
        ChooseOverworldAction(OverworldAction.CANCEL)
    )
    assert cancelled.screen is OverworldScreen.DISCOVERY_TARGETS
    assert session.game_state.world_state.permanent_discovery_claims == ()

    session.submit(ChooseDiscoveryTarget("azhvielle"))
    before_failed_claim = session.game_state.snapshot()
    save_port.fail_next_save = True
    failed_claim = session.submit(
        ChooseOverworldAction(OverworldAction.CONFIRM)
    )
    assert failed_claim.screen is OverworldScreen.DISCOVERY_CONFIRMATION
    assert failed_claim.notice == "The discovery could not be saved. Nothing changed."
    assert session.game_state.snapshot() == before_failed_claim

    claimed = session.submit(ChooseOverworldAction(OverworldAction.CONFIRM))

    assert claimed.screen is OverworldScreen.REST
    assert session.game_state.member_for_drifter_id("branoc").health.maximum == (
        branoc_max_hp
    )
    assert session.game_state.member_for_drifter_id("azhvielle").health.maximum == (
        azhvielle_max_hp + 5
    )
    assert session.game_state.world_state.permanent_discovery_claims == (
        "ancient_well_floor2_01",
    )
    assert save_port.saved_states[-1].world_state.permanent_discovery_claims == (
        "ancient_well_floor2_01",
    )

    restored = reconstruct_game_state(build_save_document(save_port.saved_states[-1]))
    restored_session = make_session(restored, run_event_rng=StableRng())
    restored_view = restored_session.current_view()
    assert restored_view.screen is OverworldScreen.REST
    assert not any(
        option.action in {
            OverworldAction.SEARCH_SITE,
            OverworldAction.CLAIM_DISCOVERY,
        }
        for option in restored_view.options
    )


def test_floor_two_death_cannot_reload_the_pre_boss_rest_checkpoint(tmp_path):
    game = floor_two_pre_boss_rest_game()
    store = LocalProfileStore(tmp_path / "profiles")
    coordinator = SaveCoordinator(
        store,
        UUID("00000000-0000-4000-8000-000000000024"),
    )
    save = FailNextSavePort(coordinator)
    session = make_session(game, save, run_event_rng=StableRng())
    assert session.submit(ChooseOverworldAction(OverworldAction.SAVE)).notice == (
        "Game saved."
    )

    session.submit(ChooseOverworldAction(OverworldAction.CHOOSE_FLOOR_TWO_HELPER))
    session.submit(ChooseFloorTwoBossHelper("zhaivra"))
    session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    session.submit(ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER))
    for member in game.active_party_members:
        member.health.take_damage(member.health.current)
    session.active_battle._finish("enemy")
    before_failed_settlement = game.snapshot()
    save.fail_next_save = True
    failed_settlement = session.submit(GoBack())

    loaded = coordinator.load()

    assert isinstance(failed_settlement, BattleView)
    assert game.snapshot() == before_failed_settlement
    assert save.fail_next_save is False
    assert loaded.status is SaveLoadStatus.LOADED
    assert loaded.game_state.party_state.phase is DungeonPhase.HUB
    assert loaded.game_state.party_state.floor_two_run_id is None
    assert loaded.game_state.party_state.outing_rewards.experience == 0
    assert loaded.game_state.overworld_state.active_route_id == "surface"

    still_pending = session.submit(GoBack())
    assert isinstance(still_pending, BattleView)
    assert still_pending.settlement_pending is True
    assert session.game_state.party_state.phase is DungeonPhase.OUTING
    recovered = session.recover_battle_settlement()
    assert not isinstance(recovered, BattleView)
    assert session.game_state.party_state.phase is DungeonPhase.HUB


def test_floor_one_run_rejects_invalid_start_phases():
    party = PartyState()

    with pytest.raises(ValueError, match="tutorial must be complete"):
        party.start_floor_one_run()

    ready_party, party_members = completed_tutorial_party()
    assert ready_party.start_floor_one_run() == 100
    with pytest.raises(ValueError, match="Hub"):
        ready_party.start_floor_one_run()


def test_floor_one_replay_rates_advance_for_every_started_run_and_clamp():
    party, party_members = completed_tutorial_party()
    clear_floor_one(party, party_members)

    for expected_rate, expected_runs_started in zip(
        (50, 40, 30, 20, 20, 20),
        (1, 2, 3, 4, 5, 6),
    ):
        assert party.start_floor_one_run() == expected_rate
        assert party.floor_one_runs_started_after_clear == expected_runs_started
        assert party.outing_xp_multiplier_percent == expected_rate
        assert party.fail_floor_one_run(party_members)

    assert party.snapshot()["floor_one_cleared"] is True


def test_floor_one_victory_places_authored_enemy_drops_in_pending_rewards():
    game = game_at_completed_hub()
    session = make_session(game)
    set_out(session)
    current_node = get_route_node_spec(
        game.overworld_state.current_route_node_id
    )
    expected_items = dict(get_encounter_item_rewards(current_node.encounter_id))

    result = win_current_battle(session)

    assert game.party_state.outing_rewards.items == expected_items
    assert "Items: 1 Goblin Scrap, 1 Grade I Fiber." in result.adventure_text


def test_floor_one_victory_save_failure_rolls_back_rewards_progress_and_supplies():
    game = game_at_completed_hub()
    game.party_state.add_shared_items({"healing_potion": 1})
    assert game.party_state.load_carried_supplies({"healing_potion": 1})
    save = RecordingSavePort()
    session = make_session(game, save)
    set_out(session)
    before_encounter = game.snapshot()
    save.fail_next_save = True

    result = win_current_battle(session)

    assert result.screen is OverworldScreen.MAIN
    assert result.notice == "The Floor 1 encounter outcome could not be saved."
    assert game.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert game.party_state.carried_items == {"healing_potion": 1}
    assert game.party_state.hub_economy["active_outing"][
        "has_encounter_progress"
    ] is False
    assert game.overworld_state.current_route_node_id == "floor_one_battle_01"
    assert game.active_party_members[0].health.current == (
        game.active_party_members[0].health.maximum
    )
    assert len(save.saved_states) == 1
    assert save.saved_states[0].snapshot() == before_encounter


def test_floor_one_victory_saves_progress_with_rewards_and_route_advance():
    game = game_at_completed_hub()
    save = RecordingSavePort()
    session = make_session(game, save)
    set_out(session)

    win_current_battle(session)

    assert len(save.saved_states) == 2
    committed = save.saved_states[-1]
    assert committed.party_state.hub_economy["active_outing"][
        "has_encounter_progress"
    ] is True
    assert committed.party_state.outing_rewards.experience > 0
    assert committed.overworld_state.current_route_node_id == "floor_one_battle_02"


def test_floor_one_zero_reward_victory_still_qualifies_outing():
    game = game_at_completed_hub()
    session = make_session(game)
    set_out(session)
    context = session._active_battle_context
    session._active_battle_context = (
        context[0],
        context[1],
        0,
        0,
        *context[4:],
    )

    win_current_battle(session)

    assert game.party_state.outing_rewards.experience == 0
    assert game.party_state.outing_rewards.gold == 0
    assert game.party_state.hub_economy["active_outing"][
        "has_encounter_progress"
    ] is True


def test_floor_one_saved_victory_reloads_and_continues_from_next_encounter(
    tmp_path,
):
    game = game_at_completed_hub()
    store = LocalProfileStore(tmp_path / "profiles")
    save = SaveCoordinator(
        store,
        UUID("00000000-0000-4000-8000-000000000024"),
    )
    session = make_session(game, save)
    set_out(session)
    win_current_battle(session)

    first_checkpoint = save.load().game_state
    first_rewards = first_checkpoint.party_state.outing_rewards.snapshot()
    first_sequence = store.load(save.profile_id).envelope.local_sequence
    assert first_checkpoint.overworld_state.current_route_node_id == (
        "floor_one_battle_02"
    )

    resumed = make_session(first_checkpoint, save)
    encounter = resumed.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    assert isinstance(encounter, BattleView)
    win_current_battle(resumed)

    continued = save.load().game_state
    assert continued.overworld_state.current_route_node_id == "floor_one_battle_03"
    assert (
        continued.party_state.outing_rewards.experience
        > first_rewards["experience"]
    )
    assert store.load(save.profile_id).envelope.local_sequence == first_sequence + 1


def test_floor_one_failure_discards_unsecured_rewards_and_restores_the_party():
    party, party_members = completed_tutorial_party()
    lead, companion = party_members
    lead.health.take_damage(17)
    lead.mana_resource.spend(min(lead.mana_resource.current, 3))
    companion.health.take_damage(23)
    companion.mana_resource.spend(min(companion.mana_resource.current, 5))

    assert party.start_floor_one_run() == 100
    party.add_floor_one_rewards(experience=17, gold=9, items={"herb": 2})
    party.add_floor_one_rewards(experience=4, gold=3, items={"herb": 1})

    assert party.outing_rewards.snapshot() == {
        "experience": 21,
        "gold": 12,
        "items": {"herb": 3},
    }
    assert party.fail_floor_one_run(party_members)

    assert party.phase is DungeonPhase.HUB
    assert party.tutorial_complete is True
    assert party.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert party.shared_gold == 10
    assert party.shared_items == {}
    for member in party_members:
        assert member.health.current == member.health.maximum
        assert member.mana_resource.current == member.mana_resource.maximum


def test_floor_one_partial_extraction_rounds_equal_xp_and_gold_and_keeps_items():
    party, party_members = completed_tutorial_party()
    clear_floor_one(party, party_members)
    xp_before = tuple(member.exp_state.current for member in party_members)
    assert party.start_floor_one_run() == 50
    party.add_floor_one_rewards(experience=35, gold=7, items={"herb": 2})

    assert party.begin_floor_one_extraction(partial=True)
    assert party.outing_rewards.snapshot() == {
        "experience": 8,
        "gold": 4,
        "items": {"herb": 2},
    }
    assert party.complete_extraction(party_members)

    assert tuple(
        member.exp_state.current - before
        for member, before in zip(party_members, xp_before)
    ) == (4, 4)
    assert party.shared_gold == 14
    assert party.shared_items == {"herb": 2, "grade_i_magic_crystal": 1}
    assert party.phase is DungeonPhase.HUB


def test_floor_one_boss_banks_full_rewards_and_marks_floor_cleared():
    party, party_members = completed_tutorial_party()
    lead, companion = party_members
    set_intuition(lead, 10)
    set_intuition(companion, 10)
    lead.health.take_damage(13)
    companion.health.take_damage(19)
    assert party.start_floor_one_run() == 100
    party.add_floor_one_rewards(experience=11, gold=7, items={"relic": 1})

    assert party.complete_floor_one_boss(party_members)

    assert party.floor_one_cleared is True
    assert party.floor_one_runs_started_after_clear == 0
    assert tuple(member.exp_state.current for member in party_members) == (5, 5)
    assert party.shared_gold == 17
    assert party.shared_items == {"relic": 1, "grade_i_magic_crystal": 1}
    assert party.outing_rewards.experience == 0
    assert party.phase is DungeonPhase.HUB
    for member in party_members:
        assert member.health.current == member.health.maximum


def test_secured_xp_bonus_uses_each_drifters_intuition_after_party_split():
    party, party_members = completed_tutorial_party()
    lead, companion = party_members
    set_intuition(lead, 100)
    set_intuition(companion, 20)
    assert party.start_floor_one_run() == 100
    party.add_floor_one_rewards(experience=1000, gold=0)
    expected = progression_after(party_members, (560, 505))

    assert party.complete_floor_one_boss(party_members)

    assert progression_for(party_members) == expected


def test_secured_xp_bonus_rounds_each_members_share_independently():
    party, party_members = completed_tutorial_party()
    for member in party_members:
        set_intuition(member, 100)
    assert party.start_floor_one_run() == 100
    party.add_floor_one_rewards(experience=10, gold=0)

    assert party.complete_floor_one_boss(party_members)

    assert tuple(member.exp_state.current for member in party_members) == (5, 5)


def test_partial_replay_xp_is_adjusted_before_personal_intuition_bonus():
    party, party_members = completed_tutorial_party()
    lead, companion = party_members
    set_intuition(lead, 100)
    set_intuition(companion, 10)
    clear_floor_one(party, party_members)
    assert party.start_floor_one_run() == 50
    party.add_floor_one_rewards(experience=4000, gold=0)

    assert party.begin_floor_one_extraction(partial=True)
    assert party.outing_rewards.experience == 1000
    expected = progression_after(party_members, (560, 500))
    assert party.complete_extraction(party_members)

    assert progression_for(party_members) == expected


def test_death_discards_unsecured_xp_without_applying_intuition_bonus():
    party, party_members = completed_tutorial_party()
    for member in party_members:
        set_intuition(member, 100)
    assert party.start_floor_one_run() == 100
    party.add_floor_one_rewards(experience=1000, gold=0)
    xp_before = tuple(member.exp_state.current for member in party_members)

    assert party.fail_floor_one_run(party_members)

    assert tuple(member.exp_state.current for member in party_members) == xp_before


def test_floor_one_clear_and_active_replay_rate_round_trip_in_party_snapshot():
    party, party_members = completed_tutorial_party()
    clear_floor_one(party, party_members)
    party.start_floor_one_run()

    restored = PartyState.from_snapshot(
        party.snapshot(), companions=(party_members[1],)
    )

    assert restored.floor_one_cleared is True
    assert restored.floor_one_runs_started_after_clear == 1
    assert restored.outing_xp_multiplier_percent == 50


def test_hub_warning_requires_explicit_set_out_and_rejects_stale_confirmation():
    game = game_at_completed_hub()
    session = make_session(game)

    hub = session.current_view()
    assert any(
        option.action is OverworldAction.START_FLOOR_ONE
        for option in hub.options
    )
    warning = session.submit(
        ChooseOverworldAction(OverworldAction.START_FLOOR_ONE)
    )
    assert warning.screen is OverworldScreen.FLOOR_ONE_WARNING
    assert "Death means returning to the Hub" in warning.adventure_text
    assert tuple(option.action for option in warning.options) == (
        OverworldAction.SET_OUT,
        OverworldAction.BACK,
    )

    returned = session.submit(ChooseOverworldAction(OverworldAction.BACK))
    stale = session.submit(ChooseOverworldAction(OverworldAction.SET_OUT))

    assert returned.screen is OverworldScreen.HUB
    assert stale.screen is OverworldScreen.HUB
    assert stale.notice == "That option is not available."
    assert game.party_state.phase is DungeonPhase.HUB
    assert game.overworld_state.active_route_id == "surface"


def test_set_out_persists_fresh_outing_before_publishing_and_can_reload():
    game = game_at_completed_hub()
    save = RecordingSavePort()
    session = make_session(game, save)

    battle = set_out(session)

    assert isinstance(battle, BattleView)
    assert len(save.saved_states) == 1
    saved = save.saved_states[0]
    assert saved.party_state.hub_economy["active_outing"] == {
        "outing_id": "outing_1",
        "floor_id": "floor_one",
        "has_encounter_progress": False,
    }
    assert saved.overworld_state.active_route_id == "floor_one"

    restored = reconstruct_game_state(build_save_document(saved))
    assert restored.party_state.hub_economy["active_outing"] == (
        saved.party_state.hub_economy["active_outing"]
    )
    assert restored.overworld_state.active_route_id == "floor_one"


def test_set_out_save_failure_keeps_hub_state_unchanged():
    game = game_at_completed_hub()
    save = RecordingSavePort()
    session = make_session(game, save)
    session.submit(ChooseOverworldAction(OverworldAction.START_FLOOR_ONE))
    before = game.snapshot()
    save.fail_next_save = True

    failed = session.submit(ChooseOverworldAction(OverworldAction.SET_OUT))

    assert failed.screen is OverworldScreen.HUB
    assert failed.notice == "The Floor 1 run could not be started."
    assert game.snapshot() == before
    assert game.party_state.hub_economy["active_outing"] is None
    assert save.saved_states == []
    assert len(save.save_attempts) == 1


def test_set_out_starts_the_authored_two_enemy_battle_with_both_drifters():
    game = game_at_completed_hub()
    session = make_session(game)

    battle_view = set_out(session)

    assert isinstance(battle_view, BattleView)
    assert tuple(
        enemy.archetype_id for enemy in session.active_battle.enemies
    ) == ("goblin", "cave_skitterer")
    assert session.active_battle.party_states == (
        game.player_state,
        game.party_state.companions[0],
    )
    assert game.party_state.phase is DungeonPhase.OUTING
    assert game.overworld_state.active_route_id == "floor_one"
    assert game.overworld_state.current_route_node_id == "floor_one_battle_01"


def test_set_out_battle_uses_the_live_recruited_drifter_instances():
    game = game_at_completed_hub()
    party = game.party_state
    world = game.world_state
    overworld = game.overworld_state
    members = game.recruited_members
    session = make_session(game)

    set_out(session)

    assert session.game_state is game
    assert game.party_state is party
    assert game.world_state is world
    assert game.overworld_state is overworld
    assert all(
        current is original
        for current, original in zip(game.recruited_members, members)
    )
    battle_members = session.active_battle.party_states
    assert len(battle_members) == len(game.active_party_members)
    assert all(
        battle_member is live_member
        for battle_member, live_member in zip(
            battle_members,
            game.active_party_members,
        )
    )


def test_hub_floor_two_choice_starts_first_tier_one_party_battle():
    game = game_at_completed_hub()
    party = game.party_state
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)
    enemy_tiers = []

    def tiered_enemy_factory(archetype_id, *, tier):
        enemy_tiers.append((archetype_id, tier))
        return create_enemy_state(archetype_id, tier=tier)

    session = OverworldSession(
        game,
        battle_factory=lambda player, enemies, **kwargs: Battle(
            player,
            enemies,
            rng=StableRng(),
            **kwargs,
        ),
        enemy_factory=tiered_enemy_factory,
        save_port=RecordingSavePort(),
    )

    hub = session.current_view()
    assert any(
        option.action is OverworldAction.START_FLOOR_TWO
        for option in hub.options
    )
    battle_view = session.submit(
        ChooseOverworldAction(OverworldAction.START_FLOOR_TWO)
    )

    assert isinstance(battle_view, BattleView)
    assert game.party_state.phase is DungeonPhase.OUTING
    assert game.party_state.floor_two_run_id is not None
    assert game.overworld_state.active_route_id == "floor_two"
    assert game.overworld_state.current_route_node_id == "floor_two_battle_01"
    assert tuple(enemy_tiers) == (
        ("cave_skitterer", 1),
        ("venomfang_spider", 1),
    )
    assert session.active_battle.party_states == game.active_party_members


def test_floor_two_victory_persists_rewards_and_advances_checkpoint_once():
    game = game_at_completed_hub()
    party = game.party_state
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())
    session.submit(ChooseOverworldAction(OverworldAction.START_FLOOR_TWO))

    for enemy in session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    session.submit(ChooseAction(ActionIntent.DEFEND))
    session.current_view()

    committed = save_port.saved_states[-1]
    assert committed.overworld_state.current_route_node_id == "floor_two_battle_02"
    assert committed.party_state.outing_rewards.experience == 120
    assert committed.party_state.outing_rewards.gold == 6
    assert committed.party_state.resolved_run_events
    assert committed.party_state.hub_economy["active_outing"][
        "has_encounter_progress"
    ] is True
    assert session.game_state.overworld_state.current_route_node_id == (
        "floor_two_battle_02"
    )
    assert session.game_state.party_state.outing_rewards.snapshot() == {
        "experience": 120,
        "gold": 6,
        "items": {"grade_ii_fiber": 2},
    }

    restored = reconstruct_game_state(build_save_document(committed))
    from app.game.run_events import RunEventService, RunEventStatus

    replay = RunEventService(
        save_port=RecordingSavePort(),
        rng=StableRng(),
    ).resolve_encounter_rewards(
        restored,
        node_id="floor_two_battle_01",
        experience=120,
        gold=6,
        enemy_drop_tables=get_encounter_item_drop_tables(
            "b1_floor_two_battle_01",
            tier=1,
        ),
    )

    assert replay.status is RunEventStatus.ALREADY_RESOLVED
    assert replay.game_state.party_state.outing_rewards.snapshot() == (
        restored.party_state.outing_rewards.snapshot()
    )


def test_floor_two_failed_reward_save_restores_carried_potion_and_party_checkpoint():
    game = game_at_completed_hub()
    party = game.party_state
    party.add_shared_items({"healing_potion": 1})
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)
    assert party.load_carried_supplies({"healing_potion": 1})
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())
    lead, companion = game.active_party_members
    companion.health.take_damage(80)
    hp_before = tuple(member.health.current for member in (lead, companion))
    mana_before = tuple(member.mana_resource.current for member in (lead, companion))
    super_before = tuple(member.super_resource.current for member in (lead, companion))
    session.submit(ChooseOverworldAction(OverworldAction.START_FLOOR_TWO))

    target_view = session.submit(ChooseAction(ActionIntent.HEALING_POTION))
    assert target_view.interaction_phase.value == "healing_targets"
    session.submit(ChooseHealingTarget("drifter_azhvielle"))
    assert party.carried_items == {}

    for enemy in session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    save_port.fail_next_save = True
    session.submit(ChooseAction(ActionIntent.DEFEND))
    failed = session.current_view()

    assert failed.screen is OverworldScreen.MAIN
    assert failed.notice == "The Floor 2 encounter outcome could not be saved."
    assert party.carried_items == {"healing_potion": 1}
    assert tuple(member.health.current for member in (lead, companion)) == hp_before
    assert tuple(member.mana_resource.current for member in (lead, companion)) == mana_before
    assert tuple(member.super_resource.current for member in (lead, companion)) == super_before
    assert party.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert party.resolved_run_events == ()
    assert party.hub_economy["active_outing"][
        "has_encounter_progress"
    ] is False

    retry = session.submit(ChooseOverworldAction(OverworldAction.RETRY))
    assert isinstance(retry, BattleView)
    assert party.carried_items == {"healing_potion": 1}

    target_view = session.submit(ChooseAction(ActionIntent.HEALING_POTION))
    assert target_view.interaction_phase.value == "healing_targets"
    session.submit(ChooseHealingTarget("drifter_azhvielle"))
    for enemy in session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    save_port.fail_next_save = True
    session.submit(ChooseAction(ActionIntent.DEFEND))
    failed_again = session.current_view()

    assert failed_again.notice == "The Floor 2 encounter outcome could not be saved."
    assert party.carried_items == {"healing_potion": 1}
    assert party.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert party.resolved_run_events == ()
    assert party.hub_economy["active_outing"][
        "has_encounter_progress"
    ] is False

    retry = session.submit(ChooseOverworldAction(OverworldAction.RETRY))
    assert isinstance(retry, BattleView)
    target_view = session.submit(ChooseAction(ActionIntent.HEALING_POTION))
    assert target_view.interaction_phase.value == "healing_targets"
    session.submit(ChooseHealingTarget("drifter_azhvielle"))
    for enemy in session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    session.submit(ChooseAction(ActionIntent.DEFEND))

    committed_party = session.game_state.party_state
    assert committed_party.carried_items == {}
    assert committed_party.outing_rewards.snapshot() == {
        "experience": 120,
        "gold": 6,
        "items": {"grade_ii_fiber": 2},
    }
    assert len(committed_party.resolved_run_events) == 3
    assert len(save_port.saved_states) == 2
    assert save_port.saved_states[-1].party_state.carried_items == {}
    assert save_port.saved_states[-1].party_state.outing_rewards.snapshot() == (
        committed_party.outing_rewards.snapshot()
    )
    assert party.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert party.resolved_run_events == ()


def test_floor_two_recover_stays_at_rest_and_keeps_extract_available():
    game = game_at_completed_hub()
    party = game.party_state
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)
    session = make_session(
        game,
        RecordingSavePort(),
        run_event_rng=StableRng(),
    )
    rest = reach_floor_two_midway_rest(session)
    assert rest.screen is OverworldScreen.REST
    assert session.game_state.overworld_state.current_route_node_id == (
        "floor_two_midway_rest"
    )
    for member in session.game_state.active_party_members:
        member.health.take_damage(9)
        member.mana_resource.spend(1)

    recovered = session.submit(ChooseOverworldAction(OverworldAction.REST))

    assert recovered.screen is OverworldScreen.REST
    assert session.game_state.overworld_state.current_route_node_id == (
        "floor_two_midway_rest"
    )
    assert all(
        member.health.current == member.health.maximum
        and member.mana_resource.current == member.mana_resource.maximum
        for member in session.game_state.active_party_members
    )
    assert any(option.action is OverworldAction.EXTRACT for option in recovered.options)
    assert recovered.contextual_route_option.action is OverworldAction.SKIP_REST


def test_floor_two_generated_armor_survives_recovery_save_reload_and_next_victory(
    tmp_path,
):
    from app.game.run_events import RunEventService, RunEventStatus

    class ArmorRng(StableRng):
        def __init__(self):
            self.calls = 0

        def randrange(self, stop):
            self.calls += 1
            return 0

    game = game_at_completed_hub()
    party = game.party_state
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(game.active_party_members)
    assert party.start_floor_two_run(
        run_id_factory=lambda: "armor-rest-save-reload"
    ) == 100
    game.overworld_state.begin_route("floor_two")
    game.overworld_state.set_contextual_route_phase(
        ContextualRoutePhase.ENTER_ENCOUNTER
    )

    save_port = make_test_save_port(tmp_path / "armor-rest-save-reload.json")
    reward = RunEventService(save_port=save_port, rng=ArmorRng()).resolve_armor_reward(
        game,
        node_id="floor_two_battle_01",
        template_id="field_chest",
        source_id="floor_two_battle_01_armor_01",
        instance_id_factory=lambda: "00000000-0000-4000-8000-000000000891",
    )
    assert reward.status is RunEventStatus.RESOLVED
    armor_id = reward.equipment_instance_id
    armor_event_before_rest = next(
        event
        for event in reward.game_state.party_state.resolved_run_events
        if event["kind"] == "armor_reward"
    )
    assert armor_event_before_rest["result"]["instance"]["secured"] is False

    session = make_session(
        reward.game_state,
        save_port,
        run_event_rng=StableRng(),
    )
    session._screen = OverworldScreen.MAIN
    for _ in range(5):
        session.submit(ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER))
        win_current_battle(session)

    assert session.current_view().screen is OverworldScreen.REST
    recovered = session.submit(ChooseOverworldAction(OverworldAction.REST))
    assert recovered.screen is OverworldScreen.REST
    assert session.game_state.party_state.equipment_instance(armor_id).secured

    saved = session.submit(ChooseOverworldAction(OverworldAction.SAVE))
    assert saved.notice == "Game saved."
    loaded = save_port.load()
    assert loaded.status is SaveLoadStatus.LOADED
    assert loaded.game_state.party_state.equipment_instance(armor_id).secured
    armor_event_after_reload = next(
        event
        for event in loaded.game_state.party_state.resolved_run_events
        if event["kind"] == "armor_reward"
    )
    assert armor_event_after_reload == armor_event_before_rest

    replay_rng = ArmorRng()
    replay = RunEventService(save_port=save_port, rng=replay_rng).resolve_armor_reward(
        loaded.game_state,
        node_id="floor_two_battle_01",
        template_id="field_chest",
        source_id="floor_two_battle_01_armor_01",
        instance_id_factory=lambda: "00000000-0000-4000-8000-000000000892",
    )
    assert replay.status is RunEventStatus.ALREADY_RESOLVED
    assert replay.equipment_instance_id == armor_id
    assert replay_rng.calls == 0

    resumed = make_session(
        loaded.game_state,
        save_port,
        run_event_rng=StableRng(),
    )
    resumed.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    assert resumed.game_state.overworld_state.current_route_node_id == (
        "floor_two_battle_06"
    )
    resumed.submit(ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER))
    win_current_battle(resumed)

    final_save = save_port.load()
    assert final_save.status is SaveLoadStatus.LOADED
    assert final_save.game_state.party_state.equipment_instance(armor_id).secured
    assert next(
        event
        for event in final_save.game_state.party_state.resolved_run_events
        if event["kind"] == "armor_reward"
    ) == armor_event_before_rest
    assert any(
        event["kind"] == "encounter_rewards"
        and event["node_id"] == "floor_two_battle_06"
        for event in final_save.game_state.party_state.resolved_run_events
    )


def test_floor_two_extract_from_rest_secures_rewards_and_supersedes_run_save():
    game = game_at_completed_hub()
    party = game.party_state
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())
    rest = reach_floor_two_midway_rest(session)
    assert rest.screen is OverworldScreen.REST
    pending = session.game_state.party_state.outing_rewards.snapshot()
    expected_experience = (
        pending["experience"] // 4
    ) * 2
    expected_gold = (pending["gold"] + 1) // 2
    expected_items = dict(pending["items"])

    extracted = session.submit(
        ChooseOverworldAction(OverworldAction.EXTRACT)
    )

    assert extracted.screen is OverworldScreen.EXTRACTION
    assert extracted.adventure_text.startswith("You extract from Floor 2 early.")
    assert extracted.outing_rewards.experience == expected_experience
    assert extracted.outing_rewards.gold == expected_gold
    assert {
        item.item_id: item.quantity
        for item in extracted.outing_rewards.items
    } == expected_items
    fallback = save_port.saved_states[-1]
    assert fallback.party_state.phase is DungeonPhase.HUB
    assert fallback.party_state.floor_two_run_id is None
    assert fallback.overworld_state.active_route_id == "surface"
    assert fallback.party_state.shared_gold == party.shared_gold + expected_gold

    returned = session.submit(
        ChooseOverworldAction(OverworldAction.RETURN_TO_HUB)
    )

    assert returned.screen is OverworldScreen.HUB
    assert session.game_state.party_state.phase is DungeonPhase.HUB
    assert session.game_state.party_state.floor_two_run_id is None
    assert session.game_state.party_state.shared_gold == fallback.party_state.shared_gold
    assert session.game_state.party_state.shared_items == fallback.party_state.shared_items


def test_floor_two_return_talisman_after_smoke_saves_xp_only_hub_return():
    game = game_at_completed_hub()
    party = game.party_state
    party.add_shared_gold(20)
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)
    party.add_shared_items({"smoke_bomb": 1, "return_talisman": 1})
    assert party.load_carried_supplies(
        {"smoke_bomb": 1, "return_talisman": 1}
    )
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())
    session.submit(ChooseOverworldAction(OverworldAction.START_FLOOR_TWO))
    party = session.game_state.party_state
    party.add_floor_two_rewards(
        experience=100,
        gold=15,
        items={"goblin_scrap": 2},
    )
    members = session.game_state.active_party_members
    awards = party.secured_xp_awards(members, 100)
    expected_progression = progression_after(members, awards)

    session.submit(ChooseAction(ActionIntent.ESCAPE))
    escaped = session.current_view()
    assert any(
        option.action is OverworldAction.RETURN_WITH_TALISMAN
        and option.enabled
        for option in escaped.options
    )

    returned = session.submit(
        ChooseOverworldAction(OverworldAction.RETURN_WITH_TALISMAN)
    )

    assert returned.screen is OverworldScreen.HUB
    assert session.game_state.party_state.phase is DungeonPhase.HUB
    assert session.game_state.party_state.floor_two_run_id is None
    assert session.game_state.party_state.shared_gold == 30
    assert session.game_state.party_state.shared_items == {
        "grade_i_magic_crystal": 1,
    }
    assert session.game_state.party_state.carried_items == {}
    assert progression_for(session.game_state.active_party_members) == (
        expected_progression
    )
    fallback = save_port.saved_states[-1]
    assert fallback.party_state.phase is DungeonPhase.HUB
    assert fallback.party_state.floor_two_run_id is None
    assert fallback.party_state.shared_gold == 30
    assert fallback.overworld_state.active_route_id == "surface"


def test_floor_two_midway_recruitment_is_unavailable_and_cannot_mutate_roster():
    game = game_at_completed_hub()
    party = game.party_state
    party.add_shared_gold(65)
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())
    rest = reach_floor_two_midway_rest(session)
    active_ids = session.game_state.party_state.active_drifter_ids

    assert not any(
        option.action is OverworldAction.RECRUIT_COMPANION
        for option in rest.options
    )
    before = session.game_state.snapshot()
    rejected_action = session.submit(
        ChooseOverworldAction(OverworldAction.RECRUIT_COMPANION)
    )
    assert rejected_action.screen is OverworldScreen.REST
    assert rejected_action.notice == "That option is not available."
    rejected_stale_choice = session.submit(
        ChooseCompanion("zhaivra", event_id="floor_two_d3_recruitment")
    )
    assert rejected_stale_choice.screen is OverworldScreen.REST
    assert session.game_state.snapshot() == before
    assert session.game_state.party_state.active_drifter_ids == active_ids
    assert tuple(
        member.character.profile.drifter_id
        for member in session.game_state.recruited_members
    ) == ("branoc", "azhvielle")


def test_floor_two_recruits_both_remaining_drifters_at_hub_level_one_atomically():
    game = game_at_completed_hub()
    party = game.party_state
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(game.active_party_members)
    party.add_shared_gold(200)
    starting_shared_gold = party.shared_gold
    active_ids = party.active_drifter_ids
    for member in game.active_party_members:
        while member.level_state.current < 5:
            member.gain_experience(member.level_state.next_threshold)
    assert party.start_floor_two_run(run_id_factory=lambda: "hub-recruit-run") == 100
    party.add_floor_two_rewards(experience=0, gold=0)
    assert party.complete_floor_two_boss(game.active_party_members)
    game.overworld_state.return_to_surface_entrance()

    save_port = RecordingSavePort()
    session = make_session(game, save_port)
    selection = session.submit(
        ChooseOverworldAction(OverworldAction.RECRUIT_COMPANION)
    )
    assert selection.screen is OverworldScreen.COMPANION_SELECTION
    assert tuple(choice.drifter_id for choice in selection.companion_choices) == (
        "zhaivra",
        "joruun",
    )
    before_failed_save = session.game_state.snapshot()
    save_port.fail_next_save = True

    failed = session.submit(
        ChooseCompanion("zhaivra", event_id="floor_two_hub_recruitment")
    )

    assert failed.screen is OverworldScreen.COMPANION_SELECTION
    assert failed.notice == "The recruitment could not be saved. Nothing changed."
    assert session.game_state.snapshot() == before_failed_save

    recruited = session.submit(
        ChooseCompanion("zhaivra", event_id="floor_two_hub_recruitment")
    )
    newcomer = session.game_state.member_for_drifter_id("zhaivra")
    assert recruited.screen is OverworldScreen.HUB
    assert newcomer.level_state.current == 1
    assert newcomer.exp_state.current == 0
    assert newcomer.growth_points == 0
    assert session.game_state.party_state.active_drifter_ids == active_ids
    assert session.game_state.party_state.shared_gold == starting_shared_gold - 65
    assert "floor_two_hub_recruitment" not in (
        session.game_state.story_state.completed_events
    )

    next_selection = session.submit(
        ChooseOverworldAction(OverworldAction.RECRUIT_COMPANION)
    )
    assert tuple(
        choice.drifter_id for choice in next_selection.companion_choices
    ) == ("joruun",)
    recruited_again = session.submit(
        ChooseCompanion("joruun", event_id="floor_two_hub_recruitment")
    )

    assert recruited_again.screen is OverworldScreen.HUB
    assert session.game_state.member_for_drifter_id("joruun").level_state.current == 1
    assert session.game_state.party_state.shared_gold == starting_shared_gold - 130
    assert session.game_state.party_state.active_drifter_ids == active_ids
    restored = reconstruct_game_state(
        build_save_document(save_port.saved_states[-1])
    )
    assert tuple(
        member.character.profile.drifter_id for member in restored.recruited_members
    ) == ("branoc", "azhvielle", "zhaivra", "joruun")
    assert restored.member_for_drifter_id("zhaivra").level_state.current == 1
    assert restored.member_for_drifter_id("joruun").level_state.current == 1


def test_floor_two_hub_recruitment_underfunding_is_atomic_and_retryable():
    game = game_at_completed_hub()
    party = game.party_state
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(game.active_party_members)
    assert party.start_floor_two_run() == 100
    party.add_floor_two_rewards(experience=0, gold=0)
    assert party.complete_floor_two_boss(game.active_party_members)
    game.overworld_state.return_to_surface_entrance()
    if party.shared_gold > 64:
        assert party.spend_shared_gold(party.shared_gold - 64)
    elif party.shared_gold < 64:
        party.add_shared_gold(64 - party.shared_gold)
    save_port = RecordingSavePort()
    session = make_session(game, save_port)

    hub_view = session.current_view()
    assert any(
        option.action is OverworldAction.RECRUIT_COMPANION
        and option.label == "Recruit Companion"
        for option in hub_view.options
    )
    selection = session.submit(
        ChooseOverworldAction(OverworldAction.RECRUIT_COMPANION)
    )
    assert selection.screen is OverworldScreen.COMPANION_SELECTION
    before_rejection = session.game_state.snapshot()
    rejected = session.submit(
        ChooseCompanion("zhaivra", event_id="floor_two_hub_recruitment")
    )

    assert rejected.screen is OverworldScreen.COMPANION_SELECTION
    assert rejected.notice == "You need 65 shared gold to recruit a Drifter."
    assert selection.companion_choices[0].enabled is False
    assert session.game_state.snapshot() == before_rejection
    assert save_port.saved_states == []

    party.add_shared_gold(1)
    recruited = session.submit(
        ChooseCompanion("zhaivra", event_id="floor_two_hub_recruitment")
    )

    assert recruited.screen is OverworldScreen.HUB
    assert session.game_state.party_state.shared_gold == 0
    assert (
        session.game_state.member_for_drifter_id("zhaivra").level_state.current
        == 1
    )
    assert session.game_state.party_state.active_drifter_ids == (
        "branoc",
        "azhvielle",
    )
    assert len(save_port.saved_states) == 1


def test_floor_two_full_route_recruits_searches_and_banks_grade_two_materials():
    game = game_at_completed_hub()
    party = game.party_state
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)
    party.add_shared_gold(55)
    active_ids = party.active_drifter_ids
    azhvielle_hp_before_run = game.member_for_drifter_id("azhvielle").health.maximum
    save_port = RecordingSavePort()
    session = make_session(game, save_port, run_event_rng=StableRng())
    session.submit(ChooseOverworldAction(OverworldAction.START_FLOOR_TWO))

    for battle_number in range(1, 11):
        if battle_number > 1:
            rest = session.current_view()
            if rest.screen is OverworldScreen.REST and battle_number == 10:
                searchers = session.submit(
                    ChooseOverworldAction(OverworldAction.SEARCH_SITE)
                )
                assert searchers.screen is OverworldScreen.DISCOVERY_SEARCHERS
                found = session.submit(ChooseDiscoverySearcher("branoc"))
                assert found.screen is OverworldScreen.DISCOVERY_TARGETS
                session.submit(ChooseDiscoveryTarget("azhvielle"))
                claimed = session.submit(
                    ChooseOverworldAction(OverworldAction.CONFIRM)
                )
                assert claimed.screen is OverworldScreen.REST
                helper_selection = session.submit(
                    ChooseOverworldAction(OverworldAction.CHOOSE_FLOOR_TWO_HELPER)
                )
                assert helper_selection.screen is OverworldScreen.FLOOR_TWO_HELPER_SELECTION
                helper = session.submit(ChooseFloorTwoBossHelper("zhaivra"))
                assert helper.screen is OverworldScreen.REST
            if rest.screen is OverworldScreen.REST:
                session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
            battle = session.submit(
                ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
            )
            assert isinstance(battle, BattleView)

        result = win_current_battle(session)
        if battle_number in {5, 9}:
            assert result.screen is OverworldScreen.REST

    cleared = session.game_state
    assert session.current_view().screen is OverworldScreen.HUB
    assert cleared.party_state.floor_two_cleared is True
    assert cleared.party_state.floor_two_run_id is None
    assert cleared.party_state.active_drifter_ids == active_ids
    assert tuple(
        member.character.profile.drifter_id
        for member in cleared.recruited_members
    ) == ("branoc", "azhvielle")
    assert cleared.world_state.permanent_discovery_claims == (
        "ancient_well_floor2_01",
    )
    azhvielle = cleared.member_for_drifter_id("azhvielle")
    assert azhvielle.permanent_discovery_bonuses["max_hp"] == 5
    assert azhvielle.health.maximum >= azhvielle_hp_before_run + 5
    assert {
        "grade_ii_metal",
        "grade_ii_fiber",
        "grade_ii_timber",
        "grade_ii_cores",
    } <= set(cleared.party_state.shared_items)

    restored = reconstruct_game_state(
        build_save_document(save_port.saved_states[-1])
    )
    assert restored.party_state.floor_two_cleared is True
    assert restored.party_state.active_drifter_ids == active_ids
    assert restored.world_state.permanent_discovery_claims == (
        "ancient_well_floor2_01",
    )
    assert restored.party_state.shared_items == cleared.party_state.shared_items


def test_active_pair_and_bench_access_stay_locked_through_rest():
    game = three_member_hub_game()
    session = make_session(game)
    game.party_state.select_active_pair(
        ("joruun", "azhvielle"),
        recruited_ids=tuple(
            member.character.profile.drifter_id
            for member in game.recruited_members
        ),
    )
    active_ids = game.party_state.active_drifter_ids
    rest_view = reach_first_floor_one_rest(session)
    assert rest_view.screen is OverworldScreen.REST

    rejected_swap = session.submit(
        ChooseActivePair(("branoc", "joruun"))
    )
    character = session.submit(
        ChooseOverworldAction(OverworldAction.CHARACTER)
    )
    rejected_bench_target = session.submit(ChooseCharacterTarget("branoc"))

    assert rejected_swap.notice == "That party is not available."
    assert game.party_state.active_drifter_ids == active_ids
    assert {target.drifter_id for target in character.character.targets} == {
        "joruun",
        "azhvielle",
    }
    assert rejected_bench_target.notice == "That Drifter is not available."
    assert game.party_state.active_drifter_ids == active_ids


def test_reused_floor_encounters_do_not_enter_surface_defeat_history():
    game = game_at_completed_hub()
    session = make_session(game)
    set_out(session)

    first_result = win_current_battle(session)
    assert first_result.screen is OverworldScreen.MAIN
    assert game.party_state.outing_rewards.experience == 85
    assert "dungeon_goblin_quad" not in game.world_state.defeated_encounters

    second_view = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    assert isinstance(second_view, BattleView)
    assert len(session.active_battle.enemies) == 2
    win_current_battle(session)

    assert game.overworld_state.current_route_node_id == "floor_one_battle_03"
    assert "dungeon_goblin_trio" not in game.world_state.defeated_encounters


def test_floor_one_death_discards_rewards_and_returns_restored_party_to_hub():
    game = game_at_completed_hub()
    session = make_session(game)
    lead, companion = game.player_state, game.party_state.companions[0]
    lead_exp = lead.exp_state.current
    shared_gold = game.party_state.shared_gold
    set_out(session)
    win_current_battle(session)
    session.submit(ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER))
    for member in (lead, companion):
        member.health.take_damage(member.health.current)
    session.active_battle._finish("enemy")

    session.submit(GoBack())
    returned = session.current_view()

    assert returned.screen is OverworldScreen.HUB
    assert "unsecured" in returned.adventure_text.lower()
    assert game.party_state.phase is DungeonPhase.HUB
    assert game.party_state.tutorial_complete is True
    assert game.party_state.floor_one_cleared is False
    assert game.party_state.outing_rewards.experience == 0
    assert game.party_state.shared_gold == shared_gold
    assert session._save_port.saved_states[-1].snapshot() == game.snapshot()
    assert len(session._save_port.saved_states) == 3
    assert lead.exp_state.current == lead_exp
    assert game.overworld_state.current_route_node_id == "surface_dungeon_entrance"
    for member in (lead, companion):
        assert member.health.current == member.health.maximum
        assert member.mana_resource.current == member.mana_resource.maximum


def test_floor_one_boss_clear_banks_even_if_surface_goblin_lord_was_defeated():
    game = game_at_completed_hub()
    party_members = (game.player_state,) + game.party_state.companions
    assert game.party_state.start_floor_one_run() == 100
    route = get_route_spec("floor_one")
    overworld = game.overworld_state
    overworld.begin_route("floor_one")
    for node in route.nodes[1:-1]:
        overworld.advance_to(node.node_id)
        if node.kind.value == "rest":
            overworld.record_resolved_rest_node(node.node_id)
    overworld.advance_to(
        route.nodes[-1].node_id,
        contextual_phase=ContextualRoutePhase.ENTER_ENCOUNTER,
    )

    session = make_session(game)
    session._screen = OverworldScreen.MAIN
    boss_view = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    assert isinstance(boss_view, BattleView)
    assert session.active_battle.encounter_label == "Burrowmaw and Cave Skitterer"
    boss_experience, boss_gold = get_encounter_rewards("b1_floor_one_battle_10")
    expected_game = game.clone()
    expected_candidate_party = expected_game.party_state
    expected_candidate_party.add_floor_one_rewards(
        experience=boss_experience,
        gold=boss_gold,
        items=dict(get_encounter_item_rewards("b1_floor_one_battle_10")),
    )
    expected_payout = expected_candidate_party.secured_outing_payout()
    expected_members = expected_game.active_party_members
    expected_xp_awards = secured_xp_awards(
        expected_members,
        expected_payout.experience,
    )
    for member, award in zip(expected_members, expected_xp_awards):
        member.gain_experience(award)
    expected_progress = tuple(
        (member.level_state.current, member.exp_state.current)
        for member in expected_members
    )
    gold_before = game.party_state.shared_gold
    win_current_battle(session)

    returned = session.current_view()
    assert returned.screen is OverworldScreen.HUB
    assert "Victory over Burrowmaw and Cave Skitterer clears Floor 1;" in (
        returned.adventure_text
    )
    assert game.party_state.floor_one_cleared is True
    assert game.party_state.shared_gold == gold_before + expected_payout.gold
    assert tuple(
        (member.level_state.current, member.exp_state.current)
        for member in party_members
    ) == expected_progress
    assert game.overworld_state.active_route_id == "surface"
    assert game.overworld_state.current_route_node_id == "surface_dungeon_entrance"
    assert game.world_state.defeated_encounters.count("surface_goblin_lord") == 1
    assert len(session._save_port.saved_states) == 1
    assert session._save_port.saved_states[-1].snapshot() == game.snapshot()


def test_floor_one_extraction_returns_to_hub_and_supersedes_the_run_save():
    game = game_at_completed_hub()
    party_members = (game.player_state,) + game.party_state.companions
    assert game.party_state.start_floor_one_run() == 100
    game.overworld_state.begin_route("floor_one")
    game.party_state.add_floor_one_rewards(
        experience=20,
        gold=9,
        items={"herb": 1},
    )
    assert game.party_state.begin_floor_one_extraction(partial=True)
    session = make_session(game)

    returned = session.submit(
        ChooseOverworldAction(OverworldAction.RETURN_TO_HUB)
    )

    assert returned.screen is OverworldScreen.HUB
    assert game.party_state.phase is DungeonPhase.HUB
    assert game.party_state.shared_gold == 15
    assert game.party_state.shared_items == {"herb": 1}
    assert tuple(member.exp_state.current for member in party_members) == (5, 5)
    assert game.overworld_state.current_route_node_id == "surface_dungeon_entrance"
    assert len(session._save_port.saved_states) == 1
    assert session._save_port.saved_states[-1].snapshot() == game.snapshot()
    duplicate = session.submit(
        ChooseOverworldAction(OverworldAction.RETURN_TO_HUB)
    )
    assert duplicate.notice == "That option is not available."
    assert session._save_port.saved_states[-1].snapshot() == game.snapshot()


def test_floor_one_rest_offers_run_choices_after_saved_encounter_outcomes():
    game = game_at_completed_hub()
    session = make_session(game)
    rest = reach_first_floor_one_rest(session)

    assert rest.screen is OverworldScreen.REST
    assert rest.location_label == "Midway Rest"
    assert tuple(option.action for option in rest.options) == (
        OverworldAction.REST,
        OverworldAction.SAVE,
        OverworldAction.CHARACTER,
        OverworldAction.ITEMS,
        OverworldAction.EXTRACT,
    )
    assert tuple(option.label for option in rest.options) == (
        "Recover",
        "Save",
        "Character",
        "Items",
        "Extract",
    )
    assert rest.contextual_route_option.action is OverworldAction.SKIP_REST
    assert rest.contextual_route_option.label == "Continue Without Rest"
    assert next(
        option for option in rest.options if option.action is OverworldAction.SAVE
    ).enabled
    saved = session.submit(ChooseOverworldAction(OverworldAction.SAVE))
    assert saved.notice == "Game saved."
    saved_count_at_rest = len(session._save_port.saved_states)
    assert saved_count_at_rest == 7
    assert session._save_port.saved_states[-1] is game

    session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    fallback = session._save_port.saved_states[-1]
    options = session.submit(ChooseOverworldAction(OverworldAction.OPTIONS))
    save = next(
        option for option in options.options if option.action is OverworldAction.SAVE
    )
    assert not save.enabled
    session.submit(ChooseOverworldAction(OverworldAction.SAVE))
    assert session._save_port.saved_states[-1] is fallback
    assert len(session._save_port.saved_states) == saved_count_at_rest + 1


def test_floor_one_recover_keeps_the_party_at_rest_until_explicit_continue():
    game = game_at_completed_hub()
    session = make_session(game)
    reach_first_floor_one_rest(session)
    party_members = (game.player_state,) + game.party_state.companions
    for member in party_members:
        member.health.take_damage(11)
        member.mana_resource.spend(min(member.mana_resource.current, 3))

    recovered = session.submit(ChooseOverworldAction(OverworldAction.REST))

    assert recovered.screen is OverworldScreen.REST
    assert game.overworld_state.current_route_node_id == "floor_one_midway_rest"
    assert "floor_one_midway_rest" not in game.overworld_state.resolved_rest_node_ids
    assert any(
        option.action is OverworldAction.EXTRACT and option.enabled
        for option in recovered.options
    )
    for member in party_members:
        assert member.health.current == member.health.maximum
        assert member.mana_resource.current == member.mana_resource.maximum

    continued = session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    assert continued.screen is OverworldScreen.MAIN
    assert game.overworld_state.current_route_node_id == "floor_one_battle_06"


def test_floor_one_continue_without_rest_does_not_heal_either_drifter():
    game = game_at_completed_hub()
    session = make_session(game)
    reach_first_floor_one_rest(session)
    party_members = (game.player_state,) + game.party_state.companions
    for member in party_members:
        member.health.take_damage(11)
        member.mana_resource.spend(min(member.mana_resource.current, 3))
    before = tuple(
        (member.health.current, member.mana_resource.current)
        for member in party_members
    )

    continued = session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))

    assert continued.screen is OverworldScreen.MAIN
    assert game.overworld_state.current_route_node_id == "floor_one_battle_06"
    assert tuple(
        (member.health.current, member.mana_resource.current)
        for member in party_members
    ) == before


def test_floor_one_rest_can_extract_for_partial_rewards_and_return_to_hub():
    game = game_at_completed_hub()
    session = make_session(game)
    rest = reach_first_floor_one_rest(session)
    assert rest.screen is OverworldScreen.REST
    assert game.party_state.outing_rewards.experience > 0
    expected_gold = (game.party_state.outing_rewards.gold + 1) // 2

    extraction = session.submit(
        ChooseOverworldAction(OverworldAction.EXTRACT)
    )
    assert extraction.screen is OverworldScreen.EXTRACTION
    assert extraction.outing_rewards.gold == expected_gold

    hub = session.submit(
        ChooseOverworldAction(OverworldAction.RETURN_TO_HUB)
    )
    assert hub.screen is OverworldScreen.HUB
    assert hub.location_label == "Floor 1 Hub"
    assert game.party_state.phase is DungeonPhase.HUB


def test_floor_one_recovered_party_can_still_extract_and_keep_items():
    game = game_at_completed_hub()
    session = make_session(game)
    reach_first_floor_one_rest(session)
    party_members = (game.player_state,) + game.party_state.companions
    expected_items = game.party_state.outing_rewards.items
    for member in party_members:
        member.health.take_damage(11)
        member.mana_resource.spend(min(member.mana_resource.current, 3))

    recovered = session.submit(ChooseOverworldAction(OverworldAction.REST))
    assert recovered.screen is OverworldScreen.REST

    extraction = session.submit(ChooseOverworldAction(OverworldAction.EXTRACT))
    assert extraction.screen is OverworldScreen.EXTRACTION
    assert {
        item.item_id: item.quantity for item in extraction.outing_rewards.items
    } == expected_items

    hub = session.submit(ChooseOverworldAction(OverworldAction.RETURN_TO_HUB))
    assert hub.screen is OverworldScreen.HUB
    assert game.party_state.shared_items == expected_items
    assert all(
        member.health.current == member.health.maximum
        and member.mana_resource.current == member.mana_resource.maximum
        for member in party_members
    )


@pytest.mark.parametrize(
    ("first_action", "nested_action", "expected_screen"),
    (
        (OverworldAction.CHARACTER, OverworldAction.SKILLS, OverworldScreen.SKILLS),
        (OverworldAction.ITEMS, OverworldAction.INSPECT, OverworldScreen.ITEM_INSPECT),
    ),
)
def test_floor_one_rest_inspection_returns_to_same_rest(
    first_action,
    nested_action,
    expected_screen,
):
    game = game_at_completed_hub()
    game.player_state.inventory.add_item(
        game.player_state.get_equipped("weapon")
    )
    session = make_session(game)
    reach_first_floor_one_rest(session)

    parent = session.submit(ChooseOverworldAction(first_action))
    if first_action is OverworldAction.ITEMS:
        parent = session.submit(
            ChooseOverworldItem(parent.inventory.items[0].selection_key)
        )
        parent = session.submit(ChooseOverworldAction(nested_action))
    else:
        parent = session.submit(ChooseOverworldAction(nested_action))
    assert parent.screen is expected_screen

    returned = session.submit(ChooseOverworldAction(OverworldAction.BACK))
    if expected_screen in {OverworldScreen.SKILLS, OverworldScreen.WEAPON}:
        assert returned.screen is OverworldScreen.CHARACTER
        returned = session.submit(ChooseOverworldAction(OverworldAction.BACK))
    elif expected_screen is OverworldScreen.ITEM_INSPECT:
        assert returned.screen is OverworldScreen.ITEMS
        returned = session.submit(ChooseOverworldAction(OverworldAction.BACK))

    assert returned.screen is OverworldScreen.REST
    assert returned.location_label == "Midway Rest"


def test_floor_one_active_run_resumes_at_unresolved_rest_screen():
    game = game_at_completed_hub()
    session = make_session(game)
    rest = reach_first_floor_one_rest(session)

    resumed = make_session(game).current_view()

    assert rest.screen is OverworldScreen.REST
    assert resumed.screen is OverworldScreen.REST
    assert resumed.location_label == rest.location_label
    assert resumed.contextual_route_option.action is OverworldAction.SKIP_REST


def test_floor_one_rest_save_load_resumes_at_same_checkpoint(tmp_path):
    game = game_at_completed_hub()
    save = SaveCoordinator(
        LocalProfileStore(tmp_path / "profiles"),
        UUID("00000000-0000-4000-8000-000000000021"),
    )
    session = make_session(game, save)
    rest = reach_first_floor_one_rest(session)

    saved = session.submit(ChooseOverworldAction(OverworldAction.SAVE))
    loaded = save.load()
    resumed = make_session(loaded.game_state).current_view()

    assert saved.notice == "Game saved."
    assert loaded.status is SaveLoadStatus.LOADED
    assert resumed.screen is OverworldScreen.REST
    assert resumed.location_label == rest.location_label
    assert resumed.contextual_route_option.action is OverworldAction.SKIP_REST
    assert loaded.game_state.overworld_state.current_route_node_id == (
        game.overworld_state.current_route_node_id
    )
    assert loaded.game_state.party_state.outing_rewards.snapshot() == (
        game.party_state.outing_rewards.snapshot()
    )


def test_secured_xp_bonus_is_not_reapplied_after_extraction_save_reload(tmp_path):
    game = game_at_completed_hub()
    party_members = game.active_party_members
    set_intuition(party_members[0], 100)
    set_intuition(party_members[1], 20)
    save = SaveCoordinator(
        LocalProfileStore(tmp_path / "profiles"),
        UUID("00000000-0000-4000-8000-000000000024"),
    )
    session = make_session(game, save)
    reach_first_floor_one_rest(session)
    saved = session.submit(ChooseOverworldAction(OverworldAction.SAVE))
    loaded = save.load()
    resumed = make_session(loaded.game_state, save)

    assert saved.notice == "Game saved."
    assert loaded.status is SaveLoadStatus.LOADED
    extraction = resumed.submit(
        ChooseOverworldAction(OverworldAction.EXTRACT)
    )
    secured_pool = loaded.game_state.party_state.outing_rewards.experience
    assert extraction.screen is OverworldScreen.EXTRACTION
    secured_share = secured_pool // 2
    xp_awards = tuple(
        secured_share + secured_share
        * secured_xp_bonus_bps_from_intuition(
            member.effective_stat("intuition")
        )
        // 10000
        for member in loaded.game_state.active_party_members
    )
    expected_progression = progression_after(
        loaded.game_state.active_party_members, xp_awards
    )

    returned = resumed.submit(
        ChooseOverworldAction(OverworldAction.RETURN_TO_HUB)
    )
    banked_xp = progression_for(loaded.game_state.active_party_members)
    reloaded = save.load()

    assert returned.screen is OverworldScreen.HUB
    assert banked_xp == expected_progression
    assert reloaded.status is SaveLoadStatus.LOADED
    assert progression_for(reloaded.game_state.active_party_members) == expected_progression
    assert reloaded.game_state.party_state.outing_rewards.experience == 0


@pytest.mark.parametrize(
    "action",
    (
        OverworldAction.SKIP_REST,
        OverworldAction.EXTRACT,
    ),
)
def test_floor_one_rest_exit_stays_at_rest_when_fallback_save_fails(action):
    game = game_at_completed_hub()
    save = RecordingSavePort()
    session = make_session(game, save)
    reach_first_floor_one_rest(session)
    before = game.snapshot()
    committed_save_count = len(save.saved_states)
    save.fail_next_save = True

    view = session.submit(ChooseOverworldAction(action))

    assert view.screen is OverworldScreen.REST
    assert view.notice == "The next step could not be saved. You remain at this Rest."
    assert game.snapshot() == before
    assert len(save.saved_states) == committed_save_count
    assert save.saved_states[-1].snapshot() == before


def test_floor_one_continue_persists_independent_safe_hub_before_advancing():
    game = game_at_completed_hub()
    save = RecordingSavePort()
    session = make_session(game, save)
    reach_first_floor_one_rest(session)
    party_members = (game.player_state,) + game.party_state.companions
    shared_gold = game.party_state.shared_gold
    game.party_state.add_floor_one_rewards(
        experience=20,
        gold=9,
        items={"herb": 1},
    )
    for member in party_members:
        member.health.take_damage(11)
        member.mana_resource.spend(min(member.mana_resource.current, 3))

    continued = session.submit(
        ChooseOverworldAction(OverworldAction.SKIP_REST)
    )

    fallback = save.saved_states[-1]
    assert continued.screen is OverworldScreen.MAIN
    assert game.overworld_state.current_route_node_id == "floor_one_battle_06"
    assert fallback is not game
    assert fallback.party_state.phase is DungeonPhase.HUB
    assert fallback.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert fallback.party_state.shared_gold == shared_gold
    assert fallback.party_state.shared_items == {}
    assert fallback.overworld_state.active_route_id == "surface"
    assert fallback.overworld_state.current_route_node_id == (
        "surface_dungeon_entrance"
    )
    for member in (fallback.player_state,) + fallback.party_state.companions:
        assert member.health.current == member.health.maximum
        assert member.mana_resource.current == member.mana_resource.maximum


def test_floor_one_extract_persists_banked_rewards_before_leaving_rest():
    game = game_at_completed_hub()
    save = RecordingSavePort()
    session = make_session(game, save)
    reach_first_floor_one_rest(session)
    game.party_state.add_floor_one_rewards(
        experience=20,
        gold=9,
        items={"herb": 1},
    )
    secured_gold_before = game.party_state.shared_gold
    secured_items_before = game.party_state.shared_items
    rewards = game.party_state.outing_rewards.snapshot()
    xp_each = (
        rewards["experience"]
        * game.party_state.outing_xp_multiplier_percent
        // 400
    )
    expected_progression = []
    for member in (game.player_state,) + game.party_state.companions:
        expected_member = member.clone()
        expected_member.gain_experience(xp_each)
        expected_progression.append(
            (expected_member.level_state.current, expected_member.exp_state.current)
        )

    extraction = session.submit(
        ChooseOverworldAction(OverworldAction.EXTRACT)
    )

    fallback = save.saved_states[-1]
    expected_items = dict(secured_items_before)
    for item_id, quantity in rewards["items"].items():
        expected_items[item_id] = expected_items.get(item_id, 0) + quantity
    assert extraction.screen is OverworldScreen.EXTRACTION
    assert game.party_state.phase is DungeonPhase.EXTRACTION
    assert game.party_state.shared_gold == 10
    assert fallback is not game
    assert fallback.party_state.phase is DungeonPhase.HUB
    assert fallback.party_state.shared_gold == (
        secured_gold_before + (rewards["gold"] + 1) // 2
    )
    assert fallback.party_state.shared_items == expected_items
    assert tuple(
        (member.level_state.current, member.exp_state.current)
        for member in (fallback.player_state,) + fallback.party_state.companions
    ) == tuple(expected_progression)
    assert fallback.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert fallback.overworld_state.current_route_node_id == (
        "surface_dungeon_entrance"
    )


def test_smoke_bomb_leaves_encounter_uncleared_and_allows_fresh_retry():
    game = game_at_completed_hub()
    party = game.party_state
    party.add_shared_items({"smoke_bomb": 2})
    assert party.load_carried_supplies({"smoke_bomb": 2})
    session = make_session(game)
    initial = set_out(session)
    route_node_id = game.overworld_state.current_route_node_id
    first_battle = session.active_battle
    first_enemies = first_battle.enemies
    resources_before = tuple(
        (member.health.current, member.mana_resource.current, member.super_resource.current)
        for member in game.active_party_members
    )
    rewards_before = party.outing_rewards.snapshot()
    defeated_before = game.world_state.defeated_encounters
    escape_option = next(
        option
        for option in initial.action_options
        if option.intent is ActionIntent.ESCAPE
    )

    assert escape_option.enabled is True

    session.submit(ChooseAction(ActionIntent.ESCAPE))
    escaped = session.current_view()

    assert escaped.screen is OverworldScreen.MAIN
    assert session.active_battle is None
    assert game.party_state.phase is DungeonPhase.OUTING
    assert game.overworld_state.current_route_node_id == route_node_id
    assert game.world_state.defeated_encounters == defeated_before
    assert game.party_state.outing_rewards.snapshot() == rewards_before
    assert game.party_state.carried_items == {"smoke_bomb": 1}
    assert tuple(
        (member.health.current, member.mana_resource.current, member.super_resource.current)
        for member in game.active_party_members
    ) == resources_before

    retried = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )

    assert isinstance(retried, BattleView)
    assert game.overworld_state.current_route_node_id == route_node_id
    assert session.active_battle.enemies != first_enemies
    assert all(
        new is not old
        for new, old in zip(session.active_battle.enemies, first_enemies)
    )


def test_return_talisman_after_smoke_banks_only_adjusted_xp_after_durable_save():
    game = game_at_completed_hub()
    party = game.party_state
    party.add_shared_items({"smoke_bomb": 1, "return_talisman": 1})
    assert party.load_carried_supplies(
        {"smoke_bomb": 1, "return_talisman": 1}
    )
    party_members = game.active_party_members
    session_save = RecordingSavePort()
    session = make_session(game, session_save)
    set_out(session)
    set_intuition(party_members[0], 100)
    set_intuition(party_members[1], 10)
    party.add_floor_one_rewards(
        experience=101,
        gold=25,
        items={"goblin_scrap": 2},
    )
    expected_members = tuple(member.clone() for member in party_members)
    expected_members[0].gain_experience(56)
    expected_members[1].gain_experience(50)

    session.submit(ChooseAction(ActionIntent.ESCAPE))
    after_smoke = session.current_view()
    assert any(
        option.action.value == "return_with_talisman" and option.enabled
        for option in after_smoke.options
    )
    state_before_failed_save = game.snapshot()
    session_save.fail_next_save = True

    failed = session.submit(
        ChooseOverworldAction("return_with_talisman")
    )

    assert failed.screen is OverworldScreen.MAIN
    assert failed.notice == "The outing return could not be saved. The last committed save remains available."
    assert game.snapshot() == state_before_failed_save
    assert len(session_save.saved_states) == 1

    returned = session.submit(
        ChooseOverworldAction("return_with_talisman")
    )

    assert returned.screen is OverworldScreen.HUB
    assert game.party_state.phase is DungeonPhase.HUB
    assert game.party_state.shared_gold == 10
    assert game.party_state.shared_items == {}
    assert game.party_state.carried_items == {}
    assert game.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert tuple(
        (member.level_state.current, member.exp_state.current)
        for member in game.active_party_members
    ) == tuple(
        (member.level_state.current, member.exp_state.current)
        for member in expected_members
    )
    saved_outcome = session_save.saved_states[-1]
    assert saved_outcome is not game
    assert saved_outcome.party_state.phase is DungeonPhase.HUB
    assert progression_for(saved_outcome.active_party_members) == progression_for(
        expected_members
    )
    assert saved_outcome.party_state.shared_items == {}
    assert saved_outcome.party_state.carried_items == {}
    assert saved_outcome.overworld_state.current_route_node_id == (
        "surface_dungeon_entrance"
    )


def test_failed_battle_settlement_requires_explicit_recovery(tmp_path):
    game = game_at_completed_hub()
    store = LocalProfileStore(tmp_path / "profiles")
    coordinator = SaveCoordinator(
        store,
        UUID("00000000-0000-4000-8000-000000000023"),
    )
    save = FailNextSavePort(coordinator)
    session = make_session(game, save)
    reach_first_floor_one_rest(session)
    assert session.submit(ChooseOverworldAction(OverworldAction.SAVE)).notice == (
        "Game saved."
    )

    session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    session.submit(ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER))
    for member in (game.player_state,) + game.party_state.companions:
        member.health.take_damage(member.health.current)
    session.active_battle._finish("enemy")
    before_failed_settlement = game.snapshot()
    sequence_before_retry = store.load(
        coordinator.profile_id
    ).envelope.local_sequence
    save.fail_next_save = True
    failed_settlement = session.submit(GoBack())
    calls_after_failure = save.save_calls

    loaded = coordinator.load()
    assert isinstance(failed_settlement, BattleView)
    assert failed_settlement.settlement_pending is True
    assert game.snapshot() == before_failed_settlement
    assert loaded.status is SaveLoadStatus.LOADED
    assert loaded.game_state.party_state.phase is DungeonPhase.HUB
    assert loaded.game_state.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert loaded.game_state.overworld_state.active_route_id == "surface"
    assert loaded.game_state.overworld_state.current_route_node_id == (
        "surface_dungeon_entrance"
    )
    session.current_view()
    session.current_view()
    assert save.save_calls == calls_after_failure
    ignored_input = session.submit(GoBack())
    assert isinstance(ignored_input, BattleView)
    assert ignored_input.settlement_pending is True
    assert session.active_battle is not None
    assert game.snapshot() == before_failed_settlement
    assert store.load(coordinator.profile_id).envelope.local_sequence == (
        sequence_before_retry
    )

    save.fail_next_save = True
    failed_recovery = session.recover_battle_settlement()
    calls_after_second_failure = save.save_calls
    assert isinstance(failed_recovery, BattleView)
    assert failed_recovery.settlement_pending is True
    assert game.snapshot() == before_failed_settlement
    assert store.load(coordinator.profile_id).envelope.local_sequence == (
        sequence_before_retry
    )

    session.current_view()
    assert save.save_calls == calls_after_second_failure
    assert session.active_battle is not None
    recovered = session.recover_battle_settlement()
    assert save.save_calls == calls_after_second_failure + 1
    assert not isinstance(recovered, BattleView)
    assert session.game_state.party_state.phase is DungeonPhase.HUB
    persisted = store.load(coordinator.profile_id).envelope
    assert persisted.local_sequence == sequence_before_retry + 1


def test_active_battle_queries_do_not_advance_or_attempt_persistence():
    game = game_at_completed_hub()
    save = RecordingSavePort()
    session = make_session(game, save)
    set_out(session)
    battle = session.active_battle
    assert battle is not None and not battle.is_complete
    before_game = game.snapshot()
    before_save_calls = len(save.save_attempts)
    before_rng = (
        tuple(getattr(battle.rng, "randint_calls", ())),
        tuple(getattr(battle.rng, "choice_calls", ())),
    )
    before_log = tuple(battle.presentation_session.entries)

    first = session.current_view()
    second = session.current_view()
    third = session.current_view()

    assert first == second == third
    assert session.active_battle is battle
    assert not battle.is_complete
    assert tuple(battle.presentation_session.entries) == before_log
    assert (
        tuple(getattr(battle.rng, "randint_calls", ())),
        tuple(getattr(battle.rng, "choice_calls", ())),
    ) == before_rng
    assert game.snapshot() == before_game
    assert len(save.save_attempts) == before_save_calls


def test_failed_floor_one_boss_victory_is_retained_for_explicit_recovery(
    tmp_path,
):
    game = game_at_completed_hub()
    store = LocalProfileStore(tmp_path / "profiles")
    coordinator = SaveCoordinator(
        store,
        UUID("00000000-0000-4000-8000-000000000025"),
    )
    save = FailNextSavePort(coordinator)
    session = make_session(game, save)
    set_out(session)

    for node in get_route_spec("floor_one").nodes:
        if game.overworld_state.current_route_node_id != node.node_id:
            continue
        if node.kind.value == "rest":
            session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
            continue
        if session.active_battle is None:
            session.submit(ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER))
        if node.kind.value == "boss":
            break
        win_current_battle(session)

    boss_battle = session.active_battle
    assert boss_battle is not None
    assert game.overworld_state.current_route_node_id == "floor_one_battle_10"
    before_boss_settlement = game.snapshot()
    durable_before_boss_settlement = coordinator.load().game_state.snapshot()
    sequence_before_retry = store.load(coordinator.profile_id).envelope.local_sequence
    save.fail_next_save = True

    failed = win_current_battle(session)

    assert isinstance(failed, BattleView)
    assert failed.settlement_pending is True
    assert session.active_battle is boss_battle
    assert boss_battle.is_complete and boss_battle.winner == "player"
    assert game.snapshot() == before_boss_settlement
    assert coordinator.load().game_state.snapshot() == durable_before_boss_settlement
    assert store.load(coordinator.profile_id).envelope.local_sequence == (
        sequence_before_retry
    )

    calls_after_failure = save.save_calls
    assert session.current_view().settlement_pending
    assert save.save_calls == calls_after_failure
    save.fail_next_save = True
    failed_retry = session.recover_battle_settlement()
    assert isinstance(failed_retry, BattleView)
    assert failed_retry.settlement_pending is True
    assert session.active_battle is boss_battle
    assert game.snapshot() == before_boss_settlement
    assert store.load(coordinator.profile_id).envelope.local_sequence == (
        sequence_before_retry
    )

    recovered = session.recover_battle_settlement()

    assert not isinstance(recovered, BattleView)
    assert recovered.screen is OverworldScreen.HUB
    assert session.active_battle is None
    assert game.party_state.floor_one_cleared is True
    assert game.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    persisted = coordinator.load().game_state
    assert persisted.party_state.floor_one_cleared is True
    assert persisted.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert store.load(coordinator.profile_id).envelope.local_sequence == (
        sequence_before_retry + 1
    )


def test_terminal_run_prompts_for_explicit_pending_settlement_recovery():
    from app.ui.terminal_battle_ui import TerminalBattleUI

    game = game_at_completed_hub()
    save = RecordingSavePort()

    class QuitAfterRecoveryUI:
        def __init__(self):
            self.views = []

        def render(self, view):
            self.views.append(view)

        def read_input(self, _view):
            if _view.screen is OverworldScreen.HUB:
                action = OverworldAction.OPTIONS
            elif _view.screen is OverworldScreen.OPTIONS:
                action = OverworldAction.QUIT
            else:
                action = OverworldAction.CONFIRM
            return ChooseOverworldAction(action)

    inputs = iter(("r",))
    battle_lines = []
    overworld_ui = QuitAfterRecoveryUI()
    battle_ui = TerminalBattleUI(
        input_func=lambda _prompt: next(inputs),
        output_func=battle_lines.append,
        width_provider=lambda: 80,
        interactive=False,
    )
    session = OverworldSession(
        game,
        ui=overworld_ui,
        battle_factory=lambda player, enemies, **kwargs: Battle(
            player,
            enemies,
            rng=StableRng(),
            **kwargs,
        ),
        enemy_factory=create_enemy_state,
        battle_ui_factory=lambda: battle_ui,
        save_port=save,
    )
    reach_first_floor_one_rest(session)
    session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    session.submit(ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER))
    for member in game.active_party_members:
        member.health.take_damage(member.health.current)
    session.active_battle._finish("enemy")
    save.fail_next_save = True

    pending = session.settle_completed_battle()
    assert isinstance(pending, BattleView)
    assert pending.settlement_pending is True
    assert session.run() is OverworldSessionResult.QUIT

    assert any("Settlement not saved" in line for line in battle_lines)
    assert len(save.save_attempts) == len(save.saved_states) + 1
    assert save.saved_states[-1].party_state.phase is DungeonPhase.HUB
    assert session.active_battle is None
    assert session.game_state.party_state.phase is DungeonPhase.HUB
    assert tuple(view.screen for view in overworld_ui.views) == (
        OverworldScreen.HUB,
        OverworldScreen.OPTIONS,
        OverworldScreen.QUIT_CONFIRMATION,
    )


def test_floor_one_map_tracks_active_route_cursor_not_surface_defeats():
    game = game_at_completed_hub()
    route = get_route_spec("floor_one")
    game.party_state.start_floor_one_run()
    game.overworld_state.begin_route("floor_one")
    for index in range(1, 7):
        previous = route.nodes[index - 1]
        if previous.kind.value == "rest":
            game.overworld_state.record_resolved_rest_node(previous.node_id)
        game.overworld_state.advance_to(route.nodes[index].node_id)

    view = OverworldPresenter().build(game, screen=OverworldScreen.MAP)

    assert tuple(node.display_label for node in view.route_map.nodes) == tuple(
        node.display_label for node in route.nodes
    )
    assert all(
        node.state is MapNodeState.COMPLETED
        for node in view.route_map.nodes[:6]
    )
    assert view.route_map.nodes[6].state is MapNodeState.CURRENT
    assert all(
        node.state is MapNodeState.REMAINING
        for node in view.route_map.nodes[7:]
    )


def test_floor_one_death_supersedes_saved_rest_checkpoint(tmp_path):
    game = game_at_completed_hub()
    store = LocalProfileStore(tmp_path / "profiles")
    save = SaveCoordinator(
        store,
        UUID("00000000-0000-4000-8000-000000000022"),
    )
    session = make_session(game, save)
    reach_first_floor_one_rest(session)
    assert session.submit(ChooseOverworldAction(OverworldAction.SAVE)).notice == (
        "Game saved."
    )
    xp_before = tuple(
        member.exp_state.current
        for member in (game.player_state,) + game.party_state.companions
    )
    shared_gold_before = game.party_state.shared_gold

    restarted_state = save.load().game_state
    restarted = make_session(restarted_state, save)
    assert restarted.current_view().screen is OverworldScreen.REST
    restarted.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))
    restarted.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    for member in (restarted_state.player_state,) + restarted_state.party_state.companions:
        member.health.take_damage(member.health.current)
    restarted.active_battle._finish("enemy")
    sequence_before_death = store.load(save.profile_id).envelope.local_sequence
    restarted.submit(GoBack())
    defeated = restarted.current_view()

    persisted = store.load(save.profile_id).envelope
    loaded_after_death = save.load()
    returned = make_session(loaded_after_death.game_state).current_view()

    assert defeated.screen is OverworldScreen.HUB
    assert persisted.local_sequence == sequence_before_death + 1
    assert persisted.payload["overworld"]["active_route_id"] == "surface"
    assert persisted.payload["overworld"]["current_route_node_id"] == (
        "surface_dungeon_entrance"
    )
    assert persisted.payload["party"]["phase"] == "hub"
    assert persisted.payload["party"]["outing_rewards"] == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert returned.screen is OverworldScreen.HUB
    assert loaded_after_death.game_state.party_state.shared_gold == shared_gold_before
    assert tuple(
        member.exp_state.current
        for member in (loaded_after_death.game_state.player_state,)
        + loaded_after_death.game_state.party_state.companions
    ) == xp_before
    for member in (loaded_after_death.game_state.player_state,) + (
        loaded_after_death.game_state.party_state.companions
    ):
        assert member.health.current == member.health.maximum
        assert member.mana_resource.current == member.mana_resource.maximum
