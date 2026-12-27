import sys

import pyperclip
from flask import Flask, jsonify, request
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

if __package__:
    from .password_generator import (
        MAX_PASSWORD_LENGTH,
        MIN_PASSWORD_LENGTH,
        generate_password,
    )
    from .strength_checker import check_password_strength
else:
    from password_generator import (
        MAX_PASSWORD_LENGTH,
        MIN_PASSWORD_LENGTH,
        generate_password,
    )
    from strength_checker import check_password_strength


app = Flask(__name__)


@app.post("/api/generate")
def generate_password_api():
    payload = request.get_json(silent=True) or {}
    try:
        password = generate_password(
            length=payload.get("length", 16),
            use_uppercase=payload.get("use_uppercase", True),
            use_lowercase=payload.get("use_lowercase", True),
            use_numbers=payload.get("use_numbers", True),
            use_symbols=payload.get("use_symbols", True),
            exclude_ambiguous=payload.get("exclude_ambiguous", False),
        )
    except (TypeError, ValueError) as error:
        return jsonify({"error": str(error)}), 400
    return jsonify({"password": password})


class PasswordGeneratorApp(QWidget):
    def __init__(self):
        super().__init__()

        self.history = []

        self.setWindowTitle("SecurePass | Password Generator")
        self.setMinimumSize(620, 740)
        self.resize(700, 820)

        self.build_ui()

    def build_ui(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #10131D;
                color: #F1F5F9;
                font-family: Arial;
                font-size: 14px;
            }

            QLabel#title {
                font-size: 29px;
                font-weight: bold;
                color: #FFFFFF;
            }

            QLabel#subtitle {
                color: #94A3B8;
                font-size: 13px;
            }

            QLabel#sectionTitle {
                color: #AEB9CC;
                font-size: 12px;
                font-weight: bold;
            }

            QFrame#panel {
                background-color: #1B2232;
                border: 1px solid #30394D;
                border-radius: 12px;
            }

            QLineEdit {
                background-color: #10131D;
                border: 1px solid #475569;
                border-radius: 8px;
                padding: 10px 12px;
                color: #FFFFFF;
                font-size: 17px;
                min-height: 22px;
            }

            QSpinBox {
                background-color: #10131D;
                border: 1px solid #475569;
                border-radius: 7px;
                padding: 6px 8px;
                min-height: 24px;
            }

            QCheckBox {
                spacing: 9px;
                padding: 4px 2px;
                min-height: 24px;
            }

            QPushButton {
                background-color: #344054;
                border: none;
                border-radius: 8px;
                padding: 9px 12px;
                min-height: 24px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #475569;
            }

            QPushButton#generate {
                background-color: #7357F6;
                color: white;
                font-size: 15px;
            }

            QPushButton#generate:hover {
                background-color: #8B76FF;
            }

            QPushButton#visibilityToggle {
                min-width: 68px;
            }

            QListWidget {
                background-color: #10131D;
                border: 1px solid #30394D;
                border-radius: 8px;
                padding: 6px;
            }

            QListWidget::item {
                padding: 5px;
                border-radius: 4px;
            }

            QListWidget::item:selected {
                background-color: #423781;
            }

            QProgressBar {
                background-color: #30394D;
                border: none;
                border-radius: 5px;
                height: 10px;
                text-align: center;
            }

            QProgressBar::chunk {
                background-color: #7357F6;
                border-radius: 5px;
            }

            QLabel#copyNotification {
                background-color: #26334A;
                color: #E8E4FF;
                border: 1px solid #7357F6;
                border-radius: 8px;
                padding: 9px 16px;
                font-weight: bold;
            }
        """)

        main = QVBoxLayout()
        main.setContentsMargins(22, 18, 22, 18)
        main.setSpacing(8)

        title = QLabel("SecurePass")
        title.setObjectName("title")

        subtitle = QLabel("Generate strong, secure passwords instantly.")
        subtitle.setObjectName("subtitle")

        main.addWidget(title)
        main.addWidget(subtitle)

        password_panel = QFrame()
        password_panel.setObjectName("panel")
        password_panel.setMinimumHeight(140)
        password_panel.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Preferred
        )

        password_layout = QVBoxLayout(password_panel)
        password_layout.setContentsMargins(16, 12, 16, 12)
        password_layout.setSpacing(8)

        password_heading = QLabel("YOUR GENERATED PASSWORD")
        password_heading.setObjectName("sectionTitle")
        password_layout.addWidget(password_heading)

        password_row = QHBoxLayout()
        password_row.setSpacing(8)

        self.password_output = QLineEdit()
        self.password_output.setEchoMode(QLineEdit.Password)
        self.password_output.setPlaceholderText(
            "Your secure password will appear here"
        )
        self.password_output.textChanged.connect(
            self.update_password_strength
        )

        self.visibility_button = QPushButton("Show")
        self.visibility_button.setObjectName("visibilityToggle")
        self.visibility_button.setCheckable(True)
        self.visibility_button.setToolTip("Show or hide the generated password")
        self.visibility_button.toggled.connect(
            self.toggle_password_visibility
        )

        password_row.addWidget(self.password_output, 1)
        password_row.addWidget(self.visibility_button)
        password_layout.addLayout(password_row)

        self.strength_label = QLabel("Strength: Not generated")
        password_layout.addWidget(self.strength_label)

        self.strength_bar = QProgressBar()
        self.strength_bar.setRange(0, 7)
        self.strength_bar.setValue(0)
        self.strength_bar.setTextVisible(False)
        password_layout.addWidget(self.strength_bar)

        main.addWidget(password_panel)

        settings_panel = QFrame()
        settings_panel.setObjectName("panel")
        settings_panel.setMinimumHeight(218)
        settings_panel.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Preferred
        )

        settings_layout = QVBoxLayout(settings_panel)
        settings_layout.setContentsMargins(16, 12, 16, 12)
        settings_layout.setSpacing(6)

        length_row = QHBoxLayout()
        length_row.setSpacing(12)
        length_label = QLabel("Password Length")
        self.length_input = QSpinBox()
        self.length_input.setRange(
            MIN_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH
        )
        self.length_input.setValue(16)
        self.length_input.setFixedWidth(92)
        length_row.addWidget(length_label)
        length_row.addStretch(1)
        length_row.addWidget(self.length_input)
        settings_layout.addLayout(length_row)

        character_heading = QLabel("CHARACTER TYPES")
        character_heading.setObjectName("sectionTitle")
        settings_layout.addWidget(character_heading)

        self.uppercase = QCheckBox("Uppercase (A-Z)")
        self.lowercase = QCheckBox("Lowercase (a-z)")
        self.numbers = QCheckBox("Numbers (0-9)")
        self.symbols = QCheckBox("Symbols (!@#$...)")
        for checkbox in (
            self.uppercase,
            self.lowercase,
            self.numbers,
            self.symbols,
        ):
            checkbox.setChecked(True)

        character_grid = QGridLayout()
        character_grid.setContentsMargins(0, 0, 0, 0)
        character_grid.setHorizontalSpacing(18)
        character_grid.setVerticalSpacing(2)
        character_grid.addWidget(self.uppercase, 0, 0)
        character_grid.addWidget(self.lowercase, 0, 1)
        character_grid.addWidget(self.numbers, 1, 0)
        character_grid.addWidget(self.symbols, 1, 1)
        character_grid.setColumnStretch(0, 1)
        character_grid.setColumnStretch(1, 1)
        settings_layout.addLayout(character_grid)

        self.exclude_ambiguous = QCheckBox(
            "Exclude ambiguous characters (0, O, 1, l)"
        )
        settings_layout.addWidget(self.exclude_ambiguous)

        main.addWidget(settings_panel)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)

        self.generate_button = QPushButton("Generate Password")
        self.generate_button.setObjectName("generate")
        self.generate_button.clicked.connect(self.generate_password_action)

        self.copy_button = QPushButton("Copy Password")
        self.copy_button.setToolTip(
            "Copy the selected history password, or the current password "
            "if none is selected"
        )
        self.copy_button.clicked.connect(self.copy_password)

        buttons.addWidget(self.generate_button, 1)
        buttons.addWidget(self.copy_button, 1)
        self.clear_password_button = QPushButton("Clear Password")
        self.clear_password_button.clicked.connect(self.clear_password)
        buttons.addWidget(self.clear_password_button, 1)
        main.addLayout(buttons)

        history_heading = QLabel("RECENT PASSWORDS (SESSION ONLY)")
        history_heading.setObjectName("sectionTitle")
        main.addWidget(history_heading)

        self.history_list = QListWidget()
        self.history_list.setSelectionMode(QListWidget.SingleSelection)
        self.history_list.setMinimumHeight(90)
        self.history_list.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Expanding
        )
        self.history_list.itemDoubleClicked.connect(
            self.copy_history_item
        )
        main.addWidget(self.history_list, 1)

        self.clear_button = QPushButton("Clear History")
        self.clear_button.clicked.connect(self.clear_history)
        main.addWidget(self.clear_button)

        footer = QLabel(
            "Secure generation powered by Python secrets module"
        )
        footer.setAlignment(Qt.AlignCenter)
        footer.setObjectName("subtitle")
        main.addWidget(footer)

        self.copy_notification = QLabel("Copied to clipboard")
        self.copy_notification.setObjectName("copyNotification")
        self.copy_notification.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.copy_notification.adjustSize()
        self.copy_notification.hide()

        self.copy_notification_timer = QTimer(self)
        self.copy_notification_timer.setSingleShot(True)
        self.copy_notification_timer.timeout.connect(
            self.copy_notification.hide
        )

        self.setLayout(main)

    def toggle_password_visibility(self, visible):
        if visible:
            self.password_output.setEchoMode(QLineEdit.Normal)
            self.visibility_button.setText("Hide")
        else:
            self.password_output.setEchoMode(QLineEdit.Password)
            self.visibility_button.setText("Show")

    def generate_password_action(self):
        try:
            password = generate_password(
                length=self.length_input.value(),
                use_uppercase=self.uppercase.isChecked(),
                use_lowercase=self.lowercase.isChecked(),
                use_numbers=self.numbers.isChecked(),
                use_symbols=self.symbols.isChecked(),
                exclude_ambiguous=self.exclude_ambiguous.isChecked(),
            )

            self.password_output.setText(password)

            self.history.insert(0, password)
            self.history = self.history[:5]
            self.history_list.clear()
            self.history_list.addItems(self.history)

            try:
                pyperclip.copy(password)
                self.show_copy_notification()
            except pyperclip.PyperclipException:
                QMessageBox.warning(
                    self,
                    "Clipboard unavailable",
                    "Password generated, but automatic copying failed.",
                )

        except ValueError as error:
            QMessageBox.warning(self, "Invalid settings", str(error))

    def update_password_strength(self, password):
        if not password:
            self.strength_label.setText("Strength: Not generated")
            self.strength_bar.setValue(0)
            return

        strength, score = check_password_strength(password)
        self.strength_label.setText(f"Strength: {strength}")
        self.strength_bar.setValue(score)

    def clear_password(self):
        self.password_output.clear()
        self.visibility_button.setChecked(False)

    def copy_password(self):
        selected_items = self.history_list.selectedItems()
        password = (
            selected_items[0].text()
            if selected_items
            else self.password_output.text()
        )

        if not password:
            QMessageBox.information(
                self,
                "No password",
                "Generate a password first.",
            )
            return

        self.copy_to_clipboard(password)

    def copy_history_item(self, item: QListWidgetItem):
        self.copy_to_clipboard(item.text())

    def copy_to_clipboard(self, password):
        try:
            pyperclip.copy(password)
            self.show_copy_notification()
        except pyperclip.PyperclipException:
            QMessageBox.warning(
                self,
                "Clipboard error",
                "Could not access the clipboard.",
            )

    def show_copy_notification(self):
        self.copy_notification.adjustSize()
        x_position = max(
            8, (self.width() - self.copy_notification.width()) // 2
        )
        y_position = max(
            8, self.height() - self.copy_notification.height() - 24
        )
        self.copy_notification.move(x_position, y_position)
        self.copy_notification.raise_()
        self.copy_notification.show()
        self.copy_notification_timer.start(1800)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.copy_notification.isVisible():
            x_position = max(
                8, (self.width() - self.copy_notification.width()) // 2
            )
            y_position = max(
                8, self.height() - self.copy_notification.height() - 24
            )
            self.copy_notification.move(x_position, y_position)

    def clear_history(self):
        self.history.clear()
        self.history_list.clear()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = PasswordGeneratorApp()
    window.show()

    sys.exit(app.exec_())
