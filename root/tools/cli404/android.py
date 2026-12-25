"""Isolate the existing Android build without writing to the shared native tree."""

import hashlib
import json
import os
import shutil
import subprocess
import zipfile
from dataclasses import asdict
from pathlib import Path

from .artifacts import artifact_hash
from .diagnostics import file_hash
from .manifest import MICROPYTHON_REVISION, NATIVE_FILES

PRESENTATION_INPUTS = (
    "tools/build_presentation.py", "presentation/extract_formations.mjs",
    "presentation/CMakeLists.txt", "web/play/woodland/catalog.mjs",
    "web/play/woodland/projection.mjs", "web/play/woodland/scene.mjs",
)
CLI_SOURCE_SCOPE = "root/tools/cli404"


def cli_source_names(workspace):
    # The orchestrator is a build input too, including untracked local modules.
    return set(git_files(workspace.repo, "--cached", "--", CLI_SOURCE_SCOPE)) | set(
        git_files(workspace.repo, "--others", "--exclude-standard", "--", CLI_SOURCE_SCOPE))


def authored_operation(operation):
    return operation.configuration.startswith("authored ")


def source_names(workspace, authored):
    scopes = ("root/native", "root/src/app", "root/portability/micropython")
    tracked = set(git_files(workspace.repo, "--cached", "--", *scopes))
    untracked = set(git_files(workspace.repo, "--others", "--exclude-standard", "--", *scopes))
    untracked = {name for name in untracked if not host_test(name)}
    if untracked and not authored:
        raise ValueError("Untracked Android source: " + sorted(untracked)[0])
    return tracked | untracked


def git_files(repo, *args):
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    result = subprocess.run(
        ("git", "--no-optional-locks", "-C", str(repo), "ls-files", "-z", *args),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, env=env,
    )
    if result.returncode:
        raise ValueError("Cannot enumerate Android source: " + os.fsdecode(result.stderr))
    return tuple(os.fsdecode(name) for name in result.stdout.split(b"\0") if name)


def local_file(base, name):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError("Invalid Android input path: " + str(name))
    path = base / relative
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("Missing or linked Android input: " + str(path))
    return path


def copy_file(source, destination):
    if source.resolve() != source.absolute() or not source.is_file():
        raise ValueError("Missing or linked Android input: " + str(source))
    if destination.resolve() != destination.absolute():
        raise ValueError("Linked Android output: " + str(destination))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as src, destination.open("xb") as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)


def copy_tree(source, destination):
    if source.resolve() != source.absolute() or not source.is_dir():
        raise ValueError("Missing or linked Android input directory: " + str(source))
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.rglob("*")):
        if path.resolve() != path.absolute() or path.is_symlink():
            raise ValueError("Linked Android input: " + str(path))
        if path.is_file():
            copy_file(path, destination / path.relative_to(source))
        elif path.is_dir():
            (destination / path.relative_to(source)).mkdir(parents=True, exist_ok=True)


def host_test(name):
    return name.startswith("root/native/tests_game/")


def tool_hashes(workspace):
    bindings = workspace.bindings()
    sdk, java, gradle = (Path(bindings["android_" + key]) for key in ("sdk", "java", "gradle"))
    ndk = sdk / "ndk/27.0.12077973"
    clang = ndk / "toolchains/llvm/prebuilt/windows-x86_64/bin"
    files = {
        "python": Path(workspace.python),
        "bootstrap_python": Path(workspace.bootstrap_python),
        "sdk_platform": sdk / "platforms/android-35/android.jar",
        "aapt2": sdk / "build-tools/35.0.0/aapt2.exe",
        "ndk_revision": ndk / "source.properties",
        "clang": clang / "clang.exe",
        "clang_cpp": clang / "clang++.exe",
        "cmake": sdk / "cmake/3.22.1/bin/cmake.exe",
        "ninja": sdk / "cmake/3.22.1/bin/ninja.exe",
        "java": java / "bin/java.exe",
        "gradle": gradle / "bin/gradle.bat",
        "gradle_launcher": gradle / "lib/gradle-launcher-8.11.1.jar",
    }
    for name in ("git", "ffmpeg", "tar"):
        executable = shutil.which(name)
        if not executable:
            raise ValueError("Missing Android tool: " + name)
        files[name] = Path(executable)
    files["powershell"] = Path(bindings["powershell"])
    return {name: file_hash(path) for name, path in files.items()}


def configuration(operation, source_files):
    build_files = ("native/cmake/build-android-game.ps1",
                   "native/platform/android-game/build.gradle",
                   "native/platform/android-game/settings.gradle",
                   "native/platform/android-game/app/build.gradle")
    return {
        "name": operation.configuration,
        "invocations": [asdict(item) for item in (*operation.preparation, operation.invocation)],
        "build_files_sha256": {name: source_files[name] for name in build_files},
    }


def configuration_hash(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def snapshot_hash(files):
    digest = hashlib.sha256()
    for name, value in sorted(files.items()):
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(value))
    return digest.hexdigest()


def verify_record(inputs):
    if (configuration_hash(inputs["configuration"]) != inputs["configuration_sha256"] or
            snapshot_hash(inputs["source_files_sha256"]) != inputs["source_snapshot_sha256"]):
        raise ValueError("Android provenance record is inconsistent")


def prepare_android(workspace, locations, operation):
    project = Path(locations["android_project"]).parent
    if (project.resolve() != project.absolute() or
            not project.is_relative_to(workspace.state / "builds")):
        raise ValueError("Android project must be inside a new CLI build")
    project.mkdir(parents=True, exist_ok=False)
    root = workspace.root
    tracked = source_names(workspace, authored_operation(operation))
    tracked.update(cli_source_names(workspace))
    tracked.update(git_files(workspace.repo, "--cached", "--", "root/web/play/woodland/catalog.json",
                             "root/res", "root/tools/build_browser_site.py", "root/presentation",
                             *("root/" + name for name in PRESENTATION_INPUTS)))

    source_files = {}

    def stage(name):
        name = Path(name)
        source = local_file(root, name)
        repo_name = "root/" + Path(name).as_posix()
        if repo_name not in tracked:
            raise ValueError("Android source is not tracked: " + repo_name)
        copy_file(source, project / name)
        source_files[name.as_posix()] = file_hash(project / name)

    for name in sorted(tracked):
        if host_test(name):
            continue
        relative = Path(name).relative_to("root")
        if (relative.parts[0] == "native" or
                relative.as_posix().startswith(("presentation/src/", "presentation/include/", "tools/cli404/")) or
                (relative.parts[0] in ("src", "portability") and relative.suffix == ".py")):
            stage(relative)
    for name in ("web/play/woodland/catalog.json", "res/environments/environments.json",
                 "res/music/theme.m4a", "tools/build_browser_site.py", *PRESENTATION_INPUTS):
        if name in source_files:
            continue
        stage(Path(name))
    catalog = json.loads(local_file(root, "web/play/woodland/catalog.json").read_text("utf-8"))
    environments = json.loads(local_file(root, "res/environments/environments.json").read_text("utf-8"))
    assets = {Path("res") / item["path"] for item in catalog["clips"].values()}
    assets.update(Path("res/environments") / item["path"] for item in environments["assets"].values())
    ui_assets = json.loads(local_file(root, "native/presentation/ui_assets.json").read_text("utf-8"))
    assets.update(Path(path) for path in ui_assets.values())
    for name in sorted(assets):
        stage(name)
    source_hash = artifact_hash(project)
    if source_hash != snapshot_hash(source_files):
        raise ValueError("Android source snapshot is inconsistent")
    native = Path(locations["android_project"])
    inputs = workspace.android_inputs
    for name, expected in NATIVE_FILES[1:]:
        source = local_file(inputs, Path(name).relative_to("native"))
        if file_hash(source) != expected:
            raise ValueError("Android input hash mismatch: " + name)
        copy_file(source, native / Path(name).relative_to("native"))
    make_dir = inputs / "out/tools/msys-make/usr/bin"
    copy_tree(make_dir, native / "out/tools/msys-make/usr/bin")
    make_name, expected = NATIVE_FILES[0]
    if file_hash(local_file(native, Path(make_name).relative_to("native"))) != expected:
        raise ValueError("Android Make hash mismatch")
    micro = inputs / "out/vendor/micropython"
    if not (micro / ".git").is_dir() or (micro / ".git/objects/info/alternates").exists():
        raise ValueError("MicroPython must have a self-contained Git directory")
    for entry in git_files(micro, "--stage", "--cached"):
        metadata, separator, name = entry.partition("\t")
        fields = metadata.split()
        if not separator or len(fields) != 3 or fields[2] != "0":
            raise ValueError("Invalid MicroPython index entry: " + entry)
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Invalid MicroPython path: " + name)
        destination = native / "out/vendor/micropython" / relative
        if fields[0] == "160000":
            # The embed target does not use MicroPython's optional port submodules.
            destination.mkdir(parents=True, exist_ok=True)
        elif fields[0] in ("100644", "100755"):
            copy_file(local_file(micro, name), destination)
        else:
            raise ValueError("Unsupported MicroPython index mode: " + fields[0])
    if any((micro / ".git").rglob("*.lock")):
        raise ValueError("MicroPython Git metadata is being modified")
    copy_tree(micro / ".git", native / "out/vendor/micropython/.git")
    for key in ("android_gradle_home", "android_user_home", "android_temp"):
        Path(locations[key]).mkdir(exist_ok=False)
    config = configuration(operation, source_files)
    return {
        "source_snapshot_sha256": source_hash,
        "source_files_sha256": source_files,
        "configuration": config,
        "configuration_sha256": configuration_hash(config),
        "toolchain_files_sha256": tool_hashes(workspace),
        "micropython_revision": MICROPYTHON_REVISION,
        "pinned_files_sha256": dict(NATIVE_FILES),
    }


def verify_android(workspace, inputs, operation):
    verify_record(inputs)
    if configuration_hash(configuration(operation, inputs["source_files_sha256"])) != inputs["configuration_sha256"]:
        raise ValueError("Android configuration changed during build")
    for name, expected in inputs["source_files_sha256"].items():
        if file_hash(local_file(workspace.root, name)) != expected:
            raise ValueError("Android source changed during build: " + name)
    tracked = source_names(workspace, authored_operation(operation))
    expected = {"root/" + name for name in inputs["source_files_sha256"]
                if name.startswith("native/") or
                (name.startswith(("src/app/", "portability/micropython/")) and name.endswith(".py"))}
    actual = {name for name in tracked if not host_test(name) and
              (name.startswith("root/native/") or
               (name.startswith(("root/src/app/", "root/portability/micropython/")) and name.endswith(".py")))}
    if actual != expected:
        raise ValueError("Tracked Android source list changed during build")
    expected_cli = {"root/" + name for name in inputs["source_files_sha256"] if name.startswith("tools/cli404/")}
    if cli_source_names(workspace) != expected_cli:
        raise ValueError("CLI source list changed during Android build")
    if tool_hashes(workspace) != inputs["toolchain_files_sha256"]:
        raise ValueError("Android toolchain changed during build")


def verify_android_apk(apk, data):
    manifest = local_file(data, "game-manifest.json")
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, dict) or not entries:
        raise ValueError("Android game-data manifest is empty or invalid")
    prefix = "assets/dd-game/"
    required = {"AndroidManifest.xml", "lib/arm64-v8a/libmain.so", "lib/x86_64/libmain.so",
                prefix + "game-manifest.json"}
    try:
        with zipfile.ZipFile(apk) as archive:
            names = archive.namelist()
            members = set(names)
            if (len(names) != len(members) or not required <= members or
                    archive.testzip() is not None):
                raise ValueError("Android APK is incomplete or corrupt")
            if archive.read(prefix + "game-manifest.json") != manifest.read_bytes():
                raise ValueError("Android APK game-data manifest differs")
            for name, expected in entries.items():
                source = local_file(data, name)
                if file_hash(source) != expected or prefix + name not in members:
                    raise ValueError("Android game data is missing or changed: " + name)
                digest = hashlib.sha256()
                with archive.open(prefix + name) as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(block)
                if digest.hexdigest() != expected:
                    raise ValueError("Android APK game data differs: " + name)
    except zipfile.BadZipFile as error:
        raise ValueError("Android APK is not a valid ZIP") from error


def collect_android(locations, *, authored=False):
    native = Path(locations["android_project"])
    folder = ("out/android-authored-presentation/app/outputs/apk/debug/app-debug.apk" if authored else
              "platform/android-game/app/build/outputs/apk/debug/app-debug.apk")
    apk = local_file(native, folder)
    verify_android_apk(apk, Path(locations["data"]))
    copy_file(apk, Path(locations["android_apk"]))
