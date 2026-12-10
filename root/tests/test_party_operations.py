from types import SimpleNamespace

import pytest

from app.content.catalog import get_drifter_spec
from app.game.character_operations import (
    equip_character_move,
    increase_character_stat,
    purchase_character_skill,
    respec_character,
)
from app.game.floor_two_boss_helper import available_floor_two_boss_helper_ids
from app.game.inventory_operations import (
    load_carried_supplies,
    unload_carried_supplies,
    use_carried_consumable,
)
from app.game.party_operations import (
    party_roster,
    recruit_drifter,
    recruitment_offer,
    select_active_party,
)
from app.game.party_state import DungeonPhase
from app.persistence.save_port_contract import SaveLoadStatus
from app.player.player_state import PlayerState
from tests.game_test_support import completed_hub_game, hub_game
from tests.persistence_test_support import make_test_save_port


class MemorySavePort:
    def __init__(self, status=SaveLoadStatus.SAVED):
        self.status = status
        self.calls = 0
        self.saved_state = None

    def inspect(self):
        return None

    def load(self):
        return None

    def save(self, game_state):
        self.calls += 1
        if self.status is SaveLoadStatus.SAVED:
            self.saved_state = game_state
        return SimpleNamespace(status=self.status)


def _complete_roster(game):
    for drifter_id in ("joruun", "zhaivra"):
        game.party_state.recruit_companion(
            game.player_state,
            PlayerState(get_drifter_spec(drifter_id).create_character()),
            cost=0,
        )
    return game


def test_party_roster_reports_permanent_active_and_bench_identity_without_mutation():
    game = _complete_roster(completed_hub_game())
    before = game.snapshot()

    recruited_ids, active_ids, bench_ids, helper_id = party_roster(game)

    assert recruited_ids == (
        "branoc", "azhvielle", "joruun", "zhaivra"
    )
    assert active_ids == ("branoc", "azhvielle")
    assert bench_ids == ("joruun", "zhaivra")
    assert helper_id is None
    assert game.snapshot() == before


def test_recruitment_offer_is_authoritative_and_recruitment_save_failure_is_retryable():
    game = completed_hub_game()
    game.party_state._floor_one_cleared = True
    game.party_state._floor_two_cleared = True
    game.party_state.add_shared_gold(65)
    before = game.snapshot()
    offer = recruitment_offer(game)
    offer_event_id, candidates, cost, affordable = offer
    assert offer_event_id == "floor_two_hub_recruitment"
    assert candidates == ("zhaivra", "joruun")
    assert cost == 65
    assert affordable

    failed_port = MemorySavePort(SaveLoadStatus.INVALID)
    failed = recruit_drifter(
        game,
        offer_event_id,
        "zhaivra",
        save_port=failed_port,
    )
    assert failed[0] == "save_failed"
    assert failed[1] is game
    assert failed_port.calls == 1
    assert game.snapshot() == before

    port = MemorySavePort()
    recruited = recruit_drifter(
        game,
        offer_event_id,
        "zhaivra",
        save_port=port,
    )
    recruited_state = recruited[1]
    assert recruited[0] == "recruited"
    assert recruited_state is port.saved_state
    assert recruited_state.member_for_drifter_id("zhaivra").level_state.current == 1
    assert recruited_state.party_state.shared_gold == 10
    assert recruited_state.party_state.active_drifter_ids == (
        "branoc", "azhvielle"
    )
    assert game.snapshot() == before


def test_hub_recruitment_operation_persists_exact_roster_and_shared_gold(tmp_path):
    game = completed_hub_game()
    game.party_state._floor_one_cleared = True
    game.party_state._floor_two_cleared = True
    game.party_state.add_shared_gold(65)
    port = make_test_save_port(tmp_path / "party-recruitment.json")

    result = recruit_drifter(
        game,
        "floor_two_hub_recruitment",
        "joruun",
        save_port=port,
    )
    loaded = port.load()

    assert result[0] == "recruited"
    assert loaded.status is SaveLoadStatus.LOADED
    assert tuple(
        member.character.profile.drifter_id
        for member in loaded.game_state.recruited_members
    ) == ("branoc", "azhvielle", "joruun")
    assert loaded.game_state.party_state.shared_gold == 10
    assert loaded.game_state.party_state.active_drifter_ids == (
        "branoc", "azhvielle"
    )


def test_recruitment_offer_and_execution_reject_stale_or_non_candidate_identity():
    game = hub_game(gold=0)
    offer = recruitment_offer(game)

    offer_event_id, candidates, _, affordable = offer
    assert offer_event_id == "floor_one_d2_recruitment"
    assert candidates == ("azhvielle", "zhaivra", "joruun")
    assert not affordable
    assert recruit_drifter(game, offer_event_id, "branoc")[0] == "unavailable"
    assert recruit_drifter(game, "stale-event", "azhvielle")[0] == "unavailable"
    assert game.party_state.phase is DungeonPhase.HUB
    assert game.party_state.companions == ()


def test_tutorial_recruitment_preserves_live_party_ready_behavior():
    game = hub_game(gold=65)
    offer = recruitment_offer(game)

    offer_event_id, _, _, _ = offer
    result = recruit_drifter(game, offer_event_id, "azhvielle")

    assert result[0] == "recruited"
    assert result[1] is game
    assert game.party_state.phase is DungeonPhase.PARTY_READY
    assert game.party_state.active_drifter_ids == ("branoc", "azhvielle")
    assert game.party_state.shared_gold == 0
    assert "floor_one_d2_recruitment" in game.story_state.completed_events


def test_active_pair_operation_uses_party_state_rules_not_navigation_choices():
    game = _complete_roster(completed_hub_game())

    select_active_party(game, ("zhaivra", "joruun"))

    assert game.party_state.active_drifter_ids == ("zhaivra", "joruun")
    with pytest.raises(ValueError, match="exactly two"):
        select_active_party(game, ("branoc",))
    with pytest.raises(ValueError, match="must be recruited"):
        select_active_party(game, ("branoc", "unknown"))
    assert game.party_state.active_drifter_ids == ("zhaivra", "joruun")
    assert game.party_state.start_floor_one_run()
    with pytest.raises(ValueError, match="only change at the Hub"):
        select_active_party(game, ("branoc", "azhvielle"))


def test_character_operations_resolve_the_exact_available_drifter():
    game = _complete_roster(completed_hub_game())
    joruun = game.member_for_drifter_id("joruun")
    branoc = game.member_for_drifter_id("branoc")
    joruun.gain_experience(joruun.level_state.next_threshold)
    joruun.gain_permanent_discovery_growth_points(4)
    branoc_before = (branoc.stats.as_dict(), branoc.growth_points)

    assert increase_character_stat(game, "joruun", "constitution") == joruun.stats.constitution
    skill = purchase_character_skill(game, "joruun", "joruun_p01")
    assert skill.skill_id == "joruun_p01"
    move_id = joruun.available_normal_move_ids[0]
    previous_move_id = joruun.equipped_normal_move_ids[1]
    assert equip_character_move(game, "joruun", move_id, slot=1) == previous_move_id
    assert joruun.equipped_normal_move_ids[1] == move_id
    assert (branoc.stats.as_dict(), branoc.growth_points) == branoc_before

    assert game.party_state.start_floor_one_run()
    with pytest.raises(ValueError, match="not available in this phase"):
        increase_character_stat(game, "joruun", "constitution")


@pytest.mark.parametrize("drifter_id", ("branoc", "azhvielle", "joruun", "zhaivra"))
def test_stat_operation_targets_each_of_the_four_roster_identities(drifter_id):
    game = _complete_roster(completed_hub_game())
    target = game.member_for_drifter_id(drifter_id)
    target.gain_permanent_discovery_growth_points(1)
    before = {
        member.character.profile.drifter_id: member.stats.constitution
        for member in game.recruited_members
    }

    increase_character_stat(game, drifter_id, "constitution")

    for member in game.recruited_members:
        member_id = member.character.profile.drifter_id
        expected = before[member_id] + (1 if member_id == drifter_id else 0)
        assert member.stats.constitution == expected


def test_respec_operation_delegates_to_existing_atomic_service():
    game = completed_hub_game()
    branoc = game.member_for_drifter_id("branoc")
    branoc.gain_experience(branoc.level_state.next_threshold)
    branoc.gain_permanent_discovery_growth_points(2)
    branoc.increase_permanent_stat("constitution")
    before = game.snapshot()
    failed = respec_character(
        game,
        "branoc",
        save_port=MemorySavePort(SaveLoadStatus.INVALID),
        confirmed=True,
    )
    assert failed.status.value == "save_failed"
    assert failed.game_state is game
    assert game.snapshot() == before

    port = MemorySavePort()
    result = respec_character(game, "branoc", save_port=port, confirmed=True)
    assert result.status.value == "respecced"
    assert result.game_state is port.saved_state
    assert result.game_state.member_for_drifter_id("branoc").stats.constitution == 14
    assert game.member_for_drifter_id("branoc").stats.constitution == 15


def test_carried_consumable_operations_enforce_identity_resource_and_atomicity():
    game = _complete_roster(completed_hub_game())
    game.party_state.add_shared_items({"healing_potion": 2})
    assert game.party_state.load_carried_supplies({"healing_potion": 2})
    branoc, azhvielle = game.active_party_members
    branoc.health.take_damage(30)
    before_other = azhvielle.health.current

    result = use_carried_consumable(game, "healing_potion", "branoc")

    assert result[0]
    assert result[2] == "branoc"
    assert result[3] > 0
    assert game.party_state.carried_items == {"healing_potion": 1}
    assert azhvielle.health.current == before_other
    unavailable = use_carried_consumable(game, "healing_potion", "joruun")
    assert not unavailable[0]
    assert unavailable[4] == "target_not_deployed"
    full_target = use_carried_consumable(game, "healing_potion", "azhvielle")
    assert not full_target[0]
    assert full_target[4] == "resource_full"
    assert game.party_state.carried_items == {"healing_potion": 1}
    unknown = use_carried_consumable(game, "smoke_bomb", "branoc")
    assert not unknown[0]
    assert unknown[4] == "unknown_consumable"


def test_inventory_transfer_operations_delegate_quantity_and_hub_eligibility():
    game = completed_hub_game()
    game.party_state.add_shared_items({"healing_potion": 3})

    loaded = load_carried_supplies(
        game,
        item_id="healing_potion",
        quantity=2,
    )
    assert loaded.success
    assert loaded.quantity == 2
    assert game.party_state.shared_items["healing_potion"] == 1
    assert game.party_state.carried_items["healing_potion"] == 2

    unloaded = unload_carried_supplies(
        game,
        item_id="healing_potion",
        quantity=1,
    )
    assert unloaded.success
    assert game.party_state.shared_items["healing_potion"] == 2
    assert game.party_state.carried_items["healing_potion"] == 1

    assert game.party_state.start_floor_one_run()
    rejected = load_carried_supplies(
        game,
        item_id="healing_potion",
        quantity=1,
    )
    assert not rejected.success
    assert rejected.reason == "hub_only"
    assert game.party_state.shared_items["healing_potion"] == 2
    assert game.party_state.carried_items["healing_potion"] == 1


def test_carried_consumable_targeting_preserves_temporary_helper_exclusion():
    game = completed_hub_game()
    game.party_state._floor_one_cleared = True
    game.party_state.add_shared_items({"healing_potion": 1})
    assert game.party_state.load_carried_supplies({"healing_potion": 1})
    assert game.party_state.start_floor_two_run(run_id_factory=lambda: "o5-run")
    helper_id = available_floor_two_boss_helper_ids(
        game.party_state.active_drifter_ids
    )[0]
    helper = PlayerState(get_drifter_spec(helper_id).create_character())
    assert game.party_state.select_floor_two_boss_helper(
        helper_id,
        node_id="floor_two_pre_boss_rest",
    )
    helper.health.take_damage(10)

    recruited_ids, _, _, roster_helper_id = party_roster(game)
    assert roster_helper_id == helper_id
    assert helper_id not in recruited_ids
    result = use_carried_consumable(game, "healing_potion", helper_id)
    assert not result[0]
    assert result[4] == "target_not_recruited"
    assert game.party_state.carried_items == {"healing_potion": 1}


def test_mana_consumable_restores_only_its_exact_active_target():
    game = completed_hub_game()
    game.party_state.add_shared_items({"mana_potion": 1})
    assert game.party_state.load_carried_supplies({"mana_potion": 1})
    target, other = game.active_party_members
    target.mana_resource.spend(20)
    other_mana = other.mana_resource.current

    result = use_carried_consumable(game, "mana_potion", target.character.profile.drifter_id)

    assert result[0]
    assert result[3] > 0
    assert target.mana_resource.current > 0
    assert other.mana_resource.current == other_mana
    assert game.party_state.carried_items == {}
