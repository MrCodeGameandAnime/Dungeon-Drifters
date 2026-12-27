"""Synchronize the verified rolling native playtest into root/output."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


REPO = "MrCodeGameandAnime/Dungeon-Drifters"
RELEASE = "native-playtest-latest"
ARTIFACTS = (
    "desktop/windows/DungeonDrifters-Windows.zip",
    "android/DungeonDrifters-Android-debug.apk",
)
RECEIPT = ".native-playtest-manifest.json"
OUTPUT = Path(__file__).resolve().parents[1] / "output"


def run_gh(*args):
    result = subprocess.run(
        ["gh", *args], check=True, capture_output=True, text=True, encoding="utf-8"
    )
    return result.stdout


def matches_file(path, artifact):
    if not path.is_file() or path.stat().st_size != artifact["size_bytes"]:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest() == artifact["sha256"]


def validate_manifest(manifest):
    if manifest.get("schema") != 1:
        raise ValueError("Unsupported playtest manifest schema")
    sha = manifest.get("source_sha", "")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid source SHA")
    for key in ("ui_identity_sha256", "android_debug_certificate_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", manifest.get(key, "")):
            raise ValueError(f"Invalid {key}")
    run = re.fullmatch(
        rf"https://github\.com/{re.escape(REPO)}/actions/runs/(\d+)",
        manifest.get("run_url", ""),
    )
    if not run:
        raise ValueError("Invalid playtest workflow URL")
    artifacts = manifest.get("artifacts", [])
    if len(artifacts) != len(ARTIFACTS):
        raise ValueError("Unexpected artifact count")
    by_path = {}
    for item in artifacts:
        path = item.get("path")
        if path not in ARTIFACTS or path in by_path:
            raise ValueError("Unexpected or duplicate artifact path")
        if not re.fullmatch(r"[0-9a-f]{64}", item.get("sha256", "")):
            raise ValueError(f"Invalid hash for {path}")
        if type(item.get("size_bytes")) is not int or item["size_bytes"] <= 0:
            raise ValueError(f"Invalid size for {path}")
        by_path[path] = item
    return sha, run.group(1), by_path


def destination(output, relative):
    path = output / relative
    if (path.is_symlink() or (path.exists() and not path.is_file())
            or not path.parent.resolve().is_relative_to(output)):
        raise ValueError(f"Refusing redirected output path: {path}")
    return path


class RecoveryRequired(Exception):
    pass


def install_files(files, stage):
    # Keep originals until every replacement succeeds; preserve backups if
    # rollback itself fails so the user can recover them.
    changes = []
    try:
        for index, (source, target) in enumerate(files):
            target.parent.mkdir(parents=True, exist_ok=True)
            backup = stage / f"backup-{index}"
            had_original = target.exists()
            if had_original:
                os.replace(target, backup)
            changes.append((target, backup, had_original))
            os.replace(source, target)
    except OSError as error:
        failures = []
        for target, backup, had_original in reversed(changes):
            try:
                if had_original:
                    os.replace(backup, target)
                else:
                    target.unlink(missing_ok=True)
            except OSError as rollback_error:
                failures.append(str(rollback_error))
        if failures:
            raise RecoveryRequired("; ".join(failures)) from error
        raise


def sync(output=OUTPUT, gh=run_gh, expected_sha=None):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".native-playtest-sync-", dir=output))
    cleanup = True
    try:
        release = json.loads(gh("release", "view", RELEASE, "--repo", REPO,
                                "--json", "isDraft,isPrerelease,tagName,assets"))
        if release["isDraft"] or release["isPrerelease"] or release["tagName"] != RELEASE:
            raise ValueError("Rolling release is not a published stable release")

        def download(name):
            gh("release", "download", RELEASE, "--repo", REPO, "--pattern", name,
               "--dir", str(stage))
            return stage / name

        receipt = download("manifest.json")
        manifest = json.loads(receipt.read_text(encoding="utf-8-sig"))
        sha, run_id, artifacts = validate_manifest(manifest)
        if expected_sha is not None and sha != expected_sha:
            raise ValueError(f"Published source {sha} does not match {expected_sha}")
        assets = {asset["name"]: asset for asset in release["assets"]}
        for relative in ARTIFACTS:
            asset = assets.get(Path(relative).name, {})
            artifact = artifacts[relative]
            if (asset.get("digest") != f"sha256:{artifact['sha256']}"
                    or asset.get("size") != artifact["size_bytes"]):
                raise ValueError(f"Published asset metadata does not match manifest: {relative}")
        manifest_asset = assets.get("manifest.json", {})
        if (manifest_asset.get("digest") != "sha256:" + hashlib.sha256(receipt.read_bytes()).hexdigest()
                or manifest_asset.get("size") != receipt.stat().st_size):
            raise ValueError("Published manifest metadata does not match downloaded manifest")
        run = json.loads(gh("run", "view", run_id, "--repo", REPO,
                            "--json", "headSha,conclusion,status,workflowName"))
        if (run["headSha"].lower() != sha or run["status"] != "completed"
                or run["conclusion"] != "success" or run["workflowName"] != "Native Playtest"):
            raise ValueError("Manifest does not identify a successful exact-SHA Native Playtest run")

        files = []
        for relative in ARTIFACTS:
            target = destination(output, relative)
            artifact = artifacts[relative]
            if matches_file(target, artifact):
                print(f"Current: {relative}")
                continue
            source = download(Path(relative).name)
            if not matches_file(source, artifact):
                raise ValueError(f"Downloaded package failed verification: {relative}")
            files.append((source, target))
        receipt_target = destination(output, RECEIPT)
        files.append((receipt, receipt_target))
        try:
            install_files(files, stage)
        except RecoveryRequired:
            # A failed rollback can leave the only copy of an original here.
            cleanup = False
            print(f"Installation failed; inspect recovery files in {stage}", file=sys.stderr)
            raise
        print(f"Verified playtest {sha} ({manifest['run_url']})")
        return sha
    finally:
        if cleanup:
            shutil.rmtree(stage)


if __name__ == "__main__":
    try:
        sync()
    except (OSError, ValueError, KeyError, TypeError, RecoveryRequired,
            subprocess.CalledProcessError) as error:
        print(f"Playtest sync failed: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.strip(), file=sys.stderr)
        sys.exit(1)
