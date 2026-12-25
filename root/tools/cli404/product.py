"""Authored product provenance and executable/data compatibility checks."""

import json
import hashlib
import re
import subprocess
import zipfile
from pathlib import Path

from native.tools.product_contract import (portable_ui_requested, sha256, ui_identity, verify_data,
                                           verify_native_ui_binary)
from .android import cli_source_names, git_files, local_file, snapshot_hash
from .context import caller_path


def windows_snapshot(workspace):
    root = workspace.root
    scopes = ("root/native", "root/src/app", "root/portability/micropython",
              "root/presentation/src", "root/presentation/include", "root/presentation/ui",
              "root/presentation/CMakeLists.txt", "root/presentation/extract_formations.mjs",
              "root/tools/build_presentation.py", "root/tools/build_presentation_wasm.py", "root/tools/build_browser_site.py",
              "root/web/play/woodland/catalog.json", "root/web/play/woodland/catalog.mjs",
              "root/web/play/woodland/projection.mjs", "root/web/play/woodland/scene.mjs",
              "root/res/environments/environments.json", "root/res/music/theme.m4a")
    names = set(git_files(workspace.repo, "--cached", "--", *scopes))
    names.update(git_files(workspace.repo, "--others", "--exclude-standard", "--", *scopes))
    names.update(cli_source_names(workspace))
    catalog = json.loads(local_file(root, "web/play/woodland/catalog.json").read_text("utf-8"))
    environments = json.loads(local_file(root, "res/environments/environments.json").read_text("utf-8"))
    ui = json.loads(local_file(root, "native/presentation/ui_assets.json").read_text("utf-8"))
    assets = {"res/" + item["path"] for item in catalog["clips"].values()}
    assets.update("res/environments/" + item["path"] for item in environments["assets"].values())
    assets.update(ui.values())
    names.update("root/" + name for name in assets)
    files = {name.removeprefix("root/"): sha256(local_file(root, name.removeprefix("root/")))
             for name in sorted(names)}
    generated = root / "native/out/generated/micropython_embed"
    for path in sorted(generated.rglob("*")):
        if path.is_file():
            files[path.relative_to(root).as_posix()] = sha256(path)
    return files


def check_cache(path, build_type, portable_ui=False):
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.partition("=")
        if separator and ":" in key:
            values[key.split(":", 1)[0]] = value
    truth = {"ON", "TRUE", "1", "YES"}
    false = {"OFF", "FALSE", "0", "NO"}
    if (values.get("CMAKE_BUILD_TYPE") != build_type or
            values.get("DD_AUTHORED_PRESENTATION", "").upper() not in truth or
            values.get("DD_PRESENTATION_PROOF", "").upper() not in false or
            values.get("DD_RESOURCE_EXPERIMENT", "").upper() not in false or
            values.get("DD_PORTABLE_UI", "OFF").upper() not in (truth if portable_ui else false)):
        raise ValueError("Native CMake cache is not the authored configuration: " + str(path))


def resume_windows_build(workspace, requested):
    path = caller_path(requested)
    builds = workspace.state.resolve() / "builds"
    if (not path.is_relative_to(builds) or len(path.relative_to(builds).parts) != 3 or
            path.parent.name != "windows-authored" or path.name != "build" or
            path.resolve() != path.absolute()):
        raise ValueError("Resume requires a CLI-owned authored Windows build directory")
    cache = local_file(path, "CMakeCache.txt")
    check_cache(cache, "Release", portable_ui_requested())
    home = re.search(r"(?m)^CMAKE_HOME_DIRECTORY:INTERNAL=(.+)$", cache.read_text(encoding="utf-8-sig"))
    if not home or Path(home.group(1).strip()).resolve() != (workspace.root / "native").resolve():
        raise ValueError("Resume CMake source directory does not match this checkout")
    records = workspace.state / "records"
    for record in records.glob("*.json"):
        data = json.loads(record.read_text(encoding="utf-8"))
        value = data.get("paths", {}).get("windows_build")
        if value and (workspace.repo / value).resolve() == path:
            raise ValueError("Refusing to mutate a previously recorded build")
    return path


def android_identity(apk, workspace):
    bindings = workspace.bindings()
    sdk, java = Path(bindings["android_sdk"]), Path(bindings["android_java"])
    tools = sdk / "build-tools/35.0.0"
    def run(argv):
        result = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", check=False)
        if result.returncode:
            raise ValueError("Android identity verification failed: " + result.stderr)
        return result.stdout
    badging = run((str(tools / "aapt2.exe"), "dump", "badging", str(apk)))
    match = re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']*)'", badging, re.M)
    if not match or match.group(1) != "org.dungeondrifters.nativegame.authored" or match.group(2) != "1":
        raise ValueError("Unexpected authored APK package or version")
    signatures = run((str(java / "bin/java.exe"), "-jar", str(tools / "lib/apksigner.jar"),
                      "verify", "--print-certs", str(apk)))
    signer = re.search(r"Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]+)", signatures)
    if not signer or len(signer.group(1)) != 64:
        raise ValueError("APK signing certificate could not be verified")
    return {"application_id": match.group(1), "version_code": match.group(2),
            "version_name": match.group(3), "signer_sha256": signer.group(1).lower(),
            "aapt2_sha256": sha256(tools / "aapt2.exe"),
            "apksigner_sha256": sha256(tools / "lib/apksigner.jar")}


def android_ui_identity(apk, identity):
    marker = identity["identity_sha256"].encode("ascii")
    binaries = {}
    with zipfile.ZipFile(apk) as archive:
        names = set(archive.namelist())
        prefix = "assets/dd-game/ui/"
        if json.loads(archive.read(prefix + "identity.json")) != identity:
            raise ValueError("Android portable UI identity mismatch")
        for name, digest in identity["fonts"].items():
            if hashlib.sha256(archive.read(prefix + "fonts/" + name)).hexdigest() != digest:
                raise ValueError("Android portable UI font mismatch: " + name)
        for abi in ("arm64-v8a", "x86_64"):
            name = "lib/" + abi + "/libmain.so"
            if name not in names:
                raise ValueError("Android portable UI library is missing: " + name)
            binary = archive.read(name)
            if marker not in binary:
                raise ValueError("Android portable UI binary identity mismatch: " + abi)
            binaries[abi] = hashlib.sha256(binary).hexdigest()
    return {"identity_sha256": identity["identity_sha256"], "binary_sha256": binaries}


def verify_product_build(target, locations, workspace, snapshot):
    data = Path(locations["data"])
    portable_ui = portable_ui_requested()
    verify_data(data, "authored", portable_ui)
    if target == "windows":
        build = Path(locations["windows_build"])
        caches = [build / "CMakeCache.txt"]
        binary = build / "DungeonDrifters.exe"
        if binary.read_bytes()[:2] != b"MZ":
            raise ValueError("Windows output is not a PE executable")
        for cache in caches:
            check_cache(cache, "Release", portable_ui)
        platform = {"source_files_sha256": snapshot, "source_snapshot_sha256": snapshot_hash(snapshot)}
    else:
        native = Path(locations["android_project"])
        caches = sorted((native / "out/android-authored-presentation/cxx").rglob("CMakeCache.txt"))
        if len(caches) != 2 or {path.parent.name for path in caches} != {"arm64-v8a", "x86_64"}:
            raise ValueError("Authored Android CMake caches for both ABIs are required")
        for cache in caches:
            check_cache(cache, "Debug", portable_ui)
        binary = Path(locations["android_apk"])
        platform = android_identity(binary, workspace)
    result = {"schema": 1, "presentation": "authored", "resource_experiment": False,
            "identity_sha256": sha256(data / "native-product.json"),
            "manifest_sha256": sha256(data / "game-manifest.json"),
            "binary_sha256": sha256(binary),
            "cache_sha256": {path.relative_to(workspace.repo).as_posix(): sha256(path) for path in caches},
              "platform": platform}
    if portable_ui:
        identity = ui_identity()
        result["portable_ui"] = (verify_native_ui_binary(binary, identity) if target == "windows"
                                 else android_ui_identity(binary, identity))
    return result


def verify_product_record(record, locations, repo):
    product = record.get("product", {})
    data = Path(locations["data"])
    builds = repo / ".404/builds"
    portable_ui = "portable_ui" in product
    verify_data(data, "authored", portable_ui)
    binary = (Path(locations["windows_build"]) / "DungeonDrifters.exe"
              if record["target"] == "windows-authored" else Path(locations["android_apk"]))
    if (product.get("schema") != 1 or product.get("presentation") != "authored" or
            product.get("resource_experiment") is not False or
            product.get("identity_sha256") != sha256(data / "native-product.json") or
            product.get("manifest_sha256") != sha256(data / "game-manifest.json") or
            product.get("binary_sha256") != sha256(binary) or not product.get("cache_sha256")):
        raise ValueError("Authored product provenance does not match its artifacts")
    for name, expected in product["cache_sha256"].items():
        cache = local_file(repo, name)
        if not cache.is_relative_to(builds) or sha256(cache) != expected:
            raise ValueError("Authored CMake cache changed: " + name)
    if portable_ui:
        identity = ui_identity()
        actual = (verify_native_ui_binary(binary, identity) if record["target"] == "windows-authored"
                  else android_ui_identity(binary, identity))
        if actual != product["portable_ui"]:
            raise ValueError("Portable UI product provenance does not match its artifacts")
    platform = product.get("platform", {})
    if "source_files_sha256" in platform and snapshot_hash(platform["source_files_sha256"]) != platform.get(
            "source_snapshot_sha256"):
        raise ValueError("Authored Windows source provenance is inconsistent")
