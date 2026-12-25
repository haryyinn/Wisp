"""Decides what Wisp may look at. The model can ask, but only this file says yes."""

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.json"
HOME = Path.home().resolve()

# Cloud drives live inside ~/Library, which is otherwise off limits.
CLOUD_DRIVES = [HOME / "Library" / "CloudStorage", HOME / "Library" / "Mobile Documents"]
SECRETS = ["password", "passwd", "credential", "private.?key", "recovery.?code", "recovery.?key", "seed.?phrase"]
SECRET_NAME = re.compile("|".join(SECRETS), re.I)
SECRET_TYPES = {".pem", ".key", ".p12", ".pfx", ".kdbx", ".keychain", ".keychain-db", ".ovpn"}

# Documents and media only: nothing that can run, install, or carry macros.
OPENABLE_TYPES = set(
    ".pdf .txt .md .rtf .csv .tsv .doc .docx .pages .odt .xls .xlsx .numbers .ods .ppt .pptx .key .odp "
    ".png .jpg .jpeg .heic .gif .webp .tiff .bmp .mp3 .m4a .wav .aiff .mp4 .mov .m4v .epub".split()
) - SECRET_TYPES


class NotAllowed(Exception):
    """The reason is shown to the user and the model."""


def folders():
    if not CONFIG.exists():
        return []
    return [Path(folder) for folder in json.loads(CONFIG.read_text())["folders"]]


def add_folder(folder):
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise NotAllowed("That is not a folder.")
    if not (_inside(folder, HOME) or _inside(folder, Path("/Volumes"))):
        raise NotAllowed("Choose your home folder or something inside it.")
    _refuse_private(folder)
    _save([*(known for known in folders() if known != folder), folder])


def remove_folder(folder):
    _save([known for known in folders() if str(known) != folder])


def check(path):
    """Return the real location of a path, or raise NotAllowed."""
    path = Path(path).expanduser()
    if not path.is_absolute():  # the model often says just "Downloads"
        path = next((folder / path for folder in folders() if (folder / path).exists()), path)
    real = path.resolve()  # follows shortcuts and removes ".."
    if not any(_inside(real, folder) for folder in folders()):
        raise NotAllowed(f"{real.name} is outside the folders you have allowed.")
    _refuse_private(real)
    return real


def check_openable(path):
    real = check(path)
    if real.suffix.lower() not in OPENABLE_TYPES:
        raise NotAllowed(f"For safety, {real.suffix or 'this kind of'} files are not opened.")
    return real


def _refuse_private(path):
    in_library = _inside(path, HOME / "Library") and not any(_inside(path, drive) for drive in CLOUD_DRIVES)
    if in_library or _inside(path, ROOT) or any(part.startswith(".") for part in path.parts):
        raise NotAllowed(f"{path.name} is private or belongs to the system, so it is off limits.")
    if any(SECRET_NAME.search(part) for part in path.parts) or path.suffix.lower() in SECRET_TYPES:
        raise NotAllowed(f"{path.name} looks like it holds passwords or keys, so it is off limits.")


def _inside(path, folder):
    """macOS treats A.txt and a.txt as the same file, so the comparison must too."""
    parts, start = _plain(path), _plain(folder)
    return parts[: len(start)] == start


def _plain(path):
    return [unicodedata.normalize("NFC", part).casefold() for part in path.parts]


def _save(chosen):
    CONFIG.write_text(json.dumps({"folders": [str(folder) for folder in chosen]}, indent=2) + "\n")


# ---------- Sandbox for commands ----------

SANDBOX = Path("/usr/bin/sandbox-exec")

# These could reach other apps, system settings, saved passwords or the screen, so they never start.
BLOCKED_PROGRAMS = [
    *(f"/usr/bin/{name}" for name in """sudo su login open osascript launchctl crontab at batch shortcuts automator
    security defaults screencapture pbcopy pbpaste mdfind ssh kill killall pkill tccutil sandbox-exec""".split()),
    "/bin/launchctl", "/bin/kill", "/usr/sbin/screencapture",
]  # fmt: skip

# The last matching rule wins. macOS enforces these on the command and everything it starts.
RULES = """(version 1)
(allow default)
(deny network*)
(deny mach-lookup)
(allow mach-lookup (global-name "com.apple.system.opendirectoryd.libinfo"))
(deny appleevent-send)
(deny lsopen)
(deny job-creation)
(deny signal)
(allow signal (target same-sandbox))
(deny file-write* file-link)
(deny file-read-data (subpath "/Users") (subpath "/Volumes") (subpath (param "HOME")))
(allow file-write* (subpath (param "SCRATCH")) (literal "/dev/null"))
{folders}
(deny file-read-data file-write* (subpath (param "ROOT")))
(deny process-exec (subpath (param "SCRATCH")) {programs})
"""


def sandboxed(command, scratch):
    """Wrap a shell command so macOS itself enforces the limits."""
    if not SANDBOX.exists():
        raise NotAllowed("This version of macOS has no sandbox tool, so commands are switched off.")
    if re.search(r"(^|[\s;&|(`])(sudo|su|doas)\s", command + " "):
        raise NotAllowed("Commands that ask for administrator rights are not allowed.")

    values = {"HOME": HOME, "SCRATCH": Path(scratch).resolve(), "ROOT": ROOT}
    rules = []
    allowed = folders()
    if HOME in allowed:  # the rules below shut ~/Library, so cloud drives need their own
        allowed = [HOME, *(drive for drive in CLOUD_DRIVES if drive.is_dir()), *(folder for folder in allowed if folder != HOME)]
    for number, folder in enumerate(allowed):
        name = f"FOLDER{number}"
        values[name] = folder
        rules.append(f'(allow file-read-data file-write* (subpath (param "{name}")))')
        # New files only: nothing already there can be deleted, renamed or changed.
        rules.append(f'(deny file-write-unlink file-write-data process-exec (subpath (param "{name}")))')
        rules.append(f'(deny file-read-data file-write* (regex #"{_private_pattern(folder)}"))')
        if folder == HOME:
            rules.append('(deny file-read-data file-write* (subpath (string-append (param "HOME") "/Library")))')
    programs = " ".join(f'(literal "{program}")' for program in BLOCKED_PROGRAMS)
    settings = [part for name, value in values.items() for part in ("-D", f"{name}={value}")]
    return [str(SANDBOX), *settings, "-p", RULES.format(folders="\n".join(rules), programs=programs), "/bin/sh", "-c", command]


def _private_pattern(folder):
    """The same hidden and secret names as _refuse_private, written for the sandbox."""
    names = "|".join(SECRETS + [rf"\.{kind[1:]}$" for kind in sorted(SECRET_TYPES)])
    names = re.sub("[a-z]", lambda letter: f"[{letter[0]}{letter[0].upper()}]", names)
    start = re.escape(str(folder)).replace('"', ".")
    return rf"^{start}/((.*/)?\.[^/]|.*({names}))"
