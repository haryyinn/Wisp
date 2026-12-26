"""Talking to Wisp. Run with: uv run python -m unittest discover tests"""

import array
import re
import subprocess
import sys
import tempfile
import threading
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

    def test_it_listens_again_only_if_the_user_wants_that_and_stops_when_nothing_is_said(self):
        self.api._voice_news("said", {})
        self.voice.listen.assert_not_called()
        self.api.change_voice("hands_free", True)
        self.api._voice_news("hushed", {})  # interrupted, not finished
        self.voice.listen.assert_not_called()
        self.api._voice_news("said", {})
        self.voice.listen.assert_called_once()
        self.api._voice_news("heard", {"text": ""})
        self.assertIn('"event": "cancelled"', self.told()[-1])
        self.voice.listen.assert_called_once()
        self.api.listen()
        self.api._voice_news("heard", {"text": ""})
        self.assertIn('"event": "heard"', self.told()[-1])  # this time the user pressed the button, so say that nothing was heard

    def test_the_creature_shows_what_the_voice_really_does(self):
        self.api._companion = MagicMock()
        for event in ("listening", "level", "hearing", "heard", "speaking", "said", "speaking", "hushed", "listening", "cancelled"):
            self.api._voice_news(event, {"text": "", "value": 0})
        shown = [call.args[0] for call in self.api._companion.hear.call_args_list]
        self.assertEqual(shown, ["listening", None, None, "speaking", None, "speaking", None, "listening", None])
        self.api._companion.react.assert_not_called()  # the real status is not touched

    def test_only_known_voices_can_be_chosen(self):
        self.assertEqual(self.api._speaker(), "Heart")
        store.save_companion("creature", "pyrel")
        self.assertEqual(self.api._speaker(), "Puck")
        self.api.change_voice("speaker", "Emma")
        self.api.change_voice("speaker", "nobody")
        self.assertEqual(self.api._speaker(), "Emma")

    def test_closing_the_small_chat_ends_its_conversation(self):
        self.api._companion = MagicMock()
        self.api.close_small()
        self.voice.cancel.assert_not_called()  # the main window is listening, not this one
        self.api.listen(True)
        self.api.close_small()
        self.voice.cancel.assert_called_once()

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


class Missing(unittest.TestCase):
    def test_without_the_voice_files_it_says_so_and_starts_nothing(self):
        told = MagicMock()
        with patch.object(voice, "FILES", voice.FILES / "nothing"), patch.object(voice.subprocess, "Popen") as start, patch.object(voice, "may_listen", lambda then: then(True)):
            voice.Voice(told).listen("")
        start.assert_not_called()
        told.assert_called_once_with("problem", {"text": voice.MISSING})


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

    def closes_after(self, *parts, held=False):
        """Seconds of sound it listened to before it closed the microphone by itself, or None if it did not."""
        sound = array.array("h", [level for seconds, level in parts for _ in range(int(seconds * speech.RATE))])
        looked, closed, ready = [], [], threading.Event()
        detector = MagicMock(accept_waveform=looked.append, is_speech_detected=lambda: max(looked[-1]) > 0.1)
        tell = lambda event, **_: event == "hearing" and closed.append(round(len(looked) * speech.BLOCK / speech.RATE, 1))
        with patch.object(speech, "tell", tell), patch.object(Microphone, "sound", sound), patch.object(speech, "silero", lambda: ready.wait() and detector), patch.object(speech, "write_down", return_value="Hi"):
            self.ear.listen()
            if held:
                self.ear.hold()
            ready.set()
            time.sleep(0.4)
            self.ear.cancel()
        return closed[0] if closed else None

    def test_it_closes_when_the_question_is_complete(self):
        loud, quiet = 9000, 0
        self.assertEqual(self.closes_after((1, quiet), (2, loud), (3, quiet)), 4.1)
        self.assertEqual(self.closes_after((1, loud), (0.9, quiet), (1, loud), (3, quiet)), 4.0)  # a short pause is not the end
        self.assertEqual(self.closes_after((20, quiet)), 8.0)
        self.assertIsNone(self.closes_after((1, loud), (3, quiet), held=True))
        self.assertAlmostEqual(self.closes_after((70, loud), held=True), 60, delta=0.1)

    def test_names_the_user_saved_reach_the_writer(self):
        with patch.object(Microphone, "sound", array.array("h", [9000] * 3 * speech.RATE)), patch.object(speech, "silero", return_value=MagicMock(is_speech_detected=lambda: True)):
            with patch.object(speech.subprocess, "run") as run:
                run.return_value.stdout = b" Mail from Priya."
                self.ear.listen("Their supplier is Priya.")
                self.ear.finish()
                self.assertEqual(self.until("heard"), {"text": "Mail from Priya."})
        self.assertEqual(run.call_args.args[0][-2:], ["--prompt", "Their supplier is Priya."])

    def test_a_failure_is_told_and_closes_the_microphone(self):
        with patch.object(speech, "silero", side_effect=OSError("no file")):
            self.ear.listen()
            self.assertIn("no file", self.until("problem")["text"])
        self.assertFalse(self.ear.busy())

    def test_a_cancelled_question_is_forgotten(self):
        self.ear.listen()
        self.ear.cancel()
        time.sleep(0.3)
        self.assertEqual([event for event, _ in self.events], ["listening", "cancelled"])
        self.assertFalse(self.ear.busy())


if __name__ == "__main__":
    unittest.main()
