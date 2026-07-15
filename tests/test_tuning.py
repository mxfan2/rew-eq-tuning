from pathlib import Path
import unittest

from rew_tuner.response import FrequencyResponse, parse_frequency_response
from rew_tuner.target import TargetCurve
from rew_tuner.tuning import channel_target_db, fractional_octave_smooth, recommend_corrections


class TuningTests(unittest.TestCase):
    def test_linkwitz_riley_target_is_minus_six_db_at_cutoff(self):
        target = TargetCurve([(20, 0), (20000, 0)])
        value = channel_target_db(
            target,
            1000,
            {
                "target_level_db": 75,
                "highpass_hz": 1000,
                "lowpass_hz": 0,
                "filter_type": "Linkwitz-Riley",
                "slope_db_oct": 24,
            },
        )
        self.assertAlmostEqual(value, 69.0, places=1)

    def test_acoustic_target_crossover_can_differ_from_dsp_crossover(self):
        target = TargetCurve([(20, 0), (20000, 0)])
        profile = {
            "target_level_db": 75,
            "highpass_hz": 60,
            "target_highpass_hz": 90,
            "lowpass_hz": 0,
            "target_lowpass_hz": 0,
            "filter_type": "Linkwitz-Riley",
            "slope_db_oct": 24,
        }

        at_target_cutoff = channel_target_db(target, 90, profile)
        at_dsp_cutoff = channel_target_db(target, 60, profile)

        self.assertAlmostEqual(at_target_cutoff, 69.0, places=1)
        self.assertLess(at_dsp_cutoff, at_target_cutoff)

    def test_fractional_octave_smoothing_uses_logarithmic_grid(self):
        response = FrequencyResponse(
            frequencies=[20 + index for index in range(19981)],
            magnitudes_db=[70.0] * 19981,
        )
        smoothed = fractional_octave_smooth(response, 6)
        self.assertLess(len(smoothed.frequencies), 300)
        self.assertAlmostEqual(smoothed.magnitudes_db[0], 70.0)

    def test_profiled_analysis_holds_broad_boost_until_verified(self):
        frequencies = [100 * (2 ** (index / 24)) for index in range(97)]
        magnitudes = [70.0 - (5.0 if 700 <= frequency <= 1400 else 0.0) for frequency in frequencies]
        response = FrequencyResponse(frequencies, magnitudes, "broad dip", "id")
        limits = {
            "analysis": {"target_tolerance_db": 2.0},
            "peq": {
                "max_filters_per_iteration": 10,
                "max_cut_db": 6,
                "max_boost_db": 6,
                "max_gain_step_db": 3,
                "min_q": 0.4,
                "max_q": 8,
                "max_boost_q": 4,
                "min_boost_octaves": 0.1667,
            },
        }
        profile = {
            "target_level_db": 70,
            "highpass_hz": 0,
            "lowpass_hz": 0,
            "filter_type": "Linkwitz-Riley",
            "slope_db_oct": 24,
            "eq_min_hz": 100,
            "eq_max_hz": 1600,
            "boosts_verified": False,
        }
        plan = recommend_corrections(
            response, TargetCurve([(20, 0), (20000, 0)]), "CH1", limits, profile, 6
        )
        self.assertEqual(plan.filters, [])
        self.assertGreaterEqual(len(plan.candidate_boosts), 1)
        self.assertEqual(plan.status, "needs_boost_verification")

        verified_profile = dict(profile)
        verified_profile["verified_boost_centers_hz"] = [plan.candidate_boosts[0].frequency_hz]
        verified = recommend_corrections(
            response,
            TargetCurve([(20, 0), (20000, 0)]),
            "CH1",
            limits,
            verified_profile,
            6,
        )
        self.assertTrue(any(item.gain_db > 0 for item in verified.filters))

    def test_recommends_conservative_cuts(self):
        response = parse_frequency_response(
            {
                "frequencies": [100, 200, 400, 800, 1000, 1250, 1600],
                "magnitudes": [0, 0, 0, 6, 8, 6, 0],
            },
            {"name": "test"},
            "offline",
        )
        target = TargetCurve([(100, 0), (20000, 0)])
        plan = recommend_corrections(
            response,
            target,
            "CH1",
            {
                "analysis": {"start_hz": 20, "end_hz": 20000, "target_tolerance_db": 2.0},
                "peq": {
                    "max_filters_per_iteration": 3,
                    "max_cut_db": 6,
                    "max_boost_db": 0,
                    "max_gain_step_db": 3,
                    "min_q": 0.4,
                    "max_q": 8,
                },
            },
        )
        self.assertEqual(plan.channel, "CH1")
        self.assertGreaterEqual(len(plan.filters), 1)
        self.assertLessEqual(plan.filters[0].gain_db, 0)
        self.assertGreaterEqual(plan.filters[0].gain_db, -3)

    def test_absolute_spl_is_level_matched_to_relative_target(self):
        response = parse_frequency_response(
            {
                "frequencies": [100, 200, 400, 800, 1000, 1250, 1600],
                "magnitudes": [80, 80, 80, 86, 88, 86, 80],
            },
            {"name": "absolute SPL"},
            "offline",
        )
        plan = recommend_corrections(
            response,
            TargetCurve([(100, 0), (20000, 0)]),
            "CH1",
            {
                "analysis": {"start_hz": 20, "end_hz": 20000, "target_tolerance_db": 2.0},
                "peq": {
                    "max_filters_per_iteration": 3,
                    "max_cut_db": 6,
                    "max_boost_db": 0,
                    "max_gain_step_db": 3,
                    "min_q": 0.4,
                    "max_q": 8,
                },
            },
        )
        self.assertLess(plan.rms_error_db, 5.0)
        self.assertEqual(plan.filters[0].frequency_hz, 1000.0)


if __name__ == "__main__":
    unittest.main()
