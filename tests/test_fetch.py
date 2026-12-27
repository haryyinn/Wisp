"""Getting the model, against a pretend page on this Mac. Run with: uv run python -m unittest discover tests"""

import hashlib
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

import fetch
import main
import store

main.record.LOCK = Path("not a copy made for testers")  # that one refuses everything until someone signs in: see test_testing.py

FILE = bytes(range(256)) * 20_000  # 5 MB


class Fetching(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.place = Path(folder.name)
        self.asked, self.breaks, self.status, self.ranges = [], [], None, True
        test = self

        class Page(BaseHTTPRequestHandler):
            def do_GET(self):
                test.asked.append(self.headers["Range"])
                start = int(self.headers["Range"][6:-1]) if test.ranges else 0
                self.send_response(test.status or (206 if test.ranges else 200))
                self.send_header("Content-Length", str(len(FILE) - start))
                self.end_headers()
                self.wfile.write(FILE[start : test.breaks.pop(0) if test.breaks else None])

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.model, self.said = self.place / "models" / "model.gguf", []
        for change in (
            patch.object(fetch, "MODEL", self.model),
            patch.object(fetch, "PART", self.model.with_suffix(".part")),
            patch.object(fetch, "ADDRESS", f"http://127.0.0.1:{server.server_port}/model.gguf"),
            patch.object(fetch, "SIZE", len(FILE)),
            patch.object(fetch, "PRINT", hashlib.sha256(FILE).hexdigest()),
            patch.object(fetch.time, "sleep"),
        ):
            change.start()
            self.addCleanup(change.stop)

    def get(self):
        return fetch.fetch(self.said.append)

    def test_it_arrives_whole(self):
        self.assertEqual(fetch.state()["needed"], True)
        self.assertIsNone(self.get())
        self.assertEqual(self.model.read_bytes(), FILE)
        self.assertFalse(fetch.state()["needed"] or fetch.PART.exists())
        self.assertRegex(self.said[0], r"^Getting the model: \d+%, .+ left$")

    def test_it_goes_on_after_a_break_and_after_wisp_was_closed(self):
        fetch.PART.parent.mkdir()
        fetch.PART.write_bytes(FILE[:1000])
        self.assertTrue(fetch.state()["begun"])
        self.breaks = [2_000_000, 1_000]  # it breaks off twice, the second time before anything new came
        self.assertIsNone(self.get())
        self.assertEqual(self.asked, ["bytes=1000-", "bytes=2000000-", "bytes=2000000-"])
        self.assertIn("Waiting for the internet", self.said)
        self.assertEqual(self.model.read_bytes(), FILE)

    def test_a_page_that_starts_again_from_the_beginning_is_fine(self):
        fetch.PART.parent.mkdir()
        fetch.PART.write_bytes(b"x" * 1000)
        self.ranges = False
        self.assertIsNone(self.get())
        self.assertEqual(self.model.read_bytes(), FILE)

    def test_any_other_file_is_thrown_away(self):
        with patch.object(fetch, "PRINT", "0" * 64):
            self.assertIn("damaged", self.get())
        self.assertFalse(self.model.exists() or fetch.PART.exists())

    def test_no_room_and_a_missing_page_are_said_in_words(self):
        with patch.object(fetch.shutil, "disk_usage", return_value=types.SimpleNamespace(free=2_000_000_000)):
            self.assertFalse(fetch.state()["fits"])
            self.assertIn("this Mac has 2.0 GB", self.get())
        self.assertEqual(self.asked, [])
        self.status = 404
        self.assertIn("error (404)", self.get())

    def test_the_window_hears_how_it_went_and_it_never_runs_twice(self):
        with patch.object(store, "DATABASE", self.place / "data" / "t.db"), patch.object(main, "Model"), patch.object(main, "Voice"):
            store.setup()
            api = main.Api()
            api._window, api.wake = MagicMock(), MagicMock()
            with api._fetching:
                api.get_model()
            self.assertEqual(self.asked, [])
            with patch.object(main.threading, "Thread", side_effect=lambda target, daemon: types.SimpleNamespace(start=target)):
                api.get_model()
                api.get_model()
        self.assertEqual(len(self.asked), 1)
        self.assertIn('"text": "", "problem": ""', api._window.run_js.call_args.args[0])
        api.wake.assert_called_once()


class Places(unittest.TestCase):
    def places(self, folder):
        code = "import places; print(places.SEALED, places.KEPT, places.VOICES, places.program('llama-server'), sep='\\n')"
        found = subprocess.run([sys.executable, "-B", "-c", code], cwd=folder, env={"HOME": "/practice", "PATH": "/usr/bin"}, capture_output=True, text=True, check=True)
        return found.stdout.splitlines()

    def test_in_its_own_folder_everything_stays_there(self):
        self.assertEqual(self.places(ROOT / "app"), ["False", str(ROOT), str(ROOT / "models" / "voice"), "/opt/homebrew/bin/llama-server"])

    def test_a_sealed_app_keeps_nothing_inside_itself(self):
        with tempfile.TemporaryDirectory() as folder:
            inside = Path(folder).resolve() / "Wisp Beta.app" / "Contents"
            (inside / "Resources" / "app").mkdir(parents=True)
            (inside / "Resources" / "app" / "places.py").write_text((ROOT / "app" / "places.py").read_text())
            self.assertEqual(self.places(inside / "Resources" / "app"), ["True", "/practice/Library/Application Support/Wisp", str(inside / "Resources" / "models" / "voice"), str(inside / "MacOS" / "llama-server")])


if __name__ == "__main__":
    unittest.main()
