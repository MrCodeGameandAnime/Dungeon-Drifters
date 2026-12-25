import json
import hashlib
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from tools.cli404.android import (
    CLI_SOURCE_SCOPE, PRESENTATION_INPUTS, collect_android, configuration_hash, copy_file, local_file, prepare_android,
    snapshot_hash, verify_android,
)
from tools.cli404.artifacts import ArtifactStore
from tools.cli404.context import Workspace
from tools.cli404.diagnostics import Check, file_hash
from tools.cli404.execution import invocation_environment
from tools.cli404.manifest import (
    ANDROID_BOOTSTRAP_ART, ANDROID_BOOTSTRAP_MICRO, ANDROID_BOOTSTRAP_SDL,
    ANDROID_BUILD, DEFAULT, MICROPYTHON_REVISION,
)
from tools.cli404.orchestration import build_targets
from tools.cli404.setup import _android_inputs


class AndroidTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), "python", "windows")
        self.store = ArtifactStore(self.workspace)
        self.locations = self.store.allocate("android")
        android = next(item for item in DEFAULT.platforms if item.id == "android")
        self.operation = next(item for item in android.operations if item.command == "build")

    def write(self, root, name, data=b"source"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def apk(self, complete=True):
        path = Path(self.locations["android_project"]) / (
            "platform/android-game/app/build/outputs/apk/debug/app-debug.apk")
        path.parent.mkdir(parents=True, exist_ok=True)
        data = Path(self.locations["data"])
        data.mkdir(exist_ok=True)
        (data / "asset").write_bytes(b"asset")
        manifest = json.dumps({"asset": hashlib.sha256(b"asset").hexdigest()}).encode()
        (data / "game-manifest.json").write_bytes(manifest)
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("AndroidManifest.xml", b"manifest")
            archive.writestr("lib/arm64-v8a/libmain.so", b"arm")
            archive.writestr("assets/dd-game/game-manifest.json", manifest)
            archive.writestr("assets/dd-game/asset", b"asset")
            if complete:
                archive.writestr("lib/x86_64/libmain.so", b"x64")
        return path

    def test_collect_checks_both_abis_and_never_overwrites(self):
        self.apk(False)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            collect_android(self.locations)
        self.assertFalse(Path(self.locations["android_apk"]).exists())
        self.apk()
        collect_android(self.locations)
        output = Path(self.locations["android_apk"])
        original = output.read_bytes()
        with self.assertRaises(FileExistsError):
            collect_android(self.locations)
        self.assertEqual(output.read_bytes(), original)

    def test_collect_rejects_changed_game_data(self):
        self.apk()
        (Path(self.locations["data"]) / "asset").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "missing or changed"):
            collect_android(self.locations)
        self.assertFalse(Path(self.locations["android_apk"]).exists())

    def test_paths_cannot_escape_or_overwrite(self):
        source = self.write(self.workspace.root, "input")
        destination = self.workspace.state / "copy"
        copy_file(source, destination)
        with self.assertRaises(FileExistsError):
            copy_file(source, destination)
        with self.assertRaisesRegex(ValueError, "Invalid"):
            local_file(self.workspace.root, "../input")
        with self.assertRaisesRegex(ValueError, "inside"):
            prepare_android(self.workspace, {"android_project": str(self.workspace.repo / "native")},
                            self.operation)
        self.assertEqual(source.read_bytes(), b"source")

    def test_snapshot_pins_and_rechecks_sources_and_tools(self):
        root = self.workspace.root
        names = ["native/cmake/build-android-game.ps1", "native/tools/package_game.py",
                 "web/play/woodland/catalog.json", "res/environments/environments.json",
                 "res/music/theme.m4a", "tools/build_browser_site.py", "res/art.png",
                 "res/environments/env.png", "src/app/game.py", "portability/micropython/p.py",
                 "native/platform/android-game/build.gradle",
                 "native/platform/android-game/settings.gradle",
                 "native/platform/android-game/app/build.gradle",
                 "native/presentation/ui_assets.json", "res/ui/logo.png", *PRESENTATION_INPUTS,
                 "tools/cli404/manifest.py", "tools/cli404/orchestration.py"]
        for name in names:
            self.write(root, name)
        self.write(root, names[2], b'{"clips":{"a":{"path":"art.png"}}}')
        self.write(root, names[3], b'{"assets":{"a":{"path":"env.png"}}}')
        self.write(root, names[13], b'{"logo":"res/ui/logo.png"}')
        self.write(root, names[14], b"logo")
        native = root / "native"
        pinned = []
        for name in ("out/tools/msys-make/usr/bin/make.exe", "out/vendor/SDL3.tar.gz"):
            path = self.write(native, name, name.encode())
            pinned.append(("native/" + name, file_hash(path)))
        micro = native / "out/vendor/micropython"
        self.write(micro, "py/core.c")
        self.write(micro, ".git/HEAD", MICROPYTHON_REVISION.encode())
        (micro / ".git/refs").mkdir()
        tracked = tuple("root/" + name for name in names)
        extra_cli = []

        def files(repo, *args):
            if repo == micro:
                return ("100644 " + "a" * 40 + " 0\tpy/core.c",
                        "160000 " + "b" * 40 + " 0\tlib/optional")
            if CLI_SOURCE_SCOPE in args:
                return (tuple(extra_cli) if "--others" in args else
                        tuple(name for name in tracked if name.startswith(CLI_SOURCE_SCOPE + "/")))
            return ("root/native/tests_game/unrelated.py",) if "--others" in args else tracked

        with patch("tools.cli404.android.git_files", side_effect=files), \
                patch("tools.cli404.android.NATIVE_FILES", tuple(pinned)), \
                patch("tools.cli404.android.tool_hashes", return_value={"java": "a"}):
            inputs = prepare_android(self.workspace, self.locations, self.operation)
            verify_android(self.workspace, inputs, self.operation)
            self.assertEqual(len(inputs["configuration_sha256"]), 64)
            with self.assertRaisesRegex(ValueError, "configuration changed"):
                verify_android(self.workspace, inputs, replace(self.operation, configuration="release"))
            self.assertEqual(inputs["micropython_revision"], MICROPYTHON_REVISION)
            self.assertEqual(inputs["toolchain_files_sha256"], {"java": "a"})
            self.assertTrue((Path(self.locations["android_project"]) / "tools/package_game.py").is_file())
            self.assertTrue((Path(self.locations["android_project"]).parent /
                             "tools/cli404/manifest.py").is_file())
            self.assertIn("tools/cli404/orchestration.py", inputs["source_files_sha256"])
            self.assertEqual((Path(self.locations["android_project"]).parent / "res/ui/logo.png").read_bytes(),
                             b"logo")
            self.assertTrue((Path(self.locations["android_project"]) /
                             "out/vendor/micropython/lib/optional").is_dir())
            self.assertTrue((Path(self.locations["android_project"]) /
                             "out/vendor/micropython/.git/refs").is_dir())
            self.assertFalse((native / "out/generated").exists())
            self.write(root, "src/app/game.py", b"changed")
            with self.assertRaisesRegex(ValueError, "source changed"):
                verify_android(self.workspace, inputs, self.operation)
            self.write(root, "src/app/game.py")
            self.write(root, "tools/cli404/manifest.py", b"changed")
            with self.assertRaisesRegex(ValueError, "source changed.*manifest"):
                verify_android(self.workspace, inputs, self.operation)
            self.write(root, "tools/cli404/manifest.py")
            extra_cli.append("root/tools/cli404/new.py")
            with self.assertRaisesRegex(ValueError, "CLI source list changed"):
                verify_android(self.workspace, inputs, self.operation)
            extra_cli.clear()
            with patch("tools.cli404.android.tool_hashes", return_value={"java": "b"}), \
                    self.assertRaisesRegex(ValueError, "toolchain changed"):
                verify_android(self.workspace, inputs, self.operation)

    def test_untracked_source_and_bad_pin_fail_closed(self):
        with patch("tools.cli404.android.git_files", side_effect=((), ("root/native/new.c",))):
            with self.assertRaisesRegex(ValueError, "Untracked"):
                prepare_android(self.workspace, self.locations, self.operation)
        locations = self.store.allocate("android")
        root = self.workspace.root
        names = ("web/play/woodland/catalog.json", "res/environments/environments.json",
                 "res/music/theme.m4a", "tools/build_browser_site.py", "native/out/vendor/input",
                 "native/presentation/ui_assets.json", *PRESENTATION_INPUTS)
        for name in names:
            self.write(root, name)
        self.write(root, names[0], b'{"clips":{}}')
        self.write(root, names[1], b'{"assets":{}}')
        self.write(root, names[5], b'{}')
        tracked = tuple("root/" + name for name in names)
        with patch("tools.cli404.android.git_files",
                   side_effect=lambda repo, *args: () if "--others" in args else tracked), \
                patch("tools.cli404.android.NATIVE_FILES",
                      (("native/make", "0"), ("native/out/vendor/input", "0"))):
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                prepare_android(self.workspace, locations, self.operation)

    def test_build_uses_private_process_state_and_debug_only(self):
        argv, _, env = self.workspace.invocation(ANDROID_BUILD, self.locations)
        self.assertNotIn("-Release", argv)
        self.assertIn(self.locations["android_gradle_home"], argv)
        self.assertEqual(env["ANDROID_USER_HOME"], self.locations["android_user_home"])
        self.assertEqual(env["TEMP"], self.locations["android_temp"])
        self.assertIn("user.home", env["JAVA_TOOL_OPTIONS"])
        inherited = {"GIT_INDEX_FILE": "shared", "JAVA_TOOL_OPTIONS": "unsafe",
                     "ORG_GRADLE_PROJECT_signing": "unsafe", "PATH": "tools"}
        isolated = invocation_environment(argv, env, environ=inherited, clean=ANDROID_BUILD.clean_env)
        self.assertNotIn("GIT_INDEX_FILE", isolated)
        self.assertNotIn("ORG_GRADLE_PROJECT_signing", isolated)
        self.assertNotEqual(isolated["JAVA_TOOL_OPTIONS"], "unsafe")
        self.assertEqual(isolated["PATH"], "tools")

    def test_mismatched_setup_inputs_are_not_overwritten(self):
        class Inspector:
            def check(self, key):
                return type("Check", (), {"status": "mismatched", "detected": key})()

        class Runner:
            def run(self, invocation):
                raise AssertionError("unexpected bootstrap")

        self.assertEqual(_android_inputs(self.workspace, Inspector(), Runner(), lambda _: None), 3)
        self.assertFalse(self.workspace.android_cache.exists())

    def test_setup_uses_private_cache_and_preserves_existing_files(self):
        names = ("bootstrap-windows.ps1", "bootstrap-sdl3.ps1", "bootstrap-presentation.ps1")
        for name in names:
            self.write(self.workspace.root, "native/cmake/" + name)
        inspector = Mock()
        inspector.check.return_value = Check("input", "required", "missing", "missing", "")
        runner = Mock()
        runner.run.return_value = 0
        self.assertEqual(_android_inputs(self.workspace, inspector, runner, lambda _: None), 3)
        self.assertEqual([call.args[0] for call in runner.run.call_args_list],
                         [ANDROID_BOOTSTRAP_MICRO, ANDROID_BOOTSTRAP_SDL, ANDROID_BOOTSTRAP_ART])
        for name in names:
            self.assertEqual((self.workspace.android_cache / "cmake" / name).read_bytes(), b"source")
        runner.reset_mock()
        (self.workspace.android_cache / "cmake" / names[0]).write_bytes(b"other")
        self.assertEqual(_android_inputs(self.workspace, inspector, runner, lambda _: None), 3)
        runner.run.assert_not_called()
        self.assertEqual((self.workspace.android_cache / "cmake" / names[0]).read_bytes(), b"other")

    def test_failed_verification_never_collects_or_publishes(self):
        inspector = Mock()
        inspector.check.side_effect = lambda key: Check(key, "required", "ok", "pass", "")
        runner = Mock()
        runner.run.return_value = 0
        with patch("tools.cli404.orchestration.prepare_android", return_value={}), \
                patch("tools.cli404.orchestration.verify_android", side_effect=ValueError("changed")), \
                patch("tools.cli404.orchestration.collect_android") as collect:
            code = build_targets(("android",), DEFAULT, self.workspace, inspector, runner,
                                 lambda _: None, store=self.store, source=lambda _: ("a" * 40, "clean"))
        self.assertEqual(code, 5)
        collect.assert_not_called()
        with self.assertRaisesRegex(ValueError, "No successful"):
            self.store.load("android")

    def test_record_keeps_immutable_provenance_and_rejects_unknown_output(self):
        files = {"native/source.c": "a" * 64}
        config = {"name": "debug"}
        inputs = {"source_files_sha256": files, "source_snapshot_sha256": snapshot_hash(files),
                  "configuration": config, "configuration_sha256": configuration_hash(config)}
        apk = Path(self.locations["android_apk"])
        apk.write_bytes(b"apk")
        data = Path(self.locations["data"])
        data.mkdir()
        (data / "game-manifest.json").write_text("{}", encoding="utf-8")
        record = self.workspace.state / "records/android.json"
        record.parent.mkdir()
        record.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            self.store.record("android", self.locations, self.operation, ("a" * 40, "clean"), (),
                              inputs=inputs)
        self.assertEqual(record.read_text(encoding="utf-8"), "{}")
        record.unlink()
        self.store.record("android", self.locations, self.operation, ("a" * 40, "clean"), (),
                          inputs=inputs)
        self.assertEqual(self.store.load("android")["inputs"], inputs)
        archive = apk.parent / "provenance.json"
        archive.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.store.load("android")


if __name__ == "__main__":
    unittest.main()
