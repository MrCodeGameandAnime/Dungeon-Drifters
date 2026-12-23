import io
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from tools.cli404.cli import main
from tools.cli404.manifest import DEFAULT, Command, Group, Invocation, Operation, Platform
from tools.cli404.parser import parse_args
from tools.cli404.planning import render_plan


def invoke(args, manifest=DEFAULT):
    stdout, stderr = io.StringIO(), io.StringIO()
    status = main(args, manifest=manifest, stdout=stdout, stderr=stderr)
    return status, stdout.getvalue(), stderr.getvalue()


class CliTests(unittest.TestCase):
    def test_help_and_overviews_are_side_effect_free(self):
        calls = [(), ("--help",), ("targets",)]
        for command in DEFAULT.commands:
            calls.extend(((command.id,), (command.id, "--help")))
        with patch("subprocess.Popen", side_effect=AssertionError("process")), \
                patch("os.system", side_effect=AssertionError("shell")), \
                patch("os.open", side_effect=AssertionError("file")), \
                patch("builtins.open", side_effect=AssertionError("file")), \
                patch.object(Path, "mkdir", side_effect=AssertionError("directory")):
            for args in calls:
                with self.subTest(args=args):
                    status, output, errors = invoke(args)
                    self.assertEqual(status, 0)
                    self.assertTrue(output)
                    self.assertEqual(errors, "")
                    if args == ("build",):
                        self.assertIn("No build executed.", output)

    def test_help_uses_manifest_definitions(self):
        extra = Platform("console", "Console", "-q", "--q")
        manifest = replace(
            DEFAULT, platforms=DEFAULT.platforms + (extra,),
            groups=DEFAULT.groups + (Group("lab", "Lab", "-v", "--v", ("console",)),),
            commands=DEFAULT.commands + (Command("inspect", "Inspect a selection."),))
        status, output, _ = invoke(("--help",), manifest)
        self.assertEqual(status, 0)
        self.assertIn("inspect", output)
        for args in (("build",), ("build", "--help"), ("inspect", "--help")):
            with self.subTest(args=args):
                status, output, _ = invoke(args, manifest)
                self.assertEqual(status, 0)
                self.assertIn("console", output)
                self.assertIn("-q", output)
                self.assertIn("--q", output)
                self.assertIn("lab", output)
        self.assertEqual(invoke(("inspect", "-q", "--dry-run"), manifest)[0], 0)

    def test_dry_run_reports_plan_without_executing_or_logging(self):
        with patch("subprocess.Popen", side_effect=AssertionError("process")), \
                patch("os.open", side_effect=AssertionError("file")), \
                patch("builtins.open", side_effect=AssertionError("file")), \
                patch.object(Path, "mkdir", side_effect=AssertionError("directory")):
            status, output, errors = invoke(("build", "all", "--m", "--dry-run"))
        self.assertEqual((status, errors), (0, ""))
        for text in ("Requested selections: all, --m", "all ->", "--m -> Android, iOS",
                     "Applied exclusions: Android, iOS",
                     "Resolved targets: Windows, macOS, Linux, Web",
                     "native/cmake/build-windows-game.ps1", "tools/build_browser_site.py",
                     "Working directory: root", "No operations executed."):
            self.assertIn(text, output)
        output = render_plan(parse_args(("setup", "android", "--dry-run", "--log")), DEFAULT)
        self.assertIn("bootstrap-windows.ps1", output)
        self.assertIn(".404/logs/<timestamp>-<command>.log", output)

    def test_dry_run_reports_host_specific_unavailability(self):
        parsed = parse_args(("build", "all", "--m", "--dry-run"), DEFAULT)
        for host, unavailable in (("windows", "macOS, Linux"),
                                  ("unix", "Windows, macOS, Linux")):
            with self.subTest(host=host):
                output = render_plan(parsed, DEFAULT, host)
                self.assertIn("Unavailable or not mapped: " + unavailable + "\n", output)
                blocked = "Blocked Windows: requires windows host."
                if host == "windows":
                    self.assertNotIn(blocked, output)
                else:
                    self.assertIn(blocked, output)

    def test_suite_plans_are_independent_and_shared_invocations_are_deduplicated(self):
        invocation = Invocation(("example", "--test"), "root", ("python",))
        operation = Operation("test", invocation)
        platforms = tuple(
            replace(platform, operations=(operation,)) if platform.id in ("windows", "linux")
            else platform for platform in DEFAULT.platforms)
        manifest = replace(DEFAULT, platforms=platforms)
        status, output, _ = invoke(("test", "-w", "-l", "pipeline", "--dry-run"), manifest)
        self.assertEqual(status, 0)
        self.assertIn("For: windows, linux", output)
        self.assertEqual(output.count('"example"'), 1)
        self.assertIn("tests_resource_pipeline/run.mjs", output)

    def test_unmapped_operations_fail_without_execution(self):
        with patch("subprocess.Popen", side_effect=AssertionError("process")), \
                patch("subprocess.run", side_effect=AssertionError("process")):
            for command in ("build", "test", "run", "release"):
                with self.subTest(command=command):
                    status, output, errors = invoke((command, "macos"))
                    self.assertEqual((status, errors), (4, ""))
                    self.assertIn("not mapped", output)
        status, output, errors = invoke(("build", "bogus"))
        self.assertEqual((status, output), (2, ""))
        self.assertIn("Unknown target", errors)

    def test_targets_do_not_claim_qualification(self):
        status, output, errors = invoke(("targets",))
        self.assertEqual((status, errors), (0, ""))
        for platform in DEFAULT.platforms:
            self.assertIn(platform.label + ":", output)
        self.assertEqual(output.count("release=unknown"), len(DEFAULT.platforms))
        self.assertIn("host availability=not checked", output)
        self.assertIn("build mapping=not mapped", output)


class ManifestValidationTests(unittest.TestCase):
    def test_rejects_conflicting_vocabulary(self):
        for platform in (Platform("other", "Other", "-w", "--q"),
                         Platform("other", "Other", "--help", "--q"),
                         Platform("windows", "Other", "-q", "--q")):
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                replace(DEFAULT, platforms=DEFAULT.platforms + (platform,))
        with self.assertRaises(ValueError):
            replace(DEFAULT, groups=DEFAULT.groups + (Group("bad", "Bad", "-q", "--q", ("absent",)),))

    def test_rejects_invalid_prerequisites_and_operations(self):
        invalid = (
            Platform("other", "Other", "-q", "--q", ("missing",)),
            Platform("other", "Other", "-q", "--q", operations=(
                Operation("missing", Invocation(("x",), "root")),)),
            Platform("other", "Other", "-q", "--q", operations=(
                Operation("build", Invocation((), "root")),)),
            Platform("other", "Other", "-q", "--q", operations=(
                Operation("build", Invocation(("x",), "root", ("missing",))),)),
        )
        for platform in invalid:
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                replace(DEFAULT, platforms=DEFAULT.platforms + (platform,))


if __name__ == "__main__":
    unittest.main()
