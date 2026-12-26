"""Everyday requests that are clear without the model, so they happen at once. Everything else goes to the model."""

import re

import actions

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
MAIL = re.compile(rf"(?:{OPEN}|show me|check) (?:up )?(?:my )?(?P<account>official|work|office|college|school|university|personal|private)?\s*(?:e-?mails?|mails?|gmail|inbox)(?: account)?", re.I)
APP = re.compile(r"(?:open|launch|start)(?: up)? (?:the |my )?(?P<app>[\w .+-]+?)(?: app)?", re.I)
MORE = re.compile(r"\b(?:and|then)\b.*\b(?:open|close|send|write|tell|read|remind|add|save|show|click|play|make|put|turn|summari[sz]e)\b|^(?:my|the (?:first|next|last|same))\b", re.I)  # a second wish, or something only the model may know


def understand(question):
    """Returns the tool, what to give it and what to say afterwards, or nothing if the model has to think about it."""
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
    if (found := APP.fullmatch(asked)) and (app := actions.installed(found["app"])):
        return "open_app", {"name": app}, f"{app} is open."
    return None
