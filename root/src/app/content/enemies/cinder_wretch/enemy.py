from app.combat.move import (
    DamageType,
    Move,
    MoveKind,
    ResourceType,
    ScalingAttribute,
    TargetType,
)
from app.content.enemy_spec import EnemySpec, EnemyTierSpec, ItemDropSpec, StatBlockSpec
from app.enemies.definition import EnemyBehavior, EnemyCapability, EnemyRank, EnemyRole


ENEMY = EnemySpec(
    archetype_id='cinder_wretch',
    name='Cinder Wretch',
    stats=StatBlockSpec(
                constitution=4,
                spirit=3,
                intelligence=2,
                strength=5,
                dexterity=6,
                intuition=4,
            ),
    hp=41,
    mana=0,
    exp_reward=100,
    gold_reward=8,
    rank=EnemyRank.COMMON,
    role=EnemyRole.MELEE_SKIRMISHER,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=5,
                spirit=3,
                intelligence=3,
                strength=6,
                dexterity=7,
                intuition=5,
            ),
                hp=49,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_fiber', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=6,
                spirit=4,
                intelligence=3,
                strength=7,
                dexterity=8,
                intuition=6,
            ),
                hp=58,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_fiber', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=7,
                spirit=5,
                intelligence=4,
                strength=8,
                dexterity=10,
                intuition=7,
            ),
                hp=70,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_fiber', 1, 2000),)
            )
    ),
    moves=(Move(
            name='Cinder Claw',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=10,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Distorted Lunge',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=15,
            scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.DEXTERITY),
            accuracy=80,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_fiber', 1),),
)


__all__ = ["ENEMY"]
