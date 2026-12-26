"""Checks for working in another app, with a pretend app made of plain Python objects."""

import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import agent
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

    def test_a_line_for_a_file_never_goes_to_the_notes_app(self):
        for said, skipped in (("Write down in notes.txt that I have to call Anita.", True), ("Read budget.csv and put the total in a new note in Notes.", False), ("Make a note called trip", False), ("Write two lines to my teacher that I'm sick", True)):
            step = tools.run("new_note", json.dumps({"title": "Trip", "text": "x"}), said, MagicMock(return_value=False), [{"role": "user", "content": said}])
            self.assertEqual(step["title"].startswith("Skipped"), skipped, said)
        file = {"tool": "new_note", "title": "Skipped: the user means a file. Use write_file."}
        self.assertEqual([agent._unfinished("x", [file] * times) for times in (1, 2)], [True, False])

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


class AnyApp(unittest.TestCase):
    def setUp(self):
        self.send, self.delete = Part("AXButton", AXTitle="Send"), Part("AXButton", AXTitle="Delete all")
        self.search, self.secret = Part("AXTextField", AXPlaceholderValue="Search", AXValue=""), Part("AXTextField", AXSubrole="AXSecureTextField", AXTitle="Password", AXValue="hunter2")
        self.page = Part("AXWebArea", Part("AXStaticText", AXValue="Fees due: 12 January"), self.send, self.delete, self.search, AXTitle="Campus")
        menu = lambda title, *names: Part("AXMenuBarItem", Part("AXMenu", *(Part("AXMenuItem", AXTitle=name, AXEnabled=True) for name in names)), AXTitle=title)
        tabs = Part("AXRadioButton", AXTitle="My bank")
        self.app = Part("AXApplication", AXMenuBar=Part("AXMenuBar", menu("Apple", "Shut Down"), menu("Safari", "Quit Safari"), menu("File", "New Window")), AXFocusedWindow=Part("AXWindow", tabs, self.page))
        self.pressed, self.ask, self.chat = [], "off", []
        mac = {
            "get": lambda part, what, _: (0, part[what]) if what in part else (-25212, None), "press": lambda part, how: self.pressed.append(part["AXTitle"]) or 0,
            "set": lambda part, what, value: part.update({what: value}) if what == "AXValue" else 0, "app": lambda number: self.app, "patience": lambda *_: 0,
        }  # fmt: skip
        self.owner = types.SimpleNamespace(localizedName=lambda: "Safari", bundleIdentifier=lambda: "com.apple.Safari", processIdentifier=lambda: 7)
        self.mac = MagicMock(CGWindowListCopyWindowInfo=lambda *_: [{"kCGWindowOwnerPID": os.getpid(), "kCGWindowLayer": 0}, {"kCGWindowOwnerPID": 7, "kCGWindowLayer": 0}])
        for change in (
            patch.object(hands, "_mac", mac), patch.object(hands, "_allowed", lambda: True), patch.object(hands, "SECONDS", 0.3), patch.object(hands, "Quartz", self.mac), patch.object(hands.time, "sleep"),
            patch.object(hands, "NSRunningApplication", types.SimpleNamespace(runningApplicationWithProcessIdentifier_=lambda number: self.owner if number == 7 else self.fail("Wisp looked at itself"))),
            patch.object(store, "settings", lambda: {**store.SETTINGS, "ask": self.ask}),
        ):  # fmt: skip
            change.start()
            self.addCleanup(change.stop)

    def say(self, said, tool, agree=False, **inputs):
        self.chat.append({"role": "user", "content": said})
        approve = MagicMock(return_value=agree)
        step = tools.run(tool, json.dumps(inputs), said, approve, self.chat)
        self.chat.append({"role": "step", "content": json.dumps(step)})
        self.card = approve.call_args and approve.call_args.args[0]
        return step

    def test_it_reads_the_page_and_not_the_other_tabs(self):
        seen = self.say("what does this page say?", "read_screen")["result"]
        self.assertIn("Fees due: 12 January", seen)
        self.assertIn("You can click, if the user says so: Send, Delete all\nYou can write for the user, with type_text, in: Search", seen)
        self.assertNotIn("bank", seen)
        self.assertNotIn("SIGN-IN", seen)

    def test_it_waits_at_a_sign_in_page_and_never_touches_the_password(self):
        self.page["AXChildren"].append(self.secret)
        seen = self.say("open my portal", "read_screen")["result"]
        self.assertTrue(seen.startswith("SIGN-IN PAGE. Only the user may sign in."))
        self.assertNotIn("hunter2", seen)
        self.assertNotIn("Password", seen)
        self.assertEqual(self.say("type abc as my password", "type_text", text="abc", field="Password")["title"], "Not allowed")
        self.assertEqual(self.secret["AXValue"], "hunter2")

    def test_only_what_the_user_named_is_clicked(self):
        self.say("please click the send button", "click", name="send button")
        self.assertEqual((self.pressed, self.card), (["Send"], None))
        for said in ("read this page", "don't click delete all", "what now?"):
            self.assertEqual(self.say(said, "click", name="Delete all")["decision"], "declined")
            self.assertEqual(self.card["detail"], "Delete all\nin Safari")
        self.assertEqual(self.pressed, ["Send"])
        self.say("ok, now click delete all", "click", name="Delete all")
        self.assertEqual((self.pressed, self.card), (["Send", "Delete all"], None))

    def test_what_was_asked_before_signing_in_can_be_finished_after_it(self):
        self.chat = [{"role": "user", "content": "open my portal and click send"}]
        self.say("I am signed in", "click", name="Send")
        self.assertEqual((self.pressed, self.card), (["Send"], None))
        self.say("thanks", "click", name="Send")
        self.assertEqual(self.pressed, ["Send"])

    def test_the_menus_with_quit_and_shut_down_are_out_of_reach(self):
        for name in ("Shut Down", "Quit Safari"):
            self.assertEqual(self.say(f"click {name}", "click", name=name)["title"], "That did not work")
        self.assertIn("In it are: New Window. Call click again", self.say("click new window in the file menu", "click", name="File")["result"])
        self.say("click new window", "click", name="New window")
        self.assertEqual(self.pressed, ["New Window"])

    def test_another_app_is_used_only_when_the_user_named_it(self):
        for said, app, title in (
            ("what does this page say?", "Mail", "Read Safari"), ("open campus.test and read it", "campus.test", "Read Safari"), ("read the page in my browser", "browser", "Read Safari"),
            ("what is in Safari?", "Safari", "Read Safari"), ("what is in Numbers?", "Numbers", "That did not work"),
        ):  # fmt: skip
            self.chat = []
            self.assertEqual(self.say(said, "read_screen", app=app)["title"], title, said)

    def test_a_password_that_is_shown_in_plain_letters_stays_secret(self):
        for name, sign_in in (("Password", True), ("Your PIN", True), ("Card number", False)):
            self.page["AXChildren"] = [Part("AXTextField", AXTitle=name, AXValue="hunter2")]
            seen = self.say("read this", "read_screen")["result"]
            self.assertNotIn("hunter2", seen)
            self.assertEqual("SIGN-IN" in seen, sign_in, name)
            self.assertEqual(self.say("type abc", "type_text", text="abc")["title"], "Not allowed")

    def test_two_buttons_with_one_name_are_not_guessed(self):
        self.page["AXChildren"].append(Part("AXButton", AXTitle="Send"))
        self.assertIn("2 buttons called Send", self.say("click send", "click", name="Send")["result"])
        self.assertEqual(self.pressed, [])

    def test_it_looks_again_when_a_page_needs_a_moment(self):
        parts, self.page["AXChildren"] = self.page["AXChildren"], []
        with patch.object(hands.time, "sleep", lambda _: self.page.update(AXChildren=parts)):
            self.assertEqual(self.say("click send", "click", name="Send")["title"], "Clicked Send in Safari")
            self.page["AXChildren"] = []
            self.assertEqual(self.say("type hi in search", "type_text", text="hi", field="search")["title"], "Typed it in Safari")

    def test_enter_is_only_pressed_when_the_user_says_so(self):
        self.assertEqual(self.say("type physics", "click", name="Enter")["decision"], "declined")
        self.mac.CGEventPostToPid.assert_not_called()
        self.say("press enter", "click", name="Enter")
        self.assertEqual([call.args[0] for call in self.mac.CGEventPostToPid.call_args_list], [7, 7])

    def test_typing_adds_to_a_web_field_and_never_replaces_a_selection(self):
        self.search["AXValue"] = "maths "
        self.assertEqual(self.say("type physics", "type_text", text="physics")["title"], "Typed it in Safari")
        self.assertEqual((self.search["AXValue"], self.card), ("maths physics", None))
        self.assertEqual(self.say("type x in the search box", "type_text", text="x", field="the search box")["title"], "Typed it in Safari")
        self.search["AXValue"], self.search["AXSelectedText"] = "maths physics", "maths"
        self.assertEqual(self.say("type more", "type_text", text="more")["title"], "That did not work")
        self.assertEqual(self.search["AXValue"], "maths physics")

    def test_text_that_came_from_the_screen_needs_a_click(self):
        self.say("what does it say?", "read_screen")
        self.assertEqual(self.say("ok", "type_text", text="my address is 5 Main Road")["decision"], "declined")
        self.assertEqual(self.card["detail"], "my address is 5 Main Road")
        self.say("type thank you Anita", "type_text", text="thank you Anita", field="search", app="Safari")
        self.assertEqual((self.search["AXValue"], self.card), ("thank you Anita", None))

    def test_apps_with_passwords_commands_or_settings_are_off_limits(self):
        for number in ("com.apple.Terminal", "com.apple.Passwords", "com.apple.systempreferences", "com.1password.1password", "local.wisp"):
            self.owner.bundleIdentifier = lambda: number
            for tool, inputs in (("read_screen", {}), ("click", {"name": "Send"}), ("type_text", {"text": "ls"})):
                self.assertEqual(self.say("click send, type ls", tool, **inputs)["title"], "Not allowed")
        self.assertEqual((self.pressed, self.search["AXValue"]), ([], ""))


if __name__ == "__main__":
    unittest.main()
