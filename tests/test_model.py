"""Getting the model ready, without loading it. Run with: uv run python -m unittest discover tests"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import model

INSTRUCTIONS = {"role": "system", "content": "Be brief."}


class Resting(unittest.TestCase):
    """The memory goes back after a minute, or after 10 seconds when other apps need it, but never during a reply."""

    def rested(self, seconds, memory_is_short=False, busy=False, talking=False):
        with patch.object(model, "_memory_is_short", return_value=memory_is_short), patch.object(model.Model, "_unload") as unload, patch.object(model.threading, "Thread"):
            resting = model.Model(MagicMock())
            resting.process, resting.last_used = MagicMock(), model.time.time() - seconds
            resting.talking = talking
            if busy:
                resting.lock.acquire()
            resting._rest()
        return unload.called

    def test_it_rests_sooner_when_memory_is_short(self):
        self.assertEqual([self.rested(5), self.rested(30), self.rested(61)], [False, False, True])
        self.assertEqual([self.rested(5, True), self.rested(30, True)], [False, True])
        self.assertEqual([self.rested(500, busy=True), self.rested(500, True, busy=True)], [False, False])
        self.assertEqual([self.rested(30, True, talking=True), self.rested(61, True, talking=True)], [False, True])  # between two turns of a conversation


class SavedInstructions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        for change in (
            patch.object(model, "DATA", self.data),
            patch.object(model, "PID_FILE", self.data / "model.pid"),
            patch.object(model, "LOG_FILE", self.data / "model.log"),
            patch.object(model.threading, "Thread"),
        ):
            change.start()
            self.addCleanup(change.stop)
        self.model = model.Model(MagicMock())
        self.model._stream = MagicMock(side_effect=lambda *_, **__: iter([("text", "x")]))
        self.works = True
        self.model._saved_state = MagicMock(side_effect=self.server)
        model.LOG_FILE.write_text("all well")

    def server(self, action, name):
        if action == "save":
            (self.data / name).write_text("state")
        return self.works

    def read(self, instructions=INSTRUCTIONS, tools=(), setup=("server 1",)):
        self.model._stream.reset_mock()
        self.model._read_instructions(instructions, tools, setup)
        return self.model._stream.called, len(list(self.data.glob("*.ready")))

    def test_read_once_then_loaded(self):
        self.assertEqual(self.read(), (True, 1))
        self.assertEqual(self.read(), (False, 1))

    def test_any_change_reads_again_and_keeps_one_file(self):
        self.read()
        self.assertEqual(self.read({"role": "system", "content": "A new day."}), (True, 1))
        self.assertEqual(self.read(tools=[{"name": "new tool"}]), (True, 1))
        self.assertEqual(self.read(setup=("server 2",)), (True, 1))

    def test_a_damaged_file_is_replaced(self):
        self.read()
        self.works = False
        self.assertEqual(self.read(), (True, 0))  # nothing half-written is left behind
        self.works = True
        self.assertEqual(self.read(), (True, 1))

    def test_stopping_halfway_saves_nothing(self):
        self.model._stream.side_effect = lambda *_, **__: self.model.cancelled.set() or iter(())
        self.assertEqual(self.read(), (True, 0))

    def test_waking_never_waits_for_an_answer(self):
        self.model._start = MagicMock()
        with self.model.lock:
            self.model.wake([INSTRUCTIONS], ())
        self.model._start.assert_not_called()
        self.model.wake([INSTRUCTIONS, {}], ())
        self.model._start.assert_called_once()
        self.assertFalse(self.model.lock.locked())

    def answers(self, *attempts):
        """Ask once, with the model behaving like this on each attempt. Returns what was shown, any problem, and the number of starts."""
        def stream(*_, **__):
            for piece in next(tries):
                if isinstance(piece, Exception):
                    raise piece
                yield piece

        tries, shown = iter(attempts), []
        self.model._stream, self.model._start, self.model._unload = stream, MagicMock(), MagicMock()
        try:
            shown.extend(piece for piece in self.model.reply([INSTRUCTIONS], "quick"))
            problem = ""
        except model.ModelError as error:
            problem = str(error)
        self.assertFalse(self.model.lock.locked())
        return shown, problem, self.model._start.call_count, self.model._unload.call_count

    def test_a_broken_model_is_restarted_and_asked_again_once(self):
        broken, hello = model.ModelError("It stopped."), ("text", "Hello")
        self.assertEqual(self.answers([broken], [hello]), ([hello], "", 2, 1))
        self.assertEqual(self.answers([("thinking", ""), ConnectionResetError()], [hello])[1:], ("", 2, 1))
        self.assertEqual(self.answers([broken], [broken]), ([], "It stopped.", 2, 2))

    def test_an_answer_that_has_begun_is_not_started_again(self):
        self.assertEqual(self.answers([("text", "Hel"), model.ModelError("It stopped.")])[1:], ("It stopped.", 1, 1))

    def test_running_out_of_memory_is_explained(self):
        model.LOG_FILE.write_text("E error: Insufficient Memory (00000008:kIOGPU)")
        broken = [model.ModelError("It stopped.")]
        self.assertIn("ran out of memory", self.answers(broken, broken)[1])

    def test_a_question_before_the_model_is_here_gets_a_plain_answer(self):
        with patch.object(model, "MODEL_FILE", Path("/nowhere/model.gguf")), patch.object(model, "LOG_FILE", Path("/nowhere/model.log")):
            self.assertIn("not on this Mac yet", self.model._explain(model.ModelError("The language model is not on this Mac yet")))

    def test_stopping_is_not_a_problem(self):
        self.model.cancelled.set()
        self.assertEqual(self.answers([ConnectionResetError()]), ([], "", 1, 0))

    def test_a_request_written_as_an_answer_is_asked_for_again_as_a_real_one(self):
        def reply(*deltas):
            choices = [{"delta": delta} for delta in deltas] + [{"delta": {}, "finish_reason": "stop"}]
            return MagicMock(status=200, __iter__=lambda _: iter(b"data: " + json.dumps({"choices": [choice]}).encode() for choice in choices))

        def ask(*replies):
            with patch.object(model.http.client, "HTTPConnection") as connection:
                connection.return_value.getresponse.side_effect = replies
                shown = list(self.model._stream([INSTRUCTIONS], "talk", [{"function": {"name": "add_task"}}, {"function": {"name": "draw"}}]))
                return shown, [json.loads(call.args[2])["tool_choice"] for call in connection.return_value.request.call_args_list]

        del self.model._stream  # the real one
        self.model.port, self.model.key = 1, "k"
        words = lambda *parts: reply(*({"content": part} for part in parts))
        call = {"name": "add_task", "arguments": '{"title": "Rent"}'}
        for wrong in (("add", "_task", '(title="Rent")'), ("add_task{", "title:Rent}"), ("call:add_task(",)):
            self.assertEqual(ask(words(*wrong), reply({"tool_calls": [{"function": call}]})), ([("tool", call)], ["auto", "required"]))
        self.assertEqual(ask(words("draw", " a line", " (thin)")), ([("text", "draw a line"), ("text", " (thin)")], ["auto"]))
        self.assertEqual(ask(words("Hi.")), ([("text", "Hi.")], ["auto"]))

    def test_new_instructions_are_read_without_loading_again(self):
        def load(_):
            self.model.process = MagicMock(**{"poll.return_value": None})

        with patch.object(self.model, "_load", side_effect=load) as loaded, patch.object(self.model, "_read_instructions") as read:
            self.model.wake([INSTRUCTIONS, {}], ())
            self.model.wake([INSTRUCTIONS, {}], ())
            self.assertEqual((loaded.call_count, read.call_count), (1, 1))
            self.model.wake([{"role": "system", "content": "Be funny."}, {}], ())
            self.assertEqual((loaded.call_count, read.call_count), (1, 2))
            self.model.process = None  # it fell asleep
            self.model.wake([INSTRUCTIONS, {}], ())
            self.assertEqual((loaded.call_count, read.call_count), (2, 3))


if __name__ == "__main__":
    unittest.main()
