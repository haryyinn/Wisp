"""The treat in the menu bar: taking it, throwing it and where it lands. companion.py sends the creature to fetch it.

It only moves pictures. It cannot read, change or approve anything."""

import math
import random
import time
import traceback
from pathlib import Path

import AppKit
import Quartz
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


# What each kind leaves behind as it travels: ribbons as (colour, width), the small leaves, embers or drops, and the outline.
TRAILS = {
    "grass": ([(0x4FA832, 0.15), (0xB9EF7A, 0.09), (0xEAFFD0, 0.05)], 0xA6CD2C, 0x1B3A2A),
    "fire": ([(0xF0562A, 0.42), (0xFFB52E, 0.26), (0xFFF1A8, 0.1)], 0xFFB52E, 0xC5281A),
    "water": ([(0x2E8FE0, 0.26), (0x6BDCEE, 0.15), (0xFFFFFF, 0.05)], 0xA5F2F4, 0x0C2350),
}
PIECES = 9


def trail(kind, start, end, height, seconds):
    """Draw a trail between two places as the creature moves along it. The Mac animates it, so Python only sets it up."""
    ribbons, small, dark = TRAILS[kind]
    room = height * 0.7
    corner = min(start[0], end[0]) - room, min(start[1], end[1]) - room
    size = abs(end[0] - start[0]) + 2 * room, abs(end[1] - start[1]) + 2 * room
    panel = see_through_panel()
    panel.setLevel_(AppKit.NSFloatingWindowLevel - 1)  # behind the creature
    panel.setFrame_display_((corner, size), False)
    panel.contentView().setWantsLayer_(True)
    canvas = panel.contentView().layer()
    now, far = Quartz.CACurrentMediaTime(), math.dist(start, end)
    along, up = ((end[0] - start[0]) / far, (end[1] - start[1]) / far), height * 0.12

    def place(part, side):
        """A point on the way, moved sideways by this much."""
        x, y = (a + (b - a) * part - c for a, b, c in zip(start, end, corner))
        return x - along[1] * side, y + along[0] * side

    waves, thin = max(far / height, 1), max(height / 130, 1)
    whole = Quartz.CALayer.layer()
    for number, (colour, width) in enumerate(ribbons):
        edges = [], []
        for step in range(91):
            part = step / 90
            turn = math.pi * waves * part
            middle = {"grass": up * 1.6 * math.sin(turn + number * 2.1), "fire": up * 0.3 * math.sin(turn), "water": up * 0.5 * math.sin(2 * turn)}[kind]
            for edge, way in zip(edges, (1, -1)):
                licks = 1.3 - 0.7 * ((part * waves * 3 + way / 4 + number / 3) % 1) if kind == "fire" else 1
                edge.append(place(part, middle + way * width * height / 2 * part**0.6 * licks))  # thin at the far end
        path = Quartz.CGPathCreateMutable()
        Quartz.CGPathAddLines(path, None, edges[0] + edges[1][::-1], 182)
        Quartz.CGPathCloseSubpath(path)
        whole.addSublayer_(_shape(path, colour, colour if number else dark, thin))
    canvas.addSublayer_(whole)
    seen = Quartz.CGPathCreateMutable()  # the part of it that shows: it grows behind the creature and then shrinks after it
    Quartz.CGPathMoveToPoint(seen, None, *place(0, 0))
    Quartz.CGPathAddLineToPoint(seen, None, *place(1, 0))
    window = _shape(seen, None, dark, 2 * room)
    window.setStrokeStart_(1)
    whole.setMask_(window)
    moments = [step / 10 for step in range(11)]
    _run(window, "strokeEnd", [ease(moment) for moment in moments], moments, now, seconds + 0.04)  # a little behind the creature
    _run(window, "strokeStart", [0, 0, 1], [0, 0.4, 1], now, seconds + 0.25)
    for number in range(PIECES):
        part, side = (number + 0.5) / PIECES, random.uniform(-0.25, 0.25) * height
        path, big = Quartz.CGPathCreateMutable(), height * random.uniform(0.035, 0.06)
        if kind == "grass":
            Quartz.CGPathMoveToPoint(path, None, -big * 1.5, 0)
            Quartz.CGPathAddQuadCurveToPoint(path, None, 0, big * 1.4, big * 1.5, 0)
            Quartz.CGPathAddQuadCurveToPoint(path, None, 0, -big * 1.4, -big * 1.5, 0)
        else:
            Quartz.CGPathAddEllipseInRect(path, None, ((-big / 2, -big / 2), (big, big * 1.3)))
        piece = _shape(path, small, dark, thin)
        piece.setPosition_(place(part, side))
        piece.setOpacity_(0)
        canvas.addSublayer_(piece)
        begins = now + seconds * part
        _run(piece, "opacity", [0, 1, 1, 0], [0, 0.1, 0.5, 1], begins, 0.8)
        _run(piece, "position.y", [piece.position().y, piece.position().y + height * (0.25 if kind == "fire" else -0.2)], [0, 1], begins, 0.8)
        _run(piece, "transform.rotation.z", [0, random.uniform(-4, 4)], [0, 1], begins, 0.8)
    panel.orderFrontRegardless()
    AppHelper.callLater(seconds + 0.9, panel.orderOut_, None)
    return panel


def _shape(path, fill, line, width):
    shape = Quartz.CAShapeLayer.layer()
    shape.setPath_(path)
    shape.setFillColor_(fill and _colour(fill))
    shape.setStrokeColor_(_colour(line))
    shape.setLineWidth_(width)
    shape.setLineJoin_("round")
    return shape


def _colour(code):
    return Quartz.CGColorCreateSRGB(*(((code >> shift) & 255) / 255 for shift in (16, 8, 0)), 0.92)


def _run(layer, what, values, moments, begins, seconds):
    move = Quartz.CAKeyframeAnimation.animationWithKeyPath_(what)
    move.setValues_(values)
    move.setKeyTimes_(moments)
    move.setBeginTime_(begins)
    move.setDuration_(seconds)
    move.setFillMode_("backwards")
    layer.addAnimation_forKey_(move, what)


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
