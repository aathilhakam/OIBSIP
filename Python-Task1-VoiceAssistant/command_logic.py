"""Shared command interpretation for the CLI and browser interfaces."""

from dataclasses import dataclass
from datetime import datetime
import re
from urllib.parse import quote_plus


@dataclass(frozen=True)
class CommandResult:
    message: str
    search_url: str | None = None
    keep_running: bool = True


def process_command(command, now=None):
    """Interpret one supported command without performing external actions."""
    if not command:
        return CommandResult("Please repeat your command.")

    cleaned = command.strip()
    normalized = cleaned.casefold()

    if normalized in {"exit", "quit", "stop", "goodbye"}:
        return CommandResult("Goodbye. Have a great day!", keep_running=False)

    if normalized in {"hello", "hi", "hey"} or normalized.startswith("hello "):
        return CommandResult("Hello! How can I help you?")

    current = now or datetime.now().astimezone()
    if "time" in normalized and "date" in normalized:
        return CommandResult(
            f"It is {current:%I:%M %p} on {current:%A, %B %d, %Y}."
        )

    if "time" in normalized:
        return CommandResult(f"The current time is {current:%I:%M %p}.")

    if "date" in normalized or "day is it" in normalized:
        return CommandResult(f"Today is {current:%A, %B %d, %Y}.")

    match = re.match(
        r"^(?:please\s+)?(?:search(?:\s+the\s+web)?\s+for|search|look\s+up)\s+(.+)$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if match:
        topic = match.group(1).strip()
        if not topic:
            return CommandResult("What topic would you like me to search for?")
        return CommandResult(
            f"I prepared a web search for {topic}.",
            search_url=f"https://www.google.com/search?q={quote_plus(topic)}",
        )

    return CommandResult(
        "I didn't recognize that command. Please repeat or try another one."
    )
