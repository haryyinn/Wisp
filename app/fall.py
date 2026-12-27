"""How the creature falls and lands. Only sums: companion.py moves its window, and style.css draws what these numbers say.

Nothing is chosen from a list of ready-made landings. The height gives the speed, and the speed gives everything else."""

import math

TOP_TO_BOTTOM = 0.6  # seconds a level 1 creature falls from the top of the screen
GENTLE, MEDIUM = 0.35, 0.63  # landing speeds, compared with a fall from the very top: from about 12% and 40% of the screen's height
WEIGHTS = (1, 1.1, 1.3, 1.6, 2)  # how heavy each of the five stages feels, the same for every creature
FLATTEST, HIGHEST = 0.5, 0.3  # the most it is squashed, and the highest it bounces, compared with its own height
TALL = 1020  # the height of a drawing, in its own units


class Fall:
    """One fall over `drop` points, on a screen that is `room` points high, by a creature that is `height` points tall."""

    def __init__(self, drop, room, height, stage=1):
        weight = WEIGHTS[stage - 1]
        self.drop = drop
        self.pull = 2 * room / TOP_TO_BOTTOM**2 * (0.9 + 0.1 * weight)  # larger ones fall a little faster
        self.seconds = math.sqrt(2 * drop / self.pull)
        self.speed = self.pull * self.seconds  # when it hits the ground, in points a second
        self.force = min(self.speed * TOP_TO_BOTTOM / (2 * room), 1)
        self.impact = "gentle" if self.force < GENTLE else "medium" if self.force < MEDIUM else "heavy"

        self.squash = min(0.44 * self.force**1.3 * (0.85 + 0.15 * weight), FLATTEST)
        self.lift = min((0.31 - 0.08 * weight) ** 2 * drop, HIGHEST * height)  # part of the speed comes back, less for a heavy one
        self.ready = min(0.12, 0.4 * self.seconds)  # it sees the ground coming
        self.hit = 0.08 + 0.06 * self.force
        self.air = 2 * math.sqrt(2 * self.lift / self.pull)
        self.settle = 0.12 + 0.12 * self.force * (0.6 + 0.4 * weight)
        self.burst = min(self.force * (0.8 + 0.2 * weight), 1.2)  # the size of the leaves, flames or water around it
        self.lasts = max(self.hit + self.air + self.settle, 0.35 + 0.65 * self.force)  # until the last leaf is gone
        self._unit = TALL / height

    def above(self, seconds):
        """How far it still is above the ground."""
        return max(self.drop - self.pull * seconds**2 / 2, 0)

    def look(self):
        """The same fall for style.css."""
        numbers = {
            "force": self.force, "burst": self.burst, "stretch": 1 + 0.16 * self.force, "thin": 1 - 0.09 * self.force, "flat": 1 - self.squash, "wide": 1 + 0.75 * self.squash,
            "lift": f"{-self.lift * self._unit:.0f}px", **{name: f"{seconds:.3f}s" for name, seconds in (
                ("falls", self.seconds), ("ready", self.ready), ("hit", self.hit), ("air", self.air), ("settle", self.settle), ("lasts", self.lasts))},
        }  # fmt: skip
        return "; ".join(f"--{name}: {value if isinstance(value, str) else round(value, 3)}" for name, value in numbers.items())
