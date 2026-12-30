import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

from advanced_assistant import (
    AssistantEngine,
    SessionStore,
    build_tools,
    diagnose_openai_error,
    execute_tool,
    get_current_weather,
    load_custom_commands,
    send_test_email,
)


class AdvancedAssistantTests(unittest.TestCase):
    def setUp(self):
        self.store = SessionStore()
        self.commands = {"help": {"id": "help", "description": "Help", "action": "respond", "response": "I can help."}}

    def test_custom_config_allows_only_documented_safe_actions(self):
        with TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "commands.json"
            config_path.write_text(json.dumps({"commands": [self.commands["help"]]}), encoding="utf-8")
            self.assertEqual(load_custom_commands(config_path), self.commands)
            config_path.write_text(json.dumps({"commands": [{"id": "evil", "description": "run", "action": "shell", "response": "x"}]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_custom_commands(config_path)

    def test_tool_schemas_are_strict_and_include_only_allowlisted_functions(self):
        tools = build_tools(self.commands)
        functions = [tool for tool in tools if tool["type"] == "function"]
        self.assertTrue(all(tool["strict"] for tool in functions))
        self.assertIn("prepare_email", {tool["name"] for tool in functions})
        self.assertIn("run_custom_command", {tool["name"] for tool in functions})
        self.assertIn({"type": "web_search"}, tools)
        self.assertNotIn("run_shell", {tool["name"] for tool in functions})

    def test_tool_arguments_are_server_validated(self):
        result, action = execute_tool(
            "set_reminder",
            {"text": "Tea", "delay_seconds": True},
            session_id="s1",
            store=self.store,
            custom_commands=self.commands,
        )
        self.assertIn("error", result)
        self.assertIsNone(action)
        self.assertEqual(self.store.reminders("s1"), [])

    def test_reminders_only_claim_once_after_due(self):
        start = datetime(2025, 1, 1, tzinfo=timezone.utc)
        reminder = self.store.create_reminder("s1", "Check tea", 10, now=start)
        self.assertEqual(self.store.claim_due_reminders("s1", now=start), [])
        due = self.store.claim_due_reminders(
            "s1", now=datetime(2025, 1, 1, 0, 0, 11, tzinfo=timezone.utc)
        )
        self.assertEqual(due[0]["id"], reminder["id"])
        self.assertEqual(self.store.claim_due_reminders("s1", now=datetime(2025, 1, 2, tzinfo=timezone.utc)), [])

    def test_weather_api_response_is_mocked_and_normalized(self):
        payload = {
            "location": {"name": "Colombo", "region": "Western", "country": "Sri Lanka"},
            "current": {
                "temp_c": 29.1,
                "condition": {"text": "Partly cloudy"},
                "humidity": 70,
                "wind_kph": 14.4,
                "last_updated": "2025-01-01 12:00",
            },
        }

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(payload).encode()

        opener = Mock(return_value=FakeResponse())
        result = get_current_weather("Colombo", api_key="weather-test-secret", opener=opener)
        self.assertEqual(result["temperature_c"], 29.1)
        query = parse_qs(urlparse(opener.call_args.args[0].full_url).query)
        self.assertEqual(query["q"], ["Colombo"])
        self.assertEqual(query["key"], ["weather-test-secret"])
        self.assertNotIn("weather-test-secret", json.dumps(result))

    def test_weather_tool_rejects_invalid_city_before_request(self):
        weather = Mock(return_value={"city": "Paris"})
        result, _ = execute_tool(
            "get_weather",
            {"city": "Paris\n&key=oops"},
            session_id="s1",
            store=self.store,
            custom_commands=self.commands,
            weather_fn=weather,
            environ={"WEATHER_API_KEY": "hidden"},
        )
        self.assertIn("error", result)
        weather.assert_not_called()

    def test_email_prepare_creates_review_draft_without_sending(self):
        result, action = execute_tool(
            "prepare_email",
            {"to": "student@example.test", "subject": "Update", "body": "Done."},
            session_id="s1",
            store=self.store,
            custom_commands=self.commands,
        )
        self.assertIn("confirmation", result["message"])
        self.assertEqual(action["type"], "email_draft")
        self.assertEqual(len(self.store.pending_emails("s1")), 1)

    def test_test_email_uses_mock_smtp_and_rejects_real_domains(self):
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)
        draft = {"to": "student@example.test", "subject": "Test", "body": "Hello"}
        env = {
            "EMAIL_TEST_MODE": "true",
            "SMTP_HOST": "127.0.0.1",
            "SMTP_PORT": "1025",
            "SMTP_FROM": "assistant@example.test",
        }
        result = send_test_email(draft, environ=env, smtp_factory=Mock(return_value=smtp))
        self.assertTrue(result["sent"])
        smtp.send_message.assert_called_once()
        smtp_factory = Mock()
        denied = send_test_email(
            {**draft, "to": "student@gmail.com"},
            environ=env,
            smtp_factory=smtp_factory,
        )
        self.assertIn("error", denied)
        smtp_factory.assert_not_called()

    def test_openai_responses_api_uses_tool_call_then_final_answer(self):
        tool_call = SimpleNamespace(
            type="function_call",
            name="set_reminder",
            arguments=json.dumps({"text": "Check tea", "delay_seconds": 20}),
            call_id="call-1",
        )
        responses = [
            SimpleNamespace(output=[tool_call], output_text=""),
            SimpleNamespace(output=[], output_text="I set a reminder for 20 seconds."),
        ]

        class FakeResponses:
            def __init__(self):
                self.calls = []

            def create(self, **kwargs):
                self.calls.append(kwargs)
                return responses.pop(0)

        client = SimpleNamespace(responses=FakeResponses())
        engine = AssistantEngine(
            self.store,
            self.commands,
            environ={"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "test-model"},
            client_factory=lambda key: client,
        )
        result = engine.respond("s1", "Remind me to check tea in 20 seconds")
        self.assertIn("reminder", result["actions"][0]["type"])
        self.assertEqual(len(self.store.reminders("s1")), 1)
        self.assertEqual(client.responses.calls[0]["model"], "test-model")
        self.assertIn({"type": "web_search"}, client.responses.calls[0]["tools"])
        self.assertTrue(
            any(
                isinstance(item, dict) and item.get("type") == "function_call_output"
                for item in client.responses.calls[1]["input"]
            )
        )

    def test_missing_openai_key_reports_clear_local_fallback(self):
        engine = AssistantEngine(self.store, self.commands, environ={})
        with self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
            engine.respond("s1", "Tell me a story")

    def test_health_check_is_one_mocked_request_and_never_returns_model_text(self):
        create = Mock(return_value=SimpleNamespace(output_text="OK", output=[]))
        client = SimpleNamespace(responses=SimpleNamespace(create=create))
        engine = AssistantEngine(
            self.store,
            self.commands,
            environ={"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "test-model"},
            client_factory=lambda key: client,
        )
        result = engine.health_check()
        self.assertEqual(result["key_configured"], True)
        self.assertEqual(result["api_request_succeeded"], True)
        self.assertNotIn("OK", json.dumps(result))
        create.assert_called_once_with(
            model="test-model", input="Reply with OK.", max_output_tokens=8
        )

    def test_health_check_with_missing_key_makes_no_request(self):
        factory = Mock()
        engine = AssistantEngine(self.store, self.commands, environ={}, client_factory=factory)
        result = engine.health_check()
        self.assertFalse(result["key_configured"])
        self.assertFalse(result["api_request_succeeded"])
        factory.assert_not_called()

    def test_api_diagnostics_distinguish_errors_without_logging_messages(self):
        class ApiFailure(Exception):
            status_code = 401
            request_id = "req-safe-id"
            body = {"error": {"code": "invalid_api_key", "message": "SECRET_VALUE"}}

        with self.assertLogs("advanced_assistant", level="WARNING") as captured:
            invalid_key = diagnose_openai_error(ApiFailure("SECRET_VALUE"))
        self.assertEqual(invalid_key["category"], "invalid_key")
        self.assertEqual(invalid_key["http_status"], 401)
        self.assertEqual(invalid_key["request_id"], "req-safe-id")
        self.assertNotIn("SECRET_VALUE", " ".join(captured.output))

        cases = [
            (404, "model_unavailable"),
            (429, "billing_or_quota"),
            (504, "network_timeout"),
        ]
        with self.assertLogs("advanced_assistant", level="WARNING"):
            for status, expected in cases:
                error = type("SdkFailure", (Exception,), {"status_code": status})()
                self.assertEqual(diagnose_openai_error(error)["category"], expected)

    def test_web_search_annotations_become_clickable_source_actions(self):
        annotation = SimpleNamespace(
            type="url_citation",
            title="Example News",
            url="https://news.example.test/story",
        )
        part = SimpleNamespace(annotations=[annotation])
        message = SimpleNamespace(content=[part])
        response = SimpleNamespace(
            output=[message], output_text="A current answer with a citation."
        )
        engine = AssistantEngine(
            self.store,
            self.commands,
            environ={"OPENAI_API_KEY": "test-key"},
            client_factory=lambda key: SimpleNamespace(
                responses=SimpleNamespace(create=Mock(return_value=response))
            ),
        )
        result = engine.respond("s1", "What is the latest news?")
        self.assertEqual(
            result["actions"],
            [{"type": "source", "title": "Example News", "url": "https://news.example.test/story"}],
        )


if __name__ == "__main__":
    unittest.main()
