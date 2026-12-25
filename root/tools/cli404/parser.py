"""Parse selections and options without invoking external tools."""

from dataclasses import dataclass

from .manifest import DEFAULT, Command, Manifest


class ArgumentError(ValueError):
    pass


@dataclass(frozen=True)
class Resolution:
    requested: tuple[str, ...] = ()
    groups: tuple[tuple[str, tuple[str, ...]], ...] = ()
    excluded: tuple[str, ...] = ()
    targets: tuple[str, ...] = ()


@dataclass(frozen=True)
class LogRequest:
    # None requests the future automatic log destination.
    path: str | None = None


@dataclass(frozen=True)
class Parsed:
    command: Command | None
    requested: tuple[str, ...]
    resolution: Resolution
    suites: tuple[str, ...]
    help: bool = False
    dry_run: bool = False
    log: LogRequest | None = None
    profile_dir: str | None = None
    authored: bool = False
    resume_build: str | None = None


def resolve_targets(selections, manifest=DEFAULT):
    selections = tuple(selections)
    index = manifest.selection_index()
    group_ids = {group.id for group in manifest.groups}
    included, excluded, groups = set(), set(), []
    for token in selections:
        if token not in index:
            raise ArgumentError("Unknown target: " + token)
        selection_id, is_exclusion = index[token]
        members = manifest.members(selection_id)
        if selection_id in group_ids and (token, members) not in groups:
            groups.append((token, members))
        (excluded if is_exclusion else included).update(members)

    # Manifest platform order is the single display and execution order.
    order = tuple(platform.id for platform in manifest.platforms)
    return Resolution(
        tuple(selections), tuple(groups),
        tuple(target for target in order if target in excluded),
        tuple(target for target in order if target in included - excluded),
    )


def parse_args(argv, manifest: Manifest = DEFAULT):
    argv = tuple(argv)
    if not argv or argv == ("--help",):
        return Parsed(None, (), Resolution(), (), help=True)
    commands = {command.id: command for command in manifest.commands}
    command = commands.get(argv[0])
    if command is None:
        raise ArgumentError("Unknown command: " + argv[0])

    targets = manifest.selection_index()
    suites = {suite.id for suite in manifest.suites} if command.suites else set()
    requested, selections, selected_suites = [], [], set()
    seen = set()
    log = None
    profile_dir = None
    resume_build = None
    i = 1
    while i < len(argv):
        token = argv[i]
        if token in targets or token in suites:
            if not command.selects:
                raise ArgumentError(command.id + " does not accept selections")
            requested.append(token)
            if token in targets:
                selections.append(token)
            else:
                selected_suites.add(token)
        elif token.startswith("-"):
            option = ("--resume-build" if token.startswith("--resume-build=") else
                      "--log" if token.startswith("--log=") else
                      "--profile-dir" if token.startswith("--profile-dir=") else token)
            if option not in command.options:
                raise ArgumentError("Unknown option for " + command.id + ": " + token)
            if option in seen:
                raise ArgumentError("Repeated option: " + option)
            seen.add(option)
            if option == "--log":
                path = None
                if token.startswith("--log="):
                    path = token[len("--log="):]
                    if not path:
                        raise ArgumentError("--log requires a nonempty destination after =")
                elif i + 1 < len(argv):
                    following = argv[i + 1]
                    # Selections and options always retain their own meaning.
                    if (following and not following.startswith("-") and
                            following not in targets and following not in suites):
                        path = following
                        i += 1
                log = LogRequest(path)
            elif option in ("--profile-dir", "--resume-build"):
                if token.startswith("--profile-dir="):
                    value = token[len("--profile-dir="):]
                elif token.startswith("--resume-build="):
                    value = token[len("--resume-build="):]
                elif i + 1 < len(argv) and not argv[i + 1].startswith("-"):
                    i += 1
                    value = argv[i]
                else:
                    value = None
                if not value:
                    raise ArgumentError(option + " requires a directory")
                if option == "--profile-dir":
                    profile_dir = value
                else:
                    resume_build = value
        else:
            raise ArgumentError("Unknown target: " + token)
        i += 1

    resolution = resolve_targets(selections, manifest)
    if selections and not resolution.targets:
        raise ArgumentError("Selection resolves to no platforms")
    if command.max_targets is not None and len(resolution.targets) > command.max_targets:
        raise ArgumentError(command.id + " accepts only one platform")
    if profile_dir is not None and (command.id != "run" or resolution.targets != ("windows",)):
        raise ArgumentError("--profile-dir requires the Windows run target")
    if "--authored" in seen and resolution.targets:
        allowed = {"windows", "android"} if command.id == "build" else {"windows"}
        if not set(resolution.targets) <= allowed:
            raise ArgumentError("--authored requires Windows or Android build, or Windows run")
    if resume_build and (command.id != "build" or "--authored" not in seen or
                         resolution.targets != ("windows",)):
        raise ArgumentError("--resume-build requires an authored Windows build")
    return Parsed(
        command, tuple(requested), resolution,
        tuple(suite.id for suite in manifest.suites if suite.id in selected_suites),
        "--help" in seen, "--dry-run" in seen, log, profile_dir, "--authored" in seen, resume_build,
    )
