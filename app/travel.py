"""Carries the creature to a berry in leaves, flames or water, in a see-through window that exists only for that long.

ui/companion/travel.js does the drawing. The page runs no scripts of its own, cannot call Python and ignores the mouse."""

import json
from pathlib import Path

import AppKit
import WebKit
from PyObjCTools import AppHelper

from berry import PICTURE, safely, see_through_panel

SCRIPT = Path(__file__).resolve().parent / "ui" / "companion" / "travel.js"
TALL, WIDE, ABOVE = 1020, 960, 60  # the size of a creature's drawing, and how far it starts above zero
BODY = 480, 620  # the middle of the body in it
ROOM = 0.9  # space around the way for leaves, sparks and drops, compared with the creature's height

PAGE = """<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<style>
#scene {{ position: fixed; inset: 0; width: 100%; height: 100%; stroke-linejoin: round; stroke-linecap: round; }}
.near-legs, .far-legs {{ transform-box: fill-box; transform-origin: top; }}
.glow {{ transform-box: fill-box; transform-origin: center; }}
</style>
<svg id="scene"><g id="world" display="none"><g id="back"/><g id="bits-back"/><g id="ghosts"/><g id="hero">{drawing}</g>
<g id="berry"><g transform="translate(-100 -100)">{berry}</g></g><g id="front"/><g id="bits-front"/></g></svg>"""


def scene(kind, start, end, berry, berry_size, left):
    """Where everything is, in the drawing's units and measured from the top left. Returns the window's place and the scene."""
    height, width = start.size.height, start.size.width
    corners = [start.origin, end]
    room = ROOM * height
    low_x, low_y = (min(corner[side] for corner in corners) - room for side in (0, 1))
    high_x, high_y = (max(corner[side] for corner in corners) + size + room for side, size in ((0, width), (1, height)))
    screens = [screen.frame() for screen in AppKit.NSScreen.screens()]
    low_x, low_y = max(low_x, min(map(AppKit.NSMinX, screens))), max(low_y, min(map(AppKit.NSMinY, screens)))
    high_x, high_y = min(high_x, max(map(AppKit.NSMaxX, screens))), min(high_y, max(map(AppKit.NSMaxY, screens)))
    unit = TALL / height
    place = lambda x, y: ((x - low_x) * unit, (high_y - y) * unit)
    body = lambda corner: place(corner[0] + width * BODY[0] / WIDE, corner[1] + height * (1 - (BODY[1] + ABOVE) / TALL))
    return ((low_x, low_y), (high_x - low_x, high_y - low_y)), {
        "kind": kind, "mirrored": left, "width": (high_x - low_x) * unit, "height": (high_y - low_y) * unit,
        "from": body(start.origin), "to": body(end), "berry": place(*berry), "berrySize": berry_size * unit, "roof": 0,
    }  # fmt: skip


class Stage:
    """Everything here runs on the Mac's main thread."""

    def __init__(self, drawing, frame, scene):
        self.lasts = None  # once it is ready: seconds until the creature is back on its feet
        self._scene = scene
        options = WebKit.WKWebViewConfiguration.alloc().init()
        options.setWebsiteDataStore_(WebKit.WKWebsiteDataStore.nonPersistentDataStore())
        options.defaultWebpagePreferences().setAllowsContentJavaScript_(False)
        self._page = WebKit.WKWebView.alloc().initWithFrame_configuration_(((0, 0), frame[1]), options)
        self._page.setValue_forKey_(False, "drawsBackground")
        self._panel = see_through_panel()
        self._panel.setContentView_(self._page)
        self._panel.setFrame_display_(frame, False)
        drawing = drawing.replace("<svg ", f'<svg x="0" y="{-ABOVE}" width="{WIDE}" height="{TALL}" overflow="visible" ', 1)
        self._page.loadHTMLString_baseURL_(PAGE.format(drawing=drawing, berry=PICTURE.read_text()), None)
        self._prepare()

    def _prepare(self):
        if self._panel and self._page.isLoading():
            AppHelper.callLater(0.03, safely, self._prepare)
        elif self._panel:
            self._page.evaluateJavaScript_completionHandler_(f"{SCRIPT.read_text()}\nprepare({json.dumps(self._scene)})", self._prepared)

    def _prepared(self, lasts, error):
        if error:
            print("The travel animation did not start:", error)
        self.lasts = lasts

    def beside(self, panel):
        """Lie just above the creature's own window, still empty."""
        self._panel.setLevel_(panel.level())
        self._panel.orderWindow_relativeTo_(AppKit.NSWindowAbove, panel.windowNumber())

    def start(self):
        self._page.evaluateJavaScript_completionHandler_("start()", None)

    def leave(self):
        """The creature's own window shows it again. Only the last leaves, sparks or drops stay."""
        self._page.evaluateJavaScript_completionHandler_("handedOver = true", None)

    def close(self):
        self._panel.orderOut_(None)
        self._panel.setContentView_(None)  # frees the page and its memory
        self._panel = self._page = None
