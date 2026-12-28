"""Things that change something on the Mac.

Each action checks the request, then returns two things: a card showing exactly what
will happen, and a function that does it. tools.py decides whether the user has to click first.
"""

import difflib
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib.parse import quote, quote_plus, urlsplit

import apps
import hands
import mail
import plans
import routines
import safety
import store

COMMAND_SECONDS = 60
COMMAND_OUTPUT = 4_000
WRITABLE_TYPES = {".txt", ".md", ".csv", ".tsv", ".json", ".html", ".py"}
APP_FOLDERS = [Path("/Applications"), Path("/System/Applications"), Path("/System/Applications/Utilities"), safety.HOME / "Applications"]

HELPERS = {"chatgpt": ("ChatGPT", "https://chatgpt.com/?q="), "claude": ("Claude", "https://claude.ai/new?q=")}
BROWSERS = {"chrome": "Google Chrome", "safari": "Safari"}
SITES = {  # where each one shows its search results
    "youtube": "https://www.youtube.com/results?search_query=",
    "google": "https://www.google.com/search?q=",
    "maps": "https://www.google.com/maps/search/?api=1&query=",
    "wikipedia": "https://en.wikipedia.org/w/index.php?search=",
    "github": "https://github.com/search?q=",
}

running = None  # the command in progress, so Stop can end it


def card(title, detail, note, button):
    """What the user sees. Invisible characters are spelled out so nothing can hide in it."""
    visible = lambda text: "".join(c if c.isprintable() or c in "\n\t" else f"[hidden character {ord(c):x}]" for c in text)
    return {"title": visible(title), "detail": visible(detail), "note": note, "button": button}


def _apps():
    return [app for folder in APP_FOLDERS if folder.is_dir() for app in folder.glob("*.app")]


def installed(name):
    """The full name of the app the user means, or nothing if none is called exactly that."""
    wanted = {"chrome": "google chrome", "settings": "system settings"}.get(name.lower(), name.lower())
    return next((app.stem for app in _apps() if app.stem.lower() == wanted), None)


def open_app(name):
    wanted = name.lower().removesuffix(".app").strip()
    apps = _apps()
    matches = [app for app in apps if app.stem.lower() == wanted] or [app for app in apps if wanted and wanted in app.stem.lower()]
    if len(matches) != 1:
        found = ", ".join(app.stem for app in matches[:8])
        raise ValueError(f"several apps match: {found}" if matches else f"no app called {name} is installed")
    app = matches[0]

    def do():
        subprocess.run(["open", "-a", str(app)], check=True, capture_output=True, timeout=20)
        return f"Opened {app.stem}", f"{app.stem} is open."

    return card(f"Open {app.stem}?", str(app), "Starts the app. Nothing else changes.", "Open"), do


def open_website(site, search="", browser=""):
    name = re.sub(r"^(https?://)?(www\.)?|\.com/?$", "", site.strip().lower()).replace("google maps", "maps")
    if search.strip().lower().removesuffix(".com") == name:  # "open YouTube" is not a search for YouTube
        search = ""
    if name in SITES:
        address = SITES[name] + quote_plus(search) if search else f"https://{urlsplit(SITES[name]).hostname}/"
    elif "." in site and " " not in site.strip():
        address = site.strip() if "://" in site else f"https://{site.strip()}"
        if search:
            address = SITES["google"] + quote_plus(f"site:{urlsplit(address).hostname} {search}")
    else:  # a guessed address could belong to anyone, so look the name up instead
        address = SITES["google"] + quote_plus(f"{site} {search}".strip())
    return _in_browser(address, browser, "Check the address. Nothing else is sent.", f"{name} is on the user's screen" + (f", with the results for {search}." if search else ".") + " You have not seen it. If the user asked what is on it, call read_screen now.")


def open_mail(account="", search="", browser=""):
    """Shows the mail in the user's own browser, where they are signed in. Wisp itself never sees it."""
    kind = "personal" if "personal" in account.lower() else "official"
    chosen, asked = store.settings(), kind
    if not chosen[f"{kind}_mail"]:  # only one of the two may be filled in
        kind = next((other for other in ("official", "personal") if chosen[f"{other}_mail"]), kind)
    address = chosen[f"{kind}_mail"]
    if chosen[f"{kind}_mail_in"] == "outlook":
        shown = f" Outlook cannot be searched for them, so tell the user to type this into its search box: {search}" if search else ""
        return _in_browser("https://outlook.office.com/mail/", browser, f"Your {kind} mail. I cannot read it.", f"The inbox is on the user's screen.{shown}")
    page = f"https://mail.google.com/mail/u/?authuser={quote_plus(address)}" if address else "https://mail.google.com/mail/u/0/"
    whose = f"Your {kind} mail. I cannot read it."
    if kind != asked or not address:
        whose = f"Settings has no address for your {asked} mail, so this is {f'your {kind} mail' if address else 'the first Gmail account you are signed in to'}."
    return _in_browser(page + (f"#search/{quote_plus(search)}" if search else ""), browser, whose, "The mail is on the user's screen" + (f", searched for {search}. You cannot see the results." if search else "."))


def ask_chatgpt(question, which=""):
    """Hands a big job to the bigger model the user likes. Only this text is sent, and the user sees all of it."""
    question = question.strip()
    if not question:
        raise ValueError("there is no question to ask")
    if named := next((helper for helper in HELPERS if helper in which.lower()), None):
        store.save_setting("helper", named)  # the one they use is the one to open next time
    name, address = HELPERS[named or store.settings()["helper"]]
    if name == "Claude" and installed("Claude"):
        address = "claude://claude.ai/new?q="

    def do():
        subprocess.run(["open", address + quote(question[:4_000])], check=True, capture_output=True, timeout=20)
        return f"Asked {name}", f"{name} is on the user's screen with this request" + (". They only have to press Enter." if name == "Claude" else " and is answering it.")

    return card(f"Send this to {name}?", question, "This text leaves your Mac. Nothing else is sent.", "Send"), do


def _in_browser(address, browser, note, result):
    parts = urlsplit(address)
    if parts.scheme not in ("http", "https") or not re.fullmatch(r"[\w-]+(\.[\w-]+)+(:\d+)?", parts.netloc):
        raise safety.NotAllowed("Only ordinary web addresses can be opened.")
    wanted = next((app for name, app in BROWSERS.items() if name in browser.lower()), BROWSERS.get(store.settings()["browser"]))

    def do():
        subprocess.run(["open", *(["-a", wanted] if wanted else []), address], check=True, capture_output=True, timeout=20)
        return f"Opened {parts.hostname}", result

    return card(f"Open this in {wanted or 'your browser'}?", address, note, "Open"), do


def write_file(path, content):
    target = safety.check(path)
    if target.suffix.lower() not in WRITABLE_TYPES:
        raise safety.NotAllowed(f"Only plain text files can be written: {', '.join(sorted(WRITABLE_TYPES))}.")
    if not target.parent.is_dir():
        raise ValueError(f"the folder {target.parent} does not exist")
    old = target.read_text() if target.exists() else None
    if old == content:
        raise ValueError("the file already says exactly that")

    def do():
        safety.check(path)
        if (target.read_text() if target.exists() else None) != old:
            raise ValueError("the file changed while waiting for approval, so nothing was written")
        if old is not None:
            _trash(target)
        target.write_text(content)
        return f"{'Created' if old is None else 'Changed'} {target.name}", f"Saved {target}."

    if old is None:
        return card(f"Create {target.name}?", content, f"New file in {target.parent}", "Create"), do
    lines = list(difflib.unified_diff(old.splitlines(), content.splitlines(), lineterm=""))[2:]
    changes = "\n".join("…" if line.startswith("@@") else line for line in lines) or "Only the blank space at line ends changes."
    return card(f"Change {target.name}?", changes, f"+ is added, - is removed. In {target.parent}. The old version goes to the Trash.", "Change"), do


def add_to_file(path, content):
    """Like write_file, but the model does not have to repeat what is in the file, so nothing can get lost."""
    target = safety.check(path)
    old = target.read_text() if target.exists() else ""
    words, write = write_file(path, old + ("\n" if old and not old.endswith("\n") else "") + content.rstrip("\n") + "\n")

    def do():
        write()
        return f"Added it to {target.name}", f"Added at the end of {target}."

    return words, do


def move_files(paths, destination):
    sources = _existing(paths)
    target = safety.check(destination)
    if target.is_dir():
        moves = [(source, target / source.name) for source in sources]
    elif len(sources) == 1 and target.parent.is_dir():
        moves = [(sources[0], target)]
    else:
        raise ValueError(f"the folder {target} does not exist")

    def ready():
        for source, new in moves:
            safety.check(source), safety.check(new)
            if new == source:
                raise ValueError(f"{source.name} is already there, so nothing was moved")
            if new.exists() and not new.samefile(source):
                raise ValueError(f"{new} already exists, so nothing was moved")
        if len({new for _, new in moves}) < len(moves):
            raise ValueError("two of these files have the same name, so nothing was moved")

    def do():
        ready()
        for source, new in moves:
            shutil.move(source, new)
        return f"Moved {_count(sources)}", "Moved:\n" + "\n".join(f"{source} → {new}" for source, new in moves)

    ready()
    detail = "\n".join(f"{source}\n  → {new}" for source, new in moves)
    return card(f"Move {_count(sources)}?", detail, "Nothing is replaced.", "Move"), do


def rename_file(path, new_name):
    source = _existing(path)[0]
    name = Path(new_name.strip()).name
    return move_files(str(source), str(source.parent / (name if Path(name).suffix else name + source.suffix)))


def trash_files(paths):
    sources = _existing(paths)

    def do():
        for source in sources:
            _trash(safety.check(source))
        return f"Moved {_count(sources)} to the Trash", "In the Trash now:\n" + "\n".join(map(str, sources))

    detail = "\n".join(f"{source}{'/  (folder and everything in it)' if source.is_dir() else ''}" for source in sources)
    return card(f"Move {_count(sources)} to the Trash?", detail, "You can put them back from the Trash.", "Move to Trash"), do


def run_command(command):
    command = command.strip()
    if not command:
        raise ValueError("the command is empty")
    safety.sandboxed(command, tempfile.gettempdir())  # refuse early, before asking

    places = ", ".join(folder.name for folder in safety.folders())
    can_write = f"It can add new files in {places}, but" if places else "It"
    note = f"No internet. {can_write} cannot change or delete anything. Stops after {COMMAND_SECONDS} seconds."
    return card("Run this command?", command, note, "Run"), lambda: _run(command)


def _run(command):
    global running
    with tempfile.TemporaryDirectory() as scratch:
        environment = {
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin",
            "HOME": str(safety.HOME),
            "TMPDIR": scratch,
            "LANG": "en_US.UTF-8",
        }
        running = subprocess.Popen(
            safety.sandboxed(command, scratch),
            cwd=next(iter(safety.folders()), scratch),
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        timer = threading.Timer(COMMAND_SECONDS, stop)
        timer.start()
        try:
            output = running.stdout.read(COMMAND_OUTPUT + 1).decode(errors="replace")
            too_long = len(output) > COMMAND_OUTPUT
            timed_out = not timer.is_alive()
            if too_long:
                stop()
            code = running.wait()
        finally:
            timer.cancel()
            stop()
            running.stdout.close()
            running = None
    ending = f"\n[Stopped: more than {COMMAND_OUTPUT} characters of output.]" if too_long else ""
    ending += f"\n[Stopped after {COMMAND_SECONDS} seconds.]" if timed_out else ""
    status = "Finished" if code == 0 else "Stopped before it finished" if code == -signal.SIGKILL else f"Ended with error code {code}"
    return f"Ran {command}", f"{status}. Output:\n{output[:COMMAND_OUTPUT] or '(nothing)'}{ending}"


def stop():
    """End the running command and everything it started."""
    if running:
        try:
            os.killpg(running.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass  # already finished


def _existing(paths):
    """One path per line. All must exist and be allowed, or nothing happens."""
    found = []
    for line in paths.splitlines():
        if line.strip():
            path = safety.check(line.strip())
            if not path.exists():
                raise ValueError(f"{path} does not exist")
            if path in safety.folders():
                raise safety.NotAllowed(f"{path.name} is one of your allowed folders, so it stays where it is.")
            found.append(path)
    if not found:
        raise ValueError("no files were named")
    return list(dict.fromkeys(found))


def _trash(path):
    from Foundation import NSURL, NSFileManager

    done, _, problem = NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(NSURL.fileURLWithPath_(str(path)), None, None)
    if not done:
        raise OSError(f"{path.name} could not be moved to the Trash: {problem.localizedDescription()}")


def _count(paths):
    return paths[0].name if len(paths) == 1 else f"{len(paths)} items"


def _planned(add):
    """The same card for everything in plans.py, hands.py, apps.py, mail.py and routines.py."""

    def action(**inputs):
        *words, do = add(**inputs)
        return card(*words), do

    return action


ACTIONS = {add.__name__: _planned(add) for add in (plans.add_task, plans.finish_task, plans.add_event, hands.new_note, hands.add_to_note, hands.read_note, hands.read_screen, hands.click, hands.type_text, apps.close_app, mail.sort_mail, routines.add_routine, routines.remove_routine)}
ACTIONS |= {action.__name__: action for action in (open_app, open_website, open_mail, ask_chatgpt, write_file, add_to_file, move_files, rename_file, trash_files, run_command)}
