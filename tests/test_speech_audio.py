"""Tests for the audio side of speech: making sound files, the Windows player and the microphone."""
import os
import tempfile

import pytest

from jarvis import settings, speech


# ---------- Making the audio file ----------

class FakeGTTS:
    created = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        FakeGTTS.created.append(kwargs)

    def save(self, filename):
        with open(filename, "wb") as handle:
            handle.write(b"fake mp3")


@pytest.fixture
def fake_tts(monkeypatch):
    FakeGTTS.created = []
    monkeypatch.setattr(speech, "gTTS", FakeGTTS)
    return FakeGTTS


def test_the_audio_file_is_made_in_the_temp_folder(fake_tts):
    path = speech._make_audio("hello")
    try:
        assert os.path.dirname(path) == tempfile.gettempdir()
        assert os.path.basename(path).startswith("pyjarvis_") and path.endswith(".mp3")
        assert open(path, "rb").read() == b"fake mp3"
    finally:
        os.remove(path)


def test_the_voice_accent_and_speed_come_from_settings(fake_tts):
    settings.set_value("voice_accent", "co.uk")
    settings.set_value("speak_slowly", True)
    os.remove(speech._make_audio("hello"))
    assert fake_tts.created[0] == {"text": "hello", "lang": "en", "tld": "co.uk", "slow": True}


def test_every_file_gets_its_own_name(fake_tts):
    first, second = speech._make_audio("a"), speech._make_audio("b")
    try:
        assert first != second
    finally:
        os.remove(first)
        os.remove(second)


def test_removing_files_is_safe_when_the_file_is_missing_or_none(tmp_path):
    speech._remove(None)
    speech._remove(str(tmp_path / "nothing.mp3"))
    real = tmp_path / "real.mp3"
    real.write_bytes(b"x")
    speech._remove(str(real))
    assert not real.exists()


# ---------- The Windows player ----------

class FakeMci:
    """Pretends to be the Windows media player and records every command."""

    def __init__(self, open_results=(0,), modes=("playing", "stopped")):
        self.commands, self.open_results, self.modes = [], list(open_results), list(modes)

    def __call__(self, command):
        self.commands.append(command)
        if command.startswith("open"):
            return (self.open_results.pop(0) if self.open_results else 0), ""
        if command.startswith("status"):
            return 0, (self.modes.pop(0) if self.modes else "stopped")
        return 0, ""


@pytest.fixture
def windows(monkeypatch):
    monkeypatch.setattr(speech, "IS_WINDOWS", True)
    monkeypatch.setattr(speech.time, "sleep", lambda seconds: None)
    played = []
    monkeypatch.setattr(speech, "playsound", played.append)
    return played


def verbs(mci):
    return [command.split()[0] for command in mci.commands]


def test_a_file_is_played_until_it_finishes(windows, monkeypatch):
    mci = FakeMci(modes=("playing", "playing", "stopped"))
    monkeypatch.setattr(speech, "_mci", mci)
    speech._play_file("C:\\temp\\a.mp3", speech._stop_counter)
    assert verbs(mci) == ["open", "play", "status", "status", "status", "stop", "close"]
    assert 'type mpegvideo' in mci.commands[0]


def test_playing_stops_early_when_stop_is_called(windows, monkeypatch):
    mci = FakeMci(modes=("playing",) * 50)
    monkeypatch.setattr(speech, "_mci", mci)
    ticket = speech._stop_counter
    speech.stop_speaking()                                  # the stop arrives before or during playback
    speech._play_file("C:\\temp\\a.mp3", ticket)
    assert verbs(mci) == ["open", "play", "stop", "close"]  # never waited for the end


def test_the_player_is_closed_even_if_something_goes_wrong(windows, monkeypatch):
    class Breaking(FakeMci):
        def __call__(self, command):
            if command.startswith("status"):
                raise RuntimeError("player crashed")
            return super().__call__(command)

    mci = Breaking()
    monkeypatch.setattr(speech, "_mci", mci)
    with pytest.raises(RuntimeError):
        speech._play_file("C:\\temp\\a.mp3", speech._stop_counter)
    assert verbs(mci)[-2:] == ["stop", "close"]


def test_a_second_way_of_opening_is_tried_when_the_first_fails(windows, monkeypatch):
    mci = FakeMci(open_results=(263, 0))                    # the first open fails, the second works
    monkeypatch.setattr(speech, "_mci", mci)
    speech._play_file("C:\\temp\\a.mp3", speech._stop_counter)
    opens = [c for c in mci.commands if c.startswith("open")]
    assert len(opens) == 2 and "type mpegvideo" in opens[0] and "type mpegvideo" not in opens[1]
    assert windows == []                                    # no fallback needed


def test_playsound_is_the_last_resort(windows, monkeypatch):
    mci = FakeMci(open_results=(263, 263))
    monkeypatch.setattr(speech, "_mci", mci)
    speech._play_file("C:\\temp\\a.mp3", speech._stop_counter)
    assert windows == ["C:\\temp\\a.mp3"]
    assert "play" not in verbs(mci)


def test_on_other_systems_playsound_is_used(monkeypatch):
    played = []
    monkeypatch.setattr(speech, "IS_WINDOWS", False)
    monkeypatch.setattr(speech, "playsound", played.append)
    speech._play_file("/tmp/a.mp3", speech._stop_counter)
    assert played == ["/tmp/a.mp3"]


# ---------- The microphone ----------

class FakeSource:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeRecognizer:
    result = "Hello World"

    def adjust_for_ambient_noise(self, source):
        pass

    def listen(self, source):
        return "audio"

    def recognize_google(self, audio, language):
        assert language == "en-IN"
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture
def microphone(monkeypatch):
    monkeypatch.setattr(speech.sr, "Microphone", FakeSource)
    monkeypatch.setattr(speech.sr, "Recognizer", FakeRecognizer)
    FakeRecognizer.result = "Hello World"
    said = []
    monkeypatch.setattr(speech, "speak", said.append)
    return said


def test_heard_words_come_back_in_lowercase(microphone):
    assert speech.listen() == "hello world"


def test_unclear_speech_gives_an_empty_text(microphone):
    FakeRecognizer.result = speech.sr.UnknownValueError()
    assert speech.listen() == ""


def test_a_speech_service_problem_is_reported_and_logged(microphone, caplog):
    FakeRecognizer.result = speech.sr.RequestError("service down")
    assert speech.listen() == ""
    assert microphone == ["Network error."]
    assert "Speech recognition service problem" in caplog.text


@pytest.mark.parametrize("problem", [OSError("No Default Input Device Available"), AttributeError("Could not find PyAudio")])
def test_microphone_problems_become_a_microphone_error(monkeypatch, problem):
    def broken():
        raise problem

    monkeypatch.setattr(speech.sr, "Microphone", broken)
    with pytest.raises(speech.MicrophoneError, match=str(problem)):
        speech.listen()
