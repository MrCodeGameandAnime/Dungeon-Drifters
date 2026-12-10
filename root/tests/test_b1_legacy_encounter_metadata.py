import pytest

from app.content.catalog import _build_route_catalog
from app.content.route_spec import RouteNodeKind, RouteNodeSpec, RouteSpec


def test_route_node_can_retain_legacy_encounter_identity_without_persistence_state():
    node = RouteNodeSpec(
        "floor_four_battle_01",
        "Servitor and Sentinel",
        RouteNodeKind.COMBAT,
        "b1_floor_four_battle_01",
        legacy_encounter_id="m8_floor_four_encounter_01",
    )

    assert node.encounter_id == "b1_floor_four_battle_01"
    assert node.legacy_encounter_id == "m8_floor_four_encounter_01"
    assert tuple(node.__dataclass_fields__) == (
        "node_id",
        "display_label",
        "kind",
        "encounter_id",
        "legacy_encounter_id",
    )


def test_route_catalog_validates_current_and_legacy_encounter_references():
    route = RouteSpec(
        "test_route",
        (
            RouteNodeSpec(
                "test_battle",
                "Test Battle",
                RouteNodeKind.COMBAT,
                "current_encounter",
                legacy_encounter_id="legacy_encounter",
            ),
        ),
    )

    with pytest.raises(ValueError, match="unknown legacy encounter"):
        _build_route_catalog(
            (("test_route", route),),
            encounter_catalog={"current_encounter": object()},
        )
