"""Finite policies for the established dungeon-run lifecycle."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RouteRunPolicy:
    route_id: str
    floor_id: str
    run_id_attr: str | None
    hub_outing_id: str | None = None
    replay_count_attr: str | None = None
    replay_rate_attr: str | None = None
    cleared_attr: str | None = None
    prerequisite_clear_attr: str | None = None
    permanent_roster_size: int = 2
    requires_helper_on_replay: bool = False
    resets_event_history_on_start: bool = False
    clears_event_history_on_settlement: bool = False
    supports_extraction: bool = True
    defeat_party_rule: str = "active_pair"
    first_clear_reward_floor: str | None = None
    unlock_region_two_on_clear: bool = False
    legacy_active_without_run_id: bool = False
    returns_run_id_on_start: bool = False
    start_tutorial_error: str = "the tutorial must be complete before this route"
    start_phase_error: str = "this route can only start from the Hub"
    start_party_error: str = "this route requires the two-Drifter active pair"
    start_requirement_error: str = "the prerequisite route must be cleared first"
    start_roster_error: str = "this route requires its permanent roster"
    extraction_party_error: str = "route extraction requires the two-Drifter party"
    active_clear_requirement_attr: str | None = None
    active_clear_requirement_error: str = "active route is missing its prerequisite clear"
    active_replay_error: str = "active route has inconsistent replay state"
    active_phase_error: str = "active route has an invalid saved phase"
    active_rate_error: str = "active route has an inconsistent XP rate"
    inactive_rate_error: str = "inactive route must use the default XP rate"
    helper_replay_error: str = "this replay requires an eligible temporary helper"
    rewards_error: str = "rewards require an active route run"
    defeat_party_error: str = "defeat participants do not match this route"
    run_id_error: str = "run ID must be a non-empty lowercase token"
    standard_encounter_tier: int | None = None
    display_label: str | None = None
    boss_clear_method: str | None = None

    def __post_init__(self):
        for name in ("route_id", "floor_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise ValueError(f"{name} must be a non-empty string")
        if self.hub_outing_id is not None and (
            not isinstance(self.hub_outing_id, str) or not self.hub_outing_id
        ):
            raise ValueError("hub_outing_id must be a non-empty string")
        if self.run_id_attr is None:
            if not self.legacy_active_without_run_id:
                raise ValueError("routes require a persisted run identity")
        elif not isinstance(self.run_id_attr, str) or not self.run_id_attr:
            raise ValueError("run_id_attr must be a non-empty attribute name")
        replay_fields = (
            self.replay_count_attr,
            self.replay_rate_attr,
            self.cleared_attr if self.replay_count_attr is not None else None,
        )
        if any(value is not None for value in replay_fields) and not all(
            value is not None for value in replay_fields
        ):
            raise ValueError("replay policy requires count, rate, and clear fields")
        if isinstance(self.permanent_roster_size, bool) or not isinstance(
            self.permanent_roster_size,
            int,
        ) or self.permanent_roster_size < 2:
            raise ValueError("permanent_roster_size must be at least two")
        if self.defeat_party_rule not in {
            "active_pair",
            "active_pair_sequence",
            "permanent_roster",
        }:
            raise ValueError("defeat_party_rule is not an authored policy")
        if not isinstance(self.requires_helper_on_replay, bool):
            raise TypeError("requires_helper_on_replay must be a boolean")
        if not isinstance(self.resets_event_history_on_start, bool):
            raise TypeError("resets_event_history_on_start must be a boolean")
        if not isinstance(self.clears_event_history_on_settlement, bool):
            raise TypeError("clears_event_history_on_settlement must be a boolean")
        if not isinstance(self.supports_extraction, bool):
            raise TypeError("supports_extraction must be a boolean")
        if not isinstance(self.unlock_region_two_on_clear, bool):
            raise TypeError("unlock_region_two_on_clear must be a boolean")
        if self.standard_encounter_tier is not None and (
            isinstance(self.standard_encounter_tier, bool)
            or not isinstance(self.standard_encounter_tier, int)
            or self.standard_encounter_tier < 0
        ):
            raise ValueError("standard_encounter_tier must be a nonnegative integer")
        if self.display_label is not None and (
            not isinstance(self.display_label, str) or not self.display_label
        ):
            raise ValueError("display_label must be a non-empty string")
        if self.boss_clear_method is not None and (
            not isinstance(self.boss_clear_method, str)
            or not self.boss_clear_method
        ):
            raise ValueError("boss_clear_method must be a non-empty method name")


FLOOR_ONE_RUN = RouteRunPolicy(
    route_id="floor_one",
    floor_id="floor_one",
    run_id_attr=None,
    replay_count_attr="_floor_one_runs_started_after_clear",
    replay_rate_attr="_outing_xp_multiplier_percent",
    cleared_attr="_floor_one_cleared",
    permanent_roster_size=2,
    legacy_active_without_run_id=True,
    clears_event_history_on_settlement=False,
    start_tutorial_error="the tutorial must be complete before Floor 1",
    start_phase_error="a Floor 1 run can only start from the Hub",
    start_party_error="a Floor 1 run requires the two-Drifter party",
    extraction_party_error="Floor 1 extraction requires the two-Drifter party",
    active_replay_error="Floor 1 replay runs require a cleared floor",
    active_phase_error="active Floor 1 run must be an outing or extraction after tutorial",
    active_rate_error="active Floor 1 run has an inconsistent XP rate",
    inactive_rate_error="inactive Floor 1 runs must use the default XP rate",
)

FLOOR_TWO_RUN = RouteRunPolicy(
    route_id="floor_two",
    floor_id="floor_two",
    run_id_attr="_floor_two_run_id",
    replay_count_attr="_floor_two_runs_started_after_clear",
    replay_rate_attr="_floor_two_outing_xp_multiplier_percent",
    cleared_attr="_floor_two_cleared",
    prerequisite_clear_attr="_floor_one_cleared",
    permanent_roster_size=2,
    requires_helper_on_replay=True,
    clears_event_history_on_settlement=True,
    first_clear_reward_floor="floor_two",
    start_tutorial_error="the tutorial must be complete before Floor 2",
    start_phase_error="a Floor 2 run can only start from the Hub",
    start_party_error="a Floor 2 run requires the two-Drifter party",
    start_requirement_error="Floor 1 must be cleared before Floor 2",
    helper_replay_error=(
        "a Floor 2 replay requires an active pair that leaves D3 or D4 available"
    ),
    rewards_error="Floor 2 rewards require an active Floor 2 run",
    defeat_party_error="party_members do not match the active party",
    extraction_party_error="Floor 2 extraction requires the two-Drifter party",
    active_replay_error="active Floor 2 run has inconsistent replay state",
    active_phase_error="active Floor 2 run must be an outing or extraction after tutorial",
    active_rate_error="active Floor 2 run has an inconsistent XP rate",
    inactive_rate_error="inactive Floor 2 runs must use the default XP rate",
    run_id_error="run ID must be a non-empty lowercase token",
    standard_encounter_tier=1,
    display_label="Floor 2",
    boss_clear_method="_finalize_floor_two_boss_clear",
)

FLOOR_THREE_RUN = RouteRunPolicy(
    route_id="floor_three",
    floor_id="floor_three",
    run_id_attr="_floor_three_run_id",
    replay_count_attr="_floor_three_runs_started_after_clear",
    replay_rate_attr="_floor_three_outing_xp_multiplier_percent",
    cleared_attr="_floor_three_cleared",
    prerequisite_clear_attr="_floor_two_cleared",
    permanent_roster_size=4,
    resets_event_history_on_start=True,
    clears_event_history_on_settlement=True,
    first_clear_reward_floor="floor_three",
    start_tutorial_error="the tutorial must be complete before Floor 3",
    start_phase_error="a Floor 3 run can only start from the Hub",
    start_party_error="a Floor 3 run requires the two-Drifter active pair",
    start_requirement_error="Floor 2 must be cleared before Floor 3",
    start_roster_error="Floor 3 requires four permanent Drifters",
    rewards_error="Floor 3 rewards require an active Floor 3 run",
    defeat_party_error="Floor 3 defeat must use the active pair",
    extraction_party_error="Floor 3 extraction requires the two-Drifter pair",
    active_clear_requirement_attr="_floor_two_cleared",
    active_clear_requirement_error="Floor 3 run requires its unlock and four permanent Drifters",
    active_phase_error="active Floor 3 run must be an outing or extraction after tutorial",
    active_rate_error="active Floor 3 run has an inconsistent XP rate",
    inactive_rate_error="inactive Floor 3 runs must use the default XP rate",
    standard_encounter_tier=2,
    display_label="Floor 3",
    boss_clear_method="_finalize_floor_three_boss_clear",
)

FLOOR_FOUR_RUN = RouteRunPolicy(
    route_id="floor_four",
    floor_id="floor_four",
    run_id_attr="_floor_four_run_id",
    replay_count_attr="_floor_four_runs_started_after_clear",
    replay_rate_attr="_floor_four_outing_xp_multiplier_percent",
    cleared_attr="_floor_four_cleared",
    prerequisite_clear_attr="_floor_three_cleared",
    permanent_roster_size=4,
    resets_event_history_on_start=True,
    clears_event_history_on_settlement=True,
    first_clear_reward_floor="floor_four",
    start_tutorial_error="the tutorial must be complete before Floor 4",
    start_phase_error="a Floor 4 run can only start from the Hub",
    start_party_error="a Floor 4 run requires the two-Drifter active pair",
    start_requirement_error="Floor 3 must be cleared before Floor 4",
    start_roster_error="Floor 4 requires four permanent Drifters",
    rewards_error="Floor 4 rewards require an active Floor 4 run",
    defeat_party_error="party_members do not match the active party",
    extraction_party_error="Floor 4 extraction requires the two-Drifter pair",
    active_clear_requirement_attr="_floor_three_cleared",
    active_clear_requirement_error="Floor 4 run requires its unlock and four permanent Drifters",
    active_phase_error="active Floor 4 run must be an outing or extraction after tutorial",
    active_rate_error="active Floor 4 run has an inconsistent XP rate",
    inactive_rate_error="inactive Floor 4 runs must use the default XP rate",
    standard_encounter_tier=3,
    display_label="Floor 4",
    boss_clear_method="_finalize_floor_four_boss_clear",
)

FLOOR_FIVE_APPROACH_RUN = RouteRunPolicy(
    route_id="floor_five_approach",
    floor_id="floor_five",
    run_id_attr="_floor_five_approach_run_id",
    prerequisite_clear_attr="_floor_four_cleared",
    permanent_roster_size=4,
    resets_event_history_on_start=True,
    clears_event_history_on_settlement=True,
    defeat_party_rule="active_pair_sequence",
    start_tutorial_error=(
        "the tutorial must be complete before the Floor 5 approach"
    ),
    start_phase_error="the Floor 5 approach can only start from the Hub",
    start_party_error=(
        "the Floor 5 approach requires the two-Drifter active pair"
    ),
    start_requirement_error=(
        "Floor 4 must be cleared before the Floor 5 approach"
    ),
    start_roster_error=(
        "the Floor 5 approach requires four permanent Drifters"
    ),
    rewards_error="Floor 5 rewards require an active approach run",
    defeat_party_error="Floor 5 defeat must use the active pair",
    extraction_party_error="Floor 5 extraction requires the two-Drifter party",
    active_clear_requirement_attr="_floor_four_cleared",
    active_clear_requirement_error="Floor 5 approach requires its unlock and four permanent Drifters",
    active_phase_error="active Floor 5 approach must be an outing or extraction",
)

FLOOR_FIVE_REUNION_RUN = RouteRunPolicy(
    route_id="floor_five_reunion",
    floor_id="floor_five",
    run_id_attr="_floor_five_reunion_run_id",
    prerequisite_clear_attr="_floor_four_cleared",
    permanent_roster_size=4,
    resets_event_history_on_start=True,
    clears_event_history_on_settlement=True,
    supports_extraction=False,
    defeat_party_rule="permanent_roster",
    first_clear_reward_floor="floor_five",
    unlock_region_two_on_clear=True,
    cleared_attr="_floor_five_cleared",
    returns_run_id_on_start=True,
    start_tutorial_error="the tutorial must be complete before the reunion",
    start_phase_error="the reunion can only start from the Hub",
    start_party_error="the reunion requires the two-Drifter active pair",
    start_requirement_error="Floor 4 must be cleared before the reunion",
    start_roster_error="the reunion requires four permanent Drifters",
    rewards_error="Floor 5 rewards require an active reunion run",
    defeat_party_error="reunion defeat must use all four permanent Drifters",
    active_clear_requirement_attr="_floor_four_cleared",
    active_clear_requirement_error="Floor 5 reunion requires its unlock and four permanent Drifters",
    active_phase_error="active Floor 5 reunion must be an outing",
)

ROUTE_RUN_POLICIES = (
    FLOOR_ONE_RUN,
    FLOOR_TWO_RUN,
    FLOOR_THREE_RUN,
    FLOOR_FOUR_RUN,
    FLOOR_FIVE_APPROACH_RUN,
    FLOOR_FIVE_REUNION_RUN,
)


def route_run_policy_for(route_id):
    for policy in ROUTE_RUN_POLICIES:
        if policy.route_id == route_id:
            return policy
    return None


STANDARD_ENCOUNTER_RUN_POLICIES = tuple(
    policy
    for policy in ROUTE_RUN_POLICIES
    if policy.standard_encounter_tier is not None
)


def standard_encounter_policy(
    route_id,
    *,
    policies=STANDARD_ENCOUNTER_RUN_POLICIES,
):
    for policy in policies:
        if (
            policy.route_id == route_id
            and policy.standard_encounter_tier is not None
        ):
            return policy
    return None

PERSISTED_ROUTE_RUN_POLICIES = tuple(
    policy for policy in ROUTE_RUN_POLICIES if policy.run_id_attr is not None
)
