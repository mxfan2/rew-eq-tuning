import base64
import struct
import unittest

from rew_tuner.response import parse_frequency_response


class FrequencyResponseTests(unittest.TestCase):
    def test_parses_rew_base64_magnitude_field(self):
        encoded = base64.b64encode(struct.pack(">fff", 1.5, -2.0, 3.25)).decode("ascii")

        response = parse_frequency_response(
            {"startFreq": 20.0, "freqStep": 10.0, "magnitude": encoded},
            {"title": "Old measurement"},
            "measurement-id",
        )

        self.assertEqual(response.frequencies, [20.0, 30.0, 40.0])
        self.assertEqual(response.magnitudes_db, [1.5, -2.0, 3.25])
        self.assertEqual(response.source_name, "Old measurement")


if __name__ == "__main__":
    unittest.main()
