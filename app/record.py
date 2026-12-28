"""The test record: what a tester asked, what Wisp did, how long it took and what went wrong. Only for people who agreed to it.
A copy made for a test does nothing at all before that.

It is one file on the tester's own Mac, with one line for each task. Nothing is ever sent from here: the tester saves a locked copy and
sends it themself, and only whoever runs the test can open that copy, with read_records.py."""

import hashlib
import json
import os
import platform
import re
import secrets
import subprocess
import threading
import time
from datetime import datetime

import actions
import agent
import safety
import store
import tools

VERSION = "1.2"  # raise this for every new copy that goes to testers, so that a problem can be traced to one
TESTING = safety.ROOT / "testing"  # only in copies made for a test. Git ignores it
LOCK = TESTING / "lock.pem"  # locks the copies. The key that opens them never leaves the Mac of whoever runs the test
MAKER = TESTING / "maker.json"  # who runs the test and how to reach them

TOLD = {
    "What Wisp is": (
        "A test version. It makes mistakes, so check anything that matters",
        "It does what you ask on this Mac straight away, such as opening apps and changing files. Deleted files go to the Trash",
        "It works on this Mac. It goes online for questions that need it, to download its model, and to sign you in",
        "It is free software (GNU GPL 3), without any warranty. The code is at github.com/haryyinn/Wisp. Set up from there, it works without this test and these terms",
    ),
    "What is written down": (
        "What you ask Wisp, as text, whether you type or speak",
        "What Wisp did and answered, how long it took, and whether it worked",
        "Problems and error messages, and your kind of Mac and its macOS version",
        "Your name and e-mail address",
    ),
    "What is left out": (
        "The sound of your voice",
        "What is in your files, mail, notes, calendar, earlier chats and on your screen. Answers that used these are left out too",
        "E-mail addresses, long numbers and passwords in your words, as far as Wisp can recognise them. Please do not tell it any",
    ),
    "What happens with it": (
        "It stays on this Mac. You save a file and send it yourself, whenever you like",
        "The file is locked. Only {maker} can open it",
        "{maker} may go through it with Claude, an online AI made by Anthropic, to find out what went wrong",
        "You can read it all first, and stop and delete it at any time. Wisp then closes, and asks for your yes again before you can use it",
        "To have a file deleted that you already sent, ask {contact}",
    ),
}
ASKED = {
    "adult": "I am 18 or older.",
    "record": "I have read this. I agree that Wisp keeps this record, and that {maker} uses the files I send to find and fix problems.",
    "training": "{maker} may also use them to train Wisp's AI. This one is optional.",
}

# What these bring into a chat belongs to the user or to other people, so answers after them are left out.
READS = {"find_files", "list_files", "read_file", "search_chats", "agenda", "read_mail", "sort_mail", "read_note", "add_to_note", "read_screen", "finish_task", "open_apps", "run_command"}
LEFT_OUT = "(left out, because it could repeat something private)"
HIDDEN = (
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "(e-mail address)"),
    (re.compile(r"(?<!\w)(?!\d{4}-\d\d-\d\d\b|\d\d?[./-]\d\d?[./-]\d{4}\b)\+?\d(?:[ .()-]?\d){8,}(?!\w)"), "(long number)"),  # but not a date
    (re.compile(r"\b(password|passcode|pin|otp|cvv)(\s+(?:is|was)|\s*[:=])\s*\S+", re.I), r"\1\2 (left out)"),
    (re.compile(re.escape(str(safety.HOME))), "~"),
)
_writing = threading.Lock()


# ---------- Taking part ----------


def state():
    """Everything the page shows. Nothing is kept unless the test is set up and the tester said yes."""
    told = {title: [_named(line) for line in lines] for title, lines in TOLD.items()}
    joined = _agreed()
    return {"available": LOCK.exists(), "locked": locked(), "joined": joined, "person": _answer()["person"] if joined else None, "told": told, "asked": {name: _named(line) for name, line in ASKED.items()}}


def on():
    return LOCK.exists() and _agreed()


def locked():
    """A copy made for a test opens only for someone who signed in and agreed."""
    return LOCK.exists() and not on()


def join(person, ticks):
    """The tester agreed. Only true ticks count, and the exact words they agreed to are kept with them."""
    if any(ticks.get(name) is not True for name in ("adult", "record")):
        raise ValueError("Please tick the first two boxes to start.")
    agreed = {name: _named(line) if ticks.get(name) is True else "no" for name, line in ASKED.items()}
    before = _answer()
    tester = before["tester"] if isinstance(before, dict) and before["person"]["email"] == person["email"] else secrets.token_hex(6)
    _save({"tester": tester, "person": person, "agreed": agreed, "terms": _terms(), "when": _now()})


def leave():
    """Stop, and delete everything that was written down."""
    _file().unlink(missing_ok=True)
    _save("no")


def _terms():
    """A short mark of the exact words on the screen. When they change, an earlier yes no longer counts and Wisp asks again."""
    return hashlib.sha256(json.dumps([TOLD, ASKED]).encode()).hexdigest()[:12]


def _agreed():
    answer = _answer()
    return isinstance(answer, dict) and answer.get("terms") == _terms()


def _answer():
    saved = store.settings()["testing"]
    return json.loads(saved) if saved else None


def _save(answer):
    store.save_setting("testing", json.dumps(answer))


def _named(line):
    maker = json.loads(MAKER.read_text()) if MAKER.exists() else {}
    who = maker.get("maker") or "the person who gave you Wisp"
    line = line.format(maker=who, contact=maker.get("contact") or who)
    return line[0].upper() + line[1:]


# ---------- Writing it down ----------


class Task:
    """One request, from the question to the end of the answer."""

    def __init__(self, asked, how, mode="none", earlier=()):
        self.on, self.id = on(), secrets.token_hex(6)
        self.asked, self.how, self.mode, self.chat, self.before = asked, how, mode, [*earlier], len(earlier)
        self.steps, self.text, self.first, self.waited = [], "", "none", 0
        self.began, self.last = time.monotonic(), 0
        if self.on:
            store.save_setting("doing", json.dumps({"id": self.id, "time": _now(), "asked": asked, "how": how}))

    def saw(self, kind, piece):
        if kind == "text":
            self.first = self._seconds() if self.first == "none" else self.first
            self.text += piece
        elif kind == "step":
            self.chat.append({"role": "step", "content": json.dumps(piece)})
            self.steps.append({"tool": piece["tool"], "with": self._inputs(piece), "result": _result(piece), "problem": "none" if _result(piece) == "done" else _why(piece["result"]), "seconds": round(self._seconds() - self.last, 1)})
            self.last = self._seconds()

    def _seconds(self):
        """How long Wisp has worked on this. Waiting for the user's click is not Wisp's time."""
        return round(time.monotonic() - self.began - self.waited, 1)

    def end(self, error=None, stopped=False, done=""):
        if self.on:
            store.save_setting("doing", "")
        if not self.on or not on():  # the user may have stopped taking part in the meantime
            return
        if done:
            self.saw("text", done)
        outcome, problem = self._outcome(error, stopped)
        _write({
            "kind": "task", "id": self.id, "time": _now(), "asked": self.asked, "how": self.how, "mode": self.mode, "steps": self.steps,
            "answer": self.text.strip() if self._may_keep_the_answer() else LEFT_OUT, "outcome": outcome, "problem": problem,
            "seconds": self._seconds(), "seconds_to_first_word": self.first, "seconds_waiting_for_a_click": round(self.waited, 1), "asked_before": self._asked_before(), "version": VERSION,
        })  # fmt: skip

    def _inputs(self, piece):
        """What the tool was given. After something private was read, only words that came from the user."""
        try:
            inputs = json.loads(piece["arguments"])
        except ValueError:
            return piece["arguments"]
        words = [*self.chat, {"role": "user", "content": self.asked}]
        private = _read_something(self.chat[:-1])
        return {name: LEFT_OUT if private and not tools.came_from_user(str(value), words) else value for name, value in inputs.items()} if isinstance(inputs, dict) else inputs

    def _may_keep_the_answer(self):
        """Not if this request read something private. If an earlier one did, only when other tools did this one with the user's own words,
        and the answer has no word from what was read before. A retelling in other words cannot be recognised, so an answer without tools goes too."""
        read = _read_something(self.chat)
        if not read or not self.text:
            return True
        now = [json.loads(message["content"]) for message in self.chat[self.before :]]
        if not now or _read_something(self.chat[self.before :]) or LEFT_OUT in json.dumps(self.steps):
            return False
        words = lambda *texts: {word for text in texts for word in tools.telling_words(text, None)}
        own = words(self.asked, *(message["content"] for message in self.chat if message["role"] == "user"), *(step["result"] for step in now))
        return not words(self.text) & words(*read) - own

    def _outcome(self, error, stopped):
        """How it went, as far as Wisp can tell. The tester can correct this with a click."""
        if stopped:
            return "stopped", "the user stopped it"
        if error:
            return "failed", _why(error)
        tried = [step for step in self.steps if step["result"] != "sent back" and step["tool"] != "search_chats"]  # it looks there by itself
        if tried and tried[-1]["result"] == "declined":
            return "declined", "the user said no"
        for number, step in enumerate(tried):
            again = any(later["tool"] == step["tool"] and later["result"] == "done" for later in tried[number:])
            if step["result"] == "failed" and not again and (step["tool"] in actions.ACTIONS or step is tried[-1]):
                return "failed", step["problem"]
        if self.text.endswith(agent.GAVE_UP):
            return "failed", "too many steps"
        if agent.only_claimed(self.asked, self.text, tried):
            return "failed", "Wisp said it, but did nothing"
        return ("done", "none") if tried else ("answered", "none") if self.text.strip() else ("failed", "no answer")

    def _asked_before(self):
        """Whether these are the same words as last time, which often means that it did not work."""
        tasks = [line for line in lines() if line["kind"] == "task"]
        plain = lambda text: re.findall(r"\w+", _clean(text).lower().replace("’", "'").replace("'", ""))
        return "yes" if tasks and plain(tasks[-1]["asked"]) == plain(self.asked) else "no"


def _result(piece):
    if piece["decision"] == "declined":
        return "declined"
    return "failed" if piece["title"] in ("That did not work", "Not allowed") else "sent back" if piece["title"].startswith("Skipped") else "done"


def _read_something(chat):
    """Everything private that came into this chat, because what follows could repeat it."""
    steps = [json.loads(message["content"]) for message in chat if message["role"] == "step"]
    return [step["result"] for step in steps if step["tool"] in READS and _result(step) == "done" and step["result"] != tools.NOTHING_SAID]


def _why(problem):
    """The reason only: what comes after a second colon can be names or words from the user's files, notes or tasks."""
    return ": ".join(problem.partition(" Do not say it is done.")[0].split(": ")[:2])[:300]


def problem(where, what):
    """Something went wrong outside a task, such as in the microphone or the window."""
    if on():
        _write({"kind": "problem", "id": secrets.token_hex(6), "time": _now(), "where": where, "problem": str(what)[:500], "version": VERSION})


def judge(task, worked, note=""):
    """The tester says whether it really did what they wanted. That counts more than what Wisp thinks."""
    if on() and re.fullmatch("[0-9a-f]{12}", str(task)):
        _write({"kind": "verdict", "id": task, "time": _now(), "worked": "yes" if worked is True else "no", "note": " ".join(str(note).split())[:500]})


def recover():
    """If Wisp ended in the middle of a task last time, that is worth knowing."""
    if doing := store.settings()["doing"]:
        store.save_setting("doing", "")
        if on():
            _write({**dict.fromkeys(("mode", "steps", "answer", "seconds", "seconds_to_first_word", "seconds_waiting_for_a_click", "asked_before")), "kind": "task", **json.loads(doing), "outcome": "failed", "problem": "Wisp ended before it was finished", "version": VERSION})


def lines():
    """Everything written down so far. A line cut short by a power failure is left out."""
    found = []
    if _file().exists():
        for line in _file().read_text().splitlines():
            try:
                found.append(json.loads(line))
            except ValueError:
                pass
    return found


def _write(line):
    data = (json.dumps(_full(line), ensure_ascii=False) + "\n").encode()
    try:
        with _writing, open(_file(), "ab", opener=lambda path, how: os.open(path, how, 0o600)) as file:  # only this Mac user can read it
            file.write(data)
    except OSError:
        pass  # a full disk must not stop Wisp itself


def _full(value):
    """Private words are taken out, and nothing is ever left blank."""
    if isinstance(value, dict):
        return {name: part if name in ("id", "time") else _full(part) for name, part in value.items()} or "none"
    if isinstance(value, list):
        return [_full(part) for part in value] or "none"
    if isinstance(value, str):
        return _clean(value) or "none"
    return "none" if value is None else value


def _clean(text):
    for private, instead in HIDDEN:
        text = private.sub(instead, text)
    return text.strip()


def _file():
    return store.DATABASE.parent / "test-record.jsonl"


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


# ---------- The file to send ----------


def save(target):
    """Everything so far, locked, so that it can be sent by mail or chat. The unlocked text never touches the disk outside Wisp's own folder."""
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    chip = subprocess.run(["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
    about = {"kind": "about", **_answer(), "saved": _now(), "version": VERSION, "mac": {"chip": chip or "unknown", "memory_gb": round(memory), "macos": platform.mac_ver()[0]}}
    text = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in (about, *lines()))
    lock = ["/usr/bin/openssl", "cms", "-encrypt", "-binary", "-aes256", "-outform", "DER", "-out", str(target), "-recip", str(LOCK), "-keyopt", "rsa_padding_mode:oaep"]
    if subprocess.run(lock, input=text.encode(), capture_output=True).returncode:
        raise ValueError("The file could not be locked, so it was not saved.")
