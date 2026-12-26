"""Run with: uv run python -m unittest discover tests. Nothing here uses the real internet."""

import json
import socket
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import agent
import safety
import store
import tools
import web

FOUND = [("Ripe mangoes", "https://www.mango.org/ripe/", "Keep them warm.")]


def said(text):
    return {"role": "user", "content": text}


def did(tool, result="something", files=()):
    return {"role": "step", "content": json.dumps({"tool": tool, "result": result, "files": list(files)})}


class Permission(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for change in (
            patch.object(store, "DATABASE", Path(folder.name) / "data" / "test.db"),
            patch.object(safety, "CONFIG", Path(folder.name) / "config.json"),
            patch.object(web, "search", return_value=FOUND),
            patch.object(web, "read", return_value=("Ripe", "Keep them warm.")),
        ):
            change.start()
            self.addCleanup(change.stop)
        store.setup()

    def use(self, name, sent, *chat, agree=False):
        """Ask for the internet. Returns what happened and the card that was shown, if any."""
        approve = MagicMock(return_value=agree)
        step = tools.run(name, json.dumps({"words" if name == "search_web" else "address": sent}), "", approve, chat)
        return step, approve.call_args and approve.call_args.args[0]

    def test_a_search_needs_no_click_while_nothing_private_was_read(self):
        nothing_found = did("search_chats", tools.NOTHING_SAID)
        step, card = self.use("search_web", "mango ripening", said("how do I ripen a mango?"), nothing_found, did("search_web"))
        self.assertIsNone(card)
        self.assertEqual((step["decision"], step["files"][0]["url"]), ("not needed", FOUND[0][1]))

    def test_words_sent_as_a_list_work_and_are_still_checked(self):
        step, card = self.use("search_web", ["mango", "ripening"], said("how do I ripen a mango?"))
        self.assertIsNone(card)
        web.search.assert_called_once_with("mango ripening")
        self.assertEqual(step["title"], "Searched the web for mango ripening")
        _, card = self.use("search_web", ["Northwind", "price 41"], said("read supplier.txt"), did("read_file"))
        self.assertIn("Northwind price 41", json.dumps(card))
        web.search.assert_called_once()

    def test_after_something_private_new_words_need_a_click(self):
        for tool in ("read_file", "find_files", "list_files", "search_chats", "run_command"):
            chat = said("what is the weather in Pune?"), did(tool)
            self.assertIsNone(self.use("search_web", "weather Pune", *chat)[1], tool)  # the user typed these words
            step, card = self.use("search_web", "weather Pune account 4417", *chat)
            self.assertEqual((card["detail"], step["decision"]), ("weather Pune account 4417", "declined"))
            web.search.assert_called_once()  # only the first one was sent
            web.search.reset_mock()

    def test_only_known_addresses_open_without_a_click(self):
        search = did("search_web", files=[{"url": FOUND[0][1]}])
        for address in ("https://www.mango.org/ripe/", "http://mango.org/ripe", "https://example.com/a"):
            self.assertIsNone(self.use("read_page", address, said("see example.com/a."), search)[1], address)
        for address in ("https://mango.org/ripe/?secret=4417", "https://evil.example/ripe", "https://example.com/a/b"):
            step, card = self.use("read_page", address, said("see example.com/a."), search)
            self.assertEqual((card["detail"], step["decision"]), (address, "declined"))
        web.read.assert_called_with("https://example.com/a")

    def test_yes_sends_exactly_what_the_card_says(self):
        step, card = self.use("search_web", "Pune account 4417", did("read_file"), agree=True)
        self.assertEqual(step["decision"], "approved")
        web.search.assert_called_once_with(card["detail"])

    def test_the_weather_follows_the_same_rules_as_a_search(self):
        with patch.object(web, "weather", return_value=("Pune", "24 °C")) as weather:
            ask = lambda place, *chat: tools.run("weather", json.dumps({"place": place}), "", lambda card: False, chat)
            self.assertEqual(ask("Pune", said("weather in Pune?"), did("read_file"))["title"], "Checked the weather in Pune")
            self.assertEqual(ask("Pune account 4417", said("weather in Pune?"), did("read_file"))["decision"], "declined")
            weather.assert_called_once()

    def test_it_can_be_switched_off(self):
        self.assertIn(agent.ONLINE, agent._instructions())
        store.save_setting("internet", "off")
        names = {tool["function"]["name"] for tool in tools.available()}
        self.assertEqual(names & {"weather", "search_web", "read_page"}, set())
        self.assertIn(agent.OFFLINE, agent._instructions())
        self.assertEqual(self.use("search_web", "mango")[0]["title"], "Not allowed")
        web.search.assert_not_called()

    def test_a_model_that_reads_a_file_and_then_searches_is_stopped(self):
        """The whole path: what a tool returned a moment ago counts too, not only what was saved before."""
        replies = iter([[("tool", {"name": "calculate", "arguments": '{"expression": "1+1"}'})],
                        [("tool", {"name": "list_files", "arguments": '{"folder": ""}'})],
                        [("tool", {"name": "search_web", "arguments": '{"words": "secret 4417"}'})]])  # fmt: skip
        model, approve = MagicMock(), MagicMock(return_value=False)
        model.reply.side_effect = lambda *_: next(replies)
        model.cancelled.is_set.return_value = False
        list(agent.answer(model, [said("tidy up")], "quick", approve))
        approve.assert_called_once()
        web.search.assert_not_called()


class Fetching(unittest.TestCase):
    def test_nothing_on_the_users_own_network_is_read(self):
        class Private(BaseHTTPRequestHandler):
            def do_GET(self):
                raise AssertionError("this Mac was asked for a page")

        server = HTTPServer(("127.0.0.1", 0), Private)
        self.addCleanup(server.server_close)
        real = socket.create_connection
        with patch.object(web.socket, "create_connection", lambda address, seconds: real(("127.0.0.1", server.server_port), seconds)):
            for address in ("http://localhost/", "http://a-public-name.example/", "https://192.168.1.1/", "http://[::1]/"):
                with self.assertRaises(safety.NotAllowed, msg=address):
                    web.read(address)

    def test_only_ordinary_addresses(self):
        with patch.object(web.socket, "create_connection", side_effect=AssertionError("it connected")):
            for address in ("file:///etc/hosts", "ftp://example.com", "http://me:secret@example.com", "http://example.com:8080", "javascript:1", "example"):
                with self.assertRaises(safety.NotAllowed, msg=address):
                    web.read(address)

    def page(self, answer):
        """Read a page from a pretend website that sends exactly this."""
        ours, theirs = socket.socketpair()
        self.addCleanup(theirs.close)

        def serve():
            self.asked = theirs.recv(65_536).decode()
            theirs.sendall(answer.encode())
            theirs.close()

        threading.Thread(target=serve, daemon=True).start()
        with patch.object(web, "_public", return_value=ours):
            return web.read("http://example.com/a page?q=mango")

    def test_a_page_becomes_plain_text_and_nothing_personal_is_sent(self):
        body = "<title>Ripe &amp; ready</title><nav>Menu</nav><script>bad()</script><h1>Mangoes</h1><p>Keep <b>warm</b>.<p>Eat."
        title, text = self.page(f"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: {len(body)}\r\n\r\n{body}")
        self.assertEqual((title, text), ("Ripe & ready", "Mangoes\nKeep warm.\nEat."))
        self.assertTrue(self.asked.startswith("GET /a%20page?q=mango HTTP/1.1"))
        self.assertNotRegex(self.asked.lower(), f"cookie|authorization|referer|{Path.home().name.lower()}")

    def test_a_busy_search_service_is_asked_again_twice_and_no_more(self):
        busy = json.dumps({"result": {"isError": True, "content": [{"type": "text", "text": "Rate limited"}]}})
        page = {"title": "Ripe", "url": "https://mango.org", "description": "Warm."}
        good = json.dumps({"result": {"content": [{"type": "text", "text": json.dumps({"results": {"web": [page]}})}]}})
        with patch.object(web.time, "sleep") as sleep, patch.object(web, "_fetch", side_effect=[("", busy), ("", good)]) as fetch:
            self.assertEqual(web.search("mango"), [("Ripe", "https://mango.org", "Warm.")])
            self.assertEqual((fetch.call_count, sleep.call_args.args), (2, (2,)))
        with patch.object(web.time, "sleep"), patch.object(web, "_fetch", return_value=("", busy)) as fetch:
            with self.assertRaisesRegex(ValueError, "busy"):
                web.search("mango")
            self.assertEqual(fetch.call_count, 3)

    def test_the_text_of_the_results_is_kept(self):
        page = {"title": "Weather", "url": "https://sky.org", "description": "Now.", "snippets": ["24 degrees", "Dry " * 400]}
        with patch.object(web, "_fetch", return_value=("", json.dumps({"result": {"content": [{"type": "text", "text": json.dumps({"results": {"web": [page]}})}]}}))):
            summary = web.search("weather")[0][2]
        self.assertTrue(summary.startswith("Now. 24 degrees Dry"))
        self.assertEqual(len(summary), web.SUMMARY)

    def test_the_weather_is_for_the_largest_town_and_old_names_work(self):
        towns = [{"name": "Bengaluru", "latitude": 1, "longitude": 1, "population": 5, "country": "Nowhere"}, {"name": "Bengaluru", "admin1": "Karnataka", "country": "India", "latitude": 12.9, "longitude": 77.5, "population": 8_000_000}, {"name": "Bengaluru Airport", "latitude": 2, "longitude": 2}]
        days = {"time": ["2026-12-26", "2026-12-27", "2026-12-28"], "weather_code": [0, 61, 3], "temperature_2m_max": [28.6, 27, 26], "temperature_2m_min": [17.6, 18, 16], "precipitation_probability_max": [4, 80, None]}
        now = {"temperature_2m": 23.7, "apparent_temperature": 23.2, "weather_code": 2, "wind_speed_10m": 12.1}
        with patch.object(web, "_fetch", side_effect=[("", json.dumps({"results": towns})), ("", json.dumps({"current": now, "daily": days}))]) as fetch:
            where, text = web.weather("Bangalore, India")
        self.assertIn("name=Bengaluru&", fetch.call_args_list[0].args[0])
        self.assertIn("latitude=12.9&", fetch.call_args_list[1].args[0])
        self.assertEqual(where, "Bengaluru, Karnataka, India")
        self.assertIn("24 °C, feels like 23 °C, partly cloudy", text)
        self.assertIn("Tomorrow: 18 to 27 °C, rain, 80% chance of rain\nMonday 28 December: 16 to 26 °C, cloudy", text)
        with patch.object(web, "_fetch", return_value=("", json.dumps({"results": [towns[2]]}))), self.assertRaisesRegex(ValueError, "no town"):
            web.weather("Bengaluru")

    def test_problems_are_explained(self):
        for answer, problem in (("HTTP/1.1 404 Not Found\r\n\r\n", "error 404"), ("HTTP/1.1 200 OK\r\nContent-Type: image/png\r\n\r\n", "not a page with text")):
            with self.assertRaisesRegex(ValueError, problem):
                self.page(answer)


if __name__ == "__main__":
    unittest.main()
