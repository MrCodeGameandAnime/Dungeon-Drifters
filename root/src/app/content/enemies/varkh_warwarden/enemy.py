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
    archetype_id='varkh_warwarden',
    name='Varkh Warwarden',
    stats=StatBlockSpec(
                constitution=10,
                spirit=3,
                intelligence=3,
                strength=11,
                dexterity=7,
                intuition=6,
            ),
    hp=138,
    mana=0,
    exp_reward=190,
    gold_reward=12,
    rank=EnemyRank.ELITE,
    role=EnemyRole.BRUTE,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.DEFEND}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=12,
                spirit=4,
                intelligence=4,
                strength=13,
                dexterity=8,
                intuition=7,
            ),
                hp=165,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_metal', 1, 3000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=14,
                spirit=5,
                intelligence=5,
                strength=16,
                dexterity=10,
                intuition=8,
            ),
                hp=198,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_metal', 1, 3000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=17,
                spirit=6,
                intelligence=6,
                strength=19,
                dexterity=12,
                intuition=10,
            ),
                hp=238,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_metal', 1, 3000),)
            )
    ),
    moves=(Move(
            name="Warden's Cleave",
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=15,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=94,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Bonebreaker',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=21,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=82,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Severing Arc',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=25,
            scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.DEXTERITY),
            accuracy=74,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_metal', 1),),
)


__all__ = ["ENEMY"]
