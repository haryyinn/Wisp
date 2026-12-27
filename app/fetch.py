"""Gets the language model, once: one big file from its maker's page, checked before it is used.
If Wisp closes or the internet fails in between, it goes on from where it was."""

import errno
import hashlib
import http.client
import shutil
import ssl
import time
import urllib.error
import urllib.request

from places import MODEL

ADDRESS = f"https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB/resolve/f42033d1f1cbbb6c01610ee05d33644e7a611f49/{MODEL.name}"
SIZE = 6_180_446_624
PRINT = "813360d24b7a366bd376f6ad479d4064d33c00568a9ca69eee514832f31f6514"  # its SHA-256: no other file is ever used
PART = MODEL.with_suffix(".part")
SPARE = 3_000_000_000  # bytes to leave free, because macOS needs some room too
PIECE = 1 << 20


def state():
    return {"needed": not MODEL.exists(), "begun": PART.exists(), "size": _gigabytes(SIZE), "free": _gigabytes(_room()), "fits": _room() + _arrived() > SIZE + SPARE}


def fetch(tell):
    """Works until the model is here. tell(words) hears how far it is. Returns a problem to show, or nothing."""
    PART.parent.mkdir(parents=True, exist_ok=True)
    PART.touch()
    while _arrived() < SIZE:
        if _room() + _arrived() < SIZE + SPARE:
            return f"The model needs {_gigabytes(SIZE + SPARE - _arrived())} GB of free space, and this Mac has {_gigabytes(_room())} GB. Free some space, then try again."
        try:
            _get_more(tell)
        except (OSError, http.client.HTTPException) as problem:
            if isinstance(problem, urllib.error.HTTPError) and problem.code < 500 and problem.code != 429:
                return f"The page with the model gave an error ({problem.code}). Please tell whoever gave you Wisp."
            if getattr(problem, "errno", None) == errno.ENOSPC:
                continue  # the check above says it in words
            tell("Waiting for the internet")
            time.sleep(10)
    tell("Checking the model")
    with open(PART, "rb") as file:
        arrived = hashlib.file_digest(file, "sha256").hexdigest()
    if arrived != PRINT:
        PART.unlink()
        return "The model arrived damaged, so it was not used. Please try again."
    PART.replace(MODEL)


def _get_more(tell):
    before = _arrived()
    request = urllib.request.Request(ADDRESS, headers={"Range": f"bytes={before}-", "User-Agent": "Wisp"})
    with urllib.request.urlopen(request, timeout=30, context=ssl.create_default_context()) as reply, open(PART, "ab") as file:
        if reply.status != 206:  # it sends everything again
            file.truncate(0)
            before = 0
        have, began, told = before, time.monotonic(), 0
        while have < SIZE and (piece := reply.read(min(PIECE, SIZE - have))):
            file.write(piece)
            have += len(piece)
            now = time.monotonic()
            if now - told > 1:
                told = now
                left = (SIZE - have) * (now - began) / (have - before) / 60
                tell(f"Getting the model: {have * 100 // SIZE}%, {f'{left:.0f} minutes' if left > 1.5 else 'a minute'} left")
    if have == before:
        raise OSError("nothing arrived")


def _arrived():
    return PART.stat().st_size if PART.exists() else 0


def _room():
    place = PART.parent
    while not place.exists():
        place = place.parent
    return shutil.disk_usage(place).free


def _gigabytes(size):
    return round(size / 1e9, 1)
