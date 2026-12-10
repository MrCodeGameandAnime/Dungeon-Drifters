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
    archetype_id='reliquary_scribe',
    name='Reliquary Scribe',
    stats=StatBlockSpec(
                constitution=4,
                spirit=9,
                intelligence=9,
                strength=2,
                dexterity=5,
                intuition=8,
            ),
    hp=49,
    mana=43,
    exp_reward=190,
    gold_reward=16,
    rank=EnemyRank.SPECIALIST,
    role=EnemyRole.CASTER,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.MAGIC}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=5,
                spirit=10,
                intelligence=11,
                strength=2,
                dexterity=6,
                intuition=9,
            ),
                hp=59,
                mana=52,
                item_drops=(ItemDropSpec('grade_ii_cores', 1, 1500),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=6,
                spirit=12,
                intelligence=13,
                strength=3,
                dexterity=7,
                intuition=11,
            ),
                hp=71,
                mana=62,
                item_drops=(ItemDropSpec('grade_iii_cores', 1, 1500),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=7,
                spirit=15,
                intelligence=16,
                strength=3,
                dexterity=8,
                intuition=13,
            ),
                hp=85,
                mana=75,
                item_drops=(ItemDropSpec('grade_iv_cores', 1, 1500),)
            )
    ),
    moves=(Move(
            name='Inscribed Staff',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=9,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Sealed Verse',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=8,
            power=15,
            scales_with=(ScalingAttribute.INTELLIGENCE, ScalingAttribute.SPIRIT),
            accuracy=90,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic='basic_attack',
            description='A single-target magical attack.'
        ), Move(
            name='Forbidden Testament',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=14,
            power=22,
            scales_with=(ScalingAttribute.INTELLIGENCE,),
            accuracy=80,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic='heavy_attack',
            description='A single-target magical attack.'
        )),
    item_drops=(),
)


__all__ = ["ENEMY"]
