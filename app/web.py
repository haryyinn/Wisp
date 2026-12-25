"""The only file that uses the internet. It searches and reads public pages. tools.py decides when that needs a click."""

import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
from html.parser import HTMLParser
from urllib.parse import quote, urljoin, urlsplit

import safety

SEARCH = "https://api.you.com/mcp/free"  # open to programs without an account, up to 100 searches a day
SECONDS = 10
MAX_BYTES = 2_000_000
RESULTS = 5
WAITS = (0, 2, 4)  # the service is often busy for a second or two: seconds to wait before each try


def search(words):
    """Return the best pages as (title, address, summary)."""
    request = {"name": "you-search", "arguments": {"query": words, "count": RESULTS}}
    for wait in WAITS:
        time.sleep(wait)
        _, reply = _fetch(SEARCH, json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": request}))
        result = json.loads(reply).get("result", {})
        if result.get("content") and not result.get("isError"):
            break
    else:
        raise ValueError("the free search service is busy. Try again in a minute. It allows 100 searches a day")
    found = json.loads(result["content"][0]["text"])["results"]
    pages = [page for kind in ("web", "news") for page in found.get(kind, [])]
    return [(_plain(page["title"]), page["url"], _plain(page.get("description", ""))[:300]) for page in pages[:RESULTS]]


def read(address):
    """Return a page's title and text."""
    kind, data = _fetch(address)
    if kind not in ("text/html", "application/xhtml+xml", "text/plain"):
        raise ValueError(f"that is not a page with text ({kind or 'unknown kind'})")
    if kind == "text/plain":
        return "", data
    page = _Text()
    page.feed(data)
    main = "".join(page.main)
    return _plain(page.title), re.sub(r"\s*\n\s*", "\n", re.sub(r"[^\S\n]+", " ", main if len(main) > 400 else "".join(page.all))).strip()


def same_place(address):
    """An address without the parts people leave out, for comparing two of them."""
    return re.sub(r"^(https?://)?(www\.)?", "", address.strip().rstrip("/.,;:!?)\"'"), flags=re.I).split("#")[0].casefold()


def _fetch(address, body=None):
    """Get one public page. Nothing about the user is sent: no cookies, no sign-in, no name."""
    ends = time.monotonic() + 2 * SECONDS
    for _ in range(5):
        parts = urlsplit(address)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.port not in (None, 80, 443):
            raise safety.NotAllowed("Only ordinary web pages can be read.")
        connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=SECONDS)
        try:
            connection.sock = _public(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
            if parts.scheme == "https":
                connection.sock = ssl.create_default_context().wrap_socket(connection.sock, server_hostname=parts.hostname)
            headers = {"User-Agent": "Mozilla/5.0 (compatible; desktop-assistant/1.0)", "Accept-Language": "en", "Accept-Encoding": "identity"}
            headers |= {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"} if body else {"Accept": "text/html, text/plain"}
            path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=~-._") + (f"?{quote(parts.query, safe='/%:@!$&()*+,;=~-._?')}" if parts.query else "")
            connection.request("POST" if body else "GET", path, body, headers)
            reply = connection.getresponse()
            if reply.status in (301, 302, 303, 307, 308) and not body:
                address = urljoin(address, reply.getheader("Location", ""))
                continue
            if reply.status != 200:
                raise ValueError(f"the website answered with error {reply.status}")
            data = b""
            while len(data) < MAX_BYTES and time.monotonic() < ends and (piece := reply.read1(65_536)):
                data += piece
            kind = reply.headers.get_content_type()
            letters = reply.headers.get_content_charset() or "utf-8"
        except ssl.SSLError as problem:
            raise ValueError("the website's security certificate could not be checked") from problem
        except OSError as problem:
            raise ValueError("the website could not be reached. The Mac may be offline") from problem
        finally:
            connection.close()
        try:
            return kind, data.decode(letters, "replace")
        except LookupError:  # a kind of text Python does not know
            return kind, data.decode("utf-8", "replace")
    raise ValueError("the website kept sending the request elsewhere")


def _public(host, port):
    """Connect, but never to this Mac or anything else on the user's own network."""
    sock = socket.create_connection((host, port), SECONDS)
    place = ipaddress.ip_address(sock.getpeername()[0].split("%")[0])
    if not (getattr(place, "ipv4_mapped", None) or place).is_global:
        sock.close()
        raise safety.NotAllowed("That address is on your own network, so it is off limits.")
    return sock


def _plain(text):
    return " ".join(re.sub(r"<[^>]*>", "", text).split())


class _Text(HTMLParser):
    """Keeps the words of a page and drops the menus, scripts and forms."""

    SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form", "template", "iframe", "button", "sup"}
    LINES = set("p div br li tr h1 h2 h3 h4 h5 h6 section article table ul ol blockquote pre dd dt".split())

    def __init__(self):
        super().__init__()
        self.title, self.all, self.main, self._inside = "", [], [], []

    def handle_starttag(self, tag, _):
        if tag in self.SKIP or tag in ("main", "article", "title"):
            self._inside.append(tag)
        elif tag in self.LINES:
            self.handle_data("\n")
        elif tag in ("td", "th"):
            self.handle_data(" | ")

    def handle_endtag(self, tag):
        if tag in self._inside:  # also closes anything the page forgot to close
            del self._inside[len(self._inside) - 1 - self._inside[::-1].index(tag):]
        elif tag in self.LINES:
            self.handle_data("\n")

    def handle_data(self, text):
        if self._inside and self._inside[-1] == "title":
            self.title += text
        elif not self.SKIP.intersection(self._inside):
            self.all.append(text)
            if "main" in self._inside or "article" in self._inside:
                self.main.append(text)
