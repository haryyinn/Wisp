"""Talking to Wisp. Run with: uv run python -m unittest discover tests"""

import array
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import main
import safety
import speech
import store
import voice


class Talking(unittest.TestCase):
    """The app's side: when the microphone may open, and where the words go."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for change in (
            patch.object(store, "DATABASE", Path(folder.name) / "data" / "test.db"),
            patch.object(safety, "CONFIG", Path(folder.name) / "config.json"),
            patch.object(main, "Model"),
            patch.object(main, "Voice"),
        ):
            change.start()
            self.addCleanup(change.stop)
        store.setup()
        self.api = main.Api()
        self.api._window, self.voice = MagicMock(), self.api._voice

    def told(self):
        return [call.args[0] for call in self.api._window.run_js.call_args_list]

    def test_the_microphone_opens_only_when_asked_and_allowed(self):
        self.voice.listen.assert_not_called()
        self.api.listen()
        self.voice.listen.assert_called_once()
        self.api.change_voice(False)
        self.voice.quit.assert_called_once()
        self.api.listen()
        self.voice.listen.assert_called_once()

    def test_an_approval_card_closes_the_microphone_and_cannot_be_answered_aloud(self):
        def click(script):
            if '"card"' in script:
                self.api.listen()
                self.api._voice_news("heard", {"text": "Yes, approve it"})
                self.assertFalse(self.api._decision.done())
                self.api._decide(False)
        self.api._window.run_js.side_effect = click
        self.api._model.cancelled.is_set.return_value = False
        self.assertFalse(self.api._approve(1, {"title": "Delete it"}))
        self.voice.cancel.assert_called_once()
        self.voice.listen.assert_not_called()
        self.assertFalse([script for script in self.told() if "approve it" in script])

    def test_the_words_go_to_the_window_that_asked(self):
        self.api.listen(True)
        self.api._voice_news("heard", {"text": "Hello"})
        self.assertIn('"small": true, "text": "Hello"', self.told()[-1])

    def test_talking_stops_an_answer(self):
        with self.api._answering:
            self.api.listen()
        self.api._model.cancel.assert_called_once()

    def test_the_voice_files_know_nothing_about_approvals_or_tools(self):
        for module, allowed in ((voice, {"json", "os", "subprocess", "sys", "threading", "pathlib", "objc"}),
                                (speech, {"array", "io", "json", "os", "re", "shutil", "subprocess", "sys", "threading", "time", "wave", "pathlib", "sounddevice", "sherpa_onnx"})):  # fmt: skip
            code = Path(module.__file__).read_text()
            self.assertEqual(set(re.findall(r"^\s*(?:import|from) (\w+)", code, re.M)), allowed)
            self.assertIsNone(re.search(r"[._]decide|_approve|tools\.|actions\.", code))


class Sandbox(unittest.TestCase):
    def test_the_voice_process_cannot_save_or_send_anything(self):
        with tempfile.TemporaryDirectory() as folder:
            attempts = f"""
import socket, pathlib
for name, attempt in dict(save=lambda: pathlib.Path({folder!r}, "recording.wav").write_bytes(b"x"),
                          home=lambda: (pathlib.Path.home() / "wisp-test.wav").write_bytes(b"x"),
                          send=lambda: socket.create_connection(("127.0.0.1", 9), 1)).items():
    try: attempt(); print(name, "worked")
    except PermissionError: print(name, "refused")
    except OSError as other: print(name, other)"""
            done = subprocess.run(["/usr/bin/sandbox-exec", "-p", voice.SANDBOX, sys.executable, "-c", attempts], capture_output=True, text=True)
            self.assertEqual(done.stdout.split("\n")[:3], ["save refused", "home refused", "send refused"], done.stderr)


class Microphone:
    """Stands in for the real one: hands over the given sound at once."""

    sound = array.array("h")

    def __init__(self, callback, blocksize, **_):
        self.callback, self.size = callback, blocksize

    def start(self):
        for at in range(0, len(self.sound), self.size):
            self.callback(self.sound[at : at + self.size].tobytes(), self.size, None, None)

    def close(self):
        pass


@unittest.skipUnless((speech.MODELS / "silero_vad.onnx").exists(), "the voice models are not downloaded")
class Hearing(unittest.TestCase):
    def setUp(self):
        self.events = []
        for change in (
            patch.object(speech.sounddevice, "RawInputStream", Microphone),
            patch.object(speech, "tell", lambda event, **details: self.events.append((event, details))),
        ):
            change.start()
            self.addCleanup(change.stop)
        self.ear = speech.Ear()

    def until(self, name):
        for _ in range(500):
            if found := [details for event, details in self.events if event == name]:
                return found[0]
            time.sleep(0.01)
        self.fail(f"no {name}: {self.events}")

    def test_silence_is_never_turned_into_words(self):
        with patch.object(Microphone, "sound", array.array("h", bytes(2 * speech.RATE))), patch.object(speech, "write_down") as write_down:
            self.ear.listen()
            self.ear.finish()
            self.assertEqual(self.until("heard"), {"text": ""})
        write_down.assert_not_called()

    def test_a_cancelled_question_is_forgotten(self):
        self.ear.listen()
        self.ear.cancel()
        time.sleep(0.3)
        self.assertEqual([event for event, _ in self.events], ["listening", "cancelled"])
        self.assertFalse(self.ear.busy())


if __name__ == "__main__":
    unittest.main()
