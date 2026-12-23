import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.cli404.artifacts import ArtifactStore
from tools.cli404.context import Workspace
from tools.cli404.diagnostics import Check
from tools.cli404.manifest import DEFAULT
from tools.cli404.orchestration import release_targets
from tools.cli404.qualification import verify_release


SHA = "a" * 40
POLICY = DEFAULT.release_policies[0]


class FakeGitHub:
    def __init__(self, fail=None):
        self.fail = fail
        self.calls = []

    def __call__(self, path):
        self.calls.append(path)
        if "/git/ref/tags/" in path:
            return {"object": {"type": "tag", "sha": "b" * 40}}
        if "/git/tags/" in path:
            return {"object": {"type": "commit", "sha": "c" * 40 if self.fail == "tag" else SHA}}
        if "/releases/tags/" in path:
            return {"tag_name": "v1.0", "draft": self.fail == "draft", "prerelease": False,
                    "body": "" if self.fail == "notes" else
                    SHA + " https://example.test/ci https://example.test/export"}
        if "/workflows/" in path:
            export = "onboarding-export.yml" in path
            return {"workflow_runs": [{
                "id": 2 if export else 1, "run_number": 3, "run_attempt": 1,
                "head_sha": "c" * 40 if self.fail == "sha" else SHA,
                "event": "push", "head_branch": "dungeon", "status": "completed",
                "conclusion": "failure" if self.fail == "ci" else "success",
                "html_url": "https://example.test/" + ("export" if export else "ci"),
            }]}
        if "/actions/runs/1/jobs" in path:
            return {"jobs": [{"name": name, "status": "completed",
                              "conclusion": "failure" if self.fail == "job" else "success"}
                             for name in POLICY.ci_jobs]}
        if "/actions/runs/2/jobs" in path:
            return {"jobs": [{"name": POLICY.export_job, "status": "completed",
                              "conclusion": "success", "steps": [
                                  {"name": name, "conclusion": "skipped" if self.fail == "export"
                                   else "success"} for name in POLICY.export_steps]}]}
        raise AssertionError(path)


class QualificationTests(unittest.TestCase):
    def test_existing_seal_and_exact_runs_are_required(self):
        for failure in (None, "tag", "draft", "sha", "ci", "job", "export", "notes"):
            with self.subTest(failure=failure):
                github = FakeGitHub(failure)
                allowed, reason = verify_release(POLICY, (SHA, "clean"), fetch=github)
                self.assertEqual(allowed, failure is None, reason)
        github = FakeGitHub()
        self.assertFalse(verify_release(POLICY, (SHA, "dirty"), fetch=github)[0])
        self.assertEqual(github.calls, [])

    def test_network_failure_is_not_a_qualification(self):
        def unavailable(path):
            raise OSError("offline")
        allowed, reason = verify_release(POLICY, (SHA, "clean"), fetch=unavailable)
        self.assertFalse(allowed)
        self.assertIn("unavailable", reason)

    def test_release_is_local_only_after_qualification(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory), "python", "unix")
            store = ArtifactStore(workspace)
            calls, messages = [], []

            class Inspector:
                def check(self, key):
                    return Check(key, "required", "fake", "pass", "")

            class Runner:
                def run(self, invocation, bindings):
                    calls.append(invocation)
                    site = Path(bindings["pages_site"])
                    site.mkdir()
                    (site / "index.html").write_text("pages", encoding="utf-8")
                    return 0

            def release(allowed):
                with patch("subprocess.Popen", side_effect=AssertionError("real process")), \
                        patch("subprocess.run", side_effect=AssertionError("real process")):
                    return release_targets(("web",), DEFAULT, workspace, Inspector(), Runner(),
                                           messages.append, store=store,
                                           source=lambda repo: (SHA, "clean"),
                                           qualifier=lambda policy, source: (allowed, "fake evidence"))

            self.assertEqual(release(False), 4)
            self.assertEqual(calls, [])
            self.assertEqual(release(True), 0)
            self.assertEqual(len(calls), 1)
            self.assertEqual(store.load("web", kind="release")["source_sha"], SHA)
            with self.assertRaisesRegex(ValueError, "No successful"):
                store.load("web")


if __name__ == "__main__":
    unittest.main()
