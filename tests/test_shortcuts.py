"""Everyday requests that need no model. Run with: uv run python -m unittest discover tests"""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import actions
import agent
import shortcuts
import store


@patch.object(actions, "_apps", lambda: [Path(f"/Applications/{name}.app") for name in ("Google Chrome", "Notes", "System Settings")])
class Shortcuts(unittest.TestCase):
    def test_clear_requests(self):
        for asked, tool, inputs in (
            ("Open YouTube and search for lo-fi beats.", "open_website", {"site": "youtube", "search": "lo-fi beats", "browser": ""}),
            ("Hey, can you open Chrome, open YouTube and search up rain sounds?", "open_website", {"site": "youtube", "search": "rain sounds", "browser": "chrome"}),
            ("Search Google for train times, please.", "open_website", {"site": "google", "search": "train times", "browser": ""}),
            ("Play Yellow by Coldplay on YouTube", "open_website", {"site": "youtube", "search": "Yellow by Coldplay", "browser": ""}),
            ("open a new tab in safari and open youtube", "open_website", {"site": "youtube", "search": "", "browser": "safari"}),
            ("Open YouTube in a new tab.", "open_website", {"site": "youtube", "search": "", "browser": ""}),
            ("Open my official mail.", "open_mail", {"account": "official"}),
            ("open my personal email for me", "open_mail", {"account": "personal"}),
            ("Open the Notes app.", "open_app", {"name": "Notes"}),
            ("Open Chrome.", "open_app", {"name": "Google Chrome"}),
        ):
            self.assertEqual(shortcuts.understand(asked)[:2], (tool, inputs), asked)

    def test_everything_else_goes_to_the_model(self):
        for asked in ("Open my official mail and look for the invoice from Ravi.", "Open YouTube and search for lofi and then open my mail.", "Open the report I made yesterday.",
                      "Don't open YouTube.", "YouTube", "Why is Google so big?", "Open Chrome and Notes.", "Remind me to open YouTube.", "Find my notes in Google.",
                      "Open YouTube and play the first video.", "Open Spreadsheet", ""):  # fmt: skip
            self.assertIsNone(shortcuts.understand(asked), asked)

    def test_the_model_is_not_needed_unless_it_fails(self):
        model = MagicMock()
        with patch.object(store, "settings", lambda: dict(store.SETTINGS)), patch.object(actions.subprocess, "run") as opened:
            news = list(agent.answer(model, [{"role": "user", "content": "Open YouTube and search for rain."}], "talk", MagicMock(return_value=False), True))
        model.reply.assert_not_called()
        self.assertEqual(opened.call_args.args[0][-1], "https://www.youtube.com/results?search_query=rain")
        self.assertEqual(news[-1], ("text", "Here's rain on YouTube."))
        self.assertEqual(json.loads(news[0][1]["arguments"])["search"], "rain")


class Hello(unittest.TestCase):
    def test_hello_is_answered_at_once_without_the_model(self):
        with patch.object(store, "settings", lambda: {**store.SETTINGS, "call_me": "Asha"}):
            for said in ("Hey Wisp", "hey, wisp!", "Hi", "hello there", "Hey Whisper.", "Hey Wisp, are you there?", "hello again wisp"):
                pieces = list(agent.answer(None, [{"role": "user", "content": said}], "talk", None))
                self.assertEqual([kind for kind, _ in pieces], ["text"], said)
                self.assertRegex(pieces[0][1], "^(Hey|Hi) Asha", said)
        for said in ("hi, how are you?", "hello world in python", "hey wisp open notes", "say hello to Priya", "are you there"):
            self.assertNotEqual(shortcuts.about_wisp(said), "hello", said)


if __name__ == "__main__":
    unittest.main()
