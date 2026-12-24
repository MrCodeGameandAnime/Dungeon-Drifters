"""Compile the bounded portable-presentation proof from the authored Woodland data."""

import argparse
import hashlib
import json
import math
import struct
import subprocess
from functools import lru_cache
from pathlib import Path, PurePosixPath

from build_browser_site import _resolve_environment_scenes

ROOT = Path(__file__).resolve().parents[1]
SCENES = ("woodland-road", "woodland-rest")
ACTORS = ("branoc", "zhaivra", "goblin")
ACTIONS = (
    "branoc_starting_crestgrave_reaping",
    "zhaivra_starting_mournpoint_verdict",
    "enemy_goblin_move_slash",
    "enemy_goblin_move_jumping_slash",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def catalog_digest():
    return digest((ROOT / "web/play/woodland/catalog.json").read_bytes())


def projection_digest():
    return digest((ROOT / "web/play/woodland/projection.mjs").read_bytes())


def scene_digest():
    return digest((ROOT / "web/play/woodland/scene.mjs").read_bytes())


def resolved_catalog_digest():
    return digest(encode(load_catalog()[0]))


def validate_product_bundle(bundle, catalog):
    if (bundle.get("scope") != "approach" or bundle.get("catalog_sha256") != catalog_digest() or
            bundle.get("scene_sha256") != scene_digest() or
            bundle.get("resolved_catalog_sha256") != resolved_catalog_digest() or
            catalog.get("catalog_sha256") != bundle.get("catalog_sha256") or
            bundle.get("projection_sha256") != projection_digest() or
            bundle.get("formations") != load_formations() or bundle.get("formations") != catalog.get("formations") or
            bundle.get("boss_formation") != load_boss_formation() or
            bundle.get("boss_formation") != catalog.get("boss_formation") or
            catalog.get("projection_sha256") != projection_digest() or
            any(bundle.get(key) != catalog.get(key) for key in ("actors", "actions", "scenes")) or
            bundle.get("footprints") != catalog.get("movementFootprints") or
            set(bundle.get("clips", {})) != set(catalog.get("clips", {}))):
        raise ValueError("Incomplete or mismatched authored Approach bundle")
    for key, source in catalog["clips"].items():
        clip = bundle["clips"][key]
        ends, elapsed = [], 0
        for duration in source["times"]:
            elapsed += duration
            ends.append(elapsed)
        if any(clip.get(field) != source[field] for field in ("cell", "pivot", "columns")) or clip.get("ends") != ends:
            raise ValueError("Mismatched authored clip: " + key)
    unsigned = dict(bundle)
    expected = unsigned.pop("digest", None)
    if digest(encode(unsigned)) != expected:
        raise ValueError("Authored Approach bundle digest mismatch")


def load_catalog():
    path = ROOT / "web/play/woodland/catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    authored_clips = set(catalog["clips"])
    _resolve_environment_scenes(catalog, ROOT / "res/environments")
    return catalog, authored_clips


@lru_cache(maxsize=1)
def load_formations():
    result = subprocess.run(["node", str(ROOT / "presentation/extract_formations.mjs")],
                            check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(result.stdout)


@lru_cache(maxsize=1)
def load_boss_formation():
    result = subprocess.run(["node", str(ROOT / "presentation/extract_formations.mjs"), "--boss"],
                            check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(result.stdout)


def png_dimensions(path):
    with path.open("rb") as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
        raise ValueError("Invalid PNG: " + str(path))
    return struct.unpack(">II", header[16:24])


def positive_integer(value):
    return type(value) is int and value > 0


def pair(value, label, positive=False):
    if (not isinstance(value, list) or len(value) != 2 or
            any(type(n) not in (int, float) or not math.isfinite(n) for n in value) or
            (positive and min(value) <= 0)):
        raise ValueError("Invalid " + label)
    return value


def source_file(asset_root, name):
    if not isinstance(name, str) or not name or ":" in name:
        raise ValueError("Invalid asset path")
    relative = PurePosixPath(name)
    if (relative.is_absolute() or ".." in relative.parts or "\\" in name or
            relative.suffix.lower() != ".png"):
        raise ValueError("Invalid asset path: " + name)
    path = asset_root.joinpath(*relative.parts)
    if not path.resolve().is_relative_to(asset_root.resolve()):
        raise ValueError("Asset escapes root: " + name)
    current = asset_root
    for part in relative.parts:
        if part not in {entry.name for entry in current.iterdir()}:
            raise ValueError("Missing or incorrectly cased asset: " + name)
        current /= part
    return path


def compile_bundle(catalog, authored_clips, asset_root, *, scene_ids=SCENES, actor_ids=ACTORS, action_ids=ACTIONS):
    """Return semantic data and separate target resource maps; never mutate the catalog."""
    scenes = {key: catalog["scenes"][key] for key in scene_ids}
    actors = {key: catalog["actors"][key] for key in actor_ids}
    actions = {key: catalog["actions"][key] for key in action_ids}
    required = set()
    source_map = {}
    for key, scene in scenes.items():
        if set(scene) - {"label", "before", "after", "standard"}:
            raise ValueError("Unsupported scene fields: " + key)
        for layer in scene["before"] + scene["after"]:
            if set(layer) - {"clip", "anchor", "size", "opacity", "offset"}:
                raise ValueError("Unsupported scene layer: " + key)
            pair(layer["anchor"], key + " anchor")
            if "size" in layer:
                pair(layer["size"], key + " size", positive=True)
            if not 0 <= layer.get("opacity", 1) <= 1 or layer.get("offset", 0) < 0:
                raise ValueError("Invalid scene layer: " + key)
            required.add(layer["clip"])
        if "standard" in scene:
            required.add(scene["standard"])
        source_map["scenes/" + key] = "res/environments/environments.json#/environments/" + key
    for key, actor in actors.items():
        required.update(value for role, value in actor.items() if role != "label")
        source_map["actors/" + key] = "web/play/woodland/catalog.json#/actors/" + key
    for key, action in actions.items():
        if set(action) - {"clip", "impact", "melee", "reach", "strikeHeight", "lift", "layers"}:
            raise ValueError("Unsupported action fields: " + key)
        required.add(action["clip"])
        if type(action.get("impact", 0)) is not int or action.get("impact", 0) < 0:
            raise ValueError("Invalid impact: " + key)
        for layer in action.get("layers", []):
            if set(layer) - {"clip", "offset", "place", "flight", "behind", "shift"}:
                raise ValueError("Unsupported effect fields: " + key)
            if layer.get("place") not in ("actor", "target", "projectile", "standard"):
                raise ValueError("Unsupported effect placement: " + key)
            offset = layer.get("offset", 0)
            if (type(offset) is not int or offset < 0 or
                    (layer["place"] == "projectile" and not positive_integer(layer.get("flight")))):
                raise ValueError("Invalid effect timing: " + key)
            if "shift" in layer:
                pair(layer["shift"], key + " effect shift")
            required.add(layer["clip"])
        source_map["actions/" + key] = "web/play/woodland/catalog.json#/actions/" + key

    clips, browser_map, native_map = {}, {}, {}
    for key in sorted(required):
        if key not in catalog["clips"]:
            raise ValueError("Unknown clip: " + key)
        clip = catalog["clips"][key]
        cell = pair(clip["cell"], key + " cell", positive=True)
        pair(clip["pivot"], key + " pivot")
        columns, times = clip["columns"], clip["times"]
        if not all(positive_integer(n) for n in (*cell, columns, *times)):
            raise ValueError("Invalid clip grid or duration: " + key)
        path = source_file(asset_root, clip["path"])
        width, height = png_dimensions(path)
        if (width < cell[0] * columns or height % cell[1] or
                len(times) > columns * (height // cell[1])):
            raise ValueError("Clip exceeds PNG bounds: " + key)
        ends, elapsed = [], 0
        for duration in times:
            elapsed += duration
            ends.append(elapsed)
        content_hash = digest(path.read_bytes())
        clips[key] = {"cell": cell, "pivot": clip["pivot"], "columns": columns,
                      "ends": ends, "asset": key, "sha256": content_hash,
                      "image_size": [width, height]}
        relative = PurePosixPath(clip["path"]).as_posix()
        native_path = relative if relative.isascii() else "_encoded/" + digest(relative.encode("utf-8")) + ".png"
        browser_map[key] = {"path": relative, "sha256": content_hash,
                            "encoded_bytes": path.stat().st_size}
        native_map[key] = {"path": native_path, "sha256": content_hash,
                           "width": width, "height": height, "encoded_bytes": path.stat().st_size}
        origin = ("web/play/woodland/catalog.json#/clips/" if key in authored_clips
                  else "res/environments/environments.json#/assets/")
        source_map["clips/" + key] = origin + key

    for key, action in actions.items():
        ends = clips[action["clip"]]["ends"]
        if action.get("impact", 0) > (ends[-1] if ends else 0):
            raise ValueError("Impact outside action: " + key)
    for key, actor in actors.items():
        for role in ("approach", "retreat"):
            if role in actor and len(clips[actor[role]]["ends"]) < 5:
                raise ValueError("Incomplete movement stride: " + key + "/" + role)
    footprints = {key: catalog["movementFootprints"][key] for key in actor_ids}
    for key, footprint in footprints.items():
        if (not isinstance(footprint, list) or len(footprint) not in (3, 4) or
                not all(positive_integer(n) for n in footprint[:3])):
            raise ValueError("Invalid movement footprint: " + key)
        if len(footprint) == 4:
            if not isinstance(footprint[3], list) or not footprint[3]:
                raise ValueError("Invalid footprint bands: " + key)
            for band in footprint[3]:
                pair(band, key + " footprint band")
        source_map["footprints/" + key] = "web/play/woodland/catalog.json#/movementFootprints/" + key
    # Numeric indices are scoped to this bundle digest; authored IDs remain the public keys.
    indices = {kind: {key: index for index, key in enumerate(sorted(records))}
               for kind, records in (("clips", clips), ("actors", actors),
                                     ("actions", actions), ("scenes", scenes))}
    formations = load_formations()
    for side, groups in formations.items():
        for count, slots in groups.items():
            if len(slots) != int(count):
                raise ValueError("Incomplete formation: " + side + "/" + count)
            for slot in slots:
                pair(slot, side + " formation")
    source_map["formations"] = "web/play/woodland/projection.mjs#actorLayout"
    bundle = {"schema": 1, "canvas": [1920, 1080], "clips": clips, "actors": actors,
              "actions": actions, "scenes": scenes, "footprints": footprints,
              "formations": formations, "indices": indices}
    if "goblin_lord" in actors:
        boss = load_boss_formation()
        if len(boss) != 4:
            raise ValueError("Incomplete boss formation")
        for slot in boss:
            pair(slot, "boss formation")
        bundle["boss_formation"] = boss
        source_map["boss_formation"] = "web/play/woodland/projection.mjs#actorLayout"
    bundle["digest"] = digest(encode(bundle))
    return bundle, {"browser": browser_map, "native": native_map}, source_map


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New output directory")
    parser.add_argument("--scope", choices=("reference", "approach"), default="reference",
                        help="Reference proof or complete authored Approach")
    args = parser.parse_args()
    catalog, authored_clips = load_catalog()
    scope = {} if args.scope == "reference" else {
        "scene_ids": tuple(key for key in catalog["scenes"] if key != "hub-portal"),
        "actor_ids": tuple(catalog["actors"]), "action_ids": tuple(catalog["actions"])}
    bundle, maps, sources = compile_bundle(catalog, authored_clips, ROOT / "res", **scope)
    if args.scope == "approach":
        bundle.update(scope="approach", catalog_sha256=catalog_digest(), projection_sha256=projection_digest(),
                      scene_sha256=scene_digest(), resolved_catalog_sha256=resolved_catalog_digest())
        bundle.pop("digest")
        bundle["digest"] = digest(encode(bundle))
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "bundle.json").write_bytes(encode(bundle))
    for target, mapping in maps.items():
        (args.output / ("assets." + target + ".json")).write_bytes(encode(mapping))
    (args.output / "source-map.json").write_bytes(encode(sources))
    print("DD_PRESENTATION|COMPILE|PASS|" + bundle["digest"])


if __name__ == "__main__":
    main()
