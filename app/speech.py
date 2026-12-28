"""Hears and speaks, in a process of its own: microphone, Silero, Whisper, Kokoro and loudspeaker.

voice.py starts this in a sandbox that has no network and cannot write files, so a recording can neither be sent nor saved.
It reads one order per line and answers with one event per line, both as JSON. It knows nothing about chats, tools or approvals."""

import array
import contextlib
import io
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import wave

import sounddevice

from places import VOICES as MODELS
from places import program

WHISPER = program("whisper-cli")
RATE = 16000  # samples a second, as Whisper and Silero expect
BLOCK = 512  # samples Silero looks at together, 0.03 s
AROUND = int(0.4 * RATE)  # kept before the first and after the last word
LONGEST = 60 * RATE  # one question may last a minute
PAUSE = int(0.8 * RATE)  # this much silence after speaking means the question is complete
PATIENCE = 8 * RATE  # with no speech at all for this long, the microphone closes
CALL = re.compile(r"^\W*(?:hey|hay|he|hi|ok|okay)\W*(?:(?:wisps?|whisps?|whisper|wiss?|wish|whisk)\b|wis(?=play\b))\W*", re.I)  # "Hey Wisp", also a little misheard
HINT = "Hey Wisp, are you there?"  # so that Whisper knows how the name is spelled
NOTHING_MORE = re.compile(r"\W*(?:are you there)?\W*", re.I)  # after "Hey Wisp"; Whisper sometimes finishes the hint by itself
GLANCE = int(1.2 * RATE)  # this much is enough to know whether someone starts with "Hey Wisp"
BREAK = int(0.5 * RATE)  # and only what comes after this much silence is a start
IDLE_SECONDS = 30  # then this process ends and its 600 MB are free again

_telling = threading.Lock()


def tell(event, **details):
    with _telling:
        print(json.dumps({"event": event, **details}), flush=True)


def give_up():
    """End this process. That closes the microphone for certain, and voice.py starts a new one when it is needed."""
    os._exit(1)


@contextlib.contextmanager
def in_time(seconds):
    """For steps in which macOS can get stuck."""
    rescue = threading.Timer(seconds, give_up)
    rescue.daemon = True
    rescue.start()
    try:
        yield
    finally:
        rescue.cancel()


def shut(stream, over):
    """Close a microphone or loudspeaker. Its own sound thread has to stop it: if this one did, the two could wait for each other for ever."""
    over.set()
    with in_time(3):
        while stream.active:
            time.sleep(0.005)
        time.sleep(0.05)  # it says so just before it is really done
        stream.close()


class Ear:
    """The microphone is open between listen() and finish() or cancel(), and after wait(), while it waits for "Hey Wisp".
    The sound stays in memory, only until it is written down."""

    def __init__(self, mouth=None):
        self._mic, self._changing = None, threading.Lock()
        self._turn = 0  # which question this is, so that a cancelled one is never answered
        self._held = False  # while the button is held it waits, otherwise it notices by itself when the question is complete
        self._waiting = False  # for "Hey Wisp"
        self._mouth = mouth

    def _talking(self):
        """Whether Wisp is talking itself."""
        return bool(self._mouth and self._mouth.busy())

    def busy(self):
        return self._mic is not None and not self._waiting

    def waiting(self):
        return self._mic is not None and self._waiting

    def listen(self, names=""):
        self._start(names, waiting=False)

    def wait(self, names=""):
        if not self._mic:
            self._start(names, waiting=True)

    def _start(self, names, waiting):
        self.cancel()
        self._held, self._waiting, self._names = False, waiting, names  # names the user mentions often, so that they are spelled right
        sound, over = array.array("h"), threading.Event()

        def keep(block, *_):
            sound.frombytes(bytes(block))
            if over.is_set():
                raise sounddevice.CallbackStop

        with in_time(8):
            device = own_microphone() if waiting else None
            mic = sounddevice.RawInputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK, device=device, callback=keep)
            mic.start()
        self._mic = mic, over
        if not waiting:
            tell("listening")
        threading.Thread(target=self._hear, args=(self._turn, sound), daemon=True).start()

    def hold(self):
        self._held = True

    def finish(self):
        """Close the microphone. What was said is then written down."""
        if not self._waiting:
            self._close("hearing")

    def cancel(self):
        """Close the microphone and forget everything."""
        self._turn += 1
        self._close(None if self._waiting else "cancelled")

    def _close(self, news):
        with self._changing:
            if self._mic and news:
                tell(news)  # first, because the text can follow as soon as the microphone is marked as closed
            mic, self._mic = self._mic, None
        if mic:
            shut(*mic)

    def _hear(self, turn, sound):
        try:
            called = self._waiting
            if called:
                if not self._called(turn, sound):
                    return
                self._waiting = False
                tell("called")
            self._follow(turn, sound, called)
        except Exception as problem:
            if not self._waiting:
                self.cancel()
                tell("problem", text=f"I could not hear that: {problem}")
            give_up()

    def _blocks(self, turn, sound, keep=True):
        """The sound, bit by bit as it arrives, until the microphone is closed."""
        at, last = 0, time.monotonic()
        while turn == self._turn:
            block = sound[at : at + BLOCK]
            if len(block) == BLOCK:
                if keep:
                    at += BLOCK
                else:
                    del sound[:BLOCK]
                last = time.monotonic()
                yield block
            elif not self._mic:
                return
            elif time.monotonic() - last > 5:  # it was unplugged, for example
                raise OSError("no sound comes from the microphone.")
            else:
                time.sleep(0.02)

    def _called(self, turn, sound):
        """Wait for "Hey Wisp". Of everything else only the first second after a pause is looked at, here in memory, and then forgotten."""
        ear, recent, started, quiet = silero(), array.array("h"), 0, BREAK
        for block in self._blocks(turn, sound, keep=False):
            ear.accept_waveform([sample / 32768 for sample in block])
            while not ear.empty():
                ear.pop()  # its own copy
            recent += block
            speech = ear.is_speech_detected() or self._talking()  # it does not answer to its own voice
            if started:
                started += BLOCK
                if started >= GLANCE:
                    if CALL.match(write_down(recent, HINT)):
                        sound[:0] = recent  # the question may follow without a pause
                        return True
                    started = quiet = 0
            elif speech and quiet >= BREAK and not self._talking():
                started = BLOCK
            if not started:
                quiet = 0 if speech else quiet + BLOCK
                del recent[:-AROUND]
        return False

    def _follow(self, turn, sound, called=False):
        """Follow one question from the first word to the written text."""
        ear, at, since, words, text = silero(), 0, 0, None, ""
        greeting = greeted = False  # whether Wisp is about to say hi, and whether it is saying it

        def said(hint=""):
            part = sound[max(words[0] - AROUND, 0) : words[1] + AROUND]
            for names in (f"{hint} {self._names}".strip(), hint):  # now and then the names confuse Whisper, and it writes nothing or only a dot
                if re.search(r"\w", text := write_down(part, names)):
                    return text
            return ""

        def after_call():
            """What was said after "Hey Wisp", or nothing. That it was said is known by now, so it is taken off even if it was misheard."""
            heard = said(HINT)
            rest = CALL.sub("", heard)
            if rest == heard:
                rest = "" if words[1] - words[0] < GLANCE else re.sub(r"^\W*\w+\W+\w+\W*", "", heard)
            return "" if NOTHING_MORE.fullmatch(rest) else rest

        for block in self._blocks(turn, sound):
            at += BLOCK
            if greeting and self._mouth and self._mouth.playing():  # its own voice, not the user's
                greeted = True
                continue
            if greeted:
                ear, words, since, greeting, greeted = silero(), None, at, False, False
            ear.accept_waveform([sample / 32768 for sample in block])
            if ear.is_speech_detected():
                words = (words or (at,))[0], at
                if greeting and self._mouth:  # the user goes on already, so it says nothing
                    self._mouth.hush()
                greeting = False
            if self._mic and at % (3 * BLOCK) == 0:
                tell("level", value=round(min(max(map(abs, block)) / 12000, 1), 2))
            silent = at - words[1] > PAUSE if words else at - since > PATIENCE
            if at - since > LONGEST or silent and not self._held:
                if called and words:
                    called, text = False, after_call()
                    if not text:  # that was only "Hey Wisp": it says hi, and the question comes now
                        words, since, greeting = None, at, True
                        tell("hello")
                        continue
                self.finish()
        if turn == self._turn and words and not text:  # Whisper makes words up when there are none, so it only gets speech
            text = said()
            text = CALL.sub("", text) or text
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

    def playing(self):
        return self._loudspeaker is not None

    def heavy(self):
        """Whether it holds the memory it needs for speaking."""
        return self._kokoro is not None

    def say(self, text, speaker):
        self._sentences.put((self._turn, text, speaker))

    def warm(self):
        """Load Kokoro while the model is still thinking, so that the first sentence comes sooner."""
        self._sentences.put((self._turn, "", None))

    def greet(self, text, speaker):
        """Say hi while the microphone is open. After it, it is the user's turn."""
        self.say(text, speaker)
        self._sentences.put((self._turn, None, "listening"))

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
        self._kokoro = self._kokoro or load_kokoro()
        if not text:
            return
        spoken = self._kokoro.generate(text, sid=speaker)
        louder = min(0.8 / max(map(abs, spoken.samples), default=1), 4) * 32767  # every voice and sentence equally loud
        sound = array.array("h", [int(sample * louder) for sample in spoken.samples]).tobytes()
        with self._changing:
            if turn == self._turn:
                self._sound += sound
        self._open(spoken.sample_rate)

    def _open(self, rate):
        if not self._loudspeaker and self._sound:
            over = threading.Event()

            def fill(block, *_):  # the loudspeaker asks for its next bit of sound, many times a second
                with self._changing:
                    part = bytes(self._sound[: len(block)])
                    del self._sound[: len(block)]
                block[:] = part.ljust(len(block), b"\0")
                if over.is_set():
                    raise sounddevice.CallbackStop

            with in_time(8):
                loudspeaker = sounddevice.RawOutputStream(samplerate=rate, channels=1, dtype="int16", latency="low", callback=fill)
                loudspeaker.start()
            self._loudspeaker = loudspeaker, over
            tell("speaking")

    def _close(self):
        loudspeaker, self._loudspeaker = self._loudspeaker, None
        if loudspeaker:
            shut(*loudspeaker)


def own_microphone():
    """The Mac's own. Waiting on a headset's microphone would make its music sound like a telephone all day."""
    named = (number for number, device in enumerate(sounddevice.query_devices()) if device["max_input_channels"] and re.search("MacBook|Built-in", device["name"]))
    return next(named, None)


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
    mouth = Mouth()
    ear = Ear(mouth)
    orders = {name: getattr(part, name) for part, names in ((ear, ("listen", "wait", "hold", "finish", "cancel")), (mouth, ("warm", "say", "greet", "end", "hush"))) for name in names}
    used = [time.monotonic()]

    def rest():
        while ear.busy() or mouth.busy() or time.monotonic() - used[0] < IDLE_SECONDS or ear.waiting() and not mouth.heavy():
            time.sleep(1)
            if ear.busy() or mouth.busy():
                used[0] = time.monotonic()
        os._exit(0)

    threading.Thread(target=rest, daemon=True).start()
    for line in sys.stdin:  # ends when Wisp closes
        order = json.loads(line)
        used[0] = time.monotonic()
        do = order.pop("do")
        try:
            orders[do](**order)
        except Exception as problem:
            if do != "wait":
                tell("problem", text=f"The microphone could not start: {problem}")
            give_up()  # a new process also sees a microphone that was just plugged in
    os._exit(0)


if __name__ == "__main__":
    main()
