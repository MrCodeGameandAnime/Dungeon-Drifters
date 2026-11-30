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
    archetype_id='cave_skitterer',
    name='Cave Skitterer',
    stats=StatBlockSpec(
                constitution=1,
                spirit=1,
                intelligence=1,
                strength=2,
                dexterity=7,
                intuition=3,
            ),
    hp=45,
    mana=0,
    exp_reward=45,
    gold_reward=2,
    rank=EnemyRank.COMMON,
    role=EnemyRole.MELEE_SKIRMISHER,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=1,
                spirit=1,
                intelligence=1,
                strength=2,
                dexterity=8,
                intuition=4,
            ),
                hp=54,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_fiber', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=1,
                spirit=1,
                intelligence=1,
                strength=3,
                dexterity=10,
                intuition=4,
            ),
                hp=65,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_fiber', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=2,
                spirit=2,
                intelligence=2,
                strength=3,
                dexterity=12,
                intuition=5,
            ),
                hp=78,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_fiber', 1, 2000),)
            )
    ),
    moves=(Move(
            name='Scuttling Bite',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=7,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=96,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Raking Claws',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=10,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=85,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_fiber', 1),),
)


__all__ = ["ENEMY"]
