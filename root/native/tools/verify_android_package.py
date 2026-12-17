"""Verify packaged game data, ABI coverage, and 16 KiB native alignment."""

import argparse
import hashlib
import json
import struct
import zipfile
from pathlib import Path, PurePosixPath


ABIS = {"arm64-v8a": 183, "x86_64": 62}
PAGE = 16384


def verify_elf(data, machine, name):
    if len(data) < 64 or data[:6] != b"\x7fELF\x02\x01":
        raise ValueError(f"{name}: expected little-endian ELF64")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    if header[2] != machine or header[9] != 56:
        raise ValueError(f"{name}: wrong machine or program header size")
    offset, count = header[5], header[10]
    if offset + count * 56 > len(data):
        raise ValueError(f"{name}: truncated program headers")
    loads = []
    for index in range(count):
        segment = struct.unpack_from("<IIQQQQQQ", data, offset + index * 56)
        if segment[0] == 1:  # PT_LOAD
            loads.append(segment[7])
            if segment[7] < PAGE or (segment[2] - segment[3]) % PAGE:
                raise ValueError(f"{name}: PT_LOAD is not 16 KiB aligned")
    if not loads:
        raise ValueError(f"{name}: no loadable segments")
    return min(loads)


def verify(apk, expected_manifest=None):
    with zipfile.ZipFile(apk) as archive, apk.open("rb") as raw:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        if len(names) != len(entries):
            raise ValueError("duplicate ZIP entries")
        prefix = "assets/dd-game/"
        manifest_name = prefix + "game-manifest.json"
        manifest_bytes = archive.read(manifest_name)
        if expected_manifest and manifest_bytes != expected_manifest.read_bytes():
            raise ValueError("APK does not contain the selected game manifest")
        manifest = json.loads(manifest_bytes)
        expected = {manifest_name}
        for name, digest in manifest.items():
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or str(path) != name:
                raise ValueError(f"invalid asset path: {name}")
            asset = prefix + name
            expected.add(asset)
            with archive.open(asset) as source:
                hasher = hashlib.sha256()
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    hasher.update(block)
            if hasher.hexdigest() != digest:
                raise ValueError(f"asset hash mismatch: {name}")
        actual = {name for name in names if name.startswith(prefix) and not name.endswith("/")}
        if actual != expected:
            raise ValueError("unexpected game assets: " + repr(sorted(actual ^ expected)))

        libraries = {abi: [] for abi in ABIS}
        for entry in entries:
            if not (entry.filename.startswith("lib/") and entry.filename.endswith(".so")):
                continue
            _, abi, _ = entry.filename.split("/", 2)
            if abi not in ABIS or entry.compress_type != zipfile.ZIP_STORED:
                raise ValueError(f"unexpected or compressed library: {entry.filename}")
            raw.seek(entry.header_offset)
            local = raw.read(30)
            if local[:4] != b"PK\x03\x04":
                raise ValueError("invalid local ZIP header")
            name_length, extra_length = struct.unpack_from("<HH", local, 26)
            if (entry.header_offset + 30 + name_length + extra_length) % PAGE:
                raise ValueError(f"{entry.filename}: ZIP data is not 16 KiB aligned")
            alignment = verify_elf(archive.read(entry), ABIS[abi], entry.filename)
            libraries[abi].append((entry.filename, alignment))
        if any(not items for items in libraries.values()):
            raise ValueError("missing required ABI")
        return len(manifest), libraries


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("apk", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    count, libraries = verify(args.apk, args.manifest)
    print(f"DD_NATIVE|APK|PASS|assets={count}|libraries={libraries}")
