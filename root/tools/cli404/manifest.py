"""Authoritative CLI vocabulary and repository invocation mapping."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Prerequisite:
    id: str
    description: str
    required: str = "available"
    remediation: str = ""


@dataclass(frozen=True)
class Invocation:
    argv: tuple[str, ...]
    cwd: str
    prerequisites: tuple[str, ...] = ()
    env: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Operation:
    command: str
    invocation: Invocation
    preparation: tuple[Invocation, ...] = ()
    artifacts: tuple[str, ...] = ()
    host: str | None = None
    blocked: str | None = None
    note: str = ""


@dataclass(frozen=True)
class Platform:
    id: str
    label: str
    include: str
    exclude: str
    prerequisites: tuple[str, ...] = ()
    operations: tuple[Operation, ...] = ()


@dataclass(frozen=True)
class Group:
    id: str
    label: str
    include: str
    exclude: str | None
    # None means every platform, including platforms added later.
    members: tuple[str, ...] | None


@dataclass(frozen=True)
class Suite:
    id: str
    label: str
    invocation: Invocation


@dataclass(frozen=True)
class Command:
    id: str
    description: str
    selects: bool = True
    suites: bool = False
    options: tuple[str, ...] = ("--help", "--dry-run", "--log")
    max_targets: int | None = None


@dataclass(frozen=True)
class Manifest:
    platforms: tuple[Platform, ...]
    groups: tuple[Group, ...]
    commands: tuple[Command, ...]
    suites: tuple[Suite, ...]
    prerequisites: tuple[Prerequisite, ...]

    def __post_init__(self):
        platform_ids = {item.id for item in self.platforms}
        commands = {item.id for item in self.commands}
        prerequisites = {item.id for item in self.prerequisites}
        if len(platform_ids) != len(self.platforms):
            raise ValueError("Duplicate platform ID")
        if len(commands) != len(self.commands):
            raise ValueError("Duplicate command ID")
        if len(prerequisites) != len(self.prerequisites):
            raise ValueError("Duplicate prerequisite ID")
        tokens = self.selection_index()
        if any(suite.id in tokens for suite in self.suites):
            raise ValueError("Suite ID conflicts with a selection")
        if len({suite.id for suite in self.suites}) != len(self.suites):
            raise ValueError("Duplicate suite ID")
        for group in self.groups:
            if group.members is not None and not set(group.members) <= platform_ids:
                raise ValueError("Unknown platform in group: " + group.id)
        for platform in self.platforms:
            if not set(platform.prerequisites) <= prerequisites:
                raise ValueError("Unknown prerequisite for " + platform.id)
            operation_ids = [operation.command for operation in platform.operations]
            if len(set(operation_ids)) != len(operation_ids):
                raise ValueError("Duplicate operation for " + platform.id)
            if not set(operation_ids) <= commands:
                raise ValueError("Unknown operation for " + platform.id)
            for operation in platform.operations:
                for invocation in (*operation.preparation, operation.invocation):
                    self._validate_invocation(invocation, prerequisites)
        for suite in self.suites:
            self._validate_invocation(suite.invocation, prerequisites)

    @staticmethod
    def _validate_invocation(invocation, prerequisites):
        if not invocation.argv or not invocation.cwd:
            raise ValueError("An invocation needs arguments and a working directory")
        if not set(invocation.prerequisites) <= prerequisites:
            raise ValueError("Unknown invocation prerequisite")

    def selection_index(self):
        """Map each spelling to its canonical ID and exclusion polarity."""
        index = {}
        ids = set()
        for item in (*self.groups, *self.platforms):
            if item.id in ids:
                raise ValueError("Duplicate selection ID: " + item.id)
            ids.add(item.id)
            spellings = [(item.id, False), (item.include, False)]
            if item.exclude:
                spellings.append((item.exclude, True))
            for spelling, excluded in spellings:
                if spelling in ("--help", "--dry-run", "--log") or spelling.startswith("--log="):
                    raise ValueError("Selection conflicts with an option: " + spelling)
                value = (item.id, excluded)
                if spelling in index and index[spelling] != value:
                    raise ValueError("Duplicate selection spelling: " + spelling)
                index[spelling] = value
        return index

    def members(self, selection_id):
        for group in self.groups:
            if group.id == selection_id:
                if group.members is None:
                    return tuple(platform.id for platform in self.platforms)
                return group.members
        return (selection_id,)


NATIVE_TEST = Invocation(
    ("{python}", "-m", "unittest", "discover", "-s", "native/tests_game", "-p", "test_*.py"),
    "root", ("python",),
)
STAGE_GAME = Invocation(
    ("{python}", "native/tools/package_game.py", "--output", "{data}"),
    "root", ("python", "ffmpeg", "native-vendor"),
)
RELEASE_BLOCK = "No verified exact-SHA release qualification adapter is available."


DEFAULT = Manifest(
    platforms=(
        Platform("windows", "Windows", "-w", "--w", (
            "python", "powershell", "git", "ffmpeg", "windows-native",
            "native-vendor", "windows-embed", "ctest"), (
            Operation("build", Invocation(
                ("{powershell}", "-NoProfile", "-File", "native/cmake/build-windows-game.ps1",
                 "-Build", "{windows_build}"),
                "root", ("powershell", "windows-native", "windows-embed")),
                preparation=(STAGE_GAME,),
                artifacts=("{windows_build}/DungeonDrifters.exe", "{data}/game-manifest.json"),
                host="windows"),
            Operation("test", Invocation(
                ("ctest", "--test-dir", "{windows_build}", "-C", "Release",
                 "--no-tests=error", "--output-on-failure"),
                "root", ("ctest",)),
                preparation=(NATIVE_TEST,), host="windows",
                note="CTest requires a previously built CLI Windows target."),
            Operation("run", Invocation(
                ("{windows_build}/DungeonDrifters.exe", "--data", "{data}"), "root"),
                host="windows", note="Requires a previously built CLI Windows target."),
            Operation("release", Invocation(
                ("{python}", "native/tools/package_windows_game.py", "--exe",
                 "{windows_build}/DungeonDrifters.exe", "--data", "{data}",
                 "--output", "{windows_package}", "--archive", "{windows_archive}"),
                "root", ("python",)),
                artifacts=("{windows_archive}",), host="windows", blocked=RELEASE_BLOCK),
        )),
        Platform("macos", "macOS", "-x", "--x"),
        Platform("linux", "Linux", "-l", "--l"),
        Platform("android", "Android", "-a", "--a", (
            "python", "powershell", "git", "ffmpeg", "android-native",
            "native-vendor", "android-embed"), (
            Operation("build", Invocation(
                ("{powershell}", "-NoProfile", "-File", "native/cmake/build-android-game.ps1",
                 "-Data", "{data}"),
                "root", ("powershell", "android-native", "android-embed")),
                preparation=(STAGE_GAME,),
                artifacts=("native/platform/android-game/app/build/outputs/apk/debug/app-debug.apk",),
                host="windows", blocked="The script writes shared Gradle and generated outputs."),
            Operation("test", NATIVE_TEST,
                note="Host packaging contracts only; no device or controller test is run."),
            Operation("release", Invocation(
                ("{powershell}", "-NoProfile", "-File", "native/cmake/build-android-game.ps1",
                 "-Data", "{data}", "-Release"),
                "root", ("powershell", "android-native")),
                host="windows",
                blocked="Shared Gradle outputs and external signing require separate qualification."),
        )),
        Platform("ios", "iOS", "-i", "--i"),
        Platform("web", "Web", "-b", "--b", ("python",), (
            Operation("build", Invocation(
                ("{python}", "tools/build_browser_site.py", "--output", "{web_site}"),
                "root", ("python",), (("DD_KEEP_PREVIEWS", "1"),)),
                artifacts=("{web_site}/index.html", "{web_site}/game/dd_runtime.zip")),
            Operation("test", Invocation(
                ("{python}", "-m", "pytest", "web_tests"), "root", ("python", "pytest")),
                note="Python browser contracts; Playwright smoke remains a separate qualification."),
            Operation("run", Invocation(
                ("{python}", "-m", "http.server", "8765", "--bind", "127.0.0.1",
                 "--directory", "{web_site}"), "root", ("python",)),
                note="Serves a previously built CLI site on localhost; does not open a browser."),
            Operation("release", Invocation(
                ("{python}", "tools/build_pages_site.py", "--output", "{pages_site}"),
                "root", ("python",), (("DD_KEEP_PREVIEWS", "1"),)),
                artifacts=("{pages_site}",), blocked=RELEASE_BLOCK),
        )),
    ),
    groups=(
        Group("all", "All platforms", "all", None, None),
        Group("desktop", "Desktop", "-d", "--d", ("windows", "macos", "linux")),
        Group("mobile", "Mobile", "-m", "--m", ("android", "ios")),
    ),
    commands=(
        Command("setup", "Prepare development dependencies."),
        Command("doctor", "Check development prerequisites without modifying them."),
        Command("targets", "Report known platforms and qualification information.",
                selects=False, options=("--help",)),
        Command("build", "Build selected platforms."),
        Command("test", "Run selected platform or independent test suites.", suites=True),
        Command("run", "Launch an existing built target.", max_targets=1),
        Command("release", "Enforce release qualification and produce artifacts."),
    ),
    suites=(
        Suite("gameplay", "Python gameplay tests", Invocation(
            ("{python}", "-m", "pytest", "tests"), "root", ("python", "pytest"))),
        Suite("pipeline", "Independent resource pipeline tests", Invocation(
            ("node", "tests_resource_pipeline/run.mjs"), "root", ("node",))),
    ),
    prerequisites=(
        Prerequisite("python", "Project Python interpreter", "3.14.x",
                     "Install the project Python version in a user-controlled location."),
        Prerequisite("pytest", "Repository Python test dependencies"),
        Prerequisite("node", "Node.js test runner", "24.x", "Install Node.js 24 on your PATH."),
        Prerequisite("powershell", "PowerShell script host", remediation="Install PowerShell for Windows."),
        Prerequisite("git", "Git for Windows", remediation="Install Git for Windows on your PATH."),
        Prerequisite("ffmpeg", "Audio conversion utility", remediation="Install ffmpeg on your PATH."),
        Prerequisite("ctest", "CMake CTest runner", "CMake >=3.20",
                     "Use the CMake installation from the documented native toolchain."),
        Prerequisite("windows-native", "Visual Studio Build Tools, Windows SDK and NDK Clang",
                     "NDK 27.0.12077973; CMake >=3.20",
                     "Install the documented native tools and check the build script paths."),
        Prerequisite("android-native", "Android SDK, NDK, JDK and Gradle",
                     "SDK 35; build tools 35.0.0; NDK 27.0.12077973; CMake 3.22.1; JDK 17; Gradle 8.11.1",
                     "Install SDK components manually after accepting the SDK terms."),
        Prerequisite("native-vendor", "Pinned MicroPython, SDL3 and presentation assets",
                     "MicroPython 0fd6c573; SDL3 3.4.22",
                     "Use the pinned repository-local native bootstrap scripts."),
        Prerequisite("windows-embed", "Generated Windows MicroPython embed tables",
                     remediation="Follow the generate-embed step in native/GAME.md."),
        Prerequisite("android-embed", "Generated Android MicroPython embed tables",
                     remediation="Follow the Android generation steps in native/GAME.md."),
    ),
)
