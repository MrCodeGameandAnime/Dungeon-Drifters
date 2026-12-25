"""Authoritative CLI vocabulary and repository invocation mapping."""

from dataclasses import dataclass, replace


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
    clean_env: tuple[str, ...] = ()


@dataclass(frozen=True)
class Operation:
    command: str
    invocation: Invocation
    preparation: tuple[Invocation, ...] = ()
    artifacts: tuple[str, ...] = ()
    host: str | None = None
    blocked: str | None = None
    note: str = ""
    requirements: tuple[str, ...] = ()
    configuration: str = "default"
    uses_build: bool = False
    qualification: str | None = None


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
class ReleasePolicy:
    id: str
    tag: str
    repository: str
    ci_workflow: str
    ci_jobs: tuple[str, ...]
    export_workflow: str
    branch: str
    export_job: str
    export_steps: tuple[str, ...]


@dataclass(frozen=True)
class Manifest:
    platforms: tuple[Platform, ...]
    groups: tuple[Group, ...]
    commands: tuple[Command, ...]
    suites: tuple[Suite, ...]
    prerequisites: tuple[Prerequisite, ...]
    release_policies: tuple[ReleasePolicy, ...] = ()

    def __post_init__(self):
        platform_ids = {item.id for item in self.platforms}
        commands = {item.id for item in self.commands}
        prerequisites = {item.id for item in self.prerequisites}
        policies = {item.id for item in self.release_policies}
        if len(policies) != len(self.release_policies):
            raise ValueError("Duplicate release policy ID")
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
                if not set(operation.requirements) <= prerequisites:
                    raise ValueError("Unknown operation prerequisite for " + platform.id)
                if operation.qualification and operation.qualification not in policies:
                    raise ValueError("Unknown release policy for " + platform.id)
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
GAMEPLAY_TEST = Invocation(
    ("{python}", "-m", "pytest", "tests"), "root", ("python", "pytest"),
)
STAGE_GAME = Invocation(
    ("{python}", "-B", "native/tools/package_game.py", "--output", "{data}"),
    "root", ("python", "git", "ffmpeg", "node", "native-vendor"),
)
COMPILE_AUTHORED = Invocation(
    ("{python}", "-B", "tools/build_presentation.py", "--output", "{presentation}", "--scope", "approach"),
    "root", ("python", "node"),
)
ANDROID_COMPILE_AUTHORED = replace(COMPILE_AUTHORED, argv=(
    "{python}", "-B", "{android_project}/../tools/build_presentation.py",
    "--output", "{presentation}", "--scope", "approach"), clean_env=("PYTHON", "GIT_"))
RELEASE_BLOCK = "The existing V1.0 release policy does not qualify native packages."
VENV_CREATE = Invocation(
    ("{bootstrap_python}", "-m", "venv", "{venv}"), "root", ("python",),
)
VENV_DEPS = Invocation(
    ("{venv_python}", "-m", "pip", "--isolated", "--require-virtualenv", "install",
     "--no-user", "--prefix", "{venv}", "-r", "requirements-dev.txt"),
    "root", ("python",),
)
BOOTSTRAP_MICRO = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File", "native/cmake/bootstrap-windows.ps1"),
    "root", ("powershell", "git"),
)
BOOTSTRAP_SDL = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File", "native/cmake/bootstrap-sdl3.ps1"),
    "root", ("powershell",),
)
BOOTSTRAP_ART = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File", "native/cmake/bootstrap-presentation.ps1"),
    "root", ("powershell",),
)
GENERATE_WINDOWS_EMBED = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File",
     "tools/cli404/windows-embed.ps1", "-Make", "{native_make}"),
    "root", ("powershell", "git", "windows-native", "native-make", "native-vendor"),
    (("PATH", "{native_make_bin};{git_tools};{python_bin};{windows_clang_bin};{path}"),),
)
ANDROID_BOOTSTRAP_MICRO = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File",
     "{android_inputs_native}/cmake/bootstrap-windows.ps1"), "root", ("powershell", "git"),
)
ANDROID_BOOTSTRAP_SDL = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File",
     "{android_inputs_native}/cmake/bootstrap-sdl3.ps1"), "root", ("powershell",),
)
ANDROID_BOOTSTRAP_ART = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File",
     "{android_inputs_native}/cmake/bootstrap-presentation.ps1"), "root", ("powershell",),
)
ANDROID_PROJECT_SDL = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File",
     "{android_project}/cmake/bootstrap-sdl3.ps1"), "root", ("powershell",),
)
ANDROID_PROJECT_VENV = Invocation(
    ("{bootstrap_python}", "-B", "-m", "venv", "--without-pip", "{android_project}/out/venv"),
    "root", ("python",), clean_env=("PYTHON",),
)
ANDROID_STAGE = Invocation(
    ("{python}", "-B", "{android_project}/tools/package_game.py", "--output", "{data}"),
    "root", ("python", "ffmpeg", "node"), clean_env=("PYTHON", "GIT_"),
)
ANDROID_BUILD = Invocation(
    ("{powershell}", "-NoProfile", "-NonInteractive", "-File",
     "{android_project}/cmake/build-android-game.ps1", "-Sdk", "{android_sdk}",
     "-Java", "{android_java}", "-Gradle", "{android_gradle}",
     "-GradleUserHome", "{android_gradle_home}", "-Data", "{data}"),
    "root", ("powershell", "git", "android-native", "android-vendor", "android-make"),
    (("ANDROID_USER_HOME", "{android_user_home}"), ("GIT_OPTIONAL_LOCKS", "0"),
     ("JAVA_TOOL_OPTIONS", '-Duser.home="{android_user_home}" -Djava.io.tmpdir="{android_temp}"'),
     ("GRADLE_OPTS", "-Dorg.gradle.daemon=false -Dorg.gradle.workers.max=2"),
     ("CMAKE_BUILD_PARALLEL_LEVEL", "2"),
     ("TEMP", "{android_temp}"), ("TMP", "{android_temp}"),
     ("PYTHONDONTWRITEBYTECODE", "1")),
    ("GIT_", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "JAVA_OPTS", "_JAVA_OPTIONS",
     "GRADLE_", "ANDROID_", "ORG_GRADLE_PROJECT_", "PYTHON"),
)
MICROPYTHON_REVISION = "0fd6c573ea815774668bbb16b8e197c8822368b2"
NATIVE_FILES = (
    ("native/out/tools/msys-make/usr/bin/make.exe",
     "91b7e155590d59db22e5eb0a3ffeec6350149f70f9ed2c242d133e584eb72fee"),
    ("native/out/vendor/SDL3-3.4.22.tar.gz",
     "60311d7eb782ba4db8dcf29c01c25e04071973a464a31dd96016dcdbE3EC9427".lower()),
    ("native/out/vendor/json.hpp",
     "aaf127c04cb31c406e5b04a63f1ae89369fccde6d8fa7cdda1ed4f32dfc5de63"),
    ("native/out/vendor/stb_truetype.h",
     "428cfe93520f2aed5e413a220b0db5bba5b17e2ebe5a64e4a8efa9eeeb67ec5f"),
    ("native/out/vendor/NotoSans-Regular.ttf",
     "b85c38ecea8a7cfb39c24e395a4007474fa5a4fc864f6ee33309eb4948d232d5"),
    ("native/out/vendor/Noto-LICENSE.txt",
     "0dab92d0544f7b233403f14b84a663bdbfa746982eda629e7f4f9ffe1b036feb"),
)


DEFAULT = Manifest(
    platforms=(
        Platform("windows", "Windows", "-w", "--w", (
            "python", "powershell", "git", "ffmpeg", "node", "windows-native",
            "native-vendor", "native-make", "windows-embed", "ctest"), (
            Operation("setup", GENERATE_WINDOWS_EMBED,
                preparation=(VENV_CREATE, VENV_DEPS, BOOTSTRAP_MICRO, BOOTSTRAP_SDL, BOOTSTRAP_ART),
                host="windows", note="Only missing repository-local inputs and tables are prepared.",
                requirements=("python", "powershell", "git", "ffmpeg", "node", "windows-native")),
            Operation("build", Invocation(
                ("{powershell}", "-NoProfile", "-File", "native/cmake/build-windows-game.ps1",
                 "-Build", "{windows_build}", "-Data", "{data}", "-Python", "{python}"),
                "root", ("powershell", "windows-native", "windows-embed")),
                preparation=(STAGE_GAME,),
                artifacts=("{windows_build}/DungeonDrifters.exe", "{data}/game-manifest.json", "{data}"),
                host="windows", configuration="Release"),
            Operation("test", Invocation(
                ("{ctest}", "--test-dir", "{windows_build}", "-C", "Release",
                 "--no-tests=error", "--output-on-failure"),
                "root", ("ctest",)),
                preparation=(GAMEPLAY_TEST, NATIVE_TEST), host="windows", uses_build=True,
                note="CTest requires a previously built CLI Windows target."),
            Operation("run", Invocation(
                ("{windows_build}/DungeonDrifters.exe", "--data", "{data}"), "root"),
                host="windows", uses_build=True, note="Requires a previously built CLI Windows target."),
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
            "python", "powershell", "git", "ffmpeg", "node", "android-native",
            "android-vendor", "android-make"), (
            Operation("setup", ANDROID_BOOTSTRAP_ART,
                preparation=(VENV_CREATE, VENV_DEPS, ANDROID_BOOTSTRAP_MICRO, ANDROID_BOOTSTRAP_SDL),
                host="windows", note="Pinned inputs use a private CLI cache when needed.",
                requirements=("python", "powershell", "git", "ffmpeg", "node", "android-native")),
            Operation("build", ANDROID_BUILD,
                preparation=(ANDROID_PROJECT_SDL, ANDROID_PROJECT_VENV, ANDROID_STAGE),
                artifacts=("{android_apk}", "{data}/game-manifest.json", "{data}"),
                host="windows", configuration="Android debug arm64-v8a and x86_64"),
            Operation("test", NATIVE_TEST, preparation=(GAMEPLAY_TEST,),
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
            Operation("setup", VENV_DEPS, preparation=(VENV_CREATE,),
                note="Creates or reuses the repository-local Python environment.",
                requirements=("python",)),
            Operation("build", Invocation(
                ("{python}", "tools/build_browser_site.py", "--output", "{web_site}"),
                "root", ("python",), (("DD_KEEP_PREVIEWS", "1"),)),
                artifacts=("{web_site}/index.html", "{web_site}/game/dd_runtime.zip", "{web_site}"),
                configuration="browser site"),
            Operation("test", Invocation(
                ("{python}", "-m", "pytest", "web_tests"), "root", ("python", "pytest")),
                preparation=(GAMEPLAY_TEST,),
                note="Python browser contracts; Playwright smoke remains a separate qualification."),
            Operation("run", Invocation(
                ("{python}", "-m", "http.server", "8765", "--bind", "127.0.0.1",
                 "--directory", "{web_site}"), "root", ("python",)),
                uses_build=True,
                note="Serves a previously built CLI site on localhost; does not open a browser."),
            Operation("release", Invocation(
                ("{python}", "tools/build_pages_site.py", "--output", "{pages_site}"),
                "root", ("python",), (("DD_KEEP_PREVIEWS", "1"),)),
                artifacts=("{pages_site}/index.html", "{pages_site}"),
                qualification="m9-v1.0", configuration="V1.0 Pages"),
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
        Command("build", "Build selected platforms.",
                options=("--help", "--dry-run", "--log", "--authored", "--resume-build")),
        Command("test", "Run selected platform or independent test suites.", suites=True),
        Command("run", "Launch an existing built target.",
                options=("--help", "--dry-run", "--log", "--profile-dir", "--authored"), max_targets=1),
        Command("release", "Enforce release qualification and produce artifacts."),
    ),
    suites=(
        Suite("gameplay", "Python gameplay tests", GAMEPLAY_TEST),
        Suite("pipeline", "Independent resource pipeline tests", Invocation(
            ("node", "tests_resource_pipeline/run.mjs"), "root", ("node",))),
    ),
    prerequisites=(
        Prerequisite("python", "Project Python interpreter", "3.14.x",
                     "Install the project Python version in a user-controlled location."),
        Prerequisite("pytest", "Repository Python test dependencies"),
        Prerequisite("node", "Node.js formation extraction and resource tests", "24.x", "Install Node.js 24 on your PATH."),
        Prerequisite("android-product", "Android APK identity and signature tools", "Build tools 35.0.0",
                     "Install Android SDK Build Tools 35.0.0, including apksigner."),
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
        Prerequisite("native-make", "Repository-local GNU Make for embed generation", "SHA-256 pinned",
                     "Use native/cmake/bootstrap-windows.ps1 for the pinned Make package."),
        Prerequisite("android-vendor", "Pinned Android build inputs", "MicroPython 0fd6c573; SDL3 3.4.22",
                     "Run 404 setup android to prepare a private CLI input cache."),
        Prerequisite("android-make", "Pinned Android embed Make", "SHA-256 pinned",
                     "Run 404 setup android to prepare a private CLI input cache."),
        Prerequisite("windows-embed", "Generated Windows MicroPython embed tables",
                     remediation="Follow the generate-embed step in native/GAME.md."),
        Prerequisite("android-embed", "Generated Android MicroPython embed tables",
                     remediation="Follow the Android generation steps in native/GAME.md."),
    ),
    release_policies=(
        ReleasePolicy("m9-v1.0", "v1.0", "MrCodeGameandAnime/Dungeon-Drifters",
                      "tests.yml", ("Tests", "Graphics", "Profile Service (PostgreSQL)"),
                      "onboarding-export.yml", "dungeon",
                      "Publish the rolling engine snapshot",
                      ("Build and validate engine ZIP", "Publish the rolling prerelease ZIP")),
    ),
)


def operation_for(platform, command, authored=False):
    operation = next((item for item in platform.operations if item.command == command), None)
    if not authored or operation is None or command != "build":
        return operation
    if platform.id not in ("windows", "android"):
        raise ValueError("Authored builds require Windows or Android")
    if platform.id == "windows":
        stage = replace(STAGE_GAME, argv=(*STAGE_GAME.argv, "--authored-presentation", "{presentation}"))
        preparation = (COMPILE_AUTHORED, stage)
        artifacts = (*operation.artifacts, "{windows_build}/CMakeCache.txt")
        configuration = "authored Windows Release; resource=off"
    else:
        stage = replace(ANDROID_STAGE, argv=(*ANDROID_STAGE.argv, "--authored-presentation", "{presentation}"))
        preparation = (*operation.preparation[:-1], ANDROID_COMPILE_AUTHORED, stage)
        artifacts = operation.artifacts
        configuration = "authored Android debug; resource=off; arm64-v8a and x86_64"
    extra = ("-AuthoredPresentation", "-Parallel", "2") if platform.id == "windows" else ("-AuthoredPresentation",)
    invocation = replace(operation.invocation, argv=(*operation.invocation.argv, *extra))
    return replace(operation, preparation=preparation, invocation=invocation,
                   artifacts=artifacts, configuration=configuration,
                   requirements=("android-product",) if platform.id == "android" else ())
