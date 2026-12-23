"""Web dashboard: a Flask website that uses the same skills and database as the desktop assistant."""
import logging
import secrets
from datetime import datetime

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for

from jarvis import database as db
from jarvis import settings
from jarvis.ai import chat_with_groq
from jarvis.api_skills import ApiError, fetch_headlines, fetch_weather
from jarvis.commands import run_command
from jarvis.config import BASE_DIR, env_vars
from jarvis.reminder_skills import describe
from jarvis.settings_skills import ACCENT_NAMES
from jarvis.speech import capture_replies

log = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 500
MAX_NOTE_LENGTH = 300
MAX_TASK_LENGTH = 200
MAX_NAME_LENGTH = 40
NUMBER_LIMITS = {"history_limit": (1, 50), "news_count": (1, 10)}


# ---------- Small helpers used by the pages ----------

def friendly_time(value):
    """'2026-12-21 14:03:11' -> '21 Dec, 2:03 PM'"""
    when = datetime.strptime(value, db.TIME_FORMAT)
    return f"{when.day} {when:%b}, {when.hour % 12 or 12}:{when:%M} {when:%p}"


def time_until(when, now):
    """Short text such as 'in 25 min' or 'Due now'."""
    seconds = int((when - now).total_seconds())
    if seconds <= 0:
        return "Due now"
    minutes = seconds // 60
    if minutes < 1:
        return "in under a minute"
    if minutes < 60:
        return f"in {minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"in {hours} h {minutes} min"
    days = hours // 24
    return f"in {days} day" if days == 1 else f"in {days} days"


def parse_when(text):
    for pattern in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text, pattern)
        except ValueError:
            pass
    return None


def greeting():
    hour = db.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def create_app():
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.secret_key = env_vars.get("FlaskSecretKey") or secrets.token_hex(16)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # ---------- Safety: every POST must carry the secret token of this browser session ----------

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.filters["friendly_time"] = friendly_time

    @app.before_request
    def check_csrf_token():
        if request.method != "POST":
            return None
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
        if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
            if request.path.startswith("/api/"):
                return jsonify(error="Your session expired. Please reload the page."), 400
            abort(400, "Your session expired. Please go back, reload the page and try again.")
        return None

    @app.context_processor
    def inject_assistant_name():
        return {"assistant_name": settings.get("assistant_name")}

    @app.errorhandler(400)
    def bad_request(error):
        return render_template("error.html", title="Something went wrong", message=error.description), 400

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error.html", title="Page not found", message="That page does not exist."), 404

    # ---------- Pages ----------

    @app.get("/")
    def home_page():
        now = db.now()
        reminders = db.get_pending_reminders()
        next_reminder = None
        if reminders:
            first = reminders[0]
            when = datetime.strptime(first["remind_at"], db.TIME_FORMAT)
            next_reminder = {"message": first["message"], "when": describe(when)}
        return render_template(
            "home.html",
            greeting=greeting(),
            today=f"{now:%A}, {now.day} {now:%B %Y}",
            note_count=len(db.get_notes()),
            task_count=len(db.get_todos()),
            reminder_count=len(reminders),
            next_reminder=next_reminder,
        )

    @app.get("/chat")
    def chat_page():
        return render_template("chat.html")

    @app.route("/notes", methods=["GET", "POST"])
    def notes_page():
        if request.method == "POST":
            text = request.form.get("text", "").strip()
            if not text:
                flash("Please write something first.", "danger")
            elif len(text) > MAX_NOTE_LENGTH:
                flash(f"Please keep notes under {MAX_NOTE_LENGTH} characters.", "danger")
            else:
                db.add_note(text)
                flash("Note saved.", "success")
            return redirect(url_for("notes_page"))
        return render_template("notes.html", notes=reversed(db.get_notes()))

    @app.post("/notes/<int:note_id>/delete")
    def delete_note(note_id):
        flash("Note deleted." if db.delete_note(note_id) else "That note was already gone.", "success")
        return redirect(url_for("notes_page"))

    @app.route("/todos", methods=["GET", "POST"])
    def todos_page():
        if request.method == "POST":
            task = request.form.get("task", "").strip()
            if not task:
                flash("Please write the task first.", "danger")
            elif len(task) > MAX_TASK_LENGTH:
                flash(f"Please keep tasks under {MAX_TASK_LENGTH} characters.", "danger")
            else:
                db.add_todo(task)
                flash("Task added.", "success")
            return redirect(url_for("todos_page"))
        everything = db.get_todos(include_done=True)
        return render_template(
            "todos.html",
            pending=[t for t in everything if not t["done"]],
            finished=[t for t in everything if t["done"]],
        )

    @app.post("/todos/<int:todo_id>/done")
    def finish_todo(todo_id):
        finished = db.complete_todo(todo_id)
        flash("Task marked as done." if finished else "I couldn't find that task.", "success" if finished else "danger")
        return redirect(url_for("todos_page"))

    @app.post("/todos/<int:todo_id>/delete")
    def delete_todo(todo_id):
        flash("Task deleted." if db.delete_todo(todo_id) else "That task was already gone.", "success")
        return redirect(url_for("todos_page"))

    @app.route("/reminders", methods=["GET", "POST"])
    def reminders_page():
        if request.method == "POST":
            message = request.form.get("message", "").strip()
            when = parse_when(request.form.get("remind_at", ""))
            if not message:
                flash("Please say what to remind you about.", "danger")
            elif len(message) > MAX_TASK_LENGTH:
                flash(f"Please keep reminders under {MAX_TASK_LENGTH} characters.", "danger")
            elif when is None:
                flash("Please choose a valid date and time.", "danger")
            elif when <= db.now():
                flash("That time has already passed. Please choose a later time.", "danger")
            else:
                db.add_reminder(message, when)
                flash("Reminder added.", "success")
            return redirect(url_for("reminders_page"))

        now = db.now()
        items = []
        for reminder in db.get_pending_reminders():
            when = datetime.strptime(reminder["remind_at"], db.TIME_FORMAT)
            items.append({
                "id": reminder["id"],
                "message": reminder["message"],
                "when": describe(when),
                "status": time_until(when, now),
                "overdue": when <= now,
            })
        return render_template("reminders.html", reminders=items, earliest=f"{now:%Y-%m-%dT%H:%M}")

    @app.post("/reminders/<int:reminder_id>/delete")
    def delete_reminder(reminder_id):
        deleted = db.delete_reminder(reminder_id)
        flash("Reminder deleted." if deleted else "That reminder was already gone.", "success")
        return redirect(url_for("reminders_page"))

    @app.route("/settings", methods=["GET", "POST"])
    def settings_page():
        if request.method == "POST":
            problems = []
            for key, label in (("assistant_name", "Assistant name"), ("wake_word", "Wake word"),
                               ("default_city", "Default city")):
                value = request.form.get(key, "").strip()
                if len(value) > MAX_NAME_LENGTH or not settings.set_value(key, value):
                    problems.append(f"{label} must be 1 to {MAX_NAME_LENGTH} characters.")
            if not settings.set_value("voice_accent", request.form.get("voice_accent", "")):
                problems.append("Please choose one of the listed accents.")
            for key in ("speak_slowly", "speak_replies"):
                settings.set_value(key, request.form.get(key) == "on")
            for key, (low, high) in NUMBER_LIMITS.items():
                try:
                    number = int(request.form.get(key, ""))
                except ValueError:
                    number = 0
                if not low <= number <= high or not settings.set_value(key, number):
                    problems.append(f"{key.replace('_', ' ').capitalize()} must be a number from {low} to {high}.")
            if problems:
                for problem in problems:
                    flash(problem, "danger")
            else:
                flash("Settings saved.", "success")
            return redirect(url_for("settings_page"))
        return render_template("settings.html", s=settings.all_settings(), accents=ACCENT_NAMES)

    @app.post("/settings/clear-memory")
    def clear_memory():
        removed = db.clear_chat_history()
        flash("Chat memory cleared." if removed else "There was no chat memory to clear.", "success")
        return redirect(url_for("settings_page"))

    # ---------- JSON endpoints used by the page scripts ----------

    @app.post("/api/chat")
    def api_chat():
        data = request.get_json(silent=True)
        message = data.get("message") if isinstance(data, dict) else None
        message = message.strip() if isinstance(message, str) else ""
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

    @app.get("/api/weather")
    def api_weather():
        city = request.args.get("city", "").strip()[:MAX_NAME_LENGTH] or settings.get("default_city")
        try:
            info = fetch_weather(city)
        except ApiError as error:
            return jsonify(error=str(error)), 502
        if info is None:
            return jsonify(error=f"I couldn't find a place called {city}."), 404
        return jsonify(info)

    @app.get("/api/news")
    def api_news():
        try:
            return jsonify(headlines=fetch_headlines(settings.get("news_count")))
        except ApiError as error:
            return jsonify(error=str(error)), 502

    @app.get("/api/reminders/due")
    def api_due_reminders():
        due = db.get_due_reminders()
        return jsonify(reminders=[{"id": r["id"], "message": r["message"]} for r in due])

    @app.post("/api/reminders/<int:reminder_id>/done")
    def api_reminder_done(reminder_id):
        return jsonify(ok=db.mark_reminder_done(reminder_id))

    return app