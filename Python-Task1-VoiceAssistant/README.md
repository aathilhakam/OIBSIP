# Voice Assistant

Beginner tier project for Oasis Infobyte SIP, Python Programming Task 1. This
Python voice assistant listens through the microphone, recognizes a small set
of spoken commands, and speaks each reply aloud.

## Features

- Responds to “hello” with a greeting.
- Tells the current time and date.
- Opens a web search for a spoken topic, such as “search for Python tutorials”.
- Asks the user to repeat a command when speech is unclear or unrecognized.
- Uses text-to-speech for assistant responses.
- Say “stop”, “exit”, “quit”, or “goodbye” to close the program.

## Install

Use Python 3.10 or later. From this folder, create and activate a virtual
environment, then install the packages:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On macOS, if PyAudio fails to install, install PortAudio first and retry:

```sh
brew install portaudio
python -m pip install -r requirements.txt
```

On first run, macOS may ask for microphone permission. Allow access for the
terminal app you use to start Python.

## Run

```sh
python voice_assistant.py
```

Speak one command at a time. Example commands:

- “Hello”
- “What time is it?”
- “What is today's date?”
- “Search for Python beginner projects”
- “Stop”

## Privacy and internet use

The assistant captures microphone audio only while listening for a command.
It sends the captured phrase to SpeechRecognition's Google web recognition
service to convert speech to text, so an internet connection is required and
audio is processed by that service. This app does not save audio or recognized
phrases to a file or database. A web search opens a Google search URL in the
default browser. Text-to-speech is provided by pyttsx3 on the computer.

## Demo recording

For the task demo, show the assistant greeting you, answering a time or date
request, opening a search, and handling a phrase it does not recognize. Start
the video with a 2-second title card showing your full name, Python Programming,
and “Task 1 — Voice Assistant”.
