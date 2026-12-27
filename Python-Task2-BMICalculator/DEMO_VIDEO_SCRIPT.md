# Two-minute demonstration script

## 0:00–0:02 — Static title card (first two seconds)

Show only a static title card, with these exact lines:

```text
Full Name: [Your Full Name]
Python Programming
Task 2: BMI Calculator
```

## 0:02–0:27 — Beginner CLI

**Narration:** “This is my Oasis Infobyte SIP Python Programming Internship
Task 2 BMI Calculator. The beginner version runs in the terminal and checks
that weight and height are valid positive values.”

Run `python3 bmi_calculator.py`. Enter `70` for weight in kilograms and `1.75`
for height in metres.

**Narration:** “For 70 kilograms and 1.75 metres, the result is BMI 22.86,
classified as Normal.”

## 0:27–0:50 — Validation

Restart `python3 bmi_calculator.py`; at the weight prompt enter `seventy`,
then enter `-5` after the retry prompt. Enter `70` after the next retry and
`1.75` for height.

**Narration:** “Non-numeric input and a negative value are rejected with
readable messages, and the calculator prompts again instead of stopping.”

## 0:50–1:05 — Open the advanced GUI

Run `python3 bmi_calculator_gui.py`.

**Narration:** “The advanced version is a Tkinter desktop application. It
collects a username, weight, and height, and stores each successful result
in a local SQLite database.”

## 1:05–1:25 — Normal result

Enter name `Alex`, weight `70`, height `1.75`, then select **Calculate BMI**.

**Narration:** “Alex’s BMI is 22.86, shown in green as Normal.”

## 1:25–1:42 — Obese result

Enter name `Alex`, weight `100`, height `1.70`, then select **Calculate BMI**.

**Narration:** “With 100 kilograms and 1.70 metres, the result is BMI 34.60,
shown in red as Obese.”

## 1:42–2:00 — BMI trend

With `Alex` still selected, choose **View BMI Trend**.

**Narration:** “The trend chart retrieves Alex’s saved records and plots BMI
by date and time. The chart is available after at least two calculations.
BMI is a screening tool, not a medical diagnosis.”
