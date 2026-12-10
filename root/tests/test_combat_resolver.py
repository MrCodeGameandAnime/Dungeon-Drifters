import builtins
import inspect
import pytest

from app.content.catalog import create_drifter
from app.enemies.definition import Enemy, EnemyBehavior, EnemyCapability, EnemyRank, EnemyRole
from app.content.catalog import create_enemy_definition
from app.enemies.state import EnemyState
from app.combat.combat_state import CombatState
from app.combat.move import (
    DamageComponent,
    DamageComponentIdentity,
    DamageDefenseClass,
    DamageType,
    Move,
    MoveKind,
    ResourceType,
    ScalingAttribute,
    TargetType,
)
from app.combat.resolver import CombatResolver
from app.combat.passive_effect import PassiveCombatEffect, PassiveEffectKind
from app.combat.result import CombatOutcomeType
from app.player.character_run_state import (
    FIRE_INFUSION_REQUIREMENTS,
    InfusionKind,
    PreparedPayloadId,
)
from app.player.player_state import PlayerState
from tests.combat_test_support import RecordedRng


class ScriptedRng:
    def __init__(self, *rolls):
        self.rolls = list(rolls)
        self.calls = []

    def randint(self, start, end):
        self.calls.append((start, end))
        if self.rolls:
            return self.rolls.pop(0)
        return end


class SimpleCombatant:
    def __init__(
            self,
            moves=(),
            generates_super=True,
            can_defend=False,
            effective_stats=None,
            defend_reductions=None,
            damage_resistances=(),
            damage_weaknesses=()):
        self.display_name = "Simple"
        self.health = PlayerState(create_drifter("branoc")).health
        self.mana_resource = PlayerState(create_drifter("branoc")).mana_resource
        self.super_resource = PlayerState(create_drifter("branoc")).super_resource
        self.generates_super = generates_super
        self.can_defend = can_defend
        self._combat_moves = tuple(moves)
        self._effective_stats = effective_stats or {
            "constitution": 8,
            "spirit": 8,
            "intelligence": 8,
            "strength": 8,
            "dexterity": 8,
            "intuition": 8,
        }
        self._defend_reductions = defend_reductions or {}
        self.damage_resistances = tuple(damage_resistances)
        self.damage_weaknesses = tuple(damage_weaknesses)

    @property
    def combat_moves(self):
        return self._combat_moves

    def effective_stat(self, name):
        return self._effective_stats[name]

    def defend_reduction_percent(self, damage_type):
        return self._defend_reductions.get(damage_type, 0)

    def is_alive(self):
        return self.health.is_alive()


class SimpleEnemyCombatant(SimpleCombatant):
    archetype_id = "simple_enemy"
    tier = 0


def make_move(
        name="test move",
        kind=MoveKind.DAMAGE,
        resource_type=ResourceType.NONE,
        resource_cost=0,
        power=10,
        scales_with=(ScalingAttribute.STRENGTH,),
        accuracy=100,
        target=TargetType.ENEMY,
        damage_type=DamageType.PHYSICAL,
        mechanic=None,
        damage_components=()):
    return Move(
        name=name,
        kind=kind,
        resource_type=resource_type,
        resource_cost=resource_cost,
        power=power,
        scales_with=scales_with,
        accuracy=accuracy,
        target=target,
        damage_type=damage_type,
        mechanic=mechanic,
        description="A test move.",
        damage_components=damage_components,
    )


def add_move(actor, move):
    actor.character.combat_moves.append(move)
    return move


def create_super_capable_enemy_state():
    return create_enemy_state_with_capabilities(
        name="Test Super Enemy",
        archetype_id="test_super_enemy",
        rank=EnemyRank.BOSS,
        capabilities=(EnemyCapability.BASIC_ATTACKS, EnemyCapability.SUPER),
    )


def create_enemy_state_with_capabilities(
        capabilities,
        name="Test Enemy",
        archetype_id="test_enemy",
        rank=EnemyRank.ELITE):
    return EnemyState(
        Enemy(
            strn=3,
            con=2,
            intl=1,
            dex=1,
            hp=60,
            mana=0,
            exp_reward=0,
            gold_reward=0,
            name=name,
            archetype_id=archetype_id,
            rank=rank,
            role=EnemyRole.BOSS,
            behavior=EnemyBehavior.AGGRESSIVE,
            capabilities=capabilities,
            combat_moves=create_enemy_definition("goblin").combat_moves,
        )
    )


def test_owned_canonical_move_resolves_and_foreign_or_unknown_moves_are_rejected():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    rng = ScriptedRng(1)

    result = CombatResolver(rng=rng).resolve_move(actor, target, "Crestgrave Reaping")

    assert result.accepted
    assert result.hit
    assert result.move_name == "Crestgrave Reaping"
    assert result.damage == 11
    assert target.health.current == 49
    assert actor.super_resource.current == 10
    assert rng.calls == [(1, 100), (1, 100)]

    foreign_move_name = PlayerState(create_drifter("azhvielle")).combat_moves[0].name
    actor_mana = actor.mana_resource.current
    actor_super = actor.super_resource.current
    target_hp = target.health.current
    rng = ScriptedRng(1)

    result = CombatResolver(rng=rng).resolve_move(actor, target, foreign_move_name)

    assert result.reason == "move_not_owned"
    assert not result.accepted
    assert actor.mana_resource.current == actor_mana
    assert actor.super_resource.current == actor_super
    assert target.health.current == target_hp
    assert rng.calls == []

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, "not a move")

    assert result.reason == "move_not_owned"


def test_duplicate_canonical_move_names_are_rejected_without_selecting_one():
    duplicate = make_move(name="duplicate")
    actor = SimpleCombatant(moves=(duplicate, duplicate))
    target = EnemyState(create_enemy_definition("goblin"))
    rng = ScriptedRng(1)

    result = CombatResolver(rng=rng).resolve_move(actor, target, "duplicate")

    assert result.reason == "duplicate_move_name"
    assert not result.accepted
    assert rng.calls == []


def test_unsupported_kind_and_specialized_mechanic_are_rejected_before_mutation():
    utility = make_move(
        name="guard",
        kind=MoveKind.UTILITY,
        damage_type=DamageType.NONE,
        target=TargetType.SELF,
    )
    specialized = make_move(name="suplex", mechanic="stagger")
    actor = SimpleCombatant(moves=(utility, specialized))
    target = EnemyState(create_enemy_definition("goblin"))

    for move_name, reason in (("guard", "unsupported_move_kind"), ("suplex", "unsupported_mechanic")):
        rng = ScriptedRng(1)
        actor_super = actor.super_resource.current
        target_hp = target.health.current

        result = CombatResolver(rng=rng).resolve_move(actor, target, move_name)

        assert result.reason == reason
        assert result.resource_spent == 0
        assert actor.super_resource.current == actor_super
        assert target.health.current == target_hp
        assert rng.calls == []


def test_brace_mechanic_is_rejected_on_damage_and_healing_moves():
    damage = make_move(name="malformed damage", mechanic="brace")
    healing = make_move(
        name="malformed healing",
        kind=MoveKind.HEALING,
        damage_type=DamageType.HEALING,
        target=TargetType.SELF,
        scales_with=(ScalingAttribute.NONE,),
        mechanic="brace",
    )
    actor = SimpleCombatant(moves=(damage, healing))
    combat_state = CombatState()

    for move in (damage, healing):
        rng = ScriptedRng(1)
        result = CombatResolver(rng=rng).resolve_move(
            actor,
            actor if move.kind == MoveKind.HEALING else EnemyState(create_enemy_definition("goblin")),
            move.name,
            combat_state=combat_state,
        )

        assert not result.accepted
        assert result.reason == "unsupported_mechanic"
        assert rng.calls == []


def test_self_and_enemy_target_rules_are_identity_based():
    actor = PlayerState(create_drifter("branoc"))
    other = EnemyState(create_enemy_definition("goblin"))
    self_heal = add_move(
        actor,
        make_move(
            name="patch up",
            kind=MoveKind.HEALING,
            resource_type=ResourceType.NONE,
            damage_type=DamageType.HEALING,
            target=TargetType.SELF,
            scales_with=(ScalingAttribute.NONE,),
        ),
    )

    actor.health.take_damage(10)

    assert CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, actor, self_heal.name).accepted
    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, other, self_heal.name).reason
        == "invalid_target_type"
    )
    assert CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, other, "Crestgrave Reaping").accepted
    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, actor, "Crestgrave Reaping").reason
        == "invalid_target_type"
    )


def test_brace_accepts_self_target_spends_mana_activates_state_and_uses_no_rng():
    actor = PlayerState(create_drifter("branoc"))
    combat_state = CombatState()
    rng = ScriptedRng(1)

    result = CombatResolver(rng=rng).resolve_move(
        actor,
        actor,
        "Brace",
        combat_state=combat_state,
    )

    assert result.accepted
    assert result.hit
    assert result.resource_spent == 5
    assert result.damage == 0
    assert result.healing == 0
    assert not result.critical
    assert actor.mana_resource.current == 41
    assert actor.super_resource.current == 0
    assert combat_state.brace_incoming_reduction_percent(actor, DamageType.PHYSICAL) == 40
    assert rng.calls == []


def test_brace_requires_valid_combat_state_before_spending_mana():
    actor = PlayerState(create_drifter("branoc"))
    mana_before = actor.mana_resource.current

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        actor,
        "Brace",
    )

    assert not result.accepted
    assert result.reason == "invalid_combat_state"
    assert actor.mana_resource.current == mana_before


def test_unaffordable_brace_does_not_spend_mana_or_activate_state():
    actor = PlayerState(create_drifter("branoc"))
    actor.mana_resource.spend(actor.mana_resource.current - 4)
    combat_state = CombatState()

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        actor,
        "Brace",
        combat_state=combat_state,
    )

    assert not result.accepted
    assert result.reason == "insufficient_mana"
    assert actor.mana_resource.current == 4
    assert combat_state.brace_incoming_reduction_percent(actor, DamageType.PHYSICAL) == 0


def test_brace_rejects_non_self_target_without_mutation():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    combat_state = CombatState()
    mana_before = actor.mana_resource.current

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        "Brace",
        combat_state=combat_state,
    )

    assert not result.accepted
    assert result.reason == "invalid_target_type"
    assert actor.mana_resource.current == mana_before
    assert combat_state.brace_incoming_reduction_percent(actor, DamageType.PHYSICAL) == 0


def test_brace_reduces_only_incoming_physical_damage():
    moves = tuple(
        make_move(
            name=damage_type.value,
            power=20,
            damage_type=damage_type,
            scales_with=(ScalingAttribute.NONE,),
        )
        for damage_type in (DamageType.PHYSICAL, DamageType.MAGICAL, DamageType.HYBRID)
    )
    actor = SimpleCombatant(moves=moves)
    target_stats = {
        "constitution": 1,
        "spirit": 1,
        "intelligence": 10,
        "strength": 10,
        "dexterity": 10,
        "intuition": 10,
    }

    expected = {
        DamageType.PHYSICAL.value: 12,
        DamageType.MAGICAL.value: 20,
        DamageType.HYBRID.value: 20,
    }
    for move in moves:
        target = SimpleCombatant(effective_stats=target_stats)
        combat_state = CombatState()
        combat_state.activate_brace(target)

        result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
            actor,
            target,
            move.name,
            combat_state=combat_state,
        )

        assert result.damage == expected[move.name]


def test_brace_protection_persists_across_multiple_hits_before_lifecycle_completion():
    physical = make_move(
        name="repeated physical",
        power=20,
        scales_with=(ScalingAttribute.NONE,),
    )
    actor = SimpleCombatant(moves=(physical,))
    target = SimpleCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    combat_state = CombatState()
    combat_state.activate_brace(target)

    first = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        physical.name,
        combat_state=combat_state,
    )
    second = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        physical.name,
        combat_state=combat_state,
    )

    assert first.damage == 12
    assert second.damage == 12
    assert combat_state.brace_incoming_reduction_percent(target, DamageType.PHYSICAL) == 40


@pytest.mark.parametrize(
    ("brace_owner", "intuition", "crit_roll", "expected_damage"),
    (
        pytest.param("actor", 10, 100, 26, id="heavy-payoff"),
        pytest.param("actor", 100, 1, 39, id="heavy-payoff-before-crit"),
        pytest.param("target", 100, 1, 18, id="incoming-reduction-before-crit"),
    ),
)
def test_brace_damage_pipeline(brace_owner, intuition, crit_roll, expected_damage):
    move = make_move(
        name="braced strike", power=20, scales_with=(ScalingAttribute.NONE,),
        mechanic="heavy_attack" if brace_owner == "actor" else None,
    )
    actor = SimpleCombatant(
        moves=(move,),
        effective_stats={
            "constitution": 10, "spirit": 10, "intelligence": 10,
            "strength": 10, "dexterity": 10, "intuition": intuition,
        },
    )
    target = SimpleCombatant(
        effective_stats={
            "constitution": 1, "spirit": 1, "intelligence": 10,
            "strength": 10, "dexterity": 10, "intuition": 10,
        },
    )
    state = CombatState()
    state.activate_brace(actor if brace_owner == "actor" else target)
    rng = RecordedRng(1, crit_roll)

    result = CombatResolver(rng=rng).resolve_move(
        actor, target, move.name, combat_state=state,
    )

    assert result.accepted and result.hit
    assert result.critical is (crit_roll == 1)
    assert result.damage == expected_damage
    assert target.health.current == target.health.maximum - expected_damage
    assert state.consume_brace_follow_up_damage_bonus_percent(actor, "heavy_attack") == 0
    assert rng.calls == [(1, 100), (1, 100)]




def test_accepted_missed_heavy_attack_consumes_brace_payoff():
    heavy = make_move(
        name="missed heavy",
        accuracy=0,
        scales_with=(ScalingAttribute.NONE,),
        mechanic="heavy_attack",
    )
    actor = SimpleCombatant(moves=(heavy,))
    target = SimpleCombatant()
    combat_state = CombatState()
    combat_state.activate_brace(actor)

    result = CombatResolver(rng=ScriptedRng(100)).resolve_move(
        actor,
        target,
        heavy.name,
        combat_state=combat_state,
    )

    assert result.accepted
    assert not result.hit
    assert (
        combat_state.consume_brace_follow_up_damage_bonus_percent(actor, "heavy_attack")
        == 0
    )


def test_rejected_heavy_attack_preserves_brace_payoff_and_nonmatching_move_does_not_consume_it():
    heavy = make_move(
        name="expensive heavy",
        resource_type=ResourceType.MANA,
        resource_cost=5,
        mechanic="heavy_attack",
    )
    basic = make_move(
        name="basic",
        scales_with=(ScalingAttribute.NONE,),
        mechanic="basic_attack",
    )
    actor = SimpleCombatant(moves=(heavy, basic))
    actor.mana_resource.spend(actor.mana_resource.current)
    target = SimpleCombatant()
    combat_state = CombatState()
    combat_state.activate_brace(actor)

    rejected = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        heavy.name,
        combat_state=combat_state,
    )
    assert rejected.reason == "insufficient_mana"
    assert (
        combat_state.consume_brace_follow_up_damage_bonus_percent(actor, "heavy_attack")
        == 30
    )

    combat_state.activate_brace(actor)
    accepted = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        basic.name,
        combat_state=combat_state,
    )
    assert accepted.accepted
    assert (
        combat_state.consume_brace_follow_up_damage_bonus_percent(actor, "heavy_attack")
        == 30
    )




def test_invalid_and_defeated_combatants_are_rejected_before_resource_spend():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            object(),
            target,
            "Crestgrave Reaping",
        ).reason
        == "invalid_actor"
    )
    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            object(),
            "Crestgrave Reaping",
        ).reason
        == "invalid_target"
    )

    actor.health.take_damage(actor.health.maximum)
    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            target,
            "Crestgrave Reaping",
        ).reason
        == "actor_defeated"
    )

    actor = PlayerState(create_drifter("branoc"))
    target.health.take_damage(target.health.maximum)
    mana_before = actor.mana_resource.current
    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            target,
            "Ironwake Dismemberment",
        ).reason
        == "target_defeated"
    )
    assert actor.mana_resource.current == mana_before


def test_invalid_combat_state_precedence_follows_actor_and_target_validation():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    invalid_combat_state = object()

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            object(),
            target,
            "Crestgrave Reaping",
            combat_state=invalid_combat_state,
        ).reason
        == "invalid_actor"
    )

    defeated_actor = PlayerState(create_drifter("branoc"))
    defeated_actor.health.take_damage(defeated_actor.health.maximum)

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            defeated_actor,
            target,
            "Crestgrave Reaping",
            combat_state=invalid_combat_state,
        ).reason
        == "actor_defeated"
    )

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            object(),
            "Crestgrave Reaping",
            combat_state=invalid_combat_state,
        ).reason
        == "invalid_target"
    )

    defeated_target = EnemyState(create_enemy_definition("goblin"))
    defeated_target.health.take_damage(defeated_target.health.maximum)

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            defeated_target,
            "Crestgrave Reaping",
            combat_state=invalid_combat_state,
        ).reason
        == "target_defeated"
    )

    rng = ScriptedRng(1)
    mana_before = actor.mana_resource.current
    super_before = actor.super_resource.current
    target_hp_before = target.health.current

    result = CombatResolver(rng=rng).resolve_move(
        actor,
        target,
        "Crestgrave Reaping",
        combat_state=invalid_combat_state,
    )

    assert result.reason == "invalid_combat_state"
    assert actor.mana_resource.current == mana_before
    assert actor.super_resource.current == super_before
    assert target.health.current == target_hp_before
    assert rng.calls == []


def test_mana_spending_affordability_and_miss_behavior():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))

    result = CombatResolver(rng=ScriptedRng(100)).resolve_move(
        actor,
        target,
        "Cinderlung Vesper",
    )

    assert result.accepted
    assert not result.hit
    assert result.resource_spent == 3
    assert actor.mana_resource.current == 43
    assert target.health.current == target.health.maximum
    assert actor.super_resource.current == 0

    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    actor.mana_resource.spend(44)
    rng = ScriptedRng(1)

    result = CombatResolver(rng=rng).resolve_move(actor, target, "Cinderlung Vesper")

    assert result.reason == "insufficient_mana"
    assert actor.mana_resource.current == 2
    assert actor.super_resource.current == 0
    assert rng.calls == []


def test_purchased_branoc_output_passive_changes_landed_damage():
    baseline = PlayerState(create_drifter("branoc"))
    trained = PlayerState(create_drifter("branoc"))
    for player in (baseline, trained):
        player.gain_experience(player.level_state.next_threshold)
        player.character.strength = 100
    trained.purchase_advancement("branoc_p01")

    baseline_result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        baseline,
        EnemyState(create_enemy_definition("goblin")),
        "Ironwake Dismemberment",
    )
    trained_result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        trained,
        EnemyState(create_enemy_definition("goblin")),
        "Ironwake Dismemberment",
    )

    assert trained_result.damage > baseline_result.damage


def test_purchased_resource_passive_is_spent_once_and_rejections_remain_atomic():
    actor = PlayerState(create_drifter("branoc"))
    actor.gain_experience(actor.level_state.next_threshold)
    actor.purchase_advancement("branoc_p03")
    target = EnemyState(create_enemy_definition("goblin"))
    mana_before = actor.mana_resource.current

    result = CombatResolver(rng=ScriptedRng(100)).resolve_move(
        actor,
        target,
        "Cinderlung Vesper",
    )

    assert result.accepted
    assert result.resource_spent == 2
    assert actor.mana_resource.current == mana_before - 2

    actor.mana_resource.current = 1
    before = actor.snapshot()
    rejected = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        "Cinderlung Vesper",
    )

    assert rejected.reason == "insufficient_mana"
    assert actor.snapshot() == before


def test_intuition_passive_changes_owned_payload_status_not_base_damage():
    baseline = PlayerState(create_drifter("zhaivra"))
    trained = PlayerState(create_drifter("zhaivra"))
    for player in (baseline, trained):
        player.gain_experience(player.level_state.next_threshold)
        player.character.intuition = 100
        player.character.intelligence = 100
        player.character.dexterity = 100
        player.character_run_state.prepare_infusion(
            InfusionKind.FIRE,
            FIRE_INFUSION_REQUIREMENTS,
        )
    trained.purchase_advancement("zhaivra_p02")

    baseline_target = EnemyState(create_enemy_definition("goblin"))
    trained_target = EnemyState(create_enemy_definition("goblin"))
    baseline_state = CombatState()
    trained_state = CombatState()
    baseline_result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        baseline,
        baseline_target,
        "Infused Barb",
        combat_state=baseline_state,
        character_run_state=baseline.character_run_state,
    )
    trained_result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        trained,
        trained_target,
        "Infused Barb",
        combat_state=trained_state,
        character_run_state=trained.character_run_state,
    )

    assert baseline_result.damage == trained_result.damage
    assert baseline_state.burn_status(baseline_target).damage_per_tick == 42
    assert trained_state.burn_status(trained_target).damage_per_tick == 63


def test_brace_and_brace_follow_up_passives_apply_to_existing_sequence():
    baseline = PlayerState(create_drifter("branoc"))
    trained = PlayerState(create_drifter("branoc"))
    for player in (baseline, trained):
        for _ in range(25):
            player.gain_experience(player.level_state.next_threshold)
    trained.purchase_advancement("branoc_p04")
    trained.purchase_advancement("branoc_p09")

    attack = make_move(power=50)
    incoming = SimpleCombatant(moves=(attack,), generates_super=False)
    incoming_damage = []
    for player in (baseline, trained):
        state = CombatState()
        resolver = CombatResolver(rng=ScriptedRng(1, 100))
        assert resolver.resolve_move(player, player, "Brace", combat_state=state).accepted
        result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
            incoming,
            player,
            attack.name,
            combat_state=state,
        )
        incoming_damage.append(result.damage)

    assert incoming_damage[1] < incoming_damage[0]

    follow_up_damage = []
    for player in (baseline, trained):
        state = CombatState()
        resolver = CombatResolver(rng=ScriptedRng(1, 100))
        resolver.resolve_move(player, player, "Brace", combat_state=state)
        target = SimpleCombatant()
        result = resolver.resolve_move(
            player,
            target,
            "Ironwake Dismemberment",
            combat_state=state,
        )
        follow_up_damage.append(result.damage)

    assert follow_up_damage[1] > follow_up_damage[0]


def test_super_spending_affordability_and_generation_rules():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    super_move = add_move(
        actor,
        make_move(
            name="finisher",
            resource_type=ResourceType.SUPER,
            resource_cost=100,
            accuracy=50,
            power=99,
        ),
    )

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, super_move.name).reason
        == "insufficient_super"
    )
    assert actor.super_resource.current == 0

    actor.super_resource.gain(100)
    result = CombatResolver(rng=ScriptedRng(100)).resolve_move(actor, target, super_move.name)

    assert result.accepted
    assert not result.hit
    assert result.resource_spent == 100
    assert actor.super_resource.current == 0
    assert target.health.current == target.health.maximum


def test_super_move_does_not_gain_non_super_action_bonus():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    super_move = add_move(
        actor,
        make_move(
            name="certain finisher",
            resource_type=ResourceType.SUPER,
            resource_cost=100,
            accuracy=100,
        ),
    )
    actor.super_resource.gain(100)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, super_move.name)

    assert result.accepted
    assert result.hit
    assert actor.super_resource.current == 0


def test_super_generation_clamps_occurs_after_landed_damage_hit():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    actor.super_resource.gain(95)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, "Crestgrave Reaping")

    assert result.damage == 11
    assert target.health.current == 49
    assert actor.super_resource.current == 100


def test_intuition_scales_super_gain_from_landed_non_super_damage_hits():
    examples = (
        (10, 10),
        (20, 11),
        (40, 12),
        (60, 14),
        (100, 16),
    )

    for intuition, expected_gain in examples:
        move = make_move(
            name=f"intuition {intuition}",
            scales_with=(ScalingAttribute.NONE,),
        )
        actor = SimpleCombatant(
            moves=(move,),
            effective_stats={
                "constitution": 8,
                "spirit": 8,
                "intelligence": 8,
                "strength": 8,
                "dexterity": 10,
                "intuition": intuition,
            },
        )

        result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            no_mitigation_target(),
            move.name,
        )

        assert result.accepted
        assert result.hit
        assert actor.super_resource.current == expected_gain


def test_healing_action_does_not_generate_super():
    healer = PlayerState(create_drifter("branoc"))
    healer.health.take_damage(10)
    heal = add_move(
        healer,
        make_move(
            name="steady breath",
            kind=MoveKind.HEALING,
            resource_type=ResourceType.NONE,
            damage_type=DamageType.HEALING,
            target=TargetType.SELF,
            scales_with=(ScalingAttribute.NONE,),
            power=10,
        ),
    )

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(healer, healer, heal.name)

    assert result.accepted
    assert result.healing == 10
    assert healer.super_resource.current == 0


def test_battle_ending_damage_still_generates_super():
    actor = SimpleCombatant(
        moves=(make_move(name="battle ending"),),
        effective_stats={
            "constitution": 8,
            "spirit": 8,
            "intelligence": 8,
            "strength": 8,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    target = EnemyState(create_enemy_definition("goblin"))
    target.health.take_damage(59)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, "battle ending")

    assert result.damage == 1
    assert not target.is_alive()
    assert actor.super_resource.current == 10


def test_intuition_crit_bonus_applies_only_to_landed_damage_moves():
    examples = (
        (10, 0, 1, False, 10),
        (20, 2, 2, True, 11),
        (20, 2, 3, False, 11),
        (40, 6, 6, True, 12),
        (100, 15, 15, True, 16),
    )

    for intuition, expected_crit_chance, crit_roll, expected_critical, expected_super in examples:
        move = make_move(
            name=f"crit intuition {intuition}",
            power=20,
            scales_with=(ScalingAttribute.NONE,),
        )
        actor = SimpleCombatant(
            moves=(move,),
            effective_stats={
                "constitution": 8,
                "spirit": 8,
                "intelligence": 8,
                "strength": 8,
                "dexterity": 10,
                "intuition": intuition,
            },
        )
        target = no_mitigation_target()

        result = CombatResolver(rng=ScriptedRng(1, crit_roll)).resolve_move(
            actor,
            target,
            move.name,
        )

        expected_damage = 30 if expected_critical else 20

        assert result.accepted
        assert result.hit
        assert result.critical is expected_critical
        assert result.damage == expected_damage
        assert target.health.current == target.health.maximum - expected_damage
        assert actor.super_resource.current == expected_super
        assert expected_crit_chance >= 0


def test_critical_damage_uses_multiplier_and_super_damage_can_crit():
    actor = SimpleCombatant(
        moves=(
            make_move(
                name="super crit",
                resource_type=ResourceType.SUPER,
                resource_cost=100,
                power=20,
                scales_with=(ScalingAttribute.NONE,),
            ),
        ),
        effective_stats={
            "constitution": 8,
            "spirit": 8,
            "intelligence": 8,
            "strength": 8,
            "dexterity": 10,
            "intuition": 100,
        },
    )
    actor.super_resource.gain(100)
    target = no_mitigation_target()

    result = CombatResolver(rng=ScriptedRng(1, 15)).resolve_move(
        actor,
        target,
        "super crit",
    )

    assert result.accepted
    assert result.hit
    assert result.critical is True
    assert result.damage == 30
    assert target.health.current == target.health.maximum - 30
    assert actor.super_resource.current == 0


def test_missed_damage_move_does_not_roll_crit():
    actor = SimpleCombatant(
        moves=(make_move(name="misses", accuracy=5, scales_with=(ScalingAttribute.NONE,)),),
        effective_stats={
            "constitution": 8,
            "spirit": 8,
            "intelligence": 8,
            "strength": 8,
            "dexterity": 10,
            "intuition": 100,
        },
    )
    target = no_mitigation_target()
    rng = ScriptedRng(100)

    result = CombatResolver(rng=rng).resolve_move(actor, target, "misses")

    assert result.accepted
    assert not result.hit
    assert result.critical is False
    assert result.damage == 0
    assert rng.calls == [(1, 100)]


def test_healing_defend_and_rejected_actions_do_not_roll_crit():
    heal_actor = SimpleCombatant(
        moves=(
            make_move(
                name="heal",
                kind=MoveKind.HEALING,
                damage_type=DamageType.HEALING,
                target=TargetType.SELF,
                scales_with=(ScalingAttribute.NONE,),
            ),
        ),
        effective_stats={
            "constitution": 8,
            "spirit": 8,
            "intelligence": 8,
            "strength": 8,
            "dexterity": 10,
            "intuition": 100,
        },
        can_defend=True,
    )
    heal_actor.health.take_damage(10)
    heal_rng = ScriptedRng(1)

    healing = CombatResolver(rng=heal_rng).resolve_move(heal_actor, heal_actor, "heal")

    assert healing.accepted
    assert healing.critical is False
    assert heal_rng.calls == [(1, 100)]

    combat_state = CombatState()
    defend_result = CombatResolver(rng=ScriptedRng(1)).resolve_defend(heal_actor, combat_state)

    assert defend_result.accepted
    assert defend_result.critical is False

    rejected_rng = ScriptedRng(1)
    rejected = CombatResolver(rng=rejected_rng).resolve_move(
        heal_actor,
        no_mitigation_target(),
        "missing",
    )

    assert not rejected.accepted
    assert rejected.critical is False
    assert rejected_rng.calls == []


def test_accuracy_uses_randint_one_to_one_hundred_and_roll_less_or_equal_hits():
    hit_actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    rng = ScriptedRng(92)

    result = CombatResolver(rng=rng).resolve_move(hit_actor, target, "Crestgrave Reaping")

    assert result.hit
    assert rng.calls == [(1, 100), (1, 100)]

    miss_actor = PlayerState(create_drifter("branoc"))
    rng = ScriptedRng(93)

    result = CombatResolver(rng=rng).resolve_move(
        miss_actor,
        EnemyState(create_enemy_definition("goblin")),
        "Crestgrave Reaping",
    )

    assert result.hit
    assert rng.calls == [(1, 100), (1, 100)]


@pytest.mark.parametrize(
    "actor_dexterity,target_dexterity,accuracy,roll,expected_hit",
    (
        (10, 10, 50, 50, True),
        (10, 10, 50, 51, False),
        (20, 10, 50, 54, True),
        (20, 10, 50, 55, False),
        (40, 10, 50, 60, True),
        (40, 10, 50, 61, False),
        (10, 20, 50, 48, True),
        (10, 20, 50, 49, False),
        (10, 40, 50, 44, True),
        (10, 40, 50, 45, False),
        (100, 10, 70, 90, True),
        (100, 10, 70, 91, False),
        (40, 20, 50, 58, True),
        (40, 20, 50, 59, False),
        pytest.param(100, 10, 90, 95, True, id="upper-cap-hit"),
        pytest.param(100, 10, 90, 96, False, id="upper-cap-miss"),
        pytest.param(10, 100, 0, 5, True, id="lower-floor-hit"),
        pytest.param(10, 100, 0, 6, False, id="lower-floor-miss"),
        pytest.param(10, 5, 50, 51, True, id="negative-dodge-hit"),
        pytest.param(10, 5, 50, 52, False, id="negative-dodge-miss"),
    ),
)
def test_hit_chance_boundaries(
    actor_dexterity, target_dexterity, accuracy, roll, expected_hit,
):
    move = make_move(accuracy=accuracy, scales_with=(ScalingAttribute.NONE,))
    actor = SimpleCombatant(
        moves=(move,),
        effective_stats={
            "constitution": 8,
            "spirit": 8,
            "intelligence": 8,
            "strength": 8,
            "dexterity": actor_dexterity,
            "intuition": 8,
        },
    )
    target = SimpleCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": target_dexterity,
            "intuition": 10,
        },
    )
    rng = ScriptedRng(roll)

    result = CombatResolver(rng=rng).resolve_move(actor, target, move.name)

    assert result.hit is expected_hit
    assert rng.calls == [(1, 100)] * (2 if expected_hit else 1)


def test_accuracy_zero_and_one_hundred_still_roll_exactly_once():
    actor = PlayerState(create_drifter("branoc"))
    certain = add_move(actor, make_move(name="certain", accuracy=100))
    impossible = add_move(actor, make_move(name="impossible", accuracy=0))

    rng = ScriptedRng(95)
    assert CombatResolver(rng=rng).resolve_move(actor, EnemyState(create_enemy_definition("goblin")), certain.name).hit
    assert rng.calls == [(1, 100), (1, 100)]

    rng = ScriptedRng(1)
    assert CombatResolver(rng=rng).resolve_move(actor, EnemyState(create_enemy_definition("goblin")), impossible.name).hit
    assert rng.calls == [(1, 100), (1, 100)]


def combatant_with_primary_stat(move, stat_name, value):
    effective_stats = {
        "constitution": 1,
        "spirit": 1,
        "intelligence": 10,
        "strength": 10,
        "dexterity": 10,
        "intuition": 10,
    }
    effective_stats[stat_name] = value
    return SimpleCombatant(moves=(move,), effective_stats=effective_stats)


def no_mitigation_target():
    return SimpleCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        }
    )


def test_damage_output_uses_basis_point_primary_stat_scaling():
    examples = (
        (ScalingAttribute.STRENGTH, "strength", 10, 20),
        (ScalingAttribute.STRENGTH, "strength", 20, 25),
        (ScalingAttribute.DEXTERITY, "dexterity", 20, 25),
        (ScalingAttribute.INTELLIGENCE, "intelligence", 20, 25),
        (ScalingAttribute.STRENGTH, "strength", 5, 17),
    )

    for attribute, stat_name, stat_value, expected_damage in examples:
        move = make_move(
            name=f"{attribute.value} {stat_value}",
            power=20,
            scales_with=(attribute,),
        )
        actor = combatant_with_primary_stat(move, stat_name, stat_value)

        result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            no_mitigation_target(),
            move.name,
        )

        assert result.damage == expected_damage


def test_damage_output_averages_supported_scaling_and_ignores_unsupported_attributes():
    supported_average = make_move(
        name="supported average",
        power=20,
        scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.DEXTERITY),
    )
    supported_actor = SimpleCombatant(
        moves=(supported_average,),
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 20,
            "dexterity": 10,
            "intuition": 10,
        },
    )

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            supported_actor,
            no_mitigation_target(),
            supported_average.name,
        ).damage
        == 22
    )

    intelligence_and_spirit = make_move(
        name="intelligence and spirit",
        power=20,
        scales_with=(ScalingAttribute.INTELLIGENCE, ScalingAttribute.SPIRIT),
    )
    intelligence_actor = SimpleCombatant(
        moves=(intelligence_and_spirit,),
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 20,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            intelligence_actor,
            no_mitigation_target(),
            intelligence_and_spirit.name,
        ).damage
        == 25
    )

    for scales_with in (
            (ScalingAttribute.SPIRIT,),
            (ScalingAttribute.NONE,),
    ):
        move = make_move(
            name=f"unsupported {scales_with[0].value}",
            power=20,
            scales_with=scales_with,
        )
        actor = SimpleCombatant(moves=(move,))

        assert (
            CombatResolver(rng=ScriptedRng(1)).resolve_move(
                actor,
                no_mitigation_target(),
                move.name,
            ).damage
            == 20
        )


def test_damage_scaling_uses_effective_stat_weapon_bonuses_and_does_not_mutate_stats():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    permanent_before = actor.character.permanent_stats.as_dict()
    hybrid = add_move(
        actor,
        make_move(
            name="hybrid mean",
            damage_type=DamageType.HYBRID,
            scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.DEXTERITY),
            power=10,
        ),
    )
    no_scale = add_move(
        actor,
        make_move(
            name="flat",
            scales_with=(ScalingAttribute.NONE,),
            power=10,
        ),
    )

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, hybrid.name)

    assert result.damage == 11
    assert actor.character.permanent_stats.as_dict() == permanent_before

    target = EnemyState(create_enemy_definition("goblin"))
    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, no_scale.name)

    assert result.damage == 11


def test_damage_formulas_for_physical_magical_hybrid_minimum_and_overkill():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    magical = add_move(
        actor,
        make_move(
            name="magic",
            damage_type=DamageType.MAGICAL,
            scales_with=(ScalingAttribute.INTELLIGENCE,),
            power=10,
        ),
    )
    hybrid = add_move(
        actor,
        make_move(
            name="hybrid",
            damage_type=DamageType.HYBRID,
            scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.DEXTERITY),
            power=10,
        ),
    )

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            target,
            "Crestgrave Reaping",
        ).damage
        == 11
    )
    assert CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, EnemyState(create_enemy_definition("goblin")), magical.name).damage == 8
    assert CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, EnemyState(create_enemy_definition("goblin")), hybrid.name).damage == 11

    weak = add_move(
        actor,
        make_move(
            name="tap",
            power=0,
            scales_with=(ScalingAttribute.NONE,),
        ),
    )
    sturdy_target = PlayerState(create_drifter("branoc"))

    assert CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, sturdy_target, weak.name).damage == 1

    nearly_defeated = EnemyState(create_enemy_definition("goblin"))
    nearly_defeated.health.take_damage(59)

    assert (
        CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            nearly_defeated,
            "Crestgrave Reaping",
        ).damage
        == 1
    )
    assert nearly_defeated.health.current == 0


def test_non_defended_resolver_results_remain_unchanged_with_optional_combat_state():
    actor = PlayerState(create_drifter("branoc"))
    target_without_state = EnemyState(create_enemy_definition("goblin"))
    target_with_state = EnemyState(create_enemy_definition("goblin"))

    without_state = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target_without_state,
        "Crestgrave Reaping",
    )
    actor = PlayerState(create_drifter("branoc"))
    with_state = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target_with_state,
        "Crestgrave Reaping",
        combat_state=CombatState(),
    )

    assert without_state.damage == 11
    assert with_state.damage == 11
    assert without_state.hit == with_state.hit


def test_strength_physical_negation_applies_only_to_incoming_physical_damage():
    actor = SimpleCombatant(
        moves=(
            make_move(
                name="physical",
                power=20,
                damage_type=DamageType.PHYSICAL,
                scales_with=(ScalingAttribute.NONE,),
            ),
            make_move(
                name="magical",
                power=20,
                damage_type=DamageType.MAGICAL,
                scales_with=(ScalingAttribute.NONE,),
            ),
        ),
    )

    examples = (
        (10, 20),
        (20, 19),
        (40, 17),
        (100, 14),
    )

    for strength, expected_physical_damage in examples:
        target = SimpleCombatant(
            effective_stats={
                "constitution": 1,
                "spirit": 1,
                "intelligence": 8,
                "strength": strength,
                "dexterity": 8,
                "intuition": 8,
            },
        )

        physical_result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            target,
            "physical",
        )
        magical_result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            target,
            "magical",
        )

        assert physical_result.damage == expected_physical_damage
        assert magical_result.damage == 20


@pytest.mark.parametrize(
    ("strength", "constitution", "power", "expected_damage"),
    (
        pytest.param(3, 1, 20, 21, id="low-strength-extra-damage"),
        pytest.param(100, 100, 0, 1, id="minimum-landed-damage"),
    ),
)
def test_strength_adjustment_preserves_physical_damage_boundaries(
        strength,
        constitution,
        power,
        expected_damage,
):
    actor = SimpleCombatant(
        moves=(
            make_move(
                name="physical",
                power=power,
                damage_type=DamageType.PHYSICAL,
                scales_with=(ScalingAttribute.NONE,),
            ),
        ),
    )
    target = SimpleCombatant(
        effective_stats={
            "constitution": constitution,
            "spirit": 8,
            "intelligence": 8,
            "strength": strength,
            "dexterity": 8,
            "intuition": 8,
        },
    )

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, "physical")

    assert result.accepted and result.hit
    assert result.damage == expected_damage


def test_defended_damage_uses_enemy_fixed_reductions_and_floors_reduction_amount():
    examples = (
        (DamageType.PHYSICAL, 5, 3),
        (DamageType.MAGICAL, 5, 3),
        (DamageType.HYBRID, 5, 4),
        (DamageType.PHYSICAL, 20, 11),
        (DamageType.MAGICAL, 20, 12),
        (DamageType.HYBRID, 20, 14),
    )

    for damage_type, power, expected_damage in examples:
        move = make_move(
            name=f"{damage_type.value} {power}",
            power=power,
            damage_type=damage_type,
            scales_with=(ScalingAttribute.NONE,),
        )
        actor = SimpleCombatant(moves=(move,))
        target = create_enemy_state_with_capabilities(
            capabilities=(EnemyCapability.BASIC_ATTACKS, EnemyCapability.DEFEND),
        )
        combat_state = CombatState()
        combat_state.activate_defend(target)

        result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
            actor,
            target,
            move.name,
            combat_state=combat_state,
        )

        assert result.damage == expected_damage


def test_defend_still_reduces_damage_after_strength_negation():
    move = make_move(
        name="physical 20",
        power=20,
        damage_type=DamageType.PHYSICAL,
        scales_with=(ScalingAttribute.NONE,),
    )
    actor = SimpleCombatant(moves=(move,))
    target = create_enemy_state_with_capabilities(
        capabilities=(EnemyCapability.BASIC_ATTACKS, EnemyCapability.DEFEND),
    )

    without_defend = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        move.name,
    )

    combat_state = CombatState()
    combat_state.activate_defend(target)
    with_defend = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=combat_state,
    )

    assert without_defend.damage == 21
    assert with_defend.damage == 11


def test_defended_damage_uses_player_stat_scaled_reductions_and_minimum_one():
    attacker = EnemyState(create_enemy_definition("goblin"))
    defender = PlayerState(create_drifter("branoc"))
    combat_state = CombatState()
    combat_state.activate_defend(defender)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        attacker,
        defender,
        "slash",
        combat_state=combat_state,
    )

    assert result.damage == 2

    magical = make_move(
        name="magic",
        power=20,
        damage_type=DamageType.MAGICAL,
        scales_with=(ScalingAttribute.NONE,),
    )
    hybrid = make_move(
        name="hybrid",
        power=20,
        damage_type=DamageType.HYBRID,
        scales_with=(ScalingAttribute.NONE,),
    )
    attacker = SimpleCombatant(moves=(magical, hybrid))

    expected = {
        magical.name: 15,
        hybrid.name: 15,
    }

    for move_name, expected_damage in expected.items():
        defender = PlayerState(create_drifter("branoc"))
        combat_state = CombatState()
        combat_state.activate_defend(defender)

        result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
            attacker,
            defender,
            move_name,
            combat_state=combat_state,
        )

        assert result.damage == expected_damage

    weak = make_move(
        name="weak",
        power=0,
        scales_with=(ScalingAttribute.NONE,),
    )
    attacker = SimpleCombatant(moves=(weak,))
    defender = PlayerState(create_drifter("branoc"))
    combat_state = CombatState()
    combat_state.activate_defend(defender)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        attacker,
        defender,
        weak.name,
        combat_state=combat_state,
    )

    assert result.damage == 1


def test_healing_formula_clamps_and_reports_actual_restored_amount():
    actor = PlayerState(create_drifter("azhvielle"))
    heal = add_move(
        actor,
        make_move(
            name="plain heal",
            kind=MoveKind.HEALING,
            resource_type=ResourceType.NONE,
            damage_type=DamageType.HEALING,
            target=TargetType.SELF,
            scales_with=(ScalingAttribute.INTELLIGENCE,),
            power=12,
        ),
    )

    actor.health.take_damage(9)
    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, actor, heal.name)

    assert result.healing == 9
    assert actor.health.current == actor.health.maximum

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, actor, heal.name)

    assert result.healing == 0


def test_accepted_action_completion_consumes_opposing_defend_for_hits_misses_heals_and_defend():
    defender = EnemyState(create_enemy_definition("goblin"))
    attacker = PlayerState(create_drifter("branoc"))
    combat_state = CombatState()
    combat_state.activate_defend(defender)

    hit = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        attacker,
        defender,
        "Crestgrave Reaping",
        combat_state=combat_state,
    )
    assert hit.accepted
    combat_state.complete_accepted_action(attacker, opposing_combatants=(defender,))
    assert not combat_state.is_defending(defender)

    defender = EnemyState(create_enemy_definition("goblin"))
    attacker = PlayerState(create_drifter("branoc"))
    miss_move = add_move(attacker, make_move(name="miss", accuracy=0))
    combat_state = CombatState()
    combat_state.activate_defend(defender)

    miss = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        attacker,
        defender,
        miss_move.name,
        combat_state=combat_state,
    )
    assert miss.accepted
    assert miss.hit
    combat_state.complete_accepted_action(attacker, opposing_combatants=(defender,))
    assert not combat_state.is_defending(defender)

    opponent = EnemyState(create_enemy_definition("goblin"))
    healer = PlayerState(create_drifter("branoc"))
    heal = add_move(
        healer,
        make_move(
            name="heal self",
            kind=MoveKind.HEALING,
            damage_type=DamageType.HEALING,
            target=TargetType.SELF,
            scales_with=(ScalingAttribute.NONE,),
        ),
    )
    combat_state = CombatState()
    combat_state.activate_defend(opponent)

    healing = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        healer,
        healer,
        heal.name,
        combat_state=combat_state,
    )
    assert healing.accepted
    combat_state.complete_accepted_action(healer, opposing_combatants=(opponent,))
    assert not combat_state.is_defending(opponent)

    actor = PlayerState(create_drifter("branoc"))
    opponent = EnemyState(create_enemy_definition("goblin"))
    combat_state = CombatState()
    combat_state.activate_defend(opponent)

    defend = CombatResolver(rng=ScriptedRng(1)).resolve_defend(actor, combat_state)
    assert defend.accepted
    combat_state.complete_accepted_action(actor, opposing_combatants=(opponent,))
    assert combat_state.is_defending(actor)
    assert not combat_state.is_defending(opponent)


def test_rejected_action_does_not_consume_defend_or_advance_turn():
    actor = PlayerState(create_drifter("branoc"))
    defender = EnemyState(create_enemy_definition("goblin"))
    combat_state = CombatState()
    combat_state.activate_defend(defender)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        defender,
        "unknown",
        combat_state=combat_state,
    )

    assert not result.accepted
    assert combat_state.is_defending(defender)
    assert combat_state.turn_count == 0


def test_resolve_defend_validation_mutation_and_no_super_gain():
    actor = PlayerState(create_drifter("branoc"))
    combat_state = CombatState()

    result = CombatResolver(rng=ScriptedRng(1)).resolve_defend(actor, combat_state)

    assert result.accepted
    assert not result.hit
    assert result.move_name == "Defend"
    assert result.resource_spent == 0
    assert result.damage == 0
    assert result.healing == 0
    assert result.statuses_applied == ()
    assert result.reason is None
    assert combat_state.is_defending(actor)
    assert combat_state.turn_count == 0
    assert actor.super_resource.current == 0


def test_rejected_defend_does_not_mutate_state_or_gain_super():
    actor = PlayerState(create_drifter("branoc"))
    combat_state = CombatState()

    result = CombatResolver(rng=ScriptedRng(1)).resolve_defend(object(), combat_state)

    assert result.reason == "invalid_actor"
    assert actor.super_resource.current == 0
    assert combat_state.turn_count == 0

    actor.health.take_damage(actor.health.maximum)
    result = CombatResolver(rng=ScriptedRng(1)).resolve_defend(actor, combat_state)

    assert result.reason == "actor_defeated"
    assert not combat_state.is_defending(actor)
    assert actor.super_resource.current == 0

    actor = PlayerState(create_drifter("branoc"))
    result = CombatResolver(rng=ScriptedRng(1)).resolve_defend(actor, object())

    assert result.reason == "invalid_combat_state"
    assert actor.super_resource.current == 0


def test_enemy_defend_capability_does_not_generate_super():
    goblin = EnemyState(create_enemy_definition("goblin"))
    combat_state = CombatState()

    result = CombatResolver(rng=ScriptedRng(1)).resolve_defend(goblin, combat_state)

    assert result.reason == "defend_not_available"
    assert not goblin.can_defend
    assert goblin.super_resource.current == 0
    assert not combat_state.is_defending(goblin)

    defender_without_super = create_enemy_state_with_capabilities(
        capabilities=(EnemyCapability.BASIC_ATTACKS, EnemyCapability.DEFEND),
    )
    result = CombatResolver(rng=ScriptedRng(1)).resolve_defend(
        defender_without_super,
        combat_state,
    )

    assert result.accepted
    assert defender_without_super.can_defend
    assert defender_without_super.super_resource.current == 0

    defender_with_super = create_enemy_state_with_capabilities(
        capabilities=(
            EnemyCapability.BASIC_ATTACKS,
            EnemyCapability.DEFEND,
            EnemyCapability.SUPER,
        ),
        name="Defending Boss",
        archetype_id="defending_boss",
        rank=EnemyRank.BOSS,
    )
    result = CombatResolver(rng=ScriptedRng(1)).resolve_defend(
        defender_with_super,
        CombatState(),
    )

    assert result.accepted
    assert defender_with_super.super_resource.current == 0


def test_equivalent_player_and_enemy_runtime_combatants_resolve_without_type_branches():
    player = PlayerState(create_drifter("branoc"))
    enemy = EnemyState(create_enemy_definition("goblin"))

    player_result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        player,
        enemy,
        "Crestgrave Reaping",
    )
    enemy_result = CombatResolver(rng=ScriptedRng(1)).resolve_move(enemy, player, "slash")

    assert player_result.accepted
    assert enemy_result.accepted
    assert player_result.damage == 11
    assert enemy_result.damage == 3
    assert player.super_resource.current == 10
    assert enemy.super_resource.current == 0


def test_enemy_damage_scaling_is_applied_once_after_resolution_and_reports_hp_removed():
    actor = SimpleEnemyCombatant(
        moves=(
            make_move(
                name="scaled strike",
                scales_with=(ScalingAttribute.NONE,),
                power=10,
            ),
        ),
    )
    target = SimpleCombatant()
    state = CombatState(enemy_damage_retained_percent=65)
    before = target.health.current

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        "scaled strike",
        combat_state=state,
    )

    assert result.accepted
    assert result.damage == 5
    assert target.health.current == before - 5


def test_enemy_damage_scaling_preserves_positive_minimum_and_caps_overkill():
    actor = SimpleEnemyCombatant(
        moves=(
            make_move(
                name="scaled overkill",
                scales_with=(ScalingAttribute.NONE,),
                power=100,
            ),
        ),
    )
    target = SimpleCombatant()
    target.health.take_damage(target.health.current - 3)
    state = CombatState(enemy_damage_retained_percent=50)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        "scaled overkill",
        combat_state=state,
    )

    assert result.damage == 3
    assert target.health.current == 0


def test_common_goblin_non_super_actions_do_not_generate_super_on_hit_or_miss():
    target = PlayerState(create_drifter("branoc"))
    hit_actor = EnemyState(create_enemy_definition("goblin"))

    hit_result = CombatResolver(rng=ScriptedRng(1)).resolve_move(hit_actor, target, "slash")

    assert hit_result.accepted
    assert hit_result.hit
    assert hit_actor.super_resource.current == 0

    miss_actor = EnemyState(create_enemy_definition("goblin"))

    miss_result = CombatResolver(rng=ScriptedRng(100)).resolve_move(
        miss_actor,
        PlayerState(create_drifter("branoc")),
        "slash",
    )

    assert miss_result.accepted
    assert not miss_result.hit
    assert miss_actor.super_resource.current == 0


def test_enemy_with_explicit_super_capability_generates_super():
    actor = create_super_capable_enemy_state()
    target = PlayerState(create_drifter("branoc"))

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        "slash",
    )

    assert result.accepted
    assert actor.generates_super
    assert actor.super_resource.current == 9


def test_super_capable_enemy_super_gain_scales_with_intuition():
    move = make_move(
        name="super gain strike",
        scales_with=(ScalingAttribute.NONE,),
    )
    actor = SimpleCombatant(
        moves=(move,),
        effective_stats={
            "constitution": 8,
            "spirit": 8,
            "intelligence": 8,
            "strength": 8,
            "dexterity": 10,
            "intuition": 60,
        },
    )
    target = no_mitigation_target()

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        move.name,
    )

    assert result.accepted
    assert actor.generates_super
    assert actor.super_resource.current == 14


def test_every_ordinary_goblin_move_is_resolver_supported_without_filtering():
    move_names = tuple(move.name for move in create_enemy_definition("goblin").combat_moves)

    assert move_names == ("slash", "jumping slash")

    for move_name in move_names:
        result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
            EnemyState(create_enemy_definition("goblin")),
            PlayerState(create_drifter("branoc")),
            move_name,
        )

        assert result.accepted
        assert result.reason is None


def test_all_four_drifter_structured_moves_are_resolver_compatible():
    drifter_ids = ("branoc", "azhvielle", "zhaivra", "joruun")

    for drifter_id in drifter_ids:
        for prototype_move in PlayerState(create_drifter(drifter_id)).combat_moves:
            actor = PlayerState(create_drifter(drifter_id))
            target = (
                actor
                if prototype_move.target == TargetType.SELF
                else EnemyState(create_enemy_definition("goblin"))
            )

            if prototype_move.resource_type == ResourceType.SUPER:
                actor.super_resource.gain(actor.super_resource.maximum)
            if prototype_move.mechanic == "infused_barb":
                actor.character_run_state.prepare_payload(
                    PreparedPayloadId.INFUSED_BARB,
                    FIRE_INFUSION_REQUIREMENTS,
                )

            combat_state = CombatState()
            result = CombatResolver(rng=ScriptedRng(1, 1)).resolve_move(
                actor,
                target,
                prototype_move.name,
                combat_state=combat_state,
                character_run_state=actor.character_run_state,
            )

            assert result.accepted, (
                f"{drifter_id} move {prototype_move.name!r} "
                f"should resolve through CombatResolver"
            )
            assert result.reason is None


def test_resolver_does_not_print_or_read_input(monkeypatch):
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))

    def fail(*args, **kwargs):
        raise AssertionError("interactive IO is not allowed")

    monkeypatch.setattr(builtins, "print", fail)
    monkeypatch.setattr(builtins, "input", fail)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        "Crestgrave Reaping",
    )

    assert result.accepted


def test_resolver_is_isolated_from_world_story_profile_and_duplicate_resources():
    import app.combat.resolver as resolver_module

    source = inspect.getsource(resolver_module)

    assert "StoryState" not in source
    assert "WorldState" not in source
    assert "profile" not in source
    assert "PlayerState" not in source
    assert "EnemyState" not in source
    assert "Health(" not in source
    assert "Mana(" not in source
    assert "Super(" not in source


def test_branoc_complete_brace_loop_is_durable_and_single_use():
    actor = PlayerState(create_drifter("branoc"))
    target = EnemyState(create_enemy_definition("goblin"))
    state = CombatState()
    resolver = CombatResolver(rng=RecordedRng(1, 100, 1, 100))

    brace = resolver.resolve_move(actor, actor, "Brace", combat_state=state)
    assert brace.accepted is True
    assert actor.mana_resource.current == actor.mana_resource.maximum - 5
    assert state.brace_incoming_protection_active(actor) is True
    assert state.brace_follow_up_damage_bonus_percent(actor, "heavy_attack") == 30

    incoming = resolver.resolve_move(
        PlayerState(create_drifter("branoc")),
        actor,
        "Crestgrave Reaping",
        combat_state=state,
    )
    assert incoming.accepted is True
    assert incoming.hit is True
    assert state.brace_incoming_protection_active(actor) is True

    heavy = resolver.resolve_move(
        actor,
        target,
        "Ironwake Dismemberment",
        combat_state=state,
    )
    assert heavy.accepted is True
    assert state.brace_follow_up_damage_bonus_percent(actor, "heavy_attack") == 0


def _damage_component(identity, defense_class, power, *, subtype=None, scales_with=None):
    return DamageComponent(
        identity=identity,
        subtype=subtype,
        defense_class=defense_class,
        power=power,
        scales_with=scales_with or (ScalingAttribute.NONE,),
    )


def _split_test_move(components, *, power=None, **kwargs):
    return make_move(
        name="split test",
        power=sum(component.power for component in components) if power is None else power,
        damage_type=DamageType.NONE,
        damage_components=components,
        **kwargs,
    )


def test_split_components_allocate_generic_mitigation_by_authored_power_share():
    move = _split_test_move(
        (
            _damage_component(
                DamageComponentIdentity.PHYSICAL,
                DamageDefenseClass.PHYSICAL,
                12,
            ),
            _damage_component(
                DamageComponentIdentity.MAGICAL,
                DamageDefenseClass.MAGICAL,
                12,
            ),
        ),
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleCombatant(
        effective_stats={
            "constitution": 40,
            "spirit": 20,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, move.name)

    assert result.damage == 17


def test_split_components_apply_brace_then_class_defend_to_each_component():
    move = _split_test_move(
        (
            _damage_component(
                DamageComponentIdentity.PHYSICAL,
                DamageDefenseClass.PHYSICAL,
                10,
            ),
            _damage_component(
                DamageComponentIdentity.ELEMENTAL,
                DamageDefenseClass.MAGICAL,
                10,
                subtype="lightning",
            ),
        ),
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
        defend_reductions={DamageType.PHYSICAL: 50, DamageType.MAGICAL: 20},
    )
    state = CombatState()
    state.activate_brace(target, incoming_reduction_percent=40)
    state.activate_defend(target)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == 11


def test_split_components_apply_minimum_once_after_sum_and_critical_once_per_move():
    move = _split_test_move(
        (
            _damage_component(
                DamageComponentIdentity.PHYSICAL,
                DamageDefenseClass.PHYSICAL,
                1,
            ),
            _damage_component(
                DamageComponentIdentity.MAGICAL,
                DamageDefenseClass.MAGICAL,
                1,
            ),
        ),
    )
    actor = SimpleCombatant(
        moves=(move,),
        generates_super=False,
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 100,
        },
    )
    sturdy_target = SimpleCombatant(
        effective_stats={
            "constitution": 100,
            "spirit": 100,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    rng = ScriptedRng(1, 1)

    result = CombatResolver(rng=rng).resolve_move(actor, sturdy_target, move.name)

    assert result.damage == 1
    assert result.critical is True
    assert rng.calls == [(1, 100), (1, 100)]


@pytest.mark.parametrize(
    "is_enemy, position, expected_damage",
    (
        (False, 8, 21),
        (False, 9, 21),
        (False, 10, 22),
        (True, 2, 21),
        (True, 1, 21),
        (True, 0, 22),
    ),
)
def test_momentum_outgoing_damage_bonus_is_symmetric(
    is_enemy,
    position,
    expected_damage,
):
    move = make_move(
        name="momentum strike",
        power=20,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor_type = SimpleEnemyCombatant if is_enemy else SimpleCombatant
    target_type = SimpleCombatant if is_enemy else SimpleEnemyCombatant
    actor = actor_type(moves=(move,), generates_super=False)
    target = target_type(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    state = CombatState()
    state.momentum.shift(position - 5)

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == expected_damage


@pytest.mark.parametrize(
    "target_is_enemy, position, expected_damage",
    (
        (False, 7, 20),
        (False, 8, 19),
        (False, 9, 19),
        (False, 10, 18),
        (True, 3, 20),
        (True, 2, 19),
        (True, 1, 19),
        (True, 0, 18),
    ),
)
def test_momentum_incoming_mitigation_is_symmetric(
    target_is_enemy,
    position,
    expected_damage,
):
    move = make_move(
        name="momentum strike",
        power=20,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    target_type = SimpleEnemyCombatant if target_is_enemy else SimpleCombatant
    actor_type = SimpleCombatant if target_is_enemy else SimpleEnemyCombatant
    actor = actor_type(moves=(move,), generates_super=False)
    target = target_type(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    state = CombatState()
    state.momentum.shift(position - 5)

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == expected_damage


@pytest.mark.parametrize(
    "power, expected_position",
    ((9, 6), (10, 7)),
)
def test_attack_momentum_uses_final_actual_damage_threshold(power, expected_position):
    move = make_move(
        name="threshold strike",
        power=power,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleEnemyCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    target.health.take_damage(target.health.current - 100)
    state = CombatState()

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == power
    assert state.momentum.position == expected_position


def test_attack_with_zero_actual_hp_damage_does_not_shift_momentum():
    move = make_move(
        name="zero-damage strike",
        power=20,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleEnemyCombatant()
    target.health.take_damage = lambda amount: None
    state = CombatState()
    state.momentum.shift(3)

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.accepted is True
    assert result.hit is True
    assert result.damage == 0
    assert state.momentum.position == 8


@pytest.mark.parametrize(
    "is_enemy, starting_position, expected_position",
    ((False, 4, 6), (True, 6, 4)),
)
def test_enhanced_attacks_cross_neutral_symmetrically(
    is_enemy,
    starting_position,
    expected_position,
):
    move = make_move(
        name="cross-neutral strike",
        power=11,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor_type = SimpleEnemyCombatant if is_enemy else SimpleCombatant
    target_type = SimpleCombatant if is_enemy else SimpleEnemyCombatant
    actor = actor_type(moves=(move,), generates_super=False)
    target = target_type(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    target.health.take_damage(target.health.current - 100)
    state = CombatState()
    state.momentum.shift(starting_position - 5)

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage >= 10
    assert state.momentum.position == expected_position


def test_split_attack_aggregates_actual_damage_for_one_momentum_contribution():
    move = _split_test_move(
        (
            _damage_component(
                DamageComponentIdentity.PHYSICAL,
                DamageDefenseClass.PHYSICAL,
                5,
            ),
            _damage_component(
                DamageComponentIdentity.MAGICAL,
                DamageDefenseClass.MAGICAL,
                5,
            ),
        ),
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleEnemyCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    target.health.take_damage(target.health.current - 100)
    state = CombatState()

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == 10
    assert state.momentum.position == 7


@pytest.mark.parametrize("defense", ("defend", "brace", "both"))
def test_active_defense_reduces_momentum_once_per_resolved_attack(defense):
    move = make_move(
        name="defended strike",
        power=40,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleEnemyCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
        defend_reductions={DamageType.PHYSICAL: 50},
    )
    state = CombatState()
    if defense in {"defend", "both"}:
        state.activate_defend(target)
    if defense in {"brace", "both"}:
        state.activate_brace(target, incoming_reduction_percent=40)

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage >= 10
    assert state.momentum.position == 6


def test_momentum_uses_pre_action_bonuses_then_shifts_for_later_actions():
    move = make_move(
        name="momentum strike",
        power=20,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleEnemyCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    state = CombatState()
    state.momentum.shift(2)

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == 20
    assert state.momentum.position == 9


@pytest.mark.parametrize(
    "is_enemy, position",
    ((False, 6), (True, 4)),
)
def test_momentum_critical_bonus_is_symmetric_and_uses_pre_action_state(
    is_enemy,
    position,
):
    move = make_move(
        name="critical momentum strike",
        power=10,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor_type = SimpleEnemyCombatant if is_enemy else SimpleCombatant
    target_type = SimpleCombatant if is_enemy else SimpleEnemyCombatant
    actor = actor_type(moves=(move,), generates_super=False)
    actor._effective_stats["intuition"] = 100
    target = target_type(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    state = CombatState()
    state.momentum.shift(position - 5)

    result = CombatResolver(rng=ScriptedRng(1, 17)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.critical is True


@pytest.mark.parametrize("is_enemy", (False, True))
def test_critical_shift_from_one_attack_only_affects_the_next_attack(is_enemy):
    move = make_move(
        name="sequential momentum strike",
        power=11,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor_type = SimpleEnemyCombatant if is_enemy else SimpleCombatant
    target_type = SimpleCombatant if is_enemy else SimpleEnemyCombatant
    actor = actor_type(moves=(move,), generates_super=False)
    actor._effective_stats["intuition"] = 10
    target_stats = {
        "constitution": 1,
        "spirit": 1,
        "intelligence": 10,
        "strength": 10,
        "dexterity": 10,
        "intuition": 10,
    }
    first_target = target_type(effective_stats=target_stats.copy())
    second_target = target_type(effective_stats=target_stats.copy())
    first_target.health.take_damage(first_target.health.current - 100)
    second_target.health.take_damage(second_target.health.current - 100)
    state = CombatState()
    resolver = CombatResolver(rng=ScriptedRng(1, 1, 1, 4))

    first = resolver.resolve_move(
        actor,
        first_target,
        move.name,
        combat_state=state,
    )
    first_position = 5 + (-2 if is_enemy else 2)
    assert state.momentum.position == first_position
    assert first.critical is False

    second = resolver.resolve_move(
        actor,
        second_target,
        move.name,
        combat_state=state,
    )

    assert second.critical is True
    assert state.momentum.position == 5 + (-4 if is_enemy else 4)


@pytest.mark.parametrize("critical_roll, expected", ((35, True), (36, False)))
def test_momentum_critical_bonus_respects_existing_critical_cap(
    critical_roll,
    expected,
):
    move = make_move(
        name="capped critical strike",
        power=1,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    actor._effective_stats["intuition"] = 100
    actor.combat_passive_effects = (
        PassiveCombatEffect(PassiveEffectKind.CRITICAL, 100),
    )
    target = SimpleEnemyCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    state = CombatState()
    state.momentum.shift(5)

    result = CombatResolver(rng=ScriptedRng(1, critical_roll)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.critical is expected


@pytest.mark.parametrize(
    "power, expected_damage, expected_position",
    ((7, 10, 7), (6, 9, 6)),
)
def test_critical_actual_hp_damage_controls_momentum_threshold(
    power,
    expected_damage,
    expected_position,
):
    move = make_move(
        name="critical threshold strike",
        power=power,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    actor._effective_stats["intuition"] = 100
    target = SimpleEnemyCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    target.health.take_damage(target.health.current - 100)
    state = CombatState()

    result = CombatResolver(rng=ScriptedRng(1, 1)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == expected_damage
    assert state.momentum.position == expected_position


def test_momentum_damage_flooring_follows_attacker_modifiers():
    move = make_move(
        name="rounded momentum strike",
        power=19,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    actor.combat_passive_effects = (
        PassiveCombatEffect(
            PassiveEffectKind.DAMAGE_OUTPUT,
            5,
            damage_class=DamageDefenseClass.PHYSICAL,
        ),
    )
    target = SimpleEnemyCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    state = CombatState()
    state.momentum.shift(5)

    result = CombatResolver(rng=ScriptedRng(1, 100)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == 20


def test_momentum_mitigation_follows_defense_before_critical_multiplier():
    move = make_move(
        name="mitigated momentum strike",
        power=4,
        scales_with=(ScalingAttribute.NONE,),
        damage_type=DamageType.PHYSICAL,
    )
    actor = SimpleEnemyCombatant(moves=(move,), generates_super=False)
    actor._effective_stats["intuition"] = 100
    target = SimpleCombatant(
        can_defend=True,
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
        defend_reductions={DamageType.PHYSICAL: 33},
    )
    state = CombatState()
    state.momentum.shift(5)
    state.activate_defend(target)

    result = CombatResolver(rng=ScriptedRng(1, 1)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == 3
    assert state.momentum.position == 10


@pytest.mark.parametrize("outcome", ("miss", "healing", "rejected", "same_faction"))
def test_non_opposing_or_non_damaging_actions_do_not_shift_momentum(outcome):
    state = CombatState()
    state.momentum.shift(3)
    if outcome == "healing":
        move = make_move(
            name="self heal",
            kind=MoveKind.HEALING,
            power=10,
            scales_with=(ScalingAttribute.NONE,),
            target=TargetType.SELF,
            damage_type=DamageType.HEALING,
        )
        actor = SimpleCombatant(moves=(move,), generates_super=False)
        actor.health.take_damage(10)
        target = actor
        rng = ScriptedRng(1)
    elif outcome == "rejected":
        move = make_move(
            name="unaffordable strike",
            resource_type=ResourceType.MANA,
            resource_cost=1000,
            scales_with=(ScalingAttribute.NONE,),
        )
        actor = SimpleCombatant(moves=(move,), generates_super=False)
        target = SimpleEnemyCombatant()
        rng = ScriptedRng()
    else:
        move = make_move(
            name="non-shifting strike",
            accuracy=0 if outcome == "miss" else 100,
            scales_with=(ScalingAttribute.NONE,),
        )
        actor = SimpleCombatant(moves=(move,), generates_super=False)
        target = (
            SimpleCombatant()
            if outcome == "same_faction"
            else SimpleEnemyCombatant()
        )
        rng = ScriptedRng(100, 100) if outcome == "miss" else ScriptedRng(1, 100)

    result = CombatResolver(rng=rng).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    if outcome == "miss":
        assert result.hit is False
    else:
        assert result.accepted is (outcome != "rejected")
    assert state.momentum.position == 8


def test_unattributed_environmental_damage_does_not_shift_momentum():
    target = SimpleCombatant()
    state = CombatState()
    state.momentum.shift(3)

    result = CombatResolver(rng=ScriptedRng()).resolve_environmental_physical_damage(
        target,
        10,
        combat_state=state,
    )

    assert result.damage > 0
    assert state.momentum.position == 8


def test_gravemantle_self_backlash_does_not_increase_attack_momentum_damage():
    move = Move(
        name="backlash momentum test",
        kind=MoveKind.DAMAGE,
        resource_type=ResourceType.NONE,
        resource_cost=0,
        power=2,
        scales_with=(ScalingAttribute.NONE,),
        accuracy=100,
        target=TargetType.ENEMY,
        damage_type=DamageType.MAGICAL,
        mechanic="gravemantle_rupture",
        description="A low-damage spell with authored self-backlash.",
        is_spell=True,
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleEnemyCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 10,
            "strength": 10,
            "dexterity": 10,
            "intuition": 10,
        },
    )
    target.health.take_damage(target.health.current - 60)
    state = CombatState()

    result = CombatResolver(rng=ScriptedRng(1, 100, 1, 6)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=state,
    )

    assert result.damage == 2
    assert actor.health.current < actor.health.maximum
    assert any(
        outcome.outcome_type is CombatOutcomeType.BACKLASH_DAMAGE
        and outcome.amount == 6
        for outcome in result.outcomes
    )
    assert state.momentum.position == 6


@pytest.mark.parametrize(
    "identity, subtype, resistances, weaknesses, expected",
    (
        (
            DamageComponentIdentity.ELEMENTAL,
            "fire",
            ((DamageComponentIdentity.ELEMENTAL, "fire"),),
            (),
            15,
        ),
        (
            DamageComponentIdentity.ALCHEMICAL,
            "poison",
            ((DamageComponentIdentity.ALCHEMICAL, "poison"),),
            (),
            15,
        ),
        (
            DamageComponentIdentity.ELEMENTAL,
            "fire",
            (),
            ((DamageComponentIdentity.ELEMENTAL, "fire"),),
            25,
        ),
        (
            DamageComponentIdentity.ELEMENTAL,
            "fire",
            ((DamageComponentIdentity.ELEMENTAL, "ice"),),
            (),
            20,
        ),
        (
            DamageComponentIdentity.ELEMENTAL,
            "fire",
            ((DamageComponentIdentity.ALCHEMICAL, "fire"),),
            (),
            20,
        ),
    ),
)
def test_elemental_and_alchemical_identity_modifiers_match_exactly(
    identity, subtype, resistances, weaknesses, expected
):
    move = _split_test_move(
        (
            _damage_component(
                identity,
                DamageDefenseClass.MAGICAL,
                20,
                subtype=subtype,
            ),
        ),
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleCombatant(
        effective_stats={
            "constitution": 1,
            "spirit": 1,
            "intelligence": 1,
            "strength": 1,
            "dexterity": 1,
            "intuition": 1,
        },
        damage_resistances=resistances,
        damage_weaknesses=weaknesses,
    )

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(actor, target, move.name)

    assert result.damage == expected


def test_component_identity_multiplier_follows_generic_mitigation_before_brace_and_defend():
    move = _split_test_move(
        (
            _damage_component(
                DamageComponentIdentity.ELEMENTAL,
                DamageDefenseClass.PHYSICAL,
                20,
                subtype="fire",
            ),
        ),
    )
    actor = SimpleCombatant(moves=(move,), generates_super=False)
    target = SimpleCombatant(
        effective_stats={
            "constitution": 8,
            "spirit": 1,
            "intelligence": 1,
            "strength": 10,
            "dexterity": 1,
            "intuition": 1,
        },
        defend_reductions={DamageType.PHYSICAL: 50},
        damage_resistances=((DamageComponentIdentity.ELEMENTAL, "fire"),),
    )
    combat_state = CombatState()
    combat_state.activate_brace(target, incoming_reduction_percent=40)
    combat_state.activate_defend(target)

    result = CombatResolver(rng=ScriptedRng(1)).resolve_move(
        actor,
        target,
        move.name,
        combat_state=combat_state,
    )

    assert result.damage == 4


def test_environmental_physical_damage_uses_existing_mitigation_brace_and_defend():
    target = SimpleCombatant(
        effective_stats={
            "constitution": 8,
            "spirit": 8,
            "intelligence": 8,
            "strength": 10,
            "dexterity": 8,
            "intuition": 8,
        },
        defend_reductions={DamageType.PHYSICAL: 50},
    )
    state = CombatState()
    state.activate_brace(target, incoming_reduction_percent=40)
    state.activate_defend(target)
    before = target.health.current

    result = CombatResolver(rng=ScriptedRng(1)).resolve_environmental_physical_damage(
        target,
        20,
        combat_state=state,
    )

    # 20 - 2 CON mitigation = 18; Brace leaves 11; Defend leaves 6.
    assert result.damage == 6
    assert target.health.current == before - 6
