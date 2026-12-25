# Wisp

A private assistant that runs on your Mac, with a small animated creature on your desktop that shows what it is doing. The full plan is in [docs/PRD.md](docs/PRD.md) and what changed is in [docs/DEVLOG.md](docs/DEVLOG.md).

![Tumbri, Pyrel and Aqualin fetching a berry in leaves, flames and water](docs/companion-travel.gif)

## Set it up on a new Mac

It needs a Mac with Apple silicon, 16 GB of memory and about 11 GB of free disk space. It has been tested on one Mac, a MacBook Air M5.

1. Install the tools: `brew install uv llama.cpp`
2. Download `Inkling-2-Mini-GSQ-RCO-Q2_K_XL.gguf` (9.8 GB) from [ISTA-DASLab on Hugging Face](https://huggingface.co/ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF) and put it in a folder named `models` inside this project.

Your chats, settings and allowed folders stay in `data/` and `config.json`, which git ignores.

## Start it

```bash
uv run python app/main.py
```

- **Quick** is for everyday questions. **Think** is slower and better for maths.
- Return sends, Shift+Return adds a line, Esc stops an answer.
- **Folders** (bottom left) sets where it may look. It sees nothing until you add one. You can allow your whole home folder: passwords, mail, messages and browser data stay off limits.
- It can **search the web and read pages**. Ask "what's the weather in London?" or "what does this page say?". It asks first if a search would include something from your files or chats. Settings has a switch that turns the internet off.
- Say "open…" to open a file. If several are close, click the one you want.
- Anything that changes your Mac shows a card first. Nothing happens until you click its button. Return never approves.
- **Activity** (bottom left) lists what it did, what was refused and what you turned down. Deleting a chat does not clear it.
- It remembers across all your chats. Before answering, it looks for earlier messages that share words with your question, so mention the subject ("my jackets supplier", not "that guy"). A grey "Remembered…" line shows exactly what it used. Deleting a chat makes it forget that chat.
- The first time, you choose a companion: **Tumbri**, **Pyrel** or **Aqualin**. It appears at the bottom right of your desktop and shows what Wisp is doing. Drag it anywhere, right-click for sizes and Hide.
- **Settings** (bottom left, or ⌘,) has light and dark mode, the character and its size, what it calls you, what you call it, and how it sounds. "Anything else I should know?" is for facts and wishes such as "I'm a student" or "no emoji".
- **Click the creature** and a speech bubble opens over its head to talk in. Click again, press Esc or × to close it. It shows the same chats as the full window. Double-click opens the full window. Stroke it up and down, without pressing, to pet it. Clicking it while it sleeps startles it.
- **Feed it:** drag the berry from the menu bar onto the desktop and let go to throw it, or click the berry to toss one. The creature goes to get it.
- Click a grey line such as "Read orders.xlsx" to see exactly what it found.
- The model uses about 9.5 GB while it answers and gives it back after 1 idle minute, or 10 seconds if your other apps are short of memory. It starts waking when you begin typing, which takes 2 to 5 seconds. The first time each day, or after you change the folders or how it talks, it takes up to 19.

## What is where

| File | Job |
|---|---|
| `app/main.py` | Opens the window and connects the parts |
| `app/agent.py` | Handles one request: asks the model, runs tools, repeats |
| `app/tools.py` | Calculator, earlier chats, and finding, listing, reading and opening files |
| `app/actions.py` | Everything that changes something, each behind an approval card |
| `app/web.py` | Searches the web and reads public pages |
| `app/safety.py` | Decides which folders and files are allowed, and locks commands in a sandbox |
| `app/companion.py` | The creature's own window: place, size, touch and status, and the speech bubble |
| `app/berry.py` | The berry in the menu bar and how it flies |
| `app/travel.py` | The short-lived window in which the creature travels to a berry |
| `app/model.py` | Starts, stops and talks to the model |
| `app/store.py` | Saves chats, the activity log and your settings |
| `app/ui/` | What you see: `index.html`, `style.css`, `app.js`, and `format.js` for text and maths |
| `app/ui/companion/` | The creature's movements (`style.css`), its journey in leaves, flames or water (`travel.js`), the drawings (`characters/`) and the berry (`berry.svg`) |
| `tests/` | Checks for the safety rules, tools, internet, memory, settings, model and companion |
| `config.json` | The folders you allowed |
| `docs/` | The plan, companion spec, design boards and development log |
| `models/` | The model file |
| `data/` | Your chats (`wisp.db`), the model's log, and a 0.6 GB `.ready` file that lets the model start quickly. That one can be deleted; it is made again |

## If something goes wrong

- **The model could not start:** read `data/model.log`.
- **Answers get slower over time:** a MacBook Air has no fan, so it slows down as it warms up. It recovers after a short rest.
- **No berry in the menu bar:** a full menu bar hides icons behind the notch. Quit another menu bar app, or use **Toss a berry** in Settings.
- **macOS asks about access to Downloads or Documents:** choose Allow, or Wisp cannot see that folder.
- **"Your Mac ran out of memory for the model":** close some browser tabs or apps, then send the message again. Safari tabs are usually the biggest.
- **The Mac feels slow:** close some browser tabs, or quit Wisp to free the memory at once.

## Check that everything still works

```bash
uv run python -m unittest discover tests
```
