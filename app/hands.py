"""Works in another app: writes a new note, opens a note by its title, reads it and adds text. So far only in Notes.

It uses the names macOS gives to buttons and fields (Accessibility). It takes no pictures of the screen and leaves the
mouse and the keyboard alone. Only NEW and LIST can be pressed, so nothing can be deleted, shared or shut down,
and text is only ever added at the end."""

import re
import subprocess
import time

import objc
from AppKit import NSRunningApplication

import safety

NOTES, NEW, LIST = "com.apple.Notes", "New Note", "Notes"  # the app's fixed identity, and its only two buttons that can be pressed
SHOWN = 3_000  # letters of a note handed to the model
SECONDS = 6  # how long to wait for the app
MOST = 5_000  # parts of a window to look through

_mac = {}


def new_note(title, text=""):
    title, text = title.strip(), text.strip()
    whole = text if _same(_first_line(text), title) else f"{title}\n{text}".strip()
    if not whole:
        raise ValueError("a new note needs a title or some text")

    def do():
        running, window = _start(NOTES)
        _press(running, NEW)
        page = _wait(lambda: _page(window(), lambda shown: not shown.strip()), "a new note did not open")
        _add(page, whole)
        return f"Wrote the note {_first_line(whole)}", f"The new note says:\n{whole}"

    return _asked("Write a new note?", whole, "Goes into the Notes app.", "Write", do)


def add_to_note(title, text):
    if not text.strip():
        raise ValueError("there is no text to add")

    def do():
        name, page = _open(title)
        _add(page, text.strip())
        return f"Added it to the note {name}", f"The note {name} now says:\n{_shown(page)}"

    return _asked("Add this to a note?", f"{title}\n+ {text.strip()}", "Goes at the end of the note. Nothing in it is replaced.", "Add", do)


def read_note(title):
    def do():
        name, page = _open(title)
        return f"Read the note {name}", f"The note {name} says:\n{_shown(page)}"

    return _asked("Read this note?", title, "Opens it in the Notes app and reads its text.", "Read", do)


def _asked(*card_and_do):
    """The card's words and what to do, once it is clear that this is about a note and macOS allows it."""
    title = card_and_do[1].partition("\n")[0]
    if not title.strip():
        raise ValueError("the title of the note is missing")
    if file := re.search(r"[\w-]+\.(txt|md|csv|tsv|json|html|py|pdf|docx?|xlsx?|rtf)\b", title, re.I):
        raise ValueError(f"{file[0]} is a file, not a note. Use add_to_file, write_file or read_file")
    if not _allowed():
        raise safety.NotAllowed("macOS has to allow this first. Tell the user: open System Settings, Privacy & Security, Accessibility, switch on Wisp, then ask again.")
    return card_and_do


def _allowed():
    """Whether the user has let Wisp use other apps. The first time, macOS shows them where."""
    _load()
    return bool(_mac["trusted"]({"AXTrustedCheckOptionPrompt": True}))


def _load():
    if _mac:
        return
    bundle, found = objc.loadBundle("ApplicationServices", {}, "/System/Library/Frameworks/ApplicationServices.framework", scan_classes=False), {}
    element, value = b"^{__AXUIElement=}", b"^{__AXValue=}"
    objc.loadBundleFunctions(bundle, found, [("AXUIElementGetTypeID", b"Q"), ("AXValueGetTypeID", b"Q")])
    objc.registerCFSignature("AXUIElementRef", element, found["AXUIElementGetTypeID"]())
    objc.registerCFSignature("AXValueRef", value, found["AXValueGetTypeID"]())
    ours = {"retval": {"already_cfretained": True}}
    objc.loadBundleFunctions(bundle, found, [
        ("AXIsProcessTrustedWithOptions", b"Z@"),
        ("AXUIElementCreateApplication", element + b"i", "", ours),
        ("AXUIElementSetMessagingTimeout", b"i" + element + b"f"),
        ("AXUIElementCopyAttributeValue", b"i" + element + b"@o^@", "", {"arguments": {2: {"type_modifier": b"o", "already_cfretained": True}}}),
        ("AXUIElementSetAttributeValue", b"i" + element + b"@@"),
        ("AXUIElementPerformAction", b"i" + element + b"@"),
        ("AXValueCreate", value + b"In^{_CFRange=qq}", "", ours),
    ])  # fmt: skip
    _mac.update({
        "trusted": found["AXIsProcessTrustedWithOptions"], "app": found["AXUIElementCreateApplication"], "patience": found["AXUIElementSetMessagingTimeout"],
        "get": found["AXUIElementCopyAttributeValue"], "set": found["AXUIElementSetAttributeValue"], "press": found["AXUIElementPerformAction"], "range": found["AXValueCreate"],
    })  # fmt: skip


def _get(part, what):
    problem, value = _mac["get"](part, what, None)
    return None if problem else value


def _parts(part, role):
    """Every part of this kind inside a window or menu."""
    waiting, seen = [part], 0
    while waiting and seen < MOST:
        part, seen = waiting.pop(0), seen + 1
        if _get(part, "AXRole") == role:
            yield part
        waiting += _get(part, "AXChildren") or []


def _wait(ready, problem):
    ends = time.monotonic() + SECONDS
    while time.monotonic() < ends:
        if found := ready():
            return found
        time.sleep(0.1)
    raise ValueError(problem)


def _start(identifier):
    """Show the app, and return it together with a way to get its window in front."""
    subprocess.run(["open", "-b", identifier], check=True, capture_output=True, timeout=20)
    process = _wait(lambda: next(iter(NSRunningApplication.runningApplicationsWithBundleIdentifier_(identifier)), None), "the app did not start")
    running = _mac["app"](process.processIdentifier())
    _mac["patience"](running, 2.0)
    window = lambda: _get(running, "AXMainWindow") or next(iter(_get(running, "AXWindows") or []), None)
    _wait(window, "the app shows no window")
    return running, window


def _open(title):
    """Open the note with this title and make sure it is the one on the screen."""
    running, _ = _start(NOTES)
    windows = lambda: _get(running, "AXWindows") or []
    for window in windows():
        if page := _page(window, lambda shown: _same(_first_line(shown), title)):  # it is open already
            _mac["press"](window, "AXRaise")
            return _first_line(_get(page, "AXValue")), page
    listed = lambda: next((window for window in windows() if next(_parts(window, "AXRow"), None)), None)
    if not listed():  # only single notes are open
        _press(running, LIST)
    window = _wait(listed, "the list of notes did not open")
    name, row = _find(window, title)
    _mac["set"](row, "AXSelected", True)
    return name, _wait(lambda: _page(window, lambda shown: _same(_first_line(shown), name)), f"the note {name} did not open")


def _shown(page):
    text = _get(page, "AXValue") or ""
    return text[:SHOWN] + ("\n[Only the first part is shown.]" if len(text) > SHOWN else "")


def _press(running, button):
    """Choose this from the app's menus. The first two are left out: the Apple menu and the app's own, with Quit in it."""
    for menu in (_get(_get(running, "AXMenuBar"), "AXChildren") or [])[2:]:
        for choice in _parts(menu, "AXMenuItem"):
            if _get(choice, "AXTitle") == button and _get(choice, "AXEnabled"):
                _mac["press"](choice, "AXPress")
                return
    raise ValueError(f"there is no {button} in the menus right now")


def _find(window, title):
    """The one row with this title in the list of notes. The list of folders does not count."""
    rows = [([_get(text, "AXValue") or "" for text in _parts(row, "AXStaticText")], row) for row in _parts(window, "AXRow") if _get(row, "AXSubrole") != "AXOutlineRow"]
    most = max((len(words) for words, _ in rows), default=0)  # a note shows its first words, the day, the folder and then its title
    rows = [(words[-1].strip(), row) for words, row in rows if words and (len(words) > 1 or most == 1)]  # a heading such as Today is alone
    close = [row for row in rows if _same(row[0], title)] or [row for row in rows if title.lower() in row[0].lower()]
    if len(close) != 1:
        names = ", ".join(name for name, _ in close[:8] or rows[:15])
        raise ValueError(f"several notes match: {names}" if close else f"no note called {title} is in the list. It shows: {names}")
    return close[0]


def _page(window, right):
    """The text of the open note, once it is the right one."""
    page = next(_parts(window, "AXTextArea"), None) if window else None
    return page if page and right(_get(page, "AXValue") or "") else None


def _add(page, text):
    """Put the cursor behind the last letter, so nothing that is selected gets replaced, then add the text there."""
    before = _get(page, "AXValue") or ""
    text = text if not before or before.endswith("\n") else f"\n{text}"
    problem = _mac["set"](page, "AXSelectedTextRange", _mac["range"](4, (len(before.encode("utf-16-le")) // 2, 0)))
    if problem or _get(page, "AXSelectedText"):
        raise ValueError("the cursor could not be put at the end")
    _mac["set"](page, "AXSelectedText", text)
    now = lambda: _get(page, "AXValue") or ""
    _wait(lambda: now().startswith(before) and text.strip() in now()[len(before) :], "the app did not take the text as it should. Tell the user to look at the note")


def _first_line(text):
    return next((line for line in text.splitlines() if line.strip()), "")


def _same(one, other):
    """Whether two titles mean the same note. People say "my shopping note" for a note called Shopping."""
    plain = lambda title: " ".join(word for word in re.findall(r"\w+", title.lower()) if word not in ("my", "the", "a", "note", "notes")) or title.strip().lower()
    return plain(one) == plain(other)
