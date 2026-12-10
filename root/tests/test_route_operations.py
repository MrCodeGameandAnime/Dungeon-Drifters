from app.combat.battle import Battle
from app.content.catalog import create_enemy_state, create_drifter
from app.game.game_state import GameState
from app.game.overworld_session import OverworldSession
from app.game.overworld_state import ContextualRoutePhase
from app.game.party_state import DungeonPhase
from app.game.route_launch import route_launch_availability
from app.persistence.ports import SaveLoadResult
from app.persistence.save_port_contract import SaveLoadStatus
from app.player.player_state import PlayerState
from app.presentation.battle_models import BattleView
from app.presentation.overworld_models import OverworldScreen
from tests.game_test_support import completed_hub_game, floor_one_rest_game


class RecordingSavePort:
    def __init__(self):
        self.saved = []
        self.fail_next_save = False

    def inspect(self):
        return SaveLoadResult(SaveLoadStatus.MISSING)

    def load(self):
        return SaveLoadResult(SaveLoadStatus.MISSING)

    def save(self, game_state):
        if self.fail_next_save:
            self.fail_next_save = False
            return SaveLoadResult(SaveLoadStatus.INVALID, error="save failed")
        self.saved.append(game_state.clone())
        return SaveLoadResult(SaveLoadStatus.SAVED)


def make_session(game, save_port=None):
    return OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=save_port or RecordingSavePort(),
    )


def test_route_launch_availability_is_pure_and_matches_launch_prerequisites():
    game = completed_hub_game()
    before = game.snapshot()

    available = route_launch_availability(game, "floor_one")
    blocked = route_launch_availability(game, "floor_two")

    assert available is None
    assert blocked is not None
    assert game.snapshot() == before


def test_route_launch_operation_is_not_bound_to_hub_navigation_screen():
    game = completed_hub_game()
    session = make_session(game)
    session._screen = OverworldScreen.OPTIONS

    view = session.launch_route("floor_one")

    assert game.party_state.phase is DungeonPhase.OUTING
    assert game.overworld_state.active_route_id == "floor_one"
    assert session.active_battle is not None
    assert isinstance(view, BattleView)


def test_encounter_eligibility_and_entry_do_not_depend_on_navigation_screen():
    game = GameState(PlayerState(create_drifter("branoc")))
    session = make_session(game)
    before = game.snapshot()
    session._screen = OverworldScreen.OPTIONS

    assert session.encounter_availability() is None
    assert game.snapshot() == before

    view = session.enter_encounter()

    assert session.active_battle is not None
    assert isinstance(view, BattleView)


def test_retry_operation_requires_the_authoritative_retry_phase():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.overworld_state.set_contextual_route_phase(ContextualRoutePhase.RETRY)
    session = make_session(game)
    session._screen = OverworldScreen.OPTIONS

    assert session.encounter_availability() is None
    assert session.encounter_availability(
        expected_phase=ContextualRoutePhase.ENTER_ENCOUNTER,
    ) is not None
    view = session.retry_encounter()

    assert session.active_battle is not None
    assert isinstance(view, BattleView)


def test_rest_query_and_resolution_use_route_state_not_the_current_screen():
    game = floor_one_rest_game()
    save_port = RecordingSavePort()
    session = make_session(game, save_port)
    session._screen = OverworldScreen.OPTIONS
    before_node = game.overworld_state.current_route_node_id
    member = game.player_state
    member.health.take_damage(5)

    assert session.rest_availability(operation="recover") is None
    assert session.rest_availability(operation="continue") is None
    session.resolve_rest(recover=True)

    assert member.health.current == member.health.maximum
    assert game.overworld_state.current_route_node_id == before_node
    assert save_port.saved == []


def test_rest_extraction_and_return_are_explicit_and_preserve_fallback_save():
    game = floor_one_rest_game()
    save_port = RecordingSavePort()
    session = make_session(game, save_port)
    session._screen = OverworldScreen.OPTIONS

    assert session.rest_availability(operation="extract") is None
    session.extract_from_rest()

    assert game.party_state.phase is DungeonPhase.EXTRACTION
    assert session.current_view().screen is OverworldScreen.EXTRACTION
    assert len(save_port.saved) == 1
    assert save_port.saved[0].party_state.phase is DungeonPhase.HUB
    assert save_port.saved[0].overworld_state.active_route_id == "surface"

    session._screen = OverworldScreen.OPTIONS
    session.settle_extraction()

    assert game.party_state.phase is DungeonPhase.HUB
    assert session.current_view().screen is OverworldScreen.HUB
    assert len(save_port.saved) == 2


def test_failed_rest_fallback_save_leaves_live_route_available_for_retry():
    game = floor_one_rest_game()
    save_port = RecordingSavePort()
    session = make_session(game, save_port)
    session._screen = OverworldScreen.OPTIONS
    before = game.snapshot()
    save_port.fail_next_save = True

    session.extract_from_rest()

    assert game.snapshot() == before
    assert session.rest_availability(operation="extract") is None

    session.extract_from_rest()
    assert game.party_state.phase is DungeonPhase.EXTRACTION
    assert len(save_port.saved) == 1


def test_rest_recovery_and_continuation_are_rejected_during_extraction():
    game = floor_one_rest_game()
    session = make_session(game)
    session._screen = OverworldScreen.OPTIONS
    member = game.active_party_members[0]
    member.health.take_damage(5)
    assert game.party_state.begin_floor_one_extraction(partial=True)
    before = game.snapshot()

    assert session.rest_availability(operation="recover") is not None
    assert session.rest_availability(operation="continue") is not None

    session.resolve_rest(recover=True)
    assert game.snapshot() == before
    session.resolve_rest(recover=False)
    assert game.snapshot() == before


def test_rest_operations_are_rejected_while_a_battle_is_active():
    game = floor_one_rest_game()
    session = make_session(game)
    session._active_battle = Battle(
        game.active_party_members[0],
        (create_enemy_state("goblin"),),
        defer_start=True,
    )

    assert session.rest_availability(operation="recover") is not None
    assert session.rest_availability(operation="continue") is not None
    assert session.rest_availability(operation="extract") is not None


def test_rest_rejects_a_rest_cursor_owned_by_a_different_active_route():
    game = floor_one_rest_game()
    session = make_session(game)
    game.overworld_state._active_route_id = "floor_four"
    before = game.snapshot()

    assert session.rest_availability(operation="recover") is not None
    assert session.rest_availability(operation="continue") is not None
    assert session.rest_availability(operation="extract") is not None
    assert game.snapshot() == before
