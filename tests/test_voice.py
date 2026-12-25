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
        self.api.change_voice("voice", False)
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

    def answer(self, pieces, aloud=True):
        """Ask something and return what was said aloud."""
        with patch.object(main.agent, "answer", return_value=iter(pieces)) as answer:
            chat = store.new_chat("Test")
            self.api._answering.acquire()
            self.api._answer(chat, "quick", aloud)
        self.assertEqual(answer.call_args.args[-1], aloud)
        return [call.args[0] for call in self.voice.say.call_args_list if call.args[0]]

    def test_a_spoken_question_is_answered_aloud_and_a_typed_one_is_not(self):
        self.api._model.cancelled.is_set.return_value = False
        pieces = [("text", "It is **ready**. You "), ("text", "can open it now.")]
        self.assertEqual(self.answer(pieces, aloud=False), [])
        self.voice.end.assert_not_called()
        self.assertEqual(self.answer(pieces), ["It is ready.", "You can open it now."])
        self.voice.end.assert_called_once()
        self.voice.say.reset_mock()
        self.api.change_voice("speak", False)
        self.assertEqual(self.answer(pieces), [])

    def test_nothing_more_is_said_after_stop(self):
        self.api._model.cancelled.is_set.side_effect = [False, True, True]
        self.assertEqual(self.answer([("text", "First one here. Sec"), ("text", "ond one here. ")]), ["First one here."])
        self.voice.end.assert_not_called()
        self.api.stop()
        self.voice.hush.assert_called()

    def test_the_model_is_told_it_is_heard_but_the_saved_chat_is_the_same(self):
        model, saved = MagicMock(), [{"role": "user", "content": "What is the plan?"}]
        model.reply.return_value = iter([("text", "Rest.")])
        list(main.agent.answer(model, saved, "quick", None, aloud=True))
        self.assertTrue(model.reply.call_args.args[0][-1]["content"].endswith(main.agent.ALOUD))
        self.assertEqual(saved, [{"role": "user", "content": "What is the plan?"}])

    def test_the_voice_files_know_nothing_about_approvals_or_tools(self):
        for module, allowed in ((voice, {"json", "os", "re", "subprocess", "sys", "threading", "pathlib", "objc"}),
                                (speech, {"array", "io", "json", "os", "queue", "re", "shutil", "subprocess", "sys", "threading", "time", "wave", "pathlib", "sounddevice", "sherpa_onnx"})):  # fmt: skip
            code = Path(module.__file__).read_text()
            self.assertEqual(set(re.findall(r"^\s*(?:import|from) (\w+)", code, re.M)), allowed)
            self.assertIsNone(re.search(r"[._]decide|_approve|tools\.|actions\.", code))


class Reading(unittest.TestCase):
    def read(self, text, step):
        said = []
        reader = voice.Reader(said.append)
        for at in range(0, len(text), step):
            reader.add(text[at : at + step])
        reader.finish()
        return said

    def test_only_what_can_be_said_is_said(self):
        for text, meant in (
            ("Your list is **jackets.xlsx**. It has 3.5 MB! 😊", ["Your list is jackets.xlsx.", "It has 3.5 MB!"]),
            ("## Steps\n- Open `Settings`\n- Wait", ["Steps", "Open Settings", "Wait"]),
            ("Try this:\n```python\nprint('no. no')\n```\nThat is all.", ["Try this:", "I have put that on your screen.", "That is all."]),
            ("| a | b |\n|---|---|\n| 1 | 2 |\nDone.", ["I have put that on your screen.", "Done."]),
            ("See [the BBC](https://bbc.co.uk/x?y=1) or https://www.example.com/a/b", ["See the BBC or example.com"]),
            ("So \\(x^2 = \\frac{9}{4}\\) holds.\n\\[\nx = 3\n\\]", ["So x squared equals 9 over 4 holds.", "I have put that on your screen."]),
            ("Dr. Rao will call at 5:45 today.", ["Dr. Rao will call at 5:45 today."]),
        ):
            for step in (1, 7, 1000):  # however it arrives
                self.assertEqual(self.read(text, step), meant)

    def test_long_sentences_are_said_in_parts_and_nothing_is_lost(self):
        text = "It depends on the supplier, the season and the size of the order, " * 6 + "word " * 90
        parts = self.read(text, 5)
        self.assertEqual(" ".join(parts).split(), text.split())
        self.assertLessEqual(max(map(len, parts)), voice.Reader.LONGEST + 1)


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
