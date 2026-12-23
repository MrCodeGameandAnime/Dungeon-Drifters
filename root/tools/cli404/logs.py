"""Exclusive diagnostic logs with bounded secret redaction."""

import os
import re
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path


SECRET_KEY = r"(?:password|passwd|token|secret|api[_-]?key|authorization)"


def redact(text):
    text = re.sub(r"([a-zA-Z][a-zA-Z0-9+.-]*://)[^/\s@]+@", r"\1[REDACTED]@", str(text))
    text = re.sub(
        rf"(?i)(\b{SECRET_KEY}\s*[:=]\s*)(?:Bearer\s+)?(?:\"[^\"]*\"|'[^']*'|[^\s&,;]+)",
        r"\1[REDACTED]", text,
    )
    return text


def redact_argv(argv):
    result, hide_next = [], False
    for arg in argv:
        if hide_next:
            result.append("[REDACTED]")
            hide_next = False
        elif re.fullmatch(rf"(?i)--?{SECRET_KEY}", arg):
            result.append(arg)
            hide_next = True
        else:
            result.append(redact(arg))
    return result


def source_info(repo):
    def git(*args):
        result = subprocess.run(
            ("git", "--no-optional-locks", "-C", str(repo), *args),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            encoding="utf-8", errors="replace", timeout=15, check=False,
        )
        if result.returncode:
            raise OSError("Git metadata unavailable")
        return result.stdout.strip()

    try:
        return git("rev-parse", "HEAD"), "dirty" if git("status", "--porcelain") else "clean"
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable", "unavailable"


class LogSession:
    def __init__(self, path, stream):
        self.path = path
        self.stream = stream
        self.started = time.monotonic()
        self.lock = threading.Lock()

    @classmethod
    def open(cls, request, command, workspace, emit, *, source=source_info):
        if request.path:
            base = Path(os.environ.get("DD404_CALLER_DIR", Path.cwd()))
            path = (base / request.path).resolve()
        else:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
            workspace.validate_state()
            log_dir = workspace.state / "logs"
            if log_dir.resolve() != workspace.repo.resolve() / ".404/logs":
                raise ValueError("Automatic log directory points outside CLI state")
            path = log_dir / (stamp + "-" + command + ".log")
            path.parent.mkdir(parents=True, exist_ok=True)
        stream = path.open("x", encoding="utf-8", newline="\n")
        emit("Log: " + str(path))
        session = cls(path, stream)
        session.write("started", datetime.now(timezone.utc).isoformat())
        sha, status = source(workspace.repo)
        session.write("source", sha)
        session.write("working tree", status)
        return session

    def write(self, kind, message):
        with self.lock:
            self.stream.write(kind + ": " + redact(message) + "\n")
            self.stream.flush()

    def finish(self, status):
        self.write("duration seconds", "{:.3f}".format(time.monotonic() - self.started))
        self.write("exit", status)
        self.stream.close()
