"""Validate and analyze timestamped R3 dependency traces without summing overlaps."""

import math


def validate_trace(rows):
    if not rows:
        raise ValueError("Empty trace")
    for index, row in enumerate(rows):
        start, end = row.get("start_ms"), row.get("end_ms")
        if (row.get("id") != index or not row.get("name") or row["name"] == "fallback"
                or not isinstance(start, (int, float)) or not isinstance(end, (int, float))
                or not math.isfinite(start) or not math.isfinite(end) or end < start):
            raise ValueError("Invalid trace span: " + str(index))
        deps = row.get("deps")
        if (not isinstance(deps, list) or any(type(d) is not int for d in deps)
                or len(set(deps)) != len(deps)):
            raise ValueError("Invalid dependencies: " + str(index))
        for dep in deps:
            if type(dep) is not int or not 0 <= dep < index or rows[dep]["end_ms"] > start + 0.1:
                raise ValueError("Invalid dependency: " + str(index))
        parent = row.get("parent", -1)
        if parent != -1:
            if type(parent) is not int or not 0 <= parent < index:
                raise ValueError("Invalid parent: " + str(index))
            outer = rows[parent]
            if start < outer["start_ms"] - 0.1 or end > outer["end_ms"] + 0.1:
                raise ValueError("Span outside parent: " + str(index))
    return rows


def critical_path(rows, endpoint):
    validate_trace(rows)
    if type(endpoint) is not int or not 0 <= endpoint < len(rows):
        raise ValueError("Missing endpoint")
    ids = [endpoint]
    while rows[ids[-1]]["deps"]:
        ids.append(max(rows[ids[-1]]["deps"], key=lambda i: rows[i]["end_ms"]))
    ids.reverse()
    elapsed = rows[endpoint]["end_ms"] - rows[ids[0]]["start_ms"]
    work = sum(rows[i]["end_ms"] - rows[i]["start_ms"] for i in ids)
    return {"ids": ids, "elapsed_ms": elapsed, "work_ms": work, "wait_ms": max(0, elapsed - work)}


def exclusive_spans(rows):
    """Subtract the union of child intervals, including overlapping children."""
    validate_trace(rows)
    result = []
    for row in rows:
        intervals = sorted((r["start_ms"], r["end_ms"]) for r in rows if r.get("parent") == row["id"])
        covered, end = 0, row["start_ms"]
        for start, stop in intervals:
            covered += max(0, stop - max(start, end))
            end = max(end, stop)
        result.append({"id": row["id"], "name": row["name"],
                       "exclusive_ms": max(0, row["end_ms"] - row["start_ms"] - covered)})
    return result


def require_fault(rows, name, minimum_ms=45):
    validate_trace(rows)
    if not any(r["name"] == name and r["end_ms"] - r["start_ms"] >= minimum_ms for r in rows):
        raise ValueError("Invisible fault: " + name)
