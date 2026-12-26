"""Makes Wisp.app and puts it in Applications.

The app is small: it runs the code, the model and the data that stay in this folder. Python runs inside Wisp's own program, so
macOS shows one app called Wisp, and asks for the microphone, calendar and reminders in its name.
After a change to the code, open Wisp again. Make the app again only if you move this folder: macOS then asks for permissions anew."""

import plistlib
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = Path("/Applications/Wisp.app")
IDENTIFIER = "local.wisp"

PROGRAM = r"""
#include <CoreFoundation/CoreFoundation.h>
#include <Python.h>
#include <unistd.h>
static int run(void) {
    char *script[] = {FOLDER "/app/main.py"};
    PyConfig wisp;
    PyConfig_InitPythonConfig(&wisp);
    wisp.parse_argv = 0;
    if (chdir(FOLDER)
        || PyStatus_Exception(PyConfig_SetBytesString(&wisp, &wisp.program_name, PYTHON))
        || PyStatus_Exception(PyConfig_SetBytesString(&wisp, &wisp.run_filename, script[0]))
        || PyStatus_Exception(PyConfig_SetBytesArgv(&wisp, 1, script))
        || PyStatus_Exception(Py_InitializeFromConfig(&wisp))) return 1;
    return Py_RunMain();
}
int main(void) {
    int problem = run();
    if (problem) CFUserNotificationDisplayAlert(0, kCFUserNotificationStopAlertLevel, NULL, NULL, NULL, CFSTR("Wisp could not start"),
        CFSTR("Its files should be in " FOLDER ". If you moved that folder, make the app again: README.md says how."), NULL, NULL, NULL, NULL);
    return problem;
}
"""

INFO = {
    "CFBundleName": "Wisp",
    "CFBundleDisplayName": "Wisp",
    "CFBundleIdentifier": IDENTIFIER,
    "CFBundleExecutable": "Wisp",
    "CFBundleIconFile": "Wisp",
    "CFBundlePackageType": "APPL",
    "CFBundleShortVersionString": "1.0",
    "NSHighResolutionCapable": True,
    "NSMicrophoneUsageDescription": "Wisp listens for your questions and for “Hey Wisp”. What you say stays on this Mac.",
    "NSCalendarsFullAccessUsageDescription": "Wisp shows your day and adds events you approve to its own calendar.",
    "NSRemindersFullAccessUsageDescription": "Wisp shows your tasks and adds ones you approve to its own list.",
    "NSAppleEventsUsageDescription": "Wisp reads your mail in the Mail app when you ask about it. It stays on this Mac, and Wisp cannot send or delete mail.",
}


def main():
    python = HERE / ".venv" / "bin" / "python"
    library = Path(sysconfig.get_config_var("PYTHONFRAMEWORKPREFIX") or "", sysconfig.get_config_var("LDLIBRARY"))
    if Path(sys.prefix) != HERE / ".venv" or not library.is_file():
        raise SystemExit("This needs Python from Homebrew. Run: brew install python@3.12 && uv venv --clear --python /opt/homebrew/bin/python3.12 && uv sync && uv run python make_app.py")
    if APP.exists():
        if plistlib.loads((APP / "Contents" / "Info.plist").read_bytes()).get("CFBundleIdentifier") != IDENTIFIER:
            raise SystemExit(f"{APP} is another app, so nothing was changed.")
        shutil.rmtree(APP)
    (APP / "Contents" / "MacOS").mkdir(parents=True)
    (APP / "Contents" / "Resources").mkdir()
    (APP / "Contents" / "Info.plist").write_bytes(plistlib.dumps(INFO))
    _icon(APP / "Contents" / "Resources" / "Wisp.icns")
    quoted = lambda path: '"' + str(path).replace("\\", "\\\\").replace('"', '\\"') + '"'
    compiler = ["clang", "-x", "c", "-", "-x", "none", library, "-framework", "CoreFoundation", "-O", f"-I{sysconfig.get_config_var('INCLUDEPY')}"]
    compiler += [f"-DPYTHON={quoted(python)}", f"-DFOLDER={quoted(HERE)}", "-o", APP / "Contents" / "MacOS" / "Wisp"]
    subprocess.run(compiler, input=PROGRAM, text=True, check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", APP], check=True, capture_output=True)
    register = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
    subprocess.run([register, "-f", APP], check=False)  # macOS may have looked at the half-made app, and would show it as broken
    print(f"Made {APP}")


def _icon(target):
    """The logo, cut out of its black background and set in the space macOS keeps around an icon."""
    import AppKit

    logo = AppKit.NSImage.alloc().initWithContentsOfFile_(str(HERE / "app" / "ui" / "logo.webp"))
    picture = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, 1024, 1024, 8, 4, True, False, AppKit.NSDeviceRGBColorSpace, 0, 0
    )
    AppKit.NSGraphicsContext.setCurrentContext_(AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(picture))
    AppKit.NSGraphicsContext.currentContext().setImageInterpolation_(AppKit.NSImageInterpolationHigh)
    AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((100, 100), (824, 824)), 235, 235).addClip()
    logo.drawInRect_(((4.5, -11), (1023, 1023)))  # its rounded square now fills the cut-out exactly
    AppKit.NSGraphicsContext.currentContext().flushGraphics()
    with tempfile.TemporaryDirectory(suffix=".iconset") as sizes:
        large = Path(sizes, "icon_512x512@2x.png")
        picture.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(str(large), True)
        for size in (16, 32, 128, 256, 512):
            for name, pixels in ((f"icon_{size}x{size}.png", size), (f"icon_{size}x{size}@2x.png", 2 * size)):
                if pixels < 1024:
                    subprocess.run(["sips", "-z", str(pixels), str(pixels), large, "--out", Path(sizes, name)], check=True, capture_output=True)
        subprocess.run(["iconutil", "-c", "icns", sizes, "-o", target], check=True)


if __name__ == "__main__":
    main()
