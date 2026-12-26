"""Opens the Wisp window and connects it to the model and saved chats."""

import json
import re
import secrets
import subprocess
import threading
import time
from concurrent.futures import Future
from pathlib import Path

import AppKit
import webview
from PyObjCTools import AppHelper

import actions
import agent
import safety
import store
import tools
from board import Board
from companion import Companion
from model import THINKING_TOKENS, Model, ModelError
from voice import OWN, VOICES, Reader, Voice

PAGE = Path(__file__).resolve().parent / "ui" / "index.html"
THEMES = {"system": None, "light": AppKit.NSAppearanceNameAqua, "dark": AppKit.NSAppearanceNameDarkAqua}
FILLER = r"(?:ok|okay|no|nope|great|cool|wisp|well|so much|a lot|for now)"
BYE = r"(?:stop|stop listening|bye|goodbye|good night|that's (?:all|it)|that is all|nothing|never ?mind|no|nope|thanks|thank you)"
GOODBYE = re.compile(rf"\W*(?:{FILLER}\W+)*{BYE}(?:\W+(?:{FILLER}|{BYE}))*\W*", re.I)
SAME_TALK = 600  # seconds in which "Hey Wisp" carries on with the last conversation
LONGEST = {"call_me": 40, "my_name": 40, "tone": 20, "extra": tools.MOST_FACTS}  # letters; the model reads these before every chat


class Api:
    """The page can call every method here that does not start with an underscore."""

    def __init__(self):
        self._window = self._small = None
        self._answering = threading.Lock()
        self._card_id, self._decision = None, Future()
        self._status, self._doing = "asleep", None
        self._companion, self._board = None, Board()
        self._model = Model(self._set_status)
        self._voice, self._small_asked = Voice(self._voice_news), False
        self._continuing = False  # whether the microphone opened by itself after a spoken answer
        self._talking, self._talk_chat, self._talked = False, None, 0  # a conversation that began with "Hey Wisp"

    def status(self):
        return self._status

    def wake(self, chat_id=None):
        """The user is about to ask something, so get the model ready."""
        if not self._answering.locked():
            self._model.cancelled.clear()
            saved = store.messages(chat_id) if chat_id else []
            threading.Thread(target=agent.wake, args=(self._model, saved), daemon=True).start()

    def list_chats(self, search=""):
        return store.list_chats(search)

    def messages(self, chat_id):
        return store.messages(chat_id)

    def delete_chat(self, chat_id):
        store.delete_chat(chat_id)

    def stop(self):
        """End whatever is happening. A card still waiting counts as a no."""
        self._model.cancel()
        self._voice.hush()
        self._decide(False)
        actions.stop()

    def decide(self, card_id, agreed):
        """The user pressed a button on the approval card. Only the card on screen counts, and only once."""
        if card_id == self._card_id:
            self._decide(agreed is True)

    def _decide(self, agreed):
        if not self._decision.done():
            self._decision.set_result(agreed)

    def _approve(self, chat_id, card, reader=None):
        """Show the card and wait for a click. The model has no way to answer this, and neither has the voice."""
        self._card_id, self._decision = secrets.token_hex(8), Future()
        if self._model.cancelled.is_set():
            return False
        self._now("waiting")
        self._voice.cancel()  # from here until the click nothing is heard
        self._send_to_page("card", chat_id=chat_id, piece={**card, "id": self._card_id})
        if self._talking and not self._small_asked:  # there is no creature to show it next to
            self._show_chat(chat_id)
        if reader:
            reader.add("\nI need your click on the screen for this.\n")
        agreed = self._decision.result()
        self._send_to_page("decided", chat_id=chat_id, piece="")
        self._now("working" if agreed else "thinking")
        self._stand_by()
        return agreed

    def listen(self, small=False):
        """The user pressed the microphone. Talking interrupts an answer, but never touches an approval card."""
        if store.settings()["voice"] != "on" or self._doing == "waiting":
            return
        self.end_talk()
        self._voice.hush()
        if self._answering.locked():
            self.stop()
        self._small_asked, self._continuing = small is True, False
        self._voice.listen(self._names())

    def _names(self):
        """What the user told it about themself, which helps it spell names it hears."""
        chosen = store.settings()
        known = (agent.name(), chosen["call_me"], chosen["extra"].rstrip(". "))
        return "".join(f"{words}. " for words in known if words)[:500].strip()  # stray dots would make Whisper write only dots

    def hold_listening(self):
        self._voice.hold()

    def finish_listening(self):
        self._voice.finish()

    def stop_listening(self):
        self._voice.cancel()
        self._stand_by()

    def _voice_news(self, event, details):
        """What was said goes to the page that asked, which sends it like a typed message. A card can only be clicked."""
        if event == "called":  # someone said "Hey Wisp"
            if self._doing == "waiting":
                return self._voice.cancel()
            if self._answering.locked():
                self.stop()
            self._start_talk()
            event = "listening"
        if event == "heard" and self._talking and self._doing != "waiting":  # not even a spoken no answers a card
            if details["text"] and not GOODBYE.fullmatch(details["text"]):
                return self._answer_aloud(details["text"])
            self.end_talk()
            event = "cancelled"
        if event == "said" and not self._answering.locked():
            if store.settings()["hands_free"] == "on":
                self._continuing = True
                self._voice.listen(self._names())  # the user's turn again
            elif self._talking:
                self._leave_talk()
        if event in ("problem", "off") and self._talking:
            self._leave_talk()
        if event == "heard" and not details["text"] and self._continuing:
            event = "cancelled"  # nothing more to say, so the conversation is over
        if self._companion and event != "level":
            self._companion.hear(event if event in ("listening", "speaking") else None)
        if self._doing != "waiting" or event not in ("listening", "level", "heard"):
            self._send_to_page("voice", event=event, small=self._small_asked, **details)
        if event in ("heard", "cancelled", "problem", "said", "hushed", "off"):
            if details.get("well", True):
                self._stand_by()
            else:  # the microphone is gone or stuck, so do not try again and again
                later = threading.Timer(10, self._stand_by)
                later.daemon = True
                later.start()

    def _stand_by(self):
        """Wait for "Hey Wisp", if the user wants that. Never while a card is waiting."""
        chosen = store.settings()
        if self._window and chosen["voice"] == chosen["wake"] == "on" and self._doing != "waiting":
            self._voice.wait(self._names())

    # ---------- Talking after "Hey Wisp": beside the creature, without a chat window ----------

    def _start_talk(self):
        self._small_asked = bool(self._companion and self._companion.open_small())
        self._talking = self._continuing = self._model.talking = True
        if time.monotonic() - self._talked > SAME_TALK:
            self._talk_chat = None
        self._send_to_page("talk", on=True)
        AppHelper.callAfter(lambda: AppKit.NSSound.soundNamed_("Pop").play())  # it heard you
        self.wake(self._talk_chat)

    def _answer_aloud(self, text):
        self._send_to_page("voice", event="answering", small=self._small_asked)
        sent = self._ask(self._talk_chat, text, "talk", aloud=True)
        if "error" in sent:
            self._send_to_page("voice", event="problem", small=self._small_asked, text=sent["error"])
            self._leave_talk()
        else:
            self._talk_chat = sent["chat_id"]
        self._stand_by()  # "Hey Wisp" interrupts it

    def _leave_talk(self):
        """The conversation is over, but what is on screen stays there. It is an ordinary chat from now on."""
        self._talking = self._model.talking = False
        self._talked = time.monotonic()
        self._send_to_page("talk", on=False)

    def end_talk(self):
        """The user said goodbye, said nothing more, or pressed End."""
        if self._talking:
            self._leave_talk()
            if self._answering.locked():
                self.stop()
            self._voice.cancel()
            self._voice.hush()
            if self._companion:
                self._companion.close_small()
            self._stand_by()

    def _show_chat(self, chat_id):
        self._window.run_js(f"showChat({json.dumps(chat_id)})")
        self._window.restore()
        self._window.show()

    def hush(self):
        self._voice.hush()

    def _reader(self):
        """Says an answer while it is being written, or nothing if the user does not want that."""
        chosen = store.settings()
        if chosen["voice"] != "on" or chosen["speak"] != "on":
            return None
        speaker = self._speaker()
        return Reader(lambda sentence: self._voice.say(sentence, speaker))

    def _speaker(self):
        chosen = store.settings()["speaker"]
        return chosen if chosen in VOICES else OWN[store.companion().get("creature", "tumbri")]

    def try_voice(self):
        """Let the user hear the chosen voice."""
        if not self._answering.locked():
            self._voice.hush()
            self._voice.say(f"Hi, I'm {agent.name()}. This is how I sound.", self._speaker())
            self._voice.end()

    def send(self, chat_id, text, mode, aloud=False):
        """The user sent this from a chat."""
        self.end_talk()
        return self._ask(chat_id, text, mode, aloud)

    def _ask(self, chat_id, text, mode, aloud):
        """Save the message and start answering. The answer arrives through receive() in app.js, and is also spoken if the user spoke."""
        self._voice.hush()
        text = text.strip()
        if not text or mode not in THINKING_TOKENS:
            return {"error": "Type a message first."}
        if len(text.encode()) > agent.MAX_BYTES:
            return {"error": "That message is too long for the model. Try splitting it into parts."}
        if not self._answering.acquire(timeout=3 if self._model.cancelled.is_set() else 0):  # an answer that was just stopped is nearly gone
            return {"error": "Still answering. Stop the current answer first."}
        try:
            self._model.cancelled.clear()
            chat_id = chat_id or store.new_chat(" ".join(text.split())[:60])
            store.add_message(chat_id, "user", text)
            self._now("thinking")
            if self._talking:
                self._send_to_page("asked", chat_id=chat_id)
            threading.Thread(target=self._answer, args=(chat_id, mode, aloud is True), daemon=True).start()
        except Exception:
            self._now(None)
            self._answering.release()
            raise
        return {"chat_id": chat_id}

    def _answer(self, chat_id, mode, aloud):
        text, error = "", None
        reader = self._reader() if aloud else None
        if reader:
            self._voice.warm()
        try:
            for kind, piece in agent.answer(self._model, store.messages(chat_id), mode, lambda card: self._approve(chat_id, card, reader), aloud):
                if reader and not self._model.cancelled.is_set():
                    reader.add(piece) if kind == "text" else reader.finish()
                self._now("writing" if kind == "text" else "thinking")
                if kind == "text":
                    text += piece
                elif kind == "step":
                    if text:
                        store.add_message(chat_id, "assistant", text)
                        text = ""
                    store.add_message(chat_id, "step", json.dumps(piece))
                    if piece["decision"] == "not needed":  # looking only, so keep no copy of what it read
                        store.log(piece["title"], "", "not needed", "")
                    else:
                        store.log(piece["title"], piece["arguments"], piece["decision"], piece["result"])
                    for file in piece["files"]:
                        if "drawing" in file:
                            self._board.show(file["drawing"])
                self._send_to_page(kind, chat_id=chat_id, piece=piece)
        except ModelError as problem:
            error = str(problem)
        except Exception as problem:
            error = f"Something went wrong: {problem}"
        finally:
            if text:
                store.add_message(chat_id, "assistant", text)
            self._now(None)
            self._answering.release()
            self.wake(chat_id)  # if it just learned something, it reads that now and not with the next question
        if reader and not self._model.cancelled.is_set():
            reader.add(f"\n{error or ''}\n")
            self._voice.end()
        self._send_to_page("done", chat_id=chat_id, error=error)
        if self._talking and not reader and not self._model.cancelled.is_set():
            self._voice_news("said", {})  # nothing is spoken, so it is the user's turn already

    def activity(self):
        return store.activity()

    def folders(self):
        return [str(folder) for folder in safety.folders()]

    def add_folder(self):
        """Show the Mac's own folder picker. Returns a problem to show, or nothing."""
        for folder in self._window.create_file_dialog(webview.FileDialog.FOLDER) or []:
            try:
                safety.add_folder(folder)
            except safety.NotAllowed as problem:
                return str(problem)

    def remove_folder(self, folder):
        safety.remove_folder(folder)

    def open_file(self, path):
        """Open a file the user clicked. Returns a problem to show, or nothing."""
        try:
            tools.open_file(path)
            store.log(f"Opened {Path(path).name}", path, "clicked", "")
        except (safety.NotAllowed, OSError, subprocess.SubprocessError) as problem:
            return str(problem) if isinstance(problem, safety.NotAllowed) else "That file could not be opened."

    def open_drawing(self, drawing):
        self._board.show(drawing)

    def open_page(self, address):
        """Show a web page the user clicked in their own browser. Returns a problem to show, or nothing."""
        if not address.startswith(("https://", "http://")):
            return "Only web pages can be opened here."
        subprocess.run(["open", address], capture_output=True, timeout=20)
        store.log("Opened a web page", address, "clicked", "")

    def settings(self):
        tones = {tone: label for tone, (label, _) in agent.TONES.items()}
        return {**store.settings(), "name": agent.name(), "creature": store.companion().get("creature"), "tones": tones, "voices": list(VOICES)}

    def change_theme(self, theme):
        if theme in THEMES:
            store.save_setting("theme", theme)
            AppHelper.callAfter(_use_theme)

    def change_asking(self, always):
        """Whether every action needs a click, or only what the user did not ask for."""
        store.save_setting("ask", "on" if always is True else "off")
        self._send_to_page("settings")

    def change_internet(self, on):
        store.save_setting("internet", "on" if on is True else "off")
        self._send_to_page("settings")

    def change_browsing(self, choices):
        """Which browser and mail accounts to open."""
        for name, allowed in {"browser": ("", *actions.BROWSERS), "helper": tuple(actions.HELPERS), "official_mail_in": ("gmail", "outlook"), "personal_mail_in": ("gmail", "outlook")}.items():
            if choices.get(name) in allowed:
                store.save_setting(name, choices[name])
        for name in ("official_mail", "personal_mail"):
            store.save_setting(name, "".join(str(choices.get(name, "")).split())[:100])

    def change_voice(self, name, value):
        if name == "speaker" and (value == "own" or value in VOICES):
            store.save_setting(name, value)
        if name in ("voice", "wake", "speak", "hands_free"):
            store.save_setting(name, "on" if value is True else "off")
        if store.settings()["voice"] != "on":
            self._voice.quit()
        elif name == "wake" and value is not True:
            self._voice.cancel()
        self._stand_by()
        self._send_to_page("settings")

    def change_manner(self, choices):
        """How it talks, and what the two of you call each other."""
        for name, longest in LONGEST.items():
            value = " ".join(str(choices.get(name, "")).split())[:longest]
            if name != "tone" or value in agent.TONES:
                store.save_setting(name, value)
        self._send_to_page("settings")

    def companion(self):
        return self._companion and self._companion.settings()

    def change_companion(self, name, value, save=True):
        self._companion.change(name, value, save)

    def play(self, act):
        self._companion.play(act)

    def open_full(self, chat_id):
        """Carry on in the main window with the chat from the small one."""
        self.close_small()
        self._show_chat(chat_id)

    def close_small(self):
        self.end_talk()
        if self._small_asked:  # do not listen or talk on without a window
            self._voice.cancel()
            self._voice.hush()
            self._stand_by()
        self._companion.close_small()

    def fit_small(self, height):
        if self._companion:
            self._companion.fit_small(height)

    def _set_status(self, status):
        self._status = status
        self._send_to_page("status", status=status)
        self._tell_companion()

    def _now(self, doing):
        """What the current request is doing: thinking, writing, waiting, working, or None when there is no request."""
        self._doing = doing
        self._tell_companion()

    def _tell_companion(self):
        """The creature only ever hears one word."""
        if self._companion:
            busy = self._doing and (self._doing == "waiting" or self._status == "ready")
            self._companion.react(self._doing if busy else self._status)

    def _send_to_page(self, kind, **details):
        for window in (self._window, self._small):
            if window and window.events.loaded.is_set():
                window.run_js(f"receive({json.dumps({'kind': kind, **details})})")

    def _ready(self, window, small):
        small.events.loaded.wait(10)  # the bubble needs its finished page
        self._window, self._small = window, small
        self._companion = Companion(window, small)
        small.run_js("fitBubble()")
        if not self._companion.chosen:
            self._send_to_page("choose")
        self._stand_by()

    def _quit(self):
        small, self._window, self._small = self._small, None, None
        self.stop()
        self._model.quit()
        self._voice.quit()
        self._board._close()
        if small:
            small.destroy()


def _use_theme():
    """Light, dark, or whatever the Mac uses. Every window and page follows this."""
    look = THEMES[store.settings()["theme"]]
    AppKit.NSApplication.sharedApplication().setAppearance_(look and AppKit.NSAppearance.appearanceNamed_(look))


def main():
    store.setup()
    _use_theme()
    api = Api()
    window = webview.create_window(
        "Wisp", PAGE.as_uri(), js_api=api, width=1040, height=720, min_size=(680, 460), text_select=True
    )
    small = webview.create_window("Small chat", PAGE.as_uri() + "#small", js_api=api, hidden=True, text_select=True)
    window.events.loaded += lambda: api._ready(window, small)
    window.events.closing += api._quit
    webview.start()


if __name__ == "__main__":
    main()
