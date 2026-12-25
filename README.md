# PyJarvis

[![Tests](https://github.com/yash-06112006/PyJarvis/actions/workflows/tests.yml/badge.svg)](https://github.com/yash-06112006/PyJarvis/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Live demo:** https://pyjarvis.onrender.com (free hosting, so the first visit can take about a minute to wake up)

A Python personal assistant that you can talk to or type to. It keeps notes, to-dos and reminders,
checks the weather and the news, answers questions with an AI, and opens apps on your computer.
It comes as a **desktop app** (voice and chat window) and a **web dashboard**, both using the same
skills and the same database.

<!-- Remove the comment marks around the next line after adding docs/demo.gif -->
<!-- ![Demo](docs/demo.gif) -->

## Screenshots

| Home | Chat |
|---|---|
| ![Home page with counters, weather and headlines](docs/screenshots/home.png) | ![Chat page with voice and idea buttons](docs/screenshots/chat.png) |

| Reminders | Settings |
|---|---|
| ![Reminders page](docs/screenshots/reminders.png) | ![Settings page](docs/screenshots/settings.png) |

| Desktop chat window | Tests |
|---|---|
| ![Desktop chat window](docs/screenshots/desktop.png) | ![Test results](docs/screenshots/tests.png) |

## What it can do

| Area | Examples (say them or type them) |
|---|---|
| Notes | "add note buy milk", "show my notes", "delete note 2" |
| To-dos | "add todo finish report", "show my tasks", "complete task 1" |
| Reminders and timers | "remind me in 10 minutes to drink water", "remind me tomorrow at 8 am to go to the gym", "set a timer for 5 minutes" |
| Weather | "what is the weather", "weather in Mumbai" |
| News | "tell me the news" |
| Jokes | "tell me a joke" (offensive categories are filtered out) |
| Wikipedia | "wikipedia Albert Einstein" |
| AI chat | any other question; it remembers the recent conversation |
| Computer control (Windows desktop only) | "open Notepad", "open Chrome", "open WhatsApp", "open YouTube", "take a screenshot" |
| Settings | "set my city to Jaipur", "mute", "unmute", "show my settings" |

Other things worth knowing:

- **Voice mode** starts after a spoken passcode and listens for a wake word (default "Jarvis").
- **Long answers can be stopped** with the Stop speaking button, the Esc key, or by typing `stop`.
- **The web dashboard** has Home, Chat, Notes, To-dos, Reminders and Settings pages, a pop-up when a
  reminder is due, and microphone and read-aloud support in Chrome and Edge.
- **Friendly errors**: no internet, a slow service or a missing microphone gives a clear message,
  and everything is written to `logs/pyjarvis.log`.

## How it works

```mermaid
flowchart LR
    Mic["Microphone"] --> Voice["Voice loop"]
    Window["Chat window"] --> Engine
    Voice --> Engine
    Browser["Web dashboard"] --> Flask["Flask server"]
    Flask --> Engine
    Engine["Command engine"] --> Skills["Skills: notes, to-dos, reminders, weather, news, jokes, Wikipedia, settings"]
    Engine --> AI["AI chat with memory"]
    Skills --> DB[("SQLite database")]
    AI --> DB
    Checker["Reminder checker thread"] --> DB
    Checker --> Speech["Text to speech"]
    Engine --> Speech
```

- Every skill is one small function with a `@command("trigger phrase")` label. Adding a new skill
  does not need any other file to change.
- Text that matches no skill goes to the AI, together with the last few messages.
- The website runs the same command engine. Replies are collected as text instead of being spoken.
- Skills that control the computer are marked `local_only` and politely refuse on the website.

## Project layout

```
PyJarvis/
├── main.py                 desktop app: voice loop and chat window
├── app.py                  web dashboard
├── render.yaml             deployment recipe for Render
├── requirements-web.txt    libraries for the online demo
├── jarvis/
│   ├── commands.py         command engine and the skill decorator
│   ├── notes_skills.py     notes and to-dos
│   ├── reminder_skills.py  reminders and timers
│   ├── api_skills.py       weather, news, jokes, Wikipedia
│   ├── settings_skills.py  city, mute, show settings
│   ├── ai.py               AI chat with conversation memory
│   ├── speech.py           text to speech (stoppable) and speech to text
│   ├── database.py         SQLite: notes, to-dos, reminders, chat history
│   ├── demo.py             sample data and one private database per visitor
│   ├── ratelimit.py        limits for the online demo
│   ├── settings.py         settings.json with validation
│   ├── timeparse.py        understands "in 10 minutes" and "at 5 pm"
│   ├── reminders.py        background thread that announces due reminders
│   ├── assistant.py        voice loop, passcode, wake word
│   ├── gui.py              Tkinter chat window
│   ├── web.py              Flask routes, forms, JSON endpoints
│   └── log.py              rotating log file and crash reports
├── templates/ static/      web pages, styles and scripts
├── tests/                  automated tests
├── docs/                   screenshots and the manual test checklist
└── scripts/                helper scripts (demo data)
```
## Online demo

The web dashboard is hosted on Render's free plan: **https://pyjarvis.onrender.com**

It is built to be safe for strangers to use:

- Every visitor gets a **private database** with sample data. Nobody can see anyone else's notes or AI conversation, and the data is deleted after a few hours.
- **Settings are locked**, and computer-control commands (opening apps, screenshots) are switched off.
- **Limits** protect the free services behind it: 20 chat messages per 10 minutes for each visitor, limits per internet address, and a daily cap on AI answers for everybody.
- The site is served over **HTTPS** with secure cookies, and every form is protected by a security token.

The free plan puts the site to sleep after 15 minutes without visitors, so the first page can take about a minute to load. Voice mode and opening apps only work in the desktop app.

To deploy your own copy, create a free Render account, choose **New > Blueprint**, select your copy of this repository, and enter a Groq API key when asked. The `render.yaml` file describes everything else.

## Run it yourself

You need **Windows**, **Python 3.10 or 3.11** (the voice libraries do not support 3.13 yet), and a
free API key from [console.groq.com](https://console.groq.com).

```
git clone https://github.com/yash-06112006/PyJarvis.git
cd PyJarvis
py -3.11 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

If `pyaudio` fails to install, run `pip install pipwin` and then `pipwin install pyaudio`.

Open `.env` in a text editor and fill in your Groq key and a passcode. Then start either one:

```
python main.py        # desktop app: say the passcode, then "Jarvis, ..."
python app.py         # web dashboard at http://127.0.0.1:5000
```

The desktop app and the website share one database, so a note added by voice shows up on the Notes page.
The first run creates `settings.json`, where you can change the assistant name, the wake word,
the default city, the voice accent and more. Most settings can also be changed on the Settings page.

### Configuration

| Where | Setting | Meaning |
|---|---|---|
| `.env` | `GroqAPIKey` | your Groq key (required for AI answers) |
| `.env` | `GroqModel` | the AI model; change it if Groq retires one |
| `.env` | `JARVIS_PASSCODE` | the spoken passcode for voice mode |
| `.env` | `DefaultCity` | first value of the default weather city |
| `.env` | `FlaskSecretKey` | optional, protects the website's forms |
| `settings.json` | `assistant_name`, `wake_word`, `default_city`, `voice_accent`, `speak_slowly`, `speak_replies`, `history_limit`, `news_count` | created on first run |
| environment | `PYJARVIS_DB` | use another database file, for example `demo.db` |

## Tests

```
pip install -r requirements-dev.txt
python -m pytest
python -m pytest --cov=jarvis
```

- **559 automated tests** run in a few seconds and cover **99%** of the code in `jarvis/`
  (the chat window `gui.py` needs a real screen, so it is covered by the
  [manual checklist](docs/manual-test-checklist.md) instead).
- Tests never touch your real notes or settings: each test gets its own temporary database, a fake
  clock, and fake web services.
- GitHub Actions runs the whole suite on every push (see the badge at the top).

## Privacy

- Notes, tasks, reminders and chat history are stored **only on your computer** in `pyjarvis.db`.
- Your questions to the AI are sent to Groq. Weather, news, jokes and Wikipedia lookups are sent to
  their services, without any personal data.
- Voice recognition uses Google's speech service on the desktop and the browser's own speech service
  on the website, so audio leaves your computer when you speak.
- Your `.env` file holds secrets and is excluded from Git.
- The web dashboard is meant for your own computer (`127.0.0.1`). It has no user accounts, so do not
  expose it to the internet as it is.

## Limitations

- Opening apps, screenshots and the stoppable voice work on Windows only. The website runs anywhere.
- Voice needs an internet connection.
- The wake word and the speech recognition can mishear words (for example "WhatsApp"), so common
  misheard names are accepted as aliases.

## Credits

Weather data by [Open-Meteo.com](https://open-meteo.com/), jokes from [JokeAPI](https://jokeapi.dev/),
news headlines from Google News RSS, summaries from Wikipedia, AI answers from [Groq](https://groq.com/).
The website uses [Bootstrap](https://getbootstrap.com/) and Google Fonts.

## License

[MIT](LICENSE)
