"""Starts and stops the voice process (speech.py) and passes on what it hears.

What is heard becomes an ordinary message. Nothing here can approve, decide or run anything."""

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import objc

ENGINE = [sys.executable, "-u", str(Path(__file__).resolve().parent / "speech.py")]
CACHE = Path(os.confstr(65538)).resolve()  # where macOS keeps prepared graphics code; Whisper is 5 s slower without it
SANDBOX = f"""(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write* (literal "/dev/null") (subpath "{CACHE}/com.apple.metal"))"""
ASK = "Allow the microphone for the app that started Wisp in System Settings, Privacy & Security, Microphone. Then try again."


class Voice:
    """Call these from any thread. What happens comes back through on_event(name, details)."""

    def __init__(self, on_event):
        self._on_event = on_event
        self._engine = None
        self._lock = threading.Lock()

    def listen(self):
        """Open the microphone. The first time, macOS asks the user whether it may."""
        may_listen(lambda allowed: self._order("listen") if allowed else self._on_event("problem", {"text": ASK}))

    def finish(self):
        self._order("finish", start=False)

    def cancel(self):
        self._order("cancel", start=False)

    def quit(self):
        """End the voice process. Its memory is free at once, and the microphone is off."""
        with self._lock:
            engine, self._engine = self._engine, None
        if engine:
            engine.kill()

    def _order(self, order, start=True, **details):
        with self._lock:
            if not self._engine or self._engine.poll() is not None:
                if not start:
                    return
                self._engine = subprocess.Popen(
                    ["/usr/bin/sandbox-exec", "-p", SANDBOX, *ENGINE],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
                )  # fmt: skip
                threading.Thread(target=self._read, args=(self._engine,), daemon=True).start()
            try:
                self._engine.stdin.write(json.dumps({"do": order, **details}) + "\n")
            except OSError:  # it ended just now; the next order starts a new one
                pass

    def _read(self, engine):
        for line in engine.stdout:
            event = json.loads(line)
            if engine is self._engine:
                self._on_event(event.pop("event"), event)
        if engine is self._engine:
            self._on_event("off", {})


def may_listen(then):
    """macOS answers 3 for yes and 0 when the user was never asked."""
    objc.loadBundle("AVFoundation", {}, "/System/Library/Frameworks/AVFoundation.framework")
    device = objc.lookUpClass("AVCaptureDevice")
    allowed = device.authorizationStatusForMediaType_("soun")
    if allowed != 0:
        return then(allowed == 3)
    block = {"callable": {"retval": {"type": b"v"}, "arguments": {0: {"type": b"^v"}, 1: {"type": b"Z"}}}}
    objc.registerMetaDataForSelector(b"AVCaptureDevice", b"requestAccessForMediaType:completionHandler:", {"arguments": {3: block}})
    device.requestAccessForMediaType_completionHandler_("soun", lambda yes: then(bool(yes)))
