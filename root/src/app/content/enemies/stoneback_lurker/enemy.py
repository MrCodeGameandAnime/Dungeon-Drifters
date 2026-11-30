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
    archetype_id='stoneback_lurker',
    name='Stoneback Lurker',
    stats=StatBlockSpec(
                constitution=9,
                spirit=2,
                intelligence=1,
                strength=6,
                dexterity=2,
                intuition=2,
            ),
    hp=110,
    mana=0,
    exp_reward=100,
    gold_reward=6,
    rank=EnemyRank.SPECIALIST,
    role=EnemyRole.BRUTE,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.DEFEND}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=11,
                spirit=2,
                intelligence=1,
                strength=7,
                dexterity=2,
                intuition=2,
            ),
                hp=132,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_metal', 1, 2500),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=13,
                spirit=3,
                intelligence=1,
                strength=9,
                dexterity=3,
                intuition=3,
            ),
                hp=158,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_metal', 1, 2500),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=16,
                spirit=3,
                intelligence=2,
                strength=10,
                dexterity=3,
                intuition=3,
            ),
                hp=190,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_metal', 1, 2500),)
            )
    ),
    moves=(Move(
            name='Carapace Bash',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=11,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=90,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Crushing Roll',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=17,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=76,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_metal', 1),),
)


__all__ = ["ENEMY"]
