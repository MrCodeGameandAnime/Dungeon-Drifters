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
    archetype_id='venomfang_spider',
    name='Venomfang Spider',
    stats=StatBlockSpec(
                constitution=3,
                spirit=1,
                intelligence=2,
                strength=3,
                dexterity=9,
                intuition=5,
            ),
    hp=65,
    mana=0,
    exp_reward=75,
    gold_reward=4,
    rank=EnemyRank.SPECIALIST,
    role=EnemyRole.MELEE_SKIRMISHER,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=4,
                spirit=1,
                intelligence=2,
                strength=4,
                dexterity=11,
                intuition=6,
            ),
                hp=78,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_fiber', 1, 2500),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=4,
                spirit=1,
                intelligence=3,
                strength=4,
                dexterity=13,
                intuition=7,
            ),
                hp=94,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_fiber', 1, 2500),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=5,
                spirit=2,
                intelligence=3,
                strength=5,
                dexterity=16,
                intuition=9,
            ),
                hp=112,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_fiber', 1, 2500),)
            )
    ),
    moves=(Move(
            name='Fang Pierce',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=10,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=94,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Venomous Lunge',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=15,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=82,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_fiber', 1),),
)


__all__ = ["ENEMY"]
