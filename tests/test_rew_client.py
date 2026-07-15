import unittest

from rew_tuner.cli import _summary_delay_ms
from rew_tuner.config import channel_target_level
from rew_tuner.rew_client import REWClient, REWError


class StubREWClient(REWClient):
    def __init__(self, response=None, error=None):
        super().__init__()
        self.response = response
        self.error = error
        self.requested_paths = []

    def get(self, path, query=None):
        self.requested_paths.append(path)
        if self.error is not None:
            raise self.error
        return self.response


class REWClientTests(unittest.TestCase):
    def test_rew_delay_seconds_are_converted_to_milliseconds(self):
        self.assertAlmostEqual(_summary_delay_ms({"delay": 0.040655611}), 40.655611)

    def test_explicit_millisecond_delay_is_not_converted(self):
        self.assertAlmostEqual(_summary_delay_ms({"delayMs": 40.655611}), 40.655611)

    def test_availability_uses_measurements_endpoint(self):
        client = StubREWClient(response={})

        self.assertTrue(client.is_available())
        self.assertEqual(client.requested_paths, ["/measurements"])

    def test_availability_is_false_when_request_fails(self):
        client = StubREWClient(error=REWError("connection failed"))

        self.assertFalse(client.is_available())

    def test_measurements_accepts_rew_object_response(self):
        first = {"uuid": "first", "title": "Left"}
        second = {"uuid": "second", "title": "Right"}
        client = StubREWClient(response={"first": first, "second": second})

        self.assertEqual(client.measurements(), [first, second])

    def test_measurements_accepts_empty_rew_object_response(self):
        client = StubREWClient(response={})

        self.assertEqual(client.measurements(), [])

    def test_crossover_names_match_rew_api(self):
        self.assertEqual(REWClient.crossover_type("Linkwitz-Riley", 24, True), "L-R4")
        self.assertEqual(REWClient.crossover_type("Butterworth", 12, True), "BU2")
        self.assertEqual(REWClient.crossover_type("Linkwitz-Riley", 24, False), "None")

    def test_rew_reference_is_used_with_optional_adjustment(self):
        tuning = {"system_target_level_db": 90.0}
        self.assertEqual(
            channel_target_level(
                tuning,
                {"rew_target_level_db": 83.25, "target_adjustment_db": -1.0},
            ),
            82.25,
        )

    def test_system_target_is_fallback_when_reference_is_missing(self):
        self.assertEqual(
            channel_target_level(
                {"system_target_level_db": 90.0},
                {"rew_target_level_db": None, "target_adjustment_db": 1.5},
            ),
            91.5,
        )


if __name__ == "__main__":
    unittest.main()
