"""Observe a packaged Windows client from outside the game process.

Pillow is a development-only dependency. Captured samples are not GPU
presentation timestamps; review the saved frames before interpreting a change.
"""

import argparse
import ctypes
from ctypes import wintypes
from functools import cache
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from packaged_provenance import digest, verify, verify_runtime


KEYS = {"enter": 0x0D, "escape": 0x1B, "space": 0x20, "tab": 0x09,
        "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28}


def region_box(size, region):
    if (not isinstance(region, list) or len(region) != 4 or
            any(not isinstance(v, (int, float)) for v in region)):
        raise ValueError("region must contain four normalized coordinates")
    x0, y0, x1, y1 = region
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise ValueError("region is outside the client")
    w, h = size
    box = (int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))
    if box[0] == box[2] or box[1] == box[3]:
        raise ValueError("region is too small")
    return box


def difference(first, second, region):
    from PIL import ImageChops, ImageStat
    box = region_box(first.size, region)
    diff = ImageChops.difference(first.crop(box), second.crop(box))
    return sum(ImageStat.Stat(diff).mean) / 3


def visible_scene(image):
    from PIL import ImageStat
    center = image.crop(region_box(image.size, [.05, .05, .95, .95])).convert("L")
    stat = ImageStat.Stat(center)
    bright = sum(center.histogram()[32:]) / (center.width * center.height)
    return stat.var[0] > 100 and bright > .12


def response_candidate(baseline, frames, region, minimum):
    """Find two consecutive changed samples, not a claimed animation pose."""
    noise = max((difference(baseline[0], frame, region) for frame in baseline[1:]), default=0)
    threshold = max(minimum, noise * 3)
    previous = None
    for index, (_, image) in enumerate(frames):
        delta = difference(baseline[0], image, region)
        if delta >= threshold:
            if previous is not None:
                return {"sample_index": previous, "idle_delta": noise, "threshold": threshold}
            previous = index
        else:
            previous = None
    return {"sample_index": None, "idle_delta": noise, "threshold": threshold}


def validate_scenario(spec):
    region_box((640, 360), spec.get("region", [0, 0, 1, 1]))
    actions = spec.get("actions", [])
    if not isinstance(actions, list) or len(actions) > 20:
        raise ValueError("scenario must contain at most 20 actions")
    for action in actions:
        if ("key" in action) == ("click" in action):
            raise ValueError("each action needs exactly one key or click")
        if "key" in action and action["key"] not in KEYS:
            raise ValueError("unsupported key")
        if "click" in action:
            p = action["click"]
            if not isinstance(p, list) or len(p) != 2 or not all(0 <= v < 1 for v in p):
                raise ValueError("click must be a normalized point")
        if not 100 <= action.get("duration_ms", 1200) <= 5000:
            raise ValueError("action duration must be 100-5000 ms")
        if not 0 <= action.get("wait_ms", 500) <= 15000:
            raise ValueError("action wait must be 0-15000 ms")
        if "region" in action:
            region_box((640, 360), action["region"])
    if not 0 < spec.get("minimum_delta", 3) <= 255:
        raise ValueError("minimum_delta must be in (0, 255]")


class ScreenGrab:
    """Copy the visible desktop region into a reusable, top-down DIB."""

    def __init__(self):
        self.u = ctypes.WinDLL("user32", use_last_error=True)
        self.g = ctypes.WinDLL("gdi32", use_last_error=True)
        handle = ctypes.c_void_p
        self.u.GetDC.argtypes = [wintypes.HWND]
        self.u.GetDC.restype = handle
        self.u.ReleaseDC.argtypes = [wintypes.HWND, handle]
        self.g.CreateCompatibleDC.argtypes = [handle]
        self.g.CreateCompatibleDC.restype = handle
        self.g.SelectObject.argtypes = [handle, handle]
        self.g.SelectObject.restype = handle
        self.g.DeleteObject.argtypes = [handle]
        self.g.DeleteDC.argtypes = [handle]
        self.g.SetStretchBltMode.argtypes = [handle, ctypes.c_int]
        self.g.StretchBlt.argtypes = [handle, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                      handle, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                      wintypes.DWORD]
        self.g.CreateDIBSection.argtypes = [handle, ctypes.c_void_p, wintypes.UINT,
                                            ctypes.POINTER(handle), handle, wintypes.DWORD]
        self.g.CreateDIBSection.restype = handle

        class Header(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG),
                        ("height", wintypes.LONG), ("planes", wintypes.WORD),
                        ("bits", wintypes.WORD), ("compression", wintypes.DWORD),
                        ("image_size", wintypes.DWORD), ("xppm", wintypes.LONG),
                        ("yppm", wintypes.LONG), ("used", wintypes.DWORD),
                        ("important", wintypes.DWORD)]

        self.screen = self.u.GetDC(None)
        self.dc = self.g.CreateCompatibleDC(self.screen) if self.screen else None
        self.bits = handle()
        header = Header(ctypes.sizeof(Header), 640, -360, 1, 32, 0, 0, 0, 0, 0, 0)
        self.bitmap = self.g.CreateDIBSection(self.screen, ctypes.byref(header), 0,
                                               ctypes.byref(self.bits), None, 0) if self.dc else None
        self.old = self.g.SelectObject(self.dc, self.bitmap) if self.bitmap else None
        if not self.screen or not self.dc or not self.bitmap or not self.old:
            self.close()
            raise RuntimeError("could not initialize desktop capture")
        self.g.SetStretchBltMode(self.dc, 3)

    def capture(self, box):
        from PIL import Image
        left, top, right, bottom = box
        start = time.perf_counter_ns()
        # SRCCOPY | CAPTUREBLT captures what is visible, not an offscreen game buffer.
        if not self.g.StretchBlt(self.dc, 0, 0, 640, 360, self.screen, left, top,
                                  right - left, bottom - top, 0x40CC0020):
            raise RuntimeError("desktop region capture failed")
        self.g.GdiFlush()
        raw = ctypes.string_at(self.bits, 640 * 360 * 4)
        end = time.perf_counter_ns()
        return (start, end), Image.frombytes("RGB", (640, 360), raw, "raw", "BGRX")

    def close(self):
        if self.old and self.dc:
            self.g.SelectObject(self.dc, self.old)
        if self.bitmap:
            self.g.DeleteObject(self.bitmap)
        if self.dc:
            self.g.DeleteDC(self.dc)
        if self.screen:
            self.u.ReleaseDC(None, self.screen)
        self.old = self.bitmap = self.dc = self.screen = None


class Desktop:
    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("interactive observation requires Windows")
        self.u = ctypes.WinDLL("user32", use_last_error=True)
        self.u.GetForegroundWindow.restype = wintypes.HWND
        self.u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.u.GetWindowThreadProcessId.restype = wintypes.DWORD
        self.u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.u.IsWindowVisible.argtypes = [wintypes.HWND]
        self.u.IsIconic.argtypes = [wintypes.HWND]
        self.u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        self.u.SetForegroundWindow.argtypes = [wintypes.HWND]
        self.u.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        self.u.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        self.u.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        self.u.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        self.u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self.u.OpenInputDesktop.restype = wintypes.HANDLE
        self.u.CloseDesktop.argtypes = [wintypes.HANDLE]
        if hasattr(self.u, "SetProcessDpiAwarenessContext"):
            self.u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        handle = self.u.OpenInputDesktop(0, False, 0x100)
        if not handle:
            raise RuntimeError("interactive input desktop is unavailable")
        self.u.CloseDesktop(handle)
        self.grabber = None
        self.focus_trace = []
        self.u.WindowFromPoint.argtypes = [wintypes.POINT]
        self.u.WindowFromPoint.restype = wintypes.HWND
        self.u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        self.u.GetAncestor.restype = wintypes.HWND

    def pid(self, hwnd):
        pid = wintypes.DWORD()
        if hwnd:
            self.u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def has_focus(self, hwnd, pid):
        return self.u.GetForegroundWindow() == hwnd and self.pid(hwnd) == pid

    def find(self, pid):
        found = []
        callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        @callback
        def visit(hwnd, _):
            if self.pid(hwnd) == pid and self.u.IsWindowVisible(hwnd):
                title = ctypes.create_unicode_buffer(256)
                if self.u.GetWindowTextW(hwnd, title, len(title)) and title.value == "Dungeon Drifters":
                    found.append(hwnd)
            return True

        self.u.EnumWindows(visit, 0)
        return found[0] if found else None

    def idle_ms(self):
        class LastInput(ctypes.Structure):
            _fields_ = [("size", wintypes.UINT), ("time", wintypes.DWORD)]

        info = LastInput()
        info.size = ctypes.sizeof(info)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetTickCount.restype = wintypes.DWORD
        if not self.u.GetLastInputInfo(ctypes.byref(info)):
            return None
        return (kernel.GetTickCount() - info.time) & 0xffffffff

    def wait_for_idle(self, timeout=10):
        until = time.perf_counter() + timeout
        while time.perf_counter() <= until:
            idle = self.idle_ms()
            if idle is None:
                return False
            if idle >= 5000:
                return True
            time.sleep(.1)
        return False

    def focus(self, hwnd, pid, manual=False):
        if self.has_focus(hwnd, pid):
            return
        if manual:
            print("Focus the launched Dungeon Drifters window within 90 seconds.",
                  file=sys.stderr, flush=True)
            self.focus_trace.append({"manual_focus_wait": True})
            until = time.perf_counter() + 90
            while time.perf_counter() < until:
                if self.has_focus(hwnd, pid):
                    return
                time.sleep(.05)
            raise RuntimeError("manual focus timed out; no input sent")
        idle = self.idle_ms()
        if idle is None or idle < 5000:
            raise RuntimeError("desktop is active; no focus or input requested")
        if self.u.IsIconic(hwnd):
            self.u.ShowWindow(hwnd, 9)
        self.focus_trace.append({"direct_result": bool(self.u.SetForegroundWindow(hwnd)),
                                 "foreground_pid": self.pid(self.u.GetForegroundWindow())})
        until = time.perf_counter() + 2
        while time.perf_counter() < until:
            if self.has_focus(hwnd, pid):
                return
            time.sleep(.02)
        raise RuntimeError("could not focus the launched game; no input sent")

    def rect(self, hwnd):
        r = wintypes.RECT()
        p = wintypes.POINT()
        if not self.u.GetClientRect(hwnd, ctypes.byref(r)) or not self.u.ClientToScreen(hwnd, ctypes.byref(p)):
            raise RuntimeError("cannot locate game client")
        if r.right < 100 or r.bottom < 100:
            raise RuntimeError("game client is minimized or too small")
        return (p.x, p.y, p.x + r.right, p.y + r.bottom)

    def capture(self, hwnd, pid):
        if not self.has_focus(hwnd, pid):
            raise RuntimeError("game lost foreground; capture and input stopped")
        box = self.rect(hwnd)
        if self.grabber is None:
            self.grabber = ScreenGrab()
        timing, image = self.grabber.capture(box)
        if not self.has_focus(hwnd, pid):
            raise RuntimeError("foreground changed during capture")
        return timing, image

    def close(self):
        if self.grabber is not None:
            self.grabber.close()
            self.grabber = None

    def prepare(self, hwnd, pid, action):
        if not self.has_focus(hwnd, pid):
            raise RuntimeError("game lost foreground; no input sent")
        if "click" not in action:
            return
        left, top, right, bottom = self.rect(hwnd)
        x, y = action["click"]
        point = wintypes.POINT(left + int((right - left) * x), top + int((bottom - top) * y))
        if not self.u.SetCursorPos(point.x, point.y):
            raise RuntimeError("could not position cursor")
        # Allow the game to process hover before the observation baseline.
        time.sleep(.1)
        if self.u.GetAncestor(self.u.WindowFromPoint(point), 2) != hwnd or not self.has_focus(hwnd, pid):
            raise RuntimeError("click point is not on the foreground game")

    def send(self, hwnd, pid, action):
        if not self.has_focus(hwnd, pid):
            raise RuntimeError("game lost foreground; no input sent")
        ptr = ctypes.c_size_t

        class Mouse(ctypes.Structure):
            _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("data", wintypes.DWORD),
                        ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ptr)]

        class Key(ctypes.Structure):
            _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("extra", ptr)]

        class Hardware(ctypes.Structure):
            _fields_ = [("msg", wintypes.DWORD), ("lo", wintypes.WORD), ("hi", wintypes.WORD)]

        class Union(ctypes.Union):
            _fields_ = [("mouse", Mouse), ("key", Key), ("hardware", Hardware)]

        class Input(ctypes.Structure):
            _fields_ = [("type", wintypes.DWORD), ("value", Union)]

        events = (Input * 2)()
        if "key" in action:
            vk = KEYS[action["key"]]
            self.u.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
            scan = self.u.MapVirtualKeyW(vk, 0)
            flags = 0x0008 | (0x0001 if action["key"] in ("left", "up", "right", "down") else 0)
            for i in range(2):
                events[i].type = 1
                events[i].value.key = Key(0, scan, flags | (0x0002 if i else 0), 0, 0)
        else:
            left, top, right, bottom = self.rect(hwnd)
            x, y = action["click"]
            point = wintypes.POINT(left + int((right - left) * x), top + int((bottom - top) * y))
            current = wintypes.POINT()
            if not self.u.GetCursorPos(ctypes.byref(current)) or (current.x, current.y) != (point.x, point.y):
                raise RuntimeError("cursor moved after the observation baseline")
            if self.u.GetAncestor(self.u.WindowFromPoint(point), 2) != hwnd or not self.has_focus(hwnd, pid):
                raise RuntimeError("click point is not on the foreground game")
            for i, flag in enumerate((0x0002, 0x0004)):
                events[i].type = 0
                events[i].value.mouse = Mouse(0, 0, 0, flag, 0, 0)
        self.u.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
        dispatch = time.perf_counter_ns()
        if self.u.SendInput(2, events, ctypes.sizeof(Input)) != 2:
            raise RuntimeError("input delivery failed")
        return dispatch


def input_baseline(desktop, hwnd, pid, action):
    desktop.prepare(hwnd, pid, action)
    baseline = []
    for _ in range(3):
        _, image = desktop.capture(hwnd, pid)
        baseline.append(image)
        time.sleep(.02)
    return baseline


class Counters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in (
            "peak_working", "working", "peak_paged", "paged", "peak_nonpaged",
            "nonpaged", "pagefile", "peak_pagefile", "private")]


@cache
def memory_api():
    api = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    api.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    return api


def memory(process):
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    if not memory_api()(wintypes.HANDLE(int(process._handle)), ctypes.byref(counters), counters.cb):
        return None
    return {"working_bytes": counters.working, "peak_working_bytes": counters.peak_working,
            "private_bytes": counters.private}


def ensure_parent_console():
    """Let SDL attach to our console and write to the child's redirected stderr."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetConsoleCP.restype = wintypes.UINT
    if kernel.GetConsoleCP():
        return False
    if not kernel.AllocConsole():
        raise RuntimeError("could not allocate a console for SDL policy logging")
    kernel.GetConsoleWindow.restype = wintypes.HWND
    window = kernel.GetConsoleWindow()
    if window:
        user = ctypes.WinDLL("user32", use_last_error=True)
        user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user.ShowWindow(window, 0)
    return True


def release_parent_console():
    ctypes.WinDLL("kernel32", use_last_error=True).FreeConsole()


def run(args):
    try:
        from PIL import Image  # noqa: F401
    except ImportError as exc:
        raise ValueError("Pillow is required for visible-frame capture") from exc
    spec_path = args.scenario.resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    validate_scenario(spec)
    exe = args.exe.resolve()
    manifest = exe.parent / "game-data" / "game-manifest.json"
    if not exe.is_file() or not manifest.is_file():
        raise ValueError("expected a packaged executable and adjacent game-data manifest")
    provenance = json.loads(args.provenance.read_text(encoding="utf-8"))
    verify(provenance, args.variant, exe, manifest)
    desktop = Desktop()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    profile = output / "profile"
    profile.mkdir()
    if args.profile:
        shutil.copyfile(args.profile, profile / "profile.json")
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("DD_RESOURCE_", "DD_R4_", "DD_PRESENTATION_"))}
    env["SDL_LOGGING"] = "app=info"
    if args.variant == "deadline":
        env.update(DD_RESOURCE_POLICY="deadline", DD_RESOURCE_WORKERS="2",
                   DD_RESOURCE_REPRESENTATION="canonical", DD_RESOURCE_UPLOAD="one")
    report = {"executable": str(exe), "executable_sha256": digest(exe),
              "manifest_sha256": digest(manifest), "scenario_sha256": digest(spec_path),
              "profile_sha256": digest(args.profile) if args.profile else None,
              "provenance_sha256": digest(args.provenance), "declared_variant": args.variant,
              "declared_source_sha": provenance["declared_source_sha"],
              "semantic_review_required": True, "capture": "visible desktop GDI 640x360 sampled",
              "clock": "perf_counter_ns", "actions": []}
    process = hwnd = None
    allocated_console = False
    log_path = output / "process.log"
    log_file = log_path.open("wb")
    try:
        if not desktop.wait_for_idle():
            raise RuntimeError("desktop remained active; game was not launched")
        allocated_console = ensure_parent_console()
        launch = time.perf_counter_ns()
        process = subprocess.Popen([str(exe), "--profile-dir", str(profile)], cwd=exe.parent, env=env,
                                   stdout=log_file, stderr=subprocess.STDOUT)
        until = time.perf_counter() + 20
        while time.perf_counter() < until and process.poll() is None:
            hwnd = desktop.find(process.pid)
            if hwnd:
                break
            time.sleep(.05)
        if not hwnd:
            raise RuntimeError("game window did not appear")
        report["window_ms"] = (time.perf_counter_ns() - launch) / 1e6
        focus_start = time.perf_counter_ns()
        desktop.focus(hwnd, process.pid, args.manual_focus)
        report["focus_wait_ms"] = (time.perf_counter_ns() - focus_start) / 1e6
        # A manual focus wait must not consume the separate frame deadline.
        until = time.perf_counter() + 20
        visible_start = None
        visible_count = 0
        while time.perf_counter() < until and process.poll() is None:
            timing, image = desktop.capture(hwnd, process.pid)
            if visible_scene(image):
                if visible_start is None:
                    visible_start = timing[1]
                visible_count += 1
                if visible_count >= 3:
                    elapsed = (visible_start - launch) / 1e6
                    if desktop.focus_trace and desktop.focus_trace[0].get("manual_focus_wait"):
                        report["visible_after_launch_ms"] = elapsed
                        report["startup_measurement"] = "manual focus; upper bound only"
                    else:
                        report["first_nonblank_ms"] = elapsed
                    image.save(output / "first.png")
                    break
            else:
                visible_start = None
                visible_count = 0
            time.sleep(.02)
        else:
            raise RuntimeError("no nonblank game frame observed")
        region = spec.get("region", [0, 0, 1, 1])
        unverified_action = None
        for number, action in enumerate(spec.get("actions", [])):
            time.sleep(action.get("wait_ms", 500) / 1000)
            baseline = input_baseline(desktop, hwnd, process.pid, action)
            dispatch = desktop.send(hwnd, process.pid, action)
            end = dispatch + int(action.get("duration_ms", 1200) * 1e6)
            frames = []
            samples = []
            while time.perf_counter_ns() < end and process.poll() is None:
                timing, image = desktop.capture(hwnd, process.pid)
                frames.append((timing, image))
                samples.append({"start_ms": (timing[0] - dispatch) / 1e6,
                                "end_ms": (timing[1] - dispatch) / 1e6,
                                "memory": memory(process)})
                time.sleep(.002)
            if not frames:
                raise RuntimeError("game exited during action")
            candidate = response_candidate(baseline, frames, action.get("region", region),
                                           spec.get("minimum_delta", 3))
            index = candidate["sample_index"]
            candidate["first_changed_by_ms"] = samples[index]["end_ms"] if index is not None else None
            folder = output / ("action-%02d" % number)
            folder.mkdir()
            baseline[0].save(folder / "baseline.png")
            for i, (_, image) in enumerate(frames):
                image.save(folder / ("%04d.png" % i), compress_level=1)
            report["actions"].append({"name": action.get("name", str(number)), "dispatch": action,
                                      "response_candidate": candidate, "samples": samples})
            if action.get("expect_change", True) and index is None:
                unverified_action = action.get("name", str(number))
                break
        if args.idle_ms:
            idle_start = time.perf_counter_ns()
            idle_end = idle_start + args.idle_ms * 1_000_000
            report["idle_samples"] = []
            while time.perf_counter_ns() < idle_end:
                if process.poll() is not None or not desktop.has_focus(hwnd, process.pid):
                    raise RuntimeError("game exited or lost foreground during idle observation")
                report["idle_samples"].append({
                    "elapsed_ms": (time.perf_counter_ns() - idle_start) / 1e6,
                    "memory": memory(process),
                })
                time.sleep(min(1, max(0, (idle_end - time.perf_counter_ns()) / 1e9)))
            if process.poll() is None:
                report["idle_final_memory"] = memory(process)
        if unverified_action is not None:
            raise RuntimeError("no sustained visual response for " + unverified_action)
        report["final_memory"] = memory(process) if process.poll() is None else None
        if process.poll() is not None:
            raise RuntimeError("game exited before the observer requested closure")
        report["outcome"] = "capture_complete"
    except (OSError, RuntimeError, ValueError) as exc:
        report["outcome"] = "incomplete"
        report["error"] = str(exc)
    finally:
        desktop.close()
        if process is not None and process.poll() is None:
            if hwnd and desktop.pid(hwnd) == process.pid:
                desktop.u.PostMessageW(hwnd, 0x0010, 0, 0)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                report["forced_termination"] = True
        log_file.close()
        if allocated_console:
            release_parent_console()
        try:
            verify_runtime(args.variant, log_path.read_text(encoding="utf-8", errors="replace"))
            if process is not None and (process.returncode != 0 or report.get("forced_termination")):
                raise ValueError("game did not close normally")
        except ValueError as exc:
            report["outcome"] = "incomplete"
            report["runtime_error"] = str(exc)
        report["exit_code"] = process.returncode if process else None
        report["focus_trace"] = desktop.focus_trace
        (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(output / "report.json")
    return 0 if report["outcome"] == "capture_complete" else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--scenario", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--provenance", type=Path, required=True)
    parser.add_argument("--variant", choices=("original", "shared", "deadline", "authored"), required=True)
    parser.add_argument("--allow-focus", action="store_true",
                        help="allow focusing the new game window and sending the scenario inputs")
    parser.add_argument("--manual-focus", action="store_true",
                        help="wait for the user to focus the game instead of requesting activation")
    parser.add_argument("--idle-ms", type=int, default=0,
                        help="observe post-action memory for up to 30000 ms")
    args = parser.parse_args()
    if not args.allow_focus:
        parser.error("--allow-focus is required for an interactive run")
    if not 0 <= args.idle_ms <= 30000:
        parser.error("--idle-ms must be between 0 and 30000")
    try:
        return run(args)
    except (OSError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
