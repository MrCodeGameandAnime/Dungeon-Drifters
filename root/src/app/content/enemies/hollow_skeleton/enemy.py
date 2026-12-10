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
    archetype_id='hollow_skeleton',
    name='Hollow Skeleton',
    stats=StatBlockSpec(
                constitution=4,
                spirit=1,
                intelligence=1,
                strength=5,
                dexterity=3,
                intuition=2,
            ),
    hp=63,
    mana=0,
    exp_reward=90,
    gold_reward=6,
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
                spirit=2,
                intelligence=2,
                strength=6,
                dexterity=4,
                intuition=3,
            ),
                hp=75,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_metal', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=6,
                spirit=2,
                intelligence=2,
                strength=7,
                dexterity=5,
                intuition=3,
            ),
                hp=90,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_metal', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=7,
                spirit=2,
                intelligence=2,
                strength=8,
                dexterity=6,
                intuition=4,
            ),
                hp=108,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_metal', 1, 2000),)
            )
    ),
    moves=(Move(
            name='Rusted Slash',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=10,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=90,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Rattling Strike',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=14,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=82,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_metal', 1),),
)


__all__ = ["ENEMY"]
