# Licences

**Wisp's own code** is free software: you may use, study, change and pass it on under the [GNU General Public License](../LICENSE), version 3 or any later version. It comes without any warranty. Copyright (C) 2026 haryyinn.

Why this one: Wisp's voice uses sherpa-onnx, and that has eSpeak NG built in, which is under the GPL 3. A program that uses a GPL library in the same process has to be under the GPL, or a licence that fits it, when it is given to others.

**The creatures, the logo and the design boards are not part of that.** These are the drawings in `app/ui/companion/characters/` and `app/ui/companion/berry.svg`, `app/ui/logo.webp`, the pictures in `docs/`, and the names Wisp, Tumbri, Pyrel and Aqualin for them. Copyright (C) 2026 haryyinn, all rights reserved. You may pass them on unchanged as a part of Wisp. If you make your own app from the code, give it your own drawings and name.

## Made by others

In the installer all these texts are in the app, under `Contents/Resources/licences`.

| Part | What Wisp needs it for | Licence |
|---|---|---|
| [eSpeak NG](espeak-ng.txt) | Turns words into sounds | GPL 3 or later |
| sherpa-onnx, and [the parts inside it](sherpa-onnx-parts.txt) | Hears and speaks | Apache 2.0, MIT, BSD, MPL 2.0 |
| [ONNX Runtime](onnxruntime.txt) | Runs the voice | MIT, and those of its parts |
| [PortAudio](portaudio.txt), sounddevice | Microphone and loudspeaker | MIT |
| [Kokoro, Silero VAD, Whisper](voice-files.txt) | The voice files | Apache 2.0, MIT, MIT |
| llama.cpp, ggml, [and parts](llama-parts.txt) | Runs the language model | MIT |
| whisper.cpp | Writes down what is said | MIT |
| pywebview, bottle, [proxy_tools](proxy_tools.txt) | The window | BSD, MIT, MIT |
| PyObjC, cffi | Speaks to macOS | MIT |
| Python, typing_extensions | What Wisp is written in | PSF |
| [Temml](../app/ui/lib/temml-LICENSE) | Shows maths | MIT |
| OpenSSL, LLVM OpenMP, mpdecimal, XZ | Needed by the parts above | Apache 2.0, Apache 2.0 with LLVM exceptions, BSD, 0BSD |
| SQLite | Saves chats | Public domain |

**The language model is not in Wisp or in the installer.** Each Mac gets it straight from NVIDIA, under [OpenMDW 1.1](https://openmdw.ai/license/1-1/).

Nobody here is a lawyer. If something is missing or wrong, please say so on the [Issues page](https://github.com/haryyinn/Wisp/issues).
