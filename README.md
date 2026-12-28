<img src="app/ui/logo.webp" width="120" alt="Wisp's logo: a W made of a leaf, a flame and a drop of water">

# Wisp

A private assistant that runs on your Mac, with a small animated creature on your desktop that shows what it is doing. The full plan is in [docs/PRD.md](docs/PRD.md) and what changed is in [docs/DEVLOG.md](docs/DEVLOG.md).

![Tumbri, Pyrel and Aqualin fetching a berry in leaves, flames and water](docs/companion-travel.gif)

## The easy way: the installer

Download **Wisp-Beta.dmg** (about 340 MB) from the [Releases page](https://github.com/haryyinn/Wisp/releases), open it, and follow `How to open Wisp.txt` in it. No Terminal needed. It needs an Apple chip (M1 or newer), macOS 26 or newer, and 10 GB of free space.

It is a test version. Before it does anything, it asks who you are and shows its terms, because it keeps a record of what you ask it, on your Mac. Nothing is sent by itself. If you do not want that, set Wisp up from its code instead.

## Set it up from the code

It needs a Mac with an Apple chip (M1 or newer) and 10 GB of free disk space. It has been tested on one Mac, a MacBook Air M5 with 16 GB of memory and macOS 26. The model needs about 3.5 GB while it is awake, so 8 GB of memory should be enough, but nobody has tried that yet. There is no Windows version.

Everything below happens in **Terminal**: open it with Spotlight (⌘ and Space, then type "Terminal"). Copy one line at a time, press Return, and wait until it is done.

### 1. Install the tools

Homebrew installs the rest. If you do not have it, copy the command from [brew.sh](https://brew.sh) into Terminal. It asks for your Mac's password and can take several minutes. At the end it shows a few lines under **Next steps**: run those too, or the next command is not found.

```bash
brew install uv llama.cpp whisper.cpp python@3.12
```

### 2. Get Wisp

This puts it in a folder named `Wisp` in your home folder. The app runs from there, so keep the folder.

```bash
git clone https://github.com/haryyinn/Wisp.git ~/Wisp
```
```bash
cd ~/Wisp
```
```bash
uv sync --python /opt/homebrew/bin/python3.12
```

Run everything that follows in the same Terminal window. In a new one, start with `cd ~/Wisp` again.

### 3. Get the voices

About 320 MB. Without them you can still type, but not talk.

```bash
mkdir -p models/voice
```
```bash
curl -L -o models/voice/ggml-small.en-q5_1.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en-q5_1.bin
```
```bash
curl -L -o models/voice/silero_vad.onnx https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx
```
```bash
curl -L https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2 | tar xj -C models/voice && mv models/voice/kokoro-int8-multi-lang-v1_0 models/voice/kokoro
```

### 4. Make the app

```bash
uv run python make_app.py
```

Now open **Wisp** from Applications, Launchpad or Spotlight, like any other app. You no longer need Terminal.

### 5. Get the model

The first time, Wisp offers to download its language model (6.2 GB, from [NVIDIA on Hugging Face](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB)). Click the button and leave Wisp open. It goes on after a break. Until it is there, Wisp only does simple things, such as opening apps.

macOS asks for the microphone, calendar, reminders and Mail the first time Wisp needs each of them. You can say no: only that part then does not work.

### Later

- **Get the newest version:** run these in `~/Wisp`, then close Wisp and open it again.

```bash
git pull
```
```bash
uv sync
```

- **If you move the folder,** make the app again (step 4). macOS then asks for its permissions once more.
- Your chats, settings and allowed folders stay in `data/` and `config.json` in that folder, which git ignores.

## Use it

For finding problems you can start it from Terminal, but macOS may then refuse the microphone, calendar and reminders without asking.

```bash
uv run python app/main.py
```

- **Quick** is for everyday questions. **Think** is slower and better for maths.
- Return sends, Shift+Return adds a line, Esc stops an answer.
- **Folders** (bottom left) sets where it may look. It sees nothing until you add one. You can allow your whole home folder: passwords, mail, messages and browser data stay off limits.
- It can **search the web and read pages**. Ask "what's the weather in London?" or "what does this page say?". The weather comes from open-meteo.com and gets only the name of the place; searches go to You.com. It asks first if a search would include something from your files or chats. Settings has a switch that turns the internet off.
- **Closing apps:** "close Spotify", "close the apps I'm not using", "close everything except Safari". It asks them to quit the normal way, so an app with unsaved work can still ask you to save, and it never forces one. "Not using" means 2 hours, counted only while Wisp is open.
- **Briefing:** when you first use your Mac each day, Wisp tells you what is on, what is still to do, and which apps you have not used for a day. Those have ticks, and are closed only if you click. Ask "what's my briefing?" for it at any time. It starts by itself only while Wisp is open, so switch on "Open Wisp when I log in to my Mac" in Settings, By itself.
- **Routines:** "every weekday at 9, tell me what's on today". They run while Wisp is open and the Mac is awake, up to an hour late. Settings, By itself, lists them with a Remove button.
- **Notes:** "Make a note called packing list with socks and a charger", "add eggs to my shopping note", "what does my trip note say?". It cannot delete, change or share a note. The first time, macOS shows where to allow it: System Settings, Privacy & Security, Accessibility.
- **"Hey Wisp"** starts a conversation. Say only that, and it says hi and waits. Or say it and what you want in one go. The creature listens, answers aloud, and listens again, so you just keep talking. A small bubble shows the latest words. There is no chat window to type in, but the conversation is saved with your other chats.
- **End the conversation** with "thanks", "bye" or "that's all", by saying nothing for 8 seconds, or with End, Esc or a click on the creature. Say "Hey Wisp" while it is thinking to interrupt it.
- For "Hey Wisp" the microphone stays on while Wisp is open, and macOS shows its orange dot. Only the first second after a pause is checked, on this Mac, and forgotten at once. Settings, Voice, turns it off. It works once you have allowed the microphone.
- **Mute it:** click the loudspeaker beside the microphone, or say "mute". It still listens and does things, but answers only on the screen. "Unmute" or another click brings the voice back.
- **Close Wisp:** say or type "go to sleep". The whole app ends and gives back its memory, so "Hey Wisp" cannot wake it: open it again from Applications or the Dock. The red button only hides the window.
- **Talk to it:** click the microphone, speak, and stop. It notices when you have finished and answers aloud. Or hold the button while you speak, if you like long pauses. This also works in the speech bubble. The first time, macOS asks whether Wisp may use the microphone.
- **Cancel:** click Cancel or press Esc at any moment, even while the microphone is still starting. Nothing you said is then used. Click the microphone again if you are done but others keep talking.
- **Interrupt it:** press Quiet, Esc or the microphone, or just start typing. It cannot hear you while it is speaking, so talking over it does nothing.
- **Voice settings:** switch voice off completely, mute the answers, choose one of six voices, or have it stop listening after each answer.
- Your voice stays on this Mac. It is turned into text here, never saved as a recording, and the part that listens has no internet access. An approval card always needs a click: saying "yes" does nothing.
- **Websites:** "open Chrome, open YouTube and search for lofi beats". Clear requests like this happen at once, without the model. Settings has your browser of choice.
- **Reading mail:** "do I have any new mails?", "what did Priya write me?". Wisp reads them from Apple's Mail app, on this Mac. Your account has to be in the Mail app: open it and sign in there once. The first time, macOS asks whether Wisp may use Mail. It cannot send or delete mail.
- **Sorting mail:** "sort my mail" puts your unread mail into four folders in the Mail app: Action needed, Waiting, Read later and Receipts. Codes, sign-in alerts and friendly messages stay in the inbox, and so does everything it is unsure about. It takes up to 50 mails at a time. Say "sort all my mail" to include mail you have read, and "put my mail back" to undo the last sorting. Then ask "is there anything I have to pay?". New, so check its work: it was right for 79 of 80 made-up mails, but nobody has tried it on a real account yet.
- **In any app:** "what does this page say?", "click Results", "type physics in the search box and press Enter". It only clicks what you name, and shows you a card for anything else. It works in the window in front, without moving your mouse. Password apps, Terminal and System Settings are off limits. It needs the same Accessibility switch as Notes. Tried in a practice window with the same engine as Safari; Chrome is not tested.
- **Pages with a sign-in:** "open my college portal and tell me my attendance". It stops at the sign-in page and waits. Sign in yourself, then say "Hey Wisp, I'm signed in, go on". It never reads or types a password.
- **Big jobs:** "make me a study plan for my physics exam on 12 January". A small model does this badly, so Wisp opens ChatGPT or Claude with your request already written. Only that text is sent. It uses the one you named last, or the one chosen in Settings.
- **Mail in the browser:** "open my official mail and find the one from Priya about the invoice". It opens in your browser, where you are signed in, already searched. Put your official and personal address in Settings. Outlook has no search link, so there it opens the inbox and tells you what to type.
- **Whiteboard:** "draw a flowchart of how an order gets delivered", "make a mind map", "draw a bar chart". Then drag, rename, connect, sketch or erase, and save it as a picture. Changes you make by hand are lost when you close it, unless you save the picture.
- **Tasks and calendar:** "remind me to call the supplier tomorrow at 5pm", "what's on today?", "tick it off", "put a meeting in my calendar on Friday at 10". It uses Apple Reminders and Calendar. It reads all of them, but adds and ticks off only in its own list and calendar, both named Wisp. Unfinished tasks keep coming back until they are done.
- **"Remember that…"** keeps a fact for good. You can see, change and delete these in Settings, under "Anything else I should know?". They also help it spell names it hears.
- Say "open…" to open a file. If several are close, click the one you want.
- **It does what you ask straight away** and tells you what it did. Deleted and changed files leave the old version in the Trash.
- **It still asks for a click** if it has read a file, a web page or your calendar in this chat and then wants to do something you did not say yourself, because text in there could try to steer it. Opening an app, tasks and events never need one. To get a card for every action, switch on "Ask me before every action" in Settings. Return never approves a card.
- **Activity** (bottom left) lists what it did, what was refused and what you turned down. Deleting a chat does not clear it.
- It remembers across all your chats. Before answering, it looks for earlier messages that share words with your question, so mention the subject ("my jackets supplier", not "that guy"). A grey "Remembered…" line shows exactly what it used. Deleting a chat makes it forget that chat.
- The first time, you choose a companion: **Tumbri**, **Pyrel** or **Aqualin**. It drops in at the bottom right of your desktop, always looks into the screen, and shows what Wisp is doing. Drag it anywhere and let go: it falls to the bottom of the screen, and lands harder the higher you dropped it. Right-click for sizes and Hide.
- **Settings** (bottom left, or ⌘,) has light and dark mode, the character and its size, what it calls you, what you call it, and how it sounds. "Anything else I should know?" is for facts and wishes such as "I'm a student" or "no emoji".
- **Click the creature** once and you startle it. Click it a second time, within 20 seconds, and a speech bubble opens over its head to talk in. Click again, press Esc or × to close it. It shows the same chats as the full window, which opens with a right-click, **Open full chat**. Stroke it up and down, without pressing, to pet it.
- **Feed it:** the berry hangs at the top of the screen, just left of the camera. Drag it onto the desktop and let go to throw it, or click it to toss one. **Toss a berry** is in the right-click menu of the creature too. The berry comes to rest at the bottom of the screen, and the creature goes to get it.
- Click a grey line such as "Read orders.xlsx" to see exactly what it found.
- The model uses about 3.5 GB while it answers and gives it back after 1 idle minute, or 10 seconds if your other apps are short of memory. It starts waking when you begin typing, which takes about a second. The first time, or after an update or a change to the folders or how it talks, it takes a few seconds more. During a conversation it stays awake.

## Test it with other people

People you invite can help find problems. In the copy they get, nothing works until they sign in, tick the boxes and click **Agree and start**. They do this once, and again only if you change the terms. Your own Wisp asks you too, as soon as the lock below exists. If someone sets Wisp up from its code, they never see any of this.

**What it keeps:** what they asked, what Wisp did with which tools, the answer, whether it worked, why not, how many seconds it took, and faults in the microphone or the window. Under each answer they can say whether it really worked. It is one file on their Mac, `data/test-record.jsonl`, with one line for each task.

**What it leaves out:** sound, and what is in their files, mail, notes, calendar, earlier chats and screen. Answers in that chat that could repeat it are left out too. E-mail addresses, long numbers and passwords in what they say are hidden as far as Wisp recognises them.

**Nothing is sent by itself.** In **Testing** (bottom left) they can read everything, save a locked file to their Desktop and send it to you, or stop and delete it all. Wisp then closes, and asks for their yes again the next time.

### Before you invite anyone

1. Make the key and say who you are. Testers see this name and how to reach you, so for an installer that everyone can download, use a name and a page that may be public.

```bash
uv run python read_records.py setup
```

2. Keep a copy of `data/unlock.pem` somewhere safe, and give it to nobody. Without it nobody can open what testers send; with it anyone can.
3. Set up Google sign-in. Until then testers type their address, and it is marked as not checked.
   - Open the [Google Auth Platform](https://console.cloud.google.com/auth), make a project, and fill in the app's name and your address. Choose **External** as the audience.
   - Google shows the **support e-mail** to everyone who signs in. If yours should stay private, make a [Google Group](https://groups.google.com) and choose its address there.
   - Under **Clients**, create one of the type **Desktop app** and download its JSON file.
   - Put that file into the folder `testing` and name it `google.json`.
   - Wisp asks Google only for name and address, so [Google's rules](https://support.google.com/cloud/answer/15549945) need no list of testers and show no warning.

Never send someone this whole folder: `data/` holds your own chats and the key. Make the installer instead.

### Make the installer

```bash
uv run python make_installer.py
```

After about a minute you have `dist/Wisp Beta.dmg` (340 MB). Do the steps above first, because the name, the contact and Google sign-in are packed into it. This is the only file to give to others.

To leave Google sign-in out, so that nobody sees your support e-mail there, use this instead. Testers then type their name and address, and nobody checks them.

```bash
uv run python make_installer.py without-google
```

- **They need** an Apple chip, macOS 26 or newer and 10 GB of free space. They need no Terminal, Python or Homebrew.
- **The first time, macOS refuses to open it**, because it is not registered with Apple. `How to open Wisp.txt` in the disk image says what to do: System Settings, Privacy & Security, **Open Anyway**. Only Apple's paid [Developer Program](https://developer.apple.com/programs/) makes that step go away.
- **Then they sign in and agree, and Wisp asks to download its language model** (6.2 GB). It goes on after a break, and a file that is not exactly the right one is thrown away.
- **What is in it:** Wisp, Python, the engines and the voices. Your chats, settings and key are not, and the builder stops if it finds your key or your folder's name in it.
- **It is a separate app** called Wisp Beta. It keeps its things in `~/Library/Application Support/Wisp`, so you can try it beside your own Wisp.
- **Licences** are in the app under `Contents/Resources/licences`. The builder stops if a library has none. Wherever you offer the installer, also say where its code is: this project at the same version, and the two addresses at the top of [espeak-ng.txt](licences/espeak-ng.txt). The GPL asks for that for as long as you offer the file, so if one of these pages disappears, put the source somewhere else.

### When files come back

Put the `.wisp` files into the folder `records`, then run:

```bash
uv run python read_records.py
```

In `records/results` you then find `summary.md` (how much worked and how fast), `tasks.csv` (every task), `problems.csv` (what went wrong, the most frequent first) and `training.jsonl` (examples without names, only from people who allowed training). If someone wants their data gone, delete their files and run it again.

**Claude Cowork can go through the results for you**, but it cannot collect or host them: it works on folders on your own Mac. Give it only the folder `records/results`, never `data` or `testing`. What it reads goes to Anthropic, and the terms tell testers so.

## What is where

| File | Job |
|---|---|
| `app/main.py` | Opens the window and connects the parts |
| `app/agent.py` | Handles one request: asks the model, runs tools, repeats |
| `app/tools.py` | Calculator, earlier chats, and finding, listing, reading and opening files |
| `app/actions.py` | Everything that changes something, and the card that shows it |
| `app/shortcuts.py` | Clear everyday requests that need no model |
| `app/hands.py` | Works in other apps: reads a window, clicks, types, and writes notes |
| `app/mail.py` | Reads and sorts mail in Apple's Mail app |
| `app/apps.py` | Which apps are open, when you last used them, and closing them |
| `app/routines.py` | The morning briefing, routines, and opening at login |
| `app/plans.py` | Reminders, calendar, and understanding dates |
| `app/board.py` | The whiteboard window, and turning lines of text into boxes and arrows |
| `app/web.py` | Searches the web and reads public pages |
| `app/safety.py` | Decides which folders and files are allowed, and locks commands in a sandbox |
| `app/companion.py` | The creature's own window: place, size, touch and status, and the speech bubble |
| `app/berry.py` | The berry at the top of the screen and how it flies |
| `app/fall.py` | How fast it falls, how hard it lands and how high it bounces |
| `app/travel.py` | The short-lived window in which the creature travels to a berry |
| `app/model.py` | Starts, stops and talks to the model |
| `app/speech.py` | Listens, writes down and speaks, in its own process without internet |
| `app/voice.py` | Starts and stops that process, and turns answers into sentences to say |
| `app/record.py` | For testers: the terms, the record of tasks and problems, and the locked file |
| `app/signin.py` | For testers: sign in with Google, in the browser |
| `app/places.py` | Where things are: in this folder, or in the user's Library for the app that testers get |
| `app/fetch.py` | Downloads the model the first time, and checks it |
| `app/store.py` | Saves chats, the activity log and your settings |
| `app/ui/` | What you see: `index.html`, `style.css`, `app.js`, `format.js` for text and maths, and `board.html` with `board.js` for the whiteboard |
| `app/ui/companion/` | The creature's movements (`style.css`), its journey in leaves, flames or water (`travel.js`), the drawings and landings (`characters/`) and the berry (`berry.svg`) |
| `make_app.py` | Makes the app in Applications |
| `make_installer.py` | Makes the disk image for testers, in `dist/` |
| `read_records.py` | For whoever runs a test: opens what testers send and makes the tables |
| `LICENSE`, `licences/` | Wisp's own licence, and those of everything others made |
| `testing/`, `records/` | The lock and Google's file for testers, and what they sent back. Git ignores both |
| `tests/` | Checks for the safety rules, tools, mail, internet, memory, settings, model, voice, websites, whiteboard, plans, apps, routines, testing, companion and its falls |
| `config.json` | The folders you allowed |
| `docs/` | The plan, companion spec, design boards and development log |
| `models/` | The model file, and the voice files in `voice/` |
| `data/` | Your chats (`wisp.db`), the model's log, and a 0.1 GB `.ready` file that lets the model start quickly. That one can be deleted; it is made again |

## If something goes wrong

- **The Dock shows an old picture for Wisp:** the Dock keeps its own copies. While Wisp is open it shows the right one. If the old one returns when Wisp is closed, run `killall Dock`, which only restarts the Dock.
- **The model could not start:** read `data/model.log`.
- **Answers get slower over time:** a MacBook Air has no fan, so it slows down as it warms up. It recovers after a short rest.
- **No berry at the top:** it hangs just left of the camera, and is hidden while an app fills the whole screen. On a screen without a camera notch it is among the icons at the top right. **Toss a berry** in the creature's right-click menu always works.
- **macOS asks about access to Downloads or Documents:** choose Allow, or Wisp cannot see that folder.
- **It does not hear you, or cannot see your calendar:** open Wisp from Applications, not from Terminal, then allow it in System Settings, Privacy & Security, under Microphone, Calendars or Reminders. If it hears you badly, raise the input volume in System Settings, Sound, Input.
- **"Your Mac ran out of memory for the model":** close some browser tabs or apps, then send the message again. Safari tabs are usually the biggest.
- **The Mac feels slow:** close some browser tabs, or say "go to sleep" to free Wisp's memory at once.

## Check that everything still works

```bash
uv run python -m unittest discover tests
```

## Licence

Wisp's code is free software under the [GNU General Public License](LICENSE), version 3 or any later version, without any warranty. The creatures, the logo and the design boards are not part of that: all rights reserved, but you may pass them on unchanged as a part of Wisp. [licences/](licences/README.md) has the details, and what others made.

Copyright (C) 2026 haryyinn
