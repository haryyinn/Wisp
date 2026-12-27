"""Sign in with Google, for testers. Google's own page opens in their browser, so Wisp never sees the password. It learns their name and
address and nothing else, and keeps no key to the account.

This follows Google's rules for desktop apps: https://developers.google.com/identity/protocols/oauth2/native-app"""

import base64
import hashlib
import hmac
import json
import secrets
import ssl
import subprocess
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler
from socketserver import TCPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import safety

GOOGLE = safety.ROOT / "testing" / "google.json"  # the file Google hands out for a "Desktop app"
ASK, TRADE = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token"
SECONDS = 180  # to sign in


def ready():
    return GOOGLE.exists()


def sign_in(cancelled):
    """Returns the name and address, or raises ValueError with something to show."""
    ours = json.loads(GOOGLE.read_text()).get("installed")
    if not ours:
        raise ValueError("This copy of Wisp has the wrong kind of Google file: it has to be one for a desktop app.")
    state, nonce, proof = (secrets.token_urlsafe(48) for _ in range(3))  # so that nobody else can slip in an answer, or use this one
    with TCPServer(("127.0.0.1", 0), _Reply) as door:  # only this Mac can reach it, and only until the answer is there
        door.timeout, door.state, door.answer = 0.3, state, None
        here = f"http://127.0.0.1:{door.server_address[1]}"
        challenge = base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b"=").decode()
        wish = {"client_id": ours["client_id"], "redirect_uri": here, "response_type": "code", "scope": "openid email profile", "state": state, "nonce": nonce,
                "code_challenge": challenge, "code_challenge_method": "S256", "prompt": "select_account"}  # fmt: skip
        subprocess.run(["open", f"{ASK}?{urlencode(wish)}"], capture_output=True, timeout=20)
        ends = time.monotonic() + SECONDS
        while not door.answer:
            if cancelled.is_set() or time.monotonic() > ends:
                raise ValueError("Signing in was not finished. Please try again.")
            door.handle_request()
    if "code" not in door.answer:
        raise ValueError("Google did not get your yes, so nothing was shared.")
    return _who(_trade({"grant_type": "authorization_code", "code": door.answer["code"][0], "client_id": ours["client_id"], "client_secret": ours["client_secret"], "redirect_uri": here, "code_verifier": proof}), ours["client_id"], nonce)


def _trade(form):
    try:
        with urllib.request.urlopen(urllib.request.Request(TRADE, urlencode(form).encode()), timeout=20, context=ssl.create_default_context()) as reply:
            return json.loads(reply.read(100_000))
    except urllib.error.HTTPError as problem:
        raise ValueError(f"Google did not accept the sign-in (error {problem.code}). Please try again.") from problem
    except (OSError, ValueError) as problem:
        raise ValueError("Google could not be reached. Is this Mac online?") from problem


def _who(reply, client, nonce):
    """The answer came straight from Google over a checked connection, so Google's rules ask only for these checks."""
    try:
        middle = reply["id_token"].split(".")[1]
        person = json.loads(base64.urlsafe_b64decode(middle + "=" * (-len(middle) % 4)))
        fits = person["iss"] in ("https://accounts.google.com", "accounts.google.com") and person["aud"] == client and person["exp"] > time.time() and hmac.compare_digest(person["nonce"], nonce) and person["email_verified"] is True and "@" in str(person["email"])
        found = {"name": " ".join(str(person.get("name") or str(person["email"]).split("@")[0]).split())[:80], "email": str(person["email"])[:120], "checked_by": "Google"}
    except (KeyError, IndexError, TypeError, ValueError):
        fits = False
    if not fits:
        raise ValueError("Google's answer did not fit, so it was not used. Please try again.")
    return found


class _Reply(BaseHTTPRequestHandler):
    """Takes one answer from the browser, and only the one that belongs to this sign-in."""

    timeout = 3  # for a visitor who says nothing

    def do_GET(self):
        asked = urlsplit(self.path)
        answer = parse_qs(asked.query)
        fits = asked.path == "/" and hmac.compare_digest(answer.get("state", [""])[0].encode(), self.server.state.encode())
        if fits:
            self.server.answer = answer
        page = b"<!doctype html><meta charset=utf-8><title>Wisp</title><p style='font:18px system-ui;margin:15vh auto;text-align:center'>You can close this tab and go back to Wisp." if fits else b"Not found"
        self.send_response(200 if fits else 404)
        for name, value in {"Content-Type": "text/html", "Content-Length": len(page), "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'", "Connection": "close"}.items():
            self.send_header(name, str(value))
        self.end_headers()
        self.wfile.write(page)

    def log_message(self, *_):
        pass  # the address holds the answer, so it is written nowhere
