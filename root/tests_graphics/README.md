# Dungeon Drifters graphical tests

This directory owns graphical regression, integration, rendering, interaction and performance tests. The engine tests live in `root/tests/`. Browser runtime and bridge tests, the Classic campaign smoke, and shared browser build contracts live in `root/web_tests/`.

## Run the suite

Use Python 3.14 and Node 24. From `root/`, build and serve the normal browser distribution in one terminal.

```sh
python tools/build_browser_site.py --output web/dist
python -m http.server 8765 --bind 127.0.0.1 --directory web/dist
```

From `root/tests_graphics/` in another terminal, install the pinned dependency and run the suite against that server.

```sh
npm ci
npx playwright install chromium
npm test -- http://127.0.0.1:8765/
```

On Linux, use `npx playwright install --with-deps chromium` when the system dependencies are missing. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to use an already installed Chromium-based browser. Pass an optional evidence directory after the URL. The default is this directory's ignored `artifacts/`.

The live Woodland Road smoke uses the real Python bridge and synthetic browser profiles. The isolated G1 checks start their own loopback servers and exercise the mock lab's formation and depth ordering, resource feedback, focus, animation captures, interrupted remounts, DOM retention, responsive layout and performance. The composition runner verifies current HUD clearance and records viewport utilization. The older full-viewport thresholds applied before the contextual HUD was added. The benchmarks record timing and memory diagnostics for the fixture and check functional invariants. Timing measurements are advisory on hosted runners and do not qualify physical devices.

```sh
npm run test:projection
npm run benchmark
npm run diagnose-dom
```

For standalone G1 checks, each script in `qualification/` accepts the repository's `root/` directory and then an evidence directory. The originals and their recorded results remain in the G1 qualification archive. The retired G1.1 Canvas comparison requires its historical painter and remains with that archive.

## CI evidence

The independent **Graphics** job builds the normal distribution and runs this suite in parallel with **Tests** and **Profile Service (PostgreSQL)**. A failing graphical check fails the Graphics job even if other checks pass. The job uploads `graphics-qualification` on both success and failure, including build and browser logs, Woodland Road diagnostics, relevant screenshots, and lab evidence. A failed browser check captures screenshots of any test pages still open. The main Tests job continues to run the Classic smoke.
