"""Opens the Wisp window and connects it to the model and saved chats."""

import json
import re
import secrets
import subprocess
import threading
import time
import traceback
from concurrent.futures import Future
from datetime import datetime
from pathlib import Path

import AppKit
import objc
import Quartz
import webview
from PyObjCTools import AppHelper

import actions
import agent
import apps
import fetch
import mail
import plans
import record
import routines
import safety
import shortcuts
import signin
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
LOOK_EVERY = 15  # seconds between two looks at whether a routine or the briefing is due
OFFER_AFTER = 24  # hours an app went unused before the briefing offers to close it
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
        mail.judge = self._model.judge
        self._voice, self._small_asked = Voice(self._voice_news), False
        self._continuing = False  # whether the microphone opened by itself after a spoken answer
        self._talking, self._talk_chat, self._talked = False, None, 0  # a conversation that began with "Hey Wisp"
        self._hearing, self._leave = False, None  # whether the microphone follows the user, and what ends Wisp after its last words
        self._offer, self._offered = None, []  # the briefing's list of unused apps that is on screen
        self._fetching = threading.Lock()  # held while the model is on its way
        self._person, self._signing_in = None, threading.Event()  # who Google says this tester is; the event ends the wait for them

    def status(self):
        return self._status

    def wake(self, chat_id=None):
        """The user is about to ask something, so get the model ready."""
        if not self._answering.locked() and not record.locked():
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
        if store.settings()["voice"] != "on" or self._doing == "waiting" or record.locked():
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
        if self._leave:
            return self._leave() if event in ("said", "problem", "off") else None
        if event != "level":
            self._hearing = event == "listening"
        if event == "problem" or (event == "heard" and not details["text"] and not self._talking and not self._continuing):
            record.problem("microphone", details["text"] or "nothing was heard")
        if event == "called":  # someone said "Hey Wisp"
            if self._doing == "waiting":
                return self._voice.cancel()
            if self._answering.locked():
                self.stop()
            self._start_talk()
            event = "listening"
        if event == "hello":  # and nothing else: so it is awake, says hi and listens
            self._say_hi()
            event = "listening"
        if event == "heard" and self._talking and self._doing != "waiting":  # not even a spoken no answers a card
            if details["text"] and not GOODBYE.fullmatch(details["text"]):
                return self._answer_aloud(details["text"])
            if not details["text"] and self._muted():  # nothing more to say, but the answer is there to read
                self._leave_talk()
            else:
                self.end_talk()
            event = "cancelled"
        if event == "hushed" and self._talking and self._muted():  # muted in the middle of the answer
            event = "said"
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
        if self._window and chosen["voice"] == chosen["wake"] == "on" and self._doing != "waiting" and not record.locked():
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
        if not self._muted():
            self._voice.warm()

    def _say_hi(self):
        hello = shortcuts.hello()
        self._send_to_page("hello", text=hello)
        if not self._muted():
            self._voice.greet(hello, self._speaker())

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

    def _muted(self):
        return store.settings()["speak"] != "on"

    def _reader(self):
        """Says an answer while it is being written, or nothing if the user does not want that."""
        if store.settings()["voice"] != "on" or self._muted():
            return None
        speaker = self._speaker()
        return Reader(lambda sentence: self._muted() or self._voice.say(sentence, speaker))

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

    def _ask(self, chat_id, text, mode, aloud, how=None):
        """Save the message and start answering. The answer arrives through receive() in app.js, and is also spoken if the user spoke."""
        if record.locked():
            return {"error": "Please sign in and agree to the terms first."}
        self._voice.hush()
        text = text.strip()
        if not text or mode not in THINKING_TOKENS:
            return {"error": "Type a message first."}
        if len(text.encode()) > agent.MAX_BYTES:
            return {"error": "That message is too long for the model. Try splitting it into parts."}
        wish, how = shortcuts.about_wisp(text), how or ("spoken" if aloud is True else "typed")
        if wish == "sleep":
            record.Task(text, how, mode).end(done="Good night!")
            self._sleep(aloud)
            return {"chat_id": chat_id}
        if wish in ("mute", "unmute"):
            self.change_voice("speak", wish == "unmute")
        if not self._answering.acquire(timeout=3 if self._model.cancelled.is_set() else 0):  # an answer that was just stopped is nearly gone
            return {"error": "Still answering. Stop the current answer first."}
        try:
            self._model.cancelled.clear()
            chat_id = chat_id or store.new_chat(" ".join(text.split())[:60])
            store.add_message(chat_id, "user", text)
            self._now("thinking")
            if self._talking:
                self._send_to_page("asked", chat_id=chat_id)
            threading.Thread(target=self._answer, args=(chat_id, mode, aloud is True, wish == "briefing" and "asked", how), daemon=True).start()
        except Exception:
            self._now(None)
            self._answering.release()
            raise
        return {"chat_id": chat_id}

    def _answer(self, chat_id, mode, aloud, briefing=False, how="by itself"):
        text, error, details, task = "", None, None, None

        def approve(card):
            asked = time.monotonic()
            agreed = self._approve(chat_id, card, reader)
            task.waited += time.monotonic() - asked
            return agreed

        reader = self._reader() if aloud else None
        if reader:
            self._voice.warm()
        try:
            saved = store.messages(chat_id)
            task = record.Task(saved[-1]["content"] if saved else "(the morning briefing)", how, mode, saved[:-1])
            for kind, piece in self._briefing(asked=briefing == "asked") if briefing else agent.answer(self._model, saved, mode, approve, aloud):
                task.saw(kind, piece)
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
            place = traceback.extract_tb(problem.__traceback__)[-1]
            error = "Something went wrong inside Wisp, so this is not done. Please try again. Activity shows what it was."
            details = f"{type(problem).__name__} in {Path(place.filename).name}, line {place.lineno}: {problem}"
            store.log("Something went wrong", "", "failed", details)
        finally:
            if task:
                task.end(details or error, self._model.cancelled.is_set())
            if text:
                store.add_message(chat_id, "assistant", text)
            self._now(None)
            self._answering.release()
            if not briefing:  # that one needs no model, so do not fill the memory for it
                self.wake(chat_id)  # if it just learned something, it reads that now and not with the next question
        if reader and not self._model.cancelled.is_set():
            reader.add(f"\n{error or ''}\n")
            self._voice.end()
        self._send_to_page("done", chat_id=chat_id, error=error, task=task.id if task and task.on and how != "by itself" else None)
        if briefing and self._offered:
            self._offer = secrets.token_hex(8)
            self._send_to_page("offer", chat_id=chat_id, piece={"id": self._offer, "apps": self._offered})
        if self._talking and not reader and not self._model.cancelled.is_set():
            self._voice_news("said", {})  # nothing is spoken, so it is the user's turn already

    def _sleep(self, aloud):
        """“Go to sleep” ends the whole app, exactly like ⌘Q."""
        self.stop()
        end = lambda: AppHelper.callAfter(AppKit.NSApplication.sharedApplication().terminate_, None)
        if aloud is True and (reader := self._reader()):
            reader.add("Good night!\n")
            self._leave = end
            self._voice.end()
            later = threading.Timer(6, end)  # whatever happens to the voice
            later.daemon = True
            later.start()
        else:
            end()

    # ---------- What Wisp does by itself ----------

    def _look_around(self):
        apps.watch()
        while self._window:
            try:
                apps.notice()
                self._do_what_is_due(datetime.now())
            except Exception as problem:  # the next look may go well
                store.log("Could not do a routine", "", "refused", f"{type(problem).__name__}: {problem}")
            time.sleep(LOOK_EVERY)

    def _do_what_is_due(self, now):
        """A routine at its time, and the briefing when the user first uses the Mac that day. Never while something else is going on."""
        if self._answering.locked() or self._talking or self._hearing or not self._companion or not self._companion.chosen:
            return
        if what := routines.due(now):
            self._show_beside(lambda: self._ask(None, what, "talk", aloud=True, how="by itself").get("chat_id"))
        elif routines.briefing_due(now) and _someone_is_here() and self._answering.acquire(blocking=False):
            chat_id = store.new_chat(f"Briefing for {now:%A %-d %B}")
            self._now("thinking")
            threading.Thread(target=self._answer, args=(chat_id, "talk", True, True), daemon=True).start()
            self._show_beside(lambda: chat_id)

    def _show_beside(self, start):
        """Show a chat that Wisp began itself: in the bubble, or in the window if there is no creature."""
        self._small_asked = self._companion.open_small()
        if (chat_id := start()) and self._small_asked:
            self._small.run_js(f"showChat({json.dumps(chat_id)})")
        elif chat_id:
            self._show_chat(chat_id)

    def _briefing(self, asked):
        now = datetime.now()
        store.save_setting("briefed", f"{now:%Y-%m-%d}")
        unused = apps.unused(OFFER_AFTER)
        self._offered = [{"name": app.localizedName(), "since": f"{last:%A %-d %B}"} for app, last in unused]
        today = plans.today(asked)
        if not isinstance(today, str):
            title, result = plans.agenda("today")
            yield "step", {"tool": "agenda", "arguments": json.dumps({"when": "today"}), "files": [], "decision": "not needed", "title": title, "result": result}
        yield "text", routines.briefing(now, store.settings()["call_me"], today, unused)

    def close_offered(self, offer, names):
        """The user clicked on the briefing's list. Only apps from the list that is on screen can be closed, and only once."""
        if not self._offer or offer != self._offer:
            return "That list is too old. Say “good morning” for a new one."
        self._offer = None
        chosen = [app["name"] for app in self._offered if app["name"] in names]
        if not chosen:
            return "Okay, I left them open."
        try:
            title, result = actions.ACTIONS["close_app"](names="\n".join(chosen))[1]()
        except ValueError as problem:
            title = result = f"That did not work: {problem}"
        store.log(title, "\n".join(chosen), "approved", result)
        return f"{title}."

    def change_routines(self, name, value):
        """Settings, By itself. Returns a problem to show, or nothing."""
        problem = None
        if name == "login":
            problem = routines.open_at_login(value is True)
        elif name == "briefing":
            store.save_setting(name, "on" if value is True else "off")
        elif name == "keep_open":
            store.save_setting(name, " ".join(str(value).split())[:300])
        elif name == "remove":
            store.save_setting("routines", json.dumps([each for each in routines.saved() if routines.describe(each) != value]))
        return problem

    def activity(self):
        return store.activity()

    # ---------- Getting the model, the first time ----------

    def model_state(self):
        return fetch.state()

    def get_model(self):
        """The user pressed the button, now or before Wisp was last closed."""
        if fetch.state()["needed"] and not record.locked() and self._fetching.acquire(blocking=False):
            threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            problem = fetch.fetch(lambda words: self._send_to_page("fetch", text=words, problem=""))
        except Exception as mistake:  # such as a folder that cannot be written to
            problem = f"The model could not be saved: {mistake}"
        self._fetching.release()
        self._send_to_page("fetch", text="", problem=problem or "")
        if problem:
            record.problem("getting the model", problem)
        else:
            self.wake(None)

    # ---------- Taking part in the test ----------

    def testing(self):
        return {**record.state(), "google": signin.ready()}

    def sign_in(self):
        """The user pressed the button. Google's page opens in their browser. Returns who they are, or a problem to show."""
        self._signing_in.clear()
        try:
            self._person = signin.sign_in(self._signing_in)
        except ValueError as problem:
            return {"error": str(problem)}
        finally:
            self._window.show()
        return self._person

    def cancel_sign_in(self):
        self._signing_in.set()

    def join_test(self, ticks, name="", email=""):
        """The user ticked the boxes and pressed the button. Returns a problem to show, or nothing. Who they are comes from Google, not from the page."""
        person = self._person
        if not signin.ready():  # a copy without Google's details: the address is typed, and marked as not checked
            name, email = " ".join(str(name).split())[:80], "".join(str(email).split())[:120]
            person = {"name": name, "email": email, "checked_by": "nobody"} if name and re.fullmatch(r"[^@]+@[^@]+\.[^@.]+", email) else None
        if not person:
            return "Please sign in with Google first." if signin.ready() else "Please type your name and e-mail address first."
        try:
            record.join(person, ticks)
        except ValueError as problem:
            return str(problem)
        self._begin()

    def leave_test(self):
        """Without their yes Wisp does nothing, so it closes. The next time it asks again."""
        self._person = None
        record.leave()
        self.close_wisp()

    def close_wisp(self):
        self._sleep(aloud=False)

    def test_record(self):
        return record.lines()[-300:]

    def judge(self, task, worked, note=""):
        record.judge(task, worked, note)

    def page_problem(self, what):
        record.problem("window", what)

    def save_test_file(self):
        """The user chooses where. Returns what to show."""
        name = re.sub(r"\W+", "-", record.state()["person"]["name"]).strip("-") or "tester"
        chosen = self._window.create_file_dialog(webview.FileDialog.SAVE, directory=str(Path.home() / "Desktop"), save_filename=f"Wisp-{name}-{datetime.now():%Y-%m-%d}.wisp")
        if not chosen:
            return ""
        target = Path(chosen if isinstance(chosen, str) else chosen[0])
        try:
            record.save(target)
        except (ValueError, OSError) as problem:
            return str(problem) if isinstance(problem, ValueError) else "The file could not be saved there."
        subprocess.run(["open", "-R", str(target)], capture_output=True, timeout=20)
        return f"Saved {target.name}. Now send it by mail, AirDrop or chat."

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
        by_itself = {"routines": [routines.describe(each) for each in routines.saved()], "login": routines.opens_at_login()}
        return {**store.settings(), **by_itself, "name": agent.name(), "creature": store.companion().get("creature"), "tones": tones, "voices": list(VOICES)}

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
        elif name == "speak" and value is not True:
            self._voice.hush()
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
        if not record.locked():
            self._begin()

    def _begin(self):
        """The creature, "Hey Wisp" and what Wisp does by itself. In a copy made for a test, only after the tester agreed."""
        if self._companion or not self._window:
            return
        self._companion = Companion(self._window, self._small)
        self._small.run_js("fitBubble()")
        if not self._companion.chosen:
            self._send_to_page("choose")
        self._stand_by()
        threading.Thread(target=self._look_around, daemon=True).start()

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


def _someone_is_here():
    """The Mac was touched in the last minute and is not locked."""
    screen = Quartz.CGSessionCopyCurrentDictionary() or {}
    idle = Quartz.CGEventSourceSecondsSinceLastEventType(Quartz.kCGEventSourceStateHIDSystemState, 0xFFFFFFFF)
    return idle < 60 and not screen.get("CGSSessionScreenIsLocked")


def _just_logged_in():
    """Then only the creature appears. The window comes with a click in the Dock."""
    return AppKit.NSProcessInfo.processInfo().systemUptime() < 300 and routines.opens_at_login()


def _stay_open():
    """The red button only hides the window, and a click in the Dock brings it back. ⌘Q and “go to sleep” end Wisp."""
    from webview.platforms.cocoa import BrowserView

    def windowShouldClose_(self, window):
        window.orderOut_(None)
        return False

    def applicationShouldHandleReopen_hasVisibleWindows_(self, app, visible):
        BrowserView.instances["master"].show()
        return False

    objc.classAddMethods(BrowserView.WindowDelegate, [objc.selector(windowShouldClose_, signature=b"Z@:@")])
    objc.classAddMethods(BrowserView.AppDelegate, [objc.selector(applicationShouldHandleReopen_hasVisibleWindows_, signature=b"Z@:@Z")])


def _only_our_pages():
    """Whatever page is in a window can use everything Wisp can do. So only Wisp's own pages may open there, never a dropped link or file."""
    from webview.platforms.cocoa import BrowserView

    class OnlyOurPages(BrowserView.BrowserDelegate):
        def webView_decidePolicyForNavigationAction_decisionHandler_(self, page, action, decide):
            address = action.request().URL()
            if address.isFileURL() and Path(address.path()).resolve().parent == PAGE.parent:
                objc.super(OnlyOurPages, self).webView_decidePolicyForNavigationAction_decisionHandler_(page, action, decide)
            else:
                decide(0)

    BrowserView.BrowserDelegate = OnlyOurPages


def _show_logo():
    """The Dock keeps its own copy of an app's icon, which can be an old one. So Wisp hands it the logo itself."""
    if logo := AppKit.NSBundle.mainBundle().imageForResource_("Wisp"):
        AppKit.NSApplication.sharedApplication().setApplicationIconImage_(logo)


def main():
    store.setup()
    record.recover()
    _use_theme()
    _stay_open()
    _only_our_pages()
    api = Api()
    window = webview.create_window(
        "Wisp", PAGE.as_uri(), js_api=api, width=1040, height=720, min_size=(680, 460), text_select=True, hidden=_just_logged_in() and not record.locked()
    )
    window.events.loaded += lambda: AppHelper.callAfter(_show_logo)
    small = webview.create_window("Small chat", PAGE.as_uri() + "#small", js_api=api, hidden=True, text_select=True)
    window.events.loaded += lambda: api._ready(window, small)
    window.events.closing += api._quit
    webview.start()


if __name__ == "__main__":
    main()
