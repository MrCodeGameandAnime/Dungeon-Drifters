import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.cli404.context import Workspace
from tools.cli404.diagnostics import Inspector, properties_revision, version_tuple
from tools.cli404.manifest import MICROPYTHON_REVISION


def touch(path, content=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class InspectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.workspace = Workspace(self.repo, "bootstrap-python", "windows")

    def inspector(self, **kwargs):
        kwargs.setdefault("environ", {})
        return Inspector(self.workspace, python_version=(3, 14, 6),
                         which=lambda name: name, **kwargs)

    def test_version_checks_and_host_boundary(self):
        self.assertEqual(version_tuple("v24.18.0"), (24, 18, 0))
        self.assertIsNone(version_tuple("unknown"))
        probe = lambda args: (0, "ctest version 3.19.9" if "ctest" in args else "v23.9.0")
        inspector = self.inspector(probe=probe)
        self.assertEqual(inspector.check("python").status, "pass")
        self.assertEqual(inspector.check("node").status, "mismatched")
        self.assertEqual(inspector.check("ctest").status, "mismatched")
        unix = Inspector(Workspace(self.repo, "python", "unix"),
                         probe=lambda args: self.fail("unexpected probe"))
        self.assertEqual(unix.check("windows-native").status, "unavailable")
        self.assertEqual(unix.check("android-native").status, "unavailable")

    def test_missing_and_selected_venv_version(self):
        inspector = Inspector(self.workspace, which=lambda name: None,
                              python_version=(3, 13, 1), probe=lambda args: (1, ""))
        self.assertEqual(inspector.check("python").status, "mismatched")
        self.assertEqual(inspector.check("node").status, "missing")
        self.assertEqual(inspector.check("pytest").status, "missing")
        touch(self.workspace.venv_python)
        inspector = self.inspector(probe=lambda args: (0, "Python 3.14.6"))
        self.assertEqual(inspector.check("python").status, "pass")

    def test_native_vendor_checks_hashes_and_clean_revision(self):
        root = self.workspace.root
        asset = root / "native/out/vendor/example"
        touch(asset, "expected")
        expected = hashlib.sha256(b"expected").hexdigest()
        touch(root / "native/out/vendor/SDL3-3.4.22/CMakeLists.txt")
        (root / "native/out/vendor/micropython").mkdir()

        def probe(args):
            return (0, MICROPYTHON_REVISION if "rev-parse" in args else "")

        with patch("tools.cli404.diagnostics.NATIVE_FILES",
                   (("native/out/tools/make", "unused"), ("native/out/vendor/example", expected))):
            inspector = self.inspector(probe=probe)
            self.assertEqual(inspector.check("native-vendor").status, "pass")
            touch(asset, "modified")
            inspector.clear()
            self.assertEqual(inspector.check("native-vendor").status, "mismatched")
            asset.unlink()
            inspector.clear()
            self.assertEqual(inspector.check("native-vendor").status, "missing")

    def test_android_pins_and_manual_tools(self):
        sdk, java, gradle = (self.repo / name for name in ("sdk", "jdk", "gradle"))
        for path in (sdk / "platforms/android-35/android.jar",
                     sdk / "build-tools/35.0.0/aapt2.exe",
                     sdk / "cmake/3.22.1/bin/cmake.exe",
                     java / "bin/java.exe", gradle / "bin/gradle.bat",
                     gradle / "lib/gradle-launcher-8.11.1.jar"):
            touch(path)
        props = sdk / "ndk/27.0.12077973/source.properties"
        touch(props, "Pkg.Revision = 27.0.12077973\n")
        self.assertEqual(properties_revision(props), "27.0.12077973")
        env = {"ANDROID_HOME": str(sdk), "JAVA_HOME": str(java), "GRADLE_HOME": str(gradle)}

        def probe(args):
            return (0, 'openjdk version "17.0.12"' if "-version" in args else "cmake version 3.22.1")

        inspector = self.inspector(probe=probe, environ=env)
        self.assertEqual(inspector.check("android-native").status, "pass")
        touch(props, "Pkg.Revision = 26.0.0\n")
        inspector.clear()
        self.assertEqual(inspector.check("android-native").status, "mismatched")

    def test_generated_tables_are_not_assumed(self):
        inspector = self.inspector(probe=lambda args: self.fail("unexpected probe"))
        self.assertEqual(inspector.check("windows-embed").status, "missing")
        touch(self.workspace.root / "native/out/generated/micropython_embed/genhdr/qstrdefs.generated.h")
        inspector.clear()
        self.assertEqual(inspector.check("windows-embed").status, "pass")
        self.assertEqual(inspector.check("android-embed").status, "missing")

    def test_windows_compiler_and_sdk_are_checked_without_installing(self):
        program = self.repo / "program"
        local = self.repo / "local"
        vs = program / "Microsoft Visual Studio/18/BuildTools"
        for path in (
            vs / "Common7/Tools/Microsoft.VisualStudio.DevShell.dll",
            vs / "Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe",
            vs / "Common7/IDE/CommonExtensions/Microsoft/CMake/Ninja/ninja.exe",
            vs / "VC/Tools/MSVC/14.0/bin/Hostx64/x64/link.exe",
            program / "Windows Kits/10/Lib/10.0/um/x64/kernel32.lib",
            program / "Windows Kits/10/Lib/10.0/ucrt/x64/ucrt.lib",
            local / "Android/Sdk/ndk/27.0.12077973/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe",
            local / "Android/Sdk/ndk/27.0.12077973/toolchains/llvm/prebuilt/windows-x86_64/bin/clang-cl.exe",
        ):
            touch(path)
        props = local / "Android/Sdk/ndk/27.0.12077973/source.properties"
        touch(props, "Pkg.Revision = 27.0.12077973\n")
        env = {"ProgramFiles(x86)": str(program), "LOCALAPPDATA": str(local)}
        inspector = self.inspector(environ=env, probe=lambda args: (0, "cmake version 3.30.0"))
        self.assertEqual(inspector.check("windows-native").status, "pass")
        touch(props, "Pkg.Revision = 26.0.0\n")
        inspector.clear()
        self.assertEqual(inspector.check("windows-native").status, "mismatched")


if __name__ == "__main__":
    unittest.main()
