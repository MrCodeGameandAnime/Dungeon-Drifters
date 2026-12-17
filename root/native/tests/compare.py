"""Compare reference checkpoints, normalizing only generated UUID values."""

import argparse
import copy
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

UUID = re.compile(r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")


def checkpoints(output):
    if "DD_NATIVE|REFERENCE|PASS" not in output:
        raise ValueError("reference did not complete")
    return [json.loads(line.split("|", 1)[1]) for line in output.splitlines()
            if line.startswith("DD_NATIVE_TRACE|")]


def normalize(value, ids):
    if isinstance(value, str):
        def replace(match):
            key = match.group().lower()
            if key not in ids:
                ids[key] = "<uuid:%d>" % len(ids)
            return ids[key]
        return UUID.sub(replace, value)
    if isinstance(value, list):
        return [normalize(item, ids) for item in value]
    if isinstance(value, dict):
        return {key: normalize(value[key], ids) for key in sorted(value)}
    return value


def difference(left, right, path="$ "):
    if type(left) is not type(right):
        return "%s: types %s / %s" % (path, type(left).__name__, type(right).__name__)
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return "%s: different keys" % path
        for key in sorted(left):
            found = difference(left[key], right[key], path + "." + key)
            if found:
                return found
    elif isinstance(left, list):
        if len(left) != len(right):
            return "%s: lengths %d / %d" % (path, len(left), len(right))
        for index, (a, b) in enumerate(zip(left, right)):
            found = difference(a, b, "%s[%d]" % (path, index))
            if found:
                return found
    elif left != right:
        return "%s: %r / %r" % (path, left, right)
    return None


def change_gold(value):
    if isinstance(value, dict):
        if isinstance(value.get("gold"), int):
            value["gold"] += 1
            return True
        return any(change_gold(item) for item in value.values())
    if isinstance(value, list):
        return any(change_gold(item) for item in value)
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True, type=Path)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--android-log", type=Path,
                        help="also compare an extracted Android reference trace")
    args = parser.parse_args()
    reference = Path(__file__).resolve().with_name("reference.py")
    with tempfile.TemporaryDirectory() as unrelated_cwd:
        commands = ([sys.executable, str(reference)],
                    [str(args.host.resolve()), str(args.package.resolve()),
                     "import reference; reference.run()"])
        traces = []
        args.output.mkdir(parents=True, exist_ok=True)
        for name, command in zip(("cpython", "micropython"), commands):
            result = subprocess.run(command, cwd=unrelated_cwd, capture_output=True,
                                    encoding="utf-8", errors="replace")
            (args.output / (name + ".log")).write_text(result.stdout, encoding="utf-8")
            (args.output / (name + ".err")).write_text(result.stderr, encoding="utf-8")
            if result.returncode:
                raise SystemExit("%s failed (%d); see evidence" % (name, result.returncode))
            traces.append(normalize(checkpoints(result.stdout), {}))
    failure = difference(*traces)
    if failure:
        raise SystemExit("DD_NATIVE|PARITY|FAIL|" + failure)
    if args.android_log:
        android = normalize(checkpoints(args.android_log.read_text(encoding="utf-8")), {})
        failure = difference(traces[0], android)
        if failure:
            raise SystemExit("DD_NATIVE|ANDROID_PARITY|FAIL|" + failure)
        print("DD_NATIVE|ANDROID_PARITY|PASS|%d checkpoints" % len(android))
    altered = copy.deepcopy(traces[0])
    if not change_gold(altered[-1]["state"]):
        raise SystemExit("negative control found no gold field")
    mismatch = difference(traces[0], altered)
    expected = "$ [%d].state" % (len(traces[0]) - 1)
    if not mismatch or not mismatch.startswith(expected):
        raise SystemExit("negative control did not identify the changed checkpoint: %s" % mismatch)
    print("DD_NATIVE|PARITY|PASS|%d checkpoints" % len(traces[0]))


if __name__ == "__main__":
    main()
