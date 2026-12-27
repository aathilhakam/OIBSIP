"""Automated tests for the beginner and advanced BMI calculators."""

import math
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bmi_calculator
import bmi_calculator_gui


class BMICalculatorTests(unittest.TestCase):
    """Test BMI calculation and category boundaries."""

    def test_calculate_bmi(self):
        self.assertAlmostEqual(bmi_calculator.calculate_bmi(70, 1.75), 22.857142857)

    def test_classify_bmi_categories_and_boundaries(self):
        cases = (
            (18.49, "Underweight"),
            (18.5, "Normal"),
            (24.99, "Normal"),
            (25, "Overweight"),
            (29.99, "Overweight"),
            (30, "Obese"),
        )
        for bmi, expected in cases:
            with self.subTest(bmi=bmi):
                self.assertEqual(bmi_calculator.classify_bmi(bmi), expected)

    def test_rejects_invalid_weight_height_and_bmi(self):
        invalid_values = (0, -1, math.nan, math.inf, -math.inf)
        for value in invalid_values:
            with self.subTest(weight=value):
                with self.assertRaises(ValueError):
                    bmi_calculator.calculate_bmi(value, 1.7)
            with self.subTest(height=value):
                with self.assertRaises(ValueError):
                    bmi_calculator.calculate_bmi(70, value)
            with self.subTest(bmi=value):
                with self.assertRaises(ValueError):
                    bmi_calculator.classify_bmi(value)

    def test_calculation_rejects_unrepresentable_result(self):
        with self.assertRaises(ValueError):
            bmi_calculator.calculate_bmi(70, 1e-200)

    def test_get_positive_float_reprompts_for_invalid_values(self):
        with patch("builtins.input", side_effect=["nope", "nan", "-2", "70"]):
            with patch("builtins.print") as print_mock:
                self.assertEqual(bmi_calculator.get_positive_float("Weight: "), 70)
        self.assertEqual(print_mock.call_count, 3)


class BMIGuiPersistenceTests(unittest.TestCase):
    """Test GUI database operations without requiring a display."""

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "test.db"
        self.database_patch = patch.object(
            bmi_calculator_gui, "DATABASE_PATH", self.database_path
        )
        self.database_patch.start()
        self.addCleanup(self.database_patch.stop)
        self.addCleanup(self.temporary_directory.cleanup)
        self.app = bmi_calculator_gui.BMIApp.__new__(bmi_calculator_gui.BMIApp)
        with patch.object(bmi_calculator_gui.messagebox, "showerror") as showerror:
            self.app.create_database()
        showerror.assert_not_called()

    def test_database_schema_and_user_scoped_history(self):
        self.app.save_record("Alex", 70, 1.75, 22.86, "Normal")
        self.app.save_record("Alex", 72, 1.75, 23.51, "Normal")
        self.app.save_record("Jamie", 100, 1.7, 34.60, "Obese")

        self.assertEqual(len(self.app.get_user_records("Alex")), 2)
        self.assertEqual(len(self.app.get_user_records("Jamie")), 1)
        self.assertEqual(self.app.get_user_records("Missing"), [])

        with sqlite3.connect(self.database_path) as connection:
            columns = [
                row[1]
                for row in connection.execute("PRAGMA table_info(records)")
            ]
        self.assertEqual(
            columns,
            ["id", "user", "weight", "height", "bmi", "category", "timestamp"],
        )

    def test_trend_requires_two_user_records(self):
        self.app.save_record("Alex", 70, 1.75, 22.86, "Normal")
        self.app.name_entry = _Entry("Alex")

        with patch.object(bmi_calculator_gui.messagebox, "showinfo") as showinfo:
            with patch.dict("sys.modules", {"matplotlib": None}):
                self.app.view_bmi_trend()

        showinfo.assert_called_once()
        self.assertIn("At least 2 BMI records", showinfo.call_args.args[1])


class _Entry:
    """Minimal entry-widget substitute for headless GUI tests."""

    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


if __name__ == "__main__":
    unittest.main()
