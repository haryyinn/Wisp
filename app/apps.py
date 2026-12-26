"""The apps that are open on this Mac: closing them, and noticing which ones go unused. Only their names and when they were last in front are kept."""

import os
import re
import subprocess
import time
from datetime import datetime, timedelta

import AppKit

import store

SECONDS = 4  # how long an app gets to close
UNUSED = 2  # hours, when the user asks for it
NICKNAMES = {"chrome": "google chrome", "settings": "system settings", "vs code": "visual studio code", "word": "microsoft word", "excel": "microsoft excel", "powerpoint": "microsoft powerpoint"}

_started = datetime.now()  # what happened before this, Wisp did not see


def _open():
    """Every app with a Dock icon, without Wisp itself and the Finder, which macOS needs."""
    running = AppKit.NSWorkspace.sharedWorkspace().runningApplications()
    return [app for app in running if app.activationPolicy() == 0 and app.processIdentifier() != os.getpid() and app.bundleIdentifier() != "com.apple.finder"]


def _names(app):
    """An app can have another name in the Dock than in the Applications folder."""
    return {(app.localizedName() or "").lower(), app.bundleURL().lastPathComponent().lower().removesuffix(".app") if app.bundleURL() else ""} - {""}


def names():
    return _list(_open()) if _open() else "no apps"


def find(name):
    """The open app the user means, or nothing if it is not clear."""
    wanted = re.sub(r"^(the|my)\s+|(\.app|\s+app)$", "", name.strip().lower())
    wanted = NICKNAMES.get(wanted, wanted)
    running = _open()
    found = [app for app in running if wanted in _names(app)] or [app for app in running if wanted and any(wanted in each for each in _names(app))]
    return found[0] if len(found) == 1 else None


def close_app(names):
    """Returns a card's words and what to do after a yes. Apps close the normal way, so one with unsaved work can still ask."""
    wanted = " ".join(names.split()).lower()
    kept = []
    if re.search(r"\bunused\b", wanted):
        found = [app for app, _ in unused(UNUSED, only_seen=True)]
        if not found:
            watched = (datetime.now() - _started) / timedelta(hours=1)
            raise ValueError("every open app was used in the last 2 hours" if watched >= UNUSED else "Wisp has not been awake for 2 hours yet, so it cannot tell which apps are unused. Ask the user to name them")
    elif everything := re.fullmatch(r"(?:all|every)\b(?: (?:open )?apps?)?(?: (?:except|but)(?: for)? (.+))?", wanted):
        spared = [app for name in re.split(r",|\band\b", everything[1] or "") if (app := find(name))]
        kept = [app for app in _open() if _names(app) & _keep()]
        found = [app for app in _open() if app not in spared and app not in kept]
    else:
        found = []
        for name in filter(None, (part.strip() for part in re.split(r"[\n,]", names))):
            if name.lower() in ("wisp", "finder"):
                raise ValueError("Wisp closes when the user says “go to sleep”" if name.lower() == "wisp" else "macOS needs the Finder, so it stays open")
            if not (app := find(name)):
                raise ValueError(f"no open app is called {name}. Open now: {', '.join(app.localizedName() for app in _open()) or 'none'}. A website is only a tab in the browser")
            found.append(app)
    if not found:
        raise ValueError("there is no app to close")

    def do():
        for app in found:
            app.terminate()
        ends = time.monotonic() + SECONDS
        while time.monotonic() < ends and any(map(_alive, found)):
            time.sleep(0.1)
        left = [app for app in found if _alive(app)]
        closed = [app for app in found if app not in left]
        said = [f"Closed {_list(closed)}"] if closed else []
        said += [f"{_list(left)} {'is' if len(left) == 1 else 'are'} still open and may be asking you to save something"] if left else []
        note = f" Left open, as chosen in Settings: {_list(kept)}." if kept else ""
        return ". ".join(said), ". ".join(said) + "." + note

    return "Close this?" if len(found) == 1 else "Close these?", "\n".join(app.localizedName() for app in found), "Closes the normal way, so an app with unsaved work can still ask you.", "Close", do


def _alive(app):
    try:
        os.kill(app.processIdentifier(), 0)  # 0 sends nothing, it only asks whether the app is there
        return True
    except OSError:
        return False


def _list(apps):
    *most, last = [app.localizedName() for app in apps]
    return f"{', '.join(most)} and {last}" if most else last


# ---------- Noticing what goes unused ----------


def watch():
    """Notice every switch to another app from now on."""
    centre, switched = AppKit.NSWorkspace.sharedWorkspace().notificationCenter(), AppKit.NSWorkspaceDidActivateApplicationNotification
    centre.addObserverForName_object_queue_usingBlock_(switched, None, None, lambda note: _used(note.userInfo()[AppKit.NSWorkspaceApplicationKey]))


def notice():
    """The app in front is being used, and one that was never seen before counts from now."""
    known = store.apps_used()
    for app in _open():
        if app.isActive() or app.localizedName() not in known:
            _used(app)


def _used(app):
    if app.localizedName():
        store.save_app_used(app.localizedName(), datetime.now().isoformat(timespec="seconds"))


def unused(hours, only_seen=False):
    """Open apps that were not in front for this long, with the last time they were. An app that plays sound, or that the user wants to keep, is never one.
    only_seen counts only the time in which Wisp was open too, because it cannot know what happened before."""
    known, playing = store.apps_used(), _playing()
    found = []
    for app in _open():
        last = datetime.fromisoformat(known.get(app.localizedName(), datetime.now().isoformat()))
        last = max(last, _started) if only_seen else last
        place = app.bundleURL().path() if app.bundleURL() else "/nowhere"
        plays = any(program.startswith(place + "/") or "WebKit" in program and app.bundleIdentifier() == "com.apple.Safari" for program in playing)
        if datetime.now() - last >= timedelta(hours=hours) and not app.isActive() and not plays and not _names(app) & _keep():
            found.append((app, last))
    return found


def _keep():
    return {name.strip().lower() for name in store.settings()["keep_open"].split(",")}


def _playing():
    """The programs that make a sound right now. macOS stays awake for them and says for whom."""
    awake = subprocess.run(["pmset", "-g", "assertions"], capture_output=True, text=True, timeout=10).stdout
    numbers = re.findall(r"com\.apple\.audio[^\n]*\n\s*Created for PID: (\d+)", awake)
    return subprocess.run(["ps", "-o", "comm=", "-p", ",".join(numbers)], capture_output=True, text=True, timeout=10).stdout.splitlines() if numbers else []
