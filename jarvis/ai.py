"""AI chat: sends a question to the Groq API, together with the recent conversation."""
import logging

from groq import Groq

from jarvis import database as db
from jarvis import settings
from jarvis.config import GROQ_API_KEY, GROQ_MODEL

log = logging.getLogger(__name__)

_client = None


def _get_client():
    """Create the Groq client on first use, so a missing key cannot stop the app from starting."""
    global _client
    if _client is None:
        _client = Groq(api_key=GROQ_API_KEY)
    return _client


def _system_prompt():
    return (
        f"You are {settings.get('assistant_name')}, a helpful voice assistant. Your answers are "
        "read aloud, so keep them short (2 to 4 sentences) and use plain text only, with no "
        "markdown, lists or symbols. Give more detail only if the user asks for it."
    )


def chat_with_groq(prompt):
    if not GROQ_API_KEY:
        log.error("GroqAPIKey is missing from the .env file")
        return "The Groq API key is missing. Add GroqAPIKey to your .env file."
    try:
        messages = (
            [{"role": "system", "content": _system_prompt()}]
            + db.get_recent_chat(settings.get("history_limit"))
            + [{"role": "user", "content": prompt}]
        )
        chat_completion = _get_client().chat.completions.create(messages=messages, model=GROQ_MODEL)
        answer = chat_completion.choices[0].message.content.strip()
        # Remember the exchange only after it worked
        db.add_chat_message("user", prompt)
        db.add_chat_message("assistant", answer)
        return answer
    except Exception:
        log.exception("AI request failed")
        return (
            "Sorry, I couldn't get an answer from the AI. Please check your internet "
            "connection and your Groq key. The details are in the log file."
        )