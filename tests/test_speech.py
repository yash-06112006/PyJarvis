"""Tests for the speech module: preparing text, collecting replies, muting and stopping."""
import threading

import pytest

from jarvis import settings, speech


@pytest.fixture(autouse=True)
def quiet_speech(monkeypatch):
    """Empty the shared message queue and make sure no test ever plays real sound."""
    speech.messages.queue.clear()
    monkeypatch.setattr(speech, "_make_audio", lambda chunk: f"/tmp/{abs(hash(chunk))}.mp3")
    monkeypatch.setattr(speech, "_remove", lambda path: None)


# ---------- Preparing the text ----------

def test_markdown_symbols_are_removed_before_speaking():
    assert speech._clean_for_speech("**Bold** and `code`\n# Heading\n- item_one") == "Bold and code Heading - item one"


def test_short_text_stays_in_one_piece():
    assert speech._split_text("Hello there. How are you?") == ["Hello there. How are you?"]


def test_empty_text_gives_no_pieces():
    assert speech._split_text("   ") == []


def test_long_text_is_cut_into_pieces_of_whole_sentences():
    text = " ".join(f"This is sentence number {i} of a very long answer." for i in range(1, 13))
    pieces = speech._split_text(text)
    assert len(pieces) > 2
    assert all(len(piece) <= speech.MAX_CHUNK for piece in pieces)
    assert " ".join(pieces) == text                  # nothing lost, nothing repeated
    assert all(piece.endswith(".") for piece in pieces)


def test_one_huge_sentence_is_cut_at_spaces():
    pieces = speech._split_text("word " * 120)
    assert len(pieces) > 2
    assert all(len(piece) <= speech.MAX_CHUNK for piece in pieces)
    assert all(piece.split() and set(piece.split()) == {"word"} for piece in pieces)   # no word cut in half


# ---------- Collecting replies as text (used by the website) ----------

def test_capture_collects_what_is_spoken():
    with speech.capture_replies() as replies:
        speech.speak("first")
        speech.speak("second")
    assert replies == ["first", "second"]


def test_captured_text_is_not_sent_to_the_desktop_chat_window():
    with speech.capture_replies():
        speech.speak("web only")
    assert speech.messages.empty()


def test_capture_switches_off_afterwards():
    with speech.capture_replies():
        assert speech.is_capturing()
    assert not speech.is_capturing()


def test_capture_is_switched_off_even_after_an_error():
    with pytest.raises(RuntimeError):
        with speech.capture_replies():
            raise RuntimeError("boom")
    assert not speech.is_capturing()


def test_two_threads_capture_separately():
    results = {}

    def worker(name):
        with speech.capture_replies() as replies:
            for number in range(20):
                speech.speak(f"{name}-{number}")
        results[name] = replies

    threads = [threading.Thread(target=worker, args=(f"t{i}",)) for i in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for name, replies in results.items():
        assert replies == [f"{name}-{number}" for number in range(20)]


def test_listening_is_refused_while_capturing():
    with speech.capture_replies():
        with pytest.raises(speech.MicrophoneError):
            speech.listen()


# ---------- Speaking on the desktop ----------

def test_spoken_text_also_goes_to_the_chat_window(monkeypatch):
    monkeypatch.setattr(speech, "_read_aloud", lambda chunks, ticket: None)
    speech.speak("hello desktop")
    assert speech.messages.get_nowait() == "hello desktop"


def test_muted_assistant_shows_text_but_makes_no_sound(monkeypatch):
    spoken = []
    monkeypatch.setattr(speech, "_read_aloud", lambda chunks, ticket: spoken.append(chunks))
    settings.set_value("speak_replies", False)
    speech.speak("quiet please")
    assert speech.messages.get_nowait() == "quiet please"
    assert spoken == []


def test_unmuted_assistant_reads_the_cleaned_text_in_pieces(monkeypatch):
    spoken = []
    monkeypatch.setattr(speech, "_read_aloud", lambda chunks, ticket: spoken.append(chunks))
    speech.speak("**Hello** there.")
    assert spoken == [["Hello there."]]


# ---------- Reading aloud and stopping ----------

LONG_TEXT = " ".join(f"This is sentence number {i} of a very long answer." for i in range(1, 13))


def test_everything_is_played_when_nobody_stops_it(monkeypatch):
    played = []
    monkeypatch.setattr(speech, "_play_file", lambda path, ticket: played.append(path))
    speech.speak(LONG_TEXT)
    assert len(played) == len(speech._split_text(LONG_TEXT))


def test_stopping_cuts_off_the_rest(monkeypatch):
    played, started, release = [], threading.Event(), threading.Event()

    def slow_play(path, ticket):
        played.append(path)
        started.set()
        release.wait(timeout=2)

    monkeypatch.setattr(speech, "_play_file", slow_play)
    thread = threading.Thread(target=speech.speak, args=(LONG_TEXT,))
    thread.start()
    assert started.wait(timeout=2)
    speech.stop_speaking()
    release.set()
    thread.join(timeout=3)
    assert not thread.is_alive()
    assert len(played) == 1                       # the first piece only


def test_a_message_waiting_its_turn_is_cancelled_by_stop(monkeypatch):
    made, started, release, second_is_waiting = [], threading.Event(), threading.Event(), threading.Event()
    monkeypatch.setattr(speech, "_make_audio", lambda chunk: made.append(chunk) or "/tmp/x.mp3")

    real_split = speech._split_text

    def split_and_signal(text, *args):
        if "Second message" in text:
            second_is_waiting.set()       # the second message has now taken its place in the queue
        return real_split(text, *args)

    monkeypatch.setattr(speech, "_split_text", split_and_signal)

    def slow_play(path, ticket):
        started.set()
        release.wait(timeout=2)

    monkeypatch.setattr(speech, "_play_file", slow_play)
    first = threading.Thread(target=speech.speak, args=(LONG_TEXT,))
    first.start()
    assert started.wait(timeout=2)
    second = threading.Thread(target=speech.speak, args=("Second message that should never be spoken.",))
    second.start()
    assert second_is_waiting.wait(timeout=2)
    speech.stop_speaking()
    release.set()
    first.join(timeout=3)
    second.join(timeout=3)
    assert not any("Second message" in chunk for chunk in made)


def test_speaking_works_again_after_a_stop(monkeypatch):
    played = []
    monkeypatch.setattr(speech, "_play_file", lambda path, ticket: played.append(path))
    speech.stop_speaking()
    speech.speak("A fresh sentence after the stop.")
    assert len(played) == 1


def test_two_voices_never_overlap(monkeypatch):
    events, lock = [], threading.Lock()

    def play(path, ticket):
        with lock:
            events.append("start")
        threading.Event().wait(0.05)
        with lock:
            events.append("end")

    monkeypatch.setattr(speech, "_play_file", play)
    threads = [threading.Thread(target=speech.speak, args=(f"Voice number {i} speaking.",)) for i in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)
    assert events == ["start", "end"] * 4        # each voice finished before the next began


def test_a_failing_piece_does_not_stop_the_program(monkeypatch, caplog):
    def broken(path, ticket):
        raise OSError("sound card missing")

    monkeypatch.setattr(speech, "_play_file", broken)
    speech.speak("This will fail quietly.")
    assert "Could not speak a piece of text" in caplog.text
