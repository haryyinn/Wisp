"""Starts and stops the voice process (speech.py) and passes on what it hears.

What is heard becomes an ordinary message. Nothing here can approve, decide or run anything."""

import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import objc

from places import ROOT, SEALED
from places import VOICES as FILES

ENGINE = [sys.executable, "speech"] if SEALED else [sys.executable, "-u", str(ROOT / "app" / "speech.py")]
CACHE = Path(os.confstr(65538)).resolve()  # where macOS keeps prepared graphics code; Whisper is 5 to 10 s slower without it
OURS = CACHE / (objc.lookUpClass("NSBundle").mainBundle().bundleIdentifier() or "none")  # and where for programs inside a sealed app
SANDBOX = f"""(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write* (literal "/dev/null") (subpath "{CACHE}/com.apple.metal") (literal "{OURS}") (subpath "{OURS}/com.apple.metal"))"""
ASK = "Allow the microphone for Wisp in System Settings, Privacy & Security, Microphone. Then try again."
MISSING = "The voice files are not on this Mac yet. README.md says how to get them."

VOICES = {"Heart": 3, "Bella": 2, "Emma": 21, "Puck": 18, "Michael": 16, "George": 26}  # Kokoro's numbers for them
OWN = {"tumbri": "Heart", "pyrel": "Puck", "aqualin": "Emma"}  # each creature's own voice, unless another is chosen


class Voice:
    """Call these from any thread. What happens comes back through on_event(name, details)."""

    def __init__(self, on_event):
        self._on_event = on_event
        self._engine = None
        self._lock = threading.Lock()
        self._asked = None  # the press of the button that still counts

    def listen(self, names):
        """Open the microphone. It closes when the user has finished speaking. The first time, macOS asks whether it may."""
        press = self._asked = object()

        def answer(allowed):
            if press is self._asked:  # not cancelled, or pressed again, while macOS was asking
                self._order("listen", names=names) if allowed else self._on_event("problem", {"text": ASK})

        may_listen(answer)

    def wait(self, names):
        """Listen for "Hey Wisp", if macOS already allows the microphone. This never asks for it."""
        if FILES.exists() and microphone().authorizationStatusForMediaType_("soun") == 3:
            self._order("wait", names=names)

    def hold(self):
        """The button is being held: do not stop at a pause."""
        self._order("hold", start=False)

    def finish(self):
        self._order("finish", start=False)

    def cancel(self):
        self._asked = None
        self._order("cancel", start=False)

    def say(self, text, voice):
        """Say this after whatever is being said."""
        self._order("say", text=text, speaker=VOICES[voice])

    def greet(self, text, voice):
        """Say hi after "Hey Wisp", with the microphone open."""
        self._order("greet", text=text, speaker=VOICES[voice])

    def warm(self):
        """An answer is coming, so get the voice ready."""
        self._order("warm")

    def end(self):
        self._order("end", start=False)

    def hush(self):
        self._order("hush", start=False)

    def quit(self):
        """End the voice process. Its memory is free at once, and the microphone is off."""
        with self._lock:
            engine, self._engine = self._engine, None
        if engine:
            engine.kill()

    def _order(self, order, start=True, **details):
        if start and not FILES.exists():
            return self._on_event("problem", {"text": MISSING})
        with self._lock:
            if not self._engine or self._engine.poll() is not None:
                if not start:
                    return
                self._engine = subprocess.Popen(
                    ["/usr/bin/sandbox-exec", "-p", SANDBOX, *ENGINE],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
                )  # fmt: skip
                threading.Thread(target=self._read, args=(self._engine,), daemon=True).start()
            try:
                self._engine.stdin.write(json.dumps({"do": order, **details}) + "\n")
            except OSError:  # it ended just now; the next order starts a new one
                pass

    def _read(self, engine):
        for line in engine.stdout:
            event = json.loads(line)
            if engine is self._engine:
                self._on_event(event.pop("event"), event)
        if engine is self._engine:
            self._on_event("off", {"well": engine.wait() == 0})


class Reader:
    """Turns an answer that is still being written into sentences to say. What only makes sense on screen is left out."""

    LONGEST = 120  # letters Kokoro says in one go
    FIRST = 50  # the first bit is shorter, so that the voice starts sooner

    def __init__(self, say):
        self._say = say
        self._text = ""
        self._skipping = None  # what ends the code or formula it is in
        self._started = self._pointed = False

    def add(self, piece):
        self._text += piece
        while part := self._next():
            self._read(part)

    def finish(self):
        """The answer, or this part of it, is complete."""
        self.add("\n")

    def _next(self):
        """Take the next line or sentence off the text, or nothing if none is complete yet."""
        line, newline, _ = self._text.partition("\n")
        whole = line.strip()
        if newline:
            end = len(line) + 1
        if self._skipping or re.match(r"\s*(```|~~~|\||\\\[|\$\$)", line):
            return self._take(end) if newline else None
        for found in re.finditer(r"""[.!?…:]["')\]*_]*\s+(?=\S)""", line):
            if found.end() > 12 and not re.search(r"\b(Mr|Mrs|Ms|Dr|St|vs|etc|e\.g|i\.e|No)\.\W*$", line[: found.end()]):
                return self._take(found.end())
        limit = self.LONGEST if self._started else self.FIRST
        if len(whole) > limit and (cut := max(line.rfind(", ", 20, limit + 1), line.rfind(" ", 20, limit + 1) if len(line) > self.LONGEST else -1)) > 0:
            return self._take(cut + 1)
        return self._take(end) if newline else None

    def _take(self, end):
        part, self._text = self._text[:end], self._text[end:]
        return part

    def _read(self, part):
        line = part.strip()
        if self._skipping:
            if self._skipping in line:
                self._skipping = None
            return
        for start, stop in (("```", "```"), ("~~~", "~~~"), ("\\[", "\\]"), ("$$", "$$"), ("|", "")):
            if line.startswith(start):
                self._skipping = stop if stop and stop not in line[len(start) :] else None
                if not self._pointed:
                    self._pointed = self._started = True
                    self._say("I have put that on your screen.")
                return
        if spoken := _spoken(line):
            self._started = True
            self._say(spoken)


def _spoken(text):
    """The same words without marks that are only for the eye."""
    text = re.sub(r"\\\((.*?)\\\)", lambda formula: _formula(formula[1]), text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # a link: only its name
    text = re.sub(r"https?://(?:www\.)?([^\s/)]+)\S*", r"\1", text)
    text = re.sub(r"^\s*(?:#+|[-*•>]|\[[ x]\])\s+", "", text)
    text = re.sub(r"[*`#~]|(?<!\w)_|_(?!\w)", "", text)
    text = re.sub(r"[\u2190-\u2bff\ufe0f\u200d\U0001f000-\U0001faff]", "", text)  # arrows and emoji
    text = " ".join(text.split())
    return text if re.search(r"\w", text) else ""


def _formula(text):
    """Simple formulas can be said."""
    for sign, words in ((r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"\1 over \2"), (r"\\sqrt\{([^{}]*)\}", r"the square root of \1"), (r"\^\{?2\}?", " squared"), (r"\^\{?3\}?", " cubed"),
                        (r"\^\{([^{}]*)\}|\^(\w)", r" to the power \1\2"), (r"\\(times|cdot)", " times "), (r"\\div|/", " divided by "), (r"\\pm", " plus or minus "), (r"\\leq?", " is at most "),
                        (r"\\geq?", " is at least "), (r"\\neq", " is not "), (r"\\approx", " is about "), (r"\\%", " percent"), ("=", " equals "), (r"\+", " plus "), (r"[-−]", " minus "), (r"\\text\{([^{}]*)\}", r"\1"), (r"\\([a-zA-Z]+)", r"\1"), (r"[\\{}]", " ")):  # fmt: skip
        text = re.sub(sign, words, text)
    return text


def microphone():
    objc.loadBundle("AVFoundation", {}, "/System/Library/Frameworks/AVFoundation.framework")
    return objc.lookUpClass("AVCaptureDevice")


def may_listen(then):
    """macOS answers 3 for yes and 0 when the user was never asked."""
    device = microphone()
    allowed = device.authorizationStatusForMediaType_("soun")
    if allowed != 0:
        return then(allowed == 3)
    block = {"callable": {"retval": {"type": b"v"}, "arguments": {0: {"type": b"^v"}, 1: {"type": b"Z"}}}}
    objc.registerMetaDataForSelector(b"AVCaptureDevice", b"requestAccessForMediaType:completionHandler:", {"arguments": {3: block}})
    device.requestAccessForMediaType_completionHandler_("soun", lambda yes: then(bool(yes)))
