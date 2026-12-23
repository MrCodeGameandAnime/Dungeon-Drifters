"""Target-scoped orchestration for existing invocations."""

import re

from .artifacts import ArtifactStore
from .execution import summarize
from .logs import source_info


def operation_for(platform, command):
    return next((item for item in platform.operations if item.command == command), None)


def check_operation(operation, workspace, inspector, emit):
    if operation is None:
        return 4, "operation not mapped", ()
    if operation.blocked:
        return 4, operation.blocked, ()
    if operation.host and operation.host != workspace.host:
        return 4, "requires " + operation.host + " host", ()
    keys = dict.fromkeys(
        key for invocation in (*operation.preparation, operation.invocation)
        for key in invocation.prerequisites
    )
    checks = tuple(inspector.check(key) for key in keys)
    for check in checks:
        if check.status != "pass":
            emit("{0}: {1}; required={2}; detected={3}".format(
                check.id, check.status, check.required, check.detected))
            emit("  " + check.remediation)
    if any(check.status == "unavailable" for check in checks):
        return 4, "prerequisite inspection unavailable", checks
    if any(check.status != "pass" for check in checks):
        return 3, "missing or mismatched prerequisites", checks
    return 0, "ready", checks


def build_targets(targets, manifest, workspace, inspector, runner, emit, *,
                  store=None, source=source_info):
    workspace.validate_state()
    store = store if store is not None else ArtifactStore(workspace)
    platforms = {item.id: item for item in manifest.platforms}
    outcomes = {}
    for target in targets:
        operation = operation_for(platforms[target], "build")
        code, detail, checks = check_operation(operation, workspace, inspector, emit)
        if code:
            outcomes[target] = (code, detail)
            continue
        before = source(workspace.repo)
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", before[0]) or before[1] not in ("clean", "dirty"):
            outcomes[target] = (3, "source provenance unavailable")
            continue
        try:
            locations = store.allocate(target)
            failed = False
            for invocation in (*operation.preparation, operation.invocation):
                code = runner.run(invocation, locations)
                if code:
                    outcomes[target] = (5, "command failed with exit " + str(code))
                    failed = True
                    break
            if failed:
                continue
            after = source(workspace.repo)
            if after != before:
                outcomes[target] = (5, "source changed or became unavailable during build")
                continue
            record = store.record(target, locations, operation, before, checks)
            for path, digest in record["artifacts"].items():
                emit("Artifact: " + path + " SHA-256 " + digest)
            outcomes[target] = (0, "built; provenance recorded")
        except (OSError, ValueError, KeyError) as error:
            outcomes[target] = (5, "build record failed: " + str(error))
    return summarize(outcomes, emit)
