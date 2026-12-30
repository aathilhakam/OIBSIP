"""Flask interface for the local and AI-powered browser assistant."""

from pathlib import Path
import os
import secrets

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session

from advanced_assistant import (
    AssistantConfigurationError,
    AssistantEngine,
    OpenAIRequestError,
    SessionStore,
    diagnose_openai_error,
    load_custom_commands,
    send_test_email,
)
from command_logic import process_command


PROJECT_DIRECTORY = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIRECTORY / ".env")
custom_commands_path = Path(
    os.getenv("CUSTOM_COMMANDS_FILE", str(PROJECT_DIRECTORY / "custom_commands.json"))
)
if not custom_commands_path.is_absolute():
    custom_commands_path = PROJECT_DIRECTORY / custom_commands_path
CUSTOM_COMMANDS = load_custom_commands(custom_commands_path)
SESSION_STORE = SessionStore()
ASSISTANT_ENGINE = AssistantEngine(SESSION_STORE, CUSTOM_COMMANDS)

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)


def _session_id():
    if "assistant_session_id" not in session:
        session["assistant_session_id"] = secrets.token_urlsafe(32)
    return session["assistant_session_id"]


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/command")
def command():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("command"), str):
        return jsonify({"error": "Send a command as a JSON string."}), 400

    text = payload["command"].strip()
    if len(text) > 2000:
        return jsonify({"error": "Commands must be 2000 characters or fewer."}), 400
    session_id = _session_id()

    local_result = process_command(text)
    if not text or not local_result.message.startswith("I didn't recognize"):
        actions = []
        if local_result.search_url:
            actions.append(
                {
                    "type": "search",
                    "query": text,
                    "url": local_result.search_url,
                }
            )
        SESSION_STORE.append_turn(session_id, text, local_result.message)
        return jsonify(
            {
                "response": local_result.message,
                "actions": actions,
                "keep_running": local_result.keep_running,
                "mode": "local",
                "history": SESSION_STORE.history(session_id),
            }
        )

    engine = app.config.get("ASSISTANT_ENGINE", ASSISTANT_ENGINE)
    try:
        result = engine.respond(session_id, text)
    except AssistantConfigurationError as error:
        return (
            jsonify(
                {
                    "error": str(error),
                    "category": "configuration",
                    "local_commands_available": True,
                }
            ),
            503,
        )
    except OpenAIRequestError as error:
        return (
            jsonify(
                {
                    "error": error.diagnostics["message"],
                    "category": error.diagnostics["category"],
                    "error_type": error.diagnostics["error_type"],
                    "http_status": error.diagnostics["http_status"],
                    "request_id": error.diagnostics["request_id"],
                    "local_commands_available": True,
                }
            ),
            503,
        )
    except Exception as error:
        diagnostics = diagnose_openai_error(error)
        return (
            jsonify(
                {
                    "error": diagnostics["message"],
                    "category": diagnostics["category"],
                    "error_type": diagnostics["error_type"],
                    "http_status": diagnostics["http_status"],
                    "request_id": diagnostics["request_id"],
                    "local_commands_available": True,
                }
            ),
            503,
        )
    return jsonify(
        {
            **result,
            "keep_running": True,
            "mode": "ai",
            "history": SESSION_STORE.history(session_id),
        }
    )


@app.get("/api/conversation")
def conversation():
    return jsonify({"messages": SESSION_STORE.history(_session_id())})


@app.post("/api/health/check")
def check_ai_connection():
    """Check the selected AI provider; no key or model output is returned."""
    engine = app.config.get("ASSISTANT_ENGINE", ASSISTANT_ENGINE)
    result = engine.health_check()
    status = 200 if result.get("api_request_succeeded") else 503
    return jsonify(result), status


@app.get("/api/state")
def state():
    session_id = _session_id()
    return jsonify(
        {
            "reminders": SESSION_STORE.reminders(session_id),
            "pending_emails": SESSION_STORE.pending_emails(session_id),
        }
    )


@app.post("/api/reminders/claim")
def claim_reminders():
    return jsonify({"reminders": SESSION_STORE.claim_due_reminders(_session_id())})


@app.post("/api/email/confirm")
def confirm_email():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("draft_id"), str):
        return jsonify({"error": "Choose a pending email draft to confirm."}), 400
    session_id = _session_id()
    draft = SESSION_STORE.get_email(session_id, payload["draft_id"])
    if draft is None:
        return jsonify({"error": "That email draft is no longer pending."}), 404

    result = send_test_email(draft)
    if result.get("sent"):
        SESSION_STORE.remove_email(session_id, draft["id"])
        return jsonify(result)
    return jsonify(result), 503


@app.post("/api/conversation/reset")
def reset_conversation():
    session_id = _session_id()
    SESSION_STORE.clear_conversation(session_id)
    return jsonify({"cleared": True})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
