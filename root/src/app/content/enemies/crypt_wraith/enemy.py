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
    archetype_id='crypt_wraith',
    name='Crypt Wraith',
    stats=StatBlockSpec(
                constitution=3,
                spirit=9,
                intelligence=10,
                strength=1,
                dexterity=6,
                intuition=7,
            ),
    hp=56,
    mana=45,
    exp_reward=170,
    gold_reward=11,
    rank=EnemyRank.SPECIALIST,
    role=EnemyRole.CASTER,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.MAGIC}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=3,
                spirit=11,
                intelligence=12,
                strength=2,
                dexterity=8,
                intuition=8,
            ),
                hp=67,
                mana=54,
                item_drops=(ItemDropSpec('grade_ii_cores', 1, 1500),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=4,
                spirit=13,
                intelligence=14,
                strength=2,
                dexterity=9,
                intuition=10,
            ),
                hp=80,
                mana=65,
                item_drops=(ItemDropSpec('grade_iii_cores', 1, 1500),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=5,
                spirit=16,
                intelligence=17,
                strength=2,
                dexterity=11,
                intuition=12,
            ),
                hp=96,
                mana=78,
                item_drops=(ItemDropSpec('grade_iv_cores', 1, 1500),)
            )
    ),
    moves=(Move(
            name='Spectral Touch',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=9,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=94,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Soulfire',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=8,
            power=16,
            scales_with=(ScalingAttribute.INTELLIGENCE,),
            accuracy=90,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic='basic_attack',
            description='A single-target magical attack.'
        ), Move(
            name='Hollow Invocation',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=14,
            power=22,
            scales_with=(ScalingAttribute.INTELLIGENCE, ScalingAttribute.SPIRIT),
            accuracy=80,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic='heavy_attack',
            description='A single-target magical attack.'
        )),
    item_drops=(),
)


__all__ = ["ENEMY"]
