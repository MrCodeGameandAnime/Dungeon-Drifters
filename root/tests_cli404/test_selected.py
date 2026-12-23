import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.cli404.context import Workspace
from tools.cli404.diagnostics import Check
from tools.cli404.manifest import DEFAULT, GAMEPLAY_TEST, NATIVE_TEST
from tools.cli404.orchestration import execute_selected


class Inspector:
    def check(self, key):
        return Check(key, "required", "fake", "pass", "")


class Runner:
    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail

    def run(self, invocation, bindings):
        self.calls.append((invocation, dict(bindings)))
        return 9 if invocation == self.fail else 0


class Store:
    def __init__(self, available=True):
        self.available = available
        self.loads = []

    def load(self, target):
        self.loads.append(target)
        if not self.available:
            raise ValueError("No successful CLI build recorded for " + target)
        return {"source_sha": "a" * 40}

    def bindings(self, record):
        return {"windows_build": "/fake/build", "data": "/fake/data", "web_site": "/fake/site"}


class SelectedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), "python", "windows")
        self.messages = []

    def execute(self, command, targets, suites, runner, store, **kwargs):
        with patch("subprocess.Popen", side_effect=AssertionError("real process")), \
                patch("subprocess.run", side_effect=AssertionError("real process")):
            return execute_selected(command, targets, suites, DEFAULT, self.workspace,
                                    Inspector(), runner, self.messages.append, store=store, **kwargs)

    def test_windows_run_uses_only_an_existing_explicit_profile_directory(self):
        runner, store = Runner(), Store()
        profile = self.workspace.repo / "isolated {profile}"
        self.assertEqual(self.execute("run", ("windows",), (), runner, store,
                                      profile_dir=str(profile)), 3)
        self.assertEqual(runner.calls, [])
        profile.mkdir()
        self.assertEqual(self.execute("run", ("windows",), (), runner, store,
                                      profile_dir=str(profile)), 0)
        invocation, bindings = runner.calls[0]
        argv, _, _ = self.workspace.invocation(invocation, bindings)
        self.assertEqual(argv[-2:], ("--profile-dir", str(profile.resolve())))

    def test_shared_gameplay_and_native_tests_run_once(self):
        runner, store = Runner(), Store()
        self.assertEqual(self.execute("test", ("windows", "android", "web"),
                                      ("gameplay", "pipeline"), runner, store), 0)
        calls = [invocation for invocation, _ in runner.calls]
        self.assertEqual(calls.count(GAMEPLAY_TEST), 1)
        self.assertEqual(calls.count(NATIVE_TEST), 1)
        self.assertEqual(len(calls), 5)
        self.assertEqual(store.loads, ["windows"])

    def test_pipeline_is_independent_and_failures_are_not_retried(self):
        runner = Runner(fail=GAMEPLAY_TEST)
        self.assertEqual(self.execute("test", ("android", "web"), ("gameplay", "pipeline"),
                                      runner, Store()), 6)
        calls = [invocation for invocation, _ in runner.calls]
        self.assertEqual(calls.count(GAMEPLAY_TEST), 1)
        self.assertEqual(len(calls), 2)
        self.assertIn("tests_resource_pipeline/run.mjs", calls[1].argv)
        runner = Runner()
        self.assertEqual(self.execute("test", (), ("pipeline",), runner, Store()), 0)
        self.assertEqual(len(runner.calls), 1)
        self.assertNotEqual(runner.calls[0][0], GAMEPLAY_TEST)

    def test_run_requires_verified_existing_build_and_never_rebuilds(self):
        runner, store = Runner(), Store(available=False)
        self.assertEqual(self.execute("run", ("web",), (), runner, store), 4)
        self.assertEqual(runner.calls, [])
        store.available = True
        self.assertEqual(self.execute("run", ("web",), (), runner, store), 0)
        invocation, bindings = runner.calls[0]
        self.assertIn("http.server", invocation.argv)
        self.assertEqual(bindings["web_site"], "/fake/site")
        self.assertEqual(len(runner.calls), 1)

    def test_test_failure_is_reported_without_skipping_other_suites(self):
        runner = Runner(fail=NATIVE_TEST)
        self.assertEqual(self.execute("test", ("android",), ("pipeline",), runner, Store()), 6)
        self.assertTrue(any("android: command failed" in message for message in self.messages))


if __name__ == "__main__":
    unittest.main()
