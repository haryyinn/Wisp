"""The whiteboard: turns a few lines of text into boxes and arrows, in a window of its own."""

import base64
import json
import re
from pathlib import Path

import webview

PAGE = Path(__file__).resolve().parent / "ui" / "board.html"
ARROW = re.compile(r"\s*(?:-+>|→|=+>)\s*")
MOST_BOXES = 40


def read(kind, title, text):
    """What the model wrote, checked and ready for board.js to arrange."""
    kind = "bars" if "bar" in kind.lower() else "mindmap" if "mind" in kind.lower() else "flowchart"
    rows = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", row).strip() for row in text.replace("\\n", "\n").splitlines()]
    rows = [row for row in rows if row and not re.match(r"```|(?:flowchart|graph|mindmap)\b[^>→]*$", row, re.I)]
    title = " ".join(title.split())[:80]
    if kind == "bars":
        found = [re.fullmatch(r"(.+?)\s*[:=]\s*\D{0,3}(\d[\d,]*(?:\.\d+)?).*", row) for row in rows]
        if not rows or not all(found):
            raise ValueError("write every bar on its own line, as Name: number")
        return {"kind": kind, "title": title, "bars": [{"text": bar[1][:60], "value": float(bar[2].replace(",", ""))} for bar in found[:MOST_BOXES]]}

    boxes, arrows, short = [], [], {}

    def box(name):
        named = re.fullmatch(r"([A-Za-z]\w{0,3})(?:\[+|\(+|\{+)(.+?)[\])}]+", name)  # some models write A[Pay the bill]
        if named:
            short[named[1]] = named[2]
        name = short.get(name, named[2] if named else name).strip("\"' ")[:120]
        same = [number for number, known in enumerate(boxes) if known.lower() == name.lower()]
        if not same:
            boxes.append(name[:1].upper() + name[1:])
        return same[0] if same else len(boxes) - 1

    for row in rows:
        labels = {}
        parts = [part for part in ARROW.split(row) if part]
        for place, part in enumerate(parts):
            before = re.match(r"\|(.*?)\|\s*(.+)", part)  # -->|yes| Box
            after = re.fullmatch(r"(.+?)(?:\s*\|\s*|\s+:\s+|:\s*(?=(?:yes|no)$))(.+)", part, re.I)  # Box | yes
            if before:
                labels[place], parts[place] = before[1], before[2]
            elif after:
                labels[place], parts[place] = after[2], after[1]
        numbers = [box(part) for part in parts]
        arrows += [{"from": a, "to": b, "text": labels.get(place, "")[:40]} for place, (a, b) in enumerate(zip(numbers, numbers[1:]), 1)]
    if len(boxes) > MOST_BOXES:
        raise ValueError(f"at most {MOST_BOXES} boxes fit; use fewer, broader steps")
    return {"kind": kind, "title": title, "boxes": [{"text": name} for name in boxes], "arrows": arrows}


class Board:
    """One window, made when it is first needed and gone when it is closed."""

    def __init__(self):
        self._window = None

    def show(self, drawing):
        script = f"show({json.dumps(drawing)})"
        if self._window:
            self._window.run_js(script)
            self._window.restore()
            self._window.show()
            return
        window = self._window = webview.create_window("Whiteboard", PAGE.as_uri(), js_api=self, width=980, height=700, min_size=(520, 380))
        window.events.loaded += lambda: window.run_js(script)
        window.events.closed += self._closed

    def save(self, picture):
        """The user pressed Save picture, and chooses where in the Mac's own window."""
        chosen = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename="Drawing.png")
        if chosen:
            Path(chosen if isinstance(chosen, str) else chosen[0]).write_bytes(base64.b64decode(picture.removeprefix("data:image/png;base64,")))
            return "Saved."

    def _closed(self):
        self._window = None

    def _close(self):
        if self._window:
            self._window.destroy()
