# Repository Agent Contract

## Publish the playtest

When the owner says **Publish the playtest**, authorize the following sequence
for the qualified changes only:

1. Inspect the branch and working tree. On `native-experiments`, stage only
   the qualified, intended paths, preserving unrelated work. Commit with
   `[playtest]` in the message and push to `origin/native-experiments`.
2. Let the existing Native Playtest workflow wait for exact-SHA Tests, build
   Windows and Android, and update `native-playtest-latest`. Do not build a
   second release locally or push binaries to Git.
3. Run `python -B root/tools/finish_native_playtest.py <full-commit-sha>`.
   It waits for the exact-SHA workflows, verifies publication and package
   hashes, and syncs the fixed paths under `root/output/`.
4. Report the source SHA, workflow and release links, and the local APK and
   Windows ZIP paths. Tell the owner they are ready to play.

If qualification or publication fails, report the failure and retain the
previous playtest. If local sync fails, retain the previous local packages and
report the failure; do not roll back a successfully published release. Do not
substitute an unqualified build, force-push, modify protected branches, or stage
unrelated changes. Physical acceptance happens after publication. An ambiguous
set of qualified changes must be resolved before committing.
