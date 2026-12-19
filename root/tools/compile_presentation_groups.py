"""Build one opt-in, lossless co-use grouping of the R2 clip pages."""

import argparse
import copy
import io
from pathlib import Path
import shutil

from PIL import Image, ImageChops, PngImagePlugin, __version__

from compile_presentation_assets import MAX_SIDE, PILLOW_VERSION, digest, encode, png_metadata, shelf_layout
from package_presentation_assets import read, sha

MAX_GROUP = 2
MAX_SIDE_GROUP = 4096


def groups(manifest, traces, root):
    signatures = {key: {} for key in manifest["artifacts"]}
    for scope, trace in sorted(traces.items()):
        for clip, frames in trace["frames"].items():
            page = manifest["clips"][clip]["artifact"]
            first = min(t for _, t in frames) // 250
            signatures[page][scope] = min(first, signatures[page].get(scope, first))
    buckets = {}
    for key, signature in signatures.items():
        artifact = manifest["artifacts"][key]
        path = root / artifact["path"]
        if sha(path) != key:
            raise ValueError("Stale atlas page")
        color, unsupported = png_metadata(path)
        with Image.open(path) as image:
            icc = image.info.get("icc_profile")
        # Pages with no observed use stay independent; do not guess their affinity.
        color_key = tuple(sorted(color.items())), icc, tuple(unsupported)
        bucket = tuple(sorted(signature.items())), color_key, key if not signature or unsupported else ""
        buckets.setdefault(bucket, []).append(key)
    result = []
    for _, pages in sorted(buckets.items(), key=lambda item: min(item[1])):
        pending = sorted(pages)
        while pending:
            first = pending.pop(0)
            pair = None
            for other in pending:
                sizes = [manifest["artifacts"][p]["size"] for p in (first, other)]
                if any(max(size) > MAX_SIDE_GROUP for size in sizes):
                    continue
                size, _ = shelf_layout(sizes)
                old_area = sum(w*h for w, h in sizes)
                if max(size) <= MAX_SIDE_GROUP and size[0]*size[1] <= old_area * 1.10:
                    pair = other
                    break
            result.append([first] if pair is None else [first, pair])
            if pair is not None:
                pending.remove(pair)
    return result


def compile_groups(source, trace_file, out):
    if __version__ != PILLOW_VERSION:
        raise ValueError("Unexpected Pillow version")
    manifest = read(source / "manifest.json")
    traces = read(trace_file)["traces"]
    partitions = groups(manifest, traces, source)
    out.mkdir(parents=True, exist_ok=False)
    folder = out / "data/art/compiled"
    folder.mkdir(parents=True)
    result = copy.deepcopy(manifest)
    result["artifacts"] = {}
    result["grouping"] = {"schema": 1, "source_sha256": sha(source / "manifest.json"),
                          "trace_sha256": sha(trace_file), "max_group": MAX_GROUP,
                          "first_use_bucket_ms": 250, "max_side": MAX_SIDE_GROUP}
    for partition in partitions:
        originals = [manifest["artifacts"][key] for key in partition]
        if len(partition) == 1:
            key = partition[0]
            shutil.copyfile(source / originals[0]["path"], folder / (key + ".png"))
            result["artifacts"][key] = dict(originals[0], path="data/art/compiled/" + key + ".png")
            continue
        size, positions = shelf_layout([p["size"] for p in originals])
        with Image.new("RGBA", size) as page:
            for index, artifact in enumerate(originals):
                with Image.open(source / artifact["path"]) as image:
                    page.paste(image.convert("RGBA"), positions[index])
            first_path = source / originals[0]["path"]
            color, _ = png_metadata(first_path)
            info = PngImagePlugin.PngInfo()
            for kind, value in sorted(color.items()):
                info.add(kind, value)
            with Image.open(first_path) as first:
                icc = first.info.get("icc_profile")
            buffer = io.BytesIO()
            page.save(buffer, format="PNG", compress_level=6, optimize=False, pnginfo=info, icc_profile=icc)
            payload = buffer.getvalue()
            with Image.open(io.BytesIO(payload)) as check:
                if ImageChops.difference(page, check.convert("RGBA")).getbbox(alpha_only=False):
                    raise ValueError("Grouped PNG round trip failed")
            key = digest(payload)
            (folder / (key + ".png")).write_bytes(payload)
            result["artifacts"][key] = {"path": "data/art/compiled/" + key + ".png", "bytes": len(payload),
                                       "size": list(size), "format": "png"}
            for index, old in enumerate(partition):
                x, y = positions[index]
                for clip in result["clips"].values():
                    if clip["artifact"] != old:
                        continue
                    clip["artifact"] = key
                    for frame in clip["frames"]:
                        frame["rect"][0] += x
                        frame["rect"][1] += y
                with Image.open(source / originals[index]["path"]) as image:
                    w, h = image.size
                    if ImageChops.difference(image.convert("RGBA"), page.crop((x, y, x+w, y+h))).getbbox(alpha_only=False):
                        raise ValueError("Grouped source reconstruction failed")
    (out / "manifest.json").write_bytes(encode(result))
    return {"groups": len(partitions), "merged": sum(len(p) > 1 for p in partitions),
            "manifest_sha256": sha(out / "manifest.json")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "traces", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print("DD_R3|GROUPS|PASS|", compile_groups(args.source, args.traces, args.out))


if __name__ == "__main__":
    main()
