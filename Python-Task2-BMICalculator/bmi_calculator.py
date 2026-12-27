"""Beginner command-line BMI calculator for the Oasis Infobyte SIP."""

import math


def get_positive_float(prompt):
    """Prompt repeatedly until the user enters a positive finite number."""
    while True:
        try:
            number = float(input(prompt).strip())
        except ValueError:
            print("Error: Please enter a numeric value.")
            continue

        if not math.isfinite(number):
            print("Error: Please enter a finite number, not NaN or infinity.")
            continue
        if number <= 0:
            print("Error: Please enter a number greater than zero.")
            continue
        return number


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


def main():
    """Run the command-line BMI calculator."""
    print("=" * 40)
    print("         BMI CALCULATOR")
    print("       Beginner Version")
    print("=" * 40)

    weight = get_positive_float("Enter your weight (kg): ")
    height = get_positive_float("Enter your height (m): ")
    bmi = calculate_bmi(weight, height)
    category = classify_bmi(bmi)

    print("\n" + "=" * 40)
    print("             BMI RESULT")
    print("=" * 40)
    print(f"Weight   : {weight:.2f} kg")
    print(f"Height   : {height:.2f} m")
    print(f"BMI      : {bmi:.2f}")
    print(f"Category : {category}")
    print("=" * 40)


if __name__ == "__main__":
    main()
