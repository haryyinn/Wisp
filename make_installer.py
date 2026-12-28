"""Makes the disk image for testers: dist/Wisp Beta.dmg. Run it with: uv run python make_installer.py

The app in it needs nothing else: Python, the packages, the engines and the voices are inside, and it is sealed, so a changed file is noticed.
Only the language model is fetched when it first starts (app/fetch.py). Nothing of yours goes in: no chats, no settings, no key.
It is called Wisp Beta and keeps its own things, so it never touches the Wisp you use yourself."""

import plistlib
import re
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

import make_app
import read_records

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "app"))
import places
import record

DIST = HERE / "dist"
NAME = "Wisp Beta"
PAGE = "https://github.com/haryyinn/Wisp"
APP = DIST / "image" / f"{NAME}.app"
INSIDE = APP / "Contents"
PROGRAMS, LIBRARIES, FILES = INSIDE / "MacOS", INSIDE / "Frameworks", INSIDE / "Resources"
PYTHON = FILES / "python" / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}"
OLDEST = "26.0"  # Homebrew made the engines for this macOS, so they do not start on an older one
FOR_TESTERS = ("lock.pem", "maker.json") if "without-google" in sys.argv else ("lock.pem", "maker.json", "google.json")
VOICES = ("ggml-small.en-q5_1.bin", "silero_vad.onnx", "kokoro")
BREW, NOWHERE = b"/opt/homebrew", b"/var/empty/no"  # as long as each other. macOS keeps /var/empty empty, and nobody can write there
NOT_NEEDED = ("test", "idlelib", "lib2to3", "ensurepip", "tkinter", "turtledemo", "pydoc_data", "turtle.py", "site-packages", "__pycache__", "config-*", "EXTERNALLY-MANAGED", "_tkinter*", "_gdbm*", "readline*", "sitecustomize.py", "_test*", "_ctypes_test*", "xx*")

# Starts Python inside the app, cut off from whatever else is on the Mac: no settings from outside, and only these three folders with code.
PROGRAM = r"""
#include <Python.h>
#include <mach-o/dyld.h>
#include <limits.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static const char *CODE[] = {"", "/lib-dynload", "/site-packages"};
int main(int count, char **words) {
    char found[PATH_MAX], self[PATH_MAX], files[PATH_MAX], home[PATH_MAX], script[PATH_MAX];
    uint32_t size = sizeof found;
    if (_NSGetExecutablePath(found, &size) || !realpath(found, self)) return 1;
    strcpy(files, self);
    *strrchr(files, '/') = 0;
    *strrchr(files, '/') = 0;
    if (strlcat(files, "/Resources", sizeof files) >= sizeof files - 32) return 1;
    snprintf(home, sizeof home, "%s/python", files);
    snprintf(script, sizeof script, "%s/app/%s", files, count == 2 && !strcmp(words[1], "speech") ? "speech.py" : "main.py");
    char *arguments[] = {script};
    setenv("SSL_CERT_FILE", "/etc/ssl/cert.pem", 1);  // the list of trusted websites that comes with macOS
    PyConfig wisp;
    PyConfig_InitPythonConfig(&wisp);
    wisp.parse_argv = 0;
    wisp.use_environment = 0;
    wisp.user_site_directory = 0;
    wisp.site_import = 0;  // Homebrew's Python would add its own packages here
    wisp.module_search_paths_set = 1;
    for (int i = 0; i < 3; i++) {
        char folder[PATH_MAX];
        snprintf(folder, sizeof folder, "%s/lib/python%d.%d%s", home, PY_MAJOR_VERSION, PY_MINOR_VERSION, CODE[i]);
        wchar_t *wide = Py_DecodeLocale(folder, NULL);
        if (!wide || PyStatus_Exception(PyWideStringList_Append(&wisp.module_search_paths, wide))) return 1;
        PyMem_RawFree(wide);
    }
    wisp.write_bytecode = 0;  // a new file would break the seal
    if (chdir(files)
        || PyStatus_Exception(PyConfig_SetBytesString(&wisp, &wisp.home, home))
        || PyStatus_Exception(PyConfig_SetBytesString(&wisp, &wisp.program_name, self))
        || PyStatus_Exception(PyConfig_SetBytesString(&wisp, &wisp.executable, self))
        || PyStatus_Exception(PyConfig_SetBytesString(&wisp, &wisp.run_filename, script))
        || PyStatus_Exception(PyConfig_SetBytesArgv(&wisp, 1, arguments))
        || PyStatus_Exception(Py_InitializeFromConfig(&wisp))) return 1;
    return Py_RunMain();
}
"""

# What the sealed app may still do. Without Apple's certificate its own libraries count as foreign, hence the first one.
MAY_LOAD = {"com.apple.security.cs.disable-library-validation": True}
MAY = MAY_LOAD | {"com.apple.security.device.audio-input": True, "com.apple.security.personal-information.calendars": True, "com.apple.security.automation.apple-events": True}

HOW_TO_OPEN = f"""HOW TO OPEN WISP

You need a Mac with an Apple chip (M1 or newer), macOS {OLDEST.split(".")[0]} or newer, and 10 GB of free space.

1. Drag "{NAME}" onto the Applications folder beside it.
2. Open {NAME} from Applications. Your Mac says it cannot check the app. That is because this test version is not registered with Apple. Click Done.
3. Open System Settings, then Privacy & Security, and scroll down to Security. Beside the line about {NAME}, click Open Anyway, and enter your Mac password.
4. Wisp starts. Say who you are, read the terms, and click Agree and start. You do this only once.
5. It asks to download its language model (6.2 GB). You can use your Mac while it does.

Do this only if you got this file from {PAGE}/releases, or straight from the person who asked you to test Wisp.

To remove Wisp, use "Stop and delete" under Testing, then put {NAME} in the Trash, and also the folder Wisp in:
~/Library/Application Support
(In Finder, choose Go, then Go to Folder, and paste that line.)

Wisp is free software under the GNU General Public License, version 3 or later, without any warranty. "Licence.txt" has all of it.
The code: {PAGE}
What others made, with their licences and where the source is: {PAGE}/tree/main/licences
All these texts are also in the app: right-click {NAME}, Show Package Contents, Contents, Resources, licences.
"""


def main():
    missing = [str(path) for path in (record.LOCK, *(places.VOICES / name for name in VOICES), *map(Path, (places.program("llama-server"), places.program("whisper-cli")))) if not path.exists()]
    if missing:
        raise SystemExit("These are needed first (README.md says how to get them):\n" + "\n".join(missing))
    shutil.rmtree(DIST, ignore_errors=True)
    for folder in (PROGRAMS, LIBRARIES):
        folder.mkdir(parents=True)
    copy(HERE / "licences", FILES / "licences")  # those that the parts below do not bring along
    shutil.copyfile(HERE / "LICENSE", FILES / "licences" / "wisp.txt")
    copy_wisp()
    copy_python()
    copy_engines()
    make_program()
    cut_off()
    seal()
    check()
    make_image()


def make_image():
    image = DIST / f"{NAME}.dmg"
    (DIST / "image" / "How to open Wisp.txt").write_text(HOW_TO_OPEN)
    shutil.copyfile(HERE / "LICENSE", DIST / "image" / "Licence.txt")
    (DIST / "image" / "Applications").symlink_to("/Applications")
    run("hdiutil", "create", "-quiet", "-volname", NAME, "-srcfolder", DIST / "image", "-format", "ULMO", image)
    print(f"Made {image} ({image.stat().st_size / 1e6:.0f} MB)")
    for name, without in (("maker.json", "Testers will see “the person who gave you Wisp” instead of your name. Run: uv run python read_records.py setup"), ("google.json", "Testers will type their address and nobody checks it. README.md says how to set up Google sign-in.")):
        if not (FILES / "testing" / name).exists():
            print(f"Note: {without}")


# ---------- What goes in ----------


def copy_wisp():
    """Only files that git knows, so nothing private can slip in."""
    for name in run("git", "ls-files", "app", cwd=HERE).splitlines():
        (FILES / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / name, FILES / name)
    (FILES / "testing").mkdir()
    for name in FOR_TESTERS:
        if (record.TESTING / name).exists():
            shutil.copyfile(record.TESTING / name, FILES / "testing" / name)
    for name in VOICES:
        copy(places.VOICES / name, FILES / "models" / "voice" / name)
    make_app._icon(FILES / "Wisp.icns")


def copy_python():
    copy(Path(sysconfig.get_path("stdlib")), PYTHON, NOT_NEEDED)
    packages = HERE / ".venv" / "lib" / PYTHON.name / "site-packages"
    copy(packages, PYTHON / "site-packages", ("*.dist-info", "__pycache__", "_virtualenv*", "__pyinstaller", "pycparser", "libsherpa-onnx-c*", "*.dll", "*.jar"))
    for licence in packages.glob("*.dist-info/licenses/*"):
        shutil.copyfile(licence, FILES / "licences" / f"{licence.parent.parent.name.split('-')[0]}.txt")
    shutil.copyfile(Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", FILES / "licences" / "python.txt")
    library = Path(sysconfig.get_config_var("PYTHONFRAMEWORKPREFIX"), sysconfig.get_config_var("LDLIBRARY"))
    shutil.copyfile(library, LIBRARIES / "libpython.dylib")
    run("install_name_tool", "-id", "@executable_path/../Frameworks/libpython.dylib", LIBRARIES / "libpython.dylib")
    for module in (PYTHON / "lib-dynload").glob("*.so"):
        bring_libraries(module, module)
    run(sys.executable, "-m", "compileall", "-q", "--invalidation-mode", "unchecked-hash", "-s", FILES, PYTHON, FILES / "app")


def copy_engines():
    for name in ("llama-server", "whisper-cli"):
        source = Path(places.program(name)).resolve()
        shutil.copyfile(source, PROGRAMS / name)
        (PROGRAMS / name).chmod(0o755)
        bring_libraries(source, PROGRAMS / name)
        shutil.copyfile(source.parent.parent / "LICENSE", FILES / "licences" / f"{name}.txt")
    parts = Path("/opt/homebrew/opt/ggml").resolve()  # the engines look for these beside themselves
    for source in (parts / "libexec").glob("*.so"):
        shutil.copyfile(source, PROGRAMS / source.name)
        bring_libraries(source, PROGRAMS / source.name)


def bring_libraries(source, copied):
    """Copies every library a program needs, and what those need, and points it to the copies."""
    copied.chmod(0o755)
    for line in run("otool", "-L", source).splitlines()[1:]:
        needed = line.split(" (")[0].strip()
        if needed.startswith(("/usr/lib/", "/System/")) or Path(needed).name == source.name:
            continue
        found = Path(needed.replace("@rpath", str(source.resolve().parent.parent / "lib")).replace("@loader_path", str(source.resolve().parent)))
        target = LIBRARIES / found.name
        if not target.exists():
            if not found.exists():  # it is one of the parts that several engines share
                found = Path("/opt/homebrew/opt/ggml/lib") / found.name
            shutil.copyfile(found.resolve(), target)
            bring_licence(found.resolve().parent.parent)
            bring_libraries(found, target)
            run("install_name_tool", "-id", f"@executable_path/../Frameworks/{target.name}", target)
        run("install_name_tool", "-change", needed, f"@executable_path/../Frameworks/{target.name}", copied)
    for place in re.findall(r"cmd LC_RPATH\n.*\n\s+path (.+) \(offset", run("otool", "-l", copied)):
        run("install_name_tool", "-delete_rpath", place, copied)


def bring_licence(package):
    """The licence of a library from Homebrew. Its folder there is named after the version, in one with the name of the library."""
    name = package.parent.name
    texts = [path.read_text() for path in sorted(package.iterdir()) if re.match("LICENSE|COPYING|COPYRIGHT", path.name, re.I) and "GPL" not in path.name]  # XZ: the GPL is only for its tools
    if not texts and name != "sqlite":  # public domain
        raise SystemExit(f"There is no licence for {name}, which would be in the installer. Put its text into the folder licences.")
    if texts:
        (FILES / "licences" / f"{name}.txt").write_text("\n\n".join(texts))


def make_program():
    names = {"CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleIdentifier": f"{make_app.IDENTIFIER}.beta", "CFBundleShortVersionString": record.VERSION, "CFBundleVersion": record.VERSION, "LSMinimumSystemVersion": OLDEST}
    (INSIDE / "Info.plist").write_bytes(plistlib.dumps(make_app.INFO | names))
    subprocess.run(["clang", "-x", "c", "-", "-x", "none", LIBRARIES / "libpython.dylib", "-O", "-Wall", f"-mmacosx-version-min={OLDEST}", f"-I{sysconfig.get_config_var('INCLUDEPY')}", "-o", PROGRAMS / "Wisp"], input=PROGRAM, text=True, check=True)


# ---------- Sealing and checking ----------


def cut_off():
    """Homebrew's programs know its folder by heart, and would load parts from there on a Mac that has it."""
    for folder in (PROGRAMS, LIBRARIES, PYTHON):
        for path in folder.rglob("*"):
            if path.is_file() and BREW in (content := path.read_bytes()):
                path.write_bytes(content.replace(BREW, NOWHERE))


def seal():
    """macOS then refuses changed programs, and keeps other programs from loading their code into Wisp."""
    for name, rights in (("may.plist", MAY), ("load.plist", MAY_LOAD)):
        (DIST / name).write_bytes(plistlib.dumps(rights))
    sign = ("codesign", "--force", "--sign", "-", "--options", "runtime")
    parts = [path for path in APP.rglob("*") if path.is_file() and not path.is_symlink() and path.open("rb").read(4) in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")]
    run(*sign, *(path for path in parts if path.parent != PROGRAMS))
    run(*sign, "--entitlements", DIST / "load.plist", *(path for path in parts if path.parent == PROGRAMS and path.name != "Wisp"))
    run(*sign, "--entitlements", DIST / "may.plist", APP)
    run("codesign", "--verify", "--deep", "--strict", APP)


def check():
    """Nothing of the person who builds this may be in it, and nothing may point outside the app."""
    private = [str(Path.home()).encode(), *(read_records.KEY.read_bytes().splitlines()[1:2] if read_records.KEY.exists() else ())]
    never = {"wisp.db", "unlock.pem", "config.json", "test-record.jsonl"}
    for path in APP.rglob("*"):
        if path.name in never or path.is_symlink():
            raise SystemExit(f"{path} must not be in the app.")
        if path.is_file() and not path.is_relative_to(FILES / "models"):
            content = path.read_bytes()
            if any(words in content for words in private):
                raise SystemExit(f"{path} has something private in it.")
            if BREW in content and not path.is_relative_to(FILES / "app"):
                raise SystemExit(f"{path} still knows Homebrew's folder.")
            if content[:4] == b"\xcf\xfa\xed\xfe" and re.search(r"^\s+(/opt|/usr/local|@rpath/lib(llama|ggml))", run("otool", "-L", path), re.M):
                raise SystemExit(f"{path} needs something that is not in the app.")
    for command in (("llama-server", "--version"), ("whisper-cli", "--help"), ("Wisp", "speech")):  # each of them starts by itself
        run(PROGRAMS / command[0], command[1], env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL)


def copy(source, target, without=()):
    if source.is_dir():
        shutil.copytree(source, target, ignore=shutil.ignore_patterns(*without))
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def run(*command, **more):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, **more)
    if done.returncode:
        raise SystemExit(f"{command[0]} did not work: {done.stderr.strip()[-600:]}")
    return done.stdout


if __name__ == "__main__":
    main()
