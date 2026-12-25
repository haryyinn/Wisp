"""Remembering things across chats. Run with: uv run python -m unittest discover tests"""

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import agent
import safety
import store
import tools


class Memory(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for change in (
            patch.object(store, "DATABASE", Path(folder.name) / "data" / "test.db"),
            patch.object(safety, "CONFIG", Path(folder.name) / "config.json"),
        ):
            change.start()
            self.addCleanup(change.stop)
        store.setup()

    def chat(self, *messages):
        chat = store.new_chat(messages[0])
        for number, text in enumerate(messages):
            store.add_message(chat, "assistant" if number % 2 else "user", text)
        return chat

    def recall(self, question, *earlier):
        step = tools.recall(question, [{"content": text} for text in (*earlier, question)])
        return step["result"] if step else ""

    def test_finds_what_was_said_in_another_chat(self):
        self.chat("My supplier is called Northline and I ordered 52 jackets.", "Okay.")
        self.chat("What is the capital of Australia?", "Canberra.")
        self.assertIn("Northline", self.recall("What is my supplier called?"))
        self.assertIn("Northline", self.recall("how many JACKET orders did I make"))
        self.assertNotIn("Canberra", self.recall("What is my supplier called?"))

    def test_finds_replies_too_and_shows_the_question(self):
        self.chat("Suggest a name for my shop", "How about Copper Lantern?")
        self.assertIn("Suggest a name", self.recall("Was it copper something?"))

    def test_small_talk_and_new_subjects_recall_nothing(self):
        self.chat("My supplier is called Northline", "Okay.")
        for question in ("hello", "thanks!", "What did you say?", "Explain photosynthesis", "???", ""):
            self.assertEqual(self.recall(question), "", question)

    def test_one_shared_word_in_a_long_question_is_not_enough(self):
        self.chat("The blue jacket sold out", "Noted.")
        self.assertEqual(self.recall("Compare Python generators, iterators, decorators, closures, blue green deployments"), "")

    def test_the_later_of_two_facts_comes_last(self):
        self.chat("My supplier is Northline", "Okay.")
        self.chat("My supplier is now Southgate", "Okay.")
        found = self.recall("Who is my supplier?")
        self.assertLess(found.index("Northline"), found.index("Southgate"))

    def test_does_not_repeat_what_this_chat_already_shows(self):
        self.chat("My supplier is called Northline", "Okay.")
        self.assertEqual(self.recall("Who is my supplier?", "My supplier is called Northline"), "")

    def test_opening_a_file_does_not_wait_for_memory(self):
        self.chat("My jackets list is long", "Okay.")
        self.assertEqual(self.recall("Open my jackets list"), "")

    def test_a_deleted_chat_is_forgotten(self):
        store.delete_chat(self.chat("My supplier is called Northline", "Okay."))
        self.assertEqual(self.recall("What is my supplier called?"), "")
        self.assertEqual(store._run("SELECT count(*) FROM spoken")[0], [(0,)])

    def test_what_a_tool_read_is_not_remembered(self):
        chat = self.chat("Read my notes", "Done.")
        store.add_message(chat, "step", json.dumps({"result": "the password is swordfish"}))
        self.assertEqual(self.recall("what is the swordfish password"), "")

    def test_chats_from_before_this_feature_are_included(self):
        self.chat("My supplier is called Northline", "Okay.")
        with sqlite3.connect(store.DATABASE) as db:
            db.executescript("DROP TABLE spoken; DROP TRIGGER message_spoken; DROP TRIGGER message_forgotten;")
        store.setup()
        store.setup()  # starting twice must not add them twice
        self.assertEqual(store._run("SELECT count(*) FROM spoken")[0], [(2,)])
        self.assertIn("Northline", self.recall("What is my supplier called?"))

    def test_odd_text_is_only_ever_text(self):
        self.chat("என் சப்ளையர் பெயர் நார்த்லைன்", "சரி.")
        self.assertIn("நார்த்லைன்", self.recall("சப்ளையர் யார்?"))
        for question in ('"" OR NEAR(', "text:* AND ^x", "'; DROP TABLE messages; --", "a\0b -- */ {x}"):
            self.recall(question)
        self.assertEqual(len(store.list_chats()), 1)

    def test_stays_small_even_with_long_messages(self):
        for number in range(30):
            self.chat(f"jacket plan {number} " + "சட்டை " * 900, "word " * 900)
        self.assertLess(len(self.recall("jacket plan").encode()), tools.MAX_RECALL + 300)

    def test_the_model_can_look_for_itself(self):
        self.chat("My supplier is called Northline", "Okay.")
        step = tools.run("search_chats", '{"words": "supplier"}', "who?", None)
        self.assertIn("Northline", step["result"])
        self.assertIn("Northline", tools.run("search_chats", "{}", "what did we talk about?", None)["result"])
        self.assertIn("Nothing", tools.run("search_chats", '{"words": "zebra"}', "who?", None)["result"])
        self.chat("Where is my zebra?")  # the question being answered is not a memory
        self.assertIn("Nothing", tools.run("search_chats", '{"words": "zebra"}', "Where is my zebra?", None)["result"])

    def test_the_model_sees_it_before_answering_and_it_is_saved_like_any_step(self):
        self.chat("My supplier is called Northline", "Okay.")
        model = MagicMock()
        model.reply.return_value = [("text", "Northline.")]
        saved = [{"role": "user", "content": "What is my supplier called?"}]
        news = list(agent.answer(model, saved, "quick", None))
        self.assertEqual([kind for kind, _ in news], ["step", "text"])
        sent = model.reply.call_args.args[0]
        self.assertEqual([message["role"] for message in sent], ["system", "user", "assistant", "tool"])
        self.assertIn("Northline", sent[-1]["content"])

        later = [*saved, {"role": "step", "content": json.dumps(news[0][1])}, {"role": "assistant", "content": "Northline."}]
        again = agent._conversation([*later, {"role": "user", "content": "Thanks"}])
        self.assertEqual(again[:4], sent)  # unchanged, so the model does not have to read it twice


if __name__ == "__main__":
    unittest.main()
