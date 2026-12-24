"""Bind a packaged client to its Release build cache and declared source."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re


CONFIGURATIONS = {
    "original": ("OFF", "OFF"),
    "shared": ("ON", "OFF"),
    "deadline": ("ON", "ON"),
    "authored": ("OFF", "OFF"),
}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_data(manifest):
    manifest = Path(manifest)
    root = manifest.parent.resolve()
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, dict) or not entries:
        raise ValueError("invalid game data manifest")
    expected = {manifest.name}
    for name, sha in entries.items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts or str(relative) != name or
                "\\" in name or ":" in name or not isinstance(sha, str) or
                not re.fullmatch(r"[0-9a-f]{64}", sha)):
            raise ValueError("invalid game data manifest entry")
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or digest(path) != sha:
            raise ValueError("game data hash mismatch: " + name)
        expected.add(name)
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    if actual != expected:
        raise ValueError("game data contains missing or unexpected files")
    return len(entries)


def cache_values(path):
    values = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith(("#", "//")):
            continue
        key, sep, value = line.partition("=")
        if sep and ":" in key:
            values[key.split(":", 1)[0]] = value
    return values


def check_configuration(variant, values):
    if variant not in CONFIGURATIONS:
        raise ValueError("unknown variant")
    expected = CONFIGURATIONS[variant]
    def cmake_boolean(value):
        if value in ("ON", "TRUE", "1", "YES", "Y"):
            return "ON"
        if value in ("OFF", "FALSE", "0", "NO", "N"):
            return "OFF"
        return None

    actual = tuple(cmake_boolean(values.get(key)) for key in
                   ("DD_PRESENTATION_PROOF", "DD_RESOURCE_EXPERIMENT"))
    authored = cmake_boolean(values.get("DD_AUTHORED_PRESENTATION") or "OFF")
    if (values.get("CMAKE_BUILD_TYPE") != "Release" or actual != expected or
            authored != ("ON" if variant == "authored" else "OFF")):
        raise ValueError("build cache does not match the requested Release variant")


def collect(variant, source_sha, cache, built_exe, packaged_exe):
    if not re.fullmatch(r"[0-9a-fA-F]{40}", source_sha):
        raise ValueError("source SHA must be a full Git commit")
    values = cache_values(cache)
    check_configuration(variant, values)
    binary = digest(built_exe)
    if binary != digest(packaged_exe):
        raise ValueError("packaged executable differs from the build output")
    manifest = Path(packaged_exe).parent / "game-data" / "game-manifest.json"
    count = verify_data(manifest)
    return {"version": 1, "variant": variant, "declared_source_sha": source_sha.lower(),
            "executable_sha256": binary, "manifest_sha256": digest(manifest),
            "cache_sha256": digest(cache), "data_file_count": count,
            "configuration": {key: values.get(key) for key in (
                "CMAKE_BUILD_TYPE", "CMAKE_HOME_DIRECTORY", "DD_AUTHORED_PRESENTATION", "DD_PRESENTATION_PROOF",
                "DD_RESOURCE_EXPERIMENT")}}


def verify(record, variant, exe, manifest):
    if record.get("version") != 1 or record.get("variant") != variant:
        raise ValueError("provenance variant does not match")
    if not re.fullmatch(r"[0-9a-f]{40}", record.get("declared_source_sha", "")):
        raise ValueError("missing source SHA")
    if not re.fullmatch(r"[0-9a-f]{64}", record.get("cache_sha256", "")):
        raise ValueError("missing cache digest")
    check_configuration(variant, record.get("configuration", {}))
    if record.get("executable_sha256") != digest(exe) or record.get("manifest_sha256") != digest(manifest):
        raise ValueError("packaged artifact does not match provenance")
    if record.get("data_file_count") != verify_data(manifest):
        raise ValueError("packaged data inventory does not match provenance")


def verify_runtime(variant, log):
    if "Portable presentation unavailable" in log and variant != "original":
        raise ValueError("shared presentation fell back to the original renderer")
    for marker in ("DD_R4|RESOURCE_FALLBACK|", "DD_R4|RESOURCE_TIMEOUT|",
                   "DD_R4|RESOURCE_ERROR|", "DD_R4|WORKER_ERROR|", "DD_R4|FAULT|"):
        if marker in log:
            raise ValueError("runtime reported a resource failure: " + marker)
    if variant == "deadline":
        required = ("DD_R4|RESOURCE_MODE|deadline|canonical|2-workers",
                    "DD_R4|UPLOAD_MODE|one", "DD_R4|BUDGET_MIB|256")
        if not all(marker in log for marker in required):
            raise ValueError("effective deadline policy markers are missing")
    elif "DD_R4|RESOURCE_MODE|" in log:
        raise ValueError("unexpected experimental resource policy")
    if variant == "authored":
        if ("DD_NATIVE|PRESENTATION|authored|resource=off" not in log or
                "DD_NATIVE|AUTHORED_BATCH|" not in log or "DD_NATIVE|AUTHORED_BATCH_FAILED|" in log or
                "DD_NATIVE|AUTHORED_DRAW_FAILED" in log):
            raise ValueError("authored presentation was not exercised successfully")
    elif "DD_NATIVE|PRESENTATION|authored|" in log:
        raise ValueError("unexpected authored presentation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=CONFIGURATIONS, required=True)
    parser.add_argument("--source-sha", required=True, help="declared source commit, not a build attestation")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--built-exe", type=Path, required=True)
    parser.add_argument("--packaged-exe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new provenance file")
    args = parser.parse_args()
    record = collect(args.variant, args.source_sha, args.cache, args.built_exe, args.packaged_exe)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
