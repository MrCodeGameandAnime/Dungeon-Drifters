"""Validate the native executable/data configuration boundary before a build."""

import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def authored_identity(data):
    return {
        "schema": 1,
        "presentation": "authored",
        "resource_experiment": False,
        "catalog_sha256": sha256(data / "art/catalog.json"),
        "bundle_sha256": sha256(data / "presentation-proof/bundle.json"),
        "native_assets_sha256": sha256(data / "presentation-proof/assets.native.json"),
    }


def verify_data(data, expected):
    data = data.resolve()
    manifest = json.loads((data / "game-manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not manifest:
        raise ValueError("Native game manifest is empty or invalid")
    for name, digest in manifest.items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts or str(relative) != name or
                "\\" in name or ":" in name or not isinstance(digest, str) or
                not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("Invalid native data manifest entry: " + name)
        path = data / name
        if path.resolve() != path or not path.is_file() or sha256(path) != digest:
            raise ValueError("Missing or changed native data: " + name)
    actual = {path.relative_to(data).as_posix() for path in data.rglob("*") if path.is_file()}
    if actual != set(manifest) | {"game-manifest.json"}:
        raise ValueError("Native data inventory differs from its manifest")
    identity = data / "native-product.json"
    proof = data / "presentation-proof"
    if expected == "authored":
        required = {"native-product.json", "art/catalog.json",
                    "presentation-proof/bundle.json", "presentation-proof/assets.native.json"}
        if not required <= set(manifest) or not identity.is_file():
            raise ValueError("Authored presentation resources are required")
        if json.loads(identity.read_text(encoding="utf-8")) != authored_identity(data):
            raise ValueError("Authored native data identity does not match its resources")
    elif expected in ("legacy", "proof"):
        if identity.exists() or proof.exists() != (expected == "proof"):
            raise ValueError("Native data does not match the " + expected + " configuration")
    else:
        raise ValueError("Unknown native presentation configuration")
    return len(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--expect", choices=("legacy", "proof", "authored"), required=True)
    args = parser.parse_args()
    try:
        count = verify_data(args.data, args.expect)
    except (OSError, ValueError) as error:
        parser.exit(1, "Native data validation failed: " + str(error) + "\n")
    print("DD_NATIVE|DATA_CONTRACT|PASS|" + args.expect + "|files=" + str(count))


if __name__ == "__main__":
    main()
