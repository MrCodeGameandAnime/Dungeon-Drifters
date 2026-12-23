import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.cli404.artifacts import ArtifactStore
from tools.cli404.context import Workspace
from tools.cli404.diagnostics import Check
from tools.cli404.manifest import DEFAULT
from tools.cli404.orchestration import build_targets


SHA = "a" * 40


class FakeInspector:
    def __init__(self, failures=None):
        self.failures = failures or {}
        self.calls = []

    def check(self, key):
        self.calls.append(key)
        return Check(key, "required", "fake version", self.failures.get(key, "pass"), "remedy")


class FakeBuilder:
    def __init__(self, fail=None, omit=None):
        self.fail = fail
        self.omit = omit
        self.calls = []

    def run(self, invocation, bindings):
        self.calls.append(invocation.argv)
        command = " ".join(invocation.argv)
        if self.fail and self.fail in command:
            return 12
        if "package_game.py" in command and self.omit != "data":
            data = Path(bindings["data"])
            data.mkdir(parents=True)
            (data / "game-manifest.json").write_text("{}", encoding="utf-8")
            (data / "asset").write_bytes(b"asset")
        elif "build-windows-game.ps1" in command and self.omit != "exe":
            build = Path(bindings["windows_build"])
            build.mkdir(parents=True)
            (build / "DungeonDrifters.exe").write_bytes(b"executable")
        elif "build_browser_site.py" in command and self.omit != "site":
            site = Path(bindings["web_site"])
            (site / "game").mkdir(parents=True)
            (site / "index.html").write_text("site", encoding="utf-8")
            (site / "game/dd_runtime.zip").write_bytes(b"runtime")
            (site / "extra.css").write_text("style", encoding="utf-8")
        return 0


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), "python", "windows")
        self.store = ArtifactStore(self.workspace)
        self.messages = []

    def build(self, targets, inspector, runner, source=lambda repo: (SHA, "clean")):
        with patch("subprocess.Popen", side_effect=AssertionError("real process")), \
                patch("subprocess.run", side_effect=AssertionError("real process")):
            return build_targets(targets, DEFAULT, self.workspace, inspector, runner,
                                 self.messages.append, store=self.store, source=source)

    def test_web_build_records_full_tree_and_does_not_check_native_tools(self):
        inspector, runner = FakeInspector(), FakeBuilder()
        self.assertEqual(self.build(("web",), inspector, runner), 0)
        self.assertEqual(inspector.calls, ["python"])
        self.assertEqual(len(runner.calls), 1)
        record = self.store.load("web")
        self.assertEqual(record["source_sha"], SHA)
        self.assertEqual(record["working_tree"], "clean")
        self.assertEqual(record["configuration"], "browser site")
        self.assertEqual(record["toolchains"], {"python": "fake version"})
        site = Path(self.store.bindings(record)["web_site"])
        (site / "extra.css").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Artifact missing or changed"):
            self.store.load("web")

    def test_windows_stages_data_before_build_and_records_outputs(self):
        inspector, runner = FakeInspector(), FakeBuilder()
        self.assertEqual(self.build(("windows",), inspector, runner), 0)
        self.assertIn("package_game.py", " ".join(runner.calls[0]))
        self.assertIn("build-windows-game.ps1", " ".join(runner.calls[1]))
        record = self.store.load("windows")
        self.assertEqual(record["configuration"], "Release")
        self.assertEqual(len(record["artifacts"]), 3)

    def test_failures_do_not_skip_independent_targets_or_replace_prior_record(self):
        self.assertEqual(self.build(("windows",), FakeInspector(), FakeBuilder()), 0)
        previous = self.store.load("windows")
        inspector = FakeInspector({"windows-embed": "missing", "android-native": "missing"})
        runner = FakeBuilder()
        self.assertEqual(self.build(("windows", "android", "web"), inspector, runner), 6)
        self.assertEqual(len(runner.calls), 1)
        self.assertIn("build_browser_site.py", " ".join(runner.calls[0]))
        self.assertEqual(self.store.load("windows"), previous)
        self.assertTrue(any("android: " in message for message in self.messages))

    def test_failed_commands_and_missing_outputs_never_publish_records(self):
        self.assertEqual(self.build(("windows",), FakeInspector(),
                                    FakeBuilder(fail="package_game.py")), 5)
        with self.assertRaisesRegex(ValueError, "No successful"):
            self.store.load("windows")
        self.assertEqual(self.build(("web",), FakeInspector(), FakeBuilder(omit="site")), 5)
        with self.assertRaisesRegex(ValueError, "No successful"):
            self.store.load("web")

    def test_source_change_or_unavailable_provenance_blocks_record(self):
        sources = iter(((SHA, "clean"), ("b" * 40, "clean")))
        self.assertEqual(self.build(("web",), FakeInspector(), FakeBuilder(),
                                    source=lambda repo: next(sources)), 5)
        with self.assertRaisesRegex(ValueError, "No successful"):
            self.store.load("web")
        runner = FakeBuilder()
        self.assertEqual(self.build(("web",), FakeInspector(), runner,
                                    source=lambda repo: ("unavailable", "unavailable")), 3)
        self.assertEqual(runner.calls, [])

    def test_record_paths_cannot_escape_cli_state(self):
        with self.assertRaisesRegex(ValueError, "Invalid artifact target"):
            self.store.allocate("../outside")
        self.assertEqual(self.build(("web",), FakeInspector(), FakeBuilder()), 0)
        record = self.store.load("web")
        path = self.workspace.state / "records/web.json"
        import json
        record["paths"]["web_site"] = "../outside"
        path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "outside"):
            self.store.load("web")


if __name__ == "__main__":
    unittest.main()
