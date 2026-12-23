# 404 CLI Acceptance

## Windows Gate 5 Evidence

On 2026-12-23, a clean, detached source export at
`ba60a081328c2814b10c6b7b0012a491c4ff21e0` began without `.404/` or
`root/native/out/`. No project branch or worktree was created. The following
commands passed in that export:

| Check | Result |
| --- | --- |
| `404`, `404 build`, `404 build --help`, `404 targets` | Exit 0 |
| `404 build windows --dry-run`, `404 build all --dry-run`, `404 build all --m --dry-run`, `404 build -w -a -b --dry-run` | Exit 0 |
| `404 setup windows --log` | Exit 0; created local venv, fetched pinned native inputs and generated Windows embed tables |
| `404 doctor windows --log` | Exit 0; all Windows prerequisites passed |
| `404 build windows --log` | Exit 0; Release executable and data staged with clean-source provenance |
| `404 run windows --profile-dir DIR --log` | Exit 0; title window observed and closed gracefully with a new temporary profile |
| `404 test pipeline --log` | Exit 0; 22 passed, 0 failed |
| `python -m pytest tests_cli404 -q` | 52 passed, 116 subtests passed |

The host used Python 3.14.6, pytest 9.2.0, Node 24.18.0, Visual Studio
Build Tools 18.10, NDK 27.0.12077973 / Clang 18.0.1, and CTest 4.3.1.
The executable SHA-256 was
`131fb47866475ed2d77669117ddd1b227c9efd593aeead9d83afb635ce01027d`;
the data tree SHA-256 was
`9190531726a2642166c5e012e1e35b14e68b7dd4750e401790cbad6678edc9f0`.
These identify this build, not a cross-machine reproducibility guarantee.

The cold run used the existing repository requirements and pinned native
bootstrap scripts. Earlier attempts exposed missing Windows embed generation,
PowerShell host/module-path compatibility, and a redirected-console Unicode
failure in logging. The scoped CLI fixes were covered by focused tests and the
cold run above. The POSIX launcher was not executed on this Windows host.

Run the focused checks from `root/`:

```text
python -m pytest tests_cli404 -q
```

## Fresh Checkout Workflow

From the repository root, with Python 3.10 or newer on PATH:

```powershell
.\404.cmd
.\404.cmd build
.\404.cmd build --help
.\404.cmd targets
.\404.cmd setup windows
.\404.cmd doctor windows
.\404.cmd build windows --dry-run
.\404.cmd build windows --log
.\404.cmd run windows --profile-dir <existing-directory>
.\404.cmd test pipeline
```

On bash or zsh use `./404` in place of `.\404.cmd`. Setup may create the
repository-local environment and download pinned inputs. Install any missing
system prerequisites manually before proceeding. A successful CLI build
record is required by `run`. The pipeline suite is independent and requires
Node. The setup, build, run and pipeline steps above require separate owner
authorization before real execution in an active playtest workspace. Use a new
directory for an isolated profile.

Multi-target plans can be inspected without building:

```powershell
.\404.cmd build all --dry-run
.\404.cmd build all --m --dry-run
.\404.cmd build -w -a -b --dry-run
```

## Evidence Limits

The title check did not start a campaign or use existing saves. No controller
or Android qualification was run. Android remains blocked for the shared-output
reasons in the [invocation map](404-cli-invocation-map.md). The subsequent
documentation-only commit records the source SHA above; it is not the build SHA.

The local `v1.0` tag resolves to
`f530e17fe78592ad952b9f6d8875212beb73a8de` and does not contain the CLI.
Consequently this checkout cannot satisfy the web release adapter's
clean, exact-seal source requirement. The adapter's successful path is
mock-tested only; no release artifact or hosted evidence was fetched.
Using it against a separately checked-out sealed source would require an
explicitly designed external-source workflow, which is not part of V0.1.
