"""The treat in the menu bar: taking it, throwing it and where it lands. companion.py sends the creature to fetch it.

It only moves pictures. It cannot read, change or approve anything."""

import math
import random
import time
import traceback
from pathlib import Path

import AppKit
from PyObjCTools import AppHelper

PICTURE = Path(__file__).resolve().parent / "ui" / "companion" / "berry.svg"
GLIDE = 0.3  # how many seconds of its speed a thrown berry keeps going
FLIGHT = 0.9  # seconds from the hand to rest


def landing(point, speed, area, size):
    """Where a berry let go at this point, with this speed, comes to rest. Always fully on the screen."""
    (left, bottom), (width, height) = area
    x, y = (at + moving * GLIDE for at, moving in zip(point, speed))
    return min(max(x, left + size / 2), left + width - size / 2), min(max(y, bottom + size / 2), bottom + height - size / 2)


def flight(start, end, moment):
    """Where it is at a moment from 0 to 1: an arc, then two small bounces on the spot where it landed."""
    if moment < 0.7:
        part = moment / 0.7
        lift = 4 * part * (1 - part) * min(math.dist(start, end) / 4, 140)
        return start[0] + (end[0] - start[0]) * part, start[1] + (end[1] - start[1]) * part + lift
    part = (moment - 0.7) / 0.3
    return end[0], end[1] + abs(math.sin(2 * math.pi * part)) * 16 * (1 - part)


class Berry:
    """Everything here runs on the Mac's main thread."""

    def __init__(self, may_throw, thrown, landed):
        self._may_throw, self._thrown, self._landed = may_throw, thrown, landed
        self.size = 36
        self._path = None  # where the hand has been, while it holds the berry: (time, x, y)
        self._throw = 0
        self._item = AppKit.NSStatusBar.systemStatusBar().statusItemWithLength_(AppKit.NSSquareStatusItemLength)
        icon = AppKit.NSImage.alloc().initWithContentsOfFile_(str(PICTURE))
        icon.setSize_((18, 18))
        button, self._presser = self._item.button(), Presser.alloc().init()
        button.setImage_(icon)
        button.setToolTip_("Drag this berry onto the desktop, or click to toss it")
        button.setAccessibilityLabel_("Toss a berry")
        self._presser.press = self.toss
        button.setTarget_(self._presser)
        button.setAction_("press:")
        self._panel = see_through_panel()
        self._view = AppKit.NSImageView.alloc().init()
        self._view.setImage_(AppKit.NSImage.alloc().initWithContentsOfFile_(str(PICTURE)))
        self._view.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
        self._panel.contentView().addSubview_(self._view)

    def show(self, shown):
        self._item.setVisible_(shown)

    def dim(self, dimmed):
        self._item.button().setAppearsDisabled_(dimmed)

    def mouse(self, event):
        """Returns True for clicks on the menu bar berry, which are then finished here."""
        kind, pointer = event.type(), AppKit.NSEvent.mouseLocation()
        if kind == AppKit.NSEventTypeLeftMouseDown and event.window() == self._item.button().window():
            if self._may_throw():
                self._path = [(time.monotonic(), *pointer)]
            return True
        if not self._path:
            return False
        if kind == AppKit.NSEventTypeLeftMouseDragged:
            self._path = [*self._path[-20:], (time.monotonic(), *pointer)]
            self.move(pointer)
        elif kind == AppKit.NSEventTypeLeftMouseUp:
            path, self._path = self._path, None
            if math.dist(path[0][1:], path[-1][1:]) < 5:  # a click
                self.toss()
            else:
                now = time.monotonic()
                recent = [step for step in path if now - step[0] < 0.1] or path[-1:]
                spent = max(now - recent[0][0], 0.03)
                self._fly(tuple(pointer), [(end - start) / spent for start, end in zip(recent[0][1:], pointer)])
        return True

    def toss(self):
        """Throw one from the menu bar to somewhere on that screen."""
        if self._may_throw():
            window = self._item.button().window()
            screen = (window.screen() or AppKit.NSScreen.screens()[0]).visibleFrame()
            start = AppKit.NSMidX(window.frame()), AppKit.NSMaxY(screen) - self.size / 2
            aim = [corner + part * random.uniform(0.1, 0.9) for corner, part in zip(screen.origin, (screen.size.width, screen.size.height * 0.6))]
            self._fly(start, [(to - at) / GLIDE for to, at in zip(aim, start)])

    def move(self, point, turned=0):
        side = self.size * 1.5  # room to turn
        self._panel.setFrame_display_(((point[0] - side / 2, point[1] - side / 2), (side, side)), True)
        self._view.setFrame_(((self.size / 4, self.size / 4), (self.size, self.size)))
        self._view.setFrameCenterRotation_(turned)
        if not self._panel.isVisible():
            self._panel.orderFrontRegardless()

    def gone(self):
        self._throw += 1  # a berry still in the air must not land any more
        self._panel.orderOut_(None)

    def _fly(self, start, speed):
        screens = [screen for screen in AppKit.NSScreen.screens() if AppKit.NSPointInRect(start, screen.frame())]
        area = (screens or AppKit.NSScreen.screens())[0].visibleFrame()
        end = landing(start, speed, area, self.size)
        self._throw += 1
        this, turns = self._throw, -360 if end[0] > start[0] else 360

        def draw(moment):
            if this == self._throw:
                self.move(flight(start, end, moment), turns * min(moment / 0.7, 1) if math.dist(start, end) > 80 else 0)

        self._thrown(end)
        animate(0 if less_motion() else FLIGHT, draw, lambda: this == self._throw and self._landed(end))


class Presser(AppKit.NSObject):
    def press_(self, _):
        safely(self.press)


def ease(moment):
    """Start and stop gently."""
    return moment * moment * (3 - 2 * moment)


def animate(seconds, draw, then=lambda: None):
    """Call draw with 0 to 1, about 60 times a second, and then call then."""
    started = time.monotonic()

    def step():
        done = min((time.monotonic() - started) / seconds, 1) if seconds else 1
        draw(done)
        if done < 1:
            AppHelper.callLater(1 / 60, safely, step)
        else:
            then()

    safely(step)


def less_motion():
    return AppKit.NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion()


def see_through_panel():
    """An empty window for a picture. Clicks go straight through it."""
    style = AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel
    panel = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(((0, 0), (10, 10)), style, AppKit.NSBackingStoreBuffered, False)
    panel.setReleasedWhenClosed_(False)
    panel.setOpaque_(False)
    panel.setBackgroundColor_(AppKit.NSColor.clearColor())
    panel.setHasShadow_(False)
    panel.setHidesOnDeactivate_(False)
    panel.setIgnoresMouseEvents_(True)
    panel.setLevel_(AppKit.NSStatusWindowLevel)
    panel.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary)
    return panel


def safely(task, *values):
    """An error inside a Mac callback would close the whole app, so print it and carry on."""
    try:
        return task(*values)
    except Exception:
        traceback.print_exc()
