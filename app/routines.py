"""What Wisp does by itself: the morning briefing and routines. This file decides what and when; main.py shows it and says it."""

import json
import re
from datetime import datetime, timedelta

import objc

import store

FIRST_HOUR = 5  # someone who is still up at 2 is not starting the day
LATE = timedelta(hours=1)  # a routine that is missed by more than this waits for its next day
WEEK = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
TIMES = {"noon": 12, "midnight": 0, "morning": 8, "afternoon": 14, "evening": 18, "night": 21}  # for "every morning" without a time


# ---------- The morning briefing ----------


def briefing_due(now):
    chosen = store.settings()
    return chosen["briefing"] == "on" and now.hour >= FIRST_HOUR and chosen["briefed"] != f"{now:%Y-%m-%d}"


def briefing(now, name, today, unused):
    """The words, put together without the model, so nothing in them is made up. today is what plans.today() found, or nothing."""
    part = "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening"
    lines = [f"Good {part}{f', {name}' if name else ''}! It's {now:%A %-d %B}."]
    if today is None:
        lines.append("I can't see your calendar and reminders yet. Ask me “what's on today?” and allow it once.")
    else:
        events, tasks = today
        if events:
            named = [title if all_day else f"{title} at {start:%H:%M}" for start, all_day, title in events]
            lines.append(f"Today: {_some(named)}.")
        if tasks:
            named = [title + (f" (was due {due:%A})" if due and due.date() < now.date() else " (due today)" if due and due.date() == now.date() else "") for title, due in tasks]
            lines.append(f"Still to do: {_some(named)}.")
        if not events or not tasks:
            lines.append("Your calendar is empty today." if tasks else "Nothing is left to do." if events else "Your calendar is empty and nothing is left to do.")
    if unused:
        named = [app.localizedName() for app, _ in unused]
        lines.append(f"I haven't seen you use {_some(named, 'or')} since {max(last for _, last in unused):%A}. Shall I close {'it' if len(named) == 1 else 'them'}?")
    return "\n\n".join(lines)


def _some(names, link="and", most=4):
    shown = names[:most] + ([f"{len(names) - most} more"] if len(names) > most else [])
    return f"{', '.join(shown[:-1])} {link} {shown[-1]}" if len(shown) > 1 else shown[0]


def plain_clock(words):
    """ "half past 6" is 6:30, "quarter to 7" is 6:45 and "tonight 9" is 9 pm today. macOS does not know these well."""
    words = re.sub(r"(?<=\d)(?=(?:in|at|on|this|today|tonight|tomorrow)\b)", " ", words, flags=re.I)  # the model writes "3in the afternoon"
    words = re.sub(r"\bhalf past (\d{1,2})\b", r"\1:30", words, flags=re.I)
    words = re.sub(r"\b(?:a )?quarter past (\d{1,2})\b", r"\1:15", words, flags=re.I)
    words = re.sub(r"\b(?:a )?quarter to (\d{1,2})\b", lambda found: f"{(int(found[1]) - 2) % 12 + 1}:45", words, flags=re.I)
    return re.sub(r"\btonight(?: at)? (\d{1,2}(?:[:.]\d\d)?)\b(?! ?[ap]\.?m)", r"today at \1 pm", words, flags=re.I)


# ---------- Routines: something the user wants again and again ----------


def saved():
    return json.loads(store.settings()["routines"])


def _save(routines):
    store.save_setting("routines", json.dumps(routines))


def describe(routine):
    days = "".join(map(str, routine["days"]))
    named = {"0123456": "Every day", "01234": "Every weekday", "56": "Every weekend"}.get(days) or "Every " + " and ".join(WEEK[day] for day in routine["days"])
    return f"{named} at {routine['at']}: {routine['what']}"


EVERY = r"\b(?:every|each) ?(?:single )?(?:\w*day|week|morning|afternoon|evening|night)s?\b(?:(?:,| and|,? or) \w+day)*|\bdaily\b"


def add_routine(what, when):
    """Returns a card's words and what to do after a yes."""
    what = " ".join(re.sub(EVERY, " ", what, flags=re.I).split()).strip(" ,.")[:300]  # when it runs, it should be done and not saved again
    if not what or asked_for(what):
        raise ValueError("what must only say what to do each time, without the days and the time")
    days, at = understand(when)
    now = datetime.now()
    routine = {"what": what, "days": days, "at": at, "last": f"{now:%Y-%m-%d}" if at <= f"{now:%H:%M}" else ""}  # one for an earlier time starts tomorrow

    def do():
        _save([*saved(), routine])
        return f"Saved the routine. {describe(routine)}", f"Saved: {describe(routine)}. It runs while Wisp is open. The user can remove it in Settings."

    return "Save this routine?", describe(routine), "Wisp does this by itself at that time, while it is open.", "Save", do


def remove_routine(what):
    words = set(re.findall(r"\w+", what.lower()))
    scores = [len(words & set(re.findall(r"\w+", describe(routine).lower()))) for routine in saved()]
    best = [number for number, score in enumerate(scores) if score and score == max(scores)]
    if len(best) != 1:
        raise ValueError(f"it is not clear which routine. There are: {'; '.join(map(describe, saved())) or 'none'}")
    routine = saved()[best[0]]

    def do():
        _save([each for each in saved() if each != routine])
        return f"Removed the routine. {describe(routine)}", "Removed."

    return "Remove this routine?", describe(routine), "It will not run any more.", "Remove", do


def due(now):
    """What the user wants done now, or nothing. Each one comes only once a day."""
    routines = saved()
    for routine in routines:
        hour, minute = map(int, routine["at"].split(":"))
        late = now - now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if now.weekday() in routine["days"] and routine["last"] != f"{now:%Y-%m-%d}" and timedelta(0) <= late < LATE:
            routine["last"] = f"{now:%Y-%m-%d}"
            _save(routines)
            return routine["what"]
    return None


def asked_for(question):
    """Whether this can only be a wish for a routine: something to do, on certain days, at a certain time."""
    if not re.search(r"\b(tell|give|remind|wake|read|show|check|open|play|say|let me know)\b", question, re.I) or re.match(r"\W*(what|when|which|do|did|does|is|are|was|why|how)\b", question, re.I):
        return False
    try:
        return bool(re.search(r"\b(every|each|daily)\b", question, re.I) and understand(question))
    except ValueError:
        return False


def own_words(when, asked):
    """What the user said counts, not what the model made of it: it likes to turn "every morning" into "every weekday"."""
    try:
        days, _ = understand(asked)
    except ValueError:
        return when
    try:
        same = understand(when)[0] == days and set(re.findall(r"\w+", when.lower())) <= set(re.findall(r"\w+", asked.lower()))
    except ValueError:
        same = False
    return when if same else asked


def understand(when):
    """Turn "every weekday at 9" into days (0 is Monday) and a time."""
    words = plain_clock(when.lower())
    days = [number for number, day in enumerate(WEEK) if re.search(rf"\b{day[:3]}({day[3:]})?s?\b", words, re.I)]
    if re.search(r"\b(every|each) ?(day|morning|afternoon|evening|night)\b|\bdaily\b", words):
        days = list(range(7))
    elif re.search(r"\b(week|work|working|school|college) ?days?\b", words):
        days = [0, 1, 2, 3, 4]
    elif "weekend" in words:
        days = [5, 6]
    elif not days and re.search(r"\b(every|each|all|daily|everyday)\b", words):
        days = list(range(7))
    if not days:
        raise ValueError("the days are not clear; ask the user which days, for example every day or every Monday")
    part = next((hour for name, hour in TIMES.items() if name in words), None)
    if clock := re.search(r"\b(\d{1,2})(?:[:.](\d\d))?\s*([ap])?\.?(?:m\b|o.?clock)?", words):
        hour, minute = int(clock[1]), int(clock[2] or 0)
        if hour < 12 and (clock[3] == "p" or not clock[3] and (part or 0) >= 12 or not clock[3] and part is None and hour < 7):  # "at 5" is hardly ever 5 in the morning
            hour += 12
        elif hour == 12 and (clock[3] == "a" or part == TIMES["night"]):
            hour = 0
    elif part is not None:
        hour, minute = part, 0
    else:
        raise ValueError("the time is not clear; ask the user at what time")
    if hour > 23 or minute > 59:
        raise ValueError("there is no such time; ask the user at what time")
    return days, f"{hour:02}:{minute:02}"


# ---------- Opening Wisp when the user logs in ----------


def _login_item():
    objc.loadBundle("ServiceManagement", {}, "/System/Library/Frameworks/ServiceManagement.framework", scan_classes=False)
    for call in (b"registerAndReturnError:", b"unregisterAndReturnError:"):
        objc.registerMetaDataForSelector(b"SMAppService", call, {"arguments": {2: {"type_modifier": b"o"}}})
    return objc.lookUpClass("SMAppService").mainAppService()


def opens_at_login():
    return _login_item().status() == 1


def open_at_login(on):
    """macOS keeps this list itself, in System Settings, General, Login Items. Returns a problem to show, or nothing."""
    item = _login_item()
    done, problem = item.registerAndReturnError_(None) if on else item.unregisterAndReturnError_(None)
    if on and item.status() == 2:
        return "macOS wants you to allow this once: System Settings, General, Login Items."
    return None if done else f"macOS did not allow it: {problem.localizedDescription() if problem else 'no reason given'}"
