"""Immutable authored route specifications."""

import keyword
import re
from dataclasses import dataclass
from enum import StrEnum


_CONTENT_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


def validate_content_id(name, value):
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if _CONTENT_ID_PATTERN.fullmatch(value) is None or keyword.iskeyword(value):
        raise ValueError(f"{name} must be a lowercase snake-case ID")
    return value


def _nonempty_text(name, value):
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value.strip():
        raise ValueError(f"{name} must not be empty")
    return value


class RouteNodeKind(StrEnum):
    COMBAT = "combat"
    REST = "rest"
    BOSS = "boss"
    DUNGEON_ENTRANCE = "dungeon_entrance"


@dataclass(frozen=True)
class RouteNodeSpec:
    node_id: str
    display_label: str
    kind: RouteNodeKind
    encounter_id: str | None = None
    legacy_encounter_id: str | None = None

    def __post_init__(self):
        object.__setattr__(
            self,
            "node_id",
            validate_content_id("node_id", self.node_id),
        )
        object.__setattr__(
            self,
            "display_label",
            _nonempty_text("display_label", self.display_label),
        )
        if not isinstance(self.kind, RouteNodeKind):
            raise TypeError("kind must be a RouteNodeKind")
        if self.encounter_id is not None:
            object.__setattr__(
                self,
                "encounter_id",
                validate_content_id("encounter_id", self.encounter_id),
            )
        if self.legacy_encounter_id is not None:
            if self.encounter_id is None:
                raise ValueError("only encounter nodes can retain legacy encounter IDs")
            object.__setattr__(
                self,
                "legacy_encounter_id",
                validate_content_id(
                    "legacy_encounter_id",
                    self.legacy_encounter_id,
                ),
            )

        requires_encounter = (
            self.kind is RouteNodeKind.COMBAT or self.kind is RouteNodeKind.BOSS
        )
        if requires_encounter != (self.encounter_id is not None):
            raise ValueError("only combat and Boss route nodes reference encounters")


@dataclass(frozen=True)
class RouteSpec:
    route_id: str
    nodes: tuple[RouteNodeSpec, ...]

    def __post_init__(self):
        object.__setattr__(
            self,
            "route_id",
            validate_content_id("route_id", self.route_id),
        )
        if not isinstance(self.nodes, tuple):
            raise TypeError("nodes must be a tuple")
        if not self.nodes:
            raise ValueError("nodes must not be empty")
        if any(not isinstance(node, RouteNodeSpec) for node in self.nodes):
            raise TypeError("nodes must contain only RouteNodeSpec values")
        for index, node in enumerate(self.nodes):
            for previous_index in range(index):
                if self.nodes[previous_index].node_id == node.node_id:
                    raise ValueError("route node IDs must be unique")
        entrance_found = False
        last_index = len(self.nodes) - 1
        for index, node in enumerate(self.nodes):
            if node.kind is RouteNodeKind.DUNGEON_ENTRANCE:
                if entrance_found or index != last_index:
                    raise ValueError("a dungeon entrance must be unique and final")
                entrance_found = True


__all__ = [
    "RouteNodeKind",
    "RouteNodeSpec",
    "RouteSpec",
    "validate_content_id",
]
