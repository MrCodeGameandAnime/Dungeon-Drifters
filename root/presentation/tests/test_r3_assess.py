"""Assessment integrity and negative controls; these are not hardware results."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from p6 import ROOT
from p6_evidence import decision
from r3_assess import DOCS, INDEX, artifact, evidence, load_index, require_equal, validate_visual
from test_p6_evidence import evaluate, synthetic


class AssessmentTests(unittest.TestCase):
    def test_swapped_artifact_and_path_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            expected = hashlib.sha256(b"original").hexdigest()
            (folder / "sample").write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                artifact(folder, "sample", expected)
            with self.assertRaisesRegex(ValueError, "Invalid artifact"):
                artifact(folder, "../sample", expected)

    def test_source_mismatch_is_rejected(self):
        entry = dict(load_index(INDEX)["tracks"]["workers"], source="0" * 40)
        with self.assertRaisesRegex(ValueError, "Source identity mismatch"):
            evidence(DOCS, entry, "workers")

    def test_two_pixel_shift_control_is_rejected(self):
        frames = [{"mae": 0.2, "shifted_mae": 10} for _ in range(18)]
        validate_visual(frames)
        frames[0] = {"mae": 10, "shifted_mae": 0.2}
        with self.assertRaisesRegex(ValueError, "visual negative control"):
            validate_visual(frames)

    def test_p6_negative_controls_remain_nonpassing(self):
        for fault in ("startup", "pin", "delay", "effect"):
            with self.subTest(fault=fault):
                record = synthetic()
                if fault == "startup":
                    for row in record["cold"]["historical"]:
                        row["proof"]["scene_ms"] = 111
                elif fault == "pin":
                    record["memory"]["scene_pins"] = 1
                else:
                    record["checks"]["negative_" + fault] = False
                self.assertEqual(decision([evaluate(record)], {})["verdict"], "REVISE")
        self.assertEqual(decision([evaluate(synthetic())], {})["verdict"], "HOLD")

    def test_changed_authored_reward_is_not_equal(self):
        with patch.object(sys, "path", [str(ROOT / "src"), *sys.path]):
            from app.content.catalog import get_encounter_rewards, get_encounter_item_rewards
            from app.game.outing_rewards import OutingRewards

            xp, gold = get_encounter_rewards("surface_goblin_solo")
            reward = OutingRewards(xp, gold, dict(get_encounter_item_rewards("surface_goblin_solo"))).snapshot()
        require_equal(reward, dict(reward), "Reward")
        with self.assertRaisesRegex(ValueError, "Reward mismatch"):
            require_equal(reward, dict(reward, gold=reward["gold"] + 1), "Reward")

    def test_index_contains_all_real_artifacts(self):
        index = load_index(INDEX)
        for entry in index["tracks"].values():
            artifact(DOCS, entry["file"], entry["sha256"])


if __name__ == "__main__":
    unittest.main()
