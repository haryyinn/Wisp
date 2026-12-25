"""Run with: uv run python -m unittest discover tests"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import actions
import safety
import tools


def never(card):
    raise AssertionError("this should not have asked for approval")


class TemporaryHome(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp(dir="/private/tmp")).resolve()
        self.addCleanup(shutil.rmtree, base)
        self.home, self.allowed = base / "home", base / "home" / "Downloads"
        for folder in (self.allowed, self.home / ".ssh", self.home / "Private", self.home / "Library" / "CloudStorage" / "Drive"):
            folder.mkdir(parents=True)
        for change in (
            patch.object(safety, "HOME", self.home),
            patch.object(safety, "CONFIG", base / "config.json"),
            patch.object(safety, "CLOUD_DRIVES", [self.home / "Library" / "CloudStorage"]),
        ):
            change.start()
            self.addCleanup(change.stop)
        safety.add_folder(self.allowed)


class Files(TemporaryHome):
    def refused(self, path, check=safety.check):
        with self.assertRaises(safety.NotAllowed, msg=str(path)):
            check(path)

    def test_nothing_is_allowed_at_first(self):
        safety.CONFIG.unlink()
        self.refused(self.allowed / "a.txt")
        self.assertIn("Folders button", tools.run("list_files", '{"folder": "Downloads"}', "", never)["result"])

    def test_only_allowed_folders(self):
        self.assertEqual(safety.check(self.allowed / "a.txt"), self.allowed / "a.txt")
        self.refused(self.home / "Private" / "a.txt")
        self.refused(str(self.allowed) + "-other/a.txt")
        self.refused(self.allowed / ".." / "Private" / "a.txt")

    def test_shortcut_cannot_escape(self):
        os.symlink(self.home / "Private", self.allowed / "shortcut")
        self.refused(self.allowed / "shortcut" / "a.txt")

    def test_private_files(self):
        for name in (".env", "Passwords.csv", "server.pem", "vault.kdbx", ".hidden/a.txt", "recovery codes.txt"):
            self.refused(self.allowed / name)

    def test_folders_that_cannot_be_added(self):
        for folder in (Path("/"), self.home.parent, self.home / ".ssh", self.home / "Library", Path("/etc"), safety.ROOT):
            self.refused(folder, safety.add_folder)
        safety.add_folder(self.home / "Library" / "CloudStorage" / "Drive")

    def test_the_whole_home_folder_can_be_allowed(self):
        safety.remove_folder(str(self.allowed))
        self.refused(self.home / "Private" / "a.txt")
        safety.add_folder(self.home)
        for name in ("Private/a.txt", "Library/CloudStorage/Drive/a.txt"):
            self.assertEqual(safety.check(self.home / name), self.home / name)
        for name in (".ssh/id", ".zsh_history", "Library/Mail/a.txt", "Library/Safari/History.db", "Private/passwords.csv", "../other/a.txt"):
            self.refused(self.home / name)

    def test_a_folder_can_be_named_without_its_full_path(self):
        safety.add_folder(self.home)
        (self.home / "Private" / "a.txt").write_text("hi")
        self.assertEqual(safety.check("Private/a.txt"), self.home / "Private" / "a.txt")
        self.assertIn("a.txt", tools.run("list_files", '{"folder": "Private"}', "", never)["result"])
        self.refused("Library/Mail")
        self.refused("../../etc/hosts")

    def test_only_documents_open(self):
        safety.check_openable(self.allowed / "list.xlsx")
        for name in ("run.sh", "app.dmg", "x.command", "y.app", "z.pkg", "macro.xlsm", "page.html", "noextension"):
            self.refused(self.allowed / name, safety.check_openable)

    def test_reads_spreadsheets(self):
        with zipfile.ZipFile(self.allowed / "list.xlsx", "w") as book:
            space = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
            book.writestr("xl/sharedStrings.xml", f"<sst {space}><si><t>Name</t></si><si><r><t>Si</t></r><r><t>ze</t></r></si></sst>")
            cells = '<row><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row><row><c t="inlineStr"><is><t>Asha</t></is></c><c><v>42</v></c></row>'
            book.writestr("xl/worksheets/sheet1.xml", f"<worksheet {space}><sheetData>{cells}</sheetData></worksheet>")
        self.assertIn("Name | Size\nAsha | 42", tools.read_file("list.xlsx")[1])

    def test_open_really_opens(self):
        (self.allowed / "orders.csv").write_text("a,b")
        with patch.object(tools, "open_file") as opened:
            for question, title in {"open the orders one": "Opened", "open orders and summarise it": "Read", "how many orders?": "Read"}.items():
                opened.reset_mock()
                step = tools.run("read_file", '{"path": "orders.csv"}', question, never)
                self.assertTrue(step["title"].startswith(title), step)
                self.assertEqual(opened.called, "open" in question)

    def test_reading_reports_refusal(self):
        step = tools.run("read_file", json.dumps({"path": str(self.home / ".ssh" / "id")}), "", never)
        self.assertEqual(step["title"], "Not allowed")


class Sandbox(TemporaryHome):
    """Real commands, on throwaway files only."""

    def setUp(self):
        super().setUp()
        (self.allowed / "a.txt").write_text("hello\n")
        (self.home / "Private" / "b.txt").write_text("private")
        for name in (".hidden", "My Passwords.txt", "server.PEM"):
            (self.allowed / name).write_text("private")

    def shell(self, command):
        scratch = tempfile.mkdtemp()  # outside the home folder, as in the app
        self.addCleanup(shutil.rmtree, scratch)
        environment = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "TMPDIR": str(scratch)}
        command = safety.sandboxed(command, scratch)
        done = subprocess.run(command, cwd=self.allowed, env=environment, capture_output=True, text=True, timeout=30)
        return done.returncode, done.stdout + done.stderr

    def test_ordinary_commands_work(self):
        for command in ("ls", "wc -l a.txt", "df -h /", "du -sh .", "date", "echo new > c.txt && cat c.txt", "mkdir sub && cp a.txt sub/", "tar czf t.tgz a.txt"):
            code, output = self.shell(command)
            self.assertEqual(code, 0, f"{command}: {output}")

    def test_blocked_commands(self):
        for command in (
            "cat ../Private/b.txt", "ls ..", "touch ../Private/new.txt", "cat .hidden", "cat 'My Passwords.txt'", "cat server.PEM",
            "rm -f a.txt", "mv a.txt gone.txt", "echo x > a.txt", "echo x >> a.txt", "ln a.txt $TMPDIR/a", "ln ../Private/b.txt $TMPDIR/b",
            "cp -c ../Private/b.txt $TMPDIR/b", "lsappinfo list | grep .", "curl -sS -m 3 http://127.0.0.1:9", "osascript -e '1+1'", "open -h", "ssh -V",
            "cp /bin/echo copy && ./copy hi", f"cat '{safety.ROOT}/README.md'",
        ):  # fmt: skip
            code, output = self.shell(command)
            self.assertNotEqual(code, 0, f"{command}: {output}")
        self.assertEqual((self.allowed / "a.txt").read_text(), "hello\n")
        self.assertFalse((self.home / "Private" / "new.txt").exists())
        for command in ("sudo ls", "ls; sudo ls", "echo $(sudo ls)"):
            with self.assertRaises(safety.NotAllowed):
                safety.sandboxed(command, self.home)

    def test_commands_in_the_whole_home_folder(self):
        safety.add_folder(self.home)
        for name in ("Library/Mail/m.txt", "Library/CloudStorage/Drive/d.txt", ".ssh/id"):
            (self.home / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / name).write_text("private")
        for command in ("cat ../Private/b.txt", "cat ../Library/CloudStorage/Drive/d.txt", "echo hi > ../Private/new.txt"):
            code, output = self.shell(command)
            self.assertEqual(code, 0, f"{command}: {output}")
        for command in ("cat ../Library/Mail/m.txt", "ls ../Library/Mail", "touch ../Library/Mail/new.txt", "cat ../.ssh/id", "echo x > ../.zshrc", "cat 'My Passwords.txt'",
                        "rm ../Private/b.txt", "echo x > ../Library/CloudStorage/Drive/d.txt"):  # fmt: skip
            code, output = self.shell(command)
            self.assertNotEqual(code, 0, f"{command}: {output}")

    def test_missing_sandbox_switches_commands_off(self):
        with patch.object(safety, "SANDBOX", Path("/nowhere")), self.assertRaises(safety.NotAllowed):
            safety.sandboxed("ls", self.home)


class Actions(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.cards = []
        self.trashed = []
        trash = patch.object(actions, "_trash", lambda path: (self.trashed.append(path), path.unlink()))
        trash.start()
        self.addCleanup(trash.stop)
        for name in ("a.txt", "b.txt"):
            (self.allowed / name).write_text("old\n")

    def ask(self, tool, answer, **inputs):
        def approve(card):
            self.cards.append(card)
            return answer

        return tools.run(tool, json.dumps(inputs), "", approve)

    def test_no_means_no(self):
        a = str(self.allowed / "a.txt")
        with patch.object(subprocess, "run") as run, patch.object(subprocess, "Popen") as popen:
            self.ask("trash_files", False, paths=a)
            self.ask("move_files", False, paths=a, destination=str(self.allowed / "c.txt"))
            self.ask("write_file", False, path=a, content="new")
            self.ask("run_command", False, command="touch made.txt")
            step = self.ask("open_app", False, name="Calculator")
            run.assert_not_called(), popen.assert_not_called()
        self.assertEqual(len(self.cards), 5)
        self.assertEqual(step["decision"], "declined")
        self.assertTrue(tools.quick_reply(step, "x"))
        self.assertEqual(sorted(item.name for item in self.allowed.iterdir()), ["a.txt", "b.txt"])

    def test_yes_does_exactly_what_the_card_says(self):
        both = f"{self.allowed}/a.txt\n{self.allowed}/b.txt"
        (self.allowed / "sub").mkdir()
        self.ask("move_files", True, paths=both, destination=str(self.allowed / "sub"))
        self.assertIn(f"{self.allowed}/b.txt\n  → {self.allowed}/sub/b.txt", self.cards[-1]["detail"])
        self.ask("write_file", True, path=f"{self.allowed}/sub/a.txt", content="new\n")
        self.assertEqual("…\n-old\n+new", self.cards[-1]["detail"])
        self.assertEqual((self.allowed / "sub" / "a.txt").read_text(), "new\n")
        self.ask("trash_files", True, paths=f"{self.allowed}/sub/b.txt")
        self.assertEqual([path.name for path in self.trashed], ["a.txt", "b.txt"])
        self.assertIn("old", self.ask("run_command", True, command="echo old")["result"])
        self.assertEqual(self.cards[-1]["detail"], "echo old")
        self.ask("run_command", False, command="echo safe\u202e")
        self.assertIn("hidden character 202e", self.cards[-1]["detail"])

    def test_refused_without_asking(self):
        outside, a = str(self.home / "Private" / "x.txt"), str(self.allowed / "a.txt")
        for tool, inputs in (
            ("trash_files", {"paths": outside}), ("trash_files", {"paths": str(self.allowed)}), ("trash_files", {"paths": f"{a}\n{outside}"}),
            ("move_files", {"paths": a, "destination": outside}), ("move_files", {"paths": a, "destination": str(self.allowed / "b.txt")}),
            ("write_file", {"path": outside, "content": "x"}), ("write_file", {"path": str(self.allowed / "x.command"), "content": "x"}),
            ("write_file", {"path": str(self.allowed / ".profile"), "content": "x"}), ("run_command", {"command": "sudo ls"}),
            ("open_app", {"name": "No Such App"}), ("trash_files", {}),
        ):  # fmt: skip
            step = self.ask(tool, True, **inputs)
            self.assertEqual((step["decision"], self.cards), ("refused", []), (tool, inputs, step))
        self.assertTrue((self.allowed / "a.txt").exists())

    def test_file_changed_while_waiting(self):
        def approve(card):
            (self.allowed / "a.txt").write_text("someone else's edit")
            return True

        step = tools.run("write_file", json.dumps({"path": str(self.allowed / "a.txt"), "content": "new"}), "", approve)
        self.assertIn("changed while waiting", step["result"])
        self.assertEqual((self.allowed / "a.txt").read_text(), "someone else's edit")

    def test_command_limits(self):
        with patch.object(actions, "COMMAND_SECONDS", 1):
            self.assertIn("Stopped after 1 seconds", self.ask("run_command", True, command="echo hi; sleep 20")["result"])
        self.assertIn("Stopped: more than", self.ask("run_command", True, command="yes")["result"])
        self.assertIn("error code 3", self.ask("run_command", True, command="exit 3")["result"])


class Choosing(unittest.TestCase):
    def test_only_the_users_words_open_files(self):
        for text in ("Open my jackets list", "please pull up the invoice", "find it and open it"):
            self.assertTrue(tools.asked_to_open(text), text)
        for text in ("Which files mention jackets? Don't open them.", "find invoices without opening them", "list my files"):
            self.assertFalse(tools.asked_to_open(text), text)

    def test_search_words(self):
        self.assertEqual(tools.search_words("my most recent jackets distribution's list file"), ["jacket", "distribution", "list"])
        self.assertEqual(tools.search_words('x" || true; $(rm)'), ["x", "true", "rm"])

    def test_quick_reply(self):
        opened = {"tool": "find_files", "title": "Opened a.pdf", "files": [], "decision": "not needed"}
        self.assertTrue(tools.quick_reply(opened, "open a"))
        self.assertIsNone(tools.quick_reply(opened, "open a and summarise it"))
        self.assertIsNone(tools.quick_reply({**opened, "title": "Searched for a"}, "open a"))

    def test_rivals(self):
        found = {"best": (2, 20), "older": (2, 10), "newer": (1, 30), "text only": (0, 40)}
        ranked = sorted(found, key=found.get, reverse=True)
        self.assertEqual(tools.close_rivals(ranked, found, newest=True), ["newer"])
        self.assertEqual(tools.close_rivals(ranked, found, newest=False), ["older"])


class Calculator(unittest.TestCase):
    def test_answers(self):
        for expression, answer in {
            "48739 * 2291": "111661049", "0.1 + 0.2": "0.3", "2^10": "1024", "1,200 * 18 / 100": "216",
            "sqrt(144)": "12", "10 / 4": "2.5", "-3 + 5": "2", "factorial(5)": "120", "15% of 240": "36", "240 * 15%": "36", "17 % 5": "2", "2**0.5": "1.41421356237",
        }.items():  # fmt: skip
            self.assertTrue(tools.calculate(expression)[1].endswith(f"= {answer}"), tools.calculate(expression))

    def test_refuses_code_and_huge_sums(self):
        for expression in ("__import__('os')", "open('/etc/passwd')", "9**9**9", "factorial(10**6)", "(1).real", "1/0"):
            self.assertEqual(tools.run("calculate", json.dumps({"expression": expression}), "", never)["title"], "That did not work", expression)


if __name__ == "__main__":
    unittest.main()
