from pathlib import Path
import tempfile
import unittest

from rew_tuner.ahk import build_action_file, write_values_file
from rew_tuner.tuning import CorrectionPlan, PEQFilter


class AHKActionTests(unittest.TestCase):
    def test_writes_frequency_q_gain_one_value_per_row(self):
        plan = CorrectionPlan(
            measurement_name="test",
            measurement_id="test-id",
            channel="CH1",
            status="needs_adjustment",
            rms_error_db=3.0,
            peak_error_db=6.0,
            filters=[
                PEQFilter("CH1", 1, 1000.0, 2.0, -3.0, "first"),
                PEQFilter("CH1", 2, 4000.0, 1.5, -2.0, "second"),
            ],
            delays=[],
            warnings=[],
        )

        with tempfile.TemporaryDirectory() as directory:
            path = write_values_file(Path(directory), plan)
            content = path.read_text(encoding="utf-8")

        self.assertEqual(content, "1000.0\n2.0\n-3.0\n4000.0\n1.5\n-2.0\n")

    def test_clicks_channel_then_first_frequency_and_uses_enter_navigation(self):
        plan = CorrectionPlan(
            measurement_name="test",
            measurement_id="test-id",
            channel="CH1",
            status="needs_adjustment",
            rms_error_db=3.0,
            peak_error_db=6.0,
            filters=[
                PEQFilter("CH1", 1, 1000.0, 2.0, -3.0, "first"),
                PEQFilter("CH1", 2, 4000.0, 1.5, -2.0, "second"),
            ],
            delays=[],
            warnings=[],
        )
        profile = {
            "window": {"title_contains": "Junsun"},
            "channels": {"CH1": {"button_x": 582, "button_y": 821}},
            "peq_grid": {
                "mode_button_x": 90,
                "mode_button_y": 490,
                "first_x": 429,
                "fc_y": 554,
            },
        }

        with tempfile.TemporaryDirectory() as directory:
            artifacts = build_action_file(Path(directory), profile, plan)
            lines = artifacts.action_file.read_text(encoding="utf-8").splitlines()

        click_lines = [line for line in lines if line.startswith("CLICK\t")]
        self.assertEqual(
            click_lines,
            [
                "CLICK\t90\t490\tselect PEQ mode",
                "CLICK\t582\t821\tselect CH1",
                "CLICK\t429\t554\tPEQ 1 Fc",
            ],
        )
        self.assertEqual(
            [line for line in lines if line.startswith("TYPE_ENTER\t")],
            [
                "TYPE_ENTER\t1000.0",
                "TYPE_ENTER\t2.0",
                "TYPE_ENTER\t-3.0",
                "TYPE_ENTER\t4000.0",
                "TYPE_ENTER\t1.5",
                "TYPE_ENTER\t-2.0",
            ],
        )


if __name__ == "__main__":
    unittest.main()
