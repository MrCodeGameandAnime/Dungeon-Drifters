"""Render a read-only plan from manifest data; never execute it."""

import json


def render_plan(parsed, manifest):
    resolution = parsed.resolution
    labels = {platform.id: platform.label for platform in manifest.platforms}
    platforms = {platform.id: platform for platform in manifest.platforms}
    suites = {suite.id: suite for suite in manifest.suites}
    lines = [
        "404 Engine | " + parsed.command.id.title() + " dry run",
        "Requested selections: " + (", ".join(parsed.requested) or "none"),
        "Expanded groups:",
    ]
    lines.extend(
        "  " + token + " -> " + (", ".join(labels[key] for key in members) or "none")
        for token, members in resolution.groups
    )
    if not resolution.groups:
        lines.append("  none")
    lines.append("Applied exclusions: " + (
        ", ".join(labels[key] for key in resolution.excluded) or "none"))
    lines.append("Resolved targets: " + (
        ", ".join(labels[key] for key in resolution.targets) or "none"))
    if parsed.suites:
        lines.append("Independent suites: " + ", ".join(parsed.suites))

    invocations, unmapped = {}, []
    for target in resolution.targets:
        operation = next(
            (item for item in platforms[target].operations if item.command == parsed.command.id),
            None,
        )
        if operation is None:
            unmapped.append(labels[target])
        else:
            invocations.setdefault(operation.invocation, []).append(target)
    for suite in parsed.suites:
        invocations.setdefault(suites[suite].invocation, []).append(suite)
    lines.append("Unavailable or not mapped: " + (", ".join(unmapped) or "none"))
    lines.append("Planned invocations (candidates only; Gate 1 verification required):")
    for invocation, owners in invocations.items():
        lines.append("  For: " + ", ".join(owners))
        lines.append("  Working directory: " + invocation.cwd + " (repository-relative)")
        lines.append("  Argv: " + json.dumps(invocation.argv))
        if invocation.prerequisites:
            lines.append("  Prerequisites: " + ", ".join(invocation.prerequisites))
    if not invocations:
        lines.append("  none")
    if parsed.log is not None:
        destination = parsed.log.path or ".404/logs/<timestamp>-<command>.log"
        lines.append("Log request: " + destination + " (not created; Gate 2)")
    lines.append("No operations executed.")
    return "\n".join(lines)
