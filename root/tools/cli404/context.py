"""Repository-local paths used by explicit CLI operations."""

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


def bundled_ctest(environ):
    program_files = environ.get("ProgramFiles(x86)")
    if not program_files:
        return None
    candidate = (Path(program_files) /
                 "Microsoft Visual Studio/18/BuildTools/Common7/IDE/CommonExtensions/"
                 "Microsoft/CMake/CMake/bin/ctest.exe")
    return str(candidate) if candidate.is_file() else None


def caller_path(path):
    return (Path(os.environ.get("DD404_CALLER_DIR", Path.cwd())) / path).resolve()


def android_tools(root, environ):
    local = environ.get("LOCALAPPDATA")
    sdk = environ.get("ANDROID_SDK_ROOT") or environ.get("ANDROID_HOME")
    tools = root / "native/out/tools"
    return {
        "sdk": Path(sdk) if sdk else (Path(local) / "Android/Sdk" if local else None),
        "java": Path(environ["JAVA_HOME"]) if environ.get("JAVA_HOME") else tools / "jdk17",
        "gradle": (Path(environ["GRADLE_HOME"]) if environ.get("GRADLE_HOME")
                   else tools / "gradle-8.11.1"),
    }


@dataclass(frozen=True)
class Workspace:
    repo: Path
    bootstrap_python: str
    host: str

    @classmethod
    def current(cls):
        return cls(Path(__file__).resolve().parents[3], sys.executable,
                   "windows" if os.name == "nt" else "unix")

    @property
    def root(self):
        return self.repo / "root"

    @property
    def state(self):
        return self.repo / ".404"

    @property
    def venv(self):
        return self.state / "venv"

    @property
    def venv_python(self):
        return self.venv / ("Scripts/python.exe" if self.host == "windows" else "bin/python")

    @property
    def python(self):
        return str(self.venv_python) if self.venv_python.is_file() else self.bootstrap_python

    def validate_state(self):
        expected = self.repo.resolve() / ".404"
        if self.state.resolve() != expected or self.venv.resolve() != expected / "venv":
            raise ValueError("CLI state or environment points outside its local directory")

    @property
    def android_cache(self):
        path = self.state / "android-inputs/native"
        if path.resolve() != path.absolute():
            raise ValueError("Android input cache points outside CLI state")
        return path

    @property
    def android_inputs(self):
        cache = self.android_cache
        return cache if cache.exists() else self.root / "native"

    def bindings(self):
        ctest = bundled_ctest(os.environ) if self.host == "windows" else None
        ctest = ctest or shutil.which("ctest")
        make = self.root / "native/out/tools/msys-make/usr/bin/make.exe"
        git = Path(shutil.which("git") or "git").resolve()
        clang_bin = (Path(os.environ.get("LOCALAPPDATA", "")) /
                     "Android/Sdk/ndk/27.0.12077973/toolchains/llvm/prebuilt/windows-x86_64/bin")
        android = android_tools(self.root, os.environ)
        return {
            "bootstrap_python": self.bootstrap_python,
            "python": self.python,
            "venv": str(self.venv),
            "venv_python": str(self.venv_python),
            "powershell": (shutil.which("pwsh") or shutil.which("powershell") or "powershell"),
            "ctest": ctest or "ctest",
            "native_make": str(make),
            "native_make_bin": str(make.parent),
            "git_tools": str(git.parent.parent / "usr/bin"),
            "python_bin": str(Path(self.python).parent),
            "windows_clang_bin": str(clang_bin),
            "path": os.environ.get("PATH", ""),
            "android_inputs_native": str(self.android_cache),
            **{"android_" + key: str(value) if value else "" for key, value in android.items()},
        }

    def invocation(self, definition, extra=None):
        values = self.bindings()
        values.update(extra or {})
        argv = tuple(arg.format_map(values) for arg in definition.argv)
        cwd = (self.repo / definition.cwd).resolve()
        if not cwd.is_relative_to(self.repo.resolve()):
            raise ValueError("Invocation directory escapes the repository")
        env = {key: value.format_map(values) for key, value in definition.env}
        return argv, cwd, env
