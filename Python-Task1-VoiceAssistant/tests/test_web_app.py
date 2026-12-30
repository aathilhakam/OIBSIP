import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

import web_app
from advanced_assistant import AssistantConfigurationError
from web_app import app


class WebAppTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        app.config.pop("ASSISTANT_ENGINE", None)
        self.client = app.test_client()

    def test_homepage_and_static_assets_load(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        for path in ("/static/styles.css", "/static/app.js"):
            response = self.client.get(path)
            try:
                self.assertEqual(response.status_code, 200)
            finally:
                response.close()

    def test_supported_greeting(self):
        response = self.client.post("/api/command", json={"command": "hello"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["response"], "Hello! How can I help you?")
        self.assertEqual(response.json["mode"], "local")

    def test_search_returns_encoded_link_action(self):
        response = self.client.post(
            "/api/command", json={"command": "search for cats & dogs"}
        )
        self.assertEqual(response.status_code, 200)
        result = response.json
        self.assertEqual(
            parse_qs(urlparse(result["actions"][0]["url"]).query)["q"],
            ["cats & dogs"],
        )
        self.assertIn("prepared", result["response"])

    def test_invalid_and_oversized_payloads_are_rejected(self):
        self.assertEqual(self.client.post("/api/command", json=[]).status_code, 400)
        self.assertEqual(
            self.client.post("/api/command", json={"command": "x" * 2001}).status_code,
            400,
        )

    def test_open_ended_command_uses_ai_engine_and_returns_actions(self):
        engine = Mock()
        engine.respond.return_value = {
            "response": "I prepared that search.",
            "actions": [{"type": "search", "url": "https://www.google.com/search?q=docs"}],
        }
        app.config["ASSISTANT_ENGINE"] = engine
        response = self.client.post(
            "/api/command", json={"command": "Find official docs about this topic"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["mode"], "ai")
        self.assertEqual(response.json["actions"][0]["type"], "search")
        engine.respond.assert_called_once()

    def test_ai_unavailable_is_clear_but_local_commands_still_work(self):
        engine = Mock()
        engine.respond.side_effect = AssistantConfigurationError(
            "OpenAI is not configured. Add a replacement OPENAI_API_KEY locally."
        )
        app.config["ASSISTANT_ENGINE"] = engine
        unavailable = self.client.post(
            "/api/command", json={"command": "Explain quantum mechanics"}
        )
        self.assertEqual(unavailable.status_code, 503)
        self.assertIn("OPENAI_API_KEY", unavailable.json["error"])
        self.assertNotIn("private SDK details", unavailable.json["error"])
        local = self.client.post("/api/command", json={"command": "hello"})
        self.assertEqual(local.status_code, 200)
        self.assertEqual(local.json["mode"], "local")

    def test_health_check_returns_only_safe_status_fields(self):
        engine = Mock()
        engine.health_check.return_value = {
            "key_configured": True,
            "api_request_succeeded": False,
            "category": "model_unavailable",
            "message": "Configured model unavailable.",
            "error_type": "NotFoundError",
            "http_status": 404,
            "request_id": "req-test",
        }
        app.config["ASSISTANT_ENGINE"] = engine
        response = self.client.post("/api/health/check")
        self.assertEqual(response.status_code, 503)
        self.assertTrue(response.json["key_configured"])
        self.assertFalse(response.json["api_request_succeeded"])
        self.assertNotIn("api_key", response.json)
        engine.health_check.assert_called_once_with()

    def test_session_context_is_separate_and_reset_clears_conversation_only(self):
        first, second = app.test_client(), app.test_client()
        first.post("/api/command", json={"command": "hello"})
        second.post("/api/command", json={"command": "hello"})
        with first.session_transaction() as stored_session:
            first_id = stored_session["assistant_session_id"]
        with second.session_transaction() as stored_session:
            second_id = stored_session["assistant_session_id"]
        self.assertNotEqual(first_id, second_id)
        web_app.SESSION_STORE.create_reminder(first_id, "Tea", 20)
        self.assertEqual(len(web_app.SESSION_STORE.history(first_id)), 2)
        first.post("/api/conversation/reset")
        self.assertEqual(web_app.SESSION_STORE.history(first_id), [])
        self.assertEqual(len(web_app.SESSION_STORE.reminders(first_id)), 1)
        self.assertEqual(len(web_app.SESSION_STORE.history(second_id)), 2)

    def test_reminder_claim_endpoint_is_session_scoped(self):
        with self.client.session_transaction() as stored_session:
            session_id = stored_session.setdefault("assistant_session_id", "reminder-test")
        web_app.SESSION_STORE.create_reminder(session_id, "Take a break", 1)
        result = self.client.post("/api/reminders/claim")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["reminders"], [])

    def test_email_confirmation_uses_mock_and_clears_confirmed_draft(self):
        with self.client.session_transaction() as stored_session:
            session_id = stored_session.setdefault("assistant_session_id", "email-test")
        draft = web_app.SESSION_STORE.prepare_email(
            session_id, "student@example.test", "Demo", "Draft text"
        )
        sender = Mock(return_value={"sent": True, "message": "Email sent to test inbox."})
        with patch.object(web_app, "send_test_email", sender):
            response = self.client.post(
                "/api/email/confirm", json={"draft_id": draft["id"]}
            )
        self.assertEqual(response.status_code, 200)
        sender.assert_called_once_with(draft)
        self.assertEqual(web_app.SESSION_STORE.pending_emails(session_id), [])


if __name__ == "__main__":
    unittest.main()
