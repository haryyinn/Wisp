"""Starts, stops and talks to the local AI model (llama-server)."""

import ctypes
import hashlib
import http.client
import json
import os
import re
import secrets
import socket
import subprocess
import threading
import time
from pathlib import Path

from places import KEPT, program
from places import MODEL as MODEL_FILE

DATA = KEPT / "data"
LOG_FILE = DATA / "model.log"
PID_FILE = DATA / "model.pid"

# The best settings from the milestone 0 tests (see docs/PRD.md, section 3).
# "--lazy-mode on" leaves a 3 GB table of the model on the disk and reads only the rows it needs. Same answers, same speed.
SERVER_OPTIONS = ["-ngl", "99", "--lazy-mode", "on", "-c", "8192", "-np", "1", "-ub", "128", "--cache-ram", "0", "--no-ui", "--offline"]
SAMPLING = {"temperature": 1.0, "top_p": 0.95, "top_k": 0, "min_p": 0.0}  # what its makers advise
THINKING_TOKENS = {"talk": 0, "quick": 0, "think": 1500}  # without a limit it can silently count every word
MAX_REPLY_TOKENS = {"talk": 400, "quick": 2250, "think": 2250}
IDLE_SECONDS = 60  # then it gives its 3.5 GB back. Waking takes about a second and starts at the first letter
IDLE_SECONDS_WHEN_FULL = 10  # when other apps are short of memory


def _memory_is_short():
    """macOS says 1 when all is well, 2 when memory is short and 4 when it is nearly gone."""
    level, size = ctypes.c_int(1), ctypes.c_size_t(4)
    ctypes.CDLL(None).sysctlbyname(b"kern.memorystatus_vm_pressure_level", ctypes.byref(level), ctypes.byref(size), None, 0)
    return level.value > 1


class ModelError(Exception):
    """A problem worth showing to the user, in plain words."""


class Model:
    def __init__(self, on_status):
        self.on_status = on_status  # called with: asleep, starting, ready
        self.process = None
        self.known = None  # the instructions it has already read
        self.port = None
        self.key = None
        self.sock = None
        self.lock = threading.Lock()  # held while starting, answering or unloading
        self.cancelled = threading.Event()
        self.last_used = time.time()
        self.talking = False  # during a conversation it stays awake between the turns, even when memory is short
        self._stop_leftover()
        threading.Thread(target=self._unload_when_idle, daemon=True).start()

    def reply(self, messages, mode, tools=(), must_call=False):
        """Yield ("thinking", text) and ("text", text) as the model writes, then ("tool", request) for each tool it wants."""
        with self.lock:
            try:
                for attempt in (1, 2):
                    begun = False
                    try:
                        self._start(messages, tools)
                        for kind, piece in self._stream(messages, mode, tools, must_call=must_call):
                            begun = begun or kind != "thinking"
                            yield kind, piece
                        return
                    except (ModelError, OSError, http.client.HTTPException) as error:
                        if self.cancelled.is_set():
                            return
                        problem = self._explain(error)
                        self._unload()  # after an error it stays broken until it starts again
                        if begun or attempt == 2:
                            raise ModelError(problem) from error
            finally:
                self.sock = None
                self.last_used = time.time()

    def judge(self, messages):
        """A few words about something outside the chat, such as the folder a mail belongs in. The same question always gets the same answer. None if the user stopped it."""
        with self.lock:
            try:
                if not self.process or self.process.poll() is not None:
                    self.on_status("starting")
                    self._load(program("llama-server"))
                    self.on_status("ready")
                self.known = None  # so it reads the chat again afterwards
                said = "".join(piece for kind, piece in self._stream(messages, "quick", (), limit=8, exact=True) if kind == "text")
                return None if self.cancelled.is_set() else said
            except (OSError, http.client.HTTPException) as error:
                if self.cancelled.is_set():
                    return None
                raise ModelError(self._explain(error)) from error
            finally:
                self.sock = None
                self.last_used = time.time()

    def wake(self, messages, tools):
        """Load the model and have it read this chat early, so the next answer starts sooner."""
        if self.process and self.known == messages[0] or not self.lock.acquire(blocking=False):
            return
        try:
            self._start(messages, tools)
            if len(messages) > 2:  # more than the instructions and a greeting
                self._read(messages, tools)
        except (ModelError, OSError, http.client.HTTPException):
            self._unload()  # sending a message tries again, and shows the problem if there still is one
        finally:
            self.sock = None
            self.last_used = time.time()
            self.lock.release()

    def cancel(self):
        """Stop the current answer. Safe to call from another thread."""
        self.cancelled.set()
        sock = self.sock
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # already closed

    def quit(self):
        """Free the memory at once. Does not wait for the lock, so closing mid-answer cannot freeze."""
        self.cancel()
        self._unload()

    def _start(self, messages, tools):
        """Load the model if it is asleep, and have it read its instructions if they are new."""
        running = self.process and self.process.poll() is None
        if running and self.known == messages[0]:
            return
        self.on_status("starting")
        server = program("llama-server")
        if not running:
            self._load(server)
        try:
            self._read_instructions(messages[0], tools, [str(Path(server).resolve()), MODEL_FILE.name, *SERVER_OPTIONS])
        except (OSError, http.client.HTTPException):
            pass  # it will read them with the question instead
        self.known = messages[0]
        self.on_status("ready")

    def _load(self, server):
        if not Path(server).exists():
            raise ModelError("llama-server is missing. Install it with: brew install llama.cpp")
        if not MODEL_FILE.exists():
            raise ModelError("The language model is not on this Mac yet, so I can only do simple things, such as opening apps. The bottom left of my window shows how far it is, or has a button to get it.")

        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            self.port = free.getsockname()[1]
        self.key = secrets.token_hex(32)
        with open(LOG_FILE, "w") as log:
            process = self.process = subprocess.Popen(
                [server, "-m", str(MODEL_FILE), "--host", "127.0.0.1", "--port", str(self.port),
                 "--slot-save-path", str(DATA), *SERVER_OPTIONS],  # fmt: skip
                env={**os.environ, "LLAMA_API_KEY": self.key},
                stdout=log,
                stderr=log,
            )
        PID_FILE.write_text(str(process.pid))

        deadline = time.time() + 120
        while not self._healthy():
            if process.poll() is not None or time.time() > deadline:
                self._unload()
                raise ModelError(f"The model could not start. Details are in {LOG_FILE}")
            time.sleep(0.2)

    def _read_instructions(self, instructions, tools, setup):
        """These are long and rarely change, so what the model made of them is kept in a file. Loading it takes 0.2 seconds instead of 10."""
        first = [instructions, {"role": "user", "content": "Hello"}]
        name = hashlib.sha256(json.dumps([first, tools, setup]).encode()).hexdigest()[:16] + ".ready"
        if (DATA / name).exists() and self._saved_state("restore", name):
            return
        for old in DATA.glob("*.ready"):
            old.unlink()
        self._read(first, tools)
        if not self.cancelled.is_set() and not self._saved_state("save", name):
            (DATA / name).unlink(missing_ok=True)

    def _read(self, messages, tools):
        for _ in self._stream(messages, "quick", tools, limit=1):
            pass

    def _saved_state(self, action, name):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"}
            connection.request("POST", f"/slots/0?action={action}", json.dumps({"filename": name}), headers)
            return connection.getresponse().status == 200
        finally:
            connection.close()

    def _healthy(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            connection.request("GET", "/health")
            return connection.getresponse().status == 200
        except OSError:
            return False
        finally:
            connection.close()

    def _stream(self, messages, mode, tools, limit=None, must_call=False, exact=False):
        if self.cancelled.is_set():
            return
        thinking = THINKING_TOKENS[mode]
        written = re.compile(rf"\W*(call:)?({'|'.join(tool['function']['name'] for tool in tools)})\s*[({{]") if tools and not must_call else None
        body = {
            "messages": messages,
            "stream": True,
            "max_tokens": limit or MAX_REPLY_TOKENS[mode],
            "chat_template_kwargs": {"enable_thinking": thinking > 0},
            "thinking_budget_tokens": thinking or -1,
            "reasoning_budget_message": "\n\nThat is enough thinking. I will answer now.",
            "tools": list(tools),
            "tool_choice": "required" if must_call else "auto",
            **({"temperature": 0} if exact else SAMPLING),
        }
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"}
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
        try:
            connection.connect()
            self.sock = connection.sock
            connection.request("POST", "/v1/chat/completions", json.dumps(body), headers)
            response = connection.getresponse()
            if response.status != 200:
                raise ModelError(f"The model returned an error: {response.read(300).decode(errors='replace')}")
            finished, requests, start = False, {}, ""
            for line in response:
                if self.cancelled.is_set():
                    return
                if not line.startswith(b"data: {"):
                    continue
                choices = json.loads(line[6:]).get("choices")
                if not choices:
                    continue
                delta = choices[0]["delta"]
                if delta.get("reasoning_content"):
                    yield "thinking", delta["reasoning_content"]
                start += delta.get("content") or ""
                if written and written.match(start):  # it wrote the request for a tool as an answer, so nothing would happen
                    connection.close()
                    yield from self._stream(messages, mode, tools, limit, must_call=True)
                    return
                if start and (not written or len(start) > 20 or " " in start or choices[0].get("finish_reason")):
                    yield "text", start
                    start, written = "", None
                for part in delta.get("tool_calls") or []:  # these arrive in small pieces
                    request = requests.setdefault(part.get("index", 0), {"name": "", "arguments": ""})
                    for key in request:
                        request[key] += part["function"].get(key) or ""
                finished = finished or bool(choices[0].get("finish_reason"))
                if choices[0].get("finish_reason") == "length":
                    yield "text", "\n\n*(Stopped here: this reply reached the length limit.)*"
            if not finished and not self.cancelled.is_set():
                raise ModelError("The model stopped before finishing this answer. Send your message again.")
            for request in requests.values():
                yield "tool", request
        finally:
            connection.close()

    def _explain(self, error):
        if MODEL_FILE.exists() and "Insufficient Memory" in LOG_FILE.read_text(errors="replace"):
            return "Your Mac ran out of memory for the model. Close some apps or browser tabs, then send your message again."
        return str(error) if isinstance(error, ModelError) else "The model stopped unexpectedly. Send your message again."

    def _unload(self):
        process, self.process = self.process, None
        if process:
            process.kill()  # it has nothing to save, and asking politely can take 5 seconds
            process.wait()
        PID_FILE.unlink(missing_ok=True)
        self.on_status("asleep")

    def _unload_when_idle(self):
        while True:
            time.sleep(5)
            self._rest()

    def _rest(self):
        """Give the memory back when it has not been needed for a while."""
        wait = IDLE_SECONDS_WHEN_FULL if self.process and not self.talking and _memory_is_short() else IDLE_SECONDS
        if self.process and time.time() - self.last_used > wait and self.lock.acquire(blocking=False):
            try:
                if time.time() - self.last_used > wait:
                    self._unload()
            finally:
                self.lock.release()

    def _stop_leftover(self):
        """If the app crashed last time, its model may still be holding memory."""
        if not PID_FILE.exists():
            return
        pid = PID_FILE.read_text().strip()
        command = subprocess.run(["ps", "-o", "command=", "-p", pid], capture_output=True, text=True).stdout
        if "llama-server" in command and str(MODEL_FILE) in command:
            os.kill(int(pid), 15)
        PID_FILE.unlink()
