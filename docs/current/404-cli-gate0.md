# 404 CLI Gate 0

This is the historical Gate 0 checkpoint. See [the CLI guide](404-cli.md)
for current commands and boundaries.

Gate 0 qualifies vocabulary, parsing, help and read-only plan rendering only.
No setup, build, test, launch, release, prerequisite check or log write is
connected. The root launcher belongs to Gate 2.

From `root/`, using Python 3.10 or later (CI uses 3.14):

```text
python -m tools.cli404
python -m tools.cli404 build --help
python -m tools.cli404 build all --m --dry-run
python -m tools.cli404 test pipeline --dry-run --log
python -B -m unittest discover -s tests_cli404 -v
```

Use `python3` instead of `python` if that is the interpreter name on your
host. The future developer-facing command is `404`.

## Grammar

The manifest is `root/tools/cli404/manifest.py`. It owns platform and group
names, aliases, membership, commands, independent suites, prerequisite
metadata and candidate invocations. The parser and help derive their target
vocabulary from it. `all` includes every manifest platform; other groups
expand only to their members. Exclusions win in any order. Duplicates are
removed and results always follow manifest platform order. No platform is
implicit. An explicit selection that becomes empty is an error.

`test` also accepts independent `gameplay` and `pipeline` suites.
`run` accepts one resolved platform. Bare operational commands show guidance;
`targets` reports inventory without checking the host. In Gate 0, `doctor`
also shows guidance when no target is supplied.

`--log` alone requests the future automatic destination. A following
non-option is a filename only if it is not a recognized selection or suite.
Use `--log=FILE` to force a filename that matches a selection or begins with
`-`. An unrecognized word immediately after `--log` is a filename; place
selections before `--log` to diagnose misspellings. No log is created yet.
Automatic logs will live under the ignored `.404/logs/` directory.

## Boundaries

Dry runs show candidates and unmapped operations without probing or executing
anything. Existing Windows, Android, browser and test scripts provide initial
candidate entries; Gate 1 must verify arguments, working directories,
prerequisites, artifacts and qualification evidence before any integration.
No buildability or qualification is inferred from the presence of a script.

Exit codes: `0` for help, overview, inventory or a rendered plan; `2` for
invalid arguments or empty selections; `4` for an operation not connected in
Gate 0. Later gates must define and test execution failure handling.
