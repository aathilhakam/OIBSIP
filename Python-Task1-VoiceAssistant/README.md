# Voice Assistant — Advanced tier

An Oasis Infobyte Task 1 voice assistant with a command-line version and a
responsive Flask web app. The web app uses a local Ollama model by default for natural-language questions
and tool selection. The server validates and runs only its documented safe actions.

## Install and configure

Use Python 3.10 or later. From this directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` on your computer. Put secrets only in that ignored file or in your
shell environment; never put them in source code, browser JavaScript, screenshots,
or Git.

The `.env.example` lists every supported setting. `OPENAI_API_KEY` is needed
only when `AI_PROVIDER=openai`; `WEATHER_API_KEY` is needed only for live
weather. `FLASK_SECRET_KEY` should be a private random value. The app reads
these settings on startup and does not return key values to the browser. If an
OpenAI key is missing, the app reports which setting to configure. If the
provider rejects a key, the connection check reports an invalid-key error;
replace the key in `.env` and restart the app.

AI answers use Ollama locally by default. Install Ollama, start it, then download
the configured model (default: `llama3.2:3b`):

```sh
ollama pull llama3.2:3b
```

Set `AI_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://127.0.0.1:11434`, and
`OLLAMA_MODEL=llama3.2:3b` in `.env`. No API key is needed. For hosted OpenAI
instead, set `AI_PROVIDER=openai`, then configure `OPENAI_API_KEY` and
`OPENAI_MODEL`; hosted API requests may cost money.
- `FLASK_SECRET_KEY`: use a random private value for the signed browser session cookie. For example, generate one with `python -c "import secrets; print(secrets.token_hex(32))"`.

For current weather, create a WeatherAPI.com key using its
[getting started guide](https://www.weatherapi.com/docs/getting-started/) and
set `WEATHER_API_KEY`. Weather requests are made by the server and the key is
never sent to the browser.

Email is disabled by default. To try the confirmation flow safely, run a local
dummy SMTP inbox such as Mailpit, then set `EMAIL_TEST_MODE=true`,
`SMTP_HOST=127.0.0.1`, `SMTP_PORT=1025`, and optionally `SMTP_USERNAME` and
`SMTP_PASSWORD` if your local test server requires them. `SMTP_FROM` and the
recipient must end in `.test`. The app rejects non-local SMTP hosts and real
email domains. The browser shows the recipient, subject, and body and requires
an explicit **Confirm and send test email** click. No email is sent while the
assistant prepares a draft.

## Run

Web app:

```sh
python web_app.py
```

The app listens on `127.0.0.1:5001`. Open <http://127.0.0.1:5001>. Type a
request or use the microphone. Example
requests include “What’s the weather in Colombo?”, “Remind me in 20 seconds to
check the oven”, “Search the web for Python dataclasses”, “Draft an email to
student@example.test with subject Project update and tell them I finished the
assistant”, and open-ended questions. Email drafts must be reviewed and
confirmed. Use **Clear history** to remove the current session's visible
conversation and AI context after confirming the action.
Use **Check AI connection** to check the configured Ollama or OpenAI model.
For current news, the app queries the public GDELT DOC API for recent article
headlines and links; no API key is required. It shows the source and date when
available. The app does not fetch full article text, so the model summarizes
headline metadata only. If the news service is unreachable, try again or use
the prepared browser search link.

The existing command-line assistant remains available:

```sh
python voice_assistant.py
```

It continues to support local greeting, date/time, web search, and stop
commands. The advanced model and browser action review flow are provided by the
web app.

## Safe custom commands

Edit `custom_commands.json`. Only these `action` values are accepted:

- `respond`: return the configured `response` text.
- `web_search`: prepare a Google search using a query supplied by the user/model; the query is URL encoded.
- `tell_time` and `tell_date`: return the current local time or date.

Each command needs a unique lowercase `id` and a short `description`. Unknown
actions and extra config fields fail validation. The JSON file cannot run
Python, shell commands, templates, or arbitrary URLs.

## Speech, privacy, and API use

Browser microphone input uses the browser's Web Speech recognition when
available. Support varies by browser and platform, and microphone access
usually requires HTTPS (localhost is allowed for development). Some browsers
send recognition audio to their speech provider. The browser sends only the
resulting transcript to this Flask app. Browser speech synthesis speaks replies
when supported; text entry and on-screen responses remain available otherwise.

The server keeps the latest ten completed user/assistant exchanges, reminders,
and pending email drafts in process memory, separated by the signed browser
session cookie. The page loads that session's conversation history from the
server; typed messages and recognized microphone transcripts are both shown as
user messages, followed by the assistant reply in chronological order. History
is not stored in browser storage, a database, or a persistent file, and
restarting the server clears it. **Clear history** asks for confirmation, then
removes the visible history and matching server-side AI context for that browser
session while leaving reminders and email drafts intact. No browser API key is
used. The optional OpenAI and weather keys stay on the server. Model requests include the current
conversation so the assistant can respond with context. Ollama runs locally and does not require API billing. Optional hosted OpenAI
API billing is separate from ChatGPT subscriptions. Review your provider data
controls before using private information. Weather requests go to WeatherAPI.com. Email tests
must use a local dummy SMTP server only. Reminder alerts require the web app
tab to remain open; they are not push notifications and do not run after the
server or browser closes.

The connection check distinguishes a missing/invalid key, model access errors,
billing or quota limits, network timeouts, and other API failures. Server logs
record only the exception type, HTTP status, and request ID; they do not record
the key or authorization header.

## Tests

Run all local tests:

```sh
python -m unittest discover -s tests -v
```

Tests use mocked AI, weather, and SMTP responses and do not call live services
or send email.

## Demo walkthrough

1. Start the web app and show a greeting plus an open-ended question.
2. Ask for the date/time, then ask for live weather after configuring the weather key.
3. Request a web search and open the generated link.
4. Set a short reminder, leave the tab open, and show the visible and audible alert.
5. Ask for a test email to an `example.test` address. Show its review card; send only to a local dummy inbox after clicking the explicit confirmation button.
6. Use a configured custom command, clear the conversation, and show that the CLI still starts with `python voice_assistant.py`.
