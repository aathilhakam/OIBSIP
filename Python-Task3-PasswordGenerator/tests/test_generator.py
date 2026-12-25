
import secrets
import unittest
from unittest.mock import patch

from src.password_generator import generate_password
from src.strength_checker import check_password_strength


class PasswordGeneratorTests(unittest.TestCase):

    def test_minimum_password_length(self):
        password = generate_password(8)
        self.assertEqual(len(password), 8)

    def test_maximum_password_length(self):
        password = generate_password(128)
        self.assertEqual(len(password), 128)

    def test_passwords_differ_across_repeated_generations(self):
        passwords = {generate_password(16) for _ in range(20)}
        self.assertGreater(len(passwords), 1)

    def test_selected_categories_are_included(self):
        password = generate_password(
            16,
            use_uppercase=True,
            use_lowercase=True,
            use_numbers=True,
            use_symbols=True
        )

        self.assertTrue(any(c.isupper() for c in password))
        self.assertTrue(any(c.islower() for c in password))
        self.assertTrue(any(c.isdigit() for c in password))
        self.assertTrue(any(not c.isalnum() for c in password))

    def test_unselected_categories_are_not_included(self):
        password = generate_password(
            32,
            use_uppercase=True,
            use_lowercase=False,
            use_numbers=True,
            use_symbols=False,
        )

        self.assertTrue(any(c.isupper() for c in password))
        self.assertTrue(any(c.isdigit() for c in password))
        self.assertFalse(any(c.islower() for c in password))
        self.assertFalse(any(not c.isalnum() for c in password))

    def test_ambiguous_characters_are_excluded(self):
        password = generate_password(
            32,
            exclude_ambiguous=True
        )

        for character in "0O1l":
            self.assertNotIn(character, password)

    def test_ambiguous_characters_are_allowed_when_not_excluded(self):
        with patch(
            "src.password_generator.secrets.choice",
            side_effect=lambda characters: characters[0],
        ):
            password = generate_password(
                8,
                use_uppercase=False,
                use_lowercase=False,
                use_numbers=True,
                use_symbols=True,
            )

        self.assertIn("0", password)

    def test_password_generation_uses_secrets_randomness(self):
        with (
            patch(
                "src.password_generator.secrets.choice",
                wraps=secrets.choice,
            ) as secure_choice,
            patch(
                "src.password_generator.secrets.SystemRandom.shuffle"
            ) as secure_shuffle,
        ):
            generate_password(16)

        self.assertEqual(secure_choice.call_count, 16)
        secure_shuffle.assert_called_once()

    def test_invalid_length(self):
        for length in (7, 129, 8.5, "8", None, True):
            with self.subTest(length=type(length).__name__):
                with self.assertRaises(ValueError):
                    generate_password(length)  # type: ignore[arg-type]

    def test_insufficient_categories(self):
        with self.assertRaises(ValueError):
            generate_password(
                16,
                use_uppercase=True,
                use_lowercase=False,
                use_numbers=False,
                use_symbols=False
            )

    def test_no_character_categories_selected(self):
        with self.assertRaises(ValueError):
            generate_password(
                16,
                use_uppercase=False,
                use_lowercase=False,
                use_numbers=False,
                use_symbols=False,
            )


if __name__ == "__main__":
    unittest.main()
