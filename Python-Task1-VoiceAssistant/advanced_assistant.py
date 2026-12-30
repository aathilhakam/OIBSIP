"""Safe server-side tools and local or hosted AI orchestration for the assistant."""

from copy import deepcopy
from datetime import datetime, timedelta
from email.message import EmailMessage
import json
import logging
import os
import re
import secrets
import smtplib
from threading import RLock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


ALLOWED_CUSTOM_ACTIONS = {"respond", "web_search", "tell_time", "tell_date"}
WEATHER_CITY_PATTERN = re.compile(r"^[\w\s,.'()\-]{1,100}$", re.UNICODE)
EMAIL_PATTERN = re.compile(r"^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.test$", re.IGNORECASE)
ASSISTANT_INSTRUCTIONS = """You are a concise, friendly voice assistant. Answer ordinary questions directly.
Use the provided function tools for current time/date, web searches, weather,
reminders, email drafts, and configured custom commands. Never claim an action
was completed unless the server tool result confirms it. Email tools only
prepare a draft; tell the user it is pending review and confirmation. Never
request or reveal secrets, run code, access files, or invent tool results.
For current news and other time-sensitive requests, use search_latest_news to
retrieve recent article headlines and links. Base your answer on those results,
mention their dates, and do not invent details beyond the headlines. If no
relevant results are returned, say that clearly and offer a search link."""

LOGGER = logging.getLogger(__name__)


class OpenAIRequestError(RuntimeError):
    def __init__(self, diagnostics):
        super().__init__(diagnostics["message"])
        self.diagnostics = diagnostics


class AssistantConfigurationError(RuntimeError):
    pass


def diagnose_openai_error(error):
    """Return a safe user diagnostic and log no exception message or secret."""
    error_type = type(error).__name__
    status = getattr(error, "status_code", None)
    if not isinstance(status, int):
        status = None
    request_id = getattr(error, "request_id", None)
    if not request_id:
        response = getattr(error, "response", None)
        headers = getattr(response, "headers", {}) or {}
        request_id = headers.get("x-request-id") if hasattr(headers, "get") else None
    if isinstance(request_id, str):
        request_id = re.sub(r"[^A-Za-z0-9_.-]", "", request_id)[:120] or None
    else:
        request_id = None

    body = getattr(error, "body", None)
    api_code = None
    if isinstance(body, dict):
        details = body.get("error")
        if isinstance(details, dict) and isinstance(details.get("code"), str):
            api_code = details["code"].casefold()

    if status == 401 or "Authentication" in error_type or api_code in {"invalid_api_key", "authentication_error"}:
        category = "invalid_key"
        message = "OpenAI rejected the API key. Replace it with a valid key in your local .env file."
    elif status == 404 or "NotFound" in error_type or api_code in {"model_not_found", "model_access_denied"}:
        category = "model_unavailable"
        message = "The configured model is unavailable to this API project. Check OPENAI_MODEL and your project’s model access."
    elif status in {402, 429} or "RateLimit" in error_type or api_code in {"insufficient_quota", "billing_hard_limit_reached"}:
        category = "billing_or_quota"
        message = "The OpenAI API project has a billing, quota, or rate limit issue. Check its API billing and limits."
    elif status in {408, 504} or "Timeout" in error_type or "Connection" in error_type:
        category = "network_timeout"
        message = "The OpenAI request timed out or could not reach the service. Check your connection and try again."
    elif status is not None and status >= 500:
        category = "service_unavailable"
        message = "The OpenAI service is temporarily unavailable. Try again shortly."
    else:
        category = "api_error"
        message = "The OpenAI API request failed. Check the configured model and API project, then try again."

    LOGGER.warning(
        "OpenAI API failure type=%s http_status=%s request_id=%s",
        error_type,
        status if status is not None else "none",
        request_id or "none",
    )
    return {
        "category": category,
        "message": message,
        "error_type": error_type,
        "http_status": status,
        "request_id": request_id,
    }


def diagnose_ollama_error(error):
    """Return safe, local-provider diagnostics without logging response bodies."""
    error_type = type(error).__name__
    status = getattr(error, "status_code", None)
    if not isinstance(status, int):
        status = None
    if "Connect" in error_type or "Connection" in error_type or "Timeout" in error_type:
        category = "ollama_unavailable"
        message = "Cannot connect to Ollama. Open the Ollama app and check OLLAMA_BASE_URL."
    elif status == 404 or "NotFound" in error_type:
        category = "ollama_model_missing"
        message = "Ollama could not find the configured model. In Terminal, run: ollama pull " + os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    else:
        category = "ollama_error"
        message = "The local Ollama request failed. Check that the model is installed and try again."
    LOGGER.warning("Ollama request failure type=%s http_status=%s", error_type, status if status is not None else "none")
    return {"category": category, "message": message, "error_type": error_type, "http_status": status, "request_id": None}


def _response_sources(response):
    """Extract only official URL citation annotations for the browser UI."""
    sources = []
    seen = set()
    for item in getattr(response, "output", []) or []:
        for part in getattr(item, "content", []) or []:
            for annotation in getattr(part, "annotations", []) or []:
                if getattr(annotation, "type", None) != "url_citation":
                    continue
                url = getattr(annotation, "url", None)
                title = getattr(annotation, "title", None) or url
                if not isinstance(url, str) or not url.startswith("https://") or url in seen:
                    continue
                seen.add(url)
                sources.append({"type": "source", "title": str(title)[:200], "url": url})
    return sources


class SessionStore:
    """Small in-memory per-browser-session state store."""

    def __init__(self):
        self._sessions = {}
        self._lock = RLock()

    def _state(self, session_id):
        return self._sessions.setdefault(
            session_id,
            {"messages": [], "reminders": {}, "emails": {}},
        )

    def history(self, session_id):
        with self._lock:
            return deepcopy(self._state(session_id)["messages"])

    def append_turn(self, session_id, user_text, assistant_text):
        with self._lock:
            messages = self._state(session_id)["messages"]
            messages.extend(
                [
                    {"role": "user", "content": user_text},
                    {"role": "assistant", "content": assistant_text},
                ]
            )
            del messages[:-20]

    def create_reminder(self, session_id, text, delay_seconds, now=None):
        due = (now or datetime.now().astimezone()) + timedelta(seconds=delay_seconds)
        item = {
            "id": secrets.token_urlsafe(12),
            "text": text,
            "due_at": due.isoformat(),
            "due_timestamp": due.timestamp(),
            "notified": False,
        }
        with self._lock:
            self._state(session_id)["reminders"][item["id"]] = item
        return {key: value for key, value in item.items() if key != "notified"}

    def reminders(self, session_id):
        with self._lock:
            items = self._state(session_id)["reminders"].values()
            return deepcopy(list(items))

    def claim_due_reminders(self, session_id, now=None):
        timestamp = (now or datetime.now().astimezone()).timestamp()
        with self._lock:
            due = []
            for item in self._state(session_id)["reminders"].values():
                if not item["notified"] and item["due_timestamp"] <= timestamp:
                    item["notified"] = True
                    due.append(
                        {key: value for key, value in item.items() if key != "notified"}
                    )
            return due

    def prepare_email(self, session_id, recipient, subject, body):
        draft = {
            "id": secrets.token_urlsafe(12),
            "to": recipient,
            "subject": subject,
            "body": body,
        }
        with self._lock:
            self._state(session_id)["emails"][draft["id"]] = draft
        return deepcopy(draft)

    def pending_emails(self, session_id):
        with self._lock:
            return deepcopy(list(self._state(session_id)["emails"].values()))

    def get_email(self, session_id, draft_id):
        with self._lock:
            draft = self._state(session_id)["emails"].get(draft_id)
            return deepcopy(draft) if draft else None

    def remove_email(self, session_id, draft_id):
        with self._lock:
            return self._state(session_id)["emails"].pop(draft_id, None) is not None

    def clear(self, session_id):
        with self._lock:
            self._sessions.pop(session_id, None)

    def clear_conversation(self, session_id):
        with self._lock:
            self._state(session_id)["messages"] = []


def load_custom_commands(path):
    """Load a small JSON allowlist; config can select only documented actions."""
    with open(path, encoding="utf-8") as config_file:
        data = json.load(config_file)
    if not isinstance(data, dict) or set(data) != {"commands"}:
        raise ValueError("Custom command config must contain only a commands list.")
    commands = data["commands"]
    if not isinstance(commands, list) or len(commands) > 50:
        raise ValueError("Custom commands must be a list of at most 50 entries.")

    loaded = {}
    for command in commands:
        if not isinstance(command, dict):
            raise ValueError("Each custom command must be a JSON object.")
        allowed_keys = {"id", "description", "action", "response"}
        if set(command) - allowed_keys:
            raise ValueError("Custom command contains an unsupported setting.")
        command_id = command.get("id")
        description = command.get("description")
        action = command.get("action")
        if not isinstance(command_id, str) or not re.fullmatch(r"[a-z][a-z0-9_]{1,39}", command_id):
            raise ValueError("Custom command IDs must be safe lowercase identifiers.")
        if command_id in loaded:
            raise ValueError("Custom command IDs must be unique.")
        if not isinstance(description, str) or not description.strip() or len(description) > 200:
            raise ValueError("Custom commands need a short description.")
        if action not in ALLOWED_CUSTOM_ACTIONS:
            raise ValueError(f"Unsupported custom action: {action!r}.")
        if action == "respond":
            response = command.get("response")
            if not isinstance(response, str) or not response.strip() or len(response) > 500:
                raise ValueError("Respond actions need a response of 1 to 500 characters.")
        elif "response" in command:
            raise ValueError("Only respond actions can define a response.")
        loaded[command_id] = deepcopy(command)
    return loaded


def _function_tool(name, description, properties, required):
    return {
        "type": "function",
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
        "strict": True,
    }


def build_tools(custom_commands):
    tools = [
        _function_tool("tell_time", "Get the current local time.", {}, []),
        _function_tool("tell_date", "Get today's local date.", {}, []),
        _function_tool(
            "prepare_web_search",
            "Prepare a safely encoded web search link for the user.",
            {"query": {"type": "string"}},
            ["query"],
        ),
        _function_tool(
            "search_latest_news",
            "Search recent news articles and return dated headlines with source links.",
            {"query": {"type": "string"}},
            ["query"],
        ),
        _function_tool(
            "get_weather",
            "Get live current weather for a city.",
            {"city": {"type": "string"}},
            ["city"],
        ),
        _function_tool(
            "set_reminder",
            "Schedule a browser notification for a reminder.",
            {
                "text": {"type": "string"},
                "delay_seconds": {"type": "integer"},
            },
            ["text", "delay_seconds"],
        ),
        _function_tool(
            "prepare_email",
            "Prepare a test-only email draft for user review. This does not send it.",
            {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            ["to", "subject", "body"],
        ),
    ]
    if custom_commands:
        tools.append(
            _function_tool(
                "run_custom_command",
                "Run one configured safe custom command by ID.",
                {
                    "command_id": {
                        "type": "string",
                        "enum": sorted(custom_commands),
                    },
                    "query": {"type": "string"},
                },
                ["command_id", "query"],
            )
        )
    tools.append({"type": "web_search"})
    return tools


def _news_query_from_prompt(text):
    cleaned = text.strip()
    match = re.search(
        r"\b(?:latest|recent|current|breaking)?\s*(?:news|headlines?|updates)\b"
        r"(?:\s+(?:about|on|for|in|regarding)\s+(.+))?$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if match and match.group(1):
        topic = match.group(1).strip(" ?.!\t")
        topic = re.sub(r"^(?:the|a|an)\s+", "", topic, flags=re.IGNORECASE)
        if topic:
            return topic
    return cleaned


def _is_news_request(text):
    return bool(re.search(r"\b(?:news|headlines?|breaking news|current events)\b", text, re.IGNORECASE))


def search_latest_news(query, opener=None):
    """Fetch recent article metadata from the public GDELT DOC API; no key needed."""
    if not isinstance(query, str) or not query.strip() or len(query.strip()) > 200:
        return {"error": "News search text must be 1–200 characters."}
    params = urlencode({
        "query": query.strip(),
        "mode": "artlist",
        "format": "json",
        "maxrecords": "5",
        "timespan": "7d",
        "sort": "datedesc",
    })
    url = f"https://api.gdeltproject.org/api/v2/doc/doc?{params}"
    try:
        response_opener = opener or urlopen
        with response_opener(
            Request(url, headers={"User-Agent": "VoiceAssistant/1.0", "Accept": "application/json"}),
            timeout=12,
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        raw_articles = payload.get("articles", []) if isinstance(payload, dict) else []
        articles = []
        for item in raw_articles[:5]:
            if not isinstance(item, dict):
                continue
            title = item.get("title")
            link = item.get("url")
            if not isinstance(title, str) or not isinstance(link, str):
                continue
            parsed = urlparse(link)
            if parsed.scheme != "https" or not parsed.netloc:
                continue
            seen = str(item.get("seendate") or "")[:30]
            date = seen[:4] + "-" + seen[4:6] + "-" + seen[6:8] if len(seen) >= 8 and seen[:8].isdigit() else seen
            articles.append({
                "title": title[:300],
                "url": link,
                "source": str(item.get("domain") or parsed.netloc)[:200],
                "date": date,
            })
        return {"query": query.strip(), "articles": articles}
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        return {"error": "The live news service could not be reached. Try again shortly."}


def get_current_weather(city, api_key=None, opener=None):
    if (
        not isinstance(city, str)
        or not city.strip()
        or not WEATHER_CITY_PATTERN.fullmatch(city.strip())
    ):
        return {"error": "Enter a valid city name for weather."}
    api_key = api_key if api_key is not None else os.getenv("WEATHER_API_KEY")
    if not api_key:
        return {"error": "Weather is unavailable until WEATHER_API_KEY is configured."}
    query = urlencode({"key": api_key, "q": city.strip(), "aqi": "no"})
    url = f"https://api.weatherapi.com/v1/current.json?{query}"
    try:
        response_opener = opener or urlopen
        with response_opener(Request(url, headers={"User-Agent": "VoiceAssistant/1.0"}), timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
        current = payload["current"]
        location = payload["location"]
        return {
            "city": location["name"],
            "region": location.get("region", ""),
            "country": location["country"],
            "temperature_c": current["temp_c"],
            "condition": current["condition"]["text"],
            "humidity": current["humidity"],
            "wind_kph": current["wind_kph"],
            "updated": current["last_updated"],
        }
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        return {"error": "The weather service could not return current conditions."}


def _validate_email(recipient, subject, body):
    if not isinstance(recipient, str) or not EMAIL_PATTERN.fullmatch(recipient.strip()):
        raise ValueError("Email drafts can only target a test address ending in .test.")
    if not isinstance(subject, str) or not subject.strip() or len(subject) > 160 or "\n" in subject or "\r" in subject:
        raise ValueError("Email subject must be 1–160 characters with no line breaks.")
    if not isinstance(body, str) or not body.strip() or len(body) > 6000:
        raise ValueError("Email body must be 1–6000 characters.")
    return recipient.strip(), subject.strip(), body.strip()


def send_test_email(draft, environ=None, smtp_factory=None):
    env = os.environ if environ is None else environ
    if env.get("EMAIL_TEST_MODE", "").casefold() != "true":
        return {"error": "Email sending is disabled. Set EMAIL_TEST_MODE=true for a local test inbox."}
    host = env.get("SMTP_HOST", "127.0.0.1").strip().casefold()
    if host not in {"127.0.0.1", "localhost", "::1"}:
        return {"error": "For safety, SMTP_HOST must point to a local dummy SMTP server."}
    try:
        recipient, subject, body = _validate_email(
            draft.get("to"), draft.get("subject"), draft.get("body")
        )
        sender = env.get("SMTP_FROM", "voice-assistant@example.test").strip()
        if not EMAIL_PATTERN.fullmatch(sender):
            return {"error": "SMTP_FROM must be a test address ending in .test."}
        port = int(env.get("SMTP_PORT", "1025"))
        if not 1 <= port <= 65535:
            raise ValueError("SMTP_PORT is invalid.")
    except (AttributeError, TypeError, ValueError) as error:
        return {"error": str(error)}

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    smtp = smtp_factory or smtplib.SMTP
    try:
        with smtp(host, port, timeout=8) as connection:
            if env.get("SMTP_STARTTLS", "false").casefold() == "true":
                connection.starttls()
            username = env.get("SMTP_USERNAME", "")
            password = env.get("SMTP_PASSWORD", "")
            if username or password:
                if not username or not password:
                    return {"error": "Set both SMTP_USERNAME and SMTP_PASSWORD, or leave both blank."}
                connection.login(username, password)
            connection.send_message(message)
    except (OSError, smtplib.SMTPException):
        return {"error": "The local test mail server could not accept the message."}
    return {"sent": True, "message": "Email sent to the configured test inbox."}


def _strict_args(arguments, required):
    if not isinstance(arguments, dict) or set(arguments) != set(required):
        raise ValueError("The requested action had invalid arguments.")


def execute_tool(name, arguments, *, session_id, store, custom_commands, environ=None, weather_fn=None, now=None):
    """Validate and execute only the application-owned function allowlist."""
    env = os.environ if environ is None else environ
    try:
        if name in {"tell_time", "tell_date"}:
            _strict_args(arguments, [])
            current = now or datetime.now().astimezone()
            if name == "tell_time":
                return {"message": f"The current time is {current:%I:%M %p}."}, None
            return {"message": f"Today is {current:%A, %B %d, %Y}."}, None

        if name == "prepare_web_search":
            _strict_args(arguments, ["query"])
            query = arguments["query"]
            if not isinstance(query, str) or not query.strip() or len(query) > 300:
                raise ValueError("Search text must be 1–300 characters.")
            from urllib.parse import quote_plus

            return {
                "message": "Search link prepared for user review.",
                "query": query.strip(),
                "url": f"https://www.google.com/search?q={quote_plus(query.strip())}",
            }, {"type": "search", "query": query.strip(), "url": f"https://www.google.com/search?q={quote_plus(query.strip())}"}

        if name == "search_latest_news":
            _strict_args(arguments, ["query"])
            result = search_latest_news(arguments["query"])
            if "error" in result:
                return result, None
            return result, {"type": "news", **result}

        if name == "set_reminder":
            _strict_args(arguments, ["text", "delay_seconds"])
            text = arguments["text"]
            delay = arguments["delay_seconds"]
            if not isinstance(text, str) or not text.strip() or len(text) > 200:
                raise ValueError("Reminder text must be 1–200 characters.")
            if isinstance(delay, bool) or not isinstance(delay, int) or not 1 <= delay <= 86400:
                raise ValueError("Reminder delay must be between 1 and 86400 seconds.")
            reminder = store.create_reminder(session_id, text.strip(), delay, now=now)
            return {"message": "Reminder scheduled.", "reminder": reminder}, {"type": "reminder", **reminder}

        if name == "get_weather":
            _strict_args(arguments, ["city"])
            city = arguments["city"]
            if (
                not isinstance(city, str)
                or not city.strip()
                or not WEATHER_CITY_PATTERN.fullmatch(city.strip())
            ):
                raise ValueError("Enter a valid city name for weather.")
            result = (weather_fn or get_current_weather)(city, api_key=env.get("WEATHER_API_KEY"))
            if not isinstance(result, dict):
                return {"error": "Weather service returned an invalid response."}, None
            return result, {"type": "weather", **result}

        if name == "prepare_email":
            _strict_args(arguments, ["to", "subject", "body"])
            recipient, subject, body = _validate_email(
                arguments["to"], arguments["subject"], arguments["body"]
            )
            draft = store.prepare_email(session_id, recipient, subject, body)
            return {"message": "Email draft prepared and waiting for user confirmation.", "draft": draft}, {"type": "email_draft", **draft}

        if name == "run_custom_command":
            _strict_args(arguments, ["command_id", "query"])
            command_id = arguments["command_id"]
            query = arguments["query"]
            config = custom_commands.get(command_id)
            if not config:
                raise ValueError("That custom command is not configured.")
            action = config["action"]
            if action == "respond":
                if query:
                    raise ValueError("This custom command does not take a query.")
                result = {"message": config["response"]}
                return result, {"type": "custom", "command_id": command_id, **result}
            if action == "tell_time":
                if query:
                    raise ValueError("This custom command does not take a query.")
                result, _ = execute_tool("tell_time", {}, session_id=session_id, store=store, custom_commands=custom_commands, now=now)
                return result, {"type": "custom", "command_id": command_id, **result}
            if action == "tell_date":
                if query:
                    raise ValueError("This custom command does not take a query.")
                result, _ = execute_tool("tell_date", {}, session_id=session_id, store=store, custom_commands=custom_commands, now=now)
                return result, {"type": "custom", "command_id": command_id, **result}
            if action == "web_search":
                if not isinstance(query, str) or not query.strip() or len(query) > 300:
                    raise ValueError("Search text must be 1–300 characters.")
                result, action_result = execute_tool("prepare_web_search", {"query": query}, session_id=session_id, store=store, custom_commands=custom_commands, now=now)
                return result, {"type": "custom", "command_id": command_id, **action_result}

        raise ValueError("That action is not available.")
    except (ValueError, TypeError) as error:
        return {"error": str(error)}, None


class AssistantEngine:
    """AI client with strict server-side tools and bounded tool calls."""

    def __init__(self, store, custom_commands, environ=None, client_factory=None, weather_fn=None):
        self.store = store
        self.custom_commands = custom_commands
        self.environ = os.environ if environ is None else environ
        self.client_factory = client_factory
        self.weather_fn = weather_fn
        self.tools = build_tools(custom_commands)

    def _provider(self):
        return self.environ.get("AI_PROVIDER", "openai").strip().casefold() or "openai"

    def _model(self):
        if self._provider() == "ollama":
            return self.environ.get("OLLAMA_MODEL", "llama3.2:3b").strip()
        return self.environ.get("OPENAI_MODEL", "").strip()

    def _client(self, max_retries=1):
        from openai import OpenAI

        if self._provider() == "ollama":
            base_url = self.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/")
            return OpenAI(
                base_url=f"{base_url}/v1",
                api_key="ollama-local",
                timeout=120,
                max_retries=0,
            )

        api_key = self.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise AssistantConfigurationError(
                "OpenAI is selected but OPENAI_API_KEY is missing from the local .env file."
            )
        if self.client_factory:
            return self.client_factory(api_key)
        return OpenAI(api_key=api_key, timeout=25, max_retries=max_retries)

    def _request(self, client, **parameters):
        try:
            return client.responses.create(**parameters)
        except Exception as error:
            raise OpenAIRequestError(diagnose_openai_error(error)) from None

    def _ollama_tools(self):
        tools = []
        for tool in self.tools:
            if tool.get("type") != "function":
                continue
            tools.append({
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["parameters"],
                },
            })
        return tools

    def _respond_ollama(self, session_id, text, client, model):
        messages = [
            {"role": "system", "content": ASSISTANT_INSTRUCTIONS},
            *self.store.history(session_id),
            {"role": "user", "content": text},
        ]
        actions = []
        tools = self._ollama_tools()
        for _ in range(4):
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                    max_tokens=700,
                )
            except Exception as error:
                raise OpenAIRequestError(diagnose_ollama_error(error)) from None
            choice = response.choices[0]
            message = choice.message
            calls = list(getattr(message, "tool_calls", None) or [])
            if not calls:
                answer = (getattr(message, "content", None) or "").strip()
                if not answer:
                    raise RuntimeError("The local model returned no assistant response.")
                self.store.append_turn(session_id, text, answer)
                return {"response": answer, "actions": actions}

            messages.append(message.model_dump(exclude_none=True))
            for call in calls[:5]:
                try:
                    arguments = json.loads(call.function.arguments or "{}")
                except (json.JSONDecodeError, TypeError):
                    tool_result, action = {"error": "The action arguments were not valid JSON."}, None
                else:
                    tool_result, action = execute_tool(
                        call.function.name,
                        arguments,
                        session_id=session_id,
                        store=self.store,
                        custom_commands=self.custom_commands,
                        environ=self.environ,
                        weather_fn=self.weather_fn,
                    )
                if action:
                    actions.append(action)
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(tool_result),
                })
            for call in calls[5:]:
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps({"error": "The per-turn action limit was reached."}),
                })
        answer = "I completed the allowed actions, but the local model did not finish a reply. Try a shorter request."
        self.store.append_turn(session_id, text, answer)
        return {"response": answer, "actions": actions}

    def health_check(self):
        """Make one short request to the configured local or hosted provider."""
        provider = self._provider()
        model = self._model()
        if not model:
            variable = "OLLAMA_MODEL" if provider == "ollama" else "OPENAI_MODEL"
            return {
                "key_configured": provider == "ollama",
                "api_request_succeeded": False,
                "message": f"{variable} is empty. Set a model name in .env.",
            }
        if provider != "ollama" and not self.environ.get("OPENAI_API_KEY", "").strip():
            return {
                "key_configured": False,
                "api_request_succeeded": False,
                "message": "OpenAI is selected but OPENAI_API_KEY is missing from .env.",
            }
        try:
            client = self._client(max_retries=0)
            if provider == "ollama":
                client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": "Reply with OK."}],
                    max_tokens=8,
                )
            else:
                self._request(
                    client,
                    model=model,
                    input="Reply with OK.",
                    max_output_tokens=8,
                )
        except Exception as error:
            diagnostics = error.diagnostics if isinstance(error, OpenAIRequestError) else (
                diagnose_ollama_error(error) if provider == "ollama" else diagnose_openai_error(error)
            )
            return {
                "key_configured": provider == "ollama" or bool(self.environ.get("OPENAI_API_KEY", "").strip()),
                "api_request_succeeded": False,
                **diagnostics,
            }
        return {
            "key_configured": provider == "ollama" or bool(self.environ.get("OPENAI_API_KEY", "").strip()),
            "api_request_succeeded": True,
            "provider": provider,
            "message": "Local Ollama model responded." if provider == "ollama" else "OpenAI request succeeded.",
        }

    def respond(self, session_id, text):
        if _is_news_request(text):
            topic = _news_query_from_prompt(text)
            result = search_latest_news(topic)
            articles = result.get("articles", [])
            if result.get("error"):
                answer = "I could not reach the live news service, so I cannot verify current headlines. Please try again when your internet connection is available."
                actions = []
            elif not articles:
                answer = f"I could not find recent matching headlines for {topic}. I do not have verified news to report."
                actions = []
            else:
                answer = f"Here are recent news matches for {topic}, indexed by GDELT within the last seven days:\n"
                for index, article in enumerate(articles, 1):
                    details = [article["source"]]
                    if article["date"]:
                        details.append("indexed " + article["date"])
                    answer += f"{index}. {article['title']} ({', '.join(details)}).\n"
                answer += "These are headline matches; I have not verified the full article text."
                actions = [{"type": "news", **result}]
            self.store.append_turn(session_id, text, answer)
            return {"response": answer, "actions": actions}
        if self._provider() == "ollama":
            model = self._model()
            if not model:
                raise AssistantConfigurationError("OLLAMA_MODEL is empty. Set a model name in .env.")
            return self._respond_ollama(session_id, text, self._client(), model)
        model = self._model()
        if not model:
            raise AssistantConfigurationError(
                "OPENAI_MODEL is empty. Set a model name in your .env file."
            )
        client = self._client()
        history = self.store.history(session_id)
        turn_input = history + [{"role": "user", "content": text}]
        actions = []

        for _ in range(4):
            response = self._request(
                client,
                model=model,
                instructions=ASSISTANT_INSTRUCTIONS,
                input=turn_input,
                tools=self.tools,
                tool_choice="auto",
                max_tool_calls=8,
            )
            calls = [item for item in response.output if getattr(item, "type", None) == "function_call"]
            if not calls:
                answer = (getattr(response, "output_text", "") or "").strip()
                if not answer:
                    raise RuntimeError("The model returned no assistant response.")
                actions.extend(_response_sources(response))
                self.store.append_turn(session_id, text, answer)
                return {"response": answer, "actions": actions}

            turn_input = turn_input + list(response.output)
            tool_outputs = []
            for call in calls[:5]:
                try:
                    arguments = json.loads(call.arguments)
                except (json.JSONDecodeError, TypeError):
                    tool_result, action = {"error": "The action arguments were not valid JSON."}, None
                else:
                    tool_result, action = execute_tool(
                        call.name,
                        arguments,
                        session_id=session_id,
                        store=self.store,
                        custom_commands=self.custom_commands,
                        environ=self.environ,
                        weather_fn=self.weather_fn,
                    )
                if action:
                    actions.append(action)
                tool_outputs.append(
                    {
                        "type": "function_call_output",
                        "call_id": call.call_id,
                        "output": json.dumps(tool_result),
                    }
                )
            for call in calls[5:]:
                tool_outputs.append(
                    {
                        "type": "function_call_output",
                        "call_id": call.call_id,
                        "output": json.dumps({"error": "The per-turn action limit was reached."}),
                    }
                )
            turn_input = turn_input + tool_outputs

        answer = "I completed the allowed actions for that request, but the model did not finish a reply. Check the action details above or try a shorter request."
        self.store.append_turn(session_id, text, answer)
        return {"response": answer, "actions": actions}
