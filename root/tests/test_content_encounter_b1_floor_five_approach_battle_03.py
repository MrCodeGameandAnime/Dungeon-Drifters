from app.content.catalog import get_encounter_spec, get_enemy_spec
from app.content.encounters.b1_floor_five_approach_battle_03.encounter import ENCOUNTER


def test_b1_floor_five_approach_battle_03_encounter_identity_and_construction():
    assert get_encounter_spec("b1_floor_five_approach_battle_03") is ENCOUNTER
    assert all(get_enemy_spec(value) for value in ENCOUNTER.enemy_archetype_ids)
