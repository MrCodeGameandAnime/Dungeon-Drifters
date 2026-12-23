"""Read-only verification of the existing, owner-sealed V1.0 release."""

import json
import re
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


def github_get(path):
    request = Request("https://api.github.com" + path, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "404-cli-release-check",
    })
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def verify_release(policy, source, *, fetch=github_get):
    sha, status = source
    if status != "clean" or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        return False, "Release requires a clean, identified source revision."

    base = "/repos/" + policy.repository
    tag = quote(policy.tag, safe="")
    try:
        ref = fetch(base + "/git/ref/tags/" + tag)["object"]
        for _ in range(4):
            if ref["type"] == "commit":
                break
            if ref["type"] != "tag" or not re.fullmatch(r"[0-9a-f]{40}", ref["sha"]):
                return False, "The sealed tag does not identify a commit."
            ref = fetch(base + "/git/tags/" + ref["sha"])["object"]
        if ref["type"] != "commit" or ref["sha"] != sha:
            return False, "Source does not match the remote " + policy.tag + " seal."

        release = fetch(base + "/releases/tags/" + tag)
        if (release.get("tag_name") != policy.tag or release.get("draft") is not False or
                release.get("prerelease") is not False):
            return False, "The owner-published release is unavailable."

        def qualified_run(workflow):
            query = urlencode({"head_sha": sha, "branch": policy.branch, "per_page": 100})
            response = fetch(base + "/actions/workflows/" + quote(workflow, safe="") +
                             "/runs?" + query)
            runs = [run for run in response["workflow_runs"]
                    if run.get("head_sha") == sha and run.get("event") == "push" and
                    run.get("head_branch") == policy.branch]
            if not runs:
                raise ValueError("No exact-SHA push run for " + workflow)
            run = max(runs, key=lambda item: (item["run_number"], item.get("run_attempt", 1)))
            if run.get("status") != "completed" or run.get("conclusion") != "success":
                raise ValueError("Latest exact-SHA run did not pass: " + workflow)
            return run

        def jobs(run):
            run_id = int(run["id"])
            return fetch(base + "/actions/runs/" + str(run_id) + "/jobs?per_page=100")["jobs"]

        ci = qualified_run(policy.ci_workflow)
        ci_jobs = {job["name"]: job for job in jobs(ci)}
        for name in policy.ci_jobs:
            job = ci_jobs.get(name, {})
            if job.get("status") != "completed" or job.get("conclusion") != "success":
                return False, "Required hosted job did not pass: " + name

        export = qualified_run(policy.export_workflow)
        export_jobs = {job["name"]: job for job in jobs(export)}
        job = export_jobs.get(policy.export_job, {})
        if job.get("status") != "completed" or job.get("conclusion") != "success":
            return False, "The rolling export job did not pass."
        steps = {step["name"]: step.get("conclusion") for step in job.get("steps", ())}
        if any(steps.get(name) != "success" for name in policy.export_steps):
            return False, "The rolling export did not build and publish."

        # The sealed release notes attest which exact runs qualified this tag.
        notes = release.get("body") or ""
        if not all(value and value in notes for value in (sha, ci.get("html_url"),
                                                           export.get("html_url"))):
            return False, "Release notes do not attest the exact CI and export runs."
        return True, "Sealed " + policy.tag + " with exact-SHA CI and export."
    except (OSError, ValueError, KeyError, TypeError) as error:
        return False, "Release evidence unavailable: " + str(error)
