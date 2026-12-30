from dataclasses import is_dataclass

import pytest

from app.combat.battle import Battle
from app.combat.move import ResourceType, TargetType
from app.combat.battle_operations import (
    combatant_instance_id,
    get_battle_eligibility,
    submit_battle_intent,
)
from app.combat.resolver import CombatResolver
from app.content.catalog import (
    create_drifter,
    create_enemy_definition,
    get_drifter_spec,
)
from app.content.advancement_combat_spec import get_advancement_move
from app.enemies.state import EnemyState
from app.game.party_state import PartyState
from app.game.battle_session_operations import (
    get_session_battle_result_batch,
    submit_session_battle_intent,
)
from app.player.player_state import PlayerState
from app.commands.battle import (
    ChooseAction,
    ChooseMove,
    ChooseTarget,
)
from app.commands.battle_intent import BattleIntent, BattleIntentAction
from app.presentation.battle_models import ActionIntent
from app.presentation.battle_session import BattlePresentationSession
from app.browser.projection import project


class CountingRng:
    def __init__(self):
        self.randint_calls = []
        self.choice_calls = []

    def randint(self, start, end):
        self.randint_calls.append((start, end))
        return 1

    def choice(self, values):
        values = tuple(values)
        self.choice_calls.append(values)
        return values[0]


def make_battle(
    *,
    enemy_count=2,
    drifter_id="branoc",
    party=(),
    defer_start=False,
    momentum_enabled=True,
    capture_opening_results=False,
):
    player = PlayerState(create_drifter(drifter_id))
    enemies = tuple(
        EnemyState(create_enemy_definition("goblin"))
        for _ in range(enemy_count)
    )
    rng = CountingRng()
    battle = Battle(
        player,
        enemies,
        ui=None,
        resolver=CombatResolver(rng=rng),
        rng=rng,
        party=party,
        defer_start=defer_start,
        momentum_enabled=momentum_enabled,
        capture_opening_results=capture_opening_results,
    )
    return battle, player, enemies, rng


def fingerprint(battle, rng):
    combatants = battle.party_states + battle.enemies
    return (
        tuple(
            (
                member.health.current,
                member.mana_resource.current,
                member.super_resource.current,
                member.health.maximum,
                member.mana_resource.maximum,
            )
            for member in combatants
        ),
        tuple(
            tuple(
                status.value
                for status in battle.combat_state.active_status_kinds(member)
            )
            for member in combatants
        ),
        battle.combat_state.turn_count,
        battle.combat_state.momentum.position,
        battle._action_revision,
        battle._action_state,
        battle.presentation_session.entries,
        tuple(rng.randint_calls),
        tuple(rng.choice_calls),
        battle.interaction_phase,
        battle._selected_move_key,
        battle._selected_healing_item_id,
        battle._selected_inventory_item_id,
        battle._selected_inventory_companion_id,
        (
            tuple(
                None
                if state is None
                else (state[0], state[1], tuple(state[2]), state[3])
                for state in (
                    battle._result_capture_state,
                    getattr(battle, "_opening_result_capture_state", None),
                )
            )
        ),
    )


def _offer(eligibility, *, action=None, move_key=None, target_id=None, enabled=True):
    return next(
        offer
        for offer in eligibility.offers
        if (action is None or offer.intent.action is action)
        and (move_key is None or offer.intent.move_key == move_key)
        and (target_id is None or offer.intent.target_instance_id == target_id)
        and (enabled is None or offer.enabled is enabled)
    )


def _copy_intent(intent, **changes):
    values = {
        name: getattr(intent, name)
        for name in (
            "battle_id",
            "expected_revision",
            "actor_instance_id",
            "action",
            "move_key",
            "target_instance_id",
            "item_id",
            "inventory_action_id",
        )
    }
    values.update(changes)
    return BattleIntent(**values)


def test_battle_intent_remains_an_immutable_value_command_without_dataclass_metadata():
    intent = BattleIntent(
        battle_id="battle-1",
        expected_revision=1,
        actor_instance_id="battle-1:drifter:1",
        action=BattleIntentAction.DEFEND,
    )
    equivalent = BattleIntent(
        battle_id="battle-1",
        expected_revision=1,
        actor_instance_id="battle-1:drifter:1",
        action=BattleIntentAction.DEFEND,
    )

    assert not is_dataclass(intent)
    assert intent == equivalent
    assert hash(intent) == hash(equivalent)
    with pytest.raises(AttributeError):
        intent.expected_revision = 2
    with pytest.raises(AttributeError):
        del intent.action


def test_eligibility_before_initialization_is_read_only_and_rng_free():
    battle, _player, _enemies, rng = make_battle(defer_start=True)
    before = fingerprint(battle, rng)

    first = get_battle_eligibility(battle)
    second = get_battle_eligibility(battle)

    assert first == second
    assert not first.initialized
    assert not first.action_opportunity
    assert first.revision == 0
    assert not first.offers
    assert not battle.is_initialized
    assert fingerprint(battle, rng) == before


def test_repeated_eligibility_queries_preserve_active_status_and_rng_state():
    battle, player, enemies, rng = make_battle(enemy_count=2)
    battle.combat_state.apply_poison(player, enemies[0])
    before = fingerprint(battle, rng)

    first = get_battle_eligibility(battle)
    second = get_battle_eligibility(battle)

    assert first == second
    assert battle.combat_state.poison_active(enemies[0])
    assert fingerprint(battle, rng) == before


def test_advance_is_inert_while_a_player_action_opportunity_is_open():
    battle, player, enemies, rng = make_battle(enemy_count=1)
    battle.combat_state.apply_poison(player, enemies[0])
    before = fingerprint(battle, rng)

    for _ in range(3):
        battle.advance()

    assert fingerprint(battle, rng) == before


def test_complete_intent_requires_explicit_initialization_and_duplicate_initialize_is_pure():
    battle, _player, _enemies, rng = make_battle(defer_start=True)
    battle_id = "battle-%s" % battle._battle_number
    offer = BattleIntent(
        battle_id=battle_id,
        expected_revision=0,
        actor_instance_id=f"{battle_id}:drifter:1",
        action=BattleIntentAction.DEFEND,
    )
    before = fingerprint(battle, rng)

    rejected = submit_battle_intent(battle, offer)

    assert not rejected.accepted
    assert rejected.rejection_reason == "battle_not_initialized"
    assert fingerprint(battle, rng) == before

    first_view = battle.initialize()
    first_eligibility = get_battle_eligibility(battle)
    rng_after_initialization = (tuple(rng.randint_calls), tuple(rng.choice_calls))
    second_view = battle.initialize()

    assert second_view == first_view
    assert get_battle_eligibility(battle) == first_eligibility
    assert (tuple(rng.randint_calls), tuple(rng.choice_calls)) == rng_after_initialization


def test_complete_move_intent_is_navigation_independent_and_replay_is_stale():
    battle, _player, enemies, rng = make_battle()
    eligibility = get_battle_eligibility(battle)
    assert eligibility.action_opportunity
    assert eligibility.revision == 1

    move_offer = next(
        offer
        for offer in eligibility.offers
        if offer.enabled
        and offer.intent.action is BattleIntentAction.MOVE
        and offer.intent.target_instance_id != offer.intent.actor_instance_id
    )
    first_enemy_id = move_offer.intent.target_instance_id
    enemy = next(
        enemy
        for enemy in enemies
        if combatant_instance_id(battle, enemy) == first_enemy_id
    )

    # Legacy ability-first navigation does not invalidate the same opportunity.
    attack_view = battle.submit(ChooseAction(ActionIntent.ATTACK))
    assert attack_view.interaction_phase.value == "regular_moves"
    battle.submit(ChooseMove(move_offer.intent.move_key))
    assert battle.current_view().interaction_phase.value == "targets"
    assert get_battle_eligibility(battle) == eligibility
    battle._selected_healing_item_id = "mana_potion"

    hp_before = enemy.health.current
    result = submit_battle_intent(battle, move_offer.intent)

    assert result.accepted
    assert battle._selected_healing_item_id is None
    assert enemy.health.current < hp_before
    assert get_battle_eligibility(battle).revision > eligibility.revision
    after_action = fingerprint(battle, rng)
    duplicate = submit_battle_intent(battle, move_offer.intent)
    assert not duplicate.accepted
    assert duplicate.rejection_reason == "stale_revision"
    assert fingerprint(battle, rng) == after_action


def test_target_first_and_ability_first_group_the_same_complete_offers():
    battle, _player, _enemies, _rng = make_battle()
    eligibility = get_battle_eligibility(battle)
    enabled = tuple(offer.intent for offer in eligibility.offers if offer.enabled)

    selected_by_ability = next(
        intent
        for intent in enabled
        if intent.action is BattleIntentAction.MOVE
        and intent.move_key
        and intent.target_instance_id
    )
    selected_by_target = next(
        intent
        for intent in (
            candidate
            for offer in eligibility.offers
            if offer.enabled
            for candidate in (offer.intent,)
        )
        if intent.target_instance_id == selected_by_ability.target_instance_id
        and intent.move_key == selected_by_ability.move_key
    )

    assert selected_by_target == selected_by_ability
    assert submit_battle_intent(battle, selected_by_target).accepted


def test_legacy_and_complete_intents_share_passive_adjusted_move_eligibility():
    def configured_battle():
        battle, player, _enemies, _rng = make_battle(
            enemy_count=1,
            drifter_id="azhvielle",
        )
        player.gain_experience(1_000_000)
        player.purchase_advancement("azhvielle_p07")
        player.mana_resource.current = 5
        return battle, player

    complete_battle, complete_player = configured_battle()
    eligibility = get_battle_eligibility(complete_battle)
    target_id = combatant_instance_id(
        complete_battle,
        complete_battle.enemies[0],
    )
    complete_offer = next(
        offer
        for offer in eligibility.offers
        if offer.intent.action is BattleIntentAction.MOVE
        and offer.intent.move_key == "Gravemantle Rupture"
        and offer.intent.target_instance_id == target_id
    )
    assert complete_offer.enabled is True
    assert submit_battle_intent(complete_battle, complete_offer.intent).accepted
    assert complete_player.mana_resource.current == 0
    assert complete_battle.result_batch.events[0].resource_spent == 5

    battle, player = configured_battle()
    opening_batch = battle.result_batch
    battle.submit(ChooseAction(ActionIntent.ATTACK))
    legacy_move = next(
        option
        for option in battle.current_view().move_options
        if option.selection_key == "Gravemantle Rupture"
    )
    assert legacy_move.enabled is True

    battle.submit(ChooseMove("Gravemantle Rupture"))

    assert player.mana_resource.current == 0
    assert opening_batch is None
    assert battle.result_batch is None


def test_o3_ordered_result_batch_is_identity_bound_and_separate_from_display_log():
    player = PlayerState(create_drifter("branoc"))
    enemies = tuple(
        EnemyState(create_enemy_definition("goblin"))
        for _ in range(2)
    )
    session = BattlePresentationSession(max_entries=1)
    battle = Battle(
        player,
        enemies,
        ui=None,
        resolver=CombatResolver(rng=CountingRng()),
        rng=CountingRng(),
        presentation_session=session,
        capture_opening_results=True,
    )

    eligibility = get_battle_eligibility(battle)
    active_id = combatant_instance_id(battle, player)
    assert eligibility.initiative.current_actor_instance_id == active_id
    assert eligibility.initiative.order_instance_ids[0] == active_id
    assert eligibility.momentum_position == 5
    assert eligibility.momentum_enabled is True
    assert len(eligibility.combatant_states) == 3
    assert eligibility.combatant_states[0].instance_id == active_id
    opening_batch = battle.result_batch
    assert opening_batch is not None
    assert tuple(event.event_type for event in opening_batch.events) == (
        "encounter_start",
        "initiative",
    )

    target_id = combatant_instance_id(battle, enemies[1])
    offer = next(
        item
        for item in eligibility.offers
        if item.enabled
        and item.intent.action is BattleIntentAction.MOVE
        and item.intent.target_instance_id == target_id
    )
    operation_result = submit_battle_intent(battle, offer.intent)
    assert operation_result.accepted

    view = battle.current_view()
    batch = operation_result.result_batch
    assert batch.battle_id == eligibility.battle_id
    assert batch.batch_id != opening_batch.batch_id
    assert {event.event_id for event in batch.events}.isdisjoint(
        event.event_id for event in opening_batch.events
    )
    assert batch.action_revision == eligibility.revision
    assert len(batch.events) >= 3
    assert tuple(event.sequence for event in batch.events) == tuple(
        range(1, len(batch.events) + 1)
    )
    assert len({event.event_id for event in batch.events}) == len(batch.events)
    player_event = batch.events[0]
    assert player_event.actor_instance_id == active_id
    assert player_event.target_instance_id == target_id
    assert player_event.action_key == offer.intent.move_key
    assert any(
        change.combatant_instance_id == target_id
        and change.resource_type.value == "health"
        and change.amount < 0
        for change in player_event.resource_changes
    )
    assert any(
        change.combatant_instance_id == active_id
        and change.resource_type.value == "super"
        and change.amount > 0
        for change in player_event.resource_changes
    )
    assert len(view.log_entries) == 1
    assert len(batch.events) > len(view.log_entries)

    projected = project(batch)
    assert projected["events"][0]["target_instance_id"] == target_id
    projected_eligibility = project(get_battle_eligibility(battle))
    assert projected_eligibility["initiative"]["current_actor_instance_id"]
    assert projected_eligibility["combatant_states"][0]["instance_id"]
    session = type("BattleSession", (), {"active_battle": battle})()
    assert get_session_battle_result_batch(session) == batch

    next_eligibility = get_battle_eligibility(battle)
    next_offer = next(
        item
        for item in next_eligibility.offers
        if item.enabled and item.intent.action is BattleIntentAction.MOVE
    )
    next_result = submit_battle_intent(battle, next_offer.intent)
    assert next_result.accepted
    next_batch = next_result.result_batch
    assert next_batch.batch_id != batch.batch_id
    assert next_batch.events[0].sequence == 1
    assert all(event.event_id.startswith(next_batch.batch_id + ":") for event in next_batch.events)


def test_o3_combatant_projection_exposes_typed_status_and_active_effects():
    battle, player, _enemies, _rng = make_battle(drifter_id="azhvielle")
    battle.combat_state.activate_arcane_overcharge(player)
    battle.combat_state.activate_defend(player)
    battle.combat_state.apply_burn(battle.enemies[0], player)

    projection = get_battle_eligibility(battle).combatant_states[0]
    from app.combat.status_state import StatusKind

    assert projection.statuses == ("burn",)
    assert isinstance(projection.statuses[0], StatusKind)
    assert tuple(effect.kind for effect in projection.effects) == (
        "defending",
        "arcane_overcharge",
    )
    assert projection.mana_current == player.mana_resource.current
    assert projection.health_current == player.health.current


def test_o3_status_tick_batch_preserves_typed_outcome_and_instance_identity():
    battle, player, enemies, _rng = make_battle(enemy_count=1)
    enemy = enemies[0]
    battle.combat_state.apply_burn(player, enemy)
    enemy_id = combatant_instance_id(battle, enemy)

    eligibility = get_battle_eligibility(battle)
    defend = next(
        offer
        for offer in eligibility.offers
        if offer.intent.action is BattleIntentAction.DEFEND
    )
    result = submit_battle_intent(battle, defend.intent)

    assert result.accepted
    from app.combat.result import CombatOutcomeType

    tick = next(
        event
        for event in result.result_batch.events
        if any(
            outcome.outcome_type is CombatOutcomeType.BURN_TICK
            for outcome in event.outcomes
        )
    )
    assert tick.actor_instance_id == enemy_id
    assert tick.target_instance_id == enemy_id
    assert any(
        change.combatant_instance_id == enemy_id
        and change.resource_type.value == "health"
        and change.amount < 0
        for change in tick.resource_changes
    )


def test_o3_eligibility_distinguishes_disabled_neutral_momentum():
    battle, _player, _enemies, _rng = make_battle(momentum_enabled=False)

    eligibility = get_battle_eligibility(battle)

    assert eligibility.momentum_position == 5
    assert eligibility.momentum_enabled is False


def test_o3_result_batch_carries_typed_spell_effects_and_resource_changes():
    battle, player, _enemies, _rng = make_battle(
        enemy_count=1,
        drifter_id="azhvielle",
    )
    offer = next(
        item
        for item in get_battle_eligibility(battle).offers
        if item.enabled
        and item.intent.action is BattleIntentAction.MOVE
        and item.intent.move_key == "Gravemantle Rupture"
    )

    operation_result = submit_battle_intent(battle, offer.intent)
    assert operation_result.accepted

    from app.combat.result import CombatOutcomeType

    event = operation_result.result_batch.events[0]
    assert any(
        outcome.outcome_type is CombatOutcomeType.OVERCHARGE_GAINED
        for outcome in event.outcomes
    )
    assert any(
        change.combatant_instance_id == combatant_instance_id(battle, player)
        and change.resource_type.value == "mana"
        and change.amount == -6
        for change in event.resource_changes
    )
    projection = get_battle_eligibility(battle).combatant_states[0]
    assert any(effect.kind.value == "arcane_overcharge" for effect in projection.effects)


def test_o3_lightning_storm_result_preserves_authored_move_and_mana_spend():
    battle, player, enemies, _rng = make_battle(
        enemy_count=1,
        drifter_id="joruun",
    )
    target = enemies[0]
    battle.combat_state.apply_conductive(player, target)
    battle.combat_state.apply_turbulence(player, target)
    target_id = combatant_instance_id(battle, target)
    offer = _offer(
        get_battle_eligibility(battle),
        action=BattleIntentAction.MOVE,
        move_key="Lightning Palm",
        target_id=target_id,
        enabled=True,
    )
    mana_before = player.mana_resource.current

    result = submit_battle_intent(battle, offer.intent)

    assert result.accepted
    event = result.result_batch.events[0]
    assert event.action_key == "Lightning Palm"
    assert event.action_name == "Lightning Storm"
    assert event.action_content_id == "joruun_starting_lightning_palm"
    assert event.action_resource_type == "mana"
    assert event.resource_spent == 7
    assert any(
        change.combatant_instance_id == combatant_instance_id(battle, player)
        and change.resource_type.value == "mana"
        and change.amount == -7
        for change in event.resource_changes
    )
    assert player.mana_resource.current == mana_before - 7
    projected_event = project(event)
    assert projected_event["action_key"] == "Lightning Palm"
    assert projected_event["action_name"] == "Lightning Storm"
    assert projected_event["action_resource_type"] == "mana"


@pytest.mark.parametrize("case", ("battle", "revision", "actor", "move", "target"))
def test_invalid_complete_intents_do_not_mutate_battle(case):
    battle, _player, _enemies, rng = make_battle()
    offer = next(
        offer
        for offer in get_battle_eligibility(battle).offers
        if offer.enabled and offer.intent.action is BattleIntentAction.MOVE
    )
    intent = offer.intent
    if case == "battle":
        other, _other_player, _other_enemies, other_rng = make_battle(enemy_count=1)
        battle = other
        rng = other_rng
    elif case == "revision":
        intent = _copy_intent(intent, expected_revision=intent.expected_revision - 1)
    elif case == "actor":
        intent = _copy_intent(intent, actor_instance_id="foreign:actor")
    elif case == "move":
        intent = _copy_intent(intent, move_key="not-authored")
    elif case == "target":
        intent = _copy_intent(intent, target_instance_id="foreign:target")

    before = fingerprint(battle, rng)
    result = submit_battle_intent(battle, intent)

    assert not result.accepted
    assert result.rejection_reason in {
        "wrong_battle",
        "stale_revision",
        "wrong_actor",
        "invalid_intent",
    }
    assert fingerprint(battle, rng) == before


def test_battle_and_combatant_instance_ids_are_stable_and_retry_scoped():
    first, _player, _enemies, _rng = make_battle()
    first_eligibility = get_battle_eligibility(first)
    first_ids = tuple(item.instance_id for item in first_eligibility.combatants)
    assert first_ids
    assert all(
        item.instance_id.startswith(first_eligibility.battle_id + ":")
        for item in first_eligibility.combatants
    )
    assert len(first_ids) == len(set(first_ids))
    assert get_battle_eligibility(first).battle_id == first_eligibility.battle_id

    retry, _player, _enemies, _rng = make_battle()
    retry_eligibility = get_battle_eligibility(retry)
    retry_ids = tuple(item.instance_id for item in retry_eligibility.combatants)
    assert retry_eligibility.battle_id != first_eligibility.battle_id
    assert not set(first_ids) & set(retry_ids)


def test_combat_eligibility_exposes_canonical_content_and_move_identities():
    battle, player, enemies, _rng = make_battle(enemy_count=1)

    eligibility = get_battle_eligibility(battle)
    drifter = next(item for item in eligibility.combatants if item.side == "drifter")
    enemy = next(item for item in eligibility.combatants if item.side == "enemy")
    offer = next(
        item
        for item in eligibility.offers
        if item.intent.action is BattleIntentAction.MOVE
        and item.intent.move_key == "Crestgrave Reaping"
        and item.intent.target_instance_id == combatant_instance_id(battle, enemies[0])
    )

    assert drifter.instance_id == combatant_instance_id(battle, player)
    assert drifter.content_id == "branoc"
    assert enemy.instance_id == combatant_instance_id(battle, enemies[0])
    assert enemy.content_id == "goblin"
    assert offer.intent.move_key == "Crestgrave Reaping"
    assert offer.move_content_id == "branoc_starting_crestgrave_reaping"


@pytest.mark.parametrize("drifter_id", ("branoc", "azhvielle", "zhaivra", "joruun"))
def test_offers_expose_resource_class_for_starting_and_advancement_supers(drifter_id):
    battle, player, enemies, _rng = make_battle(
        enemy_count=1,
        drifter_id=drifter_id,
    )
    target_id = combatant_instance_id(battle, enemies[0])
    actor_id = combatant_instance_id(battle, player)
    starting_super = next(
        move for move in player.combat_moves
        if move.resource_type is ResourceType.SUPER
    )
    eligibility = get_battle_eligibility(battle)
    starting_moves = tuple(player.combat_moves)
    starting_offer = next(
        offer for offer in eligibility.offers
        if offer.intent.action is BattleIntentAction.MOVE
        and offer.intent.move_key == starting_super.name
        and offer.intent.target_instance_id == (
            actor_id if starting_super.target is TargetType.SELF else target_id
        )
    )
    ordinary_move = next(
        move for move in player.combat_moves
        if move.resource_type is not ResourceType.SUPER
    )
    ordinary_offer = next(
        offer for offer in eligibility.offers
        if offer.intent.action is BattleIntentAction.MOVE
        and offer.intent.move_key == ordinary_move.name
        and offer.intent.target_instance_id == (
            actor_id if ordinary_move.target is TargetType.SELF else target_id
        )
    )
    for move in starting_moves:
        matching_offers = tuple(
            offer for offer in eligibility.offers
            if offer.intent.action is BattleIntentAction.MOVE
            and offer.intent.move_key == move.name
        )
        assert matching_offers
        assert all(offer.resource_type is move.resource_type for offer in matching_offers)

    player.gain_experience(1_000_000)
    super_skill_id = f"{drifter_id}_a04"
    mana_skill_id = f"{drifter_id}_a02"
    player.purchase_advancement(mana_skill_id)
    player.equip_normal_move(mana_skill_id, slot=0)
    player.purchase_advancement(super_skill_id)
    mana_move = get_advancement_move(mana_skill_id)
    advancement_super = get_advancement_move(super_skill_id)
    learned_eligibility = get_battle_eligibility(battle)
    mana_offer = next(
        offer for offer in learned_eligibility.offers
        if offer.intent.action is BattleIntentAction.MOVE
        and offer.intent.move_key == mana_move.name
        and offer.intent.target_instance_id == (
            actor_id if mana_move.target is TargetType.SELF else target_id
        )
    )
    advancement_offer = next(
        offer for offer in learned_eligibility.offers
        if offer.intent.action is BattleIntentAction.MOVE
        and offer.intent.move_key == advancement_super.name
        and offer.intent.target_instance_id == (
            actor_id if advancement_super.target is TargetType.SELF else target_id
        )
    )

    assert starting_offer.resource_type is ResourceType.SUPER
    assert ordinary_offer.resource_type is ordinary_move.resource_type
    assert mana_offer.resource_type is ResourceType.MANA
    assert advancement_offer.resource_type is ResourceType.SUPER


def test_opening_result_batch_is_exposed_for_player_first_battle_and_reads_are_pure():
    battle, _player, _enemies, rng = make_battle(
        enemy_count=1,
        capture_opening_results=True,
    )
    before_queries = fingerprint(battle, rng)

    first = get_battle_eligibility(battle)
    second = get_battle_eligibility(battle)
    session = type("BattleSession", (), {"active_battle": battle})()
    batch = get_session_battle_result_batch(session)
    repeated_batch = get_session_battle_result_batch(session)

    assert batch is not None
    assert batch == repeated_batch
    assert batch.battle_id == first.battle_id
    assert batch.action_revision == 0
    assert tuple(event.sequence for event in batch.events) == (1, 2)
    assert tuple(event.event_type for event in batch.events) == (
        "encounter_start",
        "initiative",
    )
    assert all(event.event_id.startswith(batch.batch_id + ":") for event in batch.events)
    assert second.battle_id == first.battle_id
    assert fingerprint(battle, rng) == before_queries


def test_opening_result_capture_is_opt_in_for_legacy_battles():
    battle, _player, _enemies, _rng = make_battle(enemy_count=1)

    assert battle._result_capture_state is None
    assert not hasattr(battle, "_capture_opening_results")
    assert not hasattr(battle, "_opening_result_capture_state")
    assert get_session_battle_result_batch(
        type("BattleSession", (), {"active_battle": battle})()
    ) is None


def test_opening_result_batch_contains_enemy_first_action_with_stable_identities():
    class EnemyFirstRng(CountingRng):
        def randint(self, start, end):
            self.randint_calls.append((start, end))
            if len(self.randint_calls) == 1:
                return 2
            return start

    player = PlayerState(create_drifter("branoc"))
    enemy = EnemyState(create_enemy_definition("goblin"))
    rng = EnemyFirstRng()
    battle = Battle(
        player,
        (enemy,),
        ui=None,
        resolver=CombatResolver(rng=rng),
        rng=rng,
        capture_opening_results=True,
    )
    before_queries = fingerprint(battle, rng)

    first = get_battle_eligibility(battle)
    second = get_battle_eligibility(battle)
    session = type("BattleSession", (), {"active_battle": battle})()
    batch = get_session_battle_result_batch(session)
    repeated_batch = get_session_battle_result_batch(session)
    assert batch is not None
    enemy_id = combatant_instance_id(battle, enemy)
    player_id = combatant_instance_id(battle, player)
    enemy_action = next(
        event for event in batch.events
        if event.actor_instance_id == enemy_id and event.action_key is not None
    )

    assert len(batch.events) == 3
    assert batch.events[0].event_type == "encounter_start"
    assert batch.events[1].event_type == "initiative"
    assert enemy_action.target_instance_id == player_id
    assert enemy_action.event_id.startswith(batch.batch_id + ":")
    assert enemy_action.damage > 0
    assert batch == repeated_batch
    assert second.battle_id == first.battle_id
    assert fingerprint(battle, rng) == before_queries


def test_party_eligibility_tracks_the_current_actor_and_instance_targets():
    lead = PlayerState(get_drifter_spec("branoc").create_character())
    companion = PlayerState(get_drifter_spec("azhvielle").create_character())
    enemy = EnemyState(create_enemy_definition("goblin"))
    rng = CountingRng()
    battle = Battle(
        lead,
        (enemy,),
        ui=None,
        party=(companion,),
        resolver=CombatResolver(rng=rng),
        rng=rng,
    )

    first = get_battle_eligibility(battle)
    drifter_instances = tuple(
        item for item in first.combatants if item.side == "drifter"
    )
    active = next(item for item in drifter_instances if item.active)
    assert len(drifter_instances) == 2
    assert len({item.instance_id for item in first.combatants}) == 3
    assert active.instance_id == combatant_instance_id(battle, battle.player_state)
    move = next(
        offer
        for offer in first.offers
        if offer.enabled
        and offer.intent.action is BattleIntentAction.MOVE
        and offer.intent.target_instance_id == combatant_instance_id(battle, enemy)
    )

    assert submit_battle_intent(battle, move.intent).accepted
    next_actor = get_battle_eligibility(battle)

    assert next_actor.action_opportunity
    assert next_actor.revision == first.revision + 1
    assert next_actor.actor_instance_id != active.instance_id


def test_enemy_result_events_expose_stable_authored_move_identity():
    battle, _player, enemies, _rng = make_battle(enemy_count=1)
    eligibility = get_battle_eligibility(battle)
    defend = _offer(eligibility, action=BattleIntentAction.DEFEND, enabled=True)

    result = submit_battle_intent(battle, defend.intent)

    assert result.accepted
    enemy_event = next(
        event for event in result.result_batch.events
        if event.actor_instance_id == combatant_instance_id(battle, enemies[0])
        and event.action_key is not None
    )
    assert enemy_event.action_key == "slash"
    assert enemy_event.action_content_id == "enemy_goblin_move_slash"


def test_unaffordable_move_is_reported_and_rejected_without_mutation():
    battle, player, _enemies, rng = make_battle(drifter_id="azhvielle", enemy_count=1)
    player.mana_resource.restore(player.mana_resource.maximum)
    player.mana_resource.spend(player.mana_resource.current)
    eligibility = get_battle_eligibility(battle)
    offer = next(
        offer
        for offer in eligibility.offers
        if offer.intent.action is BattleIntentAction.MOVE
        and not offer.enabled
        and offer.disabled_reason in {"insufficient_mana", "insufficient_resource"}
    )
    before = fingerprint(battle, rng)

    result = submit_battle_intent(battle, offer.intent)

    assert not result.accepted
    assert result.rejection_reason == offer.disabled_reason
    assert fingerprint(battle, rng) == before


def test_complete_defend_and_heal_intents_use_existing_combat_resolution():
    battle, player, _enemies, _rng = make_battle(enemy_count=1)
    defend_offer = _offer(
        get_battle_eligibility(battle),
        action=BattleIntentAction.DEFEND,
        enabled=True,
    )
    assert submit_battle_intent(battle, defend_offer.intent).accepted
    assert any(
        entry.event_type.value == "defend"
        for entry in battle.presentation_session.entries
    )

    battle, player, _enemies, _rng = make_battle(enemy_count=1)
    player.health.take_damage(5)
    before = player.health.current
    heal_offer = _offer(
        get_battle_eligibility(battle),
        action=BattleIntentAction.HEAL,
        enabled=True,
    )
    assert submit_battle_intent(battle, heal_offer.intent).accepted
    assert player.health.current > before
    assert battle.combat_state.heal_cooldown_remaining(player) == 3


def test_super_and_inventory_intents_preserve_resource_and_payload_rules():
    battle, player, _enemies, _rng = make_battle(
        drifter_id="zhaivra",
        enemy_count=1,
    )
    player.super_resource.gain(player.super_resource.maximum)
    eligibility = get_battle_eligibility(battle)
    assert eligibility.super_activation_offered
    super_offer = next(
        offer
        for offer in eligibility.offers
        if offer.enabled
        and offer.intent.action is BattleIntentAction.MOVE
        and next(
            move
            for move in player.combat_moves
            if move.name == offer.intent.move_key
        ).resource_type.value == "super"
    )
    super_before = player.super_resource.current
    assert battle.current_view().super_meter.activation_offered
    assert submit_battle_intent(battle, super_offer.intent).accepted
    assert player.super_resource.current < super_before

    battle, player, _enemies, _rng = make_battle(
        drifter_id="zhaivra",
        enemy_count=1,
    )
    inventory_offer = _offer(
        get_battle_eligibility(battle),
        action=BattleIntentAction.INVENTORY,
        enabled=True,
    )
    inventory_before = player.character_run_state.snapshot()["inventory"]
    assert submit_battle_intent(battle, inventory_offer.intent).accepted
    assert player.character_run_state.prepared_infusion() is not None
    assert player.character_run_state.snapshot()["inventory"] != inventory_before


def test_super_moves_remain_separately_gated_by_activation_offer():
    battle, player, _enemies, rng = make_battle(
        drifter_id="zhaivra",
        enemy_count=1,
    )
    super_move = next(
        move for move in player.combat_moves
        if move.resource_type.value == "super"
    )
    eligibility = get_battle_eligibility(battle)
    assert not eligibility.super_activation_offered
    offer = next(
        item for item in eligibility.offers
        if item.intent.move_key == super_move.name
    )
    assert not offer.enabled
    assert offer.disabled_reason == "super_unavailable"
    before = fingerprint(battle, rng)

    result = submit_battle_intent(battle, offer.intent)

    assert not result.accepted
    assert result.rejection_reason == "super_unavailable"
    assert fingerprint(battle, rng) == before


def test_potion_intent_uses_party_state_and_exact_battle_scoped_target():
    lead = PlayerState(get_drifter_spec("branoc").create_character())
    companion = PlayerState(get_drifter_spec("azhvielle").create_character())
    party = PartyState()
    lead.add_gold(65)
    assert party.arrive_at_hub(lead)
    assert party.recruit_companion(lead, companion)
    party.add_shared_items({"healing_potion": 1, "mana_potion": 1})
    assert party.load_carried_supplies({"healing_potion": 1, "mana_potion": 1})
    assert party.begin_outing()
    lead.health.take_damage(10)
    enemy = EnemyState(create_enemy_definition("goblin"))
    rng = CountingRng()
    battle = Battle(
        lead,
        (enemy,),
        ui=None,
        resolver=CombatResolver(rng=rng),
        rng=rng,
        party=(companion,),
        party_state=party,
    )
    target_id = combatant_instance_id(battle, lead)
    offer = _offer(
        get_battle_eligibility(battle),
        action=BattleIntentAction.POTION,
        target_id=target_id,
        enabled=True,
    )
    before = lead.health.current

    result = submit_battle_intent(battle, offer.intent)

    assert result.accepted
    assert lead.health.current > before
    assert party.carried_items == {"mana_potion": 1}

    companion.mana_resource.spend(companion.mana_resource.current)
    mana_eligibility = get_battle_eligibility(battle)
    mana_target_id = combatant_instance_id(battle, companion)
    mana_offer = _offer(
        mana_eligibility,
        action=BattleIntentAction.POTION,
        target_id=mana_target_id,
        enabled=True,
    )
    mana_before = companion.mana_resource.current

    mana_result = submit_battle_intent(battle, mana_offer.intent)

    assert mana_result.accepted
    assert companion.mana_resource.current > mana_before
    assert party.carried_items == {}


def test_escape_intent_remains_smoke_bomb_gated_and_consumes_once():
    lead = PlayerState(get_drifter_spec("branoc").create_character())
    party = PartyState()
    lead.add_gold(65)
    assert party.arrive_at_hub(lead)
    assert party.recruit_companion(
        lead,
        PlayerState(get_drifter_spec("azhvielle").create_character()),
    )
    party.add_shared_items({"smoke_bomb": 1})
    assert party.load_carried_supplies({"smoke_bomb": 1})
    assert party.begin_outing()
    enemy = EnemyState(create_enemy_definition("goblin"))
    battle = Battle(
        lead,
        (enemy,),
        ui=None,
        party=(party.companions[0],),
        party_state=party,
        smoke_escape_allowed=True,
        rng=CountingRng(),
    )
    offer = _offer(
        get_battle_eligibility(battle),
        action=BattleIntentAction.ESCAPE,
        enabled=True,
    )

    assert submit_battle_intent(battle, offer.intent).accepted
    assert battle.winner == "escaped"
    assert party.carried_items == {}


def test_escape_intent_notifies_environmental_hazards_once():
    class Hazard:
        def __init__(self):
            self.observed_actions = 0

        def announce(self, _presentation_session, record_event=None):
            pass

        def observe_player_action(self):
            self.observed_actions += 1

        def resolve_before_enemy_action(self, **_kwargs):
            return False

    lead = PlayerState(get_drifter_spec("branoc").create_character())
    party = PartyState()
    lead.add_gold(65)
    assert party.arrive_at_hub(lead)
    assert party.recruit_companion(
        lead,
        PlayerState(get_drifter_spec("azhvielle").create_character()),
    )
    party.add_shared_items({"smoke_bomb": 1})
    assert party.load_carried_supplies({"smoke_bomb": 1})
    assert party.begin_outing()
    hazard = Hazard()
    battle = Battle(
        lead,
        EnemyState(create_enemy_definition("goblin")),
        ui=None,
        party_state=party,
        smoke_escape_allowed=True,
        environmental_hazards=(hazard,),
        rng=CountingRng(),
    )
    offer = _offer(
        get_battle_eligibility(battle),
        action=BattleIntentAction.ESCAPE,
        enabled=True,
    )

    assert submit_battle_intent(battle, offer.intent).accepted

    assert hazard.observed_actions == 1


def test_intent_contract_rejects_incomplete_or_mistyped_fields():
    with pytest.raises(ValueError):
        BattleIntent(
            battle_id="battle-1",
            expected_revision=1,
            actor_instance_id="battle-1:drifter:branoc",
            action=BattleIntentAction.MOVE,
        )
    with pytest.raises(TypeError):
        BattleIntent(
            battle_id="battle-1",
            expected_revision=True,
            actor_instance_id="battle-1:drifter:branoc",
            action=BattleIntentAction.DEFEND,
        )


def test_session_operation_settles_a_completed_battle_only_once():
    battle, player, enemies, _rng = make_battle(enemy_count=1)
    player.character.strength = 100
    enemies[0].health.current = 1
    eligibility = get_battle_eligibility(battle)
    offer = next(
        item
        for item in eligibility.offers
        if item.enabled
        and item.intent.action is BattleIntentAction.MOVE
        and item.intent.target_instance_id.endswith(":enemy:1")
    )

    class SessionBoundary:
        def __init__(self):
            self.active_battle = battle
            self._battle_settlement_pending = False
            self.settlement_attempts = 0

        def settle_completed_battle(self):
            self.settlement_attempts += 1

    session = SessionBoundary()
    result = submit_session_battle_intent(session, offer.intent)
    duplicate = submit_session_battle_intent(session, offer.intent)

    assert result.accepted
    assert battle.is_complete
    assert not duplicate.accepted
    assert session.settlement_attempts == 1
