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
    archetype_id='varkh_overlord',
    name='Varkh Overlord',
    stats=StatBlockSpec(
                constitution=13,
                spirit=8,
                intelligence=8,
                strength=14,
                dexterity=10,
                intuition=10,
            ),
    hp=283,
    mana=50,
    exp_reward=380,
    gold_reward=25,
    rank=EnemyRank.BOSS,
    role=EnemyRole.BOSS,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.MAGIC}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=16,
                spirit=10,
                intelligence=10,
                strength=17,
                dexterity=12,
                intuition=12,
            ),
                hp=340,
                mana=60,
                item_drops=(ItemDropSpec('grade_ii_cores', 1, 10000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=19,
                spirit=12,
                intelligence=12,
                strength=20,
                dexterity=14,
                intuition=14,
            ),
                hp=408,
                mana=72,
                item_drops=(ItemDropSpec('grade_iii_cores', 1, 10000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=23,
                spirit=14,
                intelligence=14,
                strength=24,
                dexterity=17,
                intuition=17,
            ),
                hp=490,
                mana=86,
                item_drops=(ItemDropSpec('grade_iv_cores', 1, 10000),)
            )
    ),
    moves=(Move(
            name="Sovereign's Blade",
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=19,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=94,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Subjugation',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=25,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=84,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Blackstone Invocation',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=10,
            power=21,
            scales_with=(ScalingAttribute.INTELLIGENCE, ScalingAttribute.SPIRIT),
            accuracy=88,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic='basic_attack',
            description='A single-target magical attack.'
        ), Move(
            name="Dominion's End",
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=17,
            power=30,
            scales_with=(ScalingAttribute.INTELLIGENCE,),
            accuracy=76,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic='heavy_attack',
            description='A single-target magical attack.'
        )),
    item_drops=(('goblin_lord_core', 1),),
)


__all__ = ["ENEMY"]
