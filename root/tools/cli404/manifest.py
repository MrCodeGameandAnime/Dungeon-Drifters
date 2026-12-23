"""Authoritative CLI vocabulary and provisional, non-executing plan metadata."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Prerequisite:
    id: str
    description: str


@dataclass(frozen=True)
class Invocation:
    argv: tuple[str, ...]
    cwd: str
    prerequisites: tuple[str, ...] = ()


@dataclass(frozen=True)
class Operation:
    command: str
    invocation: Invocation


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
                self._validate_invocation(operation.invocation, prerequisites)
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


DEFAULT = Manifest(
    platforms=(
        Platform("windows", "Windows", "-w", "--w", ("powershell", "windows-native"), (
            Operation("build", Invocation(
                ("{powershell}", "-NoProfile", "-File", "native/cmake/build-windows-game.ps1"),
                "root", ("powershell", "windows-native"))),
        )),
        Platform("macos", "macOS", "-x", "--x"),
        Platform("linux", "Linux", "-l", "--l"),
        Platform("android", "Android", "-a", "--a", ("powershell", "android-native"), (
            Operation("build", Invocation(
                ("{powershell}", "-NoProfile", "-File", "native/cmake/build-android-game.ps1"),
                "root", ("powershell", "android-native"))),
        )),
        Platform("ios", "iOS", "-i", "--i"),
        Platform("web", "Web", "-b", "--b", ("python",), (
            Operation("build", Invocation(
                ("{python}", "tools/build_browser_site.py", "--output", "web/dist"),
                "root", ("python",))),
            Operation("test", Invocation(
                ("{python}", "-m", "pytest", "web_tests"), "root", ("python", "pytest"))),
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
        Prerequisite("python", "Python interpreter"),
        Prerequisite("pytest", "Repository Python test dependencies"),
        Prerequisite("node", "Node.js test runner"),
        Prerequisite("powershell", "PowerShell script host"),
        Prerequisite("windows-native", "Windows native compiler and SDK environment"),
        Prerequisite("android-native", "Android SDK, NDK, JDK and Gradle environment"),
    ),
)
