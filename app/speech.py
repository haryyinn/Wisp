"""Hears and speaks, in a process of its own: microphone, Silero, Whisper, Kokoro and loudspeaker.

voice.py starts this in a sandbox that has no network and cannot write files, so a recording can neither be sent nor saved.
It reads one order per line and answers with one event per line, both as JSON. It knows nothing about chats, tools or approvals."""

import array
import io
import json
import os
import queue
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
PAUSE = int(1.1 * RATE)  # this much silence after speaking means the question is complete
PATIENCE = 8 * RATE  # with no speech at all for this long, the microphone closes
IDLE_SECONDS = 30  # then this process ends and its 600 MB are free again

_telling = threading.Lock()


def tell(event, **details):
    with _telling:
        print(json.dumps({"event": event, **details}), flush=True)


class Ear:
    """The microphone is open only between listen() and finish() or cancel(). The sound stays in memory, only until it is written down."""

    def __init__(self):
        self._mic = None
        self._turn = 0  # which question this is, so that a cancelled one is never answered
        self._held = False  # while the button is held it waits, otherwise it notices by itself when the question is complete

    def busy(self):
        return self._mic is not None

    def listen(self, names=""):
        self.cancel()
        self._held, self._names = False, names  # names the user mentions often, so that they are spelled right
        sound = array.array("h")
        self._mic = sounddevice.RawInputStream(
            samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK, callback=lambda block, *_: sound.frombytes(bytes(block))
        )
        self._mic.start()
        tell("listening")
        threading.Thread(target=self._hear, args=(self._turn, sound), daemon=True).start()

    def hold(self):
        self._held = True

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
        try:
            self._follow(turn, sound)
        except Exception as problem:
            self.cancel()
            tell("problem", text=f"I could not write that down: {problem}")

    def _follow(self, turn, sound):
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
            silent = at - words[1] > PAUSE if words else at > PATIENCE
            if at > LONGEST or silent and not self._held:
                self.finish()
        text = ""
        if turn == self._turn and words:  # Whisper makes words up when there are none, so it only gets speech
            text = write_down(sound[max(words[0] - AROUND, 0) : words[1] + AROUND], self._names)
        if turn == self._turn:
            tell("heard", text=text)


class Mouth:
    """Speaks one sentence after another. After hush() nothing more is heard."""

    def __init__(self):
        self._sentences = queue.Queue()
        self._sound = bytearray()  # spoken by Kokoro, but not played yet
        self._turn, self._changing = 0, threading.Lock()
        self._loudspeaker = self._kokoro = None
        threading.Thread(target=self._speak, daemon=True).start()

    def busy(self):
        return self._loudspeaker is not None or not self._sentences.empty()

    def say(self, text, speaker):
        self._sentences.put((self._turn, text, speaker))

    def end(self):
        """That was the last sentence. Tells when all of it has been heard."""
        self._sentences.put((self._turn, None, "said"))

    def hush(self):
        with self._changing:
            self._turn += 1
            self._sound.clear()
        if self._loudspeaker:
            tell("hushed")
            self._sentences.put((self._turn, None, None))  # close the loudspeaker

    def _speak(self):
        while True:
            try:
                self._next(*self._sentences.get())
            except Exception as problem:
                self._close()
                tell("problem", text=f"I could not speak: {problem}")

    def _next(self, turn, text, speaker):
        """One sentence, or for no text at all: wait for silence, close the loudspeaker and pass on the word in its place."""
        if turn != self._turn:
            return
        if text is None:
            while self._sound and turn == self._turn:
                time.sleep(0.02)
            if turn == self._turn:
                self._close()
                if speaker:
                    tell(speaker)
            return
        self._kokoro = self._kokoro or load_kokoro()  # only now, so that less memory is used while the model thinks
        spoken = self._kokoro.generate(text, sid=speaker)
        louder = min(0.8 / max(map(abs, spoken.samples), default=1), 4) * 32767  # every voice and sentence equally loud
        sound = array.array("h", [int(sample * louder) for sample in spoken.samples]).tobytes()
        with self._changing:
            if turn == self._turn:
                self._sound += sound
        self._open(spoken.sample_rate)

    def _open(self, rate):
        if not self._loudspeaker and self._sound:
            self._loudspeaker = sounddevice.RawOutputStream(samplerate=rate, channels=1, dtype="int16", latency="low", callback=self._fill)
            self._loudspeaker.start()
            tell("speaking")

    def _fill(self, block, *_):
        """The loudspeaker asks for its next bit of sound, many times a second."""
        with self._changing:
            part = bytes(self._sound[: len(block)])
            del self._sound[: len(block)]
        block[:] = part.ljust(len(block), b"\0")

    def _close(self):
        loudspeaker, self._loudspeaker = self._loudspeaker, None
        if loudspeaker:
            loudspeaker.stop()
            loudspeaker.close()


def load_kokoro():
    import sherpa_onnx

    folder = MODELS / "kokoro"
    files = {"model": "model.int8.onnx", "voices": "voices.bin", "tokens": "tokens.txt", "data_dir": "espeak-ng-data", "lexicon": "lexicon-us-en.txt"}
    kokoro = sherpa_onnx.OfflineTtsKokoroModelConfig(**{name: str(folder / file) for name, file in files.items()})
    return sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=kokoro, num_threads=2)))


def silero():
    import sherpa_onnx  # here because it takes a moment, and the microphone should open at once

    settings = sherpa_onnx.VadModelConfig()
    settings.sample_rate = RATE
    settings.silero_vad.model = str(MODELS / "silero_vad.onnx")
    settings.silero_vad.min_silence_duration = 0.1
    settings.silero_vad.min_speech_duration = 0.1
    return sherpa_onnx.VoiceActivityDetector(settings, buffer_size_in_seconds=LONGEST // RATE + 5)


def write_down(sound, names=""):
    """Whisper reads the sound from memory and is gone again after about a third of a second."""
    file = io.BytesIO()
    with wave.open(file, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        audio.writeframes(sound.tobytes())
    command = [WHISPER, "-m", MODELS / "ggml-small.en-q5_1.bin", "-np", "-nt", "-sns", "-otxt", "-of", "-", "-f", "-", "--prompt", names]
    written = subprocess.run(command, input=file.getvalue(), capture_output=True, timeout=60, check=True).stdout.decode()
    return " ".join(re.sub(r"\[.*?\]|\(.*?\)", " ", written).split())  # it writes [noise] and (coughs) for other sounds


def main():
    ear, mouth = Ear(), Mouth()
    orders = {name: getattr(part, name) for part, names in ((ear, ("listen", "hold", "finish", "cancel")), (mouth, ("say", "end", "hush"))) for name in names}
    used = [time.monotonic()]

    def rest():
        while ear.busy() or mouth.busy() or time.monotonic() - used[0] < IDLE_SECONDS:
            time.sleep(1)
            if ear.busy() or mouth.busy():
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
