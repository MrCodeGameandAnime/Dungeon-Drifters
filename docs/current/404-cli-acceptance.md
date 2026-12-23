# 404 CLI Acceptance

## Bounded Source Bootstrap

The isolated bootstrap test copies only the launchers and standard-library
CLI package into a temporary source export. It checks help without site
packages, the host launcher, a multi-target dry run and argument-error exit
status. No game assets, installed project dependencies or native outputs are
needed. This is not a full fresh-checkout build or launch qualification.

On Windows, the source-export check and focused suite passed at the
`bff8dbf1921680ca8c3e8708e04a87feb39ac590` CLI checkpoint:
47 tests and 111 subtests. The Windows launcher also returned success for
command discovery, help, targets and the documented multi-target plans,
plus setup, doctor, build, run, pipeline and release dry runs. The POSIX
launcher was not executed on this host.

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
.\404.cmd run windows
.\404.cmd test pipeline
```

On bash or zsh use `./404` in place of `.\404.cmd`. Setup may create the
repository-local environment and download pinned inputs. Install any missing
system prerequisites manually before proceeding. A successful CLI build
record is required by `run`. The pipeline suite is independent and requires
Node. The setup, build, run and pipeline steps above require separate owner
authorization before real execution in an active playtest workspace.

Multi-target plans can be inspected without building:

```powershell
.\404.cmd build all --dry-run
.\404.cmd build all --m --dry-run
.\404.cmd build -w -a -b --dry-run
```

## Evidence Limits

Mocked orchestration checks cover command selection, failure continuation,
artifact provenance and release boundaries. The clean-source bootstrap
check covers only the current host launcher. Real fresh-checkout setup,
Windows build and launch, the resource pipeline, and native/device
qualification remain pending. No real toolchain build, install, game launch
or controller test is implied by these checks. The Android build remains
blocked for the shared-output reasons in the
[invocation map](404-cli-invocation-map.md).

The local `v1.0` tag resolves to
`f530e17fe78592ad952b9f6d8875212beb73a8de` and does not contain the CLI.
Consequently this checkout cannot satisfy the web release adapter's
clean, exact-seal source requirement. The adapter's successful path is
mock-tested only; no release artifact or hosted evidence was fetched.
Using it against a separately checked-out sealed source would require an
explicitly designed external-source workflow, which is not part of V0.1.
