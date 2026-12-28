"""Shows the creature in its own see-through window on the desktop.

It is told one word at a time, such as "thinking". Its page runs no scripts of its own and cannot call Python,
so it can never approve or do anything. Clicking it twice only opens a speech bubble, which holds the small chat page.
If the creature fails, the chat carries on without it."""

import math
import time
from pathlib import Path

import AppKit
import WebKit
from PyObjCTools import AppHelper

import store
from berry import PICTURE, Berry, animate, ease, less_motion, safely
from fall import Fall
from travel import Stage, scene

FOLDER = Path(__file__).resolve().parent / "ui" / "companion"
CREATURES = {  # to add one, put its drawing in characters/ and a line here
    "tumbri": "Curious, nurturing and helpful",
    "pyrel": "Energetic, cheerful and encouraging",
    "aqualin": "Calm, playful and dependable",
}
KINDS = {"tumbri": "grass", "pyrel": "fire", "aqualin": "water"}
SHAPE = 960 / 1020  # width compared with height, the same for every creature
SOLES = 0.031  # how far above the lower edge of its drawing its feet are, compared with its height
BESIDE, ABOVE, BELOW = 0.7, 0.45, 0.04  # empty space in its window for the leaves, flames or water of a landing, compared with its height

STATUSES = ("asleep", "starting", "ready", "thinking", "writing", "working", "waiting")
SIZES = {"Small": 110, "Medium": 160, "Large": 230, "Extra large": 320}  # height in points
SMALLEST, LARGEST = 80, 420
DEFAULTS = {"creature": "tumbri", "shown": True, "on_top": True, "height": SIZES["Medium"], "x": None, "y": None}  # x, y: where it stands, which also tells on which screen

PAGE = """<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<style>{style}</style><body data-status="{status}"><div class="stand" style="inset: {space}">{landing}{artwork}
<svg class="hearts" viewBox="0 -60 960 1020"><path d="M880 250c-40-34-62-58-62-86 0-20 15-35 34-35 12 0 23 6 28 16 5-10 16-16 28-16 19 0 34 15 34 35 0 28-22 52-62 86z"/><path d="M800 190c-28-24-44-41-44-61 0-14 11-25 24-25 9 0 16 4 20 11 4-7 11-11 20-11 13 0 24 11 24 25 0 20-16 37-44 61z"/></svg></div>"""
SPACE = " ".join(f"{100 * part:.4f}%" for part in (ABOVE / (1 + ABOVE + BELOW), BESIDE / (SHAPE + 2 * BESIDE), BELOW / (1 + ABOVE + BELOW)))  # the same space for the page
PLAYS = ("hop", "petted", "startled", "berry", "fall")  # what the buttons in Settings can show
ACTS = {"hop": 0.9, "startled": 2.8, "petted": 1.4, "notice": 1.5, "catch": 0.7, "enjoy": 2.2}  # the longest each can last, in seconds
STAYS_UP = 20  # seconds it stays awake after being touched, even if the model sleeps. A click in this time after the first one is the second
LEAP = 0.1  # how high it jumps to catch a berry, compared with its height
LYING = 0.09  # how much lower it is while it sleeps
MOUTH = 0.83, 0.64  # how far across and down the drawing its mouth is, the same for every creature
HEAD = 0.73  # how far across the drawing its head is, the same for every creature
BUBBLE_WIDTH, SHORTEST, TALLEST = 348, 90, 480  # the speech bubble, in points
STROKE = 0.06  # how far the pointer must travel for one stroke, compared with the creature's height


class Companion:
    """Call the methods without an underscore from any thread. Everything else runs on the Mac's main thread."""

    def __init__(self, chat, small):
        self._chat, self._small = chat, small  # the pywebview windows: the main one, and the one whose page is in the bubble
        saved = store.companion()
        self.chosen = saved.get("creature") in CREATURES
        self._settings = {**DEFAULTS, **saved}
        if not self.chosen:
            self._settings["creature"] = DEFAULTS["creature"]
        self._status, self._voice = "asleep", None
        self._panel = None
        self._bubble_height = SHORTEST
        self._grip = None  # where the creature is being held while it is dragged
        self._noticed = False  # whether the pointer is over it
        self._act, self._act_ends = None, 0
        self._awake_until = self._second_click_until = 0
        self._faces_left = False
        self._fall = None  # the fall it is in the middle of
        self._play = self._stage = None  # the steps of fetching a berry, and the window that shows it travelling
        self._strokes, self._stroked, self._way, self._turn = 0, 0, 1, 0  # how many, when, which way, and where it last turned
        self._on_main(self._open)
        chat.events.moved += lambda *_: self._status == "waiting" and self._on_main(self._layer)
        chat.events.resized += lambda *_: self._status == "waiting" and self._on_main(self._layer)

    def settings(self):
        """What the chat window's Companion box shows, or None if the creature could not start."""
        if not self._panel:
            return None
        chosen = {name: self._settings[name] for name in ("creature", "shown", "on_top", "height")}
        creatures = [
            {"id": name, "name": name.capitalize(), "about": about, "picture": f"companion/{_drawing(name)}"}
            for name, about in CREATURES.items()
        ]
        return {**chosen, "creatures": creatures, "sizes": SIZES, "smallest": SMALLEST, "largest": LARGEST}

    def change(self, name, value, save=True):
        if name == "height":
            value = min(max(round(value), SMALLEST), LARGEST)
        elif name == "creature":
            if value not in CREATURES:
                return
        elif name not in ("shown", "on_top") or not isinstance(value, bool):
            return
        new_look = name == "creature" and value != self._settings[name]
        arrives = name == "shown" and value and not self._settings[name]
        self._settings[name] = value
        if save:
            store.save_companion(name, value)
        self._on_main(self._end_play)
        if new_look:
            self._on_main(self._dress)
        self._on_main(self._arrive if arrives else self._place)
        if new_look:  # the new one stands where the old one stood
            self._on_main(self._show_status)

    def react(self, status):
        if status in STATUSES and status != self._status:
            self._status = status
            self._on_main(self._show_status)

    def hear(self, voice):
        """Whether it is "listening" or "speaking" right now, or None. This shows on top of the real status, never instead of it."""
        if voice in (None, "listening", "speaking") and voice != self._voice:
            self._voice = voice
            self._on_main(self._show_voice)

    def _show_voice(self):
        self._stay_up()
        self._draw(f"document.body.dataset.voice = '{self._voice or ''}'")
        self._show_status()

    def play(self, act):
        """Show a reaction, for the buttons in Settings."""
        if act in PLAYS:
            self._on_main(lambda: self._show(act))

    def _show(self, act):
        if act == "berry":
            self._berry.toss()
        elif act == "fall" and self._may_play():
            self._arrive()
        elif act in ACTS and not self._play and not self._fall:
            self._react(act)

    def open_small(self):
        """Show the small chat, without taking the keyboard from the app in front. Returns False if there is no creature to show it."""
        if not self._panel or not self._settings["shown"]:
            return False
        self._on_main(self._place_bubble)
        self._on_main(self._bubble.orderFrontRegardless)
        return True

    def close_small(self):
        self._on_main(self._close_bubble)

    def fit_small(self, height):
        """The page says how tall the conversation is, so the bubble grows with it."""
        self._bubble_height = min(max(round(height), SHORTEST), TALLEST)
        self._on_main(self._place_bubble)

    def _on_main(self, task):
        AppHelper.callAfter(lambda: safely(task) if self._panel or task == self._open else None)

    # ---------- The window ----------

    def _open(self):
        # A panel, because clicking an ordinary window would pull the chat in front of the user's work.
        style = AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel
        panel = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            ((0, 0), (100, 100)), style, AppKit.NSBackingStoreBuffered, False
        )
        panel.setReleasedWhenClosed_(False)
        panel.setOpaque_(False)
        panel.setBackgroundColor_(AppKit.NSColor.clearColor())
        panel.setHasShadow_(False)
        panel.setHidesOnDeactivate_(False)
        panel.setCanHide_(False)
        panel.setIgnoresMouseEvents_(True)
        panel.setCollectionBehavior_(
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
            | AppKit.NSWindowCollectionBehaviorStationary
            | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
        )

        options = WebKit.WKWebViewConfiguration.alloc().init()
        options.setWebsiteDataStore_(WebKit.WKWebsiteDataStore.nonPersistentDataStore())
        options.defaultWebpagePreferences().setAllowsContentJavaScript_(False)
        self._page = WebKit.WKWebView.alloc().initWithFrame_configuration_(((0, 0), (100, 100)), options)
        self._page.setValue_forKey_(False, "drawsBackground")
        panel.setContentView_(self._page)

        # The speech bubble is a panel too, so typing in it leaves the user's app in front, even a full-screen one.
        self._bubble = Bubble.alloc().initWithContentRect_styleMask_backing_defer_(
            ((0, 0), (BUBBLE_WIDTH, TALLEST)), style, AppKit.NSBackingStoreBuffered, False
        )
        self._bubble.setReleasedWhenClosed_(False)
        self._bubble.setHidesOnDeactivate_(False)
        self._bubble.setOpaque_(False)
        self._bubble.setBackgroundColor_(AppKit.NSColor.clearColor())
        self._bubble.setHasShadow_(False)  # the page draws its own
        self._bubble.setLevel_(AppKit.NSFloatingWindowLevel + 1)  # above the creature, so it can never cover an approval card
        self._bubble.setCollectionBehavior_(
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
        )
        self._bubble_page = self._small.native.contentView()
        self._bubble_page.setValue_forKey_(False, "drawsBackground")
        self._bubble.setContentView_(self._bubble_page)
        self._dress()

        # Moves are watched everywhere, only to know when the pointer is over the creature.
        ours = AppKit.NSEventMaskLeftMouseDown | AppKit.NSEventMaskLeftMouseDragged | AppKit.NSEventMaskLeftMouseUp
        ours |= AppKit.NSEventMaskRightMouseDown | AppKit.NSEventMaskMouseMoved
        self._watching = [
            AppKit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_(ours, lambda event: safely(self._mouse, event)),
            AppKit.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
                AppKit.NSEventMaskMouseMoved, lambda _: safely(self._notice_pointer)
            ),
        ]
        self._panel = panel
        self._berry = Berry(self._may_play, self._notice_berry, self._fetch)
        self._screens_changed = AppKit.NSNotificationCenter.defaultCenter().addObserverForName_object_queue_usingBlock_(
            AppKit.NSApplicationDidChangeScreenParametersNotification, None, None, lambda _: safely(self._find_ground)
        )
        self._arrive()

    def _dress(self):
        """Show the chosen creature."""
        artwork = FOLDER / _drawing(self._settings["creature"])
        self._outline = _outline(artwork)
        self._crown = next(down / 100 for down in range(100) if self._outline(HEAD, down / 100))  # where its head starts
        self._artwork = artwork.read_text().replace("<!--berry-->", PICTURE.read_text())  # the one it holds
        landing = artwork.with_name("landing.svg").read_text()
        page = PAGE.format(style=(FOLDER / "style.css").read_text(), status=self._looks(), space=SPACE, landing=landing, artwork=self._artwork)
        self._page.loadHTMLString_baseURL_(page, None)

    def _where(self):
        """The creature itself, without the empty space around it in its window."""
        (left, bottom), (_, height) = self._panel.frame()
        height /= 1 + ABOVE + BELOW
        return AppKit.NSMakeRect(left + BESIDE * height, bottom + BELOW * height, SHAPE * height, height)

    def _move(self, corner, height=None):
        height = height or self._where().size.height
        size = (SHAPE + 2 * BESIDE) * height, (1 + ABOVE + BELOW) * height
        self._panel.setFrame_display_(((corner[0] - BESIDE * height, corner[1] - BELOW * height), size), True)

    def _standing(self, x, y, height):
        """Its corner when it stands on the ground of the screen that this spot is on, and the space on that screen without menu bar and Dock."""
        screens = AppKit.NSScreen.screens()
        area = next((screen for screen in screens if AppKit.NSPointInRect((x, y), screen.frame())), screens[0]).visibleFrame()
        left = min(max(x - SHAPE * height / 2, AppKit.NSMinX(area)), AppKit.NSMaxX(area) - SHAPE * height)
        return (left, AppKit.NSMinY(area) - SOLES * height), area

    def _place(self):
        """Apply the size, position and choices. It always stands on the ground."""
        self._stop_falling()
        height, x, y = (self._settings[name] for name in ("height", "x", "y"))
        if x is None:
            x, y = AppKit.NSMaxX(AppKit.NSScreen.screens()[0].frame()) - 1, 0
        corner, area = self._standing(x, y + height / 2, height)
        self._move(corner, height)
        self._look_in(area)

        self._berry.size = min(max(0.21 * height, 26), 88)
        self._berry.show(self._settings["shown"])
        self._place_bubble()
        if not self._settings["shown"]:
            self._panel.orderOut_(None)
            self._bubble.orderOut_(None)
        elif not self._panel.isVisible():
            self._panel.orderFrontRegardless()
        self._layer()

    def _find_ground(self):
        """Another screen, another resolution or a Dock of another size: the ground may be somewhere else now."""
        if not self._play and not self._grip:
            self._place()

    def _layer(self):
        """Float above other windows, but step behind the chat rather than cover an approval card."""
        chat = self._chat.native
        in_the_way = (
            self._status == "waiting" and chat.isVisible() and AppKit.NSIntersectsRect(self._where(), chat.frame())
        )
        floating = self._settings["on_top"] and not in_the_way
        self._panel.setLevel_(AppKit.NSFloatingWindowLevel if floating else AppKit.NSNormalWindowLevel)
        if in_the_way and self._panel.isVisible():
            self._panel.orderWindow_relativeTo_(AppKit.NSWindowBelow, chat.windowNumber())

    def _looks(self):
        """What it shows: what the assistant is doing, except that it stays up for a while after being touched."""
        if self._status == "asleep" and (self._voice or self._bubble.isVisible() or time.monotonic() < self._awake_until):
            return "ready"
        return self._status

    def _stay_up(self):
        self._awake_until = time.monotonic() + STAYS_UP
        AppHelper.callLater(STAYS_UP + 0.1, safely, self._show_status)

    def _show_status(self):
        if self._page.isLoading():
            AppHelper.callLater(0.1, safely, self._show_status)
            return
        if self._status == "waiting":
            self._end_play()  # nothing may distract from an approval card
            if self._fall:
                self._place()  # on the ground at once
        self._draw(f"document.body.classList.toggle('left', {'true' if self._faces_left else 'false'}); document.body.dataset.status = '{self._looks()}'")
        self._berry.dim(not self._may_play())
        self._layer()

    def _draw(self, script):
        self._page.evaluateJavaScript_completionHandler_(script, None)

    def _react(self, act, lasts=None):
        """Play a short reaction once. More strokes make petting last longer without starting it again."""
        lasts = lasts or ACTS[act]
        if not (act == self._act == "petted"):
            self._draw(f"document.body.dataset.act = ''; void document.body.offsetWidth; document.body.dataset.act = '{act}'")
        self._act, self._act_ends = act, time.monotonic() + lasts
        AppHelper.callLater(lasts, safely, self._calm_down)

    def _calm_down(self):
        if self._act and time.monotonic() > self._act_ends - 0.05:
            self._act = None
            self._show_status()
            self._draw("document.body.dataset.act = ''")

    # ---------- Falling ----------

    def _arrive(self):
        """It comes in from the top of the screen."""
        self._place()
        if self._settings["shown"] and not self._play:
            self._panel.setAlphaValue_(0)  # until its page is there
            self._drop_in()

    def _drop_in(self):
        if self._page.isLoading():
            AppHelper.callLater(0.05, safely, self._drop_in)
            return
        self._show_status()  # its page was not there before
        (left, bottom), (width, height) = self._where()
        _, area = self._standing(left + width / 2, bottom + height / 2, height)
        self._move((left, AppKit.NSMaxY(area) - height))
        self._panel.setAlphaValue_(1)
        self._drop()

    def _drop(self):
        """It was let go here, so it falls to the ground of this screen. How hard it lands follows from how far it fell."""
        (left, bottom), (width, height) = self._where()
        end, area = self._standing(left + width / 2, bottom + height / 2, height)
        self._settings["x"], self._settings["y"] = end[0] + width / 2, end[1]
        store.save_companion("x", self._settings["x"])
        store.save_companion("y", self._settings["y"])
        if bottom - end[1] < 1 or not self._settings["shown"] or self._status == "waiting" or less_motion():
            self._place()
            return
        fall = self._fall = Fall(bottom - end[1], area.size.height, height)
        self._stay_up()
        self._show_status()
        self._draw(f"document.body.style.cssText = '{fall.look()}'; document.body.dataset.impact = '{fall.impact}'")
        self._react("fall", fall.seconds + 1)

        def step(part):
            if fall is self._fall:
                self._move((left + (end[0] - left) * part, end[1] + fall.above(part * fall.seconds)))
                self._place_bubble()

        def land():
            if fall is self._fall:
                self._fall = None
                self._place()
                self._react("land", fall.lasts)

        animate(fall.seconds, step, land)

    def _stop_falling(self):
        if self._fall:
            self._fall, self._act_ends = None, 0
            self._calm_down()

    # ---------- The berry ----------

    def _may_play(self):
        return self._settings["shown"] and self._status != "waiting" and not self._play and not self._fall

    def _notice_berry(self, berry):
        """It has been thrown: look that way."""
        self._stay_up()
        self._face(berry[0] < AppKit.NSMidX(self._where()))
        self._play = iter(())  # no second berry until this one is eaten
        self._panel.setIgnoresMouseEvents_(True)
        self._berry.dim(True)
        self._react("notice")
        start, end = self._where(), self._beside(berry)
        if math.dist(start.origin, end) > start.size.width / 2 and not less_motion():  # it gets ready while the berry is in the air
            kind = KINDS[self._settings["creature"]]
            self._stage = Stage(self._artwork, *scene(kind, start, end, berry, self._berry.size, self._faces_left))
            self._stage.beside(self._panel)

    def _face(self, left):
        if left != self._faces_left:
            self._faces_left = left
            self._draw(f"document.body.classList.toggle('left', {'true' if left else 'false'})")

    def _look_in(self, area):
        """It looks into the screen, never at the edge it stands beside. Only for a berry it looks somewhere else."""
        self._face(AppKit.NSMidX(self._where()) > AppKit.NSMidX(area))

    def _fetch(self, berry):
        self._play = self._fetching(berry)
        self._perform(self._play)

    def _perform(self, play):
        """Do the next step of a play. Each step says how many seconds later the next one comes."""
        if play is self._play:
            wait = next(play, None)
            if wait is None:
                self._end_play()
            else:
                AppHelper.callLater(wait, safely, self._perform, play)

    def _fetching(self, berry):
        """Go to where the berry really is, catch it and enjoy it."""
        talking = self._bubble.isVisible()
        self._bubble.orderOut_(None)
        start, end = self._where(), self._beside(berry)
        self._settings["x"], self._settings["y"] = end[0] + start.size.width / 2, end[1]
        for _ in range(20):
            if self._stage and not self._stage.lasts:
                yield 0.05  # a busy Mac may need a moment longer
        if self._stage and self._stage.lasts:
            self._stage.start()
            yield 0.05
            self._panel.setAlphaValue_(0)  # the stage shows it now
            self._berry.gone()
            yield self._stage.lasts - 0.05
            self._move(end)
            self._react("enjoy")
            self._panel.setAlphaValue_(1)
            yield 0.05
            self._stage.leave()
            yield 0.6
            self._stage.close()
            self._stage = None
            yield 1.25
        else:
            yield from self._hop_over(berry, start, end)
        if talking:
            self._place_bubble()
            self._bubble.orderFrontRegardless()

    def _hop_over(self, berry, start, end):
        """For a berry within reach. With reduced motion, also for one far away: then it fades out here and in again there."""
        fade = math.dist(start.origin, end) > start.size.width / 2
        if fade:
            animate(0.2, lambda part: self._panel.setAlphaValue_(1 - part))
            yield 0.25
        animate(0 if fade or less_motion() else 0.25, lambda part: self._move([a + (b - a) * ease(part) for a, b in zip(start.origin, end)]))
        if fade:
            animate(0.2, self._panel.setAlphaValue_)
        yield 0.25
        self._react("catch")
        mouth = self._mouth()[0], self._mouth()[1] + LEAP * start.size.height
        animate(0 if less_motion() else 0.22, lambda part: self._berry.move([a + (b - a) * part for a, b in zip(berry, mouth)]))
        yield 0.25
        self._berry.gone()
        yield 0.3
        self._react("enjoy")
        yield 1.9

    def _beside(self, berry):
        """The corner of the creature that puts its mouth over the berry, on the ground and without leaving the screen."""
        width, height = self._where().size
        across = 1 - MOUTH[0] if self._faces_left else MOUTH[0]
        return self._standing(berry[0] + (0.5 - across) * width, berry[1], height)[0]

    def _mouth(self):
        (left, bottom), (width, height) = self._where()
        return left + (1 - MOUTH[0] if self._faces_left else MOUTH[0]) * width, bottom + (1 - MOUTH[1]) * height

    def _end_play(self):
        """The berry is eaten, or something more important came up. Either way it is where it was going, and shows its real status again."""
        if not self._play:
            return
        self._play = None
        self._berry.gone()
        if self._stage:
            self._stage.close()
            self._stage = None
        self._panel.setAlphaValue_(1)
        self._stay_up()
        store.save_companion("x", self._settings["x"])
        store.save_companion("y", self._settings["y"])
        self._place()
        if self._act in ("notice", "catch", "enjoy"):
            self._act = None
            self._draw("document.body.dataset.act = ''")
        self._show_status()

    # ---------- The mouse ----------

    def _mouse(self, event):
        """Return the event to pass it on, or nothing to keep it: the creature's own page has nothing to click."""
        if self._berry.mouse(event):
            return None
        if event.window() != self._panel:
            safely(self._notice_pointer)
            return event
        kind = event.type()
        if kind == AppKit.NSEventTypeRightMouseDown or (
            kind == AppKit.NSEventTypeLeftMouseDown and event.modifierFlags() & AppKit.NSEventModifierFlagControl
        ):
            self._menu()
        elif kind == AppKit.NSEventTypeLeftMouseDown:
            self._hold()
        elif kind == AppKit.NSEventTypeLeftMouseDragged:
            self._drag()
        elif kind == AppKit.NSEventTypeLeftMouseUp:
            self._let_go()
        else:
            self._notice_pointer()

    def _notice_pointer(self):
        """Catch clicks only on the creature itself, so the empty space around it never gets in the way. It looks up when touched."""
        if self._grip or self._play or self._fall:
            return
        pointer, frame = AppKit.NSEvent.mouseLocation(), self._where()
        across = (pointer.x - frame.origin.x) / frame.size.width
        across = 1 - across if self._faces_left else across
        down = 1 - (pointer.y - frame.origin.y) / frame.size.height
        touching = self._panel.isVisible() and self._outline(across, down - (LYING if self._looks() == "asleep" else 0))
        self._panel.setIgnoresMouseEvents_(not touching)
        if touching != self._noticed:
            self._noticed, self._turn = touching, down
            self._draw(f"document.body.classList.toggle('noticed', {'true' if touching else 'false'})")
        if touching:
            self._feel(down)

    def _feel(self, down):
        """Moving up and down on it, without pressing, is petting."""
        if (down - self._turn) * self._way >= 0:  # still going the same way
            self._turn = down
        elif abs(down - self._turn) > STROKE:
            now = time.monotonic()
            self._strokes = self._strokes + 1 if now - self._stroked < 0.9 else 1
            self._stroked, self._way, self._turn = now, -self._way, down
            if self._strokes > 1:
                self._react("petted")

    def _hold(self):
        pointer, corner = AppKit.NSEvent.mouseLocation(), self._where().origin
        self._grip, self._start, self._moved = (pointer.x - corner.x, pointer.y - corner.y), pointer, bool(self._fall)
        self._stop_falling()  # caught in the air: it falls again when it is let go

    def _drag(self):
        if not self._grip:
            return
        pointer = AppKit.NSEvent.mouseLocation()
        if abs(pointer.x - self._start.x) + abs(pointer.y - self._start.y) > 4:  # a shaky click is still a click
            self._moved = True
        if self._moved:
            self._move((pointer.x - self._grip[0], pointer.y - self._grip[1]))
            self._look_in(self._standing(pointer.x, pointer.y, self._where().size.height)[1])
            self._place_bubble()

    def _let_go(self):
        held, self._grip = self._grip, None
        if held and self._moved:
            self._drop()
        elif held:
            self._clicked()

    def _clicked(self):
        """The first click only startles it. The second opens the small chat, and one more closes it."""
        now = time.monotonic()
        first = now > self._second_click_until and not self._bubble.isVisible() and self._status != "waiting"  # an approval card is never kept waiting
        self._second_click_until = now + STAYS_UP if first else 0
        self._stay_up()
        self._react("startled" if first else "hop")
        if self._bubble.isVisible():
            self._bubble_page.evaluateJavaScript_completionHandler_("void api.close_small()", None)  # like its own ×, which also ends listening
        elif not first:
            self._place_bubble()
            self._bubble.makeKeyAndOrderFront_(None)

    def _place_bubble(self):
        """Put the bubble over the creature's head, or under its feet when there is more room there, with its tail pointing at it."""
        creature = self._where()
        area = (self._panel.screen() or AppKit.NSScreen.screens()[0]).visibleFrame()
        crown = AppKit.NSMaxY(creature) - self._crown * creature.size.height
        above, below = AppKit.NSMaxY(area) - crown, creature.origin.y - AppKit.NSMinY(area)
        over = above >= min(below, TALLEST)
        height = min(self._bubble_height, above if over else below)
        head = creature.origin.x + (1 - HEAD if self._faces_left else HEAD) * creature.size.width
        left = min(max(head - BUBBLE_WIDTH / 2, AppKit.NSMinX(area)), AppKit.NSMaxX(area) - BUBBLE_WIDTH)
        bottom = crown if over else creature.origin.y - height
        self._bubble.setFrame_display_(((left, bottom), (BUBBLE_WIDTH, height)), True)
        self._bubble_page.evaluateJavaScript_completionHandler_(
            f"document.body.dataset.tail = '{'down' if over else 'up'}'; document.body.style.setProperty('--tail', '{head - left}px')", None
        )

    def _close_bubble(self):
        self._bubble.orderOut_(None)
        self._show_status()

    def _open_chat(self):
        self._close_bubble()
        self._chat.restore()
        self._chat.show()

    def _menu(self):
        menu, self._target = AppKit.NSMenu.alloc().init(), MenuTarget.alloc().init()

        def add(title, action, ticked=False):
            item = menu.addItemWithTitle_action_keyEquivalent_(title, "choose:", "")
            item.setTarget_(self._target)
            item.setRepresentedObject_(action)
            item.setState_(ticked)

        add("Open full chat", self._open_chat)
        add("Toss a berry", self._berry.toss)
        menu.addItem_(AppKit.NSMenuItem.separatorItem())
        for name, height in SIZES.items():
            add(name, lambda height=height: self.change("height", height), height == self._settings["height"])
        menu.addItem_(AppKit.NSMenuItem.separatorItem())
        add("Hide", lambda: self.change("shown", False))
        menu.popUpMenuPositioningItem_atLocation_inView_(None, AppKit.NSEvent.mouseLocation(), None)


class Bubble(AppKit.NSPanel):
    def canBecomeKeyWindow(self):
        return True  # a window without a title bar does not take typing unless it says so


class MenuTarget(AppKit.NSObject):
    def choose_(self, item):
        safely(item.representedObject())


def _drawing(creature):
    return f"characters/{creature}/1-{creature}.svg"


def _outline(artwork):
    """Return a check for whether a spot, given as two fractions, is on the drawing or on empty space."""
    wide, high = round(100 * SHAPE), 100
    picture = AppKit.NSImage.alloc().initWithContentsOfFile_(str(artwork))
    dots = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, wide, high, 8, 4, True, False, AppKit.NSCalibratedRGBColorSpace, 0, 0
    )
    AppKit.NSGraphicsContext.saveGraphicsState()
    AppKit.NSGraphicsContext.setCurrentContext_(AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(dots))
    picture.drawInRect_(((0, 0), (wide, high)))
    AppKit.NSGraphicsContext.restoreGraphicsState()

    def on_drawing(across, down):
        if not (0 <= across < 1 and 0 <= down < 1):
            return False
        return dots.colorAtX_y_(int(across * wide), int(down * high)).alphaComponent() > 0.5

    return on_drawing
