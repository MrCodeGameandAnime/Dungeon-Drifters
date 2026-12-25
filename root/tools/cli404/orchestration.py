"""Target-scoped orchestration for existing invocations."""

import re
from dataclasses import replace
from string import Formatter

from .android import collect_android, prepare_android, verify_android
from .artifacts import ArtifactStore
from .context import caller_path
from .execution import summarize
from .logs import source_info
from .manifest import Operation, operation_for
from .qualification import verify_release


def check_operation(operation, workspace, inspector, emit):
    if operation is None:
        return 4, "operation not mapped", ()
    if operation.blocked:
        return 4, operation.blocked, ()
    if operation.host and operation.host != workspace.host:
        return 4, "requires " + operation.host + " host", ()
    keys = dict.fromkeys((*operation.requirements, *(
        key for invocation in (*operation.preparation, operation.invocation)
        for key in invocation.prerequisites
    )))
    return check_requirements(keys, inspector, emit)


def check_requirements(keys, inspector, emit):
    checks = tuple(inspector.check(key) for key in dict.fromkeys(keys))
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


def _produce(command, targets, manifest, workspace, inspector, runner, emit, *,
             store=None, source=source_info, qualifier=verify_release, authored=False, resume_build=None):
    workspace.validate_state()
    store = store if store is not None else ArtifactStore(workspace)
    platforms = {item.id: item for item in manifest.platforms}
    outcomes = {}
    for target in targets:
        operation = operation_for(platforms[target], command, authored)
        record_target = target + "-authored" if authored else target
        code, detail, checks = check_operation(operation, workspace, inspector, emit)
        if code:
            outcomes[target] = (code, detail)
            continue
        before = source(workspace.repo)
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", before[0]) or before[1] not in ("clean", "dirty"):
            outcomes[target] = (3, "source provenance unavailable")
            continue
        if command == "release":
            policy = next((item for item in manifest.release_policies
                           if item.id == operation.qualification), None)
            if policy is None:
                outcomes[target] = (4, "no release qualification policy")
                continue
            allowed, reason = qualifier(policy, before)
            emit("Release qualification: " + reason)
            if not allowed:
                outcomes[target] = (4, "release qualification not satisfied")
                continue
        try:
            snapshot = None
            if authored and target == "windows":
                from .product import windows_snapshot
                snapshot = windows_snapshot(workspace)
            locations = store.allocate(record_target)
            if resume_build:
                from .product import resume_windows_build
                if not authored or target != "windows" or len(targets) != 1:
                    raise ValueError("Resume requires one authored Windows build")
                locations["windows_build"] = str(resume_windows_build(workspace, resume_build))
            inputs = (prepare_android(workspace, locations, operation)
                      if target == "android" and command == "build" else None)
            failed = False
            for invocation in (*operation.preparation, operation.invocation):
                code = runner.run(invocation, locations)
                if code:
                    outcomes[target] = (5, "command failed with exit " + str(code))
                    failed = True
                    break
            if failed:
                continue
            if inputs is not None:
                verify_android(workspace, inputs, operation)
                collect_android(locations, authored=authored)
            after = source(workspace.repo)
            if after != before:
                outcomes[target] = (5, "source changed or became unavailable during build")
                continue
            if authored:
                from .product import verify_product_build, windows_snapshot
                if snapshot is not None and windows_snapshot(workspace) != snapshot:
                    raise ValueError("Windows source inputs changed during build")
                product = verify_product_build(target, locations, workspace, snapshot)
            else:
                product = None
            record = store.record(record_target, locations, operation, before, checks,
                                  kind=command, inputs=inputs, product=product)
            for path, digest in record["artifacts"].items():
                emit("Artifact: " + path + " SHA-256 " + digest)
            outcomes[target] = (0, command + " completed; provenance recorded")
        except (OSError, ValueError, KeyError) as error:
            outcomes[target] = (5, "build record failed: " + str(error))
    return summarize(outcomes, emit)


def build_targets(targets, manifest, workspace, inspector, runner, emit, **kwargs):
    return _produce("build", targets, manifest, workspace, inspector, runner, emit, **kwargs)


def release_targets(targets, manifest, workspace, inspector, runner, emit, **kwargs):
    return _produce("release", targets, manifest, workspace, inspector, runner, emit, **kwargs)


def _invocation_key(invocation, bindings):
    fields = {field for value in (*invocation.argv, *(v for _, v in invocation.env))
              for _, field, _, _ in Formatter().parse(value) if field in bindings}
    return invocation, tuple((field, bindings[field]) for field in sorted(fields))


def execute_selected(command, targets, suites, manifest, workspace, inspector, runner, emit, *,
                     store=None, profile_dir=None, authored=False):
    profile = None
    if profile_dir is not None:
        if command != "run" or tuple(targets) != ("windows",):
            raise ValueError("Profile directory requires the Windows run target")
        profile = caller_path(profile_dir)
        if not profile.is_dir():
            emit("Profile directory does not exist: " + str(profile))
            return 3
    store = store if store is not None else ArtifactStore(workspace)
    platforms = {item.id: item for item in manifest.platforms}
    suite_map = {item.id: item for item in manifest.suites}
    outcomes, completed = {}, {}

    def execute(invocations, bindings):
        for invocation in invocations:
            key = _invocation_key(invocation, bindings)
            if key not in completed:
                completed[key] = runner.run(invocation, bindings)
            if completed[key]:
                return 5, "command failed with exit " + str(completed[key])
        return 0, command + " completed"

    for target in targets:
        operation = operation_for(platforms[target], command, authored)
        code, detail, _ = check_operation(operation, workspace, inspector, emit)
        if code:
            outcomes[target] = (code, detail)
            continue
        bindings = {}
        if operation.uses_build:
            try:
                record = store.load(target + "-authored" if authored else target)
                bindings = store.bindings(record)
                emit("Using " + target + " build from " + record["source_sha"])
            except (OSError, ValueError, KeyError) as error:
                outcomes[target] = (4, str(error))
                continue
        if operation.note:
            emit("Note for " + target + ": " + operation.note)
        invocation = operation.invocation
        if profile is not None:
            bindings = {**bindings, "profile_dir": str(profile)}
            invocation = replace(invocation, argv=(*invocation.argv, "--profile-dir", "{profile_dir}"))
        outcomes[target] = execute((*operation.preparation, invocation), bindings)

    for suite in suites:
        invocation = suite_map[suite].invocation
        code, detail, _ = check_operation(Operation("test", invocation), workspace, inspector, emit)
        outcomes[suite] = (code, detail) if code else execute((invocation,), {})
    return summarize(outcomes, emit)
