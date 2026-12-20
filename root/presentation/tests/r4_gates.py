"""Pure R4 screening and evidence gates. Unknown measurements never pass."""

import math
import statistics

from p6 import paired_ratio, percentile
from r3 import digest

STARTERS = ("branoc", "zhaivra")
ARMS = ("legacy", "original", "original-drift", "full", "visible", "deadline")
LIMIT = 1.10


def positive(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def indexed(rows, arms, pairs):
    result = {}
    for row in rows:
        key = (row.get("starter"), row.get("arm", row.get("policy")), row.get("pair"))
        if key in result:
            raise ValueError("Duplicate observation")
        result[key] = row
    expected = {(s, a, i) for s in STARTERS for a in arms for i in range(pairs)}
    if set(result) != expected:
        raise ValueError("Missing or unexpected observations")
    return result


def comparison(rows, starter, control, candidate, field, pairs):
    a = [rows[starter, control, i].get(field) for i in range(pairs)]
    b = [rows[starter, candidate, i].get(field) for i in range(pairs)]
    if not all(positive(v) for v in a + b):
        return None
    return paired_ratio(a, b)


def screen(host, samples, rests, pairs):
    if pairs < 5:
        raise ValueError("Screening requires five balanced pairs")
    rows = indexed(samples, ARMS, pairs)
    rest = indexed(rests, ARMS, pairs) if rests else None
    if host == "browser" and not rest:
        raise ValueError("Missing browser Rest observations")
    for (starter, arm, _), row in rows.items():
        if row.get("error"):
            if arm in ("legacy", "original", "original-drift"):
                raise ValueError("Control failed: " + arm)
            continue
        if row.get("fallbacks", row.get("fallback", 0)):
            raise ValueError("Fallback cannot qualify a screen")
        if host == "browser" and (row.get("effective") != ("original" if arm == "original-drift" else arm)
                                   or row.get("accepted") != 1):
            raise ValueError("Wrong browser selector")
        if not positive(row.get("first_scene_ms") if host == "windows" and arm == "legacy" else row.get("next_ready_ms")):
            raise ValueError("Missing next-ready timing")
        if host == "windows" and arm != "legacy" and not row.get("intent"):
            raise ValueError("Missing native accepted intent")
    for starter in STARTERS:
        intents = [r["intent"] for (s, a, _), r in rows.items()
                   if s == starter and a != "legacy" and not r.get("error")] if host == "windows" else []
        if intents and any(intent != intents[0] for intent in intents):
            raise ValueError("Native intents differ")
    fields = (("first_scene_ms", "dispatch_ms", "pose_ms", "impact_ms", "complete_ms", "next_ready_ms",
               "peak_texture_bytes", "process_peak_bytes") if host == "windows" else
              ("scene_ready_ms", "first_pose_ms", "cue_ms", "complete_ms", "next_ready_ms", "frame_p95_ms", "frame_p99_ms"))
    comparisons, candidates = {}, {}
    for starter in STARTERS:
        comparisons[starter] = {}
        for arm in ("original-drift", "full", "visible", "deadline"):
            control = "full" if arm in ("visible", "deadline") else "original"
            comparisons[starter][arm] = {f: comparison(rows, starter, control, arm, f, pairs) for f in fields}
        if rest:
            comparisons[starter]["rest"] = {arm: comparison(rest, starter, "original", arm, "rest_ready_ms", pairs)
                                             for arm in ("original-drift", "full", "visible", "deadline")}
    for arm in ("full", "visible", "deadline"):
        reasons, benefits = [], []
        for starter in STARTERS:
            reference = "original"
            if any(rows[starter, arm, i].get("error") for i in range(pairs)):
                reasons.append(starter + ": live journey or action failed")
            if rest and any(not rest[starter, arm, i].get("recovered") for i in range(pairs)):
                reasons.append(starter + ": Rest failed")
            for field in fields:
                ratio = comparison(rows, starter, reference, arm, field, pairs)
                if ratio is None:
                    reasons.append(starter + ": missing " + field)
                elif ratio["ratio"] > LIMIT:
                    reasons.append(starter + ": " + field + " exceeds 1.10")
            pose = "pose_ms" if host == "windows" else "first_pose_ms"
            gain = comparisons[starter][arm].get(pose)
            drift = comparisons[starter]["original-drift"].get(pose)
            benefits.append(bool(gain and drift and gain["ratio"] < 1 - min(0.10, abs(drift["ratio"]-1))))
            for i in range(pairs):
                row = rows[starter, arm, i]
                if host == "windows":
                    hz = row.get("refresh_hz")
                    if not positive(hz):
                        reasons.append(starter + ": refresh rate unverified")
                    elif row.get("max_active_block_ms", 0) > 2000 / hz:
                        reasons.append(starter + ": active resource block exceeds two refreshes")
                else:
                    refresh = row.get("refresh_ms")
                    if not positive(refresh):
                        reasons.append(starter + ": refresh interval unverified")
                    elif any(v > 2*refresh for v in row.get("active_holds", [])):
                        reasons.append(starter + ": active resource block exceeds two refreshes")
            if rest:
                ratio = comparisons[starter]["rest"][arm]
                if ratio is None or ratio["ratio"] > LIMIT:
                    reasons.append(starter + ": Rest timing unavailable or exceeds 1.10")
        if not all(benefits):
            reasons.append("first-pose improvement does not exceed observed control drift")
        candidates[arm] = {"status": "rejected" if reasons else "screened", "reasons": sorted(set(reasons))}
    return {"comparisons": comparisons, "candidates": candidates}


def cold_gate(control, candidate):
    if len(control) != len(candidate) or len(control) not in (20, 40):
        return {"status": "incomplete"}
    ratio = paired_ratio(control, candidate)
    if ratio["high"] <= LIMIT:
        return {"status": "pass", **ratio}
    if ratio["low"] > LIMIT:
        return {"status": "fail", **ratio}
    return {"status": "inconclusive", **ratio}


def disposition(gates, *, linked, finalist):
    if not linked:
        raise ValueError("Mixed or unlinked evidence")
    if any(g == "fail" for g in gates.values()):
        return "REVISE"
    required = {"correctness", "cold", "interaction", "pacing", "residency", "endurance", "android", "controller"}
    if not finalist or set(gates) != required or any(g != "pass" for g in gates.values()):
        return "HOLD"
    return "PROCEED"


def integrity(receipt):
    """Validate hard invariants before a measured finalist can pass."""
    required = ("revision", "artifact", "fallbacks", "duplicate_uploads", "leaked_leases",
                "missing_cues", "max_unexplained_gap_ms", "refresh_ms", "worst_ratio")
    if any(k not in receipt for k in required):
        return "incomplete"
    if not receipt["revision"] or not receipt["artifact"] or not positive(receipt["refresh_ms"]):
        return "incomplete"
    if any(receipt[k] != 0 for k in ("fallbacks", "duplicate_uploads", "leaked_leases", "missing_cues")):
        return "fail"
    if (not positive(receipt["worst_ratio"]) or receipt["worst_ratio"] > LIMIT or
            receipt["max_unexplained_gap_ms"] > 2 * receipt["refresh_ms"]):
        return "fail"
    return "pass"
