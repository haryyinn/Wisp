"""Closing apps and noticing unused ones, with pretend apps. Run with: uv run python -m unittest discover tests"""

import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import agent
import apps
import safety
import shortcuts
import store
import tools


class App:
    """Stands in for an open app."""

    def __init__(self, name, file=None, front=False, unsaved=False):
        self.name, self.file, self.front, self.unsaved, self.open = name, file or name, front, unsaved, True

    def localizedName(self):
        return self.name

    def bundleURL(self):
        return types.SimpleNamespace(lastPathComponent=lambda: f"{self.file}.app", path=lambda: f"/Applications/{self.file}.app")

    def bundleIdentifier(self):
        return "com.apple.Safari" if self.name == "Safari" else "test"

    def isActive(self):
        return self.front

    def terminate(self):
        self.open = self.unsaved


class Closing(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.apps = [App("Google Chrome"), App("Safari"), App("Notes", front=True), App("Code", "Visual Studio Code"), App("Preview", unsaved=True), App("Claude"), App("Spotify")]
        self.playing = []
        for change in (
            patch.object(store, "DATABASE", Path(folder.name) / "data" / "test.db"),
            patch.object(safety, "CONFIG", Path(folder.name) / "config.json"),
            patch.object(apps, "_open", lambda: [app for app in self.apps if app.open]),
            patch.object(apps, "_alive", lambda app: app.open),
            patch.object(apps, "_playing", lambda: self.playing),
            patch.object(apps, "SECONDS", 0),
            patch.object(apps, "_started", datetime.now() - timedelta(days=5)),
        ):
            change.start()
            self.addCleanup(change.stop)
        store.setup()
        self.cards = []

    def say(self, *said, names, agree=False):
        chat = [{"role": "user", "content": words} for words in said]
        return tools.run("close_app", json.dumps({"names": names}), said[-1], lambda card: self.cards.append(card) or agree, chat)

    def closed(self):
        return [app.name for app in self.apps if not app.open]

    def used(self, **hours):
        for app in self.apps:
            store.save_app_used(app.name, (datetime.now() - timedelta(hours=hours.get(app.name, 0))).isoformat())

    def test_the_named_app_closes_at_once_and_no_other(self):
        self.assertEqual(self.say("Close Chrome", names="Chrome")["title"], "Closed Google Chrome")
        self.assertEqual(self.say("quit vs code and spotify", names="VS Code\nSpotify")["title"], "Closed Code and Spotify")
        self.assertEqual((self.closed(), self.cards), (["Google Chrome", "Code", "Spotify"], []))

    def test_an_app_the_user_did_not_name_needs_a_click(self):
        for said, names in (("Close Safari", "Notes"), ("Close Safari", "Safari\nNotes"), ("Don't close Notes, please", "Notes"), ("What's the time?", "Safari"), ("Close Safari", "all"), ("Close Safari", "unused")):
            before = len(self.cards)
            self.used(Spotify=5)
            self.say(said, names=names)
            self.assertEqual(len(self.cards), before + 1, (said, names))
        self.assertEqual(self.closed(), [])

    def test_an_app_with_unsaved_work_is_never_forced(self):
        self.assertEqual(self.say("Close Preview", names="Preview")["title"], "Preview is still open and may be asking you to save something")
        self.assertEqual(self.closed(), [])

    def test_all_apps_except_some(self):
        step = self.say("Close all apps except Safari and Notes", names="all except Safari and Notes")
        self.assertEqual(self.closed(), ["Google Chrome", "Code", "Spotify"])
        self.assertIn("Left open, as chosen in Settings: Claude", step["result"])

    def test_wisp_the_finder_and_apps_that_are_not_open_are_refused(self):
        for name, says in (("Wisp", "go to sleep"), ("Finder", "stays open"), ("YouTube", "no open app is called YouTube. Open now: Google Chrome")):
            self.assertIn(says, self.say(f"close {name}", names=name)["result"])
        self.assertEqual(self.closed(), [])

    def test_unused_leaves_out_what_plays_what_is_in_front_and_what_the_user_keeps(self):
        self.used(Spotify=30, Safari=30, Notes=30, Claude=30, Code=30)
        self.playing = ["/Applications/Spotify.app/Contents/MacOS/Spotify", "/System/Library/Frameworks/WebKit.framework/com.apple.WebKit.GPU"]
        self.assertEqual([app.name for app, _ in apps.unused(24)], ["Code"])
        self.say("close the apps I'm not using", names="unused")
        self.assertEqual((self.closed(), self.cards), (["Code"], []))

    def test_it_does_not_guess_about_the_time_before_it_was_open(self):
        self.used(Spotify=30)
        with patch.object(apps, "_started", datetime.now() - timedelta(minutes=10)):
            self.assertIn("cannot tell", self.say("close unused apps", names="unused")["result"])
            self.assertEqual(len(apps.unused(24)), 1)  # the briefing only offers, and says when it last saw the app
        self.assertEqual(self.closed(), [])

    def test_an_app_that_was_never_seen_counts_from_now(self):
        store.save_app_used("Safari", "2026-01-01T10:00:00")
        apps.notice()
        self.assertEqual([app.name for app, _ in apps.unused(1)], ["Safari"])
        self.assertEqual(set(store.apps_used()), {app.name for app in self.apps})

    def test_clear_requests_need_no_model(self):
        for said, closed, answer in (("Hey Wisp, close Chrome, please.", ["Google Chrome"], "Closed Google Chrome."), ("Quit Safari and Spotify", ["Google Chrome", "Safari", "Spotify"], "Closed Safari and Spotify."),
                                     ("close preview", ["Google Chrome", "Safari", "Spotify"], "Preview is still open and may be asking you to save something.")):  # fmt: skip
            model = MagicMock()
            news = list(agent.answer(model, [{"role": "user", "content": said}], "talk", MagicMock(return_value=False), True))
            model.reply.assert_not_called()
            self.assertEqual((self.closed(), news[-1]), (closed, ("text", answer)))
        for said, answer in (("Is Safari running?", "No, Safari isn't open."), ("is spotify open", None), ("Which apps are open right now?", "Open now: Notes, Code, Preview and Claude."), ("Is Claude open?", "Yes, Claude is open.")):
            with patch.object(shortcuts.actions, "_apps", lambda: [Path("/Applications/Safari.app")]):
                news = list(agent.answer(MagicMock(), [{"role": "user", "content": said}], "talk", None)) if answer else shortcuts.understand(said)
            self.assertEqual(news and news[-1][1], answer)
        for said in ("Close the apps that I haven't used in a while.", "My Mac is slow. Close the apps that I haven't used in a while.", "Too many things are open. Close what I don't use", "close all unused apps"):
            self.assertEqual(shortcuts.understand(said), ("close_app", {"names": "unused"}, None), said)
        for said in ("Don't close the apps I'm not using", "close the apps I'm using", "close this tab", "close the window", "close YouTube", "close all apps", "Don't close Notes", "close Notes and then open Safari", "close my report"):
            self.assertIsNone(shortcuts.understand(said), said)


if __name__ == "__main__":
    unittest.main()
