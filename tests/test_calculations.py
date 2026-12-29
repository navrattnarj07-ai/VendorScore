"""Focused unit tests for the shared numerical and date helpers."""

import math
import unittest
from datetime import date, datetime, timezone

from backend.utils.calculations import (
    IST, add_months, clamp, cv, mean, median, month_end, pct, pstdev, scale, slope_pct, to_local_naive,
)


class CalculationHelpersTests(unittest.TestCase):
    def test_clamp_respects_lower_bound(self):
        self.assertEqual(clamp(-5), 0.0)


    def test_clamp_respects_upper_bound(self):
        self.assertEqual(clamp(125), 100.0)


    def test_clamp_preserves_values_inside_range(self):
        self.assertEqual(clamp(42, 10, 60), 42)


    def test_scale_maps_lower_anchor_to_zero(self):
        self.assertEqual(scale(10, 10, 20), 0.0)


    def test_scale_maps_upper_anchor_to_one_hundred(self):
        self.assertEqual(scale(20, 10, 20), 100.0)


    def test_scale_clamps_out_of_range_values(self):
        self.assertEqual(scale(0, 10, 20), 0.0)
        self.assertEqual(scale(30, 10, 20), 100.0)


    def test_scale_handles_equal_anchors(self):
        self.assertEqual(scale(5, 5, 5), 100.0)
        self.assertEqual(scale(4, 5, 5), 0.0)


    def test_mean_returns_zero_for_empty_input(self):
        self.assertEqual(mean([]), 0.0)


    def test_mean_calculates_arithmetic_average(self):
        self.assertEqual(mean([2, 4, 6]), 4.0)


    def test_population_standard_deviation_handles_single_value(self):
        self.assertEqual(pstdev([7]), 0.0)


    def test_population_standard_deviation_uses_population_denominator(self):
        self.assertAlmostEqual(pstdev([2, 4, 6]), math.sqrt(8 / 3))


    def test_coefficient_of_variation_caps_zero_mean(self):
        self.assertEqual(cv([0, 0, 0]), 9.99)


    def test_median_handles_odd_length_series(self):
        self.assertEqual(median([9, 1, 5]), 5)


    def test_median_averages_middle_pair(self):
        self.assertEqual(median([8, 2, 6, 4]), 5.0)


    def test_median_returns_zero_for_empty_series(self):
        self.assertEqual(median([]), 0.0)


    def test_slope_percent_is_zero_for_flat_series(self):
        self.assertEqual(slope_pct([5, 5, 5]), 0.0)


    def test_slope_percent_measures_linear_growth(self):
        self.assertAlmostEqual(slope_pct([1, 2, 3]), 50.0)


    def test_percentage_handles_zero_denominator(self):
        self.assertEqual(pct(12, 0), 0.0)


    def test_add_months_rolls_over_year_boundary(self):
        self.assertEqual(add_months(date(2026, 12, 1), 1), date(2027, 1, 1))


    def test_month_end_handles_leap_year(self):
        self.assertEqual(month_end(date(2024, 2, 10)), date(2024, 2, 29))

    def test_timezone_aware_datetime_is_normalized_to_ist(self):
        utc_value = datetime(2026, 12, 29, 6, 30, tzinfo=timezone.utc)
        expected = datetime(2026, 12, 29, 12, 0)
        self.assertEqual(to_local_naive(utc_value), expected)
        naive_value = datetime(2026, 12, 29, 12, 0)
        self.assertEqual(to_local_naive(naive_value), naive_value)
