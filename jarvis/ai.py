"""AI chat: sends a question to the Groq API, together with the recent conversation."""
from groq import Groq

from jarvis import database as db
from jarvis.config import GROQ_API_KEY, GROQ_MODEL

client = Groq(api_key=GROQ_API_KEY)

HISTORY_LIMIT = 10  # how many earlier messages are sent along with each question
SYSTEM_PROMPT = (
    "You are Jarvis, a helpful voice assistant. Your answers are read aloud, so keep them "
    "short (2 to 4 sentences) and use plain text only, with no markdown, lists or symbols. "
    "Give more detail only if the user asks for it."
)


def chat_with_groq(prompt):
    try:
        messages = (
            [{"role": "system", "content": SYSTEM_PROMPT}]
            + db.get_recent_chat(HISTORY_LIMIT)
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