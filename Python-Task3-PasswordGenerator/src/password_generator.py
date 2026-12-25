
import secrets
import string


AMBIGUOUS_CHARACTERS = "0O1l"
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


def generate_password(
    length: int,
    use_uppercase: bool = True,
    use_lowercase: bool = True,
    use_numbers: bool = True,
    use_symbols: bool = True,
    exclude_ambiguous: bool = False,
) -> str:
    """Generate a cryptographically secure password."""

    if isinstance(length, bool) or not isinstance(length, int):
        raise ValueError("Password length must be an integer.")

    if length < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password length must be at least {MIN_PASSWORD_LENGTH}."
        )

    if length > MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Password length must be at most {MAX_PASSWORD_LENGTH}."
        )

    categories = []

    if use_uppercase:
        categories.append(string.ascii_uppercase)

    if use_lowercase:
        categories.append(string.ascii_lowercase)

    if use_numbers:
        categories.append(string.digits)

    if use_symbols:
        categories.append("!@#$%^&*()-_=+[]{};:,.?/")

    if len(categories) < 2:
        raise ValueError("Select at least two character types.")

    if exclude_ambiguous:
        categories = [
            "".join(c for c in group if c not in AMBIGUOUS_CHARACTERS)
            for group in categories
        ]

    if any(not group for group in categories):
        raise ValueError("One of the selected character groups is empty.")

    # Guarantee at least one character from each selected category.
    password_chars = [
        secrets.choice(group) for group in categories
    ]

    # Combine all selected character groups.
    all_characters = "".join(categories)

    # Fill the remaining password positions securely.
    for _ in range(length - len(password_chars)):
        password_chars.append(secrets.choice(all_characters))

    # Securely shuffle the generated characters.
    secrets.SystemRandom().shuffle(password_chars)

    return "".join(password_chars)
