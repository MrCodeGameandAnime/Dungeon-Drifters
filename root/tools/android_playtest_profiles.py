"""Back up or restore Android playtest profiles without uninstalling an app."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid

PACKAGE = "org.dungeondrifters.nativegame.portableui"
PROFILE = re.compile(r"profile(?:-[23])?\.json")
MAX_BYTES = 16 * 1024 * 1024
REPOSITORY = Path(__file__).resolve().parents[2]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_profile(data):
    if not data or len(data) > MAX_BYTES or not isinstance(json.loads(data), dict):
        raise ValueError("Invalid profile document")


class Device:
    def __init__(self, adb, serial):
        self.adb, self.serial = adb, serial

    def call(self, *args, data=None, check=True):
        result = subprocess.run([self.adb, "-s", self.serial, *args], input=data,
                                capture_output=True)
        if check and result.returncode:
            raise ValueError(f"ADB operation failed ({args[0]}): "
                             f"{result.stderr.decode(errors='replace').strip()}")
        return result

    def shell(self, command, data=None):
        return self.call("shell", "-T", command, data=data).stdout

    def require_stopped(self):
        self.call("get-state")
        if self.call("shell", "pidof", PACKAGE, check=False).stdout.strip():
            raise ValueError("Close the game before backing up or restoring profiles")
        # run-as also verifies that the installed application is debuggable.
        self.shell(f"run-as {PACKAGE} pwd")

    def profiles(self):
        listing = self.shell(f"run-as {PACKAGE} sh -c 'if [ -d files ]; then ls -1 files; fi'")
        return sorted(name for name in listing.decode().splitlines() if PROFILE.fullmatch(name))

    def read(self, name):
        if not PROFILE.fullmatch(name):
            raise ValueError("Invalid profile filename")
        return self.call("exec-out", "run-as", PACKAGE, "cat", f"files/{name}").stdout

    def write_new(self, name, data):
        if not PROFILE.fullmatch(name):
            raise ValueError("Invalid profile filename")
        temporary = f"files/.dd-migration-{uuid.uuid4().hex}.tmp"
        self.shell(f"run-as {PACKAGE} mkdir -p files")
        self.shell(f"run-as {PACKAGE} sh -c 'umask 077; set -C; cat > {temporary}'", data)
        copied = self.call("exec-out", "run-as", PACKAGE, "cat", temporary).stdout
        if copied != data:
            raise ValueError("Device temporary profile verification failed")
        self.shell(f"run-as {PACKAGE} mv -n {temporary} files/{name}")
        if self.read(name) != data:
            raise ValueError("Device profile verification failed")


def external_directory(path):
    path = path.resolve()
    if path == REPOSITORY or REPOSITORY in path.parents:
        raise ValueError("Keep profile backups outside the repository")
    return path


def backup(device, directory):
    directory = external_directory(directory)
    device.require_stopped()
    names = device.profiles()
    if not names:
        raise ValueError("No profiles found; refusing to create an empty backup")
    directory.mkdir(parents=True, exist_ok=False)
    entries = {}
    for name in names:
        data = device.read(name)
        validate_profile(data)
        with (directory / name).open("xb") as stream:
            stream.write(data)
        if device.read(name) != data:
            raise ValueError("Profile changed during backup")
        entries[name] = {"sha256": digest(data), "size": len(data)}
    manifest = {"schema": 1, "package": PACKAGE, "profiles": entries}
    with (directory / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, sort_keys=True, indent=2)
        stream.write("\n")
    verify(directory)


def verify(directory):
    directory = external_directory(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != 1 or manifest.get("package") != PACKAGE:
        raise ValueError("Unsupported backup manifest")
    entries = manifest.get("profiles")
    if not isinstance(entries, dict) or not entries:
        raise ValueError("Empty or invalid backup manifest")
    profiles = {}
    for name, info in entries.items():
        if not PROFILE.fullmatch(name):
            raise ValueError("Invalid profile filename in backup")
        data = (directory / name).read_bytes()
        validate_profile(data)
        if info != {"sha256": digest(data), "size": len(data)}:
            raise ValueError(f"Backup verification failed: {name}")
        profiles[name] = data
    return profiles


def restore(device, directory):
    profiles = verify(directory)
    device.require_stopped()
    existing = set(device.profiles())
    if existing - profiles.keys():
        raise ValueError("Destination has profiles not present in the backup")
    for name in existing:
        if device.read(name) != profiles[name]:
            raise ValueError(f"Refusing to overwrite a different destination profile: {name}")
    for name, data in profiles.items():
        if name not in existing:
            device.write_new(name, data)
    for name, data in profiles.items():
        if device.read(name) != data:
            raise ValueError(f"Restored profile differs: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("backup", "verify", "restore"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--serial")
    args = parser.parse_args()
    if args.operation != "verify" and not args.serial:
        parser.error("--serial is required for device operations")
    try:
        if args.operation == "backup":
            backup(Device(args.adb, args.serial), args.directory)
        elif args.operation == "restore":
            restore(Device(args.adb, args.serial), args.directory)
        profiles = verify(args.directory)
    except (OSError, ValueError, TypeError) as error:
        parser.exit(1, f"Profile operation rejected: {error}\n")
    print(f"PLAYTEST_PROFILES|{args.operation.upper()}|PASS|{len(profiles)}")
    for name, data in sorted(profiles.items()):
        print(f"{name}|{len(data)}|{digest(data)}")


if __name__ == "__main__":
    main()
