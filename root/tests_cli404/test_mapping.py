import unittest
from pathlib import Path

from tools.cli404.manifest import DEFAULT, GAMEPLAY_TEST, NATIVE_TEST
from tools.cli404.parser import parse_args
from tools.cli404.planning import render_plan


class RepositoryMappingTests(unittest.TestCase):
    def test_native_boundaries_and_shared_tests(self):
        platforms = {platform.id: platform for platform in DEFAULT.platforms}
        operations = {
            key: {operation.command: operation for operation in platform.operations}
            for key, platform in platforms.items()
        }
        self.assertEqual(operations["windows"]["build"].host, "windows")
        self.assertTrue(operations["windows"]["build"].preparation)
        self.assertFalse(operations["android"]["build"].blocked)
        self.assertEqual(operations["android"]["build"].host, "windows")
        self.assertEqual(operations["android"]["test"].invocation, NATIVE_TEST)
        self.assertEqual(operations["windows"]["test"].preparation, (GAMEPLAY_TEST, NATIVE_TEST))
        for key in ("windows", "android"):
            self.assertTrue(operations[key]["release"].blocked)
        self.assertEqual(operations["web"]["release"].qualification, "m9-v1.0")
        for key in ("macos", "linux", "ios"):
            self.assertFalse(operations[key])

    def test_referenced_source_scripts_exist(self):
        root = Path(__file__).resolve().parents[1]
        for script in (
            "native/cmake/build-windows-game.ps1",
            "native/cmake/build-android-game.ps1",
            "native/tools/package_game.py",
            "native/tools/package_windows_game.py",
            "tools/build_browser_site.py",
            "tools/build_pages_site.py",
            "tests_resource_pipeline/run.mjs",
        ):
            with self.subTest(script=script):
                self.assertTrue((root / script).is_file())

    def test_android_isolated_mapping_is_visible_in_dry_run(self):
        output = render_plan(parse_args(("build", "android", "--dry-run")), DEFAULT)
        self.assertNotIn("Blocked Android:", output)
        self.assertIn("{android_project}/cmake/build-android-game.ps1", output)
        self.assertIn("{android_gradle_home}", output)
        self.assertIn("{android_project}/tools/package_game.py", output)


if __name__ == "__main__":
    unittest.main()
