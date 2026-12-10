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
    archetype_id='varkh_scout',
    name='Varkh Scout',
    stats=StatBlockSpec(
                constitution=3,
                spirit=2,
                intelligence=2,
                strength=4,
                dexterity=8,
                intuition=4,
            ),
    hp=63,
    mana=0,
    exp_reward=70,
    gold_reward=5,
    rank=EnemyRank.COMMON,
    role=EnemyRole.MELEE_SKIRMISHER,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=4,
                spirit=2,
                intelligence=2,
                strength=5,
                dexterity=9,
                intuition=5,
            ),
                hp=75,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_fiber', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=5,
                spirit=2,
                intelligence=2,
                strength=6,
                dexterity=11,
                intuition=6,
            ),
                hp=90,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_fiber', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=6,
                spirit=3,
                intelligence=3,
                strength=7,
                dexterity=13,
                intuition=7,
            ),
                hp=108,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_fiber', 1, 2000),)
            )
    ),
    moves=(Move(
            name='Serrated Cut',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=9,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=96,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Crossing Slash',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=13,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=88,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_fiber', 1),),
)


__all__ = ["ENEMY"]
