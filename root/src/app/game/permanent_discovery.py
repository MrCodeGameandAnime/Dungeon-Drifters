"""Atomic, player-targeted permanent-discovery claims."""

from dataclasses import dataclass
from enum import StrEnum

from app.content.permanent_discovery_spec import (
    PermanentDiscoveryType,
    is_valid_permanent_discovery_source_id,
    validate_permanent_discovery_sources,
)
from app.game.game_state import GameState
from app.persistence.save_port_contract import (
    SaveLoadStatus,
    SavePortError,
    is_save_port,
)


class DiscoveryClaimStatus(StrEnum):
    CANCELLED = "cancelled"
    CLAIMED = "claimed"
    ALREADY_CLAIMED = "already_claimed"
    INVALID_SOURCE = "invalid_source"
    INVALID_TARGET = "invalid_target"
    SAVE_FAILED = "save_failed"


@dataclass(frozen=True)
class DiscoveryClaimResult:
    status: DiscoveryClaimStatus
    game_state: GameState
    reward_applied: bool = False


@dataclass(frozen=True)
class DiscoverySearchOffer:
    source_id: str
    searcher_drifter_ids: tuple[str, ...]


class PermanentDiscoveryService:
    def __init__(self, sources, *, save_port):
        self._sources = validate_permanent_discovery_sources(sources)
        if not is_save_port(save_port):
            raise TypeError("save_port must satisfy SavePort")
        self._source_by_id = {source.source_id: source for source in self._sources}
        self._save_port = save_port

    def eligible_targets(self, game_state, source_id):
        if not is_valid_permanent_discovery_source_id(source_id):
            raise ValueError("unknown permanent discovery source")
        source = self._source_by_id.get(source_id)
        if source is None:
            raise ValueError("unknown permanent discovery source")
        return _eligible_targets(game_state, source)

    def consume(self, game_state, source_id, target_drifter_id, *, confirmed):
        if not isinstance(game_state, GameState):
            raise TypeError("game_state must be a GameState")
        if not isinstance(confirmed, bool):
            raise TypeError("confirmed must be a boolean")
        if not is_valid_permanent_discovery_source_id(source_id):
            return DiscoveryClaimResult(
                DiscoveryClaimStatus.INVALID_SOURCE,
                game_state,
            )
        source = self._source_by_id.get(source_id)
        if source is None:
            return DiscoveryClaimResult(
                DiscoveryClaimStatus.INVALID_SOURCE,
                game_state,
            )
        if source.source_id in game_state.world_state.permanent_discovery_claims:
            return DiscoveryClaimResult(
                DiscoveryClaimStatus.ALREADY_CLAIMED,
                game_state,
            )
        if source.source_id not in game_state.world_state.discovered_permanent_discovery_sources:
            return DiscoveryClaimResult(
                DiscoveryClaimStatus.INVALID_SOURCE,
                game_state,
            )
        if target_drifter_id not in game_state.party_state.active_drifter_ids:
            return DiscoveryClaimResult(
                DiscoveryClaimStatus.INVALID_TARGET,
                game_state,
            )
        if not confirmed:
            return DiscoveryClaimResult(DiscoveryClaimStatus.CANCELLED, game_state)

        candidate = game_state.clone()
        target = candidate.member_for_drifter_id(target_drifter_id)
        _apply_reward(target, source)
        candidate.world_state.claim_permanent_discovery(source.source_id)
        try:
            result = self._save_port.save(candidate)
        except (OSError, SavePortError, TypeError, ValueError):
            result = None
        if result is None or result.status is not SaveLoadStatus.SAVED:
            return DiscoveryClaimResult(
                DiscoveryClaimStatus.SAVE_FAILED,
                game_state,
            )
        return DiscoveryClaimResult(
            DiscoveryClaimStatus.CLAIMED,
            candidate,
            reward_applied=True,
        )


def discovery_source_at_current_node(game_state):
    from app.content.catalog import (
        get_permanent_discovery_search_floor_id,
        get_permanent_discovery_search_source_at,
    )
    from app.game.party_state import DungeonPhase

    if not isinstance(game_state, GameState):
        raise TypeError("game_state must be a GameState")
    party = game_state.party_state
    if party.phase is not DungeonPhase.OUTING or party.active_run_id is None:
        return None
    overworld = game_state.overworld_state
    source = get_permanent_discovery_search_source_at(
        overworld.active_route_id,
        overworld.current_route_node_id,
    )
    if source is None or get_permanent_discovery_search_floor_id(
        source.source_id
    ) != party.active_run_floor_id:
        return None
    return source


def discovery_search_offer(game_state):
    source = discovery_source_at_current_node(game_state)
    if source is None:
        return None
    world = game_state.world_state
    if (
        source.source_id in world.discovered_permanent_discovery_sources
        or source.source_id in world.permanent_discovery_claims
    ):
        return None
    run_id = game_state.party_state.active_run_id
    node_id = game_state.overworld_state.current_route_node_id
    if any(
        event["run_id"] == run_id
        and event["node_id"] == node_id
        and event["kind"] == "discovery_search"
        for event in game_state.party_state.resolved_run_events
    ):
        return None
    return DiscoverySearchOffer(
        source.source_id,
        tuple(game_state.party_state.active_drifter_ids),
    )


def search_permanent_discovery(
    game_state,
    *,
    source_id,
    searcher_drifter_id,
    save_port,
    rng,
):
    from app.game.run_events import RunEventResult, RunEventService, RunEventStatus

    source = discovery_source_at_current_node(game_state)
    if source is None or source.source_id != source_id:
        return RunEventResult(RunEventStatus.INVALID_SOURCE, game_state)
    return RunEventService(save_port=save_port, rng=rng).search_discovery(
        game_state,
        node_id=game_state.overworld_state.current_route_node_id,
        searcher_drifter_id=searcher_drifter_id,
        source=source,
    )


def discovery_claim_targets(game_state, source_id):
    from app.content.catalog import get_permanent_discovery_source

    if not is_valid_permanent_discovery_source_id(source_id):
        return ()
    try:
        source = get_permanent_discovery_source(source_id)
    except ValueError:
        return ()
    current = discovery_source_at_current_node(game_state)
    if current is None or current.source_id != source_id:
        return ()
    return _eligible_targets(game_state, source)


def claim_permanent_discovery(
    game_state,
    *,
    source_id,
    target_drifter_id,
    confirmed,
    save_port,
):
    from app.content.catalog import get_permanent_discovery_source

    if not isinstance(game_state, GameState):
        raise TypeError("game_state must be a GameState")
    if not isinstance(confirmed, bool):
        raise TypeError("confirmed must be a boolean")
    if source_id in game_state.world_state.permanent_discovery_claims:
        return DiscoveryClaimResult(
            DiscoveryClaimStatus.ALREADY_CLAIMED,
            game_state,
        )
    if not is_valid_permanent_discovery_source_id(source_id):
        return DiscoveryClaimResult(DiscoveryClaimStatus.INVALID_SOURCE, game_state)
    try:
        source = get_permanent_discovery_source(source_id)
    except ValueError:
        return DiscoveryClaimResult(DiscoveryClaimStatus.INVALID_SOURCE, game_state)
    if not discovery_claim_targets(game_state, source_id):
        return DiscoveryClaimResult(DiscoveryClaimStatus.INVALID_SOURCE, game_state)
    return PermanentDiscoveryService((source,), save_port=save_port).consume(
        game_state,
        source_id,
        target_drifter_id,
        confirmed=confirmed,
    )


def _eligible_targets(game_state, source):
    world = game_state.world_state
    if (
        source.source_id in world.permanent_discovery_claims
        or source.source_id not in world.discovered_permanent_discovery_sources
    ):
        return ()
    return game_state.party_state.active_drifter_ids


def _apply_reward(player, source):
    if source.discovery_type is PermanentDiscoveryType.ANCIENT_WELL:
        player.increase_permanent_max_hp(source.amount)
    elif source.discovery_type is PermanentDiscoveryType.FORGOTTEN_ALTAR:
        player.increase_permanent_max_mana(source.amount)
    else:
        player.gain_permanent_discovery_growth_points(source.amount)


__all__ = [
    "DiscoveryClaimResult",
    "DiscoveryClaimStatus",
    "DiscoverySearchOffer",
    "PermanentDiscoveryService",
    "claim_permanent_discovery",
    "discovery_claim_targets",
    "discovery_search_offer",
    "discovery_source_at_current_node",
    "search_permanent_discovery",
]
