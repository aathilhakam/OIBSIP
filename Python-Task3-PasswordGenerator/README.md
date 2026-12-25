# SecurePass – Advanced Random Password Generator

SecurePass is a PyQt5 desktop application for generating random passwords.

## Features

- Cryptographically secure character selection using Python's `secrets` module.
- Selection of uppercase, lowercase, numeric, and symbol character groups.
- Password lengths from 8 to 128 characters.
- Optional exclusion of ambiguous characters (`0`, `O`, `1`, and `l`).
- A session-only history containing at most the five most recent passwords.
- Clipboard copy controls and a show/hide password toggle.

The strength indicator is a simple estimate based on password length and
character diversity. It is not a security guarantee, an entropy measurement,
or a substitute for an independent security review.

Passwords are not written to files or databases by the application. History is
kept in memory only for the current session. Generating a password also copies
it to the system clipboard; other applications with clipboard access may be
able to read clipboard contents.

## Setup and use

From this directory, install the pinned dependencies and launch the app:

```sh
python -m pip install -r requirements.txt
python src/main.py
```

## Tests

Run the unit and headless GUI tests with:

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
```
