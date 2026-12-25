"""Render a read-only plan from manifest data; never execute it."""

import json
from dataclasses import replace
from .manifest import operation_for


def render_plan(parsed, manifest, host=None):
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
        if parsed.command.id == "doctor":
            requirements = {item.id: item for item in manifest.prerequisites}
            for key in platforms[target].prerequisites:
                requirements[key] = requirements[key]
            lines.append("Requirements for " + labels[target] + ":")
            lines.extend(
                "  " + key + ": " + requirements[key].description +
                " (" + requirements[key].required + ")"
                for key in platforms[target].prerequisites
            )
            if not platforms[target].prerequisites:
                unmapped.append(labels[target])
            continue
        operation = operation_for(platforms[target], parsed.command.id, parsed.authored)
        host_blocked = operation and operation.host and host and operation.host != host
        if operation is None or operation.blocked or host_blocked:
            unmapped.append(labels[target])
        if operation is not None:
            for invocation in (*operation.preparation, operation.invocation):
                if parsed.profile_dir is not None and invocation == operation.invocation:
                    invocation = replace(invocation, argv=(
                        *invocation.argv, "--profile-dir", parsed.profile_dir))
                invocations.setdefault(invocation, []).append(target)
            if operation.blocked:
                lines.append("Blocked " + labels[target] + ": " + operation.blocked)
            if host_blocked:
                lines.append("Blocked " + labels[target] + ": requires " + operation.host + " host.")
            if operation.note:
                lines.append("Note for " + labels[target] + ": " + operation.note)
            if operation.uses_build:
                lines.append("Requires a recorded build: " + labels[target])
            if operation.qualification:
                lines.append("Release policy: " + operation.qualification)
    for suite in parsed.suites:
        invocations.setdefault(suites[suite].invocation, []).append(suite)
    lines.append("Unavailable or not mapped: " + (", ".join(unmapped) or "none"))
    lines.append("Mapped invocations (not executed):")
    if parsed.command.id == "build":
        lines.append("  Build paths are allocated under .404/builds/<unique>/<target>.")
    if parsed.authored:
        lines.append("  Authored native builds use separate provenance records.")
    if parsed.resume_build:
        lines.append("  Reuse interrupted Windows build: " + parsed.resume_build)
    for invocation, owners in invocations.items():
        lines.append("  For: " + ", ".join(owners))
        lines.append("  Working directory: " + invocation.cwd + " (repository-relative)")
        lines.append("  Argv: " + json.dumps(invocation.argv))
        if invocation.prerequisites:
            lines.append("  Prerequisites: " + ", ".join(invocation.prerequisites))
        if invocation.env:
            lines.append("  Process environment: " + json.dumps(dict(invocation.env)))
        if invocation.clean_env:
            lines.append("  Remove inherited environment prefixes: " + ", ".join(invocation.clean_env))
    if not invocations:
        lines.append("  none")
    if parsed.log is not None:
        destination = parsed.log.path or ".404/logs/<timestamp>-<command>.log"
        lines.append("Log request: " + destination)
    lines.append("No operations executed.")
    return "\n".join(lines)
