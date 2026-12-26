"""Checks that what the model writes becomes the right boxes, arrows and bars, and that the whiteboard can do nothing else."""

import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import board
import tools


def links(text):
    drawing = board.read("flowchart", "", text)
    names = [box["text"] for box in drawing["boxes"]]
    return [(names[arrow["from"]], names[arrow["to"]], arrow["text"]) for arrow in drawing["arrows"]]


class Reading(unittest.TestCase):
    def test_decisions_and_chains(self):
        self.assertEqual(
            links("Order -> In stock?\n1. In stock? -> Ship it | yes\n- In stock? -> Reorder : no\nReorder -> Wait -> in stock?"),
            [("Order", "In stock?", ""), ("In stock?", "Ship it", "yes"), ("In stock?", "Reorder", "no"), ("Reorder", "Wait", ""), ("Wait", "In stock?", "")],
        )

    def test_a_colon_inside_a_step_stays_in_the_step(self):
        self.assertEqual(links("Step 1: Collect -> Step 2: Pay"), [("Step 1: Collect", "Step 2: Pay", "")])

    def test_the_way_other_programs_write_flowcharts(self):
        self.assertEqual(links("```mermaid\nflowchart TD\nA[Start] -->|go| B{Ready?}\nB --> A\n```"), [("Start", "Ready?", "go"), ("Ready?", "Start", "")])

    def test_bars(self):
        bars = board.read("bar chart", "Costs", "Rent: 12,000 rupees\nFood = $6.5")["bars"]
        self.assertEqual(bars, [{"text": "Rent", "value": 12000}, {"text": "Food", "value": 6.5}])
        self.assertRaises(ValueError, board.read, "bars", "", "Rent is high")

    def test_too_much_and_nothing(self):
        self.assertRaises(ValueError, board.read, "flowchart", "", " -> ".join(f"Step {n}" for n in range(60)))
        self.assertEqual(board.read("flowchart", "", "")["boxes"], [])


class Drawing(unittest.TestCase):
    def test_drawing_needs_no_card_and_can_be_opened_again_from_the_chat(self):
        step = tools.run("draw", json.dumps({"kind": "flowchart", "title": "Plan", "lines": ["A -> B"]}), "", self.fail)
        self.assertEqual((step["title"], step["decision"]), ("Drew Plan", "not needed"))
        self.assertEqual(len(step["files"][0]["drawing"]["boxes"]), 2)

    def test_the_window_is_reused_and_words_cannot_become_code(self):
        with patch.object(board.webview, "create_window") as create:
            paper = board.Board()
            paper.show(board.read("flowchart", "", 'A -> </script>"); alert(1)//'))
            paper.show(board.read("flowchart", "", "A -> B"))
        create.assert_called_once()
        drawing = board.read("flowchart", "", 'A -> </script>"); alert(1)//')
        paper.show(drawing)
        script = create.return_value.run_js.call_args.args[0]
        self.assertEqual(json.loads(script.removeprefix("show(").removesuffix(")")), drawing)

    def test_a_picture_goes_only_where_the_user_chose(self):
        with tempfile.TemporaryDirectory() as folder:
            paper = board.Board()
            paper._window = MagicMock()
            paper._window.create_file_dialog.return_value = None
            self.assertIsNone(paper.save("data:image/png;base64," + base64.b64encode(b"picture").decode()))
            paper._window.create_file_dialog.return_value = (f"{folder}/x.png",)
            paper.save("data:image/png;base64," + base64.b64encode(b"picture").decode())
            self.assertEqual(Path(folder, "x.png").read_bytes(), b"picture")

    def test_the_page_can_only_save(self):
        self.assertEqual({name for name in dir(board.Board) if not name.startswith("_")}, {"show", "save"})
        self.assertIn("default-src 'none'", board.PAGE.read_text())


if __name__ == "__main__":
    unittest.main()
