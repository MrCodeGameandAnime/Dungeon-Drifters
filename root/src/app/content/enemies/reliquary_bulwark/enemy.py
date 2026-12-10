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
    archetype_id='reliquary_bulwark',
    name='Reliquary Bulwark',
    stats=StatBlockSpec(
                constitution=11,
                spirit=3,
                intelligence=2,
                strength=8,
                dexterity=2,
                intuition=3,
            ),
    hp=90,
    mana=0,
    exp_reward=170,
    gold_reward=15,
    rank=EnemyRank.SPECIALIST,
    role=EnemyRole.BRUTE,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.DEFEND}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=13,
                spirit=3,
                intelligence=3,
                strength=9,
                dexterity=3,
                intuition=4,
            ),
                hp=108,
                mana=0,
                item_drops=(ItemDropSpec('grade_ii_metal', 1, 3000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=16,
                spirit=4,
                intelligence=3,
                strength=11,
                dexterity=3,
                intuition=5,
            ),
                hp=129,
                mana=0,
                item_drops=(ItemDropSpec('grade_iii_metal', 1, 3000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=19,
                spirit=5,
                intelligence=4,
                strength=13,
                dexterity=4,
                intuition=6,
            ),
                hp=155,
                mana=0,
                item_drops=(ItemDropSpec('grade_iv_metal', 1, 3000),)
            )
    ),
    moves=(Move(
            name='Vault Hammer',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=14,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=90,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='basic_attack',
            description='A single-target physical attack.'
        ), Move(
            name='Bastion Crush',
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=21,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=78,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic='heavy_attack',
            description='A single-target physical attack.'
        )),
    item_drops=(('grade_i_metal', 1),),
)


__all__ = ["ENEMY"]
