"""Exercise the actual host boundary, including fresh-process save cross-reading."""

import argparse
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from compare import difference, normalize


class Host:
    def __init__(self, command, cwd):
        self.process = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        text=True, encoding="utf-8")
        self.next_id = 1

    def raw(self, text):
        self.process.stdin.write(text + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line.startswith("DD_NATIVE_RESPONSE|"):
            self.process.stdin.close()
            self.process.wait(timeout=60)
            details = self.process.stdout.read() + self.process.stderr.read()
            raise AssertionError("unexpected host response: %r %s" % (line, details))
        return json.loads(line.split("|", 1)[1])

    def send(self, op, **fields):
        request = {"version": 1, "id": self.next_id, "op": op, **fields}
        self.next_id += 1
        encoded = json.dumps(request)
        return self.raw(encoded), encoded

    def call(self, op, **fields):
        response, _ = self.send(op, **fields)
        if not response.get("ok"):
            raise AssertionError("%s failed: %s" % (op, response))
        return response

    def close(self):
        if not self.process.stdin.closed:
            self.process.stdin.close()
        self.process.wait(timeout=60)
        errors = self.process.stderr.read()
        self.process.stdout.close()
        self.process.stderr.close()
        if self.process.returncode and errors:
            raise AssertionError("host exited %s: %s" % (self.process.returncode, errors))


def equal(left, right):
    mismatch = difference(normalize(left, {}), normalize(right, {}))
    if mismatch:
        raise AssertionError(mismatch)


def play_and_save(command, cwd):
    host = Host(command, cwd)
    try:
        assert "transport_error" in host.raw("{")
        host.call("start", drifter_id="branoc", seed=193)
        response = host.call("enter")
        rejected, _ = host.send("save")
        assert not rejected["ok"]
        intent = next(o["intent"] for o in response["view"]["eligibility"]["offers"]
                      if o["enabled"] and o["intent"]["action"] == "move"
                      and ":enemy:" in (o["intent"]["target_instance_id"] or ""))
        stale = dict(intent, expected_revision=intent["expected_revision"] + 1)
        rejection = host.call("intent", intent=stale)
        assert not rejection["result"]["accepted"]
        last_request = None
        for _ in range(80):
            eligibility = response["view"]["eligibility"]
            if eligibility is None:
                break
            offer = next(o for o in eligibility["offers"] if o["enabled"]
                         and o["intent"]["action"] == "move"
                         and ":enemy:" in (o["intent"]["target_instance_id"] or ""))
            response, last_request = host.send("intent", intent=offer["intent"])
            assert response["ok"] and response["result"]["accepted"]
        else:
            raise AssertionError("battle exceeded action limit")
        assert last_request and response["result"]["batch"] is not None
        assert host.raw(last_request) == response
        conflict = json.loads(last_request)
        conflict["op"] = "view"
        assert "transport_error" in host.raw(json.dumps(conflict))
        before = host.call("inspect")
        assert before["view"] == response["view"]
        host.call("overworld", action="options")
        checkpoint = host.call("view")["view"]
        assert checkpoint["save_available"], "not a save checkpoint: %s" % checkpoint
        host.call("fail_next_save")
        failed, _ = host.send("save")
        assert not failed["ok"] and failed["document"] is None
        saved = host.call("save")["document"]
        state = host.call("inspect")["state"]
        host.call("close")
        return saved, state
    finally:
        host.close()


def restore(command, cwd, document, state):
    host = Host(command, cwd)
    try:
        host.call("restore", document=document, seed=193)
        equal(state, host.call("inspect")["state"])
        view = host.call("view")["view"]
        assert view["eligibility"] is None and view["screen"] != "battle"
        host.call("enter")
        assert host.call("view")["view"]["eligibility"] is not None
        host.call("close")
    finally:
        host.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True, type=Path)
    parser.add_argument("--package", required=True, type=Path)
    args = parser.parse_args()
    commands = ([sys.executable, str(Path(__file__).with_name("stdio_host.py").resolve())],
                [str(args.host.resolve()), str(args.package.resolve()), "--pipe"])
    with tempfile.TemporaryDirectory() as cwd:
        saves = [play_and_save(command, cwd) for command in commands]
        for document, state in saves:
            for command in commands:
                restore(command, cwd, copy.deepcopy(document), state)
    print("DD_NATIVE|BRIDGE|PASS|cross-read, retry, replay, fresh process")


if __name__ == "__main__":
    main()
