from app.combat.move import (
    DamageComponent,
    DamageComponentIdentity,
    DamageDefenseClass,
    DamageType,
    Move,
    MoveKind,
    ResourceType,
    ScalingAttribute,
    TargetType,
)
from app.content.enemy_spec import EnemySpec, EnemyTierSpec, StatBlockSpec
from app.enemies.definition import EnemyBehavior, EnemyCapability, EnemyRank, EnemyRole
from app.content.enemy_spec import ItemDropSpec

ENEMY = EnemySpec(
    archetype_id='goblin_lord',
    name='Goblin Lord',
    stats=StatBlockSpec(
                constitution=10,
                spirit=7,
                intelligence=7,
                strength=11,
                dexterity=6,
                intuition=9,
            ),
    hp=220,
    mana=30,
    exp_reward=200,
    gold_reward=10,
    rank=EnemyRank.BOSS,
    role=EnemyRole.BOSS,
    behavior=EnemyBehavior.AGGRESSIVE,
    capabilities=frozenset({EnemyCapability.BASIC_ATTACKS, EnemyCapability.MAGIC}),
    supported_tiers=(0, 1, 2, 3),
    tier_profiles=(
        EnemyTierSpec(
                tier=1,
                stats=StatBlockSpec(
                constitution=12,
                spirit=8,
                intelligence=8,
                strength=13,
                dexterity=7,
                intuition=10,
            ),
                hp=265,
                mana=35,
                item_drops=(ItemDropSpec('grade_ii_cores', 1, 10000),)
            ),
        EnemyTierSpec(
                tier=2,
                stats=StatBlockSpec(
                constitution=14,
                spirit=9,
                intelligence=9,
                strength=15,
                dexterity=8,
                intuition=11,
            ),
                hp=330,
                mana=40,
                item_drops=(ItemDropSpec('grade_iii_cores', 1, 10000),)
            ),
        EnemyTierSpec(
                tier=3,
                stats=StatBlockSpec(
                constitution=16,
                spirit=10,
                intelligence=10,
                strength=17,
                dexterity=9,
                intuition=12,
            ),
                hp=396,
                mana=48,
                item_drops=(ItemDropSpec('grade_iv_cores', 1, 10000),)
            )
    ),
    moves=(
        Move(
            name="King\u2019s Cleaver",
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=18,
            scales_with=(ScalingAttribute.STRENGTH,),
            accuracy=92,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic="basic_attack",
            description="The Goblin Lord swings its enormous cleaver with practiced authority.",
        ),
        Move(
            name="Iron Decree",
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.NONE,
            resource_cost=0,
            power=25,
            scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.INTUITION),
            accuracy=80,
            target=TargetType.ENEMY,
            damage_type=DamageType.PHYSICAL,
            mechanic="heavy_attack",
            description="The Lord commits its full weight to a crushing blow meant to end resistance immediately.",
        ),
        Move(
            name="Black Banner Flame",
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=8,
            power=17,
            scales_with=(ScalingAttribute.INTELLIGENCE, ScalingAttribute.SPIRIT),
            accuracy=88,
            target=TargetType.ENEMY,
            damage_type=DamageType.MAGICAL,
            mechanic="basic_attack",
            description="Dark fire gathers around the Lord\u2019s battle standard before surging toward the target.",
        ),
        Move(
            name="Tyrant\u2019s Ruin",
            kind=MoveKind.DAMAGE,
            resource_type=ResourceType.MANA,
            resource_cost=14,
            power=26,
            scales_with=(ScalingAttribute.STRENGTH, ScalingAttribute.INTELLIGENCE),
            accuracy=75,
            target=TargetType.ENEMY,
            damage_type=DamageType.NONE,
            mechanic="heavy_attack",
            damage_components=(
                DamageComponent(
                    identity=DamageComponentIdentity.PHYSICAL,
                    defense_class=DamageDefenseClass.PHYSICAL,
                    power=13,
                    scales_with=(ScalingAttribute.STRENGTH,),
                ),
                DamageComponent(
                    identity=DamageComponentIdentity.MAGICAL,
                    defense_class=DamageDefenseClass.MAGICAL,
                    power=13,
                    scales_with=(ScalingAttribute.INTELLIGENCE,),
                ),
            ),
            description="The Goblin Lord combines raw physical force with unstable sorcery in one devastating assault.",
        ),
    ),
    item_drops=(('goblin_scrap', 2), ('goblin_lord_core', 1)),
)


__all__ = ["ENEMY"]
