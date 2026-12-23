"""Command discovery and Gate 0 entry point."""

import sys

from .manifest import DEFAULT
from .parser import ArgumentError, parse_args
from .planning import render_plan


OPTION_HELP = {
    "--help": ("--help", "Detailed command help"),
    "--dry-run": ("--dry-run", "Preview targets and commands"),
    "--log": ("--log [file]", "Request an execution log"),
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
        mapped = any(operation.command == "build" for operation in platform.operations)
        lines.append(
            "{0}: build mapping={1}; buildable=not assessed; functional=unknown; "
            "release=unknown; host availability=not checked".format(
                platform.label, "candidate" if mapped else "not mapped"))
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
    if parsed.dry_run:
        print(render_plan(parsed, manifest), file=stdout)
        return 0
    print("404: " + parsed.command.id + " execution is not connected in Gate 0; "
          "use --dry-run to inspect the plan.", file=stderr)
    return 4
