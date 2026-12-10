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
    archetype_id='varkh_seer',
    name='Varkh Seer',
    stats=StatBlockSpec(
                constitution=3,
                spirit=8,
                intelligence=8,
                strength=3,
                dexterity=5,
                intuition=7,
            ),
    hp=71,
    mana=33,
    exp_reward=130,
    gold_reward=9,
    rank=EnemyRank.SPECIALIST,
    role=EnemyRole.CASTER,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.MAGIC}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=4,
                spirit=9,
                intelligence=10,
                strength=3,
                dexterity=6,
                intuition=8,
            ),
                hp=85,
                mana=40,
                item_drops=(ItemDropSpec('grade_ii_cores', 1, 1500),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=5,
                spirit=11,
                intelligence=12,
                strength=4,
                dexterity=7,
                intuition=10,
            ),
                hp=102,
                mana=48,
                item_drops=(ItemDropSpec('grade_iii_cores', 1, 1500),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=6,
                spirit=13,
                intelligence=14,
                strength=4,
                dexterity=9,
                intuition=12,
            ),
                hp=122,
                mana=58,
                item_drops=(ItemDropSpec('grade_iv_cores', 1, 1500),)
            )
    ),
    moves=(Move(
            name='Ritual Blade',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=8,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Deepfire',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=6,
            power=13,
            scales_with=(ScalingAttribute.INTELLIGENCE,),
            accuracy=90,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic='basic_attack',
            description='A single-target magical attack.'
        ), Move(
            name='Umbral Lance',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=11,
            power=18,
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
