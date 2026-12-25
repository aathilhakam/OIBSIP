import unittest

from src.strength_checker import check_password_strength


class PasswordStrengthTests(unittest.TestCase):
    def test_weak_password_score(self):
        strength, score = check_password_strength("a")

        self.assertEqual(strength, "Weak")
        self.assertEqual(score, 1)

    def test_medium_password_score(self):
        strength, score = check_password_strength("aB3!")

        self.assertEqual(strength, "Medium")
        self.assertEqual(score, 4)

    def test_strong_password_score(self):
        strength, score = check_password_strength("Abcdefgh123!@#$")

        self.assertEqual(strength, "Strong")
        self.assertEqual(score, 6)

    def test_score_is_bounded_from_zero_to_seven(self):
        for password in ("", "a", "aB3!", "Abcdefgh123!@#$"):
            with self.subTest(password_length=len(password)):
                _, score = check_password_strength(password)
                self.assertGreaterEqual(score, 0)
                self.assertLessEqual(score, 7)


if __name__ == "__main__":
    unittest.main()
