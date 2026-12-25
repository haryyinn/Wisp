"""Hears and speaks, in a process of its own: microphone, Silero, Whisper, Kokoro and loudspeaker.

voice.py starts this in a sandbox that has no network and cannot write files, so a recording can neither be sent nor saved.
It reads one order per line and answers with one event per line, both as JSON. It knows nothing about chats, tools or approvals."""

import array
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

import sounddevice

MODELS = Path(__file__).resolve().parent.parent / "models" / "voice"
WHISPER = shutil.which("whisper-cli") or "/opt/homebrew/bin/whisper-cli"
RATE = 16000  # samples a second, as Whisper and Silero expect
BLOCK = 512  # samples Silero looks at together, 0.03 s
AROUND = int(0.4 * RATE)  # kept before the first and after the last word
LONGEST = 60 * RATE  # one question may last a minute
IDLE_SECONDS = 60  # then this process ends and its memory is free again

_telling = threading.Lock()


def tell(event, **details):
    with _telling:
        print(json.dumps({"event": event, **details}), flush=True)


class Ear:
    """The microphone is open only between listen() and finish() or cancel(). The sound stays in memory, only until it is written down."""

    def __init__(self):
        self._mic = None
        self._turn = 0  # which question this is, so that a cancelled one is never answered

    def busy(self):
        return self._mic is not None

    def listen(self):
        self.cancel()
        sound = array.array("h")
        self._mic = sounddevice.RawInputStream(
            samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK, callback=lambda block, *_: sound.frombytes(bytes(block))
        )
        self._mic.start()
        tell("listening")
        threading.Thread(target=self._hear, args=(self._turn, sound), daemon=True).start()

    def finish(self):
        """Close the microphone. What was said is then written down."""
        mic, self._mic = self._mic, None
        if mic:
            mic.close()
            tell("hearing")

    def cancel(self):
        """Close the microphone and forget everything."""
        self._turn += 1
        mic, self._mic = self._mic, None
        if mic:
            mic.close()
            tell("cancelled")

    def _hear(self, turn, sound):
        """Follow one question from the first word to the written text."""
        ear, at, words = silero(), 0, None
        while turn == self._turn:
            block = sound[at : at + BLOCK]
            if len(block) < BLOCK:
                if not self._mic:
                    break
                time.sleep(0.02)
                continue
            ear.accept_waveform([sample / 32768 for sample in block])
            at += BLOCK
            if ear.is_speech_detected():
                words = (words or (at,))[0], at
            if self._mic and at % (3 * BLOCK) == 0:
                tell("level", value=round(min(max(map(abs, block)) / 12000, 1), 2))
            if at > LONGEST:
                self.finish()
        text = ""
        if turn == self._turn and words:  # Whisper makes words up when there are none, so it only gets speech
            text = write_down(sound[max(words[0] - AROUND, 0) : words[1] + AROUND])
        if turn == self._turn:
            tell("heard", text=text)


def silero():
    import sherpa_onnx  # here because it takes a moment, and the microphone should open at once

    settings = sherpa_onnx.VadModelConfig()
    settings.sample_rate = RATE
    settings.silero_vad.model = str(MODELS / "silero_vad.onnx")
    settings.silero_vad.min_silence_duration = 0.1
    settings.silero_vad.min_speech_duration = 0.1
    return sherpa_onnx.VoiceActivityDetector(settings, buffer_size_in_seconds=LONGEST // RATE + 5)


def write_down(sound):
    """Whisper reads the sound from memory and is gone again after about a third of a second."""
    file = io.BytesIO()
    with wave.open(file, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        audio.writeframes(sound.tobytes())
    command = [WHISPER, "-m", MODELS / "ggml-small.en-q5_1.bin", "-np", "-nt", "-sns", "-otxt", "-of", "-", "-f", "-"]
    written = subprocess.run(command, input=file.getvalue(), capture_output=True, timeout=60, check=True).stdout.decode()
    return " ".join(re.sub(r"\[.*?\]|\(.*?\)", " ", written).split())  # it writes [noise] and (coughs) for other sounds


def main():
    ear = Ear()
    orders = {"listen": ear.listen, "finish": ear.finish, "cancel": ear.cancel}
    used = [time.monotonic()]

    def rest():
        while ear.busy() or time.monotonic() - used[0] < IDLE_SECONDS:
            time.sleep(1)
            if ear.busy():
                used[0] = time.monotonic()
        os._exit(0)

    threading.Thread(target=rest, daemon=True).start()
    for line in sys.stdin:  # ends when Wisp closes
        order = json.loads(line)
        used[0] = time.monotonic()
        try:
            orders[order.pop("do")](**order)
        except Exception as problem:
            tell("problem", text=f"The microphone could not start: {problem}")
    os._exit(0)


if __name__ == "__main__":
    main()
