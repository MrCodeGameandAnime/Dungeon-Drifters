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
    archetype_id='graveguard',
    name='Graveguard',
    stats=StatBlockSpec(
                constitution=10,
                spirit=2,
                intelligence=2,
                strength=8,
                dexterity=3,
                intuition=3,
            ),
    hp=104,
    mana=0,
    exp_reward=140,
    gold_reward=9,
    rank=EnemyRank.SPECIALIST,
    role=EnemyRole.BRUTE,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.DEFEND}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=12,
                spirit=3,
                intelligence=3,
                strength=9,
                dexterity=3,
                intuition=4,
            ),
                hp=125,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_metal', 1, 2500),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=14,
                spirit=3,
                intelligence=3,
                strength=11,
                dexterity=4,
                intuition=5,
            ),
                hp=150,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_metal', 1, 2500),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=17,
                spirit=4,
                intelligence=4,
                strength=13,
                dexterity=5,
                intuition=6,
            ),
                hp=180,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_metal', 1, 2500),)
            )
    ),
    moves=(Move(
            name='Grave Mace',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=13,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Burial Slam',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=19,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=80,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_metal', 1),),
)


__all__ = ["ENEMY"]
