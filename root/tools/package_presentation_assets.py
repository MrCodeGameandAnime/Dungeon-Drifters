"""Package an opt-in, bounded presentation asset experiment for existing hosts."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def project(compiled, bundle):
    source = read(compiled / "manifest.json")
    semantic = read(bundle / "bundle.json")
    assets = read(bundle / "assets.browser.json")
    if source["schema"] != 1 or source["profile"] not in ("control", "reencode", "trim", "atlas"):
        raise ValueError("Unsupported compiled asset profile")
    if semantic["schema"] != 1 or set(semantic["clips"]) != set(assets):
        raise ValueError("Invalid presentation bundle")
    representation = "grouped" if "grouping" in source else ("atlas" if source["profile"] == "atlas" else "canonical")
    manifest = {"schema": 1, "profile": source["profile"], "representation": representation, "bundle_sha256": sha(bundle / "bundle.json"),
                "clips": {}, "artifacts": {}}
    files = {}
    for key, logical in sorted(semantic["clips"].items()):
        clip = source["clips"][key]
        if clip["source_sha256"] != logical["sha256"] or assets[key]["sha256"] != logical["sha256"]:
            raise ValueError("Source identity mismatch: " + key)
        if clip["logical_cell"] != logical["cell"] or clip["pivot"] != logical["pivot"]:
            raise ValueError("Logical geometry mismatch: " + key)
        artifact = source["artifacts"][clip["artifact"]]
        relative = Path(artifact["path"])
        path = (compiled / relative).resolve()
        if relative.is_absolute() or ".." in relative.parts or compiled.resolve() not in path.parents:
            raise ValueError("Invalid artifact path")
        if artifact["format"] != "png" or sha(path) != clip["artifact"] or path.stat().st_size != artifact["bytes"]:
            raise ValueError("Invalid artifact: " + key)
        width, height = artifact["size"]
        frames = []
        for frame in clip["frames"]:
            x, y, w, h = frame["rect"]
            ox, oy = frame["offset"]
            if (min(x, y, ox, oy) < 0 or min(w, h) <= 0 or x + w > width or y + h > height or
                    ox + w > logical["cell"][0] or oy + h > logical["cell"][1]):
                raise ValueError("Invalid frame mapping: " + key)
            frames.append({"rect": [x, y, w, h], "offset": [ox, oy]})
        if len(frames) != (len(logical["ends"]) or 1):
            raise ValueError("Frame count mismatch: " + key)
        name = "images/" + clip["artifact"] + ".png"
        manifest["clips"][key] = {"artifact": clip["artifact"], "source_sha256": logical["sha256"],
                                   "cell": logical["cell"], "pivot": logical["pivot"], "frames": frames}
        manifest["artifacts"][clip["artifact"]] = {"path": name, "size": [width, height],
                                                   "bytes": artifact["bytes"]}
        files[name] = path
    return manifest, files


def install(destination, manifest, files):
    destination.mkdir(exist_ok=False)
    (destination / "images").mkdir()
    for name, source in files.items():
        shutil.copyfile(source, destination / name)
    (destination / "manifest.json").write_bytes(encode(manifest))


def package(compiled, bundle, site=None, data=None, demand=False):
    manifest, files = project(compiled, bundle)
    sidecar = None
    if demand:
        from compile_presentation_demand import build_demand, encode as encode_demand
        sidecar = encode_demand(build_demand(read(bundle / "bundle.json"), manifest))
        existing = compiled / "demand.v1.json"
        if existing.exists() and existing.read_bytes() != sidecar:
            raise ValueError("Stale compiled demand sidecar")
    if not site and not data:
        raise ValueError("Select a browser site or native data directory")
    browser_proof = site / "presentation-proof" if site else None
    if site and (not (browser_proof / "manifest.json").is_file() or (browser_proof / "compiled-assets").exists()):
        raise ValueError("Expected fresh browser proof package")
    if data and (not (data / "game-manifest.json").is_file() or (data / "presentation-assets").exists()):
        raise ValueError("Expected fresh native data package")
    if site:
        destination = browser_proof / "compiled-assets"
        install(destination, manifest, files)
        if sidecar:
            (destination / "demand.v1.json").write_bytes(sidecar)
        outer = read(browser_proof / "manifest.json")
        if outer["files"]["bundle.json"] != manifest["bundle_sha256"]:
            raise ValueError("Browser bundle identity mismatch")
        outer["compiled_assets_sha256"] = sha(destination / "manifest.json")
        if sidecar:
            outer["demand_v1_sha256"] = sha(destination / "demand.v1.json")
        (browser_proof / "manifest.json").write_bytes(encode(outer))
    if data:
        if sha(data / "presentation-proof/bundle.json") != manifest["bundle_sha256"]:
            raise ValueError("Native bundle identity mismatch")
        destination = data / "presentation-assets"
        install(destination, manifest, files)
        if sidecar:
            (destination / "demand.v1.json").write_bytes(sidecar)
        game_manifest = read(data / "game-manifest.json")
        for path in sorted(destination.rglob("*")):
            if path.is_file():
                game_manifest[path.relative_to(data).as_posix()] = sha(path)
        (data / "game-manifest.json").write_bytes(encode(game_manifest))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("compiled", "bundle", "site", "data"):
        parser.add_argument("--" + name, type=Path, required=name in ("compiled", "bundle"))
    parser.add_argument("--demand", action="store_true")
    args = parser.parse_args()
    package(args.compiled.resolve(), args.bundle.resolve(), args.site, args.data, args.demand)
    print("DD_R2|PACKAGE|PASS")


if __name__ == "__main__":
    main()
