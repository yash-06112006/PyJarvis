"""Speech: Jarvis speaks (text to speech) and listens (speech to text)."""
import os
import queue
import uuid

import speech_recognition as sr
from gtts import gTTS
from playsound import playsound

# Everything Jarvis says is also put here, so the chat window can show it.
messages = queue.Queue()


def speak(text):
    print(f"🤖 Jarvis: {text}")
    messages.put(text)
    try:
        tts = gTTS(text=text, lang="en", slow=False)
        filename = f"temp_{uuid.uuid4()}.mp3"
        tts.save(filename)
        playsound(filename)
        os.remove(filename)
    except Exception as e:
        print(f"Speech error: {e}")


def listen():
    r = sr.Recognizer()
    with sr.Microphone() as source:
        print("🎙️ Listening for wake word...")
        r.adjust_for_ambient_noise(source)
        audio = r.listen(source)
    try:
        command = r.recognize_google(audio, language="en-IN")
        print(f"🗣️ Heard: {command}")
        return command.lower()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError:
        speak("Network error.")
        return ""