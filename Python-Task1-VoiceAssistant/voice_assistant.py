"""Beginner voice assistant for the Oasis Infobyte Python Task 1."""

from datetime import datetime
import re
import webbrowser
from urllib.parse import quote_plus

import pyttsx3
import speech_recognition as sr


class VoiceAssistant:
    """Listen for a small set of spoken commands and respond aloud."""

    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.speaker = pyttsx3.init()
        self.speaker.setProperty("rate", 175)

    def speak(self, message):
        """Speak every assistant response and also print it for visibility."""
        print(f"Assistant: {message}")
        self.speaker.say(message)
        self.speaker.runAndWait()

    def listen(self):
        """Capture one phrase and convert it to text with Google's recognizer."""
        try:
            with sr.Microphone() as microphone:
                print("Listening... (speak a command)")
                self.recognizer.adjust_for_ambient_noise(microphone, duration=0.5)
                audio = self.recognizer.listen(
                    microphone,
                    timeout=6,
                    phrase_time_limit=10,
                )
        except sr.WaitTimeoutError:
            self.speak("I didn't hear anything. Please repeat your command.")
            return None
        except (AttributeError, OSError) as error:
            self.microphone_error = error
            return None

        try:
            command = self.recognizer.recognize_google(audio)
            print(f"You: {command}")
            return command
        except sr.UnknownValueError:
            self.speak("Sorry, I didn't understand that. Please repeat.")
        except sr.RequestError:
            self.speak(
                "I can't reach the speech recognition service right now. "
                "Please check your internet connection and repeat."
            )
        return None

    def handle_command(self, command):
        """Perform a supported action; return False when asked to stop."""
        if not command:
            self.speak("Please repeat your command.")
            return True

        cleaned = command.strip()
        normalized = cleaned.casefold()

        if normalized in {"exit", "quit", "stop", "goodbye"}:
            self.speak("Goodbye. Have a great day!")
            return False

        if normalized in {"hello", "hi", "hey"} or normalized.startswith("hello "):
            self.speak("Hello! How can I help you?")
            return True

        if "time" in normalized and "date" in normalized:
            now = datetime.now().astimezone()
            self.speak(f"It is {now:%I:%M %p} on {now:%A, %B %d, %Y}.")
            return True

        if "time" in normalized:
            now = datetime.now().astimezone()
            self.speak(f"The current time is {now:%I:%M %p}.")
            return True

        if "date" in normalized or "day is it" in normalized:
            today = datetime.now().astimezone()
            self.speak(f"Today is {today:%A, %B %d, %Y}.")
            return True

        match = re.match(
            r"^(?:please\s+)?(?:search(?:\s+the\s+web)?\s+for|search|look\s+up)\s+(.+)$",
            cleaned,
            flags=re.IGNORECASE,
        )
        if match:
            topic = match.group(1).strip()
            if not topic:
                self.speak("What topic would you like me to search for?")
                return True
            self.speak(f"Searching the web for {topic}.")
            opened = webbrowser.open(
                f"https://www.google.com/search?q={quote_plus(topic)}",
                new=2,
            )
            if not opened:
                self.speak("I couldn't open the browser. Please try the search again.")
            return True

        self.speak("I didn't recognize that command. Please repeat or try another one.")
        return True

    def run(self):
        """Run until the user speaks a stop command."""
        self.speak(
            "Voice assistant is ready. Say hello, ask for the time or date, "
            "or say search for followed by a topic. Say stop to exit."
        )
        keep_running = True
        while keep_running:
            command = self.listen()
            if hasattr(self, "microphone_error"):
                self.speak(
                    "I can't access the microphone. Check microphone permissions "
                    "and the PyAudio installation, then start me again."
                )
                print(f"Microphone details: {self.microphone_error}")
                break
            if command is None:
                continue
            keep_running = self.handle_command(command)


def main():
    assistant = VoiceAssistant()
    assistant.run()


if __name__ == "__main__":
    main()
