"""Wait for an exact pushed playtest and sync its verified packages locally."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time

try:
    from . import sync_native_playtest as playtest
except ImportError:
    import sync_native_playtest as playtest


BRANCH = "native-experiments"
WORKFLOWS = {
    "tests.yml": {"Tests", "Graphics", "Profile Service (PostgreSQL)"},
    "native-playtest.yml": {"qualified", "build", "publish"},
}


def check_head(sha, gh):
    head = gh("api", f"repos/{playtest.REPO}/git/ref/heads/{BRANCH}",
              "--jq", ".object.sha").strip()
    if head != sha:
        raise ValueError(f"{BRANCH} is at {head}, not {sha}; playtest superseded or not pushed")


def find_run(workflow, sha, gh):
    runs = json.loads(gh("run", "list", "--repo", playtest.REPO,
                         "--workflow", workflow, "--branch", BRANCH,
                         "--event", "push", "--commit", sha, "--limit", "1",
                         "--json", "databaseId,status,conclusion,headSha,url"))
    if not runs:
        return None
    run = runs[0]
    if run["headSha"].lower() != sha:
        raise ValueError(f"{workflow} returned a different source SHA")
    if run["status"] == "completed" and run["conclusion"] != "success":
        raise ValueError(f"{workflow} failed ({run['conclusion']}): {run['url']}")
    return run


def check_jobs(workflow, run, gh):
    detail = json.loads(gh("run", "view", str(run["databaseId"]), "--repo", playtest.REPO,
                           "--json", "headSha,status,conclusion,jobs"))
    if (detail["headSha"].lower() != run["headSha"].lower()
            or detail["status"] != "completed" or detail["conclusion"] != "success"):
        raise ValueError(f"{workflow} changed while checking {run['url']}")
    jobs = {job["name"]: job["conclusion"] for job in detail["jobs"]}
    if not all(jobs.get(name) == "success" for name in WORKFLOWS[workflow]):
        raise ValueError(f"{workflow} has missing or unsuccessful required jobs: {jobs}")


def finish(sha, timeout=18000, poll=20, gh=playtest.run_gh, sync=playtest.sync,
           clock=time.monotonic, sleep=time.sleep):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("A full lowercase source SHA is required")
    if timeout <= 0 or poll <= 0:
        raise ValueError("Timeout and polling interval must be positive")
    deadline = clock() + timeout
    while True:
        check_head(sha, gh)
        runs = {workflow: find_run(workflow, sha, gh) for workflow in WORKFLOWS}
        if all(run and run["status"] == "completed" for run in runs.values()):
            for workflow, run in runs.items():
                check_jobs(workflow, run, gh)
            check_head(sha, gh)
            sync(expected_sha=sha, gh=gh)
            receipt = json.loads((playtest.OUTPUT / playtest.RECEIPT).read_text(encoding="utf-8-sig"))
            source, _, artifacts = playtest.validate_manifest(receipt)
            if source != sha or not all(
                playtest.matches_file(playtest.OUTPUT / path, artifacts[path])
                for path in playtest.ARTIFACTS
            ):
                raise ValueError("Local playtest verification failed")
            for run in runs.values():
                print(run["url"])
            print(f"Ready to test: {sha}")
            for path in playtest.ARTIFACTS:
                print(playtest.OUTPUT / path)
            print(f"https://github.com/{playtest.REPO}/releases/tag/{playtest.RELEASE}")
            return
        remaining = deadline - clock()
        if remaining <= 0:
            raise TimeoutError("Timed out waiting for exact-SHA playtest qualification")
        sleep(min(poll, remaining))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sha", help="Full SHA of the pushed [playtest] commit")
    parser.add_argument("--timeout-minutes", type=int, default=300)
    args = parser.parse_args()
    try:
        finish(args.sha, timeout=args.timeout_minutes * 60)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print(f"Playtest not ready: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.strip(), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
