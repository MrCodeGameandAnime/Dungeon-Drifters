"""Command discovery and the CLI entry point."""

import sys

from .manifest import DEFAULT
from .parser import ArgumentError, parse_args
from .planning import render_plan


OPTION_HELP = {
    "--help": ("--help", "Detailed command help"),
    "--dry-run": ("--dry-run", "Preview targets and commands"),
    "--log": ("--log [file]", "Request an execution log"),
    "--profile-dir": ("--profile-dir DIR", "Use an existing Windows profile directory"),
    "--authored": ("--authored", "Select the isolated authored native product configuration"),
    "--resume-build": ("--resume-build DIR", "Reuse an interrupted CLI-owned authored Windows build"),
}


def render_commands(manifest):
    return "\n".join([
        "404 Engine | Commands",
        "",
        "Usage: 404 <command> [selection...] [options...]",
        "",
        "Commands:",
        *("  {0:<10} {1}".format(item.id, item.description) for item in manifest.commands),
        "",
        "Use 404 <command> --help for command details.",
    ])


def render_command(command, manifest, overview=False):
    usage = "404 " + command.id
    if command.selects:
        usage += " <selection...>"
    usage += " [options...]"
    lines = [
        "404 Engine | " + command.id.title(),
        "",
        command.description,
        "",
        "Usage:",
        "  " + usage,
    ]
    if command.selects:
        labels = {platform.id: platform.label for platform in manifest.platforms}
        lines.extend(("", "Targets:", "  {0:<14} {1:<9} {2:<9} {3}".format(
            "Name", "Include", "Exclude", "Description")))
        for item in (*manifest.groups, *manifest.platforms):
            description = ", ".join(labels[key] for key in manifest.members(item.id))
            lines.append("  {0:<14} {1:<9} {2:<9} {3}".format(
                item.id, item.include, item.exclude or "", description))
        if command.suites:
            lines.extend(("", "Independent suites:"))
            lines.extend("  {0:<14} {1}".format(suite.id, suite.label)
                         for suite in manifest.suites)
        lines.extend((
            "",
            "Selection:",
            "  Separate selections with spaces. Groups expand to platforms.",
            "  Exclusions take precedence; duplicates are resolved once.",
            "  No platforms are implicitly included.",
        ))
        if command.max_targets == 1:
            lines.append("  Only one platform may be selected.")
    lines.extend(("", "Options:"))
    for option in command.options:
        spelling, description = OPTION_HELP[option]
        lines.append("  {0:<16} {1}".format(spelling, description))
    if command.selects and manifest.groups:
        group = manifest.groups[0]
        if command.max_targets is None:
            lines.extend(("", "Example:", "  404 " + command.id + " " + group.id +
                          " --dry-run"))
    lines.extend(("", "Detailed help: 404 " + command.id + " --help"))
    if overview:
        lines.append("No " + command.id + " executed.")
    return "\n".join(lines)


def render_targets(manifest):
    lines = ["404 Engine | Targets", "",
             "Build mappings are candidates, not qualification evidence."]
    for platform in manifest.platforms:
        operation = next((op for op in platform.operations if op.command == "build"), None)
        mapping = "not mapped" if operation is None else ("blocked" if operation.blocked else "mapped")
        lines.append(
            "{0}: build mapping={1}; buildable=not assessed; functional=unknown; "
            "release=unknown; host availability=not checked".format(
                platform.label, mapping))
    return "\n".join(lines)


def main(argv=None, *, manifest=DEFAULT, stdout=None, stderr=None):
    stdout = stdout if stdout is not None else sys.stdout
    stderr = stderr if stderr is not None else sys.stderr
    try:
        parsed = parse_args(sys.argv[1:] if argv is None else argv, manifest)
    except ArgumentError as error:
        print("404: " + str(error), file=stderr)
        return 2
    if parsed.command is None:
        print(render_commands(manifest), file=stdout)
        return 0
    if parsed.help:
        print(render_command(parsed.command, manifest), file=stdout)
        return 0
    if not parsed.command.selects:
        print(render_targets(manifest), file=stdout)
        return 0
    if not parsed.requested:
        print(render_command(parsed.command, manifest, overview=True), file=stdout)
        return 0
    from .context import Workspace
    from .diagnostics import Inspector, report_checks
    from .execution import Runner
    from .logs import LogSession
    from .setup import setup_targets

    workspace = Workspace.current()
    log = None
    status = 5

    def emit(message):
        print(message, file=stdout, flush=True)
        if log:
            log.write("console", message)

    try:
        if parsed.log is not None:
            log = LogSession.open(parsed.log, parsed.command.id, workspace, emit)
            log.write("requested", ", ".join(parsed.requested))
            log.write("resolved", ", ".join(parsed.resolution.targets))
        if parsed.dry_run:
            output = render_plan(parsed, manifest, workspace.host)
            emit(output)
            if log:
                log.write("plan", output)
            status = 0
        elif parsed.command.id == "doctor":
            status = report_checks(parsed.resolution.targets, manifest,
                                   Inspector(workspace, manifest=manifest, log=log), emit)
        elif parsed.command.id == "setup":
            status = setup_targets(parsed.resolution.targets, manifest, workspace,
                                   Inspector(workspace, manifest=manifest, log=log),
                                   Runner(workspace, emit, log), emit)
        elif parsed.command.id == "build":
            from .orchestration import build_targets
            status = build_targets(parsed.resolution.targets, manifest, workspace,
                                   Inspector(workspace, manifest=manifest, log=log),
                                   Runner(workspace, emit, log), emit, authored=parsed.authored,
                                   resume_build=parsed.resume_build)
        elif parsed.command.id in ("test", "run"):
            from .orchestration import execute_selected
            status = execute_selected(parsed.command.id, parsed.resolution.targets, parsed.suites,
                                      manifest, workspace, Inspector(workspace, manifest=manifest, log=log),
                                      Runner(workspace, emit, log), emit,
                                      profile_dir=parsed.profile_dir, authored=parsed.authored)
        elif parsed.command.id == "release":
            from .orchestration import release_targets
            status = release_targets(parsed.resolution.targets, manifest, workspace,
                                     Inspector(workspace, manifest=manifest, log=log),
                                     Runner(workspace, emit, log), emit)
        else:
            print("404: " + parsed.command.id + " execution is not connected yet; "
                  "use --dry-run to inspect the plan.", file=stderr)
            status = 4
    except (OSError, ValueError, KeyError) as error:
        print("404: " + str(error), file=stderr)
        status = 5
    finally:
        if log:
            log.finish(status)
    return status
