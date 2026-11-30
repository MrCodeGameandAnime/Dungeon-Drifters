from app.content.encounter_spec import EncounterSpec


ENCOUNTER = EncounterSpec(
    encounter_id='b1_floor_two_battle_05',
    enemy_archetype_ids=('goblin_warrior', 'stoneback_lurker'),
    cave_in_power=20,
)


__all__ = ["ENCOUNTER"]
