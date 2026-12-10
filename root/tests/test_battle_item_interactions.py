from app.combat.battle_item_interactions import (
    consume_smoke_bomb_for_escape,
    use_battle_potion,
)
from app.content.catalog import create_enemy_state
from app.presentation.battle_models import ActionIntent
from app.combat.battle import Battle
from app.content.catalog import get_drifter_spec
from app.player.player_state import PlayerState
from app.ui.battle_ui import ChooseAction, ChooseMove
from tests.game_test_support import completed_hub_game
from tests.test_party_battle import StableRng


def test_battle_potion_interaction_uses_party_state_and_returns_semantic_result():
    game = completed_hub_game()
    lead, target = game.active_party_members
    party_state = game.party_state
    party_state.add_shared_items({"healing_potion": 1})
    assert party_state.load_carried_supplies({"healing_potion": 1})
    assert party_state.start_floor_one_run() == 100
    target.health.take_damage(30)
    before = target.health.current

    resolved = use_battle_potion(
        party_state,
        (lead, target),
        item_id="healing_potion",
        target_id="drifter_azhvielle",
    )

    resolved_target, result = resolved
    assert resolved_target is target
    assert result.accepted is True
    assert result.move_name == "Healing Potion"
    assert result.healing == target.health.current - before
    assert party_state.carried_items == {}


def test_invalid_battle_potion_target_does_not_consume_inventory_or_restore_resources():
    game = completed_hub_game()
    lead, target = game.active_party_members
    party_state = game.party_state
    party_state.add_shared_items({"mana_potion": 1})
    assert party_state.load_carried_supplies({"mana_potion": 1})
    assert party_state.start_floor_one_run() == 100
    target.mana_resource.current = 0

    assert use_battle_potion(
        party_state,
        (lead, target),
        item_id="mana_potion",
        target_id="drifter_not-a-party-member",
    ) is None
    assert target.mana_resource.current == 0
    assert party_state.carried_items == {"mana_potion": 1}


def test_smoke_bomb_escape_helper_preserves_authoritative_supply_consumption():
    game = completed_hub_game()
    party_state = game.party_state
    party_state.add_shared_items({"smoke_bomb": 1})
    assert party_state.load_carried_supplies({"smoke_bomb": 1})
    assert party_state.start_floor_one_run() == 100

    assert consume_smoke_bomb_for_escape(party_state, allowed=False) is False
    assert party_state.carried_items == {"smoke_bomb": 1}
    assert consume_smoke_bomb_for_escape(party_state, allowed=True) is True
    assert party_state.carried_items == {}


def test_battle_invokes_reusable_hazard_boundary_in_established_order():
    trace = []

    class RecordingHazard:
        def announce(self, presentation_session, record_event=None):
            trace.append("announce")

        def observe_player_action(self):
            trace.append("response")

        def resolve_before_enemy_action(
            self,
            *,
            party_members,
            rng,
            resolver,
            combat_state,
            presentation_session,
            display_name_for,
            record_event=None,
        ):
            trace.append("resolve")
            return False

    lead = PlayerState(get_drifter_spec("branoc").create_character())
    enemy = create_enemy_state("goblin")
    enemy.permanent_stats.set_stat("dexterity", 1)
    battle = Battle(
        lead,
        (enemy,),
        rng=StableRng(),
        environmental_hazards=(RecordingHazard(),),
    )

    battle.initialize()
    assert trace == ["announce"]
    battle.submit(ChooseMove("not-an-offered-move"))
    assert trace == ["announce"]
    battle.submit(ChooseAction(ActionIntent.DEFEND))

    assert trace == ["announce", "response", "resolve"]
