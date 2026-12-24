import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from packaged_provenance import check_configuration, collect, verify, verify_runtime


class PackagedProvenanceTests(unittest.TestCase):
    def test_configuration_rejects_wrong_variant_and_debug(self):
        values = {"CMAKE_BUILD_TYPE": "Release", "DD_PRESENTATION_PROOF": "ON",
                  "DD_RESOURCE_EXPERIMENT": "OFF"}
        check_configuration("shared", values)
        check_configuration("shared", dict(values, DD_PRESENTATION_PROOF="TRUE",
                                           DD_RESOURCE_EXPERIMENT="FALSE"))
        with self.assertRaises(ValueError):
            check_configuration("deadline", values)
        with self.assertRaises(ValueError):
            check_configuration("shared", dict(values, CMAKE_BUILD_TYPE="Debug"))

    def test_artifact_identity_is_checked_at_collection_and_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "CMakeCache.txt"
            cache.write_text("CMAKE_BUILD_TYPE:STRING=Release\n"
                             "DD_PRESENTATION_PROOF:BOOL=OFF\n"
                             "DD_RESOURCE_EXPERIMENT:BOOL=OFF\n", encoding="utf-8")
            built, exe = root / "built.exe", root / "game.exe"
            built.write_bytes(b"client")
            exe.write_bytes(b"client")
            data = root / "game-data"
            data.mkdir()
            manifest = data / "game-manifest.json"
            asset = data / "asset"
            asset.write_bytes(b"art")
            manifest.write_text(json.dumps({"asset": hashlib.sha256(b"art").hexdigest()}),
                                encoding="utf-8")
            record = collect("original", "a" * 40, cache, built, exe)
            self.assertEqual(record["executable_sha256"], hashlib.sha256(b"client").hexdigest())
            verify(record, "original", exe, manifest)
            asset.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify(record, "original", exe, manifest)
            asset.write_bytes(b"art")
            extra = data / "unexpected"
            extra.write_bytes(b"extra")
            with self.assertRaises(ValueError):
                verify(record, "original", exe, manifest)
            extra.unlink()
            exe.write_bytes(b"different")
            with self.assertRaises(ValueError):
                verify(record, "original", exe, manifest)
            with self.assertRaises(ValueError):
                collect("original", "a" * 40, cache, built, exe)
            with self.assertRaises(ValueError):
                collect("original", "short", cache, built, exe)

    def test_runtime_requires_effective_deadline_markers_and_no_fallback(self):
        markers = ("DD_R4|RESOURCE_MODE|deadline|canonical|2-workers\n"
                   "DD_R4|UPLOAD_MODE|one\nDD_R4|BUDGET_MIB|256")
        verify_runtime("deadline", markers)
        with self.assertRaises(ValueError):
            verify_runtime("deadline", markers.replace("2-workers", "1-worker"))
        with self.assertRaises(ValueError):
            verify_runtime("shared", "Portable presentation unavailable")
        with self.assertRaises(ValueError):
            verify_runtime("original", markers)
        for failure in ("RESOURCE_FALLBACK", "RESOURCE_TIMEOUT", "RESOURCE_ERROR",
                        "WORKER_ERROR", "FAULT"):
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                verify_runtime("deadline", markers + "\nDD_R4|" + failure + "|")

    def test_authored_product_requires_distinct_configuration_and_live_batch(self):
        values = {"CMAKE_BUILD_TYPE": "Release", "DD_PRESENTATION_PROOF": "OFF",
                  "DD_RESOURCE_EXPERIMENT": "OFF", "DD_AUTHORED_PRESENTATION": "ON"}
        check_configuration("authored", values)
        with self.assertRaises(ValueError):
            check_configuration("original", values)
        with self.assertRaises(ValueError):
            check_configuration("authored", dict(values, DD_AUTHORED_PRESENTATION="OFF"))
        marker = "DD_NATIVE|PRESENTATION|authored|resource=off\nDD_NATIVE|AUTHORED_BATCH|woodland-road|1"
        verify_runtime("authored", marker)
        for log in ("", marker.split("\n")[0], marker + "\nDD_NATIVE|AUTHORED_DRAW_FAILED"):
            with self.subTest(log=log), self.assertRaises(ValueError):
                verify_runtime("authored", log)


if __name__ == "__main__":
    unittest.main()
