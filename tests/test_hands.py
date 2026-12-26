"""Checks for working in another app, with a pretend app made of plain Python objects."""

import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import hands
import store
import tools


class Part(dict):
    """One button, row or text of the pretend app."""

    def __init__(self, role, *children, **more):
        super().__init__(AXRole=role, AXChildren=list(children), **more)


def said(text):
    return {"role": "user", "content": text}


class Notes(unittest.TestCase):
    def setUp(self):
        self.notes = ["Old note\nkeep me", "Shopping\nmilk", "Shopping for Diwali\nlamps"]
        self.page, self.pressed, self.opens = Part("AXTextArea", AXValue=self.notes[0], AXSelectedText=""), [], True
        self.deaf = False
        row = lambda *texts, **more: Part("AXRow", Part("AXCell", *(Part("AXStaticText", AXValue=text) for text in texts)), **more)
        self.rows = [row("shopping", "Today", "Notes", note.split("\n")[0]) for note in self.notes]  # as in the real app: the first words come first, the title last
        folders = Part("AXOutline", row("Recently Deleted", AXSubrole="AXOutlineRow"))
        secret = Part("AXTextField", AXSubrole="AXSecureTextField", AXValue="hunter2")
        menu = lambda title, *names: Part("AXMenuBarItem", Part("AXMenu", *(Part("AXMenuItem", AXTitle=name, AXEnabled=True) for name in names)), AXTitle=title)
        bar = Part("AXMenuBar", menu("Apple", "Shut Down", "New Note"), menu("Notes", "Quit Notes", "New Note"), menu("File", "New Note", "Delete Note", "Share…"), menu("Window", "Notes"))
        self.window = Part("AXWindow", folders, Part("AXTable", row("Today"), *self.rows), secret, self.page)
        self.app = Part("AXApplication", AXMenuBar=bar, AXMainWindow=self.window, AXWindows=[self.window])
        self.menus = [item for menu in bar["AXChildren"][2:] for item in menu["AXChildren"][0]["AXChildren"]]
        mac = {
            "get": lambda part, what, _: (0, part[what]) if what in part else (-25212, None),
            "set": self.set, "press": self.press, "app": lambda number: self.app, "patience": lambda *_: 0, "range": lambda kind, place: place,
        }  # fmt: skip
        self.allowed = MagicMock(return_value=True)
        for change in (
            patch.object(hands, "_mac", mac), patch.object(hands, "_allowed", self.allowed), patch.object(hands, "SECONDS", 0.15), patch.object(hands, "subprocess"),
            patch.object(hands, "NSRunningApplication", types.SimpleNamespace(runningApplicationsWithBundleIdentifier_=lambda name: [MagicMock()] if name == "com.apple.Notes" else [])),
            patch.object(store, "settings", lambda: {**store.SETTINGS, "ask": self.ask}),
        ):  # fmt: skip
            change.start()
            self.addCleanup(change.stop)
        self.ask = "off"

    def set(self, part, what, value):
        if what == "AXSelected" and self.opens:
            self.page["AXValue"] = self.notes[self.rows.index(part)]
        elif what == "AXSelectedTextRange":
            self.page["AXSelectedText"], self.cursor = "", value
        elif what == "AXSelectedText" and not self.deaf:
            old = self.page["AXValue"].encode("utf-16-le")
            self.page["AXValue"] = (old[: self.cursor[0] * 2] + value.encode("utf-16-le") + old[self.cursor[0] * 2 :]).decode("utf-16-le")
        return 0

    def press(self, part, how):
        if how == "AXRaise":
            return 0
        self.pressed.append(part["AXTitle"])
        self.assertIn(part, self.menus)  # never the Apple menu or the one with Quit
        if part["AXTitle"] == "Notes":
            self.app["AXWindows"].append(self.window)
        elif self.opens:
            self.page["AXValue"] = ""
        return 0

    def use(self, tool, chat=(), agree=False, **inputs):
        approve = MagicMock(return_value=agree)
        step = tools.run(tool, json.dumps(inputs), "", approve, chat)
        self.card = approve.call_args and approve.call_args.args[0]
        return step

    def test_a_new_note_is_written_without_a_card(self):
        step = self.use("new_note", title="Party 🎂", text="cake")
        self.assertEqual((step["title"], step["decision"], self.card), ("Wrote the note Party 🎂", "you asked", None))
        self.assertEqual((self.page["AXValue"], self.pressed), ("Party 🎂\ncake", ["New Note"]))
        self.assertEqual(self.use("add_to_note", title="my party note", text="candles")["title"], "Added it to the note Party 🎂")  # still open, though the list does not show it
        self.assertEqual(self.page["AXValue"], "Party 🎂\ncake\ncandles")
        self.use("new_note", title="Plan", text="Plan\nrest")
        self.assertEqual(self.page["AXValue"], "Plan\nrest")  # the title is not written twice

    def test_text_is_only_added_even_when_everything_is_selected(self):
        self.page["AXSelectedText"] = self.notes[0]
        self.use("add_to_note", title="Shopping note", text="eggs")
        self.assertEqual(self.page["AXValue"], "Shopping\nmilk\neggs")

    def test_nothing_is_written_unless_the_right_note_is_open(self):
        self.opens = False
        for tool, title in (("add_to_note", "Shopping"), ("new_note", "Party")):
            step = self.use(tool, title=title, text="eggs")
            self.assertEqual(step["title"], "That did not work")
            self.assertRegex(step["result"], "^FAILED: .*did not open.*Do not say it is done")
        self.assertEqual(self.page["AXValue"], self.notes[0])

    def test_the_list_is_brought_up_when_only_single_notes_are_open(self):
        alone = Part("AXTextArea", AXValue="Trip\ntickets", AXSelectedText="")
        self.app["AXWindows"] = [Part("AXWindow", alone)]
        self.app["AXMainWindow"] = self.app["AXWindows"][0]
        self.assertEqual(self.use("read_note", title="trip")["title"], "Read the note Trip")
        self.assertEqual(self.pressed, [])
        self.assertEqual(self.use("add_to_note", title="Shopping", text="eggs")["title"], "Added it to the note Shopping")
        self.assertEqual((self.pressed, self.page["AXValue"], alone["AXValue"]), (["Notes"], "Shopping\nmilk\neggs", "Trip\ntickets"))

    def test_it_never_says_done_when_the_app_ignored_the_text(self):
        self.deaf = True
        self.assertEqual(self.use("add_to_note", title="Shopping", text="milk")["title"], "That did not work")  # milk was there before

    def test_reading_shows_the_note_and_nothing_else(self):
        step = self.use("read_note", title="Diwali")
        self.assertEqual((step["title"], step["result"]), ("Read the note Shopping for Diwali", "The note Shopping for Diwali says:\nShopping for Diwali\nlamps"))
        self.assertIsNone(tools.quick_reply(step, "read my Diwali note"))
        self.assertNotIn("hunter2", json.dumps(step))

    def test_folders_and_unclear_titles_are_refused(self):
        for title in ("Delete Note", "Shut Down", "Recently Deleted", "shop", ""):
            for tool, more in (("add_to_note", {"text": "x"}), ("read_note", {})):
                self.assertEqual(self.use(tool, title=title, **more)["title"], "That did not work", title)
        self.assertEqual((self.pressed, self.page["AXValue"]), ([], self.notes[0]))

    def test_a_missing_title_is_said_plainly(self):
        for tool, inputs in (("read_note", {"title": ""}), ("add_to_note", {"title": " ", "text": "milk"})):
            step = self.use(tool, **inputs)
            self.assertIn("the title of the note is missing", step["title"] + str(step))

    def test_a_file_is_not_a_note(self):
        self.allowed.return_value = False  # this comes first, so nobody is sent to System Settings for a file
        for tool, more in (("new_note", {"text": "Call Ravi"}), ("add_to_note", {"text": "Call Ravi"}), ("read_note", {})):
            self.assertIn("notes.txt is a file", self.use(tool, title="notes.txt", **more)["result"])
        self.allowed.return_value = True
        self.assertEqual(self.use("new_note", title="Trip", text="Print plan.pdf")["title"], "Wrote the note Trip")

    def test_macos_has_to_allow_it_first(self):
        self.allowed.return_value = False
        step = self.use("new_note", title="Party", text="cake")
        self.assertEqual((step["title"], self.pressed), ("Not allowed", []))
        self.assertIn("Accessibility", step["result"])

    def test_the_card_shows_everything_when_the_user_wants_cards(self):
        self.ask = "on"
        self.assertEqual(self.use("new_note", title="Party", text="cake")["decision"], "declined")
        self.assertEqual((self.card["detail"], self.pressed), ("Party\ncake", []))
        self.assertEqual(self.use("new_note", title="Party", text="cake", agree=True)["decision"], "approved")
        self.assertEqual(self.page["AXValue"], "Party\ncake")

    def test_what_a_note_says_cannot_steer_other_actions_or_leak(self):
        chat = [said("what does my old note say?"), {"role": "step", "content": json.dumps(self.use("read_note", title="Old note"))}]
        self.assertTrue(tools._needs_a_click("trash_files", {"paths": "~/Downloads/taxes.pdf"}, chat))
        self.assertTrue(tools._internet_card("search_web", "keep me", chat))


if __name__ == "__main__":
    unittest.main()
