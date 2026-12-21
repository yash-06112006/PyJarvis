"""Web dashboard: a Flask website that uses the same skills and database as the desktop assistant."""
import logging
import secrets

from flask import Flask, jsonify, render_template, request

from jarvis import settings
from jarvis.ai import chat_with_groq
from jarvis.commands import run_command
from jarvis.config import BASE_DIR, env_vars
from jarvis.speech import capture_replies

log = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 500


def create_app():
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.secret_key = env_vars.get("FlaskSecretKey") or secrets.token_hex(16)

    @app.context_processor
    def inject_assistant_name():
        return {"assistant_name": settings.get("assistant_name")}

    @app.get("/")
    @app.get("/chat")
    def chat_page():
        return render_template("chat.html")

    @app.post("/api/chat")
    def api_chat():
        data = request.get_json(silent=True) or {}
        message = str(data.get("message", "")).strip()
        if not message:
            return jsonify(error="Please type a message."), 400
        if len(message) > MAX_MESSAGE_LENGTH:
            return jsonify(error=f"Please keep messages under {MAX_MESSAGE_LENGTH} characters."), 400

        with capture_replies() as replies:
            try:
                if not run_command(message):
                    replies.append(chat_with_groq(message))
            except Exception:
                log.exception("Error while handling a web message")
                replies.append("Sorry, something went wrong. The details are in the log file.")
        return jsonify(replies=replies)

    return app