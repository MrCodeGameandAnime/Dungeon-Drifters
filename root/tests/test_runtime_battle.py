import pytest

from app.combat.battle import Battle
from app.combat.move import TargetType
from app.combat.resolver import CombatResolver
from app.combat.result import MoveResult
from app.content.catalog import create_drifter, create_enemy_definition, get_drifter_spec
from app.enemies.state import EnemyState
from app.player.inventory_action import InventoryActionResolver
from app.player.player_state import PlayerState
from app.player.character_run_state import PreparedPayloadId, RunItemId
from app.player.run_items import InventoryCommand
from app.presentation.battle_models import ActionIntent, InteractionPhase
from app.ui.battle_ui import (
    ChooseAction,
    ChooseInventoryCommand,
    ChooseInventoryCompanion,
    ChooseInventoryItem,
    ChooseMove,
    ChooseTarget,
    ConfirmInventoryUse,
    GoBack,
)


class DeterministicRng:
    def __init__(self, initiative=1):
        self.initiative = initiative
        self.randint_calls = []
        self.choice_calls = []

    def randint(self, start, end):
        self.randint_calls.append((start, end))
        return self.initiative if (start, end) == (1, 2) else 1

    def choice(self, options):
        options = tuple(options)
        self.choice_calls.append(options)
        return options[0]


class AlwaysOneRng(DeterministicRng):
    def randint(self, start, end):
        self.randint_calls.append((start, end))
        return self.initiative if (start, end) == (1, 2) else 1


class PassiveResolver:
    def __init__(self, *, lethal=False):
        self.calls = []
        self.lethal = lethal

    def resolve_move(
        self,
        actor,
        target,
        move_name,
        *,
        combat_state=None,
        character_run_state=None,
    ):
        del combat_state, character_run_state
        self.calls.append((actor, target, move_name))
        damage = target.health.current if self.lethal and target is not actor else 0
        if damage:
            target.health.take_damage(damage)
        return MoveResult(
            accepted=True,
            hit=True,
            move_name=move_name,
            resource_spent=0,
            damage=damage,
            healing=0,
            statuses_applied=(),
            reason=None,
        )

    def resolve_heal(self, actor, *, combat_state=None):
        del actor, combat_state
        return MoveResult(
            accepted=True,
            hit=True,
            move_name="Heal",
            resource_spent=0,
            damage=0,
            healing=0,
            statuses_applied=(),
            reason=None,
        )

    def resolve_defend(self, actor, combat_state):
        del actor, combat_state
        return MoveResult(
            accepted=True,
            hit=True,
            move_name="Defend",
            resource_spent=0,
            damage=0,
            healing=0,
            statuses_applied=(),
            reason=None,
        )


class PlayerOnlyResolver(CombatResolver):
    def resolve_move(
        self,
        actor,
        target,
        move_name,
        *,
        combat_state=None,
        character_run_state=None,
    ):
        if hasattr(actor, "archetype_id"):
            return MoveResult(
                accepted=True,
                hit=True,
                move_name=move_name,
                resource_spent=0,
                damage=0,
                healing=0,
                statuses_applied=(),
                reason=None,
            )
        return super().resolve_move(
            actor,
            target,
            move_name,
            combat_state=combat_state,
            character_run_state=character_run_state,
        )

def make_battle(*, enemies=1, initiative=1, resolver=None):
    player = PlayerState(create_drifter("branoc"))
    enemy_states = tuple(
        EnemyState(create_enemy_definition("goblin")) for _ in range(enemies)
    )
    battle = Battle(
        player,
        enemy_states[0] if enemies == 1 else enemy_states,
        ui=None,
        resolver=resolver or PassiveResolver(),
        rng=DeterministicRng(initiative),
    )
    return battle, player, enemy_states


def battle_lifecycle_fingerprint(battle):
    combatants = battle.party_states + battle.enemies
    status_state = battle.combat_state._status_state
    status_names = (
        "_burns",
        "_poisons",
        "_conductive_statuses",
        "_turbulence_statuses",
        "_stuns",
        "_frost_charges",
        "_frozen",
        "_frostbites",
    )
    statuses = tuple(
        (
            name,
            tuple(
                (
                    id(status.source),
                    id(status.target),
                    getattr(status, "remaining_ticks", None),
                    getattr(status, "damage_per_tick", None),
                    getattr(status, "charge_count", None),
                )
                for status in getattr(status_state, name)
            ),
        )
        for name in status_names
    )
    sequence = getattr(battle, "_party_turn_sequence", None)
    return (
        tuple(
            (
                member.health.current,
                getattr(getattr(member, "mana_resource", None), "current", None),
                getattr(getattr(member, "super_resource", None), "current", None),
            )
            for member in combatants
        ),
        battle.combat_state.turn_count,
        battle.combat_state.momentum.position,
        battle.combat_state.momentum.enabled,
        statuses,
        tuple(id(actor) for actor in sequence.actors) if sequence else (),
        id(sequence.current_actor) if sequence and sequence.current_actor else None,
        battle.active_player_id,
        battle._player_side_turn,
        battle._turn_start_actor,
        battle.interaction_phase,
        battle._selected_move_key,
        battle._originating_move_phase,
        battle._selected_inventory_item_id,
        battle._selected_inventory_companion_id,
        battle._selected_healing_item_id,
        tuple(battle.presentation_session.entries),
        tuple(battle.rng.randint_calls),
        tuple(battle.rng.choice_calls),
        battle.is_complete,
        battle.winner,
    )


def first_enemy_move(battle):
    return next(
        move for move in battle.player.combat_moves if move.target is TargetType.ENEMY
    )


def test_step_driven_battle_never_needs_a_ui_and_current_view_is_stable():
    battle, _player, _enemies = make_battle()

    first = battle.current_view()
    rng_calls = tuple(battle.rng.randint_calls)
    second = battle.current_view()

    assert first.interaction_phase is InteractionPhase.ACTIONS
    assert second == first
    assert tuple(battle.rng.randint_calls) == rng_calls == ((1, 2),)


def test_step_driven_battle_preserves_navigation_and_stops_at_target_selection():
    battle, _player, enemies = make_battle(enemies=2)
    move = first_enemy_move(battle)

    view = battle.submit(ChooseAction(ActionIntent.ATTACK))
    assert view.interaction_phase is InteractionPhase.REGULAR_MOVES

    view = battle.submit(ChooseMove(move.name))
    assert view.interaction_phase is InteractionPhase.TARGETS
    assert tuple(option.target_id for option in view.target_options) == (
        "enemy_1",
        "enemy_2",
    )

    view = battle.submit(GoBack())
    assert view.interaction_phase is InteractionPhase.REGULAR_MOVES
    assert battle.resolver.calls == []

    view = battle.submit(ChooseMove(move.name))
    view = battle.submit(ChooseTarget("enemy_2"))
    assert view.interaction_phase is InteractionPhase.ACTIONS
    assert battle.resolver.calls[0][1] is enemies[1]
    assert len(battle.rng.choice_calls) == 2


def test_step_driven_battle_rejects_invalid_input_without_advancing():
    battle, player, _enemies = make_battle()
    before_turn = battle.combat_state.turn_count
    before_health = player.health.current

    view = battle.submit(ChooseTarget("unknown"))

    assert view.interaction_phase is InteractionPhase.ACTIONS
    assert battle.combat_state.turn_count == before_turn
    assert player.health.current == before_health
    assert battle.resolver.calls == []


def test_enemy_first_initiative_is_automatic_before_first_view():
    resolver = PassiveResolver()
    battle, _player, _enemies = make_battle(initiative=2, resolver=resolver)

    view = battle.current_view()

    assert view.interaction_phase is InteractionPhase.ACTIONS
    assert len(resolver.calls) == 1
    assert len(battle.rng.choice_calls) == 1
    assert battle.rng.randint_calls == [(1, 2)]


def test_deferred_battle_view_is_pure_until_explicit_initialization():
    resolver = PassiveResolver()
    player = PlayerState(create_drifter("branoc"))
    enemy = EnemyState(create_enemy_definition("goblin"))
    rng = DeterministicRng(initiative=2)
    battle = Battle(
        player,
        enemy,
        ui=None,
        resolver=resolver,
        rng=rng,
        defer_start=True,
    )
    before_health = (player.health.current, enemy.health.current)
    before_log = tuple(battle.presentation_session.entries)

    with pytest.raises(RuntimeError, match="initialize"):
        battle.current_view()
    with pytest.raises(RuntimeError, match="initialize"):
        battle.current_view()

    assert battle._started is False
    assert (player.health.current, enemy.health.current) == before_health
    assert tuple(battle.presentation_session.entries) == before_log
    assert rng.randint_calls == []
    assert rng.choice_calls == []
    assert resolver.calls == []

    initialized = battle.initialize()
    repeated = battle.initialize()

    assert initialized == repeated
    assert initialized.interaction_phase is InteractionPhase.ACTIONS
    assert len(resolver.calls) == 1
    assert len(rng.choice_calls) == 1
    assert rng.randint_calls == [(1, 2)]


def test_advance_before_initialization_is_rejected_without_mutation():
    player = PlayerState(create_drifter("branoc"))
    enemy = EnemyState(create_enemy_definition("goblin"))
    rng = DeterministicRng(initiative=2)
    battle = Battle(
        player,
        enemy,
        ui=None,
        rng=rng,
        defer_start=True,
    )
    before = battle_lifecycle_fingerprint(battle)

    with pytest.raises(RuntimeError, match="initialized"):
        battle.advance()

    assert battle_lifecycle_fingerprint(battle) == before


def test_constructor_and_first_submit_initialization_remain_compatible():
    eager_player = PlayerState(create_drifter("branoc"))
    eager_enemy = EnemyState(create_enemy_definition("goblin"))
    eager_rng = DeterministicRng()
    eager = Battle(eager_player, eager_enemy, ui=None, rng=eager_rng)

    assert eager.is_initialized
    assert eager_rng.randint_calls == [(1, 2)]
    eager.initialize()
    assert eager_rng.randint_calls == [(1, 2)]

    deferred_player = PlayerState(create_drifter("branoc"))
    deferred_enemy = EnemyState(create_enemy_definition("goblin"))
    deferred_rng = DeterministicRng()
    deferred = Battle(
        deferred_player,
        deferred_enemy,
        ui=None,
        resolver=PassiveResolver(),
        rng=deferred_rng,
        defer_start=True,
    )

    assert not deferred.is_initialized
    result = deferred.submit(ChooseAction(ActionIntent.DEFEND))

    assert deferred.is_initialized
    assert result.interaction_phase is InteractionPhase.ACTIONS
    assert deferred_rng.randint_calls == [(1, 2)]


def pending_input_battle(phase):
    if phase in {"inventory", "inventory_item", "inventory_inspect", "inventory_combination", "inventory_confirmation"}:
        player = PlayerState(create_drifter("zhaivra"))
        enemy = EnemyState(create_enemy_definition("goblin"))
        battle = Battle(
            player,
            enemy,
            ui=None,
            resolver=PassiveResolver(),
            rng=DeterministicRng(),
        )
        battle.submit(ChooseAction(ActionIntent.ITEMS))
        if phase != "inventory":
            battle.submit(ChooseInventoryItem("ember_shard"))
        if phase in {"inventory_inspect", "inventory_combination", "inventory_confirmation"}:
            command = (
                InventoryCommand.INSPECT
                if phase == "inventory_inspect"
                else InventoryCommand.USE
            )
            battle.submit(ChooseInventoryCommand(command))
        if phase == "inventory_confirmation":
            battle.submit(ChooseInventoryCompanion("deep_coal"))
        return battle

    battle, _player, _enemies = make_battle(
        enemies=2 if phase == "targets" else 1,
    )
    if phase in {"regular_moves", "targets"}:
        battle.submit(ChooseAction(ActionIntent.ATTACK))
    if phase == "targets":
        battle.submit(ChooseMove(first_enemy_move(battle).name))
    return battle


@pytest.mark.parametrize(
    "phase",
    (
        "actions",
        "regular_moves",
        "targets",
        "inventory",
        "inventory_item",
        "inventory_inspect",
        "inventory_combination",
        "inventory_confirmation",
    ),
)
def test_advance_while_awaiting_single_character_input_is_inert(phase):
    battle = pending_input_battle(phase)
    first_view = battle.current_view()
    assert first_view.interaction_phase.value == phase
    before = battle_lifecycle_fingerprint(battle)

    for _ in range(3):
        assert battle.current_view() == first_view

    assert battle_lifecycle_fingerprint(battle) == before

    for _ in range(3):
        assert battle.advance() == battle.current_view()

    assert battle_lifecycle_fingerprint(battle) == before


def test_advance_while_party_member_is_awaiting_input_is_inert():
    lead = PlayerState(get_drifter_spec("branoc").create_character())
    companion = PlayerState(get_drifter_spec("azhvielle").create_character())
    lead.character.dexterity = 100
    companion.character.dexterity = 90
    enemies = tuple(
        EnemyState(create_enemy_definition("goblin")) for _ in range(2)
    )
    rng = DeterministicRng()
    battle = Battle(
        lead,
        enemies,
        ui=None,
        party=(companion,),
        resolver=PassiveResolver(),
        rng=rng,
    )
    assert battle._is_party_member(battle._party_turn_sequence.current_actor)
    assert battle.current_view().interaction_phase is InteractionPhase.ACTIONS
    before = battle_lifecycle_fingerprint(battle)

    for _ in range(3):
        battle.advance()

    assert battle_lifecycle_fingerprint(battle) == before


def test_advance_does_not_repeat_start_turn_status_processing():
    player = PlayerState(create_drifter("branoc"))
    enemy = EnemyState(create_enemy_definition("goblin"))
    rng = DeterministicRng(initiative=1)
    battle = Battle(
        player,
        enemy,
        ui=None,
        rng=rng,
        defer_start=True,
    )
    battle.combat_state.apply_poison(enemy, player)
    health_before_start = player.health.current

    first_view = battle.initialize()
    assert first_view.interaction_phase is InteractionPhase.ACTIONS
    assert player.health.current < health_before_start
    after_start = battle_lifecycle_fingerprint(battle)

    for _ in range(3):
        battle.advance()

    assert battle_lifecycle_fingerprint(battle) == after_start


def test_advance_after_completion_returns_the_final_view_without_mutation():
    battle, _player, _enemies = make_battle()
    final_view = battle._finish("enemy")
    before = battle_lifecycle_fingerprint(battle)

    for _ in range(3):
        assert battle.advance() is final_view

    assert battle_lifecycle_fingerprint(battle) == before


def test_invalid_submission_consumes_no_additional_rng():
    battle, _player, _enemies = make_battle()
    battle.current_view()
    before = (tuple(battle.rng.randint_calls), tuple(battle.rng.choice_calls))

    battle.submit(ChooseTarget("unknown"))

    assert (tuple(battle.rng.randint_calls), tuple(battle.rng.choice_calls)) == before


def test_step_driven_battle_can_navigate_live_inventory():
    battle, _player, _enemies = make_battle()

    view = battle.submit(ChooseAction(ActionIntent.ITEMS))
    assert view.interaction_phase is InteractionPhase.INVENTORY

    view = battle.submit(GoBack())
    assert view.interaction_phase is InteractionPhase.ACTIONS


def test_step_driven_battle_accepts_a_live_inventory_action():
    player = PlayerState(create_drifter("zhaivra"))
    battle = Battle(
        player,
        EnemyState(create_enemy_definition("goblin")),
        ui=None,
        resolver=PassiveResolver(),
        rng=DeterministicRng(),
    )

    view = battle.submit(ChooseAction(ActionIntent.ITEMS))
    view = battle.submit(ChooseInventoryItem("ember_shard"))
    assert view.interaction_phase is InteractionPhase.INVENTORY_ITEM
    view = battle.submit(ChooseInventoryCommand(InventoryCommand.USE))
    view = battle.submit(ChooseInventoryCompanion("deep_coal"))
    assert view.interaction_phase is InteractionPhase.INVENTORY_CONFIRMATION
    view = battle.submit(ConfirmInventoryUse(True))

    assert view.interaction_phase is InteractionPhase.ACTIONS
    assert player.character_run_state.item_quantity(RunItemId.EMBER_SHARD) == 0
    assert player.character_run_state.item_quantity(RunItemId.DEEP_COAL) == 0
    assert player.character_run_state.payload_prepared(
        PreparedPayloadId.INFUSED_BARB
    ) is True


def test_enemy_first_step_driven_battle_can_complete_defeat_without_input():
    battle, player, _enemies = make_battle(
        initiative=2,
        resolver=PassiveResolver(lethal=True),
    )

    final = battle.current_view()

    assert battle.is_complete is True
    assert battle.winner == "enemy"
    assert final.interaction_phase is InteractionPhase.COMPLETE
    assert player.health.current == 0


def submit_move(battle, move_name, target_id=None):
    view = battle.submit(ChooseAction(ActionIntent.ATTACK))
    assert view.interaction_phase is InteractionPhase.REGULAR_MOVES
    view = battle.submit(ChooseMove(move_name))
    if view.interaction_phase is InteractionPhase.TARGETS:
        assert target_id is not None
        view = battle.submit(ChooseTarget(target_id))
    return view


def test_step_driven_battle_covers_branoc_brace_and_follow_up():
    player = PlayerState(create_drifter("branoc"))
    rng = AlwaysOneRng()
    battle = Battle(
        player,
        EnemyState(create_enemy_definition("goblin")),
        ui=None,
        resolver=PlayerOnlyResolver(rng=rng),
        rng=rng,
    )

    mana_before = player.mana_resource.current
    submit_move(battle, "Brace")
    assert player.mana_resource.current == mana_before - 5
    assert battle.combat_state.brace_follow_up_damage_bonus_percent(
        player,
        "heavy_attack",
    ) > 0

    submit_move(battle, "Ironwake Dismemberment")
    assert battle.combat_state.brace_follow_up_damage_bonus_percent(
        player,
        "heavy_attack",
    ) == 0


def test_step_driven_battle_covers_azhvielle_gravemantle():
    player = PlayerState(create_drifter("azhvielle"))
    enemy = EnemyState(create_enemy_definition("goblin"))
    rng = AlwaysOneRng()
    battle = Battle(
        player,
        enemy,
        ui=None,
        resolver=CombatResolver(rng=rng),
        rng=rng,
    )

    submit_move(battle, "Gravemantle Rupture")

    assert battle.combat_state.gravemantle_break_active(enemy)
    assert battle.combat_state.arcane_overcharge_active(player)


def test_step_driven_battle_covers_zhaivra_infusion():
    player = PlayerState(create_drifter("zhaivra"))
    preparation = InventoryActionResolver().resolve(
        "prepare_fire_infusion",
        player.character_run_state,
    )
    assert preparation.accepted
    enemy = EnemyState(create_enemy_definition("goblin"))
    rng = AlwaysOneRng()
    battle = Battle(
        player,
        enemy,
        ui=None,
        resolver=CombatResolver(rng=rng),
        rng=rng,
    )

    submit_move(battle, "Infused Barb")

    assert battle.combat_state.burn_active(enemy)
    assert player.character_run_state.prepared_infusion() is None


def test_step_driven_battle_covers_joruun_targeted_lightning_setup():
    player = PlayerState(create_drifter("joruun"))
    first = EnemyState(create_enemy_definition("goblin"))
    second = EnemyState(create_enemy_definition("goblin"))
    rng = AlwaysOneRng()
    battle = Battle(
        player,
        (first, second),
        ui=None,
        resolver=CombatResolver(rng=rng),
        rng=rng,
    )

    submit_move(battle, "Hydro Whip", "enemy_1")
    submit_move(battle, "Tempest Surge", "enemy_1")
    view = submit_move(battle, "Lightning Palm", "enemy_2")

    assert view.interaction_phase is InteractionPhase.ACTIONS
    assert battle.combat_state.conductive_active(player, first)
    assert battle.combat_state.turbulence_active(player, first)
    assert not battle.combat_state.conductive_active(player, second)
    assert not battle.combat_state.turbulence_active(player, second)


def test_step_driven_battle_finishes_with_one_inactive_final_view():
    resolver = PassiveResolver(lethal=True)
    battle, _player, enemies = make_battle(resolver=resolver)
    move = first_enemy_move(battle)

    battle.current_view()
    battle.submit(ChooseAction(ActionIntent.ATTACK))
    battle.submit(ChooseMove(move.name))
    final = battle.submit(ChooseTarget("enemy_1"))

    assert battle.is_complete is True
    assert battle.winner == "player"
    assert final.interaction_phase is InteractionPhase.COMPLETE
    assert final is battle.current_view()
    assert final.action_options == ()
    assert final.move_options == ()
    assert final.target_options == ()
    assert enemies[0].health.current == 0
    assert battle.submit(ChooseAction(ActionIntent.ATTACK)) is final


def test_battle_configuration_is_transient_and_independent_per_instance():
    player = PlayerState(create_drifter("branoc"))
    first_enemy = EnemyState(create_enemy_definition("goblin"))
    second_enemy = EnemyState(create_enemy_definition("goblin"))
    configured = Battle(
        player,
        first_enemy,
        defer_start=True,
        enemy_damage_retained_percent=65,
        momentum_enabled=False,
    )
    canonical = Battle(
        PlayerState(create_drifter("branoc")),
        second_enemy,
        defer_start=True,
    )

    assert configured.combat_state.enemy_damage_retained_percent == 65
    assert configured.combat_state.momentum.enabled is False
    assert canonical.combat_state.enemy_damage_retained_percent == 100
    assert canonical.combat_state.momentum.enabled is True
    assert configured.combat_state.momentum is not canonical.combat_state.momentum
