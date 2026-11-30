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
    archetype_id='reliquary_servitor',
    name='Reliquary Servitor',
    stats=StatBlockSpec(
                constitution=6,
                spirit=2,
                intelligence=2,
                strength=6,
                dexterity=4,
                intuition=3,
            ),
    hp=49,
    mana=0,
    exp_reward=110,
    gold_reward=10,
    rank=EnemyRank.COMMON,
    role=EnemyRole.BRUTE,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=7,
                spirit=3,
                intelligence=3,
                strength=8,
                dexterity=5,
                intuition=3,
            ),
                hp=59,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_timber', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=8,
                spirit=3,
                intelligence=3,
                strength=9,
                dexterity=6,
                intuition=4,
            ),
                hp=71,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_timber', 1, 2000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=10,
                spirit=4,
                intelligence=4,
                strength=11,
                dexterity=7,
                intuition=5,
            ),
                hp=85,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_timber', 1, 2000),)
            )
    ),
    moves=(Move(
            name='Relic Strike',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=11,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Stonehand',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=15,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=80,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_timber', 1),),
)


__all__ = ["ENEMY"]
