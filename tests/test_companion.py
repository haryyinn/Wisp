"""Run with: uv run python -m unittest discover tests"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import berry
import companion
import main
import store
import travel

main.record.LOCK = Path("not a copy made for testers")  # that one refuses everything until someone signs in: see test_testing.py


class Settings(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for change in (
            patch.object(store, "DATABASE", Path(folder.name) / "data" / "test.db"),
            patch.object(companion.AppHelper, "callAfter"),  # no window is opened
        ):
            change.start()
            self.addCleanup(change.stop)
        store.setup()
        self.pet = companion.Companion(MagicMock(), MagicMock())

    def test_choices_survive_a_restart(self):
        self.pet.change("height", 230)
        self.pet.change("shown", False)
        again = companion.Companion(MagicMock(), MagicMock())
        self.assertEqual((again._settings["height"], again._settings["shown"]), (230, False))

    def test_size_has_limits_and_a_preview_is_not_saved(self):
        self.pet.change("height", 5000)
        self.assertEqual(self.pet._settings["height"], companion.LARGEST)
        self.pet.change("height", 1, save=False)
        self.assertEqual(self.pet._settings["height"], companion.SMALLEST)
        self.assertEqual(store.companion()["height"], companion.LARGEST)

    def test_unknown_choices_are_ignored(self):
        self.pet.change("x", 5)
        self.pet.change("shown", "yes")
        self.assertEqual(store.companion(), {})

    def test_the_first_run_asks_for_a_choice_and_remembers_it(self):
        self.assertFalse(self.pet.chosen)
        self.pet.change("creature", "pikachu")
        self.assertEqual(store.companion(), {})
        self.pet.change("creature", "pyrel")
        again = companion.Companion(MagicMock(), MagicMock())
        self.assertEqual((again.chosen, again._settings["creature"]), (True, "pyrel"))

    def test_a_creature_that_no_longer_exists_does_not_break_anything(self):
        store.save_companion("creature", "gone")
        again = companion.Companion(MagicMock(), MagicMock())
        self.assertEqual((again.chosen, again._settings["creature"]), (False, "tumbri"))

    def test_only_known_words_reach_the_page(self):
        self.pet.react("'; alert(1); '")
        self.assertEqual(self.pet._status, "asleep")

    def strokes(self, *places, seconds_apart=0.2):
        with patch.object(self.pet, "_react") as react, patch.object(companion.time, "monotonic") as clock:
            for number, down in enumerate(places):
                clock.return_value = 100 + number * seconds_apart
                self.pet._feel(down)
        return [call.args[0] for call in react.call_args_list]

    def test_stroking_up_and_down_is_petting(self):
        self.assertIn("petted", self.strokes(0.4, 0.6, 0.4, 0.6))

    def test_passing_over_it_is_not_petting(self):
        self.assertEqual(self.strokes(0.2, 0.4, 0.6, 0.8), [])
        self.assertEqual(self.strokes(0.5, 0.52, 0.5, 0.52, 0.5), [])  # a shaky hand
        self.assertEqual(self.strokes(0.4, 0.6, 0.4, 0.6, seconds_apart=2), [])

    def click(self, small_is_open=False, at=100, status="ready"):
        self.pet._status, self.pet._grip, self.pet._moved, self.pet._bubble, self.pet._bubble_page = status, (0, 0), False, MagicMock(), MagicMock()
        self.pet._bubble.isVisible.return_value = small_is_open
        with patch.multiple(self.pet, _react=MagicMock(), _place_bubble=MagicMock()), patch.object(companion.time, "monotonic", return_value=at), patch.object(companion.AppHelper, "callLater"):
            self.pet._let_go()
            return self.pet._react.call_args.args[0], self.pet._bubble.makeKeyAndOrderFront_.called, "close_small" in str(self.pet._bubble_page.mock_calls)

    def test_the_first_click_startles_the_second_opens_the_small_chat_and_the_third_closes_it(self):
        startles, opens, closes = ("startled", False, False), ("hop", True, False), ("hop", False, True)
        for status in ("asleep", "ready", "thinking"):
            for at in (100, 200):
                self.assertEqual(self.click(at=at, status=status), startles)
                self.assertEqual(self.click(at=at + 0.2, status=status), opens)  # a double click does both
                self.assertEqual(self.click(True, at=at + 5, status=status), closes)
                self.assertEqual(self.click(at=at + 6, status=status), startles)  # and from the start again
                self.assertEqual(self.click(at=at + 6 + companion.STAYS_UP + 1, status=status), startles)  # too late for a second one
                self.assertEqual(self.click(at=at + 28, status=status), opens)
        self.assertEqual(self.click(True, at=900), closes)  # opened by "Hey Wisp"

    def test_an_approval_card_is_never_kept_waiting(self):
        self.assertEqual(self.click(at=500, status="waiting"), ("hop", True, False))

    def test_it_stays_up_for_a_while_after_being_touched_but_never_hides_the_real_status(self):
        self.pet._bubble = MagicMock()
        self.pet._bubble.isVisible.return_value = False
        with patch.object(companion.time, "monotonic") as clock, patch.object(companion.AppHelper, "callLater"):
            clock.return_value = 100
            self.assertEqual(self.pet._looks(), "asleep")
            self.pet._stay_up()
            self.assertEqual(self.pet._looks(), "ready")
            for status in companion.STATUSES[1:]:
                self.pet._status = status
                self.assertEqual(self.pet._looks(), status)
            self.pet._status, clock.return_value = "asleep", 100 + companion.STAYS_UP + 0.1
            self.assertEqual(self.pet._looks(), "asleep")

    def bubble(self, x, y, height, tall=300):
        """Where the bubble goes for a creature at x, y on a 1470 by 860 screen: its corner, height, tail direction and tail place."""
        rect, wide = companion.AppKit.NSMakeRect, height * companion.SHAPE
        self.pet._panel, self.pet._bubble, self.pet._bubble_page, self.pet._crown = MagicMock(), MagicMock(), MagicMock(), 0.2
        self.pet._where = lambda: rect(x, y, wide, height)
        self.pet._panel.screen.return_value.visibleFrame.return_value = rect(0, 0, 1470, 860)
        self.pet._bubble_height = tall
        self.pet._place_bubble()
        (left, bottom), (width, height) = self.pet._bubble.setFrame_display_.call_args.args[0]
        script = self.pet._bubble_page.evaluateJavaScript_completionHandler_.call_args.args[0]
        self.assertTrue(left >= 0 and bottom >= 0 and left + width <= 1470 and bottom + height <= 860, (left, bottom, width, height))
        return bottom, height, re.search("tail = '(.+?)'", script)[1], left + float(re.search(r"'([\d.]+)px'", script)[1])

    def test_the_bubble_points_at_its_head_and_stays_on_screen(self):
        for x in (0, 600, 1319):
            head = x + companion.HEAD * 160 * companion.SHAPE
            bottom, height, tail, points_at = self.bubble(x, 0, 160)
            self.assertEqual((bottom, height, tail), (128, 300, "down"))
            self.assertAlmostEqual(points_at, head)
            self.assertEqual(self.bubble(x, 700, 160)[:3], (400, 300, "up"))  # near the top of the screen it hangs below

    def test_the_bubble_is_shorter_when_there_is_little_room(self):
        bottom, height, *_ = self.bubble(500, 220, 420, tall=480)
        self.assertEqual((bottom, height), (556, 304))

    def test_the_bubble_does_not_change_sides_while_it_grows(self):
        self.assertEqual({self.bubble(500, 300, 160, tall)[2] for tall in range(140, 481, 20)}, {"down"})

    def test_the_bubble_has_a_smallest_and_largest_height(self):
        for asked, given in ((1, companion.SHORTEST), (250.4, 250), (9999, companion.TALLEST)):
            self.pet.fit_small(asked)
            self.assertEqual(self.pet._bubble_height, given)

    def test_only_reactions_can_be_played(self):
        companion.AppHelper.callAfter.reset_mock()
        self.pet.play("waiting")  # a status, which only the assistant may set
        companion.AppHelper.callAfter.assert_not_called()
        self.pet.play("hop")
        companion.AppHelper.callAfter.assert_called_once()


class Fetching(unittest.TestCase):
    """The berry, on a pretend 1470 by 860 screen. Time is skipped, not waited for."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        rect = companion.AppKit.NSMakeRect
        self.screen = MagicMock()
        self.screen.frame.return_value, self.screen.visibleFrame.return_value = rect(0, 0, 1470, 890), rect(0, 0, 1470, 860)
        self.later = []
        for change in (
            patch.object(store, "DATABASE", Path(folder.name) / "data" / "test.db"),
            patch.object(companion.AppHelper, "callAfter"),
            patch.object(companion.AppHelper, "callLater", lambda wait, task, *values: self.later.append((task, values))),
            patch.object(companion.AppKit, "NSScreen", MagicMock(screens=lambda: [self.screen])),
            patch.object(companion, "less_motion", return_value=True),  # each move happens in one step
            patch.object(companion, "animate", lambda seconds, draw, then=lambda: None: (draw(0), draw(1), then())),
        ):
            change.start()
            self.addCleanup(change.stop)
        store.setup()
        self.pet = pet = companion.Companion(MagicMock(), MagicMock())
        pet._panel, pet._bubble, pet._page, pet._crown, pet._place = MagicMock(), MagicMock(), MagicMock(), 0.2, MagicMock()
        pet._page.isLoading.return_value = pet._bubble.isVisible.return_value = False
        pet._layer = MagicMock()
        self.stand(700, 0)

    def stand(self, x, y, height=160):
        self.frame = companion.AppKit.NSMakeRect(x, y, height * companion.SHAPE, height)
        self.pet._berry = MagicMock(size=max(0.21 * height, 26))
        self.pet._where = lambda: self.frame
        self.pet._move = lambda corner, _=None: setattr(self, "frame", companion.AppKit.NSMakeRect(*corner, *self.frame.size))

    def acts(self):
        scripts = [call.args[0] for call in self.pet._page.evaluateJavaScript_completionHandler_.call_args_list]
        return [act for script in scripts for act in re.findall(r"dataset.act = '(\w+)'", script)]

    def throw(self, x, y):
        """Throw a berry to x, y. Returns how far from it the mouth was when the berry vanished."""
        gap = []
        self.pet._berry.gone.side_effect = lambda: gap or gap.append((self.pet._mouth()[0] - x, self.pet._mouth()[1] - y))
        self.pet._notice_berry((x, y))
        self.pet._fetch((x, y))
        while self.pet._play:
            self.assertFalse(self.pet._may_play())  # one berry at a time
            task, values = self.later.pop(0)
            task(*values)
        return gap[0]

    def test_it_goes_the_way_the_berry_went(self):
        for x, left in ((200, True), (1300, False), (90, True), (720, False)):
            before = self.frame.origin.x
            across, _ = self.throw(x, 200)
            self.assertEqual(self.pet._faces_left, left, x)
            self.assertEqual(self.frame.origin.x < before, left, x)
            self.assertAlmostEqual(across, 0, places=3)  # its mouth is exactly there before the berry goes

    def test_it_reaches_every_berry_at_every_size_and_stays_on_the_ground(self):
        for height in (80, 160, 420):
            for x, y in ((18, 18), (1452, 18), (735, 18), (735, 44)):  # a berry always comes to rest on the ground
                self.stand(700, 0, height)
                across, up = self.throw(x, y)
                (left, bottom), (wide, high) = self.frame
                self.assertTrue(left >= 0 and left + wide <= 1470, self.frame)
                self.assertAlmostEqual(bottom, -companion.SOLES * height)  # its feet are exactly on the ground
                self.assertLess(abs(across), 0.2 * wide, (height, x, y))  # it hops the rest of the way
                self.assertLess(abs(up), 0.6 * high, (height, x, y))  # the berry jumps into its mouth

    def test_the_steps_come_in_order_and_the_real_status_returns(self):
        self.pet._status = "thinking"
        self.throw(200, 200)
        self.assertEqual(self.acts(), ["notice", "catch", "enjoy"])
        self.assertEqual((self.pet._status, self.pet._looks(), self.pet._act), ("thinking", "thinking", None))
        self.assertTrue(self.pet._page.evaluateJavaScript_completionHandler_.call_args.args[0].endswith("document.body.dataset.status = 'thinking'"))

    def test_it_remembers_where_it_went(self):
        self.throw(200, 0)
        self.assertAlmostEqual(store.companion()["x"], self.frame.origin.x + self.frame.size.width / 2)

    def test_an_approval_card_ends_the_game_at_once(self):
        self.pet._notice_berry((200, 200))
        self.pet._fetch((200, 200))
        self.pet._status = "waiting"
        self.pet._show_status()
        self.pet._berry.gone.assert_called()
        self.assertEqual((self.pet._play, self.pet._act, self.pet._may_play()), (None, None, False))
        while self.later:  # nothing left over starts it again
            task, values = self.later.pop(0)
            task(*values)
        self.assertNotIn("enjoy", self.acts())

    def travel(self, lasts=2.4):
        """Throw one far away with full motion. Returns the pretend stage."""
        stage = MagicMock(lasts=lasts)
        for change in (patch.object(companion, "less_motion", return_value=False), patch.object(companion, "Stage", return_value=stage)):
            change.start()
            self.addCleanup(change.stop)
        self.pet._artwork = "<svg/>"
        self.pet._notice_berry((200, 200))
        self.pet._fetch((200, 200))
        return stage

    def finish(self):
        while self.later:
            task, values = self.later.pop(0)
            task(*values)

    def test_a_far_berry_is_reached_on_the_stage_which_is_closed_again(self):
        stage = self.travel()
        self.finish()
        self.assertEqual([call[0] for call in stage.method_calls], ["beside", "start", "leave", "close"])
        self.assertEqual([call.args[0] for call in self.pet._panel.setAlphaValue_.call_args_list], [0, 1, 1])
        self.assertAlmostEqual(self.pet._mouth()[0], 200)
        self.assertEqual((self.acts(), self.pet._stage, self.pet._play), (["notice", "enjoy"], None, None))

    def test_an_approval_card_closes_the_stage_at_once(self):
        stage = self.travel()
        self.pet._status = "waiting"
        self.pet._show_status()
        stage.close.assert_called_once()
        self.pet._panel.setAlphaValue_.assert_called_with(1)  # it can be seen again
        self.finish()
        stage.leave.assert_not_called()
        self.assertNotIn("enjoy", self.acts())

    def test_it_still_gets_its_berry_if_the_stage_does_not_start(self):
        self.travel(lasts=None)
        self.finish()
        self.assertEqual(self.acts(), ["notice", "catch", "enjoy"])
        self.assertAlmostEqual(self.pet._mouth()[0], 200)

    def test_the_scene_matches_the_places_on_the_screen(self):
        start = companion.AppKit.NSMakeRect(700, 100, 160 * companion.SHAPE, 160)
        for berry_at, end, left in (((1300, 300), (1175, 283), False), ((200, 300), (174, 283), True)):
            ((x, y), (wide, high)), scene = travel.scene("fire", start, end, berry_at, 34, left)
            self.assertTrue(x >= 0 and y >= 0 and x + wide <= 1470 and y + high <= 890)
            unit = 1020 / 160
            back = lambda place: (x + place[0] / unit, y + high - place[1] / unit)
            for found, meant in ((back(scene["berry"]), berry_at), (back(scene["from"])[0], 700 + start.size.width / 2), (back(scene["to"])[0], end[0] + start.size.width / 2)):
                for one, other in zip(*((found, meant) if isinstance(found, tuple) else ((found,), (meant,)))):
                    self.assertAlmostEqual(one, other)

    def test_no_berries_while_it_is_hidden(self):
        self.pet._settings["shown"] = False
        self.assertFalse(self.pet._may_play())


class Hanging(unittest.TestCase):
    """Where the berry waits to be taken. The menu bar is a pretend one."""

    def setUp(self):
        self.camera = True
        rect = companion.AppKit.NSMakeRect
        screen = MagicMock()
        screen.auxiliaryTopLeftArea.side_effect = lambda: rect(0, 924, 646, 32) if self.camera else rect(0, 0, 0, 0)
        screen.visibleFrame.return_value = rect(0, 56, 1470, 866)
        screen.frame.return_value = rect(0, 0, 1470, 956)
        self.item, self.panels = MagicMock(), []
        self.item.button.return_value.window.return_value.frame.return_value = rect(861, 923, 38, 33)
        self.item.button.return_value.window.return_value.screen.return_value = screen

        def panel():
            made = MagicMock()
            made.isVisible.return_value = False
            made.orderFrontRegardless.side_effect = lambda: setattr(made.isVisible, "return_value", True)
            made.orderOut_.side_effect = lambda _: setattr(made.isVisible, "return_value", False)
            made.setFrame_display_.side_effect = lambda frame, _: (setattr(made.frame, "return_value", rect(*frame[0], *frame[1])), setattr(made.screen, "return_value", screen))
            self.panels.append(made)
            return made

        for change in (patch.object(berry, "see_through_panel", panel), patch.object(berry.AppKit, "NSStatusBar"), patch.object(berry.AppKit, "NSScreen", MagicMock(screens=lambda: [screen])),
                       patch.object(berry, "animate"), patch.object(berry.AppKit, "NSEvent")):  # fmt: skip
            change.start()
            self.addCleanup(change.stop)
        berry.AppKit.NSStatusBar.systemStatusBar.return_value.statusItemWithLength_.return_value = self.item
        self.thrown = MagicMock()
        self.berry = berry.Berry(lambda: True, self.thrown, MagicMock())
        self.flying, self.hanging = self.panels

    def drag(self, window):
        event = lambda kind, window=None: MagicMock(type=lambda: kind, window=lambda: window)
        berry.AppKit.NSEvent.mouseLocation.return_value = (630, 940)
        taken = self.berry.mouse(event(berry.AppKit.NSEventTypeLeftMouseDown, window))
        for x in (600, 500, 400):
            berry.AppKit.NSEvent.mouseLocation.return_value = (x, 500)
            self.berry.mouse(event(berry.AppKit.NSEventTypeLeftMouseDragged))
        self.berry.mouse(event(berry.AppKit.NSEventTypeLeftMouseUp))
        return taken, self.thrown.called

    def test_it_hangs_left_of_the_camera_where_no_icon_can_push_it_away(self):
        self.berry.show(True)
        (x, y), (wide, high) = self.hanging.frame()
        self.assertTrue(646 - 40 < x and x + wide <= 646 and y >= 924 and y + high <= 956, (x, y))
        self.item.setVisible_.assert_called_with(False)  # not there twice
        self.hanging.setIgnoresMouseEvents_.assert_called_with(False)
        self.berry.show(False)
        self.assertFalse(self.hanging.isVisible())

    def test_a_screen_without_a_camera_keeps_it_among_the_icons(self):
        self.camera = False
        self.berry.show(True)
        self.item.setVisible_.assert_called_with(True)
        self.assertFalse(self.hanging.isVisible())
        self.assertEqual(self.drag(self.item.button().window()), (True, True))

    def test_it_can_be_dragged_and_tossed_from_there(self):
        self.berry.show(True)
        self.assertEqual(self.drag(MagicMock()), (False, False))  # a click on something else
        self.assertEqual(self.drag(self.hanging), (True, True))
        self.thrown.reset_mock()
        self.berry.toss()
        self.thrown.assert_called_once()

    def test_it_is_pale_while_there_can_be_no_other(self):
        self.berry.dim(True)
        self.assertLess(self.hanging.setAlphaValue_.call_args.args[0], 0.5)
        self.berry.dim(False)
        self.hanging.setAlphaValue_.assert_called_with(1)


class Throwing(unittest.TestCase):
    SCREEN = companion.AppKit.NSMakeRect(0, 0, 1470, 860)

    def test_a_berry_flies_the_way_it_was_thrown_and_stays_on_the_screen(self):
        self.assertEqual(berry.landing((700, 400), (0, 0), self.SCREEN, 36), (700, 18))  # always on the ground, where the creature is
        self.assertEqual(berry.landing((700, 400), (-1000, 0), self.SCREEN, 36), (400, 18))
        self.assertEqual(berry.landing((700, 400), (1000, 100), self.SCREEN, 36), (1000, 18))
        self.assertEqual(berry.landing((700, 400), (9000, -9000), self.SCREEN, 36), (1452, 18))
        self.assertEqual(berry.landing((700, 885), (-9000, 0), self.SCREEN, 36), (18, 18))  # let go over the menu bar

    def test_the_flight_starts_in_the_hand_and_ends_where_it_lands(self):
        start, end = (100, 700), (900, 50)
        self.assertEqual(berry.flight(start, end, 0), start)
        self.assertAlmostEqual(berry.flight(start, end, 1)[1], end[1])
        self.assertGreater(berry.flight(start, end, 0.35)[1], 375)  # an arc, not a straight line
        self.assertTrue(all(berry.flight(start, end, moment / 20)[1] >= end[1] - 1e-9 for moment in range(21)))


class Status(unittest.TestCase):
    """The creature must show what is really happening, not a guess."""

    def setUp(self):
        with patch.object(main, "Model"), patch.object(main, "Voice"):  # no test opens the microphone
            self.api = main.Api()
        self.api._companion = MagicMock()

    def shown(self):
        return self.api._companion.react.call_args.args[0]

    def test_waking_up_comes_before_thinking(self):
        self.api._now("thinking")
        self.assertEqual(self.shown(), "asleep")
        self.api._set_status("starting")
        self.assertEqual(self.shown(), "starting")
        self.api._set_status("ready")
        self.assertEqual(self.shown(), "thinking")
        self.api._now(None)
        self.assertEqual(self.shown(), "ready")

    def test_waiting_shows_even_if_the_model_sleeps(self):
        self.api._now("waiting")
        self.api._set_status("asleep")
        self.assertEqual(self.shown(), "waiting")

    def test_the_chat_works_without_a_companion(self):
        self.api._companion = None
        self.api._now("thinking")
        self.api._set_status("ready")
        self.assertIsNone(self.api.companion())


class SmallChat(unittest.TestCase):
    def setUp(self):
        with patch.object(main, "Model"), patch.object(main, "Voice"):  # no test opens the microphone
            self.api = main.Api()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        change = patch.object(main.store, "DATABASE", Path(folder.name) / "data" / "test.db")
        change.start()
        self.addCleanup(change.stop)
        main.store.setup()
        self.api._window, self.api._small, self.api._companion = MagicMock(), MagicMock(), MagicMock()

    def test_quitting_closes_both_windows(self):
        small = self.api._small
        self.api._quit()
        small.destroy.assert_called_once()
        self.api._send_to_page("status", status="asleep")  # nothing is sent to a closed window
        small.run_js.assert_not_called()

    def test_only_the_card_on_screen_can_be_approved_and_only_once(self):
        answers = []
        def click(script):
            if '"card"' in script:
                card = json.loads(script[len("receive("):-1])["piece"]["id"]
                self.api.decide("another card", True)
                answers.append(self.api._decision.done())
                self.api.decide(card, False)
                self.api.decide(card, True)  # the same card in the other window
        self.api._window.run_js.side_effect = click
        self.api._model.cancelled.is_set.return_value = False
        self.assertFalse(self.api._approve(1, {"title": "Delete it"}))
        self.assertEqual(answers, [False])
        self.assertEqual(self.api._small.run_js.call_count, 2)  # it saw the card, and that it was decided

    def test_typing_does_not_disturb_an_answer(self):
        with patch.object(main.agent, "wake") as wake, self.api._answering:
            self.api.wake()
        wake.assert_not_called()
        self.api._model.cancelled.clear.assert_not_called()


class Artwork(unittest.TestCase):
    def test_every_creature_has_every_part_the_movements_use(self):
        used = set(re.findall(r"\.([a-z][a-z-]*)", companion.PAGE.format(style=(companion.FOLDER / "style.css").read_text(), status="", space="", landing="", artwork="")))
        used -= {"css", "js", "py", "svg", "noticed", "left", "hearts", "stand"}  # the last four are on the page, not in the drawings
        used -= {"stalk"}  # only Tumbri has a lantern
        self.assertIn("eyes-open", used)
        for creature in companion.CREATURES:
            file = companion.FOLDER / companion._drawing(creature)
            drawing, landing = file.read_text(), file.with_name("landing.svg").read_text()
            self.assertEqual(used - set(re.findall(r'class="([a-z-]+)"', drawing + landing)), set(), creature)
            self.assertIn(f'viewBox="0 -60 960 1020" data-type="{companion.KINDS[creature]}"', landing)
            self.assertIn('opacity="0">\n', landing)  # not seen until it lands
            self.assertIn(f'viewBox="0 -60 960 1020" data-type="{companion.KINDS[creature]}"', drawing)
            self.assertEqual(drawing.count("<!--berry-->"), 1)
            self.assertEqual(re.findall('class="(?:scare|puff|spark|whirl|treat|paw)"(?! opacity="0"| [^>]*opacity="0")', drawing), [], "seen when it should not be")

    def test_every_creature_has_its_feet_where_the_ground_is(self):
        for creature in companion.CREATURES:
            on_drawing = companion._outline(companion.FOLDER / companion._drawing(creature))
            lowest = max(down for down in range(100) if any(on_drawing(across / 100, down / 100) for across in range(100)))
            self.assertLessEqual(abs(1 - (lowest + 1) / 100 - companion.SOLES), 0.015, creature)


class Safety(unittest.TestCase):
    def test_the_creature_has_no_way_to_act(self):
        code, treat, stage = (Path(module.__file__).read_text() for module in (companion, berry, travel))
        imported = lambda text: set(re.findall(r"^(?:import|from) (\w+)", text, re.M))
        self.assertEqual(imported(code), {"math", "time", "pathlib", "AppKit", "WebKit", "PyObjCTools", "store", "berry", "fall", "travel"})
        self.assertEqual(imported(treat), {"math", "random", "time", "traceback", "pathlib", "AppKit", "PyObjCTools"})
        self.assertEqual(imported(stage), {"json", "pathlib", "AppKit", "WebKit", "PyObjCTools", "berry"})
        for page in (code, stage):
            self.assertTrue("setAllowsContentJavaScript_(False)" in page and "addScriptMessageHandler" not in page)
        self.assertIsNone(re.search("webkit|fetch|XMLHttp|WebSocket|import|localStorage|eval", travel.SCRIPT.read_text()))

    def test_nothing_is_fetched(self):
        for page in (companion.PAGE, travel.PAGE):
            self.assertIn("content=\"default-src 'none'; style-src 'unsafe-inline'\"", page)
        for file in companion.FOLDER.rglob("*.*"):
            text = file.read_text().replace("http://www.w3.org/2000/svg", "")
            self.assertIsNone(re.search(r"https?:|<script|@import|href", text), file.name)


if __name__ == "__main__":
    unittest.main()
