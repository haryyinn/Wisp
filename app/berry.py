"""The treat at the top of the screen: taking it, throwing it and where it lands. companion.py sends the creature to fetch it.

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
HANGING = 24  # points, beside the camera
HINT = "Drag this berry onto the desktop, or click to toss it"


def beside_camera():
    """The place in the menu bar just left of the camera, or None on a screen without one. Icons go to the right of the camera, and with many
    of them the last one ends up behind it, where nobody can see it. That was the berry."""
    area = AppKit.NSScreen.screens()[0].auxiliaryTopLeftArea()
    if area.size.width:
        return (AppKit.NSMaxX(area) - HANGING - 4, AppKit.NSMidY(area) - HANGING / 2), (HANGING, HANGING)


def landing(point, speed, area, size):
    """Where a berry let go at this point, with this speed, comes to rest: on the ground, where the creature can reach it."""
    (left, bottom), (width, _) = area
    return min(max(point[0] + speed[0] * GLIDE, left + size / 2), left + width - size / 2), bottom + size / 2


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
        button.setToolTip_(HINT)
        button.setAccessibilityLabel_("Toss a berry")
        self._presser.press = self.toss
        button.setTarget_(self._presser)
        button.setAction_("press:")
        self._panel, self._view = see_through_panel(), picture()
        self._panel.contentView().addSubview_(self._view)
        self._hanging = see_through_panel()  # the one beside the camera
        self._hanging.setIgnoresMouseEvents_(False)
        self._hanging.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces | AppKit.NSWindowCollectionBehaviorStationary)  # not over a full-screen app
        hanging = picture()
        hanging.setToolTip_(HINT)
        hanging.setAccessibilityLabel_("Toss a berry")
        self._hanging.setContentView_(hanging)

    def show(self, shown):
        """Beside the camera if this screen has one, or else among the menu bar's icons."""
        place = beside_camera()
        self._item.setVisible_(shown and not place)
        if shown and place:
            self._hanging.setFrame_display_(place, True)
            self._hanging.orderFrontRegardless()
        else:
            self._hanging.orderOut_(None)

    def dim(self, dimmed):
        self._item.button().setAppearsDisabled_(dimmed)
        self._hanging.setAlphaValue_(0.35 if dimmed else 1)

    def _source(self):
        """The window it is taken from."""
        return self._hanging if self._hanging.isVisible() else self._item.button().window()

    def mouse(self, event):
        """Returns True for clicks on the berry at the top, which are then finished here."""
        kind, pointer = event.type(), AppKit.NSEvent.mouseLocation()
        if kind == AppKit.NSEventTypeLeftMouseDown and event.window() == self._source():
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
        """Throw one from the top to somewhere on that screen."""
        if self._may_throw():
            window = self._source()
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


def picture():
    view = AppKit.NSImageView.alloc().init()
    view.setImage_(AppKit.NSImage.alloc().initWithContentsOfFile_(str(PICTURE)))
    view.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
    return view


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
