
def check_password_strength(password: str) -> tuple[str, int]:
    """Estimate password strength using length and character diversity."""

    if not password:
        return "Weak", 0

    score = 0

    if len(password) >= 8:
        score += 1

    if len(password) >= 12:
        score += 1

    if len(password) >= 16:
        score += 1

    if any(c.islower() for c in password):
        score += 1

    if any(c.isupper() for c in password):
        score += 1

    if any(c.isdigit() for c in password):
        score += 1

    if any(not c.isalnum() for c in password):
        score += 1

    if score <= 3:
        return "Weak", score

    if score <= 5:
        return "Medium", score

    return "Strong", score
