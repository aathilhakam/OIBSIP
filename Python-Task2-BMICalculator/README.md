# BMI Calculator

Oasis Infobyte SIP – Python Programming Internship, Task 2. This project offers
three ways to calculate Body Mass Index (BMI): a beginner-friendly command-line
program, a responsive healthcare-style web app, and an advanced Tkinter desktop
application.

BMI is calculated as `weight in kg / height in metres ** 2`. Both versions
classify results as Underweight (< 18.5), Normal (18.5–< 25), Overweight
(25–< 30), or Obese (>= 30). Input values must be positive and finite.

## Beginner tier: command line

`bmi_calculator.py` prompts for weight and height, re-prompts after invalid
input, then prints BMI to two decimal places and its category.

Feature checklist:

- [x] Positive, finite numeric input validation
- [x] Clear errors and retry prompts for invalid values
- [x] BMI and category output formatted to two decimals

Run it from this directory:

```bash
python3 bmi_calculator.py
```

Example:

```text
Enter your weight (kg): 70
Enter your height (m): 1.75

             BMI RESULT
Weight   : 70.00 kg
Height   : 1.75 m
BMI      : 22.86
Category : Normal
```

## Advanced tier: desktop GUI

`bmi_calculator_gui.py` provides a Tkinter desktop interface for named users.
Successful calculations are stored in a local SQLite database, and the
`View BMI Trend` button charts the selected user's history.

Feature checklist:

- [x] Name, weight (kg), and height (m) fields
- [x] Validation dialogs for missing, non-numeric, non-positive, and
  non-finite input
- [x] Two-decimal result with category-specific colour
- [x] Per-user history in SQLite using parameterized queries
- [x] Matplotlib history chart with a minimum-record information message
- [x] Helpful database and missing-Matplotlib error dialogs

Run it from this directory:

```bash
python3 bmi_calculator_gui.py
```

Tkinter and SQLite are included with most Python 3 distributions. Install
Matplotlib to enable trend charts:

```bash
python3 -m pip install matplotlib
```

The GUI still works without Matplotlib; selecting a trend with at least two
records displays an installation message. On some Linux installations,
Tkinter must be installed through the operating system's package manager.

## Responsive healthcare homepage

`web_app.py` serves the browser-based BMI Health Calculator using Python's
standard library. It reuses the beginner calculator's BMI calculation and
classification functions. The UI includes responsive navigation, metric and
imperial units, a loading state, an adult screening-range indicator, and
supportive general health guidance. Adults see a different, non-prescriptive
context note for each adult screening range; the general healthy-habit cards
remain the same for everyone. The browser submits the converted values to the
local Python server; no account or persistent storage is used.

For people under 20, the app displays the BMI number without an adult
classification and explains that interpretation requires age- and sex-specific
growth charts and a qualified healthcare professional. For adults, it shows
the general adult screening range and its limitations. It does not provide
weight-loss targets, calorie restrictions, or body-changing instructions.

Run it from this directory:

```bash
python3 web_app.py
```

Open the URL printed by the server (by default
[`http://127.0.0.1:8000`](http://127.0.0.1:8000)) in a browser. Stop the server
with `Ctrl+C`.

### Deploying the web app to Vercel

In Vercel, set the project Root Directory to `Python-Task2-BMICalculator`.
The deployment entry point is `src/main.py`; `vercel.json` rewrites requests
to that handler. The handler serves files from `web/` and does not start the
local development server when imported. No external Python dependencies are
required.

## Database

On startup, the GUI creates `bmi_records.db` beside `bmi_calculator_gui.py`
and creates a `records` table if needed. The table contains `id`, `user`,
`weight`, `height`, `bmi`, `category`, and `timestamp`. Each successful
calculation is saved with its entered name and a local timezone-aware
timestamp. Trend queries are parameterized and restricted to the selected
username. The database is local to this project and excluded from Git.

## BMI trend chart

Enter the username and select **View BMI Trend**. The application retrieves
that user's records in timestamp order and plots BMI against date and time
with markers, a grid, title, and labeled axes. At least two records for that
user are needed to draw a trend. A chart is not shown for users with fewer
records.

## Installation and testing

Use Python 3. No third-party package is required for the beginner or web
application; Matplotlib is optional for the Tkinter trend chart.

```bash
cd Python-Task2-BMICalculator
python3 -m pip install matplotlib
python3 -m unittest discover -s tests -v
```

To check syntax for every Python source and test file:

```bash
python3 -m py_compile bmi_calculator.py bmi_calculator_gui.py web_app.py tests/test_bmi_calculator.py tests/test_web_app.py
```

## Screenshots

Capture genuine screenshots of the running applications and save them in
`screenshots/`. Required image names and capture notes are listed in
[`screenshots/README.txt`](screenshots/README.txt). Do not use generated or
mock screenshots as application evidence.

## Disclaimer

BMI is a general screening measure, not a diagnosis or a complete measure of
health. It does not account for factors such as age, body composition, or
pregnancy. Consult a qualified healthcare professional for personal medical
guidance.
