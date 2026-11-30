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
    archetype_id='burrowmaw',
    name='Burrowmaw',
    stats=StatBlockSpec(
                constitution=15,
                spirit=3,
                intelligence=2,
                strength=15,
                dexterity=5,
                intuition=6,
            ),
    hp=280,
    mana=0,
    exp_reward=280,
    gold_reward=15,
    rank=EnemyRank.BOSS,
    role=EnemyRole.BOSS,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=18,
                spirit=4,
                intelligence=2,
                strength=18,
                dexterity=6,
                intuition=7,
            ),
                hp=336,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_cores', 1, 10000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=22,
                spirit=4,
                intelligence=3,
                strength=22,
                dexterity=7,
                intuition=9,
            ),
                hp=403,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_cores', 1, 10000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=26,
                spirit=5,
                intelligence=3,
                strength=26,
                dexterity=9,
                intuition=10,
            ),
                hp=484,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_cores', 1, 10000),)
            )
    ),
    moves=(Move(
            name='Crushing Jaws',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=19,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Tremor Slam',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=23,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=82,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Abyssal Rend',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=27,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=75,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Devouring Charge',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=30,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=68,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('goblin_lord_core', 1),),
)


__all__ = ["ENEMY"]
