"""Conformance tests for the bounded presentation bundle compiler."""

import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from build_presentation import (  # noqa: E402
    catalog_digest, compile_bundle, encode, load_catalog, png_dimensions, projection_digest,
    resolved_catalog_digest, scene_digest, source_file,
    validate_product_bundle,
)


class PresentationCompilerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog, cls.authored = load_catalog()

    def compile(self, catalog=None):
        return compile_bundle(catalog if catalog is not None else self.catalog,
                              self.authored, ROOT / "res")

    def test_determinism_and_source_ownership(self):
        original = copy.deepcopy(self.catalog)
        first = self.compile()
        self.assertEqual(encode(first), encode(self.compile()))
        self.assertEqual(self.catalog, original)
        bundle, maps, sources = first
        digest = bundle.pop("digest")
        self.assertEqual(digest, hashlib.sha256(encode(bundle)).hexdigest())
        self.assertEqual(set(bundle["scenes"]), {"woodland-road", "woodland-rest"})
        self.assertEqual(set(maps["browser"]), set(bundle["clips"]))
        self.assertEqual(set(maps["native"]), set(bundle["clips"]))
        for kind in ("clips", "actors", "actions", "scenes"):
            self.assertEqual(bundle["indices"][kind],
                             {key: index for index, key in enumerate(sorted(bundle[kind]))})
        self.assertIn("clips/branoc-idle", sources)

    def test_every_target_resolves_the_same_bytes(self):
        bundle, maps, _ = self.compile()
        for key, clip in bundle["clips"].items():
            with self.subTest(key=key):
                browser, native = maps["browser"][key], maps["native"][key]
                data = (ROOT / "res" / browser["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), clip["sha256"])
                self.assertEqual(browser["sha256"], native["sha256"])
                self.assertTrue(native["path"].isascii())
                self.assertEqual(png_dimensions(ROOT / "res" / browser["path"]), tuple(clip["image_size"]))

    def test_complete_approach_includes_all_actors_and_standard(self):
        bundle, maps, _ = compile_bundle(
            self.catalog, self.authored, ROOT / "res",
            scene_ids=tuple(self.catalog["scenes"]),
            actor_ids=tuple(self.catalog["actors"]), action_ids=tuple(self.catalog["actions"]))
        self.assertEqual(set(bundle["actors"]), set(self.catalog["actors"]))
        self.assertEqual(set(bundle["actions"]), set(self.catalog["actions"]))
        self.assertEqual(set(bundle["scenes"]), set(self.catalog["scenes"]))
        self.assertEqual([layer["clip"] for layer in bundle["scenes"]["hub-portal"]["before"]],
                         ["portal-current", "portal-motes"])
        self.assertIn("portal-chamber", maps["native"])
        self.assertEqual(bundle["scenes"]["lord-battlefield"]["standard"], "battle-standard")
        self.assertIn("battle-standard", maps["native"])
        self.assertEqual({layer["place"] for layer in bundle["actions"][
            "enemy_goblin_lord_move_black_banner_flame"]["layers"]}, {"standard"})

        catalog = copy.deepcopy(self.catalog)
        catalog["clips"] = {key: catalog["clips"][key] for key in bundle["clips"]}
        catalog.update(formations=bundle["formations"], boss_formation=bundle["boss_formation"],
                       catalog_sha256=catalog_digest(), projection_sha256=projection_digest())
        bundle.update(scope="approach", catalog_sha256=catalog_digest(), projection_sha256=projection_digest(),
                      scene_sha256=scene_digest(), resolved_catalog_sha256=resolved_catalog_digest())
        def sign(value):
            value.pop("digest", None)
            value["digest"] = hashlib.sha256(encode(value)).hexdigest()
        sign(bundle)
        validate_product_bundle(bundle, catalog)
        for field in ("scope", "catalog_sha256", "projection_sha256", "formations", "boss_formation",
                      "actors", "actions", "scenes", "footprints", "clips"):
            with self.subTest(field=field):
                altered = copy.deepcopy(bundle)
                altered.pop(field)
                sign(altered)
                with self.assertRaises(ValueError):
                    validate_product_bundle(altered, catalog)
        altered = copy.deepcopy(bundle)
        altered["clips"][next(iter(altered["clips"]))]["ends"][0] += 1
        sign(altered)
        with self.assertRaises(ValueError):
            validate_product_bundle(altered, catalog)
        bundle["digest"] = "invalid"
        with self.assertRaisesRegex(ValueError, "digest"):
            validate_product_bundle(bundle, catalog)

    def test_one_authored_edit_changes_the_shared_bundle(self):
        baseline, maps, _ = self.compile()
        for field, replacement in (("pivot", [255, 474]), ("times", [151] * 6)):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.catalog)
                changed["clips"]["branoc-idle"][field] = replacement
                bundle, target_maps, _ = self.compile(changed)
                self.assertNotEqual(bundle["digest"], baseline["digest"])
                self.assertEqual(target_maps, maps)
                for target in ("browser", "native"):
                    self.assertIn("branoc-idle", target_maps[target])
                    self.assertEqual(bundle["clips"]["branoc-idle"][field if field == "pivot" else "ends"],
                                     replacement if field == "pivot" else [151, 302, 453, 604, 755, 906])

    def test_rejects_invalid_authored_data(self):
        action = "zhaivra_starting_mournpoint_verdict"
        mutations = (
            ("missing clip", lambda c: c["actions"][action].update(clip="missing")),
            ("zero duration", lambda c: c["clips"]["branoc-idle"].update(times=[0])),
            ("grid overflow", lambda c: c["clips"]["branoc-idle"].update(columns=999)),
            ("invalid pivot", lambda c: c["clips"]["branoc-idle"].update(pivot=[float("nan"), 0])),
            ("unknown effect", lambda c: c["actions"][action]["layers"][0].update(place="unknown")),
            ("missing flight", lambda c: c["actions"][action]["layers"][0].update(flight=0)),
            ("unknown field", lambda c: c["actions"][action].update(unhandled=True)),
            ("invalid footprint", lambda c: c["movementFootprints"].update(branoc=[0, 1, 2])),
            ("bad stride", lambda c: c["clips"]["branoc-approach"].update(times=[1])),
            ("path traversal", lambda c: c["clips"]["branoc-idle"].update(path="../outside.png")),
        )
        for label, mutate in mutations:
            with self.subTest(label=label):
                changed = copy.deepcopy(self.catalog)
                mutate(changed)
                with self.assertRaises(ValueError):
                    self.compile(changed)

    def test_asset_path_and_header_checks(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Invalid.png").write_bytes(b"not a PNG")
            with self.assertRaisesRegex(ValueError, "case"):
                source_file(root, "invalid.png")
            with self.assertRaisesRegex(ValueError, "Invalid PNG"):
                png_dimensions(source_file(root, "Invalid.png"))
            for name in ("../Invalid.png", "/Invalid.png", "C:/Invalid.png", "a\\Invalid.png"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    source_file(root, name)


if __name__ == "__main__":
    unittest.main()
