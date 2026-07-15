from pathlib import Path
import tempfile
import unittest

from rew_tuner.report import write_all_channels_report
from rew_tuner.tuning import CorrectionPlan, PEQFilter


class CombinedReportTests(unittest.TestCase):
    def test_combined_report_contains_each_channel_and_its_filters(self):
        plans = {
            "CH1": CorrectionPlan(
                "CH1 sweep", "one", "CH1", "needs_eq", 2.0, 4.0,
                [PEQFilter("CH1", 1, 5000.0, 2.0, -3.0, "peak")], [], [],
            ),
            "CH2": CorrectionPlan(
                "CH2 sweep", "two", "CH2", "pass", 1.0, 2.0, [], [], [],
            ),
        }
        with tempfile.TemporaryDirectory() as directory:
            path = write_all_channels_report(Path(directory), plans)
            content = path.read_text(encoding="utf-8")

        self.assertIn("REW Tuning Session — All Channels", content)
        self.assertIn("| CH1 | CH1 sweep | needs_eq | 1 |", content)
        self.assertIn("## CH2", content)
        self.assertIn("5000.0", content)


if __name__ == "__main__":
    unittest.main()
