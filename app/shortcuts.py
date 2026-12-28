"""Everyday requests that are clear without the model, so they happen at once. Everything else goes to the model."""

import random
import re

import actions
import apps
import store

SITES = {"youtube": "YouTube", "google": "Google", "google maps": "Google Maps", "maps": "Google Maps", "wikipedia": "Wikipedia", "github": "GitHub"}
POLITE = re.compile(r"^(?:(?:hey|hi|ok|okay|wisp|please|now|just|so|(?:can|could|will|would) you|i want you to|go ahead and)\b[\s,]*)+|[\s,]*(?:please|for me|now|thanks|thank you|wisp|[.!?])+$", re.I)
OPEN = r"(?:open|launch|start|go to|bring up|pull up)(?: up)?"
LOOK = r"(?:search(?: up| for)?|look(?: up| for)|find(?: me)?|play(?: me)?)"
SITE = rf"(?P<site>{'|'.join(sorted(SITES, key=len, reverse=True))})(?:\.com)?"
BROWSER = r"(?:google )?(?P<browser>chrome|safari)"
THEN = r"[\s,]+(?:and |then |and then )?"
TAB = rf"(?:(?:{OPEN} )?(?:a )?new (?:tab|window)(?: (?:in|on|with) {BROWSER.replace('browser', 'tab')})?{THEN})?"
WAYS = [re.compile(way, re.I) for way in (
    rf"(?:{OPEN} {BROWSER}{THEN})?{TAB}(?:{OPEN} )?{SITE}(?: (?:in|on|with) (?:a new tab(?: (?:in|on|with) )?)?(?:{BROWSER.replace('browser', 'other')})?)?(?:{THEN}{LOOK} (?P<search>.+))?",
    rf"{LOOK} (?P<search>.+) on {SITE}",
    rf"(?:search|look on) {SITE} for (?P<search>.+)",
)]  # fmt: skip
MAIL = re.compile(rf"(?:{OPEN}|show me) (?:up )?(?:my )?(?P<account>official|work|office|college|school|university|personal|private)?\s*(?:e-?mails?|mails?|gmail|inbox)(?: account)?", re.I)
APP = re.compile(r"(?:open|launch|start)(?: up)? (?:the |my )?(?P<app>[\w .+-]+?)(?: app)?", re.I)
CLOSE = re.compile(r"(?:close|quit|exit|shut)(?: down)? (?P<apps>[\w .,+-]+?)", re.I)
UNUSED = re.compile(r"(?<!don't )(?<!don’t )(?<!not )\b(?:close|quit|exit|shut)(?: down)?(?: all| the| my| any| every| those)* (?:(?:unused|idle|unnecessary) apps|(?:apps?|what|whatever|everything|anything|things|stuff)(?: that| which)? "
                    r"(?:i.?m not|i am not|i don.?t|i do not|i haven.?t|i have not|aren.?t|are not)(?: been| being| really)? (?:us(?:e|ed|ing)|need(?:ed|ing)?))\b", re.I)  # fmt: skip
OPEN_NOW = re.compile(r"(?:what|which) (?:all )?apps (?:are|do i have|have i got) (?:currently )?(?:open|running)(?: right now| currently| on my mac)*|(?:what|which) apps are (?:currently )?(?:open|running) .{0,20}|(?:list|show me) (?:all )?(?:my |the )?(?:open|running) apps", re.I)
IS_OPEN = re.compile(r"is (?P<app>[\w .+-]+?) (?:still |currently )?(?:open|running)(?: right now| on my mac)?", re.I)
MAILS = r"(?:(?:all|all of|every one of) )?(?:(?:my|the|those|these) )?(?:(?:new|unread|official|personal|work|office|college|private) )*(?:e-?mails?|mails?|inbox|mailbox|gmail)"
SORT = re.compile(rf"(?:sort|organi[sz]e|tidy|clean|arrange|file)(?: out| up)? {MAILS}(?: (?:out|up|into (?:the |their |my )?folders))?|(?:put|move) {MAILS} into (?:the |their |my )?folders", re.I)
UNSORT = re.compile(rf"(?:put|move) {MAILS} back(?: (?:in|to|into) (?:my|the) inbox)?|(?:undo|unsort)(?: (?:the|that|my))?(?: last)? (?:{MAILS}|(?:mail )?sort(?:ing)?)(?: sorting)?", re.I)
MORE = re.compile(r"\b(?:and|then)\b.*\b(?:open|close|send|write|tell|read|remind|add|save|show|click|play|make|put|turn|summari[sz]e)\b|^(?:my|the (?:first|next|last|same))\b", re.I)  # a second wish, or something only the model may know

NAMED = r"(?:wisp|tumbri|pyrel|aqualin|yourself)"
AROUND = rf"(?:(?:{NAMED}|hey|hi|hello|ok|okay|please|now|just|so|then|alright|right|and|bye|goodbye|good night|thanks|thank you|for now|for me|(?:can|could|will|would) you|you can|you may|you should|i want you to|its time to|time to)\s+)*"
ABOUT_WISP = {name: re.compile(f"{AROUND}(?:{words})\\s+{AROUND}") for name, words in {
    "sleep": rf"(?:go|going) (?:back )?to sleep|sleep|(?:close|quit|exit|shut down|switch off|turn off|shut) {NAMED}(?: down| off)?",
    "mute": rf"mute(?: {NAMED})?|(?:be|stay|keep) (?:quiet|silent)|quiet|hush|shut up|(?:stop|no more|quit) (?:talking|speaking|answering)(?: back)?(?: to me)?(?: (?:out loud|aloud))?|(?:dont|do not) (?:talk|speak|answer|reply)(?: back)?(?: to me)?(?: (?:out loud|aloud))?"
            r"|(?:stop using|dont use|turn off|switch off|no) (?:your |the )?voice(?: anymore)?(?: (?:and )?(?:just|only) (?:write|type|text)(?: it)?)?|(?:just|only) (?:write|type|text)(?: it)?|text only",
    "unmute": rf"(?:un ?|on )mute(?: {NAMED})?|(?:start )?(?:talk|speak|talking|speaking)(?: back)?(?: to me)?(?: again| out loud| aloud)+|(?:talk|speak) (?:back )?to me",
    "hello": rf"(?:hey|hi|hello|hiya|hullo)(?: there| again)?(?: {NAMED}| whisp| whisper)?(?: are you there)?",
    "briefing": r"good morning|brief me|(?:(?:give|tell|read|show) me |whats |what is )?(?:my|the|todays) (?:morning |daily )?briefing",
}.items()}  # fmt: skip
HELLO = ("Hey{}!", "Hi{}!", "Hey{}, I'm here!", "Hi{}, what's up?")
DONE = {"mute": "Okay, I'm quiet now. My answers stay on the screen. Say “unmute” to hear me again.", "unmute": "I'm back! You can hear me again."}


def about_wisp(question):
    """Whether the user only says hello, or wants Wisp itself to sleep, be quiet, talk again or give the briefing. Only if they say nothing else."""
    words = " ".join(re.sub(r"[^\w\s]", " ", re.sub(r"['’]", "", question.lower())).split()) + " "
    return next((name for name, way in ABOUT_WISP.items() if way.fullmatch(words)), None)


def hello():
    """What it says when it is called, without the model."""
    name = store.settings()["call_me"]
    return random.choice(HELLO).format(f" {name}" if name else "")


def understand(question):
    """Returns the tool, what to give it and what to say afterwards (nothing means: what the tool says), or nothing at all if the model has to think about it."""
    asked = " ".join(question.split())
    while (shorter := POLITE.sub("", asked)) != asked:
        asked = shorter
    for way in WAYS:
        if found := way.fullmatch(asked):
            parts = found.groupdict()
            site, search = SITES[parts["site"].lower()], (parts["search"] or "").strip(" .,\"'")
            search = re.sub(r"^for ", "", search)
            if MORE.search(search) or not (search or re.match(OPEN, asked, re.I)):
                return None
            browser = (parts.get("browser") or parts.get("tab") or parts.get("other") or "").lower()
            return "open_website", {"site": site.lower(), "search": search, "browser": browser}, f"Here's {search} on {site}." if search else f"{site} is open."
    if found := MAIL.fullmatch(asked):
        account = "personal" if (found["account"] or "").lower() in ("personal", "private") else "official"
        return "open_mail", {"account": account}, "Here's your mail."
    if SORT.fullmatch(asked) or UNSORT.fullmatch(asked):
        return "sort_mail", {"which": asked}, None
    if (found := APP.fullmatch(asked)) and (app := actions.installed(found["app"])):
        return "open_app", {"name": app}, f"{app} is open."
    if OPEN_NOW.fullmatch(asked):
        return "open_apps", {}, None
    if (found := IS_OPEN.fullmatch(asked)) and (app := apps.find(found["app"]) or actions.installed(found["app"])):
        return "open_apps", {}, f"No, {app} isn't open." if isinstance(app, str) else f"Yes, {app.localizedName()} is open."
    if (found := UNUSED.search(asked)) and not MORE.search(asked[found.start():]):
        return "close_app", {"names": "unused"}, None
    if found := CLOSE.fullmatch(asked):
        named = [apps.find(name) for name in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", found["apps"])]
        if all(named):
            return "close_app", {"names": "\n".join(app.localizedName() for app in named)}, None
    return None
