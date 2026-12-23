"""Explicit, idempotent repository-local setup. Never install system tools."""

from .android import copy_file
from .diagnostics import file_hash
from .execution import summarize
from .manifest import (
    ANDROID_BOOTSTRAP_ART, ANDROID_BOOTSTRAP_MICRO, ANDROID_BOOTSTRAP_SDL,
    BOOTSTRAP_ART, BOOTSTRAP_MICRO, BOOTSTRAP_SDL, GENERATE_WINDOWS_EMBED, VENV_CREATE, VENV_DEPS,
)


def _python_environment(workspace, inspector, runner, emit):
    if workspace.venv.exists() and not workspace.venv_python.is_file():
        emit("Existing local environment is incomplete; inspect it manually.")
        return 3
    if not workspace.venv.exists():
        if runner.run(VENV_CREATE):
            return 5
        inspector.clear()
    if not workspace.venv_python.is_file():
        emit("The local interpreter was not created.")
        return 3
    python = inspector.check("python")
    if python.status != "pass":
        emit("Local Python: " + python.detected + ". " + python.remediation)
        return 3
    pytest = inspector.check("pytest")
    if pytest.status == "missing":
        if runner.run(VENV_DEPS):
            return 5
        inspector.clear()
        pytest = inspector.check("pytest")
    if pytest.status != "pass":
        emit("Local pytest: " + pytest.detected)
        return 3
    return 0


def _native_inputs(inspector, runner, emit):
    checks = [inspector.check(key) for key in ("native-vendor", "native-make")]
    if all(check.status == "pass" for check in checks):
        return 0
    if any(check.status not in ("pass", "missing") for check in checks):
        emit("Native inputs require manual repair: " + "; ".join(
            check.detected for check in checks if check.status not in ("pass", "missing")))
        return 3
    for invocation in (BOOTSTRAP_MICRO, BOOTSTRAP_SDL, BOOTSTRAP_ART):
        if runner.run(invocation):
            return 5
    inspector.clear()
    checks = [inspector.check(key) for key in ("native-vendor", "native-make")]
    if any(check.status != "pass" for check in checks):
        emit("Native input verification failed: " + "; ".join(
            check.detected for check in checks if check.status != "pass"))
        return 3
    return 0


def _windows_embed(inspector, runner, emit):
    check = inspector.check("windows-embed")
    if check.status == "pass":
        return 0
    if check.status != "missing":
        emit("Windows embed tables require manual repair: " + check.detected)
        return 3
    if runner.run(GENERATE_WINDOWS_EMBED):
        return 5
    inspector.clear()
    check = inspector.check("windows-embed")
    if check.status != "pass":
        emit("Windows embed generation did not produce the required tables: " + check.detected)
        return 3
    return 0


def _android_inputs(workspace, inspector, runner, emit):
    checks = [inspector.check(key) for key in ("android-vendor", "android-make")]
    if all(check.status == "pass" for check in checks):
        return 0
    if any(check.status not in ("pass", "missing") for check in checks):
        emit("Android inputs require manual repair: " + "; ".join(
            check.detected for check in checks if check.status not in ("pass", "missing")))
        return 3
    cache = workspace.android_cache
    if not cache.exists():
        cache.mkdir(parents=True, exist_ok=False)
        for name in ("bootstrap-windows.ps1", "bootstrap-sdl3.ps1", "bootstrap-presentation.ps1"):
            copy_file(workspace.root / "native/cmake" / name, cache / "cmake" / name)
        inspector.clear()
    else:
        for name in ("bootstrap-windows.ps1", "bootstrap-sdl3.ps1", "bootstrap-presentation.ps1"):
            original = workspace.root / "native/cmake" / name
            local = cache / "cmake" / name
            if not local.is_file() or file_hash(local) != file_hash(original):
                emit("Android cache bootstrap differs from the current source: " + name)
                return 3
    for invocation in (ANDROID_BOOTSTRAP_MICRO, ANDROID_BOOTSTRAP_SDL, ANDROID_BOOTSTRAP_ART):
        if runner.run(invocation):
            return 5
    inspector.clear()
    checks = [inspector.check(key) for key in ("android-vendor", "android-make")]
    if any(check.status != "pass" for check in checks):
        emit("Android input verification failed: " + "; ".join(
            check.detected for check in checks if check.status != "pass"))
        return 3
    return 0


def setup_targets(targets, manifest, workspace, inspector, runner, emit):
    workspace.validate_state()
    platforms = {item.id: item for item in manifest.platforms}
    outcomes, eligible = {}, {}
    for target in targets:
        operation = next((op for op in platforms[target].operations if op.command == "setup"), None)
        if operation is None or (operation.host and operation.host != workspace.host):
            outcomes[target] = (4, "setup unavailable on this host")
            continue
        failures = [inspector.check(key) for key in operation.requirements]
        failures = [check for check in failures if check.status != "pass"]
        if failures:
            for check in failures:
                emit(check.id + ": " + check.status + "; " + check.detected)
                emit("  " + check.remediation)
            outcomes[target] = (3, "manual prerequisites required")
        else:
            eligible[target] = operation

    if eligible:
        code = _python_environment(workspace, inspector, runner, emit)
        if code:
            outcomes.update((target, (code, "local Python setup failed")) for target in eligible)
        else:
            native = [target for target, operation in eligible.items()
                      if BOOTSTRAP_MICRO in operation.preparation]
            native_code = _native_inputs(inspector, runner, emit) if native else 0
            if not native_code and "windows" in native:
                native_code = _windows_embed(inspector, runner, emit)
            android_code = _android_inputs(workspace, inspector, runner, emit) if "android" in eligible else 0
            for target in eligible:
                if target in native and native_code:
                    outcomes[target] = (native_code, "native setup failed")
                elif target == "android" and android_code:
                    outcomes[target] = (android_code, "Android input setup failed")
                else:
                    outcomes[target] = (0, "repository-local setup ready")
    ordered = {target: outcomes[target] for target in targets}
    return summarize(ordered, emit)
