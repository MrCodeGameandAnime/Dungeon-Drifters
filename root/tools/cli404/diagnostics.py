"""Read-only, target-scoped prerequisite inspection."""

import hashlib
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .context import android_tools, bundled_ctest
from .execution import summarize
from .manifest import DEFAULT, MICROPYTHON_REVISION, NATIVE_FILES


@dataclass(frozen=True)
class Check:
    id: str
    required: str
    detected: str
    status: str
    remediation: str


def capture(argv):
    env = os.environ.copy()
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace",
                            timeout=15, env=env, check=False)
    return result.returncode, result.stdout.strip()


def version_tuple(text):
    match = re.search(r"(?<!\d)(\d+)\.(\d+)(?:\.(\d+))?", text)
    return tuple(int(part or 0) for part in match.groups()) if match else None


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def properties_revision(path):
    if not path.is_file():
        return None
    match = re.search(r"(?m)^\s*Pkg\.Revision\s*=\s*([^\r\n]+)",
                      path.read_text(encoding="utf-8"))
    return match.group(1).strip() if match else None


def problems_result(missing, mismatched):
    if mismatched:
        return "mismatched", "; ".join(mismatched + missing)
    if missing:
        return "missing", "; ".join(missing)
    return "pass", "required inputs present"


class Inspector:
    def __init__(self, workspace, *, manifest=DEFAULT, probe=capture, which=shutil.which,
                 environ=None, python_version=None, log=None):
        self.workspace = workspace
        self.requirements = {item.id: item for item in manifest.prerequisites}
        self.probe = probe
        self.which = which
        self.env = os.environ if environ is None else environ
        self.python_version = sys.version_info[:3] if python_version is None else python_version
        self.log = log
        self.cache = {}

    def clear(self):
        self.cache.clear()

    def check(self, key):
        if key not in self.cache:
            requirement = self.requirements[key]
            try:
                status, detected = self._inspect(key)
            except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                status, detected = "unavailable", str(error)
            self.cache[key] = Check(key, requirement.required, detected, status,
                                    requirement.remediation if status != "pass" else "")
            if self.log:
                self.log.write("prerequisite", "{0}: {1}; required={2}; detected={3}".format(
                    key, status, requirement.required, detected))
        return self.cache[key]

    def _tool(self, name, args, *, major=None, minimum=None):
        executable = (bundled_ctest(self.env) if name == "ctest" and
                      self.workspace.host == "windows" else None) or self.which(name)
        if not executable:
            return "missing", name + " not found on PATH"
        code, output = self.probe((executable, *args))
        if code:
            return "unavailable", name + " version query failed"
        version = version_tuple(output)
        if major is not None and (version is None or version[0] != major):
            return "mismatched", output.splitlines()[0] if output else "unknown version"
        if minimum is not None and (version is None or version < minimum):
            return "mismatched", output.splitlines()[0] if output else "unknown version"
        return "pass", output.splitlines()[0] if output else executable

    def _inspect(self, key):
        if key == "python":
            if self.workspace.python == self.workspace.bootstrap_python:
                version = tuple(self.python_version)
            else:
                code, output = self.probe((self.workspace.python, "--version"))
                version = version_tuple(output) if not code else None
            detected = ".".join(map(str, version)) if version else "unknown version"
            return ("pass" if version and version[:2] == (3, 14) else "mismatched", detected)
        if key == "pytest":
            code, output = self.probe((self.workspace.python, "-B", "-m", "pytest", "--version"))
            return ("pass", output.splitlines()[0]) if not code and output else (
                "missing", "pytest is unavailable in the selected Python environment")
        if key == "node":
            return self._tool("node", ("--version",), major=24)
        if key == "android-product":
            if self.workspace.host != "windows":
                return "unavailable", "requires the Windows Android SDK"
            sdk = android_tools(self.workspace.root, self.env)["sdk"]
            if not sdk:
                return "missing", "Android SDK location is not configured"
            tools = sdk / "build-tools/35.0.0"
            missing = [name for name in ("aapt2.exe", "lib/apksigner.jar") if not (tools / name).is_file()]
            return ("missing", ", ".join(missing)) if missing else ("pass", str(tools))
        if key == "git":
            return self._tool("git", ("--version",))
        if key == "ffmpeg":
            return self._tool("ffmpeg", ("-version",))
        if key == "ctest":
            return self._tool("ctest", ("--version",), minimum=(3, 20, 0))
        if key in ("powershell", "windows-native", "android-native", "native-vendor", "native-make",
                   "android-vendor", "android-make", "windows-embed", "android-embed") and self.workspace.host != "windows":
            return "unavailable", "requires the Windows native toolchain"
        if key == "powershell":
            executable = self.which("powershell") or self.which("pwsh")
            return ("pass", executable) if executable else ("missing", "PowerShell not found")
        if key == "windows-native":
            return self._windows_native()
        if key == "android-native":
            return self._android_native()
        if key == "native-vendor":
            return self._native_vendor()
        if key == "android-vendor":
            return self._native_vendor(self.workspace.android_inputs)
        if key in ("native-make", "android-make"):
            name, expected = NATIVE_FILES[0]
            native = (self.workspace.android_inputs if key == "android-make"
                      else self.workspace.root / "native")
            path = native / Path(name).relative_to("native")
            if not path.is_file():
                return "missing", name
            return ("pass", "pinned Make") if file_hash(path) == expected else (
                "mismatched", "Make hash mismatch")
        if key in ("windows-embed", "android-embed"):
            base = self.workspace.root / "native/out/generated"
            targets = ("",) if key == "windows-embed" else ("android-arm64", "android-x64")
            paths = [base / target / "micropython_embed/genhdr/qstrdefs.generated.h"
                     for target in targets]
            missing = [str(path) for path in paths if not path.is_file()]
            return ("missing", "; ".join(missing)) if missing else ("pass", "generated tables present")
        return "unavailable", "no read-only probe is defined"

    def _ndk(self, sdk, missing, mismatched):
        ndk = sdk / "ndk/27.0.12077973"
        revision = properties_revision(ndk / "source.properties")
        if revision is None:
            missing.append("NDK 27.0.12077973")
        elif revision != "27.0.12077973":
            mismatched.append("NDK revision " + revision)
        return ndk

    def _windows_native(self):
        missing, mismatched = [], []
        program_files = self.env.get("ProgramFiles(x86)")
        local = self.env.get("LOCALAPPDATA")
        if not program_files or not local:
            return "missing", "ProgramFiles(x86) or LOCALAPPDATA is not set"
        vs = Path(program_files) / "Microsoft Visual Studio/18/BuildTools"
        files = (
            "Common7/Tools/Microsoft.VisualStudio.DevShell.dll",
            "Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe",
            "Common7/IDE/CommonExtensions/Microsoft/CMake/Ninja/ninja.exe",
        )
        for name in files:
            if not (vs / name).is_file():
                missing.append(str(vs / name))
        if not any(vs.glob("VC/Tools/MSVC/*/bin/Hostx64/x64/link.exe")):
            missing.append("Visual Studio x64 linker")
        kits = Path(program_files) / "Windows Kits/10/Lib"
        if not any(kits.glob("*/um/x64/kernel32.lib")) or not any(kits.glob("*/ucrt/x64/ucrt.lib")):
            missing.append("Windows SDK x64 libraries")
        ndk = self._ndk(Path(local) / "Android/Sdk", missing, mismatched)
        for name in ("clang.exe", "clang-cl.exe"):
            if not (ndk / "toolchains/llvm/prebuilt/windows-x86_64/bin" / name).is_file():
                missing.append("NDK " + name)
        cmake = vs / files[1]
        if cmake.is_file():
            code, output = self.probe((str(cmake), "--version"))
            version = version_tuple(output)
            if code or version is None or version < (3, 20, 0):
                mismatched.append("CMake " + (output.splitlines()[0] if output else "unknown"))
        return problems_result(missing, mismatched)

    def _android_native(self):
        missing, mismatched = [], []
        tools = android_tools(self.workspace.root, self.env)
        sdk = tools["sdk"]
        if not sdk:
            return "missing", "Android SDK location is not configured"
        for name in ("platforms/android-35/android.jar", "build-tools/35.0.0/aapt2.exe"):
            if not (sdk / name).is_file():
                missing.append(name)
        self._ndk(sdk, missing, mismatched)
        cmake = sdk / "cmake/3.22.1/bin/cmake.exe"
        if not cmake.is_file():
            missing.append("SDK CMake 3.22.1")
        else:
            code, output = self.probe((str(cmake), "--version"))
            if code or version_tuple(output) != (3, 22, 1):
                mismatched.append("SDK CMake version")
        java = tools["java"] / "bin/java.exe"
        if not java or not java.is_file():
            missing.append("JDK 17 (JAVA_HOME or repository-local tools/jdk17)")
        else:
            code, output = self.probe((str(java), "-version"))
            match = re.search(r'(?:version\s+["\']?|openjdk\s+)(\d+)', output, re.I)
            if code or not match or int(match.group(1)) != 17:
                mismatched.append("JDK 17 required")
        gradle = tools["gradle"]
        if not gradle or not (gradle / "bin/gradle.bat").is_file():
            missing.append("Gradle 8.11.1 (GRADLE_HOME or repository-local tools/gradle-8.11.1)")
        elif not (gradle / "lib/gradle-launcher-8.11.1.jar").is_file():
            mismatched.append("Gradle 8.11.1 required")
        if missing or mismatched:
            return problems_result(missing, mismatched)
        return "pass", "SDK 35; build tools 35.0.0; NDK 27.0.12077973; CMake 3.22.1; JDK 17; Gradle 8.11.1"

    def _native_vendor(self, native=None):
        missing, mismatched = [], []
        native = native if native is not None else self.workspace.root / "native"
        for name, expected in NATIVE_FILES[1:]:
            path = native / Path(name).relative_to("native")
            if not path.is_file():
                missing.append(name)
            elif file_hash(path) != expected:
                mismatched.append("hash mismatch: " + name)
        sdl = native / "out/vendor/SDL3-3.4.22"
        if not (sdl / "CMakeLists.txt").is_file():
            (mismatched if sdl.exists() else missing).append("SDL3 source directory")
        source = native / "out/vendor/micropython"
        if not source.is_dir():
            missing.append("MicroPython source directory")
        else:
            git = self.which("git")
            if not git:
                return "unavailable", "Git is required to verify MicroPython"
            code, revision = self.probe((git, "-C", str(source), "rev-parse", "HEAD"))
            status, changes = self.probe((git, "-C", str(source), "status", "--porcelain"))
            if code or status or revision != MICROPYTHON_REVISION or changes:
                mismatched.append("MicroPython is not the clean pinned revision")
        return problems_result(missing, mismatched)


def report_checks(targets, manifest, inspector, emit):
    platforms = {item.id: item for item in manifest.platforms}
    outcomes = {}
    for target in targets:
        requirements = platforms[target].prerequisites
        if not requirements:
            outcomes[target] = (4, "no supported prerequisite mapping")
            continue
        emit(target + ":")
        results = []
        for key in requirements:
            check = inspector.check(key)
            results.append(check)
            emit("  {0}: {1}; required={2}; detected={3}".format(
                check.id, check.status, check.required, check.detected))
            if check.remediation:
                emit("    " + check.remediation)
        code = (4 if any(check.status == "unavailable" for check in results) else
                3 if any(check.status != "pass" for check in results) else 0)
        outcomes[target] = (code, "prerequisites " + ("pass" if not code else "not satisfied"))
    return summarize(outcomes, emit)
