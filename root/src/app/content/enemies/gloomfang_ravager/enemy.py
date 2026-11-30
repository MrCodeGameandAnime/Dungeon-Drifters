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
    archetype_id='gloomfang_ravager',
    name='Gloomfang Ravager',
    stats=StatBlockSpec(
                constitution=7,
                spirit=2,
                intelligence=2,
                strength=10,
                dexterity=10,
                intuition=5,
            ),
    hp=140,
    mana=0,
    exp_reward=160,
    gold_reward=8,
    rank=EnemyRank.ELITE,
    role=EnemyRole.BRUTE,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=8,
                spirit=2,
                intelligence=2,
                strength=12,
                dexterity=12,
                intuition=6,
            ),
                hp=168,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_timber', 1, 3000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=10,
                spirit=3,
                intelligence=3,
                strength=14,
                dexterity=14,
                intuition=7,
            ),
                hp=202,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_timber', 1, 3000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=12,
                spirit=3,
                intelligence=3,
                strength=17,
                dexterity=17,
                intuition=9,
            ),
                hp=242,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_timber', 1, 3000),)
            )
    ),
    moves=(Move(
            name='Gloomfang Rend',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=14,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=94,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Savage Pounce',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=19,
            scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.DEXTERITY),
            accuracy=84,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        ), Move(
            name="Predator's Fury",
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=23,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=72,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_timber', 1),),
)


__all__ = ["ENEMY"]
