"""Where things are. Started from its own folder, Wisp keeps everything in there. In the app that testers get, the code is sealed and
cannot change, so chats, settings and the model go to the user's Library instead."""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEALED = ROOT.name == "Resources"  # inside an app made by make_installer.py
KEPT = Path.home().resolve() / "Library" / "Application Support" / "Wisp" if SEALED else ROOT
VOICES = ROOT / "models" / "voice"
MODEL = KEPT / "models" / "Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf"


def program(name):
    """The engines come with the sealed app. Otherwise Homebrew has them."""
    return str(ROOT.parent / "MacOS" / name) if SEALED else shutil.which(name) or f"/opt/homebrew/bin/{name}"
