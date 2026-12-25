import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tools.cli404.context import Workspace
from tools.cli404.diagnostics import Check
from tools.cli404.manifest import DEFAULT
from tools.cli404.orchestration import build_targets
from tools.cli404.product import windows_snapshot


class CliProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Workspace(Path(self.temp.name), "python", "windows")

    def write(self, name, text):
        path = self.workspace.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_windows_snapshot_includes_cli_contents_and_inventory(self):
        self.write("web/play/woodland/catalog.json", '{"clips":{}}')
        self.write("res/environments/environments.json", '{"assets":{}}')
        self.write("native/presentation/ui_assets.json", "{}")
        self.write("tools/cli404/manifest.py", "original")
        self.write("tools/cli404/orchestration.py", "original")
        native = ("root/web/play/woodland/catalog.json", "root/res/environments/environments.json",
                  "root/native/presentation/ui_assets.json")
        cli = ["root/tools/cli404/manifest.py", "root/tools/cli404/orchestration.py"]

        def enumerate_cli(repo, *args):
            return () if "--others" in args else tuple(cli)

        with patch("tools.cli404.product.git_files", side_effect=lambda repo, *args: native), \
                patch("tools.cli404.android.git_files", side_effect=enumerate_cli):
            before = windows_snapshot(self.workspace)
            self.assertIn("tools/cli404/manifest.py", before)
            self.write("tools/cli404/manifest.py", "changed")
            self.assertNotEqual(before, windows_snapshot(self.workspace))
            self.write("tools/cli404/manifest.py", "original")
            self.write("tools/cli404/new.py", "new")
            cli.append("root/tools/cli404/new.py")
            self.assertNotEqual(before, windows_snapshot(self.workspace))
            cli.remove("root/tools/cli404/new.py")
            cli.remove("root/tools/cli404/orchestration.py")
            self.assertNotEqual(before, windows_snapshot(self.workspace))

    def test_windows_build_rejects_cli_drift_before_recording(self):
        inspector = Mock()
        inspector.check.side_effect = lambda key: Check(key, "required", "ok", "pass", "")
        runner = Mock()
        runner.run.return_value = 0
        store = Mock()
        store.allocate.return_value = {}
        snapshots = ({"tools/cli404/manifest.py": "a" * 64}, {"tools/cli404/manifest.py": "b" * 64})
        with patch("tools.cli404.product.windows_snapshot", side_effect=snapshots), \
                patch("tools.cli404.product.verify_product_build") as verify:
            result = build_targets(("windows",), DEFAULT, self.workspace, inspector, runner, lambda _: None,
                                   store=store, source=lambda _: ("a" * 40, "dirty"), authored=True)
        self.assertEqual(result, 5)
        verify.assert_not_called()
        store.record.assert_not_called()
