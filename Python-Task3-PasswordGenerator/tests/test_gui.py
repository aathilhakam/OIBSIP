import os
import unittest
from unittest.mock import call, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QPoint, QRect
from PyQt5.QtWidgets import QApplication, QLabel, QLineEdit, QWidget

from src.main import PasswordGeneratorApp


class PasswordGeneratorGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = PasswordGeneratorApp()
        self.window.show()
        self.application.processEvents()

    def tearDown(self):
        self.window.close()
        self.application.processEvents()

    def test_gui_initializes_and_controls_fit_at_supported_sizes(self):
        self.assertEqual(self.window.size().width(), 700)
        self.assertEqual(self.window.size().height(), 820)

        self.window.resize(620, 740)
        self.application.processEvents()

        visible_widgets = [
            widget
            for widget in self.window.findChildren(QWidget)
            if widget.isVisible()
        ]
        self.assertTrue(visible_widgets)
        for widget in visible_widgets:
            bounds = QRect(
                widget.mapTo(self.window, QPoint(0, 0)),
                widget.size(),
            )
            self.assertTrue(
                self.window.rect().contains(bounds),
                f"{type(widget).__name__} is outside the window",
            )
            if isinstance(widget, QLabel):
                self.assertGreaterEqual(
                    widget.width(),
                    widget.sizeHint().width(),
                    f"{widget.text()!r} may be clipped",
                )

        for parent in (
            self.window,
            self.window.findChild(QWidget, "panel"),
        ):
            if parent is None:
                continue
            siblings = [
                child
                for child in parent.children()
                if isinstance(child, QWidget) and child.isVisible()
            ]
            for index, first in enumerate(siblings):
                for second in siblings[index + 1 :]:
                    self.assertFalse(
                        first.geometry().intersects(second.geometry()),
                        f"{type(first).__name__} overlaps "
                        f"{type(second).__name__}",
                    )

        self.window.resize(900, 900)
        self.application.processEvents()
        self.assertGreaterEqual(self.window.width(), 900)
        self.assertGreaterEqual(self.window.height(), 900)

    def test_show_hide_password_toggle(self):
        self.assertEqual(self.window.password_output.echoMode(), QLineEdit.Password)

        self.window.visibility_button.click()
        self.assertEqual(self.window.password_output.echoMode(), QLineEdit.Normal)
        self.assertEqual(self.window.visibility_button.text(), "Hide")

        self.window.visibility_button.click()
        self.assertEqual(self.window.password_output.echoMode(), QLineEdit.Password)
        self.assertEqual(self.window.visibility_button.text(), "Show")

    def test_password_can_be_edited_and_clear_button_resets_current_password(self):
        self.assertFalse(self.window.password_output.isReadOnly())

        with patch(
            "src.main.check_password_strength",
            return_value=("Medium", 4),
        ) as strength_check:
            self.window.password_output.setText("MyCustomPassword123!")

        strength_check.assert_called_once_with("MyCustomPassword123!")
        self.assertEqual(self.window.strength_label.text(), "Strength: Medium")
        self.assertEqual(self.window.strength_bar.value(), 4)

        self.window.history_list.addItem("HISTORICAL_TEST_PASSWORD")
        self.window.visibility_button.click()
        self.window.clear_password_button.click()

        self.assertEqual(self.window.password_output.text(), "")
        self.assertEqual(
            self.window.strength_label.text(),
            "Strength: Not generated",
        )
        self.assertEqual(self.window.strength_bar.value(), 0)
        self.assertEqual(self.window.password_output.echoMode(), QLineEdit.Password)
        self.assertEqual(self.window.history_list.count(), 1)

    def test_generate_button_passes_settings_and_updates_strength(self):
        self.window.length_input.setValue(42)
        self.window.uppercase.setChecked(False)
        self.window.lowercase.setChecked(True)
        self.window.numbers.setChecked(False)
        self.window.symbols.setChecked(True)
        self.window.exclude_ambiguous.setChecked(True)
        generated = "AUTOMATED_TEST_PASSWORD"

        with (
            patch("src.main.generate_password", return_value=generated) as gen,
            patch(
                "src.main.check_password_strength",
                return_value=("Strong", 7),
            ) as strength_check,
            patch("src.main.pyperclip.copy") as clipboard_copy,
        ):
            self.window.generate_button.click()

        gen.assert_called_once_with(
            length=42,
            use_uppercase=False,
            use_lowercase=True,
            use_numbers=False,
            use_symbols=True,
            exclude_ambiguous=True,
        )
        strength_check.assert_called_once_with(generated)
        clipboard_copy.assert_called_once_with(generated)
        self.assertEqual(self.window.password_output.text(), generated)
        self.assertEqual(self.window.strength_label.text(), "Strength: Strong")
        self.assertEqual(self.window.strength_bar.value(), 7)
        self.assertEqual(self.window.history_list.item(0).text(), generated)
        self.assertTrue(self.window.copy_notification.isVisible())

    def test_invalid_category_selection_is_reported_without_generation(self):
        self.window.uppercase.setChecked(True)
        self.window.lowercase.setChecked(False)
        self.window.numbers.setChecked(False)
        self.window.symbols.setChecked(False)

        with (
            patch("src.main.QMessageBox.warning") as warning,
            patch("src.main.pyperclip.copy") as clipboard_copy,
        ):
            self.window.generate_button.click()

        warning.assert_called_once()
        clipboard_copy.assert_not_called()
        self.assertEqual(self.window.history_list.count(), 0)
        self.assertEqual(self.window.password_output.text(), "")

    def test_automatic_clipboard_failure_is_reported(self):
        with (
            patch(
                "src.main.generate_password",
                return_value="AUTOMATED_TEST_PASSWORD",
            ),
            patch(
                "src.main.pyperclip.copy",
                side_effect=__import__("pyperclip").PyperclipException(
                    "clipboard unavailable"
                ),
            ),
            patch("src.main.QMessageBox.warning") as warning,
        ):
            self.window.generate_button.click()

        self.assertEqual(self.window.history_list.count(), 1)
        self.assertEqual(warning.call_args.args[1], "Clipboard unavailable")

    def test_copy_button_uses_selected_history_or_current_password(self):
        self.window.password_output.setText("CURRENT_TEST_PASSWORD")
        self.window.history_list.addItem("HISTORICAL_TEST_PASSWORD")
        historical_item = self.window.history_list.item(0)

        with patch("src.main.pyperclip.copy") as clipboard_copy:
            self.window.copy_button.click()
            historical_item.setSelected(True)
            self.window.copy_button.click()

        self.assertEqual(
            clipboard_copy.call_args_list,
            [
                call("CURRENT_TEST_PASSWORD"),
                call("HISTORICAL_TEST_PASSWORD"),
            ],
        )

    def test_copy_button_reports_clipboard_failure_and_missing_password(self):
        self.window.password_output.setText("CURRENT_TEST_PASSWORD")

        with (
            patch(
                "src.main.pyperclip.copy",
                side_effect=__import__("pyperclip").PyperclipException(
                    "clipboard unavailable"
                ),
            ),
            patch("src.main.QMessageBox.warning") as warning,
        ):
            self.window.copy_button.click()

        self.assertEqual(warning.call_args.args[1], "Clipboard error")

        self.window.password_output.clear()
        with patch("src.main.QMessageBox.information") as information:
            self.window.copy_button.click()
        information.assert_called_once()

    def test_history_keeps_five_entries_clears_and_is_session_only(self):
        generated_passwords = [
            f"AUTOMATED_TEST_PASSWORD_{index}" for index in range(6)
        ]

        with (
            patch(
                "src.main.generate_password",
                side_effect=generated_passwords,
            ),
            patch("src.main.pyperclip.copy"),
        ):
            for _ in generated_passwords:
                self.window.generate_button.click()

        shown_history = [
            self.window.history_list.item(index).text()
            for index in range(self.window.history_list.count())
        ]
        self.assertEqual(
            shown_history,
            list(reversed(generated_passwords[-5:])),
        )
        self.window.clear_button.click()
        self.assertEqual(self.window.history_list.count(), 0)
        self.assertEqual(self.window.history, [])

        self.window.close()
        reopened_window = PasswordGeneratorApp()
        self.assertEqual(reopened_window.history, [])
        self.assertEqual(reopened_window.history_list.count(), 0)
        reopened_window.close()

    def test_double_clicking_history_copies_that_entry(self):
        self.window.history_list.addItem("HISTORICAL_TEST_PASSWORD")
        historical_item = self.window.history_list.item(0)

        with patch("src.main.pyperclip.copy") as clipboard_copy:
            self.window.history_list.itemDoubleClicked.emit(historical_item)

        clipboard_copy.assert_called_once_with("HISTORICAL_TEST_PASSWORD")


if __name__ == "__main__":
    unittest.main()
