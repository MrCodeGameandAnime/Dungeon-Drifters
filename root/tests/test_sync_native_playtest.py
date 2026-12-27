import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import sync_native_playtest as sync


class FakeRelease:
    def __init__(self):
        self.payloads = {
            Path(path).name: f"package {index}".encode()
            for index, path in enumerate(sync.ARTIFACTS)
        }
        self.manifest = {
            "schema": 1,
            "source_sha": "a" * 40,
            "run_url": f"https://github.com/{sync.REPO}/actions/runs/123",
            "ui_identity_sha256": "b" * 64,
            "android_debug_certificate_sha256": "c" * 64,
            "artifacts": [
                {"path": path, "sha256": hashlib.sha256(self.payloads[Path(path).name]).hexdigest(),
                 "size_bytes": len(self.payloads[Path(path).name])}
                for path in sync.ARTIFACTS
            ],
        }
        self.run_sha = self.manifest["source_sha"]
        self.downloads = []
        self.bad_asset = False

    def __call__(self, *args):
        if args[:2] == ("release", "view"):
            manifest = json.dumps(self.manifest).encode()
            assets = [
                {"name": Path(item["path"]).name, "digest": "sha256:" + item["sha256"],
                 "size": item["size_bytes"]}
                for item in self.manifest["artifacts"]
            ]
            assets.append({"name": "manifest.json", "digest": "sha256:" + hashlib.sha256(manifest).hexdigest(),
                           "size": len(manifest)})
            if self.bad_asset:
                assets[0]["digest"] = "sha256:" + "d" * 64
            return json.dumps({"isDraft": False, "isPrerelease": False, "tagName": sync.RELEASE,
                               "assets": assets})
        if args[:2] == ("run", "view"):
            return json.dumps({"headSha": self.run_sha, "status": "completed",
                               "conclusion": "success", "workflowName": "Native Playtest"})
        if args[:2] == ("release", "download"):
            name = args[args.index("--pattern") + 1]
            directory = Path(args[args.index("--dir") + 1])
            self.downloads.append(name)
            data = json.dumps(self.manifest).encode() if name == "manifest.json" else self.payloads[name]
            (directory / name).write_bytes(data)
            return ""
        raise AssertionError(args)


class SyncNativePlaytestTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.output = Path(self.directory.name)
        self.release = FakeRelease()

    def write_originals(self):
        for path in sync.ARTIFACTS:
            target = self.output / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"old")

    def test_installs_verified_packages_and_skips_matching_downloads(self):
        self.assertEqual(sync.sync(self.output, self.release), self.release.run_sha)
        for path in sync.ARTIFACTS:
            self.assertEqual((self.output / path).read_bytes(), self.release.payloads[Path(path).name])
        self.assertEqual(json.loads((self.output / sync.RECEIPT).read_text()), self.release.manifest)
        self.release.downloads.clear()
        sync.sync(self.output, self.release)
        self.assertEqual(self.release.downloads, ["manifest.json"])

    def test_bad_download_does_not_replace_any_existing_package(self):
        self.write_originals()
        self.release.payloads[Path(sync.ARTIFACTS[1]).name] = b"corrupt"
        with self.assertRaisesRegex(ValueError, "failed verification"):
            sync.sync(self.output, self.release)
        self.assertTrue(all((self.output / path).read_bytes() == b"old" for path in sync.ARTIFACTS))
        self.assertFalse((self.output / sync.RECEIPT).exists())

    def test_rejects_wrong_workflow_sha_and_unexpected_paths(self):
        self.release.run_sha = "d" * 40
        with self.assertRaisesRegex(ValueError, "exact-SHA"):
            sync.sync(self.output, self.release)
        self.release.run_sha = self.release.manifest["source_sha"]
        self.release.manifest["artifacts"][0]["path"] = "../unexpected.zip"
        with self.assertRaisesRegex(ValueError, "artifact path"):
            sync.sync(self.output, self.release)
        self.assertFalse((self.output / sync.RECEIPT).exists())

    def test_rejects_wrong_expected_sha_or_published_asset(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            sync.sync(self.output, self.release, expected_sha="d" * 40)
        self.release.bad_asset = True
        with self.assertRaisesRegex(ValueError, "asset metadata"):
            sync.sync(self.output, self.release)
        self.assertFalse((self.output / sync.RECEIPT).exists())

    def test_failed_install_restores_originals(self):
        self.write_originals()
        replace = sync.os.replace
        failed = False

        def fail_once(source, target):
            nonlocal failed
            if not failed and Path(source).name == Path(sync.ARTIFACTS[1]).name:
                failed = True
                raise OSError("simulated replacement failure")
            return replace(source, target)

        with patch.object(sync.os, "replace", fail_once):
            with self.assertRaisesRegex(OSError, "simulated"):
                sync.sync(self.output, self.release)
        self.assertTrue(all((self.output / path).read_bytes() == b"old" for path in sync.ARTIFACTS))
        self.assertFalse(list(self.output.glob(".native-playtest-sync-*")))
