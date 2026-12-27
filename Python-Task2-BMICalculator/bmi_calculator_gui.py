"""
Advanced BMI Calculator
Oasis Infobyte SIP - Python Programming Internship
Task 2: BMI Calculator

Features:
- Tkinter graphical user interface
- BMI calculation and classification
- Multi-user support
- SQLite database history
- Matplotlib BMI trend chart
"""

import math
import sqlite3
import tkinter as tk

from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk


# Store the database in the same folder as this Python file.
DATABASE_PATH = Path(__file__).resolve().parent / "bmi_records.db"


def calculate_bmi(weight, height):
    """Calculate BMI for positive, finite kilograms and metres."""
    if not math.isfinite(weight) or not math.isfinite(height):
        raise ValueError("Weight and height must be finite numbers.")
    if weight <= 0 or height <= 0:
        raise ValueError("Weight and height must be greater than zero.")

    try:
        bmi = weight / (height ** 2)
    except (OverflowError, ZeroDivisionError) as error:
        raise ValueError("These values do not produce a usable BMI.") from error

    if not math.isfinite(bmi) or bmi <= 0:
        raise ValueError("These values do not produce a usable BMI.")
    return bmi


def classify_bmi(bmi):
    """Return the BMI category for a finite BMI value."""
    if not math.isfinite(bmi) or bmi <= 0:
        raise ValueError("BMI must be a positive finite number.")
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25:
        return "Normal"
    if bmi < 30:
        return "Overweight"
    return "Obese"


def get_category_color(category):
    """Return a suitable colour for each BMI category."""
    colors = {
        "Underweight": "#3498DB",
        "Normal": "#27AE60",
        "Overweight": "#E67E22",
        "Obese": "#E74C3C",
    }

    return colors.get(category, "#333333")


class BMIApp:
    """Main application class for the Advanced BMI Calculator."""

    def __init__(self, root):
        self.root = root
        self.root.title("BMI Calculator")
        self.root.geometry("520x560")
        self.root.resizable(False, False)
        self.root.configure(bg="#F4F6F7")

        self.create_database()
        self.create_widgets()

    def create_database(self):
        """Create the SQLite database and records table."""
        try:
            with sqlite3.connect(DATABASE_PATH) as connection:
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS records (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user TEXT NOT NULL,
                        weight REAL NOT NULL,
                        height REAL NOT NULL,
                        bmi REAL NOT NULL,
                        category TEXT NOT NULL,
                        timestamp TEXT NOT NULL
                    )
                """)

                connection.commit()

        except sqlite3.Error as error:
            messagebox.showerror(
                "Database Error",
                f"Could not create the database:\n{error}"
            )

    def create_widgets(self):
        """Create and arrange the GUI components."""

        title = tk.Label(
            self.root,
            text="BMI CALCULATOR",
            font=("Arial", 23, "bold"),
            bg="#F4F6F7",
            fg="#2C3E50"
        )
        title.pack(pady=(25, 5))

        subtitle = tk.Label(
            self.root,
            text="Advanced Version | Python Programming",
            font=("Arial", 10),
            bg="#F4F6F7",
            fg="#7F8C8D"
        )
        subtitle.pack(pady=(0, 20))

        form_frame = tk.Frame(
            self.root,
            bg="white",
            padx=30,
            pady=25,
            highlightbackground="#D5D8DC",
            highlightthickness=1
        )
        form_frame.pack(padx=35, fill="x")

        # User name field.
        tk.Label(
            form_frame,
            text="User Name",
            font=("Arial", 11, "bold"),
            bg="white"
        ).pack(anchor="w")

        self.name_entry = ttk.Entry(
            form_frame,
            font=("Arial", 12)
        )
        self.name_entry.pack(fill="x", pady=(5, 15))

        # Weight field.
        tk.Label(
            form_frame,
            text="Weight (kg)",
            font=("Arial", 11, "bold"),
            bg="white"
        ).pack(anchor="w")

        self.weight_entry = ttk.Entry(
            form_frame,
            font=("Arial", 12)
        )
        self.weight_entry.pack(fill="x", pady=(5, 15))

        # Height field.
        tk.Label(
            form_frame,
            text="Height (m)",
            font=("Arial", 11, "bold"),
            bg="white"
        ).pack(anchor="w")

        self.height_entry = ttk.Entry(
            form_frame,
            font=("Arial", 12)
        )
        self.height_entry.pack(fill="x", pady=(5, 20))

        # Calculate button.
        calculate_button = tk.Button(
            form_frame,
            text="Calculate BMI",
            command=self.calculate_and_save,
            font=("Arial", 11, "bold"),
            bg="#2980B9",
            fg="white",
            activebackground="#1F618D",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            pady=10
        )
        calculate_button.pack(fill="x")

        # Result display.
        self.result_label = tk.Label(
            self.root,
            text="Enter your details to calculate BMI.",
            font=("Arial", 12),
            bg="#F4F6F7",
            fg="#34495E",
            justify="center",
            wraplength=440
        )
        self.result_label.pack(pady=25)

        # Trend chart button.
        trend_button = tk.Button(
            self.root,
            text="View BMI Trend",
            command=self.view_bmi_trend,
            font=("Arial", 11, "bold"),
            bg="#8E44AD",
            fg="white",
            activebackground="#6C3483",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            padx=20,
            pady=10
        )
        trend_button.pack()

        footer = tk.Label(
            self.root,
            text="BMI is a screening tool, not a medical diagnosis.",
            font=("Arial", 9),
            bg="#F4F6F7",
            fg="#7F8C8D"
        )
        footer.pack(side="bottom", pady=15)

    def calculate_and_save(self):
        """Validate inputs, calculate BMI, display and save the result."""

        name = self.name_entry.get().strip()
        weight_text = self.weight_entry.get().strip()
        height_text = self.height_entry.get().strip()

        if not name:
            messagebox.showerror(
                "Input Error",
                "Please enter your name."
            )
            self.name_entry.focus_set()
            return

        try:
            weight = float(weight_text)
            height = float(height_text)

            if not math.isfinite(weight) or not math.isfinite(height):
                raise ValueError

            if weight <= 0 or height <= 0:
                messagebox.showerror(
                    "Input Error",
                    "Weight and height must be greater than zero."
                )
                return

        except ValueError:
            messagebox.showerror(
                "Input Error",
                "Please enter valid positive numeric values "
                "for weight and height."
            )
            return

        try:
            bmi = calculate_bmi(weight, height)
            category = classify_bmi(bmi)
        except ValueError as error:
            messagebox.showerror("Input Error", str(error))
            return

        self.result_label.config(
            text=(
                f"User: {name}\n"
                f"BMI: {bmi:.2f}\n"
                f"Category: {category}"
            ),
            fg=get_category_color(category),
            font=("Arial", 14, "bold")
        )

        self.save_record(name, weight, height, bmi, category)

    def save_record(self, name, weight, height, bmi, category):
        """Save a BMI calculation in the SQLite database."""

        timestamp = datetime.now().astimezone().isoformat(
            timespec="seconds"
        )

        try:
            with sqlite3.connect(DATABASE_PATH) as connection:
                connection.execute(
                    """
                    INSERT INTO records (
                        user,
                        weight,
                        height,
                        bmi,
                        category,
                        timestamp
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        weight,
                        height,
                        bmi,
                        category,
                        timestamp
                    )
                )

                connection.commit()

        except sqlite3.Error as error:
            messagebox.showerror(
                "Database Error",
                f"BMI was calculated, but the record could not "
                f"be saved:\n{error}"
            )

    def view_bmi_trend(self):
        """Display a Matplotlib chart for the selected user."""

        name = self.name_entry.get().strip()

        if not name:
            messagebox.showerror(
                "Input Error",
                "Please enter a user name to view the BMI trend."
            )
            self.name_entry.focus_set()
            return

        try:
            records = self.get_user_records(name)
        except sqlite3.Error as error:
            messagebox.showerror(
                "Database Error",
                f"Could not read BMI history:\n{error}"
            )
            return

        if len(records) < 2:
            messagebox.showinfo(
                "BMI Trend",
                f"At least 2 BMI records are required for {name}."
            )
            return

        try:
            import matplotlib.dates as mdates
            import matplotlib.pyplot as plt

            dates = [
                datetime.fromisoformat(record[0])
                for record in records
            ]

            bmi_values = [
                record[1]
                for record in records
            ]

            plt.figure(figsize=(9, 5))

            plt.plot(
                dates,
                bmi_values,
                marker="o",
                linestyle="-",
                linewidth=2,
                markersize=7,
                label="BMI"
            )

            plt.title(f"BMI Trend for {name}")
            plt.xlabel("Date and Time")
            plt.ylabel("BMI")
            plt.grid(True, linestyle="--", alpha=0.5)
            plt.legend()

            plt.gca().xaxis.set_major_formatter(
                mdates.DateFormatter("%Y-%m-%d\n%H:%M")
            )

            plt.gcf().autofmt_xdate()
            plt.tight_layout()
            plt.show()

        except ImportError:
            messagebox.showerror(
                "Missing Dependency",
                "Matplotlib is not installed.\n\n"
                "Install it using:\npip install matplotlib"
            )

        except (ValueError, OSError) as error:
            messagebox.showerror(
                "Chart Error",
                f"Could not display the BMI trend:\n{error}"
            )

    @staticmethod
    def get_user_records(name):
        """Return timestamp and BMI pairs belonging to the selected user."""
        with sqlite3.connect(DATABASE_PATH) as connection:
            cursor = connection.execute(
                """
                SELECT timestamp, bmi
                FROM records
                WHERE user = ? COLLATE NOCASE
                ORDER BY timestamp ASC, id ASC
                """,
                (name,)
            )
            return cursor.fetchall()


def main():
    """Start the Advanced BMI Calculator."""
    root = tk.Tk()
    BMIApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()