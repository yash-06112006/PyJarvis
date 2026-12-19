"""AI chat: sends a question to the Groq API, together with the recent conversation."""
from groq import Groq

from jarvis import database as db
from jarvis import settings
from jarvis.config import GROQ_API_KEY, GROQ_MODEL

client = Groq(api_key=GROQ_API_KEY)


def _system_prompt():
    return (
        f"You are {settings.get('assistant_name')}, a helpful voice assistant. Your answers are "
        "read aloud, so keep them short (2 to 4 sentences) and use plain text only, with no "
        "markdown, lists or symbols. Give more detail only if the user asks for it."
    )


def chat_with_groq(prompt):
    try:
        messages = (
            [{"role": "system", "content": _system_prompt()}]
            + db.get_recent_chat(settings.get("history_limit"))
            + [{"role": "user", "content": prompt}]
        )
        chat_completion = client.chat.completions.create(messages=messages, model=GROQ_MODEL)
        answer = chat_completion.choices[0].message.content.strip()
        # Remember the exchange only after it worked
        db.add_chat_message("user", prompt)
        db.add_chat_message("assistant", answer)
        return answer
    except Exception as e:
        return f"❌ Error: {str(e)}"