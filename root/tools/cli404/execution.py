"""The only subprocess execution boundary for CLI operations."""

import ntpath
import os
import shlex
import subprocess
import sys
import threading

from .logs import redact_argv


def display_command(argv):
    safe = redact_argv(argv)
    return subprocess.list2cmdline(safe) if os.name == "nt" else shlex.join(safe)


def invocation_environment(argv, overrides, *, environ=None, windows=None, clean=()):
    env = dict(os.environ if environ is None else environ)
    prefixes = tuple(key.upper() for key in clean)
    if prefixes:
        env = {key: value for key, value in env.items() if not key.upper().startswith(prefixes)}
    env.update(overrides)
    windows = os.name == "nt" if windows is None else windows
    if windows and ntpath.basename(argv[0]).lower() in ("powershell", "powershell.exe"):
        keys = {key.upper(): key for key in env}
        root = env.get(keys.get("SYSTEMROOT", ""))
        if root:
            key = keys.get("PSMODULEPATH", "PSModulePath")
            builtin = ntpath.join(root, "System32", "WindowsPowerShell", "v1.0", "Modules")
            entries = [entry for entry in env.get(key, "").split(";") if entry and
                       ntpath.normcase(entry) != ntpath.normcase(builtin)]
            # Windows PowerShell can otherwise load incompatible PowerShell 7 modules.
            env[key] = ";".join((builtin, *entries))
    return env


class Runner:
    def __init__(self, workspace, emit, log=None):
        self.workspace = workspace
        self.emit = emit
        self.log = log

    def run(self, invocation, bindings=None):
        argv, cwd, overrides = self.workspace.invocation(invocation, bindings)
        message = display_command(argv)
        self.emit("Running: " + message)
        if self.log:
            self.log.write("command", message)
            self.log.write("working directory", cwd)
        env = invocation_environment(argv, overrides, clean=invocation.clean_env)
        try:
            if not self.log:
                code = subprocess.run(argv, cwd=cwd, env=env, check=False).returncode
            else:
                code = self._stream(argv, cwd, env)
        except OSError as error:
            self.emit("Could not start command: " + str(error))
            if self.log:
                self.log.write("error", error)
            code = 127
        if self.log:
            self.log.write("command exit", code)
        return code

    def _stream(self, argv, cwd, env):
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                   errors="replace", bufsize=1)

        def pump(stream, destination, kind):
            try:
                for line in stream:
                    try:
                        destination.write(line)
                    except UnicodeEncodeError:
                        encoding = getattr(destination, "encoding", None) or "utf-8"
                        destination.write(line.encode(encoding, "backslashreplace").decode(encoding))
                    destination.flush()
                    self.log.write(kind, line.rstrip("\r\n"))
            finally:
                stream.close()

        threads = [
            threading.Thread(target=pump, args=(process.stdout, sys.stdout, "stdout")),
            threading.Thread(target=pump, args=(process.stderr, sys.stderr, "stderr")),
        ]
        for thread in threads:
            thread.start()
        try:
            return process.wait()
        except KeyboardInterrupt:
            process.terminate()
            process.wait()
            raise
        finally:
            for thread in threads:
                thread.join()


def summarize(outcomes, emit):
    for target, (code, detail) in outcomes.items():
        emit(target + ": " + detail)
    codes = [code for code, _ in outcomes.values()]
    if not any(codes):
        return 0
    if 0 in codes:
        return 6
    return max(codes)
