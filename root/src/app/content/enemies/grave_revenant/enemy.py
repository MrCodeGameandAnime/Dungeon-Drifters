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
    archetype_id='grave_revenant',
    name='Grave Revenant',
    stats=StatBlockSpec(
                constitution=11,
                spirit=4,
                intelligence=3,
                strength=11,
                dexterity=6,
                intuition=6,
            ),
    hp=146,
    mana=0,
    exp_reward=240,
    gold_reward=15,
    rank=EnemyRank.ELITE,
    role=EnemyRole.BRUTE,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=13,
                spirit=5,
                intelligence=4,
                strength=13,
                dexterity=7,
                intuition=8,
            ),
                hp=175,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_fiber', 1, 3000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=16,
                spirit=6,
                intelligence=5,
                strength=16,
                dexterity=8,
                intuition=9,
            ),
                hp=210,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_fiber', 1, 3000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=19,
                spirit=7,
                intelligence=6,
                strength=19,
                dexterity=10,
                intuition=11,
            ),
                hp=252,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_fiber', 1, 3000),)
            )
    ),
    moves=(Move(
            name='Deathbound Cleave',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=16,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Relentless Advance',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=22,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=84,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Funeral Stroke',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=27,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=74,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_fiber', 1),),
)


__all__ = ["ENEMY"]
