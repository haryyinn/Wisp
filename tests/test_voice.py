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

main.record.LOCK = Path("not a copy made for testers")  # that one refuses everything until someone signs in: see test_testing.py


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
        self.api._decision.set_result(False)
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

    def test_it_waits_for_hey_wisp_only_when_the_user_wants_that_and_no_card_is_waiting(self):
        self.api._voice_news("heard", {"text": "Hello"})
        self.voice.wait.assert_called_once()
        self.api._doing = "waiting"
        self.api._stand_by()
        self.api._voice_news("called", {})  # said just before the card came
        self.voice.wait.assert_called_once()
        self.voice.cancel.assert_called_once()
        self.assertNotIn("listening", self.told()[-1])
        self.api._doing = None
        self.api.change_voice("wake", False)
        self.api._stand_by()
        self.voice.wait.assert_called_once()
        self.api.change_voice("wake", True)
        self.assertEqual(self.voice.wait.call_count, 2)
        self.api.change_voice("voice", False)
        self.api._stand_by()
        self.assertEqual(self.voice.wait.call_count, 2)

    def call(self):
        """Someone says "Hey Wisp"."""
        self.api._companion = self.api._companion or MagicMock()
        self.api._model.cancelled.is_set.return_value = False
        with patch.object(main.AppHelper, "callAfter"):
            self.api._voice_news("called", {})

    def test_hey_wisp_starts_a_conversation_and_stops_an_answer(self):
        with self.api._answering:
            self.call()
        self.api._model.cancel.assert_called_once()
        self.assertIn('"event": "listening", "small": true', self.told()[-1])
        self.api._companion.open_small.assert_called_once()
        self.api._window.show.assert_not_called()  # the chat window stays where it is
        self.api._voice_news("heard", {"text": ""})  # nobody asked anything, so it ends without a message
        self.assertIn('"event": "cancelled"', self.told()[-1])
        self.assertFalse(self.api._talking)
        self.api._companion.close_small.assert_called_once()

    def test_hey_wisp_alone_gets_a_hello_and_is_never_a_question(self):
        store.save_setting("call_me", "Asha")
        self.call()
        self.voice.warm.assert_called_once()  # so that the hello comes sooner
        with patch.object(main.agent, "answer") as answer:
            self.api._voice_news("hello", {})
            answer.assert_not_called()
        said = self.voice.greet.call_args.args[0]
        self.assertRegex(said, "^(Hey|Hi) Asha")
        self.assertIn(said, " ".join(self.told()))
        self.assertIn('"event": "listening"', self.told()[-1])
        self.assertTrue(self.api._talking)
        self.assertEqual(store.list_chats(""), [])
        self.api.change_voice("speak", False)
        self.api._voice_news("hello", {})
        self.voice.greet.assert_called_once()  # muted: it is only written

    def test_a_conversation_goes_back_and_forth_in_one_chat_until_goodbye(self):
        self.call()
        with patch.object(main.agent, "answer", side_effect=lambda *_: iter([("text", "Sure.")])) as answer:
            for turn, words in enumerate(("Why is the sky blue?", "And at night?"), 1):
                self.api._voice_news("heard", {"text": words})
                self.assertTrue(self.api._answering.acquire(timeout=2))
                self.api._answering.release()
                self.api._voice_news("said", {})
                self.assertEqual(self.voice.listen.call_count, turn)  # the user's turn, without "Hey Wisp"
            self.assertEqual(answer.call_args.args[2:3] + answer.call_args.args[4:], ("talk", True))
            self.api._voice_news("heard", {"text": "Okay, thank you, bye."})
            self.assertEqual(answer.call_count, 2)
        self.assertFalse(self.api._talking)
        self.assertEqual([message["content"] for message in store.messages(self.api._talk_chat)], ["Why is the sky blue?", "Sure.", "And at night?", "Sure."])
        self.assertFalse([script for script in self.told() if '"text": "And at night?"' in script])  # the page must not send it as well

    def test_goodbye_is_only_goodbye(self):
        for words in ("Stop.", "Thanks!", "No, that's all, thank you.", "Okay, bye.", "Never mind.", "Goodbye, Wisp."):
            self.assertTrue(main.GOODBYE.fullmatch(words), words)
        for words in ("Stop the music.", "No, the other one.", "Thank Ravi for me.", "Okay.", "What is nothing?", "That's all wrong."):
            self.assertFalse(main.GOODBYE.fullmatch(words), words)

    def test_nothing_said_in_a_conversation_answers_a_card(self):
        self.call()
        self.api._doing, self.api._decision = "waiting", main.Future()
        for words in ("Yes, do it", "No", "Stop"):
            self.api._voice_news("heard", {"text": words})
        self.assertFalse(self.api._decision.done())
        self.assertEqual(store.list_chats(""), [])

    def test_a_click_or_typing_in_a_chat_ends_the_conversation(self):
        for end in (self.api.close_small, self.api.listen, lambda: self.api.send(None, "", "quick"), self.api.end_talk):
            self.call()
            end()
            self.assertFalse(self.api._talking)
        self.assertIn(self.voice.cancel.call_count, (4, 5))

    def test_without_a_spoken_answer_it_is_the_users_turn_at_once(self):
        self.api.change_voice("speak", False)
        self.call()
        self.answer([("text", "Hi.")])
        self.voice.listen.assert_called_once()

    def test_when_the_microphone_got_stuck_it_waits_before_it_tries_again(self):
        with patch.object(main.threading, "Timer") as later:
            self.api._voice_news("off", {"well": False})
        later.return_value.start.assert_called_once()
        self.voice.wait.assert_not_called()
        self.api._voice_news("off", {"well": True})
        self.voice.wait.assert_called_once()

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
        self.api._model.cancelled.is_set.side_effect = [False, True, True, True]
        self.assertEqual(self.answer([("text", "First one here. Sec"), ("text", "ond one here. ")]), ["First one here."])
        self.voice.end.assert_not_called()
        self.api.stop()
        self.voice.hush.assert_called()

    def test_it_listens_again_only_if_the_user_wants_that_and_stops_when_nothing_is_said(self):
        self.api.change_voice("hands_free", False)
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

    def test_the_spelling_hint_has_no_stray_dots(self):
        self.assertEqual(self.api._names(), f"{main.agent.name()}.")
        store.save_setting("call_me", "Asha")
        store.save_setting("extra", "Their supplier is Priya.")
        self.assertEqual(self.api._names(), f"{main.agent.name()}. Asha. Their supplier is Priya.")

    def test_closing_the_small_chat_ends_its_conversation(self):
        self.api._companion = MagicMock()
        self.api.close_small()
        self.voice.cancel.assert_not_called()  # the main window is listening, not this one
        self.api.listen(True)
        self.api.close_small()
        self.voice.cancel.assert_called_once()
        self.voice.wait.assert_called_once()  # and it hears "Hey Wisp" again
        self.api.stop_listening()
        self.assertEqual(self.voice.wait.call_count, 2)

    def test_the_model_is_told_it_is_heard_but_the_saved_chat_is_the_same(self):
        model, saved = MagicMock(), [{"role": "user", "content": "What is the plan?"}]
        model.reply.return_value = iter([("text", "Rest.")])
        list(main.agent.answer(model, saved, "quick", None, aloud=True))
        self.assertTrue(model.reply.call_args.args[0][-1]["content"].startswith(main.agent.ALOUD))
        self.assertEqual(saved, [{"role": "user", "content": "What is the plan?"}])

    def test_the_voice_files_know_nothing_about_approvals_or_tools(self):
        for module, allowed in ((voice, {"json", "os", "re", "subprocess", "sys", "threading", "pathlib", "objc", "places"}),
                                (speech, {"array", "contextlib", "io", "json", "os", "queue", "re", "subprocess", "sys", "threading", "time", "wave", "sounddevice", "sherpa_onnx", "places"})):  # fmt: skip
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


class Asking(unittest.TestCase):
    def test_a_press_that_was_cancelled_while_macos_asked_opens_nothing(self):
        answers = []
        with patch.object(voice, "may_listen", answers.append), patch.object(voice.Voice, "_order") as order:
            ear = voice.Voice(MagicMock())
            ear.listen("")
            ear.cancel()
            ear.listen("")
            for answer in answers:
                answer(True)
        self.assertEqual([call.args[0] for call in order.call_args_list], ["cancel", "listen"])

    def test_waiting_for_hey_wisp_never_makes_macos_ask(self):
        for status, orders in ((0, 0), (2, 0), (3, 1)):
            device = MagicMock()
            device.authorizationStatusForMediaType_.return_value = status
            with patch.object(voice, "FILES", Path(__file__)), patch.object(voice, "microphone", return_value=device), patch.object(voice.Voice, "_order") as order:
                voice.Voice(MagicMock()).wait("")
            self.assertEqual(order.call_count, orders)
            device.requestAccessForMediaType_completionHandler_.assert_not_called()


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
    """Stands in for the real one: hands over the given sound at once, and goes on until its own thread is told to stop."""

    sound = array.array("h")
    active = False

    def __init__(self, callback, blocksize, **_):
        self.callback, self.size = callback, blocksize

    def start(self):
        for at in range(0, len(self.sound), self.size):
            self.callback(self.sound[at : at + self.size].tobytes(), self.size, None, None)
        self.active = True
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            while True:
                time.sleep(0.01)
                self.callback(b"", 0, None, None)
        except speech.sounddevice.CallbackStop:
            self.active = False

    def close(self):
        assert not self.active, "closed from outside, which can hang on a real Mac"


@unittest.skipUnless((speech.MODELS / "silero_vad.onnx").exists(), "the voice models are not downloaded")
class Hearing(unittest.TestCase):
    def setUp(self):
        self.events = []
        for change in (
            patch.object(speech.sounddevice, "RawInputStream", Microphone),
            patch.object(speech, "tell", lambda event, **details: self.events.append((event, details))),
            patch.object(speech, "own_microphone", lambda: None),
            patch.object(speech, "give_up", lambda: self.events.append(("gave up", {}))),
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
        self.assertEqual(self.closes_after((1, quiet), (2, loud), (3, quiet)), 3.8)
        self.assertAlmostEqual(self.closes_after((1, loud), (0.7, quiet), (1, loud), (3, quiet)), 3.5, delta=0.11)  # a short pause is not the end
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

    parts = (1, 0), (2, 9000), (2, 0), (1, 9000), (2, 0)

    def call(self, *written):
        """Three seconds of speech after "Hey Wisp" or something else. Whisper writes the given texts, one after another."""
        loud = lambda block: max(block) > 0.1
        looked = []
        detector = lambda: MagicMock(accept_waveform=looked.append, is_speech_detected=lambda: loud(looked[-1]), empty=lambda: True)
        sound = array.array("h", [level for seconds, level in self.parts for _ in range(int(seconds * speech.RATE))])
        with patch.object(Microphone, "sound", sound), patch.object(speech, "silero", detector), patch.object(speech, "write_down", side_effect=written) as self.wrote:
            self.ear.wait()
            time.sleep(0.6)
        return [event for event, _ in self.events if event != "level"]

    def test_hey_wisp_and_the_question_in_one_breath(self):
        self.assertEqual(self.call("Hey Wisp, open", "Hey Wisp, open YouTube."), ["called", "hearing", "heard"])
        self.assertEqual(self.events[-1][1], {"text": "open YouTube."})

    def test_hey_wisp_alone_leaves_time_for_the_question(self):
        self.assertEqual(self.call("Hey, Wisp.", "Hey, whisk.", "Open YouTube."), ["called", "hello", "hearing", "heard"])
        self.assertEqual(self.events[-1][1], {"text": "Open YouTube."})
        self.assertIn(speech.HINT, self.wrote.call_args_list[1].args[1])  # without it, Whisper wrote "He whistled" for "Hey Wisp", and that was searched for

    def test_hey_wisp_is_taken_off_even_if_it_was_misheard(self):
        self.assertEqual(self.call("Hey Wisp, open", "Hari with open YouTube."), ["called", "hearing", "heard"])
        self.assertEqual(self.events[-1][1], {"text": "open YouTube."})

    def test_a_short_sound_after_the_call_is_never_a_question(self):
        self.parts = (1, 0), (0.7, 9000), (2, 0), (1, 9000), (2, 0)
        for heard in ("He whistled.", "Hey, Wes.", "Hey Wisp, are you there?"):
            self.events.clear()
            self.assertEqual(self.call("Hey Wisp", heard, "Open YouTube."), ["called", "hello", "hearing", "heard"], heard)
            self.assertEqual(self.events[-1][1], {"text": "Open YouTube."})

    def test_it_does_not_hear_its_own_hello_and_says_none_if_the_user_goes_on(self):
        self.ear._mouth = mouth = MagicMock(busy=lambda: False, playing=lambda: ("hello", {}) in self.events)  # from then on it speaks
        self.assertEqual(self.call("Hey Wisp", "Hey Wisp."), ["called", "hello"])
        mouth.hush.assert_not_called()
        self.ear.cancel()
        self.events.clear()
        mouth.playing = lambda: False  # the voice was not ready yet when the user went on
        self.assertEqual(self.call("Hey Wisp", "Hey Wisp.", "Open YouTube."), ["called", "hello", "hearing", "heard"])
        mouth.hush.assert_called_once()

    def test_anything_else_is_forgotten_and_never_leaves_the_voice_process(self):
        self.assertEqual(self.call("He said hello", "A wisp of smoke"), [])
        self.assertTrue(self.ear.waiting())
        self.assertFalse(self.ear.busy())
        self.assertLess(max(len(call.args[0]) for call in self.wrote.call_args_list), 1.8 * speech.RATE)
        self.ear.cancel()
        self.assertEqual(self.events, [])  # it was not listening to the user, so there is nothing to tell
        self.assertFalse(self.ear.waiting())

    def test_it_does_not_answer_to_its_own_voice(self):
        self.ear._talking = lambda: True
        self.assertEqual(self.call(), [])
        self.wrote.assert_not_called()

    def test_a_microphone_that_hangs_ends_the_process(self):
        with patch.object(speech, "in_time", lambda _, real=speech.in_time: real(0.05)):
            stream = MagicMock(close=lambda: time.sleep(0.2), active=False)
            speech.shut(stream, threading.Event())
        self.assertEqual(self.events, [("gave up", {})])

    def test_when_the_names_confuse_the_writer_it_tries_again_without_them(self):
        with patch.object(Microphone, "sound", array.array("h", [9000] * 3 * speech.RATE)), patch.object(speech, "silero", return_value=MagicMock(is_speech_detected=lambda: True)):
            with patch.object(speech, "write_down", side_effect=[".", "Open YouTube."]) as wrote:
                self.ear.listen("Tumbri.")
                self.ear.finish()
                self.assertEqual(self.until("heard"), {"text": "Open YouTube."})
        self.assertEqual([call.args[1] for call in wrote.call_args_list], ["Tumbri.", ""])

    def test_a_failure_is_told_and_closes_the_microphone(self):
        with patch.object(speech, "silero", side_effect=OSError("no file")):
            self.ear.listen()
            self.assertIn("no file", self.until("problem")["text"])
        self.assertFalse(self.ear.busy())

    def test_the_text_never_comes_before_the_news_that_it_is_being_written(self):
        for _ in range(20):
            self.events.clear()
            self.ear.listen()
            self.ear.finish()
            self.until("heard")
            self.assertEqual([event for event, _ in self.events if event != "level"], ["listening", "hearing", "heard"])

    def test_a_cancelled_question_is_forgotten(self):
        self.ear.listen()
        self.ear.cancel()
        time.sleep(0.3)
        self.assertEqual([event for event, _ in self.events], ["listening", "cancelled"])
        self.assertFalse(self.ear.busy())


if __name__ == "__main__":
    unittest.main()
