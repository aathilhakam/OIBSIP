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
        homepage = self.client.get("/")
        self.assertEqual(homepage.status_code, 200)
        self.assertIn(b"<title>Voice Assistant</title>", homepage.data)
        self.assertIn(b'class="brand-mark"', homepage.data)
        self.assertIn(b'<svg class="brand-mark"', homepage.data)
        self.assertIn(b'id="clear-conversation"', homepage.data)
        self.assertIn(b">Clear history</button>", homepage.data)
        for path in ("/static/styles.css", "/static/app.js"):
            response = self.client.get(path)
            try:
                self.assertEqual(response.status_code, 200)
            finally:
                response.close()

    def test_typed_message_is_saved_with_assistant_reply_in_order(self):
        response = self.client.post("/api/command", json={"command": "hello"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json["history"],
            [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "Hello! How can I help you?"},
            ],
        )

    def test_microphone_transcript_is_saved_as_a_user_message(self):
        transcript = "hello from the microphone"
        response = self.client.post("/api/command", json={"command": transcript})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json["history"][0],
            {"role": "user", "content": transcript},
        )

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

        def respond(session_id, text):
            answer = "I prepared that search."
            web_app.SESSION_STORE.append_turn(session_id, text, answer)
            return {
                "response": answer,
                "actions": [{"type": "search", "url": "https://www.google.com/search?q=docs"}],
            }

        engine.respond.side_effect = respond
        app.config["ASSISTANT_ENGINE"] = engine
        response = self.client.post(
            "/api/command", json={"command": "Find official docs about this topic"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["mode"], "ai")
        self.assertEqual(response.json["actions"][0]["type"], "search")
        self.assertEqual(response.json["history"][-1]["role"], "assistant")
        self.assertEqual(response.json["history"][-1]["content"], "I prepared that search.")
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
        self.assertEqual(len(first.get("/api/conversation").json["messages"]), 2)
        self.assertEqual(len(second.get("/api/conversation").json["messages"]), 2)
        self.assertEqual(first.post("/api/conversation/reset").status_code, 200)
        self.assertEqual(first.get("/api/conversation").json["messages"], [])
        self.assertEqual(len(web_app.SESSION_STORE.reminders(first_id)), 1)
        self.assertEqual(len(second.get("/api/conversation").json["messages"]), 2)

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
