import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from native.tools.product_contract import authored_identity, verify_data
from tools.cli404.context import Workspace
from tools.cli404.diagnostics import Inspector
from tools.cli404.manifest import DEFAULT, operation_for
from tools.cli404.parser import ArgumentError, parse_args
from tools.cli404.product import check_cache, resume_windows_build


class NativeProductTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        return path

    def manifest(self):
        files = {path.relative_to(self.root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in self.root.rglob("*") if path.is_file() and path.name != "game-manifest.json"}
        self.write("game-manifest.json", json.dumps(files))

    def authored_data(self):
        self.write("art/catalog.json", "{}")
        self.write("presentation-proof/bundle.json", "{}")
        self.write("presentation-proof/assets.native.json", "{}")
        self.write("native-product.json", json.dumps(authored_identity(self.root)))
        self.manifest()

    def test_data_configuration_and_integrity(self):
        self.authored_data()
        self.assertEqual(verify_data(self.root, "authored"), 4)
        for mode in ("legacy", "proof"):
            with self.assertRaisesRegex(ValueError, "does not match"):
                verify_data(self.root, mode)
        self.write("presentation-proof/bundle.json", "changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            verify_data(self.root, "authored")
        self.manifest()
        with self.assertRaisesRegex(ValueError, "identity"):
            verify_data(self.root, "authored")

    def test_missing_and_unlisted_resources_fail(self):
        self.write("art/catalog.json", "{}")
        self.manifest()
        with self.assertRaisesRegex(ValueError, "required"):
            verify_data(self.root, "authored")
        self.write("extra", "unexpected")
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify_data(self.root, "legacy")
        self.write("game-manifest.json", json.dumps({"../escape": "a" * 64}))
        with self.assertRaisesRegex(ValueError, "Invalid"):
            verify_data(self.root, "legacy")

    def test_authored_is_opt_in_and_excludes_experiments(self):
        self.assertFalse(parse_args(("build", "windows")).authored)
        self.assertTrue(parse_args(("build", "windows", "android", "--authored")).authored)
        self.assertTrue(parse_args(("run", "windows", "--authored")).authored)
        for args in (("build", "web", "--authored"), ("run", "android", "--authored"),
                     ("test", "windows", "--authored")):
            with self.assertRaises(ArgumentError):
                parse_args(args)
        for target in ("windows", "android"):
            platform = next(item for item in DEFAULT.platforms if item.id == target)
            operation = operation_for(platform, "build", True)
            self.assertIn("-AuthoredPresentation", operation.invocation.argv)
            self.assertTrue(any("--authored-presentation" in item.argv for item in operation.preparation))
            self.assertNotIn("-PresentationProof", operation.invocation.argv)
            self.assertNotIn("-ResourceExperiment", operation.invocation.argv)

    def test_node_probe_rejects_missing_and_wrong_major(self):
        workspace = Workspace(self.root, "python", "windows")
        missing = Inspector(workspace, which=lambda _: None)
        self.assertEqual(missing.check("node").status, "missing")
        self.assertIn("Node.js 24", missing.check("node").remediation)
        wrong = Inspector(workspace, which=lambda _: "node", probe=Mock(return_value=(0, "v22.1.0")))
        self.assertEqual(wrong.check("node").status, "mismatched")
        good = Inspector(workspace, which=lambda _: "node", probe=Mock(return_value=(0, "v24.18.0")))
        self.assertEqual(good.check("node").status, "pass")

    def test_cmake_configuration_rejects_experimental_and_legacy(self):
        cache = self.write("CMakeCache.txt", "CMAKE_BUILD_TYPE:STRING=Release\n"
                           "DD_AUTHORED_PRESENTATION:BOOL=ON\nDD_PRESENTATION_PROOF:BOOL=OFF\n"
                           "DD_RESOURCE_EXPERIMENT:BOOL=OFF\n")
        check_cache(cache, "Release")
        for old, new in (("PRESENTATION:BOOL=ON", "PRESENTATION:BOOL=OFF"),
                         ("EXPERIMENT:BOOL=OFF", "EXPERIMENT:BOOL=ON")):
            original = cache.read_text("utf-8")
            cache.write_text(original.replace(old, new), "utf-8")
            with self.assertRaisesRegex(ValueError, "not the authored"):
                check_cache(cache, "Release")
            cache.write_text(original, "utf-8")

    def test_resume_only_accepts_unrecorded_authored_build_for_this_checkout(self):
        workspace = Workspace(self.root, "python", "windows")
        build = workspace.state / "builds/run/windows-authored/build"
        build.mkdir(parents=True)
        cache = ("CMAKE_BUILD_TYPE:STRING=Release\nDD_AUTHORED_PRESENTATION:BOOL=ON\n"
                 "DD_PRESENTATION_PROOF:BOOL=OFF\nDD_RESOURCE_EXPERIMENT:BOOL=OFF\n"
                 "CMAKE_HOME_DIRECTORY:INTERNAL=" + str(workspace.root / "native") + "\n")
        (build / "CMakeCache.txt").write_text(cache, encoding="utf-8")
        self.assertEqual(resume_windows_build(workspace, str(build)), build)
        with self.assertRaisesRegex(ValueError, "CLI-owned"):
            resume_windows_build(workspace, str(self.root))
        record = workspace.state / "records/windows-authored.json"
        record.parent.mkdir()
        record.write_text(json.dumps({"paths": {"windows_build": str(build)}}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "previously recorded"):
            resume_windows_build(workspace, str(build))

    def test_resume_is_restricted_to_one_authored_windows_build(self):
        args = ("build", "windows", "--authored", "--resume-build", "somewhere")
        self.assertEqual(parse_args(args).resume_build, "somewhere")
        for args in (("build", "windows", "--resume-build", "somewhere"),
                     ("build", "android", "--authored", "--resume-build", "somewhere"),
                     ("run", "windows", "--authored", "--resume-build", "somewhere")):
            with self.assertRaises(ArgumentError):
                parse_args(args)


if __name__ == "__main__":
    unittest.main()
