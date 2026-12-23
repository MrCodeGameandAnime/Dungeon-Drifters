import json
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

try:
    from PIL import Image
except ImportError:
    Image = None

from packaged_observer import Desktop, difference, region_box, response_candidate, validate_scenario, visible_scene
from packaged_scenarios import stable_profile


class PackagedObserverTests(unittest.TestCase):
    def test_fixture_timestamp_does_not_change_profile_payload(self):
        first = {"saved_at": "first", "payload": {"level": 1}, "payload_sha256": "unchanged"}
        second = dict(first, saved_at="second")
        encoded = stable_profile(json.dumps(first))
        self.assertEqual(encoded, stable_profile(json.dumps(second)))
        self.assertEqual(json.loads(encoded)["payload"], first["payload"])
        self.assertEqual(json.loads(encoded)["payload_sha256"], first["payload_sha256"])

    def test_only_the_game_window_can_receive_input(self):
        desktop = Desktop.__new__(Desktop)
        desktop.u = SimpleNamespace(GetForegroundWindow=lambda: 10)
        desktop.pid = lambda hwnd: 42
        self.assertTrue(desktop.has_focus(10, 42))
        self.assertFalse(desktop.has_focus(11, 42))
        self.assertFalse(desktop.has_focus(10, 43))

    def test_idle_guard_does_not_accept_active_or_unknown_desktops(self):
        desktop = Desktop.__new__(Desktop)
        desktop.idle_ms = lambda: None
        self.assertFalse(desktop.wait_for_idle())
        desktop.idle_ms = lambda: 5000
        self.assertTrue(desktop.wait_for_idle())
        desktop.idle_ms = lambda: 0
        self.assertFalse(desktop.wait_for_idle(timeout=0))

    def test_normalized_region(self):
        self.assertEqual(region_box((640, 360), [.25, .25, .75, .75]), (160, 90, 480, 270))
        for region in ([0, 0, 0, 1], [-.1, 0, 1, 1], [0, 0, 2, 1], [0, 1]):
            with self.assertRaises(ValueError):
                region_box((640, 360), region)

    @unittest.skipIf(Image is None, "Pillow is required for image observer tests")
    def test_requires_two_samples_above_idle_noise(self):
        black = Image.new("RGB", (20, 20), "black")
        noise = Image.new("RGB", (20, 20), (2, 2, 2))
        white = Image.new("RGB", (20, 20), "white")
        region = [0, 0, 1, 1]
        self.assertEqual(difference(black, white, region), 255)
        result = response_candidate([black, noise], [((0, 1), white), ((2, 3), black)], region, 3)
        self.assertIsNone(result["sample_index"])
        result = response_candidate([black, noise], [((0, 1), black), ((2, 3), white),
                                                     ((4, 5), white)], region, 3)
        self.assertEqual(result["sample_index"], 1)
        self.assertEqual(result["threshold"], 6)

    @unittest.skipIf(Image is None, "Pillow is required for image observer tests")
    def test_black_window_border_is_not_a_visible_scene(self):
        image = Image.new("RGB", (640, 360), "black")
        image.paste("white", (0, 0, 640, 2))
        self.assertFalse(visible_scene(image))
        image.paste("gray", (100, 70, 500, 300))
        self.assertTrue(visible_scene(image))

    def test_scenario_rejects_ambiguous_or_unbounded_inputs(self):
        validate_scenario({"actions": [{"key": "enter"}, {"click": [.5, .5]}]})
        for action in ({"key": "enter", "click": [.5, .5]}, {"key": "other"},
                       {"click": [1, .5]}, {"key": "enter", "duration_ms": 5001},
                       {"key": "enter", "region": [0, 0, 0, 1]}):
            with self.assertRaises(ValueError):
                validate_scenario({"actions": [action]})

    @unittest.skipUnless(sys.platform == "win32", "Windows console contract")
    def test_sdl_console_attachment_preserves_redirected_output(self):
        # The child emulates SDL's AttachConsole and WriteFile path.
        child = """
import ctypes
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.AttachConsole(0xffffffff)
k.GetStdHandle.restype = ctypes.c_void_p
handle = k.GetStdHandle(-12)
data = ctypes.create_string_buffer(b"DD-console-marker")
written = ctypes.c_ulong()
assert k.WriteFile(ctypes.c_void_p(handle), data, 17, ctypes.byref(written), None)
"""
        parent = """
import subprocess, sys, tempfile
from pathlib import Path
from packaged_observer import ensure_parent_console, release_parent_console
allocated = ensure_parent_console()
try:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "log"
        with path.open("wb") as log:
            subprocess.run([sys.executable, "-c", sys.argv[1]], stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=10)
        assert path.read_bytes() == b"DD-console-marker"
finally:
    if allocated:
        release_parent_console()
"""
        result = subprocess.run([sys.executable, "-B", "-c", parent, child],
                                cwd=Path(__file__).resolve().parent,
                                creationflags=subprocess.CREATE_NO_WINDOW, timeout=20)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
