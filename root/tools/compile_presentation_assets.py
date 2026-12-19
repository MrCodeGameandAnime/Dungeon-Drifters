"""Build-only, lossless presentation asset experiments. Outputs are opt-in."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import time
import zlib

import PIL
from PIL import Image, ImageChops, PngImagePlugin

PILLOW_VERSION = "12.3.0"
GUTTER = 2
MAX_SIDE = 16384
COLOR_CHUNKS = {b"cHRM", b"gAMA", b"sRGB"}
UNSUPPORTED_CHUNKS = {b"sBIT", b"cICP", b"mDCV", b"cLLI", b"eXIf", b"bKGD", b"acTL"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def png_metadata(path):
    color = {}
    unsupported = []
    with path.open("rb") as stream:
        if stream.read(8) != b"\x89PNG\r\n\x1a\n":
            raise ValueError("Not a PNG: " + path.name)
        while True:
            header = stream.read(8)
            if len(header) != 8:
                raise ValueError("Truncated PNG: " + path.name)
            size, kind = struct.unpack(">I4s", header)
            if kind in COLOR_CHUNKS:
                color[kind] = stream.read(size)
                if len(color[kind]) != size:
                    raise ValueError("Truncated PNG metadata")
            else:
                if kind in UNSUPPORTED_CHUNKS:
                    unsupported.append(kind.decode("ascii"))
                stream.seek(size, 1)
            if len(stream.read(4)) != 4:
                raise ValueError("Truncated PNG CRC")
            if kind == b"IEND":
                break
    return color, sorted(set(unsupported))


def frame_boxes(spec, image_size):
    width, height = spec["cell"]
    columns = spec["columns"]
    if min(width, height, columns) <= 0:
        raise ValueError("Invalid frame grid")
    boxes = []
    for index in range(len(spec["times"]) or 1):
        x, y = index % columns * width, index // columns * height
        if x + width > image_size[0] or y + height > image_size[1]:
            raise ValueError("Frame outside source")
        boxes.append((x, y, x + width, y + height))
    return boxes


def crop_bounds(frame):
    width, height = frame.size
    bounds = frame.getbbox(alpha_only=False)
    if not bounds:
        return (0, 0, 1, 1)
    x, y, right, bottom = bounds
    return (max(0, x - GUTTER), max(0, y - GUTTER),
            min(width, right + GUTTER), min(height, bottom + GUTTER))


def union(bounds):
    return (min(b[0] for b in bounds), min(b[1] for b in bounds),
            max(b[2] for b in bounds), max(b[3] for b in bounds))


def shelf_layout(sizes):
    """Choose the smallest deterministic shelf layout, including sampling gutters."""
    padded = [(w + 2 * GUTTER, h + 2 * GUTTER) for w, h in sizes]
    minimum = max(w for w, _ in padded)
    area = sum(w * h for w, h in padded)
    widths = {minimum, max(minimum, math.isqrt(area)), sum(w for w, _ in padded)}
    widths.update(1 << i for i in range(1, 15))
    candidates = []
    for limit in sorted(w for w in widths if minimum <= w <= MAX_SIDE):
        x = y = row_height = used = 0
        positions = {}
        for index in sorted(range(len(padded)), key=lambda i: (-padded[i][1], -padded[i][0], i)):
            width, height = padded[index]
            if x and x + width > limit:
                y += row_height
                x = row_height = 0
            positions[index] = (x + GUTTER, y + GUTTER)
            x += width
            used = max(used, x)
            row_height = max(row_height, height)
        total_h = y + row_height
        if used <= MAX_SIDE and total_h <= MAX_SIDE:
            candidates.append((used * total_h, max(used, total_h), used, total_h, positions))
    if not candidates:
        raise ValueError("No supported atlas layout")
    _, _, width, height, positions = min(candidates, key=lambda c: c[:4])
    return (width, height), positions


def packed_image(image, spec, profile):
    boxes = frame_boxes(spec, image.size)
    frames = [image.crop(box) for box in boxes]
    bounds = [crop_bounds(frame) for frame in frames]
    if profile == "trim":
        bounds = [union(bounds)] * len(frames)
    sizes = [(b[2] - b[0], b[3] - b[1]) for b in bounds]
    if profile == "trim":
        columns = min(spec["columns"], len(frames))
        w, h = sizes[0]
        stride_w, stride_h = w + 2 * GUTTER, h + 2 * GUTTER
        dimensions = (columns * stride_w, ((len(frames) + columns - 1) // columns) * stride_h)
        if max(dimensions) > MAX_SIDE:
            raise ValueError("Trim layout exceeds target limit")
        positions = {i: (i % columns * stride_w + GUTTER, i // columns * stride_h + GUTTER)
                     for i in range(len(frames))}
    else:
        dimensions, positions = shelf_layout(sizes)
    result = Image.new("RGBA", dimensions)
    mapping = []
    for i, (frame, box, bound, size) in enumerate(zip(frames, boxes, bounds, sizes)):
        x, y = positions[i]
        left, top, right, bottom = bound
        # Copy neighboring source pixels into the gutter, including adjacent
        # cells at sheet boundaries, so linear filtering sees the same texels.
        gx, gy = box[0] + left - GUTTER, box[1] + top - GUTTER
        tile = image.crop((gx, gy, box[0] + right + GUTTER, box[1] + bottom + GUTTER))
        result.paste(tile, (x - GUTTER, y - GUTTER))
        restored = Image.new("RGBA", frame.size)
        restored.paste(result.crop((x, y, x + size[0], y + size[1])), (left, top))
        if ImageChops.difference(frame, restored).getbbox(alpha_only=False):
            raise ValueError("Pixel reconstruction failed")
        mapping.append({"rect": [x, y, *size], "offset": [left, top], "source_rect": list(box)})
        tile.close()
        restored.close()
        frame.close()
    return result, mapping


def identity_mapping(spec, size):
    return [{"rect": [b[0], b[1], b[2] - b[0], b[3] - b[1]],
             "offset": [0, 0], "source_rect": list(b)} for b in frame_boxes(spec, size)]


def compile_assets(art, keys, profile, out):
    if PIL.__version__ != PILLOW_VERSION:
        raise ValueError("Expected Pillow " + PILLOW_VERSION)
    catalog_path = art / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    if not keys or len(set(keys)) != len(keys) or any(k not in catalog["clips"] for k in keys):
        raise ValueError("Invalid clip selection")
    out.mkdir(parents=False, exist_ok=False)
    compiled = out / "data/art/compiled"
    compiled.mkdir(parents=True)
    manifest = {"schema": 1, "profile": profile, "catalog_sha256": digest(catalog_path.read_bytes()),
                "compiler_sha256": digest(Path(__file__).read_bytes()), "pillow": PIL.__version__,
                "zlib": zlib.ZLIB_VERSION, "clips": {}, "artifacts": {}}
    staged = json.loads(json.dumps(catalog))
    staged["clips"] = {key: staged["clips"][key] for key in sorted(keys)}
    started = time.perf_counter()
    for key in sorted(keys):
        spec = catalog["clips"][key]
        relative = Path(spec["path"])
        source_path = (art / relative).resolve()
        if relative.is_absolute() or ".." in relative.parts or art.resolve() not in source_path.parents:
            raise ValueError("Invalid source path")
        source_hash = digest(source_path.read_bytes())
        color, unsupported = png_metadata(source_path)
        with Image.open(source_path) as source:
            image = source.convert("RGBA")
            mapping = identity_mapping(spec, image.size)
            status = "compiled"
            if profile == "control" or unsupported:
                payload = source_path.read_bytes()
                extension = "png"
                output_size = image.size
                status = "control" if profile == "control" else "metadata-passthrough"
            else:
                if profile in ("trim", "atlas"):
                    output, mapping = packed_image(image, spec, profile)
                else:
                    output = image
                output_size = output.size
                if profile == "raw":
                    payload = output.tobytes()
                    extension = "rgba"
                else:
                    import io
                    info = PngImagePlugin.PngInfo()
                    for kind, value in sorted(color.items()):
                        info.add(kind, value)
                    buffer = io.BytesIO()
                    output.save(buffer, format="PNG", compress_level=6, optimize=False,
                                pnginfo=info, icc_profile=source.info.get("icc_profile"))
                    payload = buffer.getvalue()
                    extension = "png"
                    with Image.open(io.BytesIO(payload)) as check:
                        if ImageChops.difference(output, check.convert("RGBA")).getbbox(alpha_only=False):
                            raise ValueError("PNG round trip failed: " + key)
                        if check.info.get("icc_profile") != source.info.get("icc_profile"):
                            raise ValueError("ICC profile changed: " + key)
                    tmp_color = {}
                    with io.BytesIO(payload) as stream:
                        if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                            raise ValueError("Invalid encoded PNG")
                        while True:
                            size, kind = struct.unpack(">I4s", stream.read(8))
                            data = stream.read(size)
                            stream.read(4)
                            if kind in COLOR_CHUNKS:
                                tmp_color[kind] = data
                            if kind == b"IEND":
                                break
                    if tmp_color != color:
                        raise ValueError("PNG color metadata changed: " + key)
                if output is not image:
                    output.close()
            image.close()
        artifact_hash = digest(payload)
        name = artifact_hash + "." + extension
        destination = compiled / name
        if not destination.exists():
            destination.write_bytes(payload)
        artifact_path = "compiled/" + name
        staged["clips"][key]["path"] = artifact_path
        manifest["artifacts"][artifact_hash] = {
            "path": "data/art/" + artifact_path, "bytes": len(payload), "size": list(output_size),
            "format": extension,
        }
        manifest["clips"][key] = {
            "source_sha256": source_hash, "artifact": artifact_hash, "status": status,
            "logical_cell": spec["cell"], "pivot": spec["pivot"], "times": spec["times"], "frames": mapping,
        }
    (out / "manifest.json").write_bytes(encode(manifest))
    # This catalog is only for the isolated decode probe; it is not a render catalog.
    (out / "data/art/catalog.json").write_bytes(encode(staged))
    metrics = {"elapsed_ms": (time.perf_counter() - started) * 1000,
               "artifact_bytes": sum(a["bytes"] for a in manifest["artifacts"].values()),
               "artifact_rgba_bytes": sum(a["size"][0] * a["size"][1] * 4 for a in manifest["artifacts"].values()),
               "clips": len(keys), "profile": profile}
    (out / "build-metrics.json").write_bytes(encode(metrics))
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", required=True, type=Path)
    parser.add_argument("--keys", required=True, type=Path)
    parser.add_argument("--profile", required=True, choices=("control", "reencode", "trim", "atlas", "raw"))
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--demand-bundle", type=Path, help="Optionally emit a versioned demand sidecar")
    args = parser.parse_args()
    metrics = compile_assets(args.art.resolve(), json.loads(args.keys.read_text(encoding="utf-8")),
                             args.profile, args.out.resolve())
    if args.demand_bundle:
        from compile_presentation_demand import build_demand, encode as encode_demand
        from package_presentation_assets import project, read
        compiled, _ = project(args.out.resolve(), args.demand_bundle.resolve())
        value = build_demand(read(args.demand_bundle / "bundle.json"), compiled)
        (args.out / "demand.v1.json").write_bytes(encode_demand(value))
    print("DD_R2|COMPILE|PASS|" + json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    main()
