from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path

import pytest

from app.content.catalog import (
    ENCOUNTER_SPECS,
    ROUTE_SPECS,
    _build_encounter_catalog,
    _build_route_catalog,
    get_encounter_spec,
    get_encounter_rewards,
    get_enemy_spec,
    get_route_node_spec,
    get_route_spec,
    get_route_successor_id,
)
from app.content import catalog
from app.content.encounter_spec import EncounterSpec
from app.content.route_spec import RouteNodeKind, RouteNodeSpec, RouteSpec
from app.game.game_state import GameState
from app.persistence.save_document import build_save_document, reconstruct_game_state
from app.player.player_state import PlayerState
from app.content.catalog import get_drifter_spec_by_choice as get_profile_by_choice
from tools.generate_content_catalog import (
    discover_encounter_ids,
    discover_route_ids,
)


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SURFACE_ROUTE = (
    ("surface_goblin_solo", "Goblin Ambush", "combat", "surface_goblin_solo"),
    ("surface_goblin_pair", "Goblin Pair", "combat", "surface_goblin_pair"),
    ("surface_warrior_solo", "Goblin Warrior", "combat", "surface_warrior_solo"),
    ("surface_rest_after_warrior_solo", "Woodland Rest", "rest", None),
    (
        "surface_warrior_pair",
        "Warrior Patrol",
        "combat",
        "surface_warrior_pair",
    ),
    ("surface_shaman_solo", "Goblin Shaman", "combat", "surface_shaman_solo"),
    (
        "surface_shaman_pair",
        "Shaman Pair",
        "combat",
        "surface_shaman_pair",
    ),
    ("surface_rest_after_shaman_pair", "Ritual Clearing Rest", "rest", None),
    (
        "surface_elite_patrol",
        "Elite Patrol",
        "combat",
        "surface_elite_patrol",
    ),
    ("surface_rest_before_goblin_lord", "Final Approach Rest", "rest", None),
    (
        "surface_goblin_lord",
        "Goblin Lord",
        "boss",
        "surface_goblin_lord",
    ),
    (
        "surface_dungeon_entrance",
        "Dungeon Entrance",
        "dungeon_entrance",
        None,
    ),
)

EXPECTED_ENCOUNTERS = (
    ("dungeon_goblin_quad", ("goblin", "goblin", "goblin", "goblin")),
    ("dungeon_goblin_trio", ("goblin", "goblin", "goblin")),
    ("floor_two_cave_in", ("goblin", "goblin_warrior")),
    ("m8_floor_five_encounter_01", ("ashbound_hound", "drowned_stalker")),
    ("m8_floor_five_encounter_02", ("brine_oracle", "ashbound_hound")),
    (
        "m8_floor_five_encounter_03",
        ("reliquary_sentinel", "reliquary_sentinel"),
    ),
    ("m8_floor_five_encounter_04", ("ashbound_hound", "ashbound_hound")),
    (
        "m8_floor_five_encounter_05",
        ("reliquary_sentinel", "brine_oracle", "drowned_stalker"),
    ),
    (
        "m8_floor_five_encounter_06",
        ("brine_oracle", "brine_oracle", "ashbound_hound"),
    ),
    ("m8_ashen_regent_boss", ("ashen_regent", "brine_oracle")),
    ("m8_floor_four_encounter_01", ("reliquary_sentinel", "drowned_stalker")),
    ("m8_floor_four_encounter_02", ("brine_oracle", "drowned_stalker")),
    ("m8_floor_four_encounter_03", ("reliquary_sentinel", "reliquary_sentinel")),
    ("m8_floor_four_encounter_04", ("brine_oracle", "reliquary_sentinel")),
    ("m8_floor_four_encounter_05", ("ashbound_hound", "drowned_stalker")),
    ("m8_floor_four_encounter_06", ("reliquary_sentinel", "brine_oracle")),
    (
        "m8_floor_four_encounter_07",
        ("drowned_stalker", "drowned_stalker", "brine_oracle"),
    ),
    (
        "m8_floor_four_encounter_08",
        ("reliquary_sentinel", "ashbound_hound", "brine_oracle"),
    ),
    (
        "m8_floor_four_encounter_09",
        ("brine_oracle", "brine_oracle", "drowned_stalker"),
    ),
    ("m8_tidebound_curator_boss", ("tidebound_curator", "reliquary_sentinel")),
    ("surface_goblin_solo", ("goblin",)),
    ("surface_goblin_pair", ("goblin", "goblin")),
    ("surface_warrior_solo", ("goblin_warrior",)),
    ("surface_warrior_pair", ("goblin_warrior", "goblin_warrior")),
    ("surface_shaman_solo", ("goblin_shaman",)),
    ("surface_shaman_pair", ("goblin_shaman", "goblin_shaman")),
    ("surface_elite_patrol", ("goblin_elite", "goblin")),
    (
        "surface_goblin_lord",
        ("goblin_lord", "goblin", "goblin_warrior"),
    ),
)

EXPECTED_REWARDS = (
    ("surface_goblin_solo", 40, 3),
    ("surface_goblin_pair", 80, 6),
    ("surface_warrior_solo", 60, 5),
    ("surface_warrior_pair", 120, 10),
    ("surface_shaman_solo", 90, 7),
    ("surface_shaman_pair", 180, 14),
    ("surface_elite_patrol", 190, 12),
    ("surface_goblin_lord", 300, 18),
)


def route_values(route):
    return tuple(
        (
            node.node_id,
            node.display_label,
            node.kind.value,
            node.encounter_id,
        )
        for node in route.nodes
    )


def test_surface_route_spec_matches_the_independent_authored_contract():
    route = get_route_spec("surface")

    assert route.route_id == "surface"
    assert route_values(route) == EXPECTED_SURFACE_ROUTE
    assert len(route.nodes) == 12
    assert sum(node.encounter_id is not None for node in route.nodes) == 8
    assert sum(node.kind is RouteNodeKind.REST for node in route.nodes) == 3
    assert tuple(spec.route_id for spec in ROUTE_SPECS) == (
        "floor_five_approach",
        "floor_five_reunion",
        "floor_four",
        "floor_one",
        "floor_three",
        "floor_two",
        "surface",
    )
    assert discover_route_ids() == (
        "floor_five_approach",
        "floor_five_reunion",
        "floor_four",
        "floor_one",
        "floor_three",
        "floor_two",
        "surface",
    )


def test_encounter_packages_match_the_independent_authored_contract():
    assert tuple(
        (encounter_id, get_encounter_spec(encounter_id).enemy_archetype_ids)
        for encounter_id, _composition in EXPECTED_ENCOUNTERS
    ) == EXPECTED_ENCOUNTERS
    assert {spec.encounter_id for spec in ENCOUNTER_SPECS} == set(
        discover_encounter_ids()
    )
    assert len(ENCOUNTER_SPECS) == 75


def test_route_order_compositions_and_successors_are_derived_without_drift():
    route = get_route_spec("surface")

    assert tuple(
        (node.node_id, node.display_label, node.kind)
        for node in route.nodes
    ) == tuple((node_id, label, RouteNodeKind(kind)) for node_id, label, kind, _ in EXPECTED_SURFACE_ROUTE)
    assert tuple(
        (
            get_encounter_spec(node.encounter_id).enemy_archetype_ids
            if node.encounter_id
            else None
        )
        for node in route.nodes
    ) == tuple(
        dict(EXPECTED_ENCOUNTERS).get(encounter_id)
        for _node_id, _label, _kind, encounter_id in EXPECTED_SURFACE_ROUTE
    )
    assert tuple(
        get_route_successor_id(node.node_id) for node in route.nodes
    ) == tuple(
        route.nodes[index + 1].node_id if index + 1 < len(route.nodes) else None
        for index in range(len(route.nodes))
    )


def test_rewards_and_boss_state_are_derived_from_canonical_content():
    route = get_route_spec("surface")
    derived = []
    for node in route.nodes:
        if node.encounter_id is None:
            continue
        encounter = get_encounter_spec(node.encounter_id)
        enemies = tuple(
            get_enemy_spec(archetype_id)
            for archetype_id in encounter.enemy_archetype_ids
        )
        derived.append(
            (
                encounter.encounter_id,
                sum(enemy.exp_reward for enemy in enemies),
                sum(enemy.gold_reward for enemy in enemies),
            )
        )

    assert tuple(derived) == EXPECTED_REWARDS
    assert tuple(
        (encounter_id, *get_encounter_rewards(encounter_id))
        for encounter_id, _exp, _gold in EXPECTED_REWARDS
    ) == EXPECTED_REWARDS
    assert sum(exp for _encounter_id, exp, _gold in derived) == 1_060
    assert sum(gold for _encounter_id, _exp, gold in derived) == 75
    assert tuple(
        node.encounter_id
        for node in route.nodes
        if node.kind is RouteNodeKind.BOSS
    ) == ("surface_goblin_lord",)
def test_floor_one_encounters_offer_goblin_salvage_and_lord_core():
    assert hasattr(catalog, "get_encounter_item_rewards")
    assert catalog.get_encounter_item_rewards("surface_goblin_solo") == (
        ("goblin_scrap", 1),
    )
    assert dict(catalog.get_encounter_item_rewards("surface_goblin_lord"))[
        "goblin_lord_core"
    ] == 1


def test_route_specs_and_nested_records_are_immutable():
    route = get_route_spec("surface")
    node = route.nodes[0]

    with pytest.raises(FrozenInstanceError):
        route.route_id = "changed"
    with pytest.raises(FrozenInstanceError):
        node.display_label = "Changed"
    with pytest.raises(FrozenInstanceError):
        get_encounter_spec(node.encounter_id).enemy_archetype_ids = ("changed",)
    with pytest.raises(TypeError):
        route.nodes[0] = node
    with pytest.raises(TypeError):
        ROUTE_SPECS[0] = route
    with pytest.raises(TypeError):
        ENCOUNTER_SPECS[0] = get_encounter_spec(node.encounter_id)


@pytest.mark.parametrize(
    "factory,error",
    (
        (lambda: EncounterSpec("encounter", []), TypeError),
        (lambda: EncounterSpec("encounter", ()), ValueError),
        (lambda: EncounterSpec("Bad ID", ("goblin",)), ValueError),
        (lambda: EncounterSpec("encounter", ("Bad ID",)), ValueError),
        (lambda: EncounterSpec("encounter", ("goblin",) * 5), ValueError),
        (lambda: RouteNodeSpec("Bad ID", "Label", RouteNodeKind.REST), ValueError),
        (lambda: RouteNodeSpec("node", " ", RouteNodeKind.REST), ValueError),
        (lambda: RouteNodeSpec("node", "Label", "rest"), TypeError),
        (
            lambda: RouteNodeSpec("node", "Label", RouteNodeKind.COMBAT),
            ValueError,
        ),
        (
            lambda: RouteNodeSpec(
                "node",
                "Label",
                RouteNodeKind.REST,
                "encounter",
            ),
            ValueError,
        ),
        (lambda: RouteSpec("route", []), TypeError),
        (lambda: RouteSpec("route", ()), ValueError),
        (lambda: RouteSpec("route", (object(),)), TypeError),
    ),
)
def test_route_specs_reject_invalid_authored_values(factory, error):
    with pytest.raises(error):
        factory()


def test_route_spec_rejects_duplicate_nodes_and_invalid_dungeon_ownership():
    route = get_route_spec("surface")

    with pytest.raises(ValueError, match="node IDs must be unique"):
        replace(route, nodes=(route.nodes[0], route.nodes[0], route.nodes[-1]))
    route_without_dungeon = replace(route, nodes=route.nodes[:-1])
    assert all(
        node.kind is not RouteNodeKind.DUNGEON_ENTRANCE
        for node in route_without_dungeon.nodes
    )
    with pytest.raises(ValueError, match="dungeon entrance must be unique and final"):
        replace(
            route,
            nodes=(
                RouteNodeSpec(
                    "early_dungeon",
                    "Early Dungeon",
                    RouteNodeKind.DUNGEON_ENTRANCE,
                ),
                route.nodes[0],
                route.nodes[-1],
            ),
        )


def test_surface_authors_sparse_combat_configuration_for_exact_encounters():
    route = get_route_spec("surface")

    assert route.combat_configuration_for("surface_goblin_solo") == (65, False)
    assert route.combat_configuration_for("surface_elite_patrol") == (65, False)
    assert route.combat_configuration_for("surface_goblin_lord") == (50, False)
    assert route.combat_configuration_for("surface_rest_after_warrior_solo") is None
    assert route.combat_configurations == (
        ("surface_goblin_solo", 65, False),
        ("surface_goblin_pair", 65, False),
        ("surface_warrior_solo", 65, False),
        ("surface_warrior_pair", 65, False),
        ("surface_shaman_solo", 65, False),
        ("surface_shaman_pair", 65, False),
        ("surface_elite_patrol", 65, False),
        ("surface_goblin_lord", 50, False),
    )


@pytest.mark.parametrize(
    "configurations,error",
    (
        ([], TypeError),
        ((("surface_goblin_solo", True, False),), TypeError),
        ((("surface_goblin_solo", 0, False),), ValueError),
        ((("surface_goblin_solo", 101, False),), ValueError),
        ((("surface_goblin_solo", 65, 0),), TypeError),
        ((("surface_rest_after_warrior_solo", 65, False),), ValueError),
        ((("unknown_node", 65, False),), ValueError),
        (
            (
                ("surface_goblin_solo", 65, False),
                ("surface_goblin_solo", 65, False),
            ),
            ValueError,
        ),
    ),
)
def test_route_rejects_invalid_sparse_combat_configuration(configurations, error):
    route = get_route_spec("surface")
    with pytest.raises(error):
        replace(route, combat_configurations=configurations)


def test_catalogs_reject_mismatches_duplicates_and_unknown_references():
    route = get_route_spec("surface")
    encounter = get_encounter_spec("surface_goblin_solo")

    with pytest.raises(ValueError, match="directory ID"):
        _build_encounter_catalog((("wrong", encounter),))
    with pytest.raises(ValueError, match="duplicate encounter ID"):
        _build_encounter_catalog(
            ((encounter.encounter_id, encounter),) * 2
        )
    with pytest.raises(ValueError, match="unknown enemy archetype"):
        _build_encounter_catalog(
            ((encounter.encounter_id, encounter),),
            enemy_catalog={},
        )
    with pytest.raises(ValueError, match="directory ID"):
        _build_route_catalog((("wrong", route),))
    with pytest.raises(ValueError, match="duplicate route ID"):
        _build_route_catalog((("surface", route), ("surface", route)))
    with pytest.raises(ValueError, match="unknown encounter"):
        _build_route_catalog((("surface", route),), encounter_catalog={})
    with pytest.raises(ValueError, match="unknown encounter ID"):
        get_encounter_spec("unknown")
    with pytest.raises(ValueError, match="unknown route ID"):
        get_route_spec("unknown")


def test_route_catalog_rejects_globally_duplicate_node_ids():
    route = get_route_spec("surface")
    second_route = RouteSpec(
        "second_route",
        (
            RouteNodeSpec(
                route.nodes[0].node_id,
                "Duplicate Node",
                RouteNodeKind.COMBAT,
                "surface_goblin_solo",
            ),
        ),
    )

    with pytest.raises(ValueError, match="global route node ID"):
        _build_route_catalog(
            (("surface", route), ("second_route", second_route))
        )


def test_route_generator_rejects_directory_and_authored_id_mismatch(tmp_path):
    route_path = tmp_path / "wrong" / "route.py"
    route_path.parent.mkdir()
    route_path.write_text(
        'ROUTE = RouteSpec(route_id="authored")\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="directory ID"):
        discover_route_ids(tmp_path)


def test_encounter_generator_rejects_directory_and_authored_id_mismatch(
    tmp_path,
):
    encounter_path = tmp_path / "wrong" / "encounter.py"
    encounter_path.parent.mkdir()
    encounter_path.write_text(
        'ENCOUNTER = EncounterSpec(encounter_id="authored")\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="directory ID"):
        discover_encounter_ids(tmp_path)


def test_obsolete_route_and_manifest_adapters_are_removed():
    assert not (ROOT / "src/app/game/overworld_route.py").exists()
    assert not (ROOT / "src/app/game/encounter_manifest.py").exists()


def test_required_runtime_owners_query_the_content_catalog_directly():
    paths = (
        "src/app/game/overworld_state.py",
        "src/app/game/overworld_session.py",
        "src/app/presentation/overworld_presenter.py",
        "src/app/persistence/save_document_validation.py",
    )
    for relative_path in paths:
        source = (ROOT / relative_path).read_text(encoding="utf-8")
        assert "app.content.catalog" in source
        assert "from app.game.overworld_route import" not in source
        assert "from app.game.encounter_manifest import" not in source


def test_global_route_node_lookup_and_successors_match_authored_order():
    route = get_route_spec("surface")
    for index, node in enumerate(route.nodes):
        assert get_route_node_spec(node.node_id) is node
        assert get_route_successor_id(node.node_id) == (
            route.nodes[index + 1].node_id
            if index + 1 < len(route.nodes)
            else None
        )


def test_route_node_validation_supports_portable_readonly_catalog(monkeypatch):
    from app.readonly_mapping import _ReadonlyMapping

    monkeypatch.setattr(
        catalog,
        "_ROUTE_CATALOG",
        _ReadonlyMapping({"floor_three": get_route_spec("floor_three")}),
    )

    assert catalog.is_known_route_node_id(
        "floor_three", "floor_three_battle_01"
    )
    assert not catalog.is_known_route_node_id("unknown_route", "unknown_node")


def test_schema9_payload_is_byte_equivalent_after_canonical_reconstruction():
    player = PlayerState(get_profile_by_choice("1").create_character())
    document = build_save_document(GameState(player))
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))

    rebuilt = build_save_document(reconstruct_game_state(document))

    assert rebuilt == document
    assert json.dumps(rebuilt, sort_keys=True, separators=(",", ":")) == encoded
    assert rebuilt["schema_version"] == 31
    assert rebuilt["overworld"] == {
        "active_route_id": "surface",
        "current_route_node_id": "surface_goblin_solo",
        "surface_route_begun": False,
        "dungeon_entrance_reached": False,
        "route_complete": False,
        "resolved_rest_node_ids": [],
        "current_contextual_route_phase": "enter_encounter",
    }


def test_generated_runtime_catalog_contains_no_route_discovery_code():
    generated_source = (
        ROOT / "src/app/content/_generated_catalog.py"
    ).read_text(encoding="utf-8")
    catalog_source = (ROOT / "src/app/content/catalog.py").read_text(encoding="utf-8")

    for source in (generated_source, catalog_source):
        assert "pathlib" not in source
        assert "pkgutil" not in source
        assert "importlib" not in source


def test_floor_one_route_matches_the_approved_ten_battle_contract():
    route = get_route_spec("floor_one")

    assert len(route.nodes) == 12
    assert tuple(node.kind for node in route.nodes) == (
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.REST,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.REST,
        RouteNodeKind.BOSS,
    )
    combat_nodes = tuple(
        node for node in route.nodes if node.kind is RouteNodeKind.COMBAT
    )
    compositions = tuple(
        get_encounter_spec(node.encounter_id).enemy_archetype_ids
        for node in combat_nodes
    )
    assert tuple(map(len, compositions)) == (2, 2, 2, 2, 3, 2, 2, 2, 3)
    assert tuple(
        node.node_id for node in route.nodes if node.kind is RouteNodeKind.REST
    ) == ("floor_one_midway_rest", "floor_one_pre_boss_rest")
    assert tuple(
        node.node_id
        for node in route.nodes
        if node.kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}
    ) == tuple(f"floor_one_battle_{index:02d}" for index in range(1, 11))
    assert route.nodes[-1].encounter_id == "b1_floor_one_battle_10"
    assert get_encounter_spec(route.nodes[-1].encounter_id).enemy_archetype_ids == (
        "burrowmaw",
        "cave_skitterer",
    )


def test_floor_two_route_matches_the_approved_ten_battle_contract():
    route = get_route_spec("floor_two")

    assert len(route.nodes) == 12
    assert tuple(node.kind for node in route.nodes) == (
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.REST,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.REST,
        RouteNodeKind.BOSS,
    )
    assert tuple(
        node.node_id for node in route.nodes if node.kind is RouteNodeKind.REST
    ) == ("floor_two_midway_rest", "floor_two_pre_boss_rest")
    assert tuple(
        node.encounter_id for node in route.nodes if node.kind is RouteNodeKind.BOSS
    ) == ("b1_floor_two_battle_10",)
    cave_in = route.nodes[4]
    assert cave_in.encounter_id == "b1_floor_two_battle_05"
    assert cave_in.legacy_encounter_id == "floor_two_cave_in"
    assert get_encounter_spec(cave_in.encounter_id).enemy_archetype_ids == (
        "goblin_warrior",
        "stoneback_lurker",
    )
    assert get_encounter_spec(cave_in.encounter_id).cave_in_power == 20
    assert get_encounter_spec("b1_floor_two_battle_10").enemy_archetype_ids == (
        "varkh_overlord",
        "varkh_scout",
        "varkh_lancer",
    )


def test_floor_three_route_matches_the_bounded_full_roster_boss_contract():
    route = get_route_spec("floor_three")

    assert len(route.nodes) == 12
    assert tuple(node.kind for node in route.nodes) == (
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.REST,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.COMBAT,
        RouteNodeKind.REST,
        RouteNodeKind.BOSS,
    )
    assert tuple(
        node.node_id for node in route.nodes if node.kind is RouteNodeKind.REST
    ) == ("floor_three_midway_rest", "floor_three_pre_boss_rest")
    assert tuple(
        node.encounter_id
        for node in route.nodes
        if node.kind is RouteNodeKind.BOSS
    ) == ("b1_floor_three_battle_10",)
    assert tuple(
        node.encounter_id
        for node in route.nodes
        if node.kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}
    ) == tuple(f"b1_floor_three_battle_{index:02d}" for index in range(1, 11))
    assert sum(
        node.kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}
        for node in route.nodes
    ) == 10
    assert all(
        node.node_id.startswith("floor_three_") for node in route.nodes
    )
