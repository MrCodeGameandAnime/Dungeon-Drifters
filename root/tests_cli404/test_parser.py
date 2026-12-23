import unittest
from dataclasses import replace

from tools.cli404.manifest import DEFAULT, Group, Platform
from tools.cli404.parser import ArgumentError, LogRequest, parse_args, resolve_targets


class ResolutionTests(unittest.TestCase):
    def test_normative_build_table(self):
        # Expected order is the manifest's canonical platform order.
        cases = (
            ("", None),
            ("all", "windows macos linux android ios web"),
            ("windows", "windows"),
            ("-w", "windows"),
            ("macos", "macos"),
            ("-x", "macos"),
            ("-l", "linux"),
            ("-a", "android"),
            ("-i", "ios"),
            ("-b", "web"),
            ("-w -b -a", "windows android web"),
            ("desktop", "windows macos linux"),
            ("-d", "windows macos linux"),
            ("mobile", "android ios"),
            ("-m", "android ios"),
            ("desktop web", "windows macos linux web"),
            ("-d -b", "windows macos linux web"),
            ("-m -b", "android ios web"),
            ("desktop --w", "macos linux"),
            ("all --w", "macos linux android ios web"),
            ("all --x", "windows linux android ios web"),
            ("all --l", "windows macos android ios web"),
            ("all --a", "windows macos linux ios web"),
            ("all --i", "windows macos linux android web"),
            ("all --m", "windows macos linux web"),
            ("all --d", "android ios web"),
            ("all --b", "windows macos linux android ios"),
            ("all --m --b", "windows macos linux"),
            ("all --d --b", "android ios"),
            ("all --d --m", "web"),
            ("all -w -a", "windows macos linux android ios web"),
            ("-d -w", "windows macos linux"),
            ("-m -a --i", "android"),
            ("-w --w", "EMPTY"),
            ("--w -w", "EMPTY"),
        )
        for selection, expected in cases:
            with self.subTest(selection=selection):
                args = ("build", *selection.split())
                if expected == "EMPTY":
                    with self.assertRaisesRegex(ArgumentError, "no platforms"):
                        parse_args(args)
                else:
                    parsed = parse_args(args)
                    self.assertEqual(parsed.resolution.targets, tuple((expected or "").split()))
                    self.assertEqual(bool(parsed.requested), expected is not None)

    def test_all_aliases_and_exclusion_precedence(self):
        aliases = (
            ("windows", "-w", "--w"), ("macos", "-x", "--x"),
            ("linux", "-l", "--l"), ("android", "-a", "--a"),
            ("ios", "-i", "--i"), ("web", "-b", "--b"),
        )
        for name, include, exclude in aliases:
            with self.subTest(name=name):
                self.assertEqual(resolve_targets((name,)).targets, (name,))
                self.assertEqual(resolve_targets((include,)).targets, (name,))
                for tokens in (("all", exclude), (exclude, "all", include)):
                    result = resolve_targets(tokens)
                    self.assertNotIn(name, result.targets)
                    self.assertEqual(result.excluded, (name,))
        for name, include in (("desktop", "-d"), ("mobile", "-m")):
            self.assertEqual(resolve_targets((name,)).targets, resolve_targets((include,)).targets)

    def test_deduplication_order_and_no_implicit_web(self):
        result = resolve_targets(iter(("--m", "desktop", "-w", "desktop", "all", "--b")))
        self.assertEqual(result.targets, ("windows", "macos", "linux"))
        self.assertEqual(result.excluded, ("android", "ios", "web"))
        self.assertNotIn("web", resolve_targets(("desktop", "mobile")).targets)
        self.assertEqual(resolve_targets(("all",)).targets, tuple(p.id for p in DEFAULT.platforms))
        self.assertEqual(resolve_targets(("all", "-b", "-w")).targets,
                         resolve_targets(("all",)).targets)

    def test_unknown_and_empty_selections(self):
        for args in (("build", "unknown"), ("build", "-z"), ("build", "--unknown"),
                     ("build", "--w"), ("build", "all", "--d", "--m", "--b")):
            with self.subTest(args=args), self.assertRaises(ArgumentError):
                parse_args(args)
        with self.assertRaises(ArgumentError):
            resolve_targets(("not-a-platform",))

    def test_resolution_is_shared_by_operational_commands(self):
        for command in ("setup", "doctor", "build", "test", "release"):
            with self.subTest(command=command):
                self.assertEqual(parse_args((command, "all", "--m")).resolution,
                                 resolve_targets(("all", "--m")))
        self.assertEqual(parse_args(("run", "all", "--d", "--m")).resolution.targets, ("web",))
        with self.assertRaisesRegex(ArgumentError, "only one platform"):
            parse_args(("run", "desktop"))

    def test_windows_run_profile_directory(self):
        parsed = parse_args(("run", "windows", "--profile-dir", "a path", "--dry-run"))
        self.assertEqual(parsed.profile_dir, "a path")
        self.assertEqual(parse_args(("run", "-w", "--profile-dir=a path")).profile_dir, "a path")
        for args in (("run", "windows", "--profile-dir"),
                     ("run", "windows", "--profile-dir="),
                     ("run", "web", "--profile-dir", "x"),
                     ("build", "windows", "--profile-dir", "x"),
                     ("run", "windows", "--profile-dir=x", "--profile-dir=y")):
            with self.subTest(args=args), self.assertRaises(ArgumentError):
                parse_args(args)

    def test_independent_suites(self):
        parsed = parse_args(("test", "pipeline", "web", "gameplay", "pipeline"))
        self.assertEqual(parsed.suites, ("gameplay", "pipeline"))
        self.assertEqual(parsed.resolution.targets, ("web",))
        self.assertEqual(parse_args(("test", "pipeline")).resolution.targets, ())
        with self.assertRaises(ArgumentError):
            parse_args(("build", "pipeline"))
        with self.assertRaises(ArgumentError):
            parse_args(("test", "pipeline", "--w"))

    def test_manifest_extension_propagates(self):
        extra = Platform("console", "Console", "-q", "--q")
        manifest = replace(DEFAULT, platforms=DEFAULT.platforms + (extra,),
                           groups=DEFAULT.groups + (Group("lab", "Lab", "-v", "--v",
                                                          ("console", "windows")),))
        self.assertEqual(parse_args(("build", "-q"), manifest).resolution.targets, ("console",))
        self.assertEqual(resolve_targets(("lab", "--w"), manifest).targets, ("console",))
        self.assertEqual(resolve_targets(("all",), manifest).targets[-1], "console")
        self.assertNotIn("console", resolve_targets(("all", "--q"), manifest).targets)


class OptionTests(unittest.TestCase):
    def test_help_and_dry_run(self):
        self.assertTrue(parse_args(()).help)
        self.assertTrue(parse_args(("--help",)).help)
        for command in ("setup", "doctor", "targets", "build", "test", "run", "release"):
            with self.subTest(command=command):
                self.assertTrue(parse_args((command, "--help")).help)
        parsed = parse_args(("build", "-w", "--dry-run"))
        self.assertTrue(parsed.dry_run)
        self.assertEqual(parsed.resolution.targets, ("windows",))
        for args in (("targets", "--dry-run"), ("build", "--dry-run", "--dry-run"),
                     ("build", "--help", "--bad"), ("--bad",)):
            with self.subTest(args=args), self.assertRaises(ArgumentError):
                parse_args(args)

    def test_log_destinations_and_option_boundaries(self):
        self.assertEqual(parse_args(("build", "all", "--log")).log, LogRequest())
        self.assertEqual(parse_args(("build", "all", "--log", "build.log")).log,
                         LogRequest("build.log"))
        self.assertEqual(parse_args(("setup", "android", "--log", "setup-android.log")).log,
                         LogRequest("setup-android.log"))
        parsed = parse_args(("build", "-w", "--log", "--dry-run"))
        self.assertEqual(parsed.log, LogRequest())
        self.assertTrue(parsed.dry_run)
        parsed = parse_args(("build", "all", "--log", "--w"))
        self.assertEqual(parsed.log, LogRequest())
        self.assertEqual(parsed.resolution.excluded, ("windows",))
        self.assertEqual(parse_args(("build", "--log", "windows")).resolution.targets,
                         ("windows",))
        self.assertEqual(parse_args(("test", "--log", "pipeline")).suites, ("pipeline",))
        self.assertEqual(parse_args(("build", "-w", "--log=windows")).log,
                         LogRequest("windows"))
        self.assertEqual(parse_args(("build", "-w", "--log=--dry-run")).log,
                         LogRequest("--dry-run"))
        for args in (("build", "-w", "--log="), ("build", "-w", "--log", "--bad"),
                     ("build", "-w", "--log", "--log")):
            with self.subTest(args=args), self.assertRaises(ArgumentError):
                parse_args(args)


if __name__ == "__main__":
    unittest.main()
