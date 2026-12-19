"""Build optional, conservative resource metadata; the evaluator owns dynamic use."""

import argparse
import hashlib
import json
from pathlib import Path


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def build_demand(bundle, compiled):
    if bundle["schema"] != 1 or compiled["schema"] != 1 or set(bundle["clips"]) != set(compiled["clips"]):
        raise ValueError("Incompatible demand inputs")
    clips, uses = {}, []
    for key, logical in sorted(bundle["clips"].items()):
        clip = compiled["clips"][key]
        page = compiled["artifacts"].get(clip["artifact"])
        if not page or clip["source_sha256"] != logical["sha256"] or clip["pivot"] != logical["pivot"]:
            raise ValueError("Stale demand source: " + key)
        width, height = page["size"]
        if min(width, height, page["bytes"]) <= 0 or max(width, height) > 16384:
            raise ValueError("Invalid demand page: " + key)
        if len(clip["frames"]) != (len(logical["ends"]) or 1):
            raise ValueError("Missing demand frame: " + key)
        for frame in clip["frames"]:
            x, y, w, h = frame["rect"]
            ox, oy = frame["offset"]
            if min(x, y, ox, oy) < 0 or min(w, h) <= 0 or x+w > width or y+h > height or (
                    ox+w > logical["cell"][0] or oy+h > logical["cell"][1]):
                raise ValueError("Invalid demand bounds: " + key)
        clips[key] = {"source_sha256": logical["sha256"], "page": clip["artifact"], "format": "png",
                      "cell": logical["cell"], "pivot": logical["pivot"], "ends_ms": logical["ends"],
                      "frames": clip["frames"]}

    def use(clip, scope, owner, start, end, phase=0, placement=None):
        if clip not in clips:
            raise ValueError("Missing demand dependency: " + str(clip))
        entry = {"clip": clip, "scope": scope, "owner": owner, "start_ms": start,
                 "end_ms": end, "phase_ms": phase}
        if placement is not None:
            entry["placement"] = placement  # The evaluator still decides whether it appears.
        uses.append(entry)

    # These are conservative authored windows, not a replacement for evaluator
    # decisions about actors, hits, targets, speed, seeking or branch timing.
    for scene, layers in sorted(bundle["scenes"].items()):
        for layer in layers["before"] + layers["after"]:
            use(layer["clip"], "scene", scene, 0, None, layer.get("offset", 0))
    for actor, roles in sorted(bundle["actors"].items()):
        for role, clip in sorted(roles.items()):
            if role != "label":
                use(clip, "actor-role", actor + "/" + role, None, None)
    for action, spec in sorted(bundle["actions"].items()):
        use(spec["clip"], "action", action, 0, None)
        for layer in spec.get("layers", []):
            clip, start = layer["clip"], layer.get("offset", 0)
            if clip not in clips:
                raise ValueError("Missing action layer: " + clip)
            duration = layer.get("flight") or (clips[clip]["ends_ms"] or [0])[-1]
            place = layer["place"]
            if place not in ("actor", "target", "projectile", "standard"):
                raise ValueError("Invalid action layer placement: " + action)
            use(clip, "action-layer", action, start, start + duration if duration else None, placement=place)
    pages = {key: {"path": page["path"], "sha256": key, "format": "png", "bytes": page["bytes"], "size": page["size"],
                   "rgba_bytes": page["size"][0] * page["size"][1] * 4}
             for key, page in sorted(compiled["artifacts"].items())}
    return {"schema": 1, "time_unit": "ms", "coverage": "conservative-evaluator-owned",
            "bundle_sha256": compiled["bundle_sha256"], "compiled_sha256": digest(compiled),
            "clips": clips, "pages": pages, "uses": uses}


def main():
    from package_presentation_assets import project, read
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("compiled", "bundle", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    compiled, _ = project(args.compiled.resolve(), args.bundle.resolve())
    value = build_demand(read(args.bundle / "bundle.json"), compiled)
    if args.verify:
        if args.out.read_bytes() != encode(value):
            raise ValueError("Demand sidecar differs from canonical inputs")
    else:
        with args.out.open("xb") as stream:
            stream.write(encode(value))
    print("DD_R3|DEMAND|PASS|" + digest(value))


if __name__ == "__main__":
    main()
