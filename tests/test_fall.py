"""How every stage of every creature falls and lands. Run with: uv run python -m unittest discover tests"""

import itertools
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import companion
import fall
import store
from fall import Fall

STAGES = [(creature, stage) for creature in companion.CREATURES for stage in range(1, 6)]
SCREENS = {"this MacBook": (1470, 866), "a small window": (1024, 600), "a big screen": (2560, 1440)}
HEIGHTS = (companion.SMALLEST, *companion.SIZES.values(), companion.LARGEST)
SHORT, MIDDLE, LONG = 0.06, 0.25, 0.6  # of the screen's height


class Physics(unittest.TestCase):
    def test_every_stage_lands_harder_the_higher_it_falls_from(self):
        self.assertEqual(len(STAGES), 15)
        for (creature, stage), (_, room), height in itertools.product(STAGES, SCREENS.values(), HEIGHTS):
            falls = [Fall(part * room, room, height, stage) for part in (SHORT, MIDDLE, LONG)]
            self.assertEqual([each.impact for each in falls], ["gentle", "medium", "heavy"], (creature, stage, room, height))
            for name in ("seconds", "speed", "force", "squash", "burst", "hit", "settle", "lasts"):
                low, middle, high = (getattr(each, name) for each in falls)
                self.assertTrue(low < middle < high, (name, creature, stage, room, height))

    def test_it_follows_the_laws_of_falling(self):
        for part, stage in itertools.product((0.02, 0.1, 0.3, 0.9), range(1, 6)):
            one = Fall(part * 866, 866, 160, stage)
            self.assertAlmostEqual(one.above(0), one.drop)
            self.assertAlmostEqual(one.above(one.seconds), 0, places=6)
            self.assertAlmostEqual(one.above(one.seconds / 2), one.drop * 0.75)  # three quarters of the way are still to go after half the time
            self.assertAlmostEqual(one.speed**2, 2 * one.pull * one.drop, places=3)
            self.assertAlmostEqual((one.above(one.seconds - 1e-5) - one.above(one.seconds)) / 1e-5, one.speed, delta=0.2)
            self.assertEqual(one.above(9), 0)  # never below the ground

    def test_the_landing_changes_smoothly_with_the_height(self):
        """No three ready-made landings: every height has its own."""
        for stage in range(1, 6):
            falls = [Fall(points, 866, 160, stage) for points in range(5, 760, 5)]
            for name in ("squash", "burst", "speed"):
                values = [getattr(each, name) for each in falls]
                self.assertEqual(values, sorted(set(values)), name)
                self.assertLess(max(b - a for a, b in zip(values, values[1:])) / values[-1], 0.05, name)

    def test_later_stages_feel_heavier_but_the_height_counts_more(self):
        for part in (SHORT, MIDDLE, LONG):
            stages = [Fall(part * 866, 866, 160, stage) for stage in range(1, 6)]
            for name, order in (("squash", 1), ("burst", 1), ("settle", 1), ("speed", 1), ("lift", -1)):
                values = [getattr(each, name) * order for each in stages]
                self.assertEqual(values, sorted(set(values)), (name, part))
        self.assertGreater(Fall(LONG * 866, 866, 160, 1).squash, Fall(SHORT * 866, 866, 160, 5).squash * 2)

    def test_everything_has_a_limit(self):
        for (_, stage), (_, room), height in itertools.product(STAGES, SCREENS.values(), HEIGHTS):
            top = Fall(room * 3, room, height, stage)
            self.assertTrue(top.force <= 1 and top.squash <= fall.FLATTEST and top.burst <= 1.2 and top.lift <= fall.HIGHEST * height)

    def test_the_times_are_those_of_the_design_boards(self):
        for (_, stage), part in itertools.product(STAGES, (SHORT, MIDDLE, LONG, 0.81)):  # the last is from the very top
            one = Fall(part * 866, 866, 160, stage)
            self.assertTrue(0.05 <= one.ready <= 0.15 and 0.08 <= one.hit <= 0.15 and one.air <= 0.25 and 0.12 <= one.settle <= 0.3, (stage, part))
            self.assertTrue(0.4 <= one.seconds + one.hit + one.air + one.settle <= 1.5, (stage, part))

    def test_the_page_gets_every_number_it_uses(self):
        style = (companion.FOLDER / "style.css").read_text()
        given = set(re.findall(r"--([a-z]+): ", Fall(300, 866, 160).look()))
        used = {name for block in re.findall(r'^\[data-act="(?:fall|land)"\] \{.*?^\}|^@keyframes (?:rush-down|brace|stream|hit|rebound|settle|flop|streak) .*?$', style, re.M | re.S) for name in re.findall(r"var\(--([a-z]+)", block)}
        self.assertTrue(used)
        self.assertEqual(used - given - {"rush", "x", "y", "spin", "down", "land"}, set())  # these are set in the style itself
        self.assertNotRegex(Fall(0.5, 866, 420, 5).look(), r"[^\w\s:;.-]")  # it goes into a script between quotes


class Falling(unittest.TestCase):
    """The creature's window on pretend screens. Time is skipped, not waited for."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.later, self.still, self.path = [], False, []
        self.screens = [self.screen(0, 0, 1470, 956, dock=56)]
        for change in (
            patch.object(store, "DATABASE", Path(folder.name) / "data" / "test.db"),
            patch.object(companion.AppHelper, "callAfter"),
            patch.object(companion.AppHelper, "callLater", lambda wait, task, *values: self.later.append((task, values))),
            patch.object(companion.AppKit, "NSScreen", MagicMock(screens=lambda: self.screens)),
            patch.object(companion, "less_motion", lambda: self.still),
            patch.object(companion, "animate", self.animate),
        ):
            change.start()
            self.addCleanup(change.stop)
        store.setup()
        self.pet = pet = companion.Companion(MagicMock(), MagicMock())
        pet._panel, pet._bubble, pet._bubble_page, pet._page, pet._crown, pet._berry = MagicMock(), MagicMock(), MagicMock(), MagicMock(), 0.2, MagicMock()
        pet._page.isLoading.return_value = pet._bubble.isVisible.return_value = False
        pet._chat.native.isVisible.return_value = False
        pet._panel.screen.side_effect = lambda: self.screens[0]
        self.window = companion.AppKit.NSMakeRect(0, 0, 10, 10)
        pet._panel.frame.side_effect = lambda: self.window
        pet._panel.setFrame_display_.side_effect = lambda frame, _: setattr(self, "window", companion.AppKit.NSMakeRect(*frame[0], *frame[1]))
        pet._place()

    def screen(self, x, y, wide, high, dock):
        rect, screen = companion.AppKit.NSMakeRect, MagicMock()
        screen.frame.return_value, screen.visibleFrame.return_value = rect(x, y, wide, high), rect(x, y + dock, wide, high - dock - 34)
        return screen

    def animate(self, seconds, draw, then):
        """Twenty steps of a fall, and something in the middle of it if a test wants that."""
        for number in range(21):
            if number == 10 and self.halfway:
                self.halfway()
            draw(number / 20)
            self.path.append(self.feet())
        then()

    halfway = None

    def feet(self):
        """How far its feet are above the ground of the screen it is on."""
        (left, bottom), (wide, high) = self.pet._where()
        screen = next((each for each in self.screens if companion.AppKit.NSPointInRect((left + wide / 2, bottom + high / 2), each.frame())), self.screens[0])
        return bottom + companion.SOLES * high - screen.visibleFrame().origin.y

    def let_go(self, x, above):
        """The user drags it to x, with its feet so far above the ground, and lets go. Returns the acts shown and the landing."""
        self.path, self.later = [], []
        self.pet._page.evaluateJavaScript_completionHandler_.reset_mock()
        height = self.pet._settings["height"]
        area = next(each for each in self.screens if companion.AppKit.NSPointInRect((x, each.frame().origin.y + 1), each.frame())).visibleFrame()
        self.pet._grip, self.pet._moved = (0, 0), True
        self.pet._move((x - height * companion.SHAPE / 2, area.origin.y - companion.SOLES * height + above))
        self.pet._let_go()
        scripts = " ".join(call.args[0] for call in self.pet._page.evaluateJavaScript_completionHandler_.call_args_list)
        impact = re.findall(r"dataset.impact = '(\w+)'", scripts)
        return [act for act in re.findall(r"dataset.act = '(\w+)'", scripts)], impact and impact[-1]

    def finish(self):
        for _ in range(50):
            if self.later:
                self.pet._act_ends = 0
                task, values = self.later.pop(0)
                task(*values)

    def test_it_always_ends_on_the_ground_on_every_screen_and_at_every_size(self):
        for (wide, high), dock, height in itertools.product(SCREENS.values(), (0, 56, 110), HEIGHTS):
            self.screens = [self.screen(0, 0, wide, high, dock)]
            self.pet.change("height", height)
            self.pet._place()
            self.assertAlmostEqual(self.feet(), 0)
            for part in (0.01, SHORT, MIDDLE, 0.5):
                acts, impact = self.let_go(wide / 2, part * high)
                self.assertEqual(acts, ["fall", "land"])
                self.assertAlmostEqual(self.path[0], part * high)
                self.assertEqual(self.path, sorted(self.path, reverse=True))  # only ever down
                steps = [a - b for a, b in zip(self.path, self.path[1:])]
                self.assertTrue(all(b > a for a, b in zip(steps, steps[1:])), "it must get faster all the way")
                self.assertAlmostEqual(self.feet(), 0)
                self.finish()
                self.assertAlmostEqual(self.feet(), 0)
                self.assertEqual((self.pet._fall, self.pet._act), (None, None))

    def test_from_the_top_it_lands_much_harder_than_from_just_above_the_ground(self):
        landings = {}
        for name, above in (("top", 700), ("middle", 230), ("low", 30)):
            _, landings[name] = self.let_go(700, above)
            style = " ".join(call.args[0] for call in self.pet._page.evaluateJavaScript_completionHandler_.call_args_list)
            landings[name] = landings[name], float(re.search(r"--flat: ([\d.]+)", style)[1]), float(re.search(r"--burst: ([\d.]+)", style)[1])
        self.assertEqual([landings[name][0] for name in ("low", "middle", "top")], ["gentle", "medium", "heavy"])
        self.assertLess(1 - landings["low"][1], 0.2 * (1 - landings["top"][1]))
        self.assertLess(landings["low"][2], 0.3 * landings["top"][2])

    def test_it_lands_on_the_screen_it_was_let_go_over_and_stays_inside(self):
        self.screens.append(self.screen(1470, -200, 1920, 1080, dock=0))
        self.let_go(2400, 500)
        self.assertAlmostEqual(self.feet(), 0)
        self.assertAlmostEqual(self.pet._where().origin.y + companion.SOLES * 160, -200)
        self.let_go(1475, 300)  # half on the other screen
        self.assertAlmostEqual(self.pet._where().origin.x, 1470)
        self.assertAlmostEqual(store.companion()["x"], 1470 + 80 * companion.SHAPE)
        self.pet._place()
        self.assertAlmostEqual(self.pet._where().origin.y + companion.SOLES * 160, -200)  # it is still there after a restart

    def test_the_ground_is_found_again_when_the_screen_the_dock_or_its_size_changes(self):
        self.let_go(1400, 300)
        for screen in (self.screen(0, 0, 1470, 956, dock=0), self.screen(0, 0, 1470, 956, dock=120), self.screen(0, 0, 1024, 640, dock=70)):
            self.screens = [screen]
            self.pet._find_ground()
            self.assertAlmostEqual(self.feet(), 0)
            self.assertLessEqual(self.pet._where().origin.x + self.pet._where().size.width, screen.frame().size.width + 0.001)
        for height in HEIGHTS:
            self.pet.change("height", height)
            self.pet._place()
            self.assertAlmostEqual(self.feet(), 0)

    def test_below_the_ground_it_only_steps_up(self):
        self.assertEqual(self.let_go(700, -40)[0], [])
        self.assertAlmostEqual(self.feet(), 0)

    def test_less_motion_puts_it_down_at_once(self):
        self.still = True
        self.assertEqual((self.let_go(700, 500)[0], self.path), ([], []))
        self.assertAlmostEqual(self.feet(), 0)

    def test_an_approval_card_ends_the_fall_at_once(self):
        def card():
            self.pet._status = "waiting"
            self.pet._show_status()
        self.halfway = card
        acts, _ = self.let_go(700, 500)
        self.assertEqual(acts, ["fall"])  # no landing, nothing flies about
        self.assertEqual(self.path[10:], [self.path[10]] * 11)
        self.assertAlmostEqual(self.feet(), 0)
        self.halfway = None
        self.assertEqual(self.let_go(700, 500)[0], [])  # and none begins while the card is there
        self.assertAlmostEqual(self.feet(), 0)

    def test_it_can_be_caught_in_the_air_and_falls_again(self):
        with patch.object(companion.AppKit, "NSEvent") as mouse:
            mouse.mouseLocation.return_value = MagicMock(x=700, y=400)
            self.halfway = self.pet._hold
            self.let_go(700, 500)
        self.assertGreater(self.feet(), 100)  # held, not fallen on
        self.halfway = None
        self.pet._let_go()  # without moving the hand
        self.assertAlmostEqual(self.feet(), 0)

    def test_a_new_size_in_the_middle_of_a_fall_ends_it_on_the_ground(self):
        self.halfway = lambda: (self.pet.change("height", 320), self.pet._place())
        self.let_go(700, 500)
        self.assertAlmostEqual(self.feet(), 0)
        self.assertEqual(self.pet._where().size.height, 320)

    def test_it_always_looks_into_the_screen(self):
        for x, left in ((1469, True), (100, False), (900, True), (600, False)):
            self.let_go(x, 300)
            self.assertEqual(self.pet._faces_left, left, x)
            self.finish()
            told = " ".join(call.args[0] for call in self.pet._page.evaluateJavaScript_completionHandler_.call_args_list)
            self.assertEqual(re.findall(r"toggle\('left', (\w+)\)", told)[-1], str(left).lower())
        self.screens.append(self.screen(1470, 0, 1920, 1080, dock=0))
        self.let_go(1500, 300)  # the left edge of the screen on the right
        self.assertFalse(self.pet._faces_left)
        for height in HEIGHTS:  # it stays that way at every size
            self.pet.change("height", height)
            self.pet._place()
            self.assertFalse(self.pet._faces_left)

    def test_it_turns_while_it_is_carried_across_the_screen(self):
        with patch.object(companion.AppKit, "NSEvent") as mouse:
            mouse.mouseLocation.return_value = MagicMock(x=1400, y=100)
            self.pet._hold()
            seen = []
            for x in (1300, 900, 700, 200):
                mouse.mouseLocation.return_value = MagicMock(x=x, y=400)
                self.pet._drag()
                seen.append(self.pet._faces_left)
        self.assertEqual(seen, [True, True, False, False])

    def test_another_character_takes_its_place_without_a_fall(self):
        self.let_go(300, 200)
        self.finish()
        before, self.path = tuple(self.pet._where().origin), []
        with patch.object(companion.AppHelper, "callAfter", lambda task: task()), patch.object(self.pet, "_dress") as dress:
            self.pet.change("creature", "aqualin")
            dress.assert_called_once()
            self.assertEqual((self.path, self.pet._fall, tuple(self.pet._where().origin)), ([], None, before))
            self.assertIn("toggle('left', false)", self.pet._page.evaluateJavaScript_completionHandler_.call_args.args[0])  # its new page is told where to look
            self.pet.change("shown", False)
            self.pet.change("shown", True)
        self.assertTrue(self.path)  # called back to the desktop, it does come in from the top

    def test_it_comes_in_from_the_top(self):
        self.pet._arrive()
        self.assertAlmostEqual(self.path[0], 956 - 34 - 56 - 160 + companion.SOLES * 160)
        self.assertAlmostEqual(self.feet(), 0)
        self.assertEqual([call.args[0] for call in self.pet._panel.setAlphaValue_.call_args_list], [0, 1])

    def test_it_does_not_come_in_while_it_is_hidden(self):
        self.pet._settings["shown"] = False
        self.pet._arrive()
        self.assertEqual(self.path, [])
        self.pet._panel.orderOut_.assert_called()

    def test_being_dropped_wakes_it_but_never_hides_the_real_status(self):
        self.let_go(700, 500)
        self.assertEqual((self.pet._status, self.pet._looks()), ("asleep", "ready"))
        self.pet._status = "thinking"
        self.let_go(700, 500)
        self.assertEqual(self.pet._looks(), "thinking")


if __name__ == "__main__":
    unittest.main()
