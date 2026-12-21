"""Speech: Jarvis speaks (text to speech) and listens (speech to text).

Answers are read aloud in short pieces, so speech starts quickly and can be
stopped at any time with stop_speaking().
"""
import contextlib   
import ctypes
import logging
import os
import queue
import re
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import speech_recognition as sr
from gtts import gTTS
from playsound import playsound

from jarvis import settings

log = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"
ALIAS = "jarvis_audio"
MAX_CHUNK = 250  # characters read per piece

class MicrophoneError(Exception):
    """The microphone is missing or cannot be used."""

# Everything Jarvis says is also put here, so the chat window can show it.
messages = queue.Queue()

_audio_lock = threading.Lock()                # only one voice at a time
_executor = ThreadPoolExecutor(max_workers=1)  # makes the next piece while one is playing
_stop_counter = 0                             # every stop_speaking() call increases it


_capture = threading.local()  # used by the web dashboard to collect replies as text


@contextlib.contextmanager
def capture_replies():
    """While active (in this thread), speak() collects text instead of speaking aloud."""
    replies = []
    _capture.replies = replies
    try:
        yield replies
    finally:
        _capture.replies = None


def is_capturing():
    return getattr(_capture, "replies", None) is not None

def stop_speaking():
    """Stop the current speech and cancel everything waiting to be spoken."""
    global _stop_counter
    _stop_counter += 1


# ---------- Preparing the text ----------

def _clean_for_speech(text):
    text = re.sub(r"[*#`_~|]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _split_text(text, max_len=MAX_CHUNK):
    """Cut the text into pieces of whole sentences, each at most max_len characters."""
    chunks, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        if current and len(current) + 1 + len(sentence) > max_len:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
        while len(current) > max_len:  # one very long sentence: cut at a space
            cut = current.rfind(" ", 0, max_len)
            cut = cut if cut > 0 else max_len
            chunks.append(current[:cut])
            current = current[cut:].strip()
    if current:
        chunks.append(current)
    return chunks


# ---------- Making and playing audio ----------

def _make_audio(chunk):
    filename = os.path.join(tempfile.gettempdir(), f"pyjarvis_{uuid.uuid4()}.mp3")
    gTTS(
        text=chunk,
        lang="en",
        tld=settings.get("voice_accent"),
        slow=settings.get("speak_slowly"),
    ).save(filename)
    return filename


def _remove(path):
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _remove_result(future):
    try:
        _remove(future.result())
    except Exception:
        pass


def _mci(command):
    """Send a command to the built-in Windows media player. Returns (error, answer)."""
    buffer = ctypes.create_unicode_buffer(256)
    error = ctypes.windll.winmm.mciSendStringW(command, buffer, 255, 0)
    return error, buffer.value


def _play_file(path, ticket):
    """Play an mp3 file. On Windows it stops early when stop_speaking() is called."""
    if not IS_WINDOWS:
        playsound(path)
        return
    opened = False
    for open_command in (
        f'open "{path}" type mpegvideo alias {ALIAS}',
        f'open "{path}" alias {ALIAS}',
    ):
        if _mci(open_command)[0] == 0:
            opened = True
            break
    if not opened:
        playsound(path)  # fallback: still speaks, but cannot be stopped midway
        return
    try:
        _mci(f"play {ALIAS}")
        time.sleep(0.05)
        while _stop_counter == ticket and _mci(f"status {ALIAS} mode")[1] == "playing":
            time.sleep(0.1)
    finally:
        _mci(f"stop {ALIAS}")
        _mci(f"close {ALIAS}")


def _read_aloud(chunks, ticket):
    if not chunks or ticket != _stop_counter:
        return
    futures = [None] * len(chunks)
    futures[0] = _executor.submit(_make_audio, chunks[0])
    for i in range(len(chunks)):
        if i + 1 < len(chunks):
            futures[i + 1] = _executor.submit(_make_audio, chunks[i + 1])
        path = None
        try:
            path = futures[i].result()
            if ticket == _stop_counter:
                _play_file(path, ticket)
        except Exception:
            log.exception("Could not speak a piece of text")
        finally:
            _remove(path)
        if ticket != _stop_counter:
            for later in futures[i + 1:]:
                if later:
                    later.add_done_callback(_remove_result)
            return


# ---------- Public functions ----------

def speak(text):
    print(f"🤖 Jarvis: {text}")
    collected = getattr(_capture, "replies", None)
    if collected is not None:
        collected.append(text)  # web dashboard: return the text instead of speaking it
        return
    messages.put(text)
    if not settings.get("speak_replies"):
        return  # muted: the text still appears in the chat window
    ticket = _stop_counter
    chunks = _split_text(_clean_for_speech(text))
    with _audio_lock:
        _read_aloud(chunks, ticket)


def listen():
    if is_capturing():
        raise MicrophoneError("The microphone is not available in the web dashboard")
    r = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            print("🎙️ Listening for wake word...")
            r.adjust_for_ambient_noise(source)
            audio = r.listen(source)
    except (OSError, AttributeError) as error:
        raise MicrophoneError(str(error)) from error
    try:
        command = r.recognize_google(audio, language="en-IN")
        print(f"🗣️ Heard: {command}")
        return command.lower()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as error:
        log.warning("Speech recognition service problem: %s", error)
        speak("Network error.")
        return ""