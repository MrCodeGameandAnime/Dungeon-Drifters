import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.cli404.context import Workspace
from tools.cli404.diagnostics import Check
from tools.cli404.execution import Runner, invocation_environment
from tools.cli404.logs import LogSession, redact, redact_argv
from tools.cli404.manifest import (
    BOOTSTRAP_ART, BOOTSTRAP_MICRO, BOOTSTRAP_SDL, DEFAULT, GENERATE_WINDOWS_EMBED, Invocation,
    VENV_CREATE, VENV_DEPS,
)
from tools.cli404.setup import setup_targets


class FakeInspector:
    def __init__(self, statuses=None):
        self.statuses = dict(statuses or {})

    def check(self, key):
        status = self.statuses.get(key, "pass")
        return Check(key, "required", status, status, "manual remediation")

    def clear(self):
        pass


class FakeRunner:
    def __init__(self, workspace, inspector, fail=None):
        self.workspace = workspace
        self.inspector = inspector
        self.fail = fail
        self.calls = []

    def run(self, invocation, bindings=None):
        self.calls.append(invocation)
        if invocation == self.fail:
            return 1
        if invocation == VENV_CREATE:
            self.workspace.venv_python.parent.mkdir(parents=True)
            self.workspace.venv_python.touch()
        elif invocation == VENV_DEPS:
            self.inspector.statuses["pytest"] = "pass"
        elif invocation == BOOTSTRAP_ART:
            self.inspector.statuses["native-vendor"] = "pass"
            self.inspector.statuses["native-make"] = "pass"
        elif invocation == GENERATE_WINDOWS_EMBED:
            self.inspector.statuses["windows-embed"] = "pass"
        return 0


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), "python", "windows")
        self.messages = []

    def setup(self, targets, inspector, runner):
        return setup_targets(targets, DEFAULT, self.workspace, inspector, runner,
                             self.messages.append)

    def test_local_setup_is_deduplicated_and_idempotent(self):
        inspector = FakeInspector({"pytest": "missing", "native-vendor": "missing",
                                   "native-make": "missing", "windows-embed": "missing"})
        runner = FakeRunner(self.workspace, inspector)
        self.assertEqual(self.setup(("windows", "android", "web"), inspector, runner), 0)
        self.assertEqual(runner.calls, [VENV_CREATE, VENV_DEPS, BOOTSTRAP_MICRO,
                                        BOOTSTRAP_SDL, BOOTSTRAP_ART, GENERATE_WINDOWS_EMBED])
        runner.calls.clear()
        self.assertEqual(self.setup(("windows", "android", "web"), inspector, runner), 0)
        self.assertEqual(runner.calls, [])

    def test_manual_or_mismatched_inputs_are_not_overwritten(self):
        inspector = FakeInspector({"windows-native": "missing"})
        runner = FakeRunner(self.workspace, inspector)
        self.assertEqual(self.setup(("windows",), inspector, runner), 3)
        self.assertEqual(runner.calls, [])
        inspector = FakeInspector({"native-vendor": "mismatched"})
        runner = FakeRunner(self.workspace, inspector)
        self.assertEqual(self.setup(("windows",), inspector, runner), 3)
        self.assertNotIn(BOOTSTRAP_MICRO, runner.calls)

    def test_partial_and_failed_setup(self):
        inspector = FakeInspector()
        runner = FakeRunner(self.workspace, inspector, fail=VENV_CREATE)
        self.assertEqual(self.setup(("web",), inspector, runner), 5)
        runner = FakeRunner(self.workspace, inspector)
        self.assertEqual(self.setup(("macos", "web"), inspector, runner), 6)
        self.assertTrue(any("macos: setup unavailable" in message for message in self.messages))

    def test_existing_incomplete_venv_is_not_replaced(self):
        self.workspace.venv.mkdir(parents=True)
        inspector = FakeInspector()
        runner = FakeRunner(self.workspace, inspector)
        self.assertEqual(self.setup(("web",), inspector, runner), 3)
        self.assertEqual(runner.calls, [])

    def test_embed_failure_is_not_reported_as_ready(self):
        inspector = FakeInspector({"windows-embed": "missing"})
        runner = FakeRunner(self.workspace, inspector, fail=GENERATE_WINDOWS_EMBED)
        self.assertEqual(self.setup(("windows",), inspector, runner), 5)
        self.assertIn(GENERATE_WINDOWS_EMBED, runner.calls)

    def test_windows_powershell_uses_builtin_modules_first(self):
        env = {"SystemRoot": r"C:\Windows", "PSModulePath": r"C:\PS7\Modules"}
        normalized = invocation_environment((r"C:\Windows\powershell.exe",), {},
                                            environ=env, windows=True)
        self.assertEqual(normalized["PSModulePath"],
                         r"C:\Windows\System32\WindowsPowerShell\v1.0\Modules;C:\PS7\Modules")
        self.assertEqual(env["PSModulePath"], r"C:\PS7\Modules")
        self.assertEqual(invocation_environment(("pwsh.exe",), {}, environ=env, windows=True), env)


class LogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), "python", "unix")

    def test_exclusive_log_redaction_and_metadata(self):
        from tools.cli404.parser import LogRequest
        path = self.workspace.repo / "run.log"
        messages = []
        log = LogSession.open(LogRequest(str(path)), "build", self.workspace, messages.append,
                              source=lambda repo: ("abc123", "clean"))
        log.write("stdout", "token=supersecret https://user:pass@example.test/")
        log.finish(0)
        content = path.read_text(encoding="utf-8")
        self.assertIn("abc123", content)
        self.assertIn("working tree: clean", content)
        self.assertNotIn("supersecret", content)
        self.assertNotIn("user:pass", content)
        self.assertIn("[REDACTED]", content)
        self.assertEqual(Path(messages[0].removeprefix("Log: ")), path.resolve())
        with self.assertRaises(FileExistsError):
            LogSession.open(LogRequest(str(path)), "build", self.workspace, messages.append,
                            source=lambda repo: ("", ""))
        self.assertEqual(path.read_text(encoding="utf-8"), content)

    def test_automatic_path_and_argument_redaction(self):
        from tools.cli404.parser import LogRequest
        log = LogSession.open(LogRequest(), "test", self.workspace, lambda message: None,
                              source=lambda repo: ("sha", "clean"))
        self.assertEqual(log.path.parent, self.workspace.state / "logs")
        log.finish(0)
        self.assertEqual(redact_argv(("tool", "--password", "abc", "--token=xyz")),
                         ["tool", "--password", "[REDACTED]", "--token=[REDACTED]"])
        self.assertNotIn("secret", redact("Authorization: Bearer secret"))

    def test_runner_streams_without_exposing_secrets_in_log(self):
        from tools.cli404.parser import LogRequest
        log = LogSession.open(LogRequest(str(self.workspace.repo / "run.log")), "build",
                              self.workspace, lambda message: None, source=lambda repo: ("sha", "clean"))
        messages = []
        process = type("Process", (), {
            "stdout": io.StringIO("token=private\n"),
            "stderr": io.StringIO("password=hidden\n"),
            "wait": lambda self: 7,
        })()
        with patch("subprocess.Popen", return_value=process) as popen, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = Runner(self.workspace, messages.append, log).run(
                Invocation(("tool", "--token", "private"), "root"))
        log.finish(code)
        self.assertEqual(code, 7)
        self.assertEqual(popen.call_count, 1)
        content = log.path.read_text(encoding="utf-8")
        self.assertNotIn("private", content)
        self.assertNotIn("hidden", content)
        self.assertIn("command exit: 7", content)
        self.assertNotIn("private", messages[0])

    def test_runner_drains_unicode_output_with_a_legacy_console(self):
        from tools.cli404.parser import LogRequest
        log = LogSession.open(LogRequest(str(self.workspace.repo / "unicode.log")), "test",
                              self.workspace, lambda message: None, source=lambda repo: ("sha", "clean"))
        console_bytes = io.BytesIO()
        console = io.TextIOWrapper(console_bytes, encoding="cp1252", errors="strict")
        process = type("Process", (), {
            "stdout": io.StringIO("\u2714 passed\n"),
            "stderr": io.StringIO(""),
            "wait": lambda self: 0,
        })()
        with patch("subprocess.Popen", return_value=process), \
                contextlib.redirect_stdout(console), contextlib.redirect_stderr(io.StringIO()):
            code = Runner(self.workspace, lambda message: None, log).run(Invocation(("tool",), "root"))
        log.finish(code)
        console.flush()
        self.assertEqual(code, 0)
        self.assertIn(b"\\u2714 passed", console_bytes.getvalue())
        self.assertIn("\u2714 passed", log.path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
