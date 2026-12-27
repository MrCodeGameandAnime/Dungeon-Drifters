import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import finish_native_playtest as finish
from tools import sync_native_playtest as playtest


class FakeGitHub:
    def __init__(self):
        self.sha = "a" * 40
        self.head = self.sha
        self.pending = False
        self.failed = False
        self.skipped = False

    def __call__(self, *args):
        if args[0] == "api":
            return self.head
        if args[:2] == ("run", "list"):
            workflow = args[args.index("--workflow") + 1]
            return json.dumps([{"databaseId": 1 if workflow == "tests.yml" else 2,
                                "headSha": self.sha, "status": "in_progress" if self.pending else "completed",
                                "conclusion": "failure" if self.failed else "success",
                                "url": "https://example.com/run"}])
        if args[:2] == ("run", "view"):
            workflow = "tests.yml" if args[2] == "1" else "native-playtest.yml"
            jobs = [{"name": name, "conclusion": "success"} for name in finish.WORKFLOWS[workflow]]
            if self.skipped and workflow == "native-playtest.yml":
                jobs[0]["conclusion"] = "skipped"
            return json.dumps({"headSha": self.sha, "status": "completed", "conclusion": "success", "jobs": jobs})
        raise AssertionError(args)


class FinishNativePlaytestTests(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.sync_calls = []

    def unexpected_sync(self, **kwargs):
        self.sync_calls.append(kwargs)
        self.fail("Sync must not run")

    def test_failed_skipped_and_superseded_runs_do_not_sync(self):
        for flag in ("failed", "skipped", "head"):
            with self.subTest(flag=flag):
                self.gh = FakeGitHub()
                setattr(self.gh, flag, "b" * 40 if flag == "head" else True)
                with self.assertRaises(ValueError):
                    finish.finish(self.gh.sha, gh=self.gh, sync=self.unexpected_sync)
        self.assertFalse(self.sync_calls)

    def test_timeout_never_syncs(self):
        self.gh.pending = True
        ticks = [0]

        def sleep(seconds):
            ticks[0] += seconds

        with self.assertRaises(TimeoutError):
            finish.finish(self.gh.sha, timeout=2, poll=1, gh=self.gh, sync=self.unexpected_sync,
                          clock=lambda: ticks[0], sleep=sleep)
        self.assertFalse(self.sync_calls)

    def test_success_waits_then_checks_local_receipt_and_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.gh.pending = True

            def sleep(_):
                self.gh.pending = False

            def sync(**kwargs):
                self.sync_calls.append(kwargs)
                artifacts = []
                for name in playtest.ARTIFACTS:
                    target = output / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(b"package")
                    artifacts.append({"path": name, "size_bytes": 7, "sha256": hashlib.sha256(b"package").hexdigest()})
                manifest = {"schema": 1, "source_sha": self.gh.sha,
                            "run_url": f"https://github.com/{playtest.REPO}/actions/runs/2",
                            "ui_identity_sha256": "b" * 64, "android_debug_certificate_sha256": "c" * 64,
                            "artifacts": artifacts}
                (output / playtest.RECEIPT).write_text(json.dumps(manifest), encoding="utf-8")

            with patch.object(playtest, "OUTPUT", output):
                finish.finish(self.gh.sha, gh=self.gh, sync=sync, sleep=sleep)
            self.assertEqual(len(self.sync_calls), 1)
            self.assertEqual(self.sync_calls[0]["expected_sha"], self.gh.sha)


if __name__ == "__main__":
    unittest.main()
