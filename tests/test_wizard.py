from pathlib import Path
import tempfile
import unittest

from rew_tuner.config import Paths, write_json_yaml
from rew_tuner.wizard import (
    apply_calibration,
    latest_measurement_for_channel,
    matched_measurements,
    methodology_setup_complete,
)


class WizardTests(unittest.TestCase):
    def test_selects_newest_matching_channel_measurement(self):
        summaries = [
            {"title": "CH1 first", "uuid": "old"},
            {"title": "CH2 sweep", "uuid": "other"},
            {"title": "CH1 remeasurement", "uuid": "new"},
        ]

        result = latest_measurement_for_channel(summaries, "CH1", "Left")

        self.assertIsNotNone(result)
        self.assertEqual(result["uuid"], "new")

    def test_matches_measurements_by_channel_key(self):
        system = {
            "channels": {
                "CH1": {"label": "Left", "enabled": True},
                "CH2": {"label": "Right", "enabled": True},
                "CH3": {"label": "Unused", "enabled": False},
            }
        }
        result = matched_measurements([{"title": "CH2_FR sweep"}], system)
        self.assertEqual(result, {"CH1": False, "CH2": True})

    def test_new_setup_requires_separate_acoustic_target_crossovers(self):
        configs = {
            "system": {"channels": {"CH1": {"enabled": True}}},
            "tuning": {
                "setup_complete": True,
                "channels": {
                    "CH1": {
                        "highpass_hz": 80,
                        "lowpass_hz": 300,
                        "filter_type": "Linkwitz-Riley",
                        "slope_db_oct": 24,
                    }
                },
            },
        }
        self.assertFalse(methodology_setup_complete(configs))

        configs["tuning"]["channels"]["CH1"].update(
            {"target_highpass_hz": 100, "target_lowpass_hz": 250}
        )
        self.assertTrue(methodology_setup_complete(configs))

    def test_applies_complete_calibration_to_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = Paths.from_root(root)
            paths.config_dir.mkdir()
            paths.output_dir.mkdir()
            write_json_yaml(
                paths.config_dir / "system.yaml",
                {"channels": {"CH1": {"enabled": True}}},
            )
            write_json_yaml(
                paths.config_dir / "dsp_ui_profile.yaml",
                {"peq_grid": {}, "channels": {"CH1": {}}},
            )
            (paths.output_dir / "calibration_points.tsv").write_text(
                "peq_first_fc\t100\t200\n"
                "ch1_button\t300\t400\n"
                "ch1_delay\t500\t600\n",
                encoding="utf-8",
            )

            count = apply_calibration(paths)

            self.assertEqual(count, 3)
            from rew_tuner.config import load_json_yaml

            profile = load_json_yaml(paths.config_dir / "dsp_ui_profile.yaml")
            self.assertEqual(profile["peq_grid"]["first_x"], 100)
            self.assertEqual(profile["channels"]["CH1"]["delay_y"], 600)


if __name__ == "__main__":
    unittest.main()
