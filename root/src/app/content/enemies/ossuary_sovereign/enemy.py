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
    archetype_id='ossuary_sovereign',
    name='Ossuary Sovereign',
    stats=StatBlockSpec(
                constitution=14,
                spirit=11,
                intelligence=12,
                strength=13,
                dexterity=7,
                intuition=10,
            ),
    hp=306,
    mana=76,
    exp_reward=500,
    gold_reward=32,
    rank=EnemyRank.BOSS,
    role=EnemyRole.BOSS,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.MAGIC}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=17,
                spirit=13,
                intelligence=14,
                strength=15,
                dexterity=8,
                intuition=12,
            ),
                hp=367,
                mana=92,
                item_drops=(ItemDropSpec('grade_ii_cores', 1, 10000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=20,
                spirit=16,
                intelligence=17,
                strength=18,
                dexterity=10,
                intuition=14,
            ),
                hp=440,
                mana=110,
                item_drops=(ItemDropSpec('grade_iii_cores', 1, 10000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=24,
                spirit=19,
                intelligence=20,
                strength=22,
                dexterity=12,
                intuition=17,
            ),
                hp=528,
                mana=132,
                item_drops=(ItemDropSpec('grade_iv_cores', 1, 10000),)
            )
    ),
    moves=(Move(
            name='Ossuary Blade',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=21,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Grave Command',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=26,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=84,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Necrotic Crown',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=12,
            power=24,
            scales_with=(ScalingAttribute.INTELLIGENCE, ScalingAttribute.SPIRIT),
            accuracy=86,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic='basic_attack',
            description='A single-target magical attack.'
        ), Move(
            name='Kingdom of Dust',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=20,
            power=32,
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
