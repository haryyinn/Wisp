"""Checks that websites and mail open at exactly the address shown, and with "Ask me before every action" only after a click."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import actions
import store
import tools


class Opening(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for change in (patch.object(store, "DATABASE", Path(folder.name) / "data" / "test.db"), patch.object(actions.subprocess, "run")):
            self.opened = change.start()  # the last one stands in for the Mac's "open"
            self.addCleanup(change.stop)
        store.setup()
        store.save_setting("ask", "on")

    def ask(self, tool, answer=True, **inputs):
        self.cards = []
        return tools.run(tool, json.dumps(inputs), inputs.get("question", ""), lambda card: self.cards.append(card) or answer)

    def address(self, tool, **inputs):
        """The address on the card, after checking that exactly this one was opened."""
        step = self.ask(tool, **inputs)
        self.assertEqual(step["decision"], "approved", step["result"])
        self.assertEqual(self.opened.call_args.args[0][-1], self.cards[0]["detail"])
        return self.cards[0]["detail"]

    def test_websites_open_already_searched(self):
        for site, search, address in (
            ("youtube", "lofi & rain", "https://www.youtube.com/results?search_query=lofi+%26+rain"),
            ("https://www.YouTube.com/", "", "https://www.youtube.com/"),
            ("Google Maps", "marina beach", "https://www.google.com/maps/search/?api=1&query=marina+beach"),
            ("bbc.co.uk/news", "", "https://bbc.co.uk/news"),
            ("bbc.co.uk", "cricket", "https://www.google.com/search?q=site%3Abbc.co.uk+cricket"),
            ("my bank", "", "https://www.google.com/search?q=my+bank"),  # never a guessed address
        ):
            self.assertEqual(self.address("open_website", site=site, search=search, browser=""), address)

    def test_nothing_opens_without_a_click(self):
        self.assertEqual(self.ask("open_website", False, site="youtube", search="x", browser="")["decision"], "declined")
        self.assertEqual(self.ask("open_mail", False, account="official", search="x", browser="")["decision"], "declined")
        self.opened.assert_not_called()

    def test_only_ordinary_addresses(self):
        for site in ("file:///etc/passwd.txt", "javascript:alert(1).com", "https://user:secret@example.com", "x-apple.systempreferences:a", "ssh://a.b"):
            self.assertEqual(self.ask("open_website", site=site, search="", browser="")["decision"], "refused", site)
        self.opened.assert_not_called()

    def test_the_browser_the_user_wants(self):
        self.address("open_website", site="google", search="", browser="")
        self.assertEqual(self.opened.call_args.args[0][:-1], ["open"])
        store.save_setting("browser", "safari")
        self.address("open_website", site="google", search="", browser="nothing")
        self.assertEqual(self.opened.call_args.args[0][:-1], ["open", "-a", "Safari"])
        self.address("open_website", site="google", search="", browser="Chrome")
        self.assertEqual(self.opened.call_args.args[0][:-1], ["open", "-a", "Google Chrome"])

    def test_a_big_job_goes_to_the_one_the_user_likes(self):
        plan = "Make me a study plan for physics & maths"
        with patch.object(actions, "installed", lambda name: None):
            step = self.ask("ask_chatgpt", question=plan, which="")
            self.assertEqual((step["title"], self.cards[0]["detail"]), ("Asked ChatGPT", plan))
            self.assertEqual(self.opened.call_args.args[0], ["open", "https://chatgpt.com/?q=Make%20me%20a%20study%20plan%20for%20physics%20%26%20maths"])
            self.ask("ask_chatgpt", question="An essay", which="Claude")
            self.ask("ask_chatgpt", question="Another essay", which="")  # it remembers what they use
            self.assertEqual(self.opened.call_args.args[0], ["open", "https://claude.ai/new?q=Another%20essay"])
        with patch.object(actions, "installed", lambda name: name):
            self.ask("ask_chatgpt", question="An essay", which="")
            self.assertEqual(self.opened.call_args.args[0], ["open", "claude://claude.ai/new?q=An%20essay"])
        self.opened.reset_mock()
        self.assertTrue(self.ask("ask_chatgpt", question="three ideas for a present", which="")["title"].startswith("Skipped"))
        store.save_setting("internet", "off")
        self.assertEqual(self.ask("ask_chatgpt", question="An essay", which="")["title"], "Not allowed")
        self.opened.assert_not_called()

    def test_settings_keeps_only_known_choices(self):
        import main

        for given, kept in (("claude", "claude"), ("evil.example", "claude"), ("chatgpt", "chatgpt")):
            main.Api.change_browsing(None, {"helper": given})
            self.assertEqual(store.settings()["helper"], kept)

    def test_typing_on_the_open_page_does_not_open_another_one(self):
        for question, skipped in (("type physics in the search box and press enter", True), ("click results", True), ("open google and type physics", False), ("press play on youtube.com", False)):
            step = tools.run("open_website", json.dumps({"site": "google", "search": "physics", "browser": ""}), question, lambda card: True)
            self.assertEqual(step["title"].startswith("Skipped"), skipped, question)

    def test_mail_opens_in_the_right_account(self):
        self.assertEqual(self.address("open_mail", account="official", search="from:priya invoice", browser=""), "https://mail.google.com/mail/u/0/#search/from%3Apriya+invoice")
        self.assertIn("Settings has no address", self.cards[0]["note"])
        store.save_setting("official_mail", "me@work.example")
        self.assertEqual(self.address("open_mail", account="official", search="invoice", browser=""), "https://mail.google.com/mail/u/?authuser=me%40work.example#search/invoice")
        store.save_setting("official_mail_in", "outlook")
        self.assertEqual(self.address("open_mail", account="official", search="invoice", browser=""), "https://outlook.office.com/mail/")
        self.assertIn("type this into its search box: invoice", self.ask("open_mail", account="official", search="invoice", browser="")["result"])

    def test_if_one_mail_address_is_missing_the_other_is_used_and_the_card_says_so(self):
        store.save_setting("official_mail", "me@work.example")
        self.assertIn("me%40work.example", self.address("open_mail", account="personal", search="", browser=""))
        self.assertIn("no address for your personal mail, so this is your official mail", self.cards[0]["note"])

    def test_one_card_is_enough_for_a_browser_and_a_website(self):
        cards = []
        ask = lambda question: tools.run("open_app", '{"name": "Google Chrome"}', question, lambda card: cards.append(card) or True)
        self.assertIn("open_website", ask("open chrome, open youtube and search lofi")["result"])
        self.assertEqual(cards, [])
        with patch.object(actions, "APP_FOLDERS", [Path("/Applications")]):
            ask("open google chrome")
        self.assertEqual(len(cards), 1)

    def test_with_the_internet_off_nothing_is_offered_or_opened(self):
        store.save_setting("internet", "off")
        self.assertFalse(set(tools.ONLINE) & {tool["function"]["name"] for tool in tools.available()})
        self.assertEqual(self.ask("open_website", site="google", search="", browser="")["title"], "Not allowed")
        self.opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
