"""Taking part in the test: the consent, the record, signing in and the locked file. Run with: uv run python -m unittest discover tests"""

import base64
import csv
import hashlib
import io
import json
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlencode, urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "app"), str(ROOT)]

import agent
import main
import read_records
import record
import safety
import signin
import store
import tools

YES = {"adult": True, "record": True, "training": False}
RAVI = {"name": "Ravi", "email": "ravi@example.com", "checked_by": "Google"}


def step(tool, arguments="{}", title="Done", result="Done.", decision="you asked"):
    return ("step", {"tool": tool, "arguments": arguments, "files": [], "decision": decision, "title": title, "result": result})


class Practice(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.place = Path(folder.name).resolve()
        (self.place / "testing").mkdir()
        for change in (
            patch.object(store, "DATABASE", self.place / "data" / "test.db"),
            patch.object(safety, "CONFIG", self.place / "config.json"),
            patch.object(record, "LOCK", self.place / "testing" / "lock.pem"),
            patch.object(record, "MAKER", self.place / "testing" / "maker.json"),
            patch.object(signin, "GOOGLE", self.place / "testing" / "google.json"),
            patch.object(read_records, "KEY", self.place / "data" / "unlock.pem"),
            patch.object(read_records, "TESTING", self.place / "testing"),
            patch.object(read_records, "RECORDS", self.place / "records"),
            patch.object(main, "Model"),
            patch.object(main, "Voice"),
        ):
            change.start()
            self.addCleanup(change.stop)
        store.setup()
        self.api = main.Api()
        self.api._window, self.api._small, self.api._companion = MagicMock(), MagicMock(), MagicMock()
        self.api._model.cancelled.is_set.return_value = False

    def lock(self):
        with patch.object(sys, "stdin", io.StringIO()), redirect_stdout(io.StringIO()):
            read_records.setup()

    def join(self, **ticks):
        if not record.LOCK.exists():
            self.lock()
        record.join(RAVI, {**YES, **ticks})

    def ask(self, text, *pieces, **more):
        """Ask through the whole app, with these pieces as the answer."""
        with patch.object(main.agent, "answer", **({"side_effect": more["fails"]} if "fails" in more else {"return_value": iter(pieces)})):
            self.assertNotIn("error", self.api._ask(more.get("chat"), text, "quick", aloud=False))
            for _ in range(300):
                if not self.api._answering.locked():
                    break
                time.sleep(0.01)
            time.sleep(0.02)
        return [line for line in record.lines() if line["kind"] == "task"][-1] if record.lines() else None


class Consent(Practice):
    def test_people_outside_the_test_are_never_asked_and_nothing_is_kept(self):
        self.assertFalse(self.api.testing()["available"])
        self.assertIsNone(self.ask("hello", ("text", "Hi!")))
        self.assertFalse(record._file().exists())

    def refuses(self):
        """Whether Wisp does nothing at all, whichever way it is asked."""
        model, voice = self.api._model, self.api._voice
        voice.reset_mock()
        chats = store.list_chats("")
        with patch.object(main.agent, "wake") as wake, patch.object(main.agent, "answer") as answer, patch.object(main.fetch, "state", return_value={"needed": True}), patch.object(self.api, "_fetch") as get:
            answers = [self.api.send(None, "open Notes", "quick"), self.api._ask(None, "hello", "talk", aloud=True)]
            self.api.wake()
            self.api.listen()
            self.api._stand_by()
            self.api.get_model()
            time.sleep(0.05)
        silent = not (wake.called or answer.called or get.called or voice.listen.called or voice.wait.called)
        return silent and all("sign in" in answer.get("error", "") for answer in answers) and store.list_chats("") == chats and not model.start.called

    def test_nothing_works_and_nothing_is_kept_before_a_yes(self):
        self.lock()
        store.save_setting("wake", "on")
        self.assertTrue(self.api.testing()["locked"])
        self.assertTrue(self.refuses())
        with self.assertRaises(ValueError):
            record.join(RAVI, {"adult": True, "record": False})
        self.assertTrue(self.refuses())
        self.assertFalse(record._file().exists())
        self.assertEqual(store.settings()["doing"], "")

    def test_the_creature_and_the_microphone_come_only_after_the_yes(self):
        self.lock()
        window, small, self.api._companion = self.api._window, self.api._small, None
        with patch.object(main, "Companion") as creature, patch.object(self.api, "_look_around"):
            self.api._ready(window, small)
            creature.assert_not_called()
            self.assertIn("type your name", self.api.join_test(YES))
            creature.assert_not_called()
            self.assertIsNone(self.api.join_test(YES, "Ravi", "ravi@example.com"))
            creature.assert_called_once()
            self.api._voice.wait.assert_called()
            self.api.join_test(YES, "Ravi", "ravi@example.com")
            creature.assert_called_once()  # there is only ever one
        self.assertFalse(self.api.testing()["locked"])

    def test_someone_who_agreed_before_is_not_asked_again(self):
        self.join()
        window, small, self.api._companion = self.api._window, self.api._small, None
        with patch.object(main, "Companion") as creature, patch.object(self.api, "_look_around"):
            self.api._ready(window, small)
        creature.assert_called_once()
        self.assertFalse(self.api.testing()["locked"])

    def test_a_yes_counts_only_for_the_terms_that_were_shown(self):
        self.join()
        self.ask("open Notes", ("text", "Done."))
        first, kept = record._answer()["tester"], len(record.lines())
        with patch.dict(record.TOLD, {"What Wisp is": ("Something new",)}):
            self.assertEqual((record.on(), record.locked(), record.state()["joined"]), (False, True, False))
            record.join(RAVI, YES)  # asked again, and agreed again
            self.assertTrue(record.on())
        self.assertTrue(record.locked())
        self.join()
        self.assertEqual((record._answer()["tester"], len(record.lines())), (first, kept))  # still the same tester, and nothing was lost
        record._save({name: value for name, value in record._answer().items() if name != "terms"})  # a yes from before this was checked
        self.assertTrue(record.locked())
        self.join()
        record.join({**RAVI, "email": "someone@example.com"}, YES)
        self.assertNotEqual(record._answer()["tester"], first)

    def test_an_earlier_no_counts_as_not_yet(self):
        self.lock()
        store.save_setting("testing", '"no"')
        self.assertTrue(self.api.testing()["locked"])

    def test_only_real_ticks_count_and_the_words_are_kept(self):
        self.lock()
        for ticks in ({}, {"adult": True}, {"record": True}, {"adult": "true", "record": 1}):
            with self.assertRaises(ValueError):
                record.join(RAVI, ticks)
        self.assertFalse(record.on())
        record.join(RAVI, {**YES, "training": "yes"})
        saved = record._answer()
        self.assertEqual(saved["agreed"]["training"], "no")
        self.assertIn("18 or older", saved["agreed"]["adult"])
        self.assertTrue(record.on())

    def test_the_makers_name_is_in_what_testers_read(self):
        self.lock()
        self.assertIn("the person who gave you Wisp", json.dumps(self.api.testing()))
        record.MAKER.write_text(json.dumps({"maker": "Asha", "contact": "asha@example.com"}))
        shown = json.dumps(self.api.testing())
        self.assertIn("Only Asha can open it", shown)
        self.assertIn("ask asha@example.com", shown)
        self.assertNotIn("{", "".join(self.api.testing()["asked"].values()))

    def test_who_someone_is_comes_from_google_and_not_from_the_page(self):
        self.lock()
        signin.GOOGLE.write_text("{}")
        self.assertIn("sign in with Google", self.api.join_test(YES, "Ravi", "ravi@example.com"))
        self.assertFalse(record.on())
        self.api._person = RAVI
        self.assertIsNone(self.api.join_test(YES, "Someone else", "else@example.com"))
        self.assertEqual(self.api.testing()["person"], RAVI)

    def test_without_google_a_typed_address_is_marked_as_not_checked(self):
        self.lock()
        for name, email in (("", "ravi@example.com"), ("Ravi", "ravi"), ("Ravi", "ravi@"), ("Ravi", "")):
            self.assertIn("type your name", self.api.join_test(YES, name, email))
        self.assertIsNone(self.api.join_test(YES, " Ravi ", "ravi@example.com"))
        self.assertEqual(self.api.testing()["person"], {**RAVI, "checked_by": "nobody"})

    def test_leaving_deletes_everything_even_in_the_middle_of_a_task(self):
        self.join()
        self.ask("hello", ("text", "Hi!"))
        self.assertTrue(record._file().exists())
        task = record.Task("open my notes", "typed")
        with patch.object(self.api, "_sleep") as sleep:
            self.api.leave_test()
        sleep.assert_called_once()  # without a yes Wisp closes
        self.assertTrue(self.refuses())
        task.end()
        self.assertFalse(record._file().exists())
        self.assertFalse(record.on())
        self.assertEqual(store.settings()["doing"], "")

    def test_neither_the_voice_nor_the_model_can_say_yes(self):
        self.lock()
        for words in ("take part in the test", "I agree", "join the test"):
            self.assertIn("error", self.api._ask(None, words, "quick", aloud=False))
        self.assertFalse(record.on())
        self.assertFalse({"join_test", "sign_in", "save_test_file"} & {tool["function"]["name"] for tool in tools.DEFINITIONS})


class Record(Practice):
    def setUp(self):
        super().setUp()
        self.join()

    def test_a_task_that_worked(self):
        line = self.ask("remind me to call Ravi at 9", step("add_task", '{"title": "Call Ravi", "when": "9"}'), ("text", "Added."))
        self.assertEqual((line["asked"], line["how"], line["outcome"], line["problem"], line["answer"]), ("remind me to call Ravi at 9", "typed", "done", "none", "Added."))
        self.assertEqual(line["steps"][0]["with"], {"title": "Call Ravi", "when": "9"})
        self.assertGreaterEqual(line["seconds"], line["steps"][0]["seconds"])
        self.assertEqual(stat.S_IMODE(record._file().stat().st_mode), 0o600)

    def test_how_it_went(self):
        failed = step("open_app", '{"name": "Foo"}', "That did not work", "ValueError: there is no app called Foo: secret.txt")
        for pieces, outcome, problem in (
            ([("text", "It is 4.")], "answered", "none"),
            ([step("search_chats", decision="not needed", result=tools.NOTHING_SAID), ("text", "It is 4.")], "answered", "none"),
            ([failed, ("text", "I could not find it.")], "failed", "ValueError: there is no app called Foo"),
            ([failed, step("open_app"), ("text", "Opened it.")], "done", "none"),
            ([failed, step("agenda", decision="not needed"), ("text", "Sorry.")], "failed", "ValueError: there is no app called Foo"),
            ([step("write_file", decision="declined", title="You said no: Create a.txt")], "declined", "the user said no"),
            ([("text", "I've set a reminder for you.")], "failed", "Wisp said it, but did nothing"),
            ([step("find_files", decision="not needed"), ("text", agent.GAVE_UP)], "failed", "too many steps"),
            ([], "failed", "no answer"),
        ):
            with self.subTest(outcome=outcome, problem=problem):
                line = self.ask("remind me to stretch", *pieces)
                self.assertEqual((line["outcome"], line["problem"]), (outcome, problem))

    def test_a_mistake_in_wisp_keeps_where_it_was(self):
        line = self.ask("whats on today", fails=TypeError("'<' not supported"))
        self.assertEqual(line["outcome"], "failed")
        self.assertRegex(line["problem"], r"^TypeError in \w+\.py, line \d+: '<' not supported$")

    def test_stopping_and_asking_again(self):
        self.api._model.cancelled.is_set.return_value = True
        self.assertEqual(self.ask("What’s on today?", ("text", "Let me"))["outcome"], "stopped")
        self.api._model.cancelled.is_set.return_value = False
        self.assertEqual(self.ask("whats on today", ("text", "Nothing."))["asked_before"], "yes")
        self.assertEqual(self.ask("thanks", ("text", "Sure."))["asked_before"], "no")

    def test_waiting_for_a_click_is_not_wisps_time(self):
        task = record.Task("delete a.txt", "typed")
        task.began -= 10
        task.waited = 8
        task.saw(*step("trash_files"))
        task.end()
        line = record.lines()[-1]
        self.assertTrue(1.9 <= line["seconds"] <= 2.5 and 1.9 <= line["steps"][0]["seconds"] <= 2.5, line)
        self.assertEqual(line["seconds_waiting_for_a_click"], 8)

    def test_private_things_are_left_out(self):
        read = step("read_mail", '{"about": "rent"}', "Read mail", "From the bank: the balance is 4711", "not needed")
        line = self.ask("read my mail about rent and note it", read, step("write_note", '{"title": "rent", "text": "The balance is 4711"}'), ("text", "The bank says 4711."))
        self.assertNotIn("4711", json.dumps(line))
        self.assertEqual(line["steps"][1]["with"], {"title": "rent", "text": record.LEFT_OUT})
        chat = store.list_chats()[0]["id"]
        line = self.ask("say that again", ("text", "The bank says 4711."), chat=chat)  # what was read earlier in this chat counts too
        self.assertEqual(line["answer"], record.LEFT_OUT)
        self.assertEqual(self.ask("what is 2 + 2", ("text", "It is 4."))["answer"], "It is 4.")

    def test_after_reading_only_answers_that_cannot_repeat_it_are_kept(self):
        self.ask("read my mail", step("read_mail", title="Read mail", result="Landlord: the rent of 4711 is due on Sunday 27 December", decision="not needed"), ("text", "Your rent is due."))
        chat = store.list_chats()[0]["id"]
        for asked, pieces, kept in (
            ("what is 17 times 23", [step("calculate", '{"expression": "17 * 23"}', result="391", decision="not needed"), ("text", "It is 391.")], True),
            ("remind me to buy milk", [step("add_task", '{"title": "buy milk"}', result="Added for Monday 28 December."), ("text", "Added for Monday 28 December.")], True),
            ("why is the sky blue", [("text", "Blue light scatters most.")], False),  # nothing shows whether this is about the mail
            ("say it simply", [("text", "You owe money soon.")], False),
            ("open Notes", [step("open_app", '{"name": "Notes"}', result="Opened Notes."), ("text", "Opened Notes. And pay the landlord!")], False),
            ("remind me about that", [step("add_task", '{"title": "pay 4711"}', result="Added pay 4711."), ("text", "Added pay 4711.")], False),
        ):  # fmt: skip
            with self.subTest(asked=asked):
                line = self.ask(asked, *pieces, chat=chat)
                self.assertEqual(line["answer"], pieces[-1][1] if kept else record.LEFT_OUT)
                self.assertNotIn("4711", json.dumps(line))

    def test_every_tool_that_reads_something_private_is_known(self):
        names = {tool["function"]["name"] for tool in tools.DEFINITIONS}
        self.assertLessEqual(record.READS, names | {"open_apps"})  # that one is only for "what is open?"
        safe = {"calculate", "weather", "search_web", "read_page", "draw", "remember"}
        doing = names - record.READS - safe
        self.assertFalse([name for name in doing if name.startswith(("read", "find", "list", "search"))])

    def test_addresses_numbers_and_passwords_are_hidden_but_dates_are_not(self):
        for text, hidden in (
            ("write to ravi.k@example.co.in now", "write to (e-mail address) now"),
            ("call +91 98765 43210", "call (long number)"),
            ("my password is hunter2 ok", "my password is (left out) ok"),
            (f"open {safety.HOME}/Documents/a.txt", "open ~/Documents/a.txt"),
            ("lab on 2026-12-27 10:00 and 27/12/2026 11", "lab on 2026-12-27 10:00 and 27/12/2026 11"),
            ("what is 1234 * 5678", "what is 1234 * 5678"),
        ):
            self.assertEqual(record._clean(text), hidden)
        self.assertEqual(record._full({"id": "123456789012"})["id"], "123456789012")

    def test_nothing_is_left_blank(self):
        self.ask("hello   ", step("open_apps", "{}", decision="not needed"))
        record.problem("microphone", "")
        record.judge("0123456789ab", False)
        store.save_setting("doing", json.dumps({"id": "0123456789ab", "time": "now", "asked": "x", "how": "typed"}))
        record.recover()

        def blanks(value):
            parts = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
            return value in ("", None) or value == [] or value == {} or any(map(blanks, parts))

        self.assertEqual(len(record.lines()), 4)
        self.assertFalse([line for line in record.lines() if blanks(line)])
        self.assertNotIn("\n\n", record._file().read_text())
        self.assertEqual(len({tuple(sorted(line)) for line in record.lines() if line["kind"] == "task"}), 1)

    def test_a_task_that_never_ended_is_noticed_at_the_next_start(self):
        record.Task("draw a map", "spoken")
        record.recover()
        line = record.lines()[-1]
        self.assertEqual((line["asked"], line["outcome"], line["problem"]), ("draw a map", "failed", "Wisp ended before it was finished"))
        record.recover()
        self.assertEqual(len(record.lines()), 1)

    def test_the_tester_can_say_whether_it_worked(self):
        line = self.ask("open Notes", step("open_app"), ("text", "Opened."))
        self.api.judge(line["id"], False, "it opened\nMail ")
        self.api.judge("../../x", True)
        self.assertEqual([(each["id"], each["worked"], each["note"]) for each in record.lines()[1:]], [(line["id"], "no", "it opened Mail")])
        done = [call.args[0] for call in self.api._window.run_js.call_args_list if '"kind": "done"' in call.args[0]]
        self.assertIn(line["id"], done[-1])

    def test_a_broken_line_or_a_full_disk_does_not_stop_wisp(self):
        self.ask("hello", ("text", "Hi!"))
        with open(record._file(), "a") as file:
            file.write('{"kind": "ta')
        self.assertEqual(len(record.lines()), 1)
        with patch.object(record, "open", side_effect=OSError("disk full"), create=True):
            self.ask("hello", ("text", "Hi!"))
        self.assertEqual([message["content"] for message in store.messages(store.list_chats()[0]["id"])], ["hello", "Hi!"])


class Google(Practice):
    """Against a pretend Google on this Mac."""

    def setUp(self):
        super().setUp()
        signin.GOOGLE.write_text(json.dumps({"installed": {"client_id": "ours", "client_secret": "not really secret"}}))
        self.claims, self.sent, self.status = {}, {}, 200
        test = self

        class Pretend(BaseHTTPRequestHandler):
            def do_POST(self):
                test.sent = {name: value for name, (value,) in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
                person = {"iss": "https://accounts.google.com", "aud": "ours", "exp": time.time() + 60, "nonce": test.wish["nonce"], "email": "ravi@example.com", "email_verified": True, "name": "Ravi", **test.claims}
                body = json.dumps({"access_token": "key to the account", "id_token": "x." + base64.urlsafe_b64encode(json.dumps(person).encode()).rstrip(b"=").decode() + ".x"}).encode()
                self.send_response(test.status)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Pretend)
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for change in (patch.object(signin, "TRADE", f"http://127.0.0.1:{server.server_port}/token"), patch.object(signin.subprocess, "run", self.browser)):
            change.start()
            self.addCleanup(change.stop)
        self.answers = [lambda: {"state": self.wish["state"], "code": "one-time"}]
        self.replies = []

    def browser(self, command, **_):
        """Stands in for the user's browser, so nothing opens on the screen."""
        if command[0] != "open":
            return subprocess_run(command, **_)
        self.address = urlsplit(command[1])
        self.wish = {name: value for name, (value,) in parse_qs(self.address.query).items()}

        def visit():
            for answer in self.answers:
                try:
                    with urllib.request.urlopen(f"{self.wish['redirect_uri']}/?{urlencode(answer())}", timeout=5) as page:
                        self.replies.append((page.status, page.read().decode()))
                except urllib.error.HTTPError as refused:
                    self.replies.append((refused.code, ""))

        threading.Thread(target=visit, daemon=True).start()

    def sign_in(self):
        return signin.sign_in(threading.Event())

    def test_it_works_and_keeps_only_the_name_and_address(self):
        self.assertEqual(self.sign_in(), RAVI)
        self.assertEqual((self.address.scheme, self.address.hostname, self.wish["scope"]), ("https", "accounts.google.com", "openid email profile"))
        self.assertTrue(self.wish["redirect_uri"].startswith("http://127.0.0.1:"))
        proof = base64.urlsafe_b64encode(hashlib.sha256(self.sent["code_verifier"].encode()).digest()).rstrip(b"=").decode()
        self.assertEqual((self.wish["code_challenge"], self.wish["code_challenge_method"]), (proof, "S256"))
        self.assertEqual((self.sent["code"], self.sent["redirect_uri"]), ("one-time", self.wish["redirect_uri"]))
        self.assertIn("go back to Wisp", self.replies[0][1])

    def test_an_answer_that_belongs_to_someone_else_is_ignored(self):
        self.answers.insert(0, lambda: {"state": "guessed", "code": "from an attacker"})
        self.answers.insert(1, lambda: {"code": "from an attacker"})
        self.assertEqual(self.sign_in(), RAVI)
        self.assertEqual(self.sent["code"], "one-time")
        self.assertEqual([status for status, _ in self.replies], [404, 404, 200])

    def test_what_does_not_fit_is_refused(self):
        for claims in ({"aud": "another app"}, {"iss": "https://evil.example"}, {"exp": time.time() - 5}, {"nonce": "old"}, {"email_verified": False}, {"email_verified": "true"}, {"email": None, "name": None}):
            self.claims = claims
            with self.subTest(claims=claims), self.assertRaisesRegex(ValueError, "did not fit"):
                self.sign_in()

    def test_a_no_a_refusal_and_the_wrong_file_are_explained(self):
        self.answers = [lambda: {"state": self.wish["state"], "error": "access_denied"}]
        with self.assertRaisesRegex(ValueError, "nothing was shared"):
            self.sign_in()
        self.answers, self.status = [lambda: {"state": self.wish["state"], "code": "used"}], 400
        with self.assertRaisesRegex(ValueError, "error 400"):
            self.sign_in()
        signin.GOOGLE.write_text('{"web": {}}')
        self.assertIn("wrong kind", self.api.sign_in()["error"])

    def test_waiting_ends_when_the_user_cancels_or_time_is_up(self):
        self.answers = []
        cancelled = threading.Event()
        threading.Timer(0.2, cancelled.set).start()
        with self.assertRaisesRegex(ValueError, "not finished"):
            signin.sign_in(cancelled)
        with patch.object(signin, "SECONDS", 0.2), self.assertRaisesRegex(ValueError, "not finished"):
            self.sign_in()

    def test_the_app_remembers_who_it_was_only_after_the_yes(self):
        self.lock()
        self.assertEqual(self.api.sign_in(), RAVI)
        self.assertFalse(record.on())
        self.assertIsNone(self.api.join_test(YES))
        everything = b"".join(file.read_bytes() for file in store.DATABASE.parent.iterdir() if file.suffix != ".pem")
        self.assertIn(b"ravi@example.com", everything)
        self.assertNotIn(b"key to the account", everything)


class Files(Practice):
    """From the tester's Mac to the tables of whoever runs the test."""

    def send(self, name="ravi.wisp"):
        target = read_records.RECORDS / name
        record.save(target)
        return target

    def results(self):
        said = io.StringIO()
        with redirect_stdout(said):
            read_records.main()
        folder = read_records.RECORDS / "results"
        table = lambda name: list(csv.DictReader(io.StringIO((folder / name).read_text(encoding="utf-8-sig"))))
        return said.getvalue(), table("tasks.csv"), table("problems.csv"), [json.loads(line) for line in (folder / "training.jsonl").read_text().splitlines()]

    def test_the_file_is_locked_and_only_the_key_opens_it(self):
        self.join()
        self.ask("a very private wish", ("text", "Okay."))
        target = self.send()
        for private in (b"private wish", b"ravi@example.com", b"Ravi"):
            self.assertNotIn(private, target.read_bytes())
        self.assertEqual([line["kind"] for line in read_records.unlock(target)], ["about", "task"])
        other = self.place / "other.pem"
        subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=x", "-keyout", other, "-out", self.place / "x"], check=True, capture_output=True)
        with patch.object(read_records, "KEY", other):
            self.assertEqual(read_records.unlock(target), [])
        self.assertEqual(stat.S_IMODE(read_records.KEY.stat().st_mode), 0o600)

    def test_the_tables(self):
        self.join(training=True)
        good = self.ask("open Notes", step("open_app", '{"name": "Notes"}'), ("text", "Opened."))
        self.send("early.wisp")
        self.ask("whats on today", fails=TypeError("'<' not supported"))
        self.api.judge(good["id"], False)
        self.api.judge(good["id"], False, "it opened Mail")
        record.problem("microphone", "nothing was heard")
        self.send("late.wisp")
        (read_records.RECORDS / "broken.wisp").write_bytes(b"nonsense")
        said, tasks, problems, training = self.results()
        self.assertIn("broken.wisp could not be opened", said)
        self.assertIn("- Testers: 1\n- Tasks: 2,", said)
        self.assertIn("- Worked: 0 of 2 (0%)", said)
        self.assertEqual([(row["asked"], row["worked"], row["said_by"], row["what_went_wrong"]) for row in tasks], [("open Notes", "no", "the tester", "it opened Mail"), ("whats on today", "no", "Wisp", "none")])
        self.assertEqual({(row["where"], row["problem"].split(" in ")[0]) for row in problems}, {("open_app", "it opened Mail"), ("answer", "TypeError"), ("microphone", "nothing was heard")})
        self.assertEqual(training[0]["steps"], [{"tool": "open_app", "with": {"name": "Notes"}, "result": "done"}])
        self.assertNotIn("Ravi", json.dumps(training))
        self.assertFalse([row for row in tasks + problems if "" in row.values()])

    def test_training_needs_its_own_yes_and_a_deleted_file_is_forgotten(self):
        self.join()
        self.ask("hello", ("text", "Hi!"))
        self.assertEqual(self.results_after(self.send())[3], [])
        (read_records.RECORDS / "ravi.wisp").unlink()
        self.join(training=True)
        self.ask("hello", ("text", "Hi!"))
        self.assertEqual(len(self.results_after(self.send("two.wisp"))[1]), 2)

    def results_after(self, _):
        return self.results()

    def test_a_hostile_file_is_only_text(self):
        self.lock()
        about = {"kind": "about", "tester": ["x"], "saved": 5, "person": "me", "agreed": [], "mac": {"chip": "a|b\x1b[2J"}}
        lines = [about, 7, {"kind": "task", "id": {"a": 1}, "asked": "=HYPERLINK(\"http://evil.example\")\x1b[31m\r\nx", "steps": ["a", {"tool": ["t"]}], "seconds": "fast", "outcome": None}, {"kind": "verdict", "id": None, "worked": {}}]
        target = read_records.RECORDS / "evil.wisp"
        subprocess.run(["/usr/bin/openssl", "cms", "-encrypt", "-binary", "-aes256", "-outform", "DER", "-out", target, "-recip", record.LOCK], input="\n".join(map(json.dumps, lines)).encode(), check=True, capture_output=True)
        said, tasks, _, training = self.results()
        self.assertNotIn("\x1b", said + json.dumps(tasks))
        self.assertTrue(tasks[0]["asked"].startswith("'=HYPERLINK"))
        self.assertEqual((tasks[0]["tester"], tasks[0]["seconds"]), ("none", "none"))
        self.assertEqual(training, [])
        for text in ("[" * 100_000, '{"kind": "about"}\n{', "\udcff"):
            subprocess.run(["/usr/bin/openssl", "cms", "-encrypt", "-binary", "-aes256", "-outform", "DER", "-out", target, "-recip", record.LOCK], input=text.encode("utf-8", "surrogateescape"), check=True, capture_output=True)
            self.assertEqual(read_records.unlock(target), [])

    def test_the_key_is_never_made_twice(self):
        self.lock()
        before = read_records.KEY.read_bytes()
        self.lock()
        self.assertEqual(read_records.KEY.read_bytes(), before)
        read_records.KEY.unlink()
        with self.assertRaises(SystemExit):
            self.lock()

    def test_saving_from_the_window(self):
        self.join()
        self.ask("hello", ("text", "Hi!"))
        self.api._window.create_file_dialog.return_value = str(self.place / "records" / "out.wisp")
        with patch.object(main.subprocess, "run", side_effect=lambda command, **more: None if command[0] == "open" else subprocess_run(command, **more)):
            self.assertIn("Saved out.wisp", self.api.save_test_file())
            self.assertRegex(self.api._window.create_file_dialog.call_args.kwargs["save_filename"], r"^Wisp-Ravi-\d{4}-\d\d-\d\d\.wisp$")
            self.assertEqual(len(read_records.unlock(self.place / "records" / "out.wisp")), 2)
            self.api._window.create_file_dialog.return_value = str(self.place / "missing" / "out.wisp")
            self.assertIn("could not be locked", self.api.save_test_file())
            self.api._window.create_file_dialog.return_value = None
            self.assertEqual(self.api.save_test_file(), "")


subprocess_run = subprocess.run


if __name__ == "__main__":
    unittest.main()
