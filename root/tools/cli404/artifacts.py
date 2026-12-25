"""CLI-owned build locations and provenance records."""

import hashlib
import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .diagnostics import file_hash


def artifact_hash(path):
    if path.is_file():
        return file_hash(path)
    if not path.is_dir():
        raise ValueError("Expected artifact is missing: " + str(path))
    digest = hashlib.sha256()
    for item in sorted(path.rglob("*"), key=lambda entry: entry.relative_to(path).as_posix()):
        if item.resolve() != item.absolute() or item.is_symlink():
            raise ValueError("Artifact contains a linked path: " + str(item))
        if item.is_file():
            digest.update(item.relative_to(path).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(bytes.fromhex(file_hash(item)))
    return digest.hexdigest()


class ArtifactStore:
    def __init__(self, workspace):
        self.workspace = workspace

    def _local(self, path, base):
        expected = path.absolute()
        if path.resolve() != expected or not expected.is_relative_to(base.absolute()):
            raise ValueError("CLI output points outside its owned directory: " + str(path))
        return path

    def _base(self):
        self.workspace.validate_state()
        return self.workspace.state.resolve()

    @staticmethod
    def _target(target):
        if not re.fullmatch(r"[a-z][a-z0-9-]*", target):
            raise ValueError("Invalid artifact target")
        return target

    def allocate(self, target):
        base = self._base()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        target = self._target(target)
        root = (base / "builds" / ("a-" + uuid.uuid4().hex[:16]) if target in ("android", "android-authored") else
                base / "builds" / (stamp + "-" + uuid.uuid4().hex) / target)
        self._local(root, base).mkdir(parents=True, exist_ok=False)
        return self.locations(root)

    @staticmethod
    def locations(root):
        return {
            "windows_build": str(root / "build"),
            "data": str(root / "data"),
            "presentation": str(root / "presentation"),
            "web_site": str(root / ".pytest-tmp-site"),
            "windows_package": str(root / "package"),
            "windows_archive": str(root / "DungeonDrifters-Windows-x64.zip"),
            "pages_site": str(root / ".pytest-tmp-pages"),
            "android_project": str(root / "p/native"),
            "android_gradle_home": str(root / "g"),
            "android_user_home": str(root / "u"),
            "android_temp": str(root / "t"),
            "android_apk": str(root / "DungeonDrifters-Android-debug.apk"),
        }

    def record(self, target, locations, operation, source, checks, *, kind="build", inputs=None, product=None):
        base = self._base()
        files = {}
        for template in operation.artifacts:
            path = self._local(Path(template.format_map(locations)), base / "builds")
            files[path.relative_to(self.workspace.repo.resolve()).as_posix()] = artifact_hash(path)
        if not files:
            raise ValueError("No artifacts are defined for " + target)
        paths = {}
        for key, value in locations.items():
            path = self._local(Path(value), base / "builds")
            paths[key] = path.relative_to(self.workspace.repo.resolve()).as_posix()
        data = {
            "target": target,
            "kind": self._kind(kind),
            "source_sha": source[0],
            "working_tree": source[1],
            "configuration": operation.configuration,
            "toolchains": {check.id: check.detected for check in checks},
            "paths": paths,
            "artifacts": files,
            "result": "success",
        }
        if inputs is not None:
            data["inputs"] = inputs
        if product is not None:
            data["product"] = product
        directory = self._local(base / "records", base)
        directory.mkdir(parents=True, exist_ok=True)
        destination = self._local(directory / self._record_name(target, kind), base)
        if target in ("android", "android-authored") and kind == "build":
            from .android import verify_record
            if inputs is None:
                raise ValueError("Android provenance is required")
            verify_record(inputs)
            if destination.exists():
                previous = json.loads(destination.read_text(encoding="utf-8"))
                if (previous.get("target") != target or previous.get("kind") != kind or
                        previous.get("result") != "success" or
                        "android_apk" not in previous.get("paths", {})):
                    raise ValueError("Refusing to replace an unrecognized Android record")
                for value in previous["paths"].values():
                    self._local(self.workspace.repo.resolve() / value, base / "builds")
            archive = self._local(Path(locations["android_apk"]).parent / "provenance.json", base / "builds")
            with archive.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(data, stream, indent=2, sort_keys=True)
                stream.write("\n")
        descriptor, temporary = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(data, stream, indent=2, sort_keys=True)
                stream.write("\n")
            os.replace(temporary, destination)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return data

    @staticmethod
    def _kind(kind):
        if kind not in ("build", "release"):
            raise ValueError("Invalid artifact record kind")
        return kind

    def _record_name(self, target, kind):
        target = self._target(target)
        return ("" if self._kind(kind) == "build" else "release-") + target + ".json"

    def load(self, target, *, verify=True, kind="build"):
        base = self._base()
        path = self._local(base / "records" / self._record_name(target, kind), base)
        if not path.is_file():
            raise ValueError("No successful CLI build recorded for " + target)
        data = json.loads(path.read_text(encoding="utf-8"))
        if (data.get("target") != target or data.get("result") != "success" or
                data.get("kind", "build") != kind):
            raise ValueError("Invalid build record for " + target)
        if target in ("android", "android-authored") and kind == "build":
            from .android import verify_record
            verify_record(data["inputs"])
            archive = self._local(
                (self.workspace.repo.resolve() / data["paths"]["android_apk"]).parent / "provenance.json",
                base / "builds")
            if json.loads(archive.read_text(encoding="utf-8")) != data:
                raise ValueError("Android provenance record does not match its build")
        for value in data["paths"].values():
            self._local(self.workspace.repo.resolve() / value, base / "builds")
        for value, digest in data["artifacts"].items():
            artifact = self._local(self.workspace.repo.resolve() / value, base / "builds")
            if verify and artifact_hash(artifact) != digest:
                raise ValueError("Artifact missing or changed: " + value)
        if target in ("windows-authored", "android-authored") and kind == "build":
            from .product import verify_product_record
            verify_product_record(data, self.bindings(data), self.workspace.repo.resolve())
        return data

    def bindings(self, record):
        return {key: str(self.workspace.repo.resolve() / value)
                for key, value in record["paths"].items()}
