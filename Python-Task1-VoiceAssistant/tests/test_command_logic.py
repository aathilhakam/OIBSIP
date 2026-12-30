import unittest
from datetime import datetime, timezone
from urllib.parse import urlparse, parse_qs

from command_logic import process_command


class CommandLogicTests(unittest.TestCase):
    def test_greeting(self):
        self.assertEqual(process_command("Hi").message, "Hello! How can I help you?")

    def test_time_and_date_use_provided_clock(self):
        moment = datetime(2025, 3, 4, 16, 5, tzinfo=timezone.utc)
        self.assertEqual(
            process_command("What time is it?", now=moment).message,
            "The current time is 04:05 PM.",
        )
        self.assertEqual(
            process_command("What is the date?", now=moment).message,
            "Today is Tuesday, March 04, 2025.",
        )

    def test_search_query_is_encoded(self):
        result = process_command("Search the web for cats & dogs")
        parsed = urlparse(result.search_url)
        self.assertEqual(parsed.netloc, "www.google.com")
        self.assertEqual(parse_qs(parsed.query)["q"], ["cats & dogs"])
        self.assertIn("cats & dogs", result.message)

    def test_unsupported_command_does_not_claim_success(self):
        result = process_command("turn on the lights")
        self.assertIn("didn't recognize", result.message)
        self.assertIsNone(result.search_url)

    def test_stop_command_ends_cli_loop(self):
        result = process_command("stop")
        self.assertFalse(result.keep_running)
        self.assertIn("Goodbye", result.message)


if __name__ == "__main__":
    unittest.main()
