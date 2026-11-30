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
    archetype_id='varkh_lancer',
    name='Varkh Lancer',
    stats=StatBlockSpec(
                constitution=5,
                spirit=2,
                intelligence=3,
                strength=7,
                dexterity=8,
                intuition=5,
            ),
    hp=88,
    mana=0,
    exp_reward=100,
    gold_reward=7,
    rank=EnemyRank.SPECIALIST,
    role=EnemyRole.MELEE_SKIRMISHER,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=6,
                spirit=2,
                intelligence=3,
                strength=8,
                dexterity=10,
                intuition=6,
            ),
                hp=105,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_timber', 1, 2500),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=7,
                spirit=2,
                intelligence=4,
                strength=10,
                dexterity=12,
                intuition=7,
            ),
                hp=126,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_timber', 1, 2500),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=9,
                spirit=3,
                intelligence=4,
                strength=12,
                dexterity=14,
                intuition=9,
            ),
                hp=151,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_timber', 1, 2500),)
            )
    ),
    moves=(Move(
            name='Piercing Thrust',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=12,
            scales_with=(ScalingAttribute.DEXTERITY,),
            accuracy=96,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Stonepiercer',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=17,
            scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.DEXTERITY),
            accuracy=84,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_timber', 1),),
)


__all__ = ["ENEMY"]
