"""Makes Wisp.app in this folder: double-click it to start Wisp.

It is a tiny starter, not a copy of Wisp. It gives macOS a name to ask permissions for (microphone, calendar,
reminders), which a program started from Terminal does not reliably have. Run it again if you move this folder."""

import plistlib
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE / "Wisp.app"

STARTER = r"""
#include <spawn.h>
#include <sys/wait.h>
#include <unistd.h>
extern char **environ;
int main(void) {
    char *command[] = {PYTHON, "app/main.py", 0};
    pid_t wisp;
    int ended;
    if (chdir(FOLDER) || posix_spawn(&wisp, PYTHON, 0, 0, command, environ)) return 1;
    waitpid(wisp, &ended, 0);
    return 0;
}
"""

INFO = {
    "CFBundleName": "Wisp",
    "CFBundleIdentifier": "local.wisp",
    "CFBundleExecutable": "Wisp",
    "CFBundleIconFile": "Wisp",
    "CFBundlePackageType": "APPL",
    "CFBundleShortVersionString": "1.0",
    "LSUIElement": True,  # the window it starts has its own place in the Dock
    "NSMicrophoneUsageDescription": "Wisp listens only while it shows Listening. What you say stays on this Mac.",
    "NSCalendarsFullAccessUsageDescription": "Wisp shows your day and adds events you approve to its own calendar.",
    "NSRemindersFullAccessUsageDescription": "Wisp shows your tasks and adds ones you approve to its own list.",
}


def main():
    python = HERE / ".venv" / "bin" / "python"
    if not python.exists():
        raise SystemExit("Run this with: uv run python make_app.py")
    if APP.exists():
        shutil.rmtree(APP)
    (APP / "Contents" / "MacOS").mkdir(parents=True)
    (APP / "Contents" / "Resources").mkdir()
    (APP / "Contents" / "Info.plist").write_bytes(plistlib.dumps(INFO))
    _icon(APP / "Contents" / "Resources" / "Wisp.icns")
    quoted = lambda path: '"' + str(path).replace("\\", "\\\\").replace('"', '\\"') + '"'
    compiler = ["clang", "-x", "c", "-", "-O", f"-DPYTHON={quoted(python)}", f"-DFOLDER={quoted(HERE)}", "-o", APP / "Contents" / "MacOS" / "Wisp"]
    subprocess.run(compiler, input=STARTER, text=True, check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", APP], check=True, capture_output=True)
    print(f"Made {APP}")


def _icon(target):
    """Tumbri, drawn from the same file as on the desktop."""
    import AppKit

    drawing = AppKit.NSImage.alloc().initWithContentsOfFile_(str(HERE / "app" / "ui" / "companion" / "characters" / "tumbri" / "1-tumbri.svg"))
    picture = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, 512, 512, 8, 4, True, False, AppKit.NSDeviceRGBColorSpace, 0, 0
    )
    AppKit.NSGraphicsContext.setCurrentContext_(AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(picture))
    drawing.drawInRect_(((16, 0), (480, 510)))
    AppKit.NSGraphicsContext.currentContext().flushGraphics()
    image = target.with_suffix(".png")
    picture.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(str(image), True)
    subprocess.run(["sips", "-s", "format", "icns", image, "--out", target], check=True, capture_output=True)
    image.unlink()


if __name__ == "__main__":
    main()
