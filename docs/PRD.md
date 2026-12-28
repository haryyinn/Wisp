# Wisp: Product Requirements Document

Version 3.1 · 27 December 2026 · Status: milestones 3, 4 and 5 and companion phases 1 and 2 (C1, C2) built, plus memory across chats, a speech bubble, Settings, web search, access to your whole home folder, a berry to throw to the creature, and talking to it

It was called Thalapathy until 26 December 2026.

## 1. Summary

Wisp is a private desktop assistant for one person on one MacBook. You type or talk to it in a normal Mac window. It answers questions, runs commands you ask for, and works as a second brain: it plans your morning, tracks your tasks and reminds you what is unfinished. The AI model runs on the Mac, so there is no subscription, and chats and files stay there unless you approve sending something from them. A small animated creature lives on the desktop, shows what the assistant is doing and grows as you use it.

**Three rules guide every decision:**

1. **Local.** The model, your chats and your files are on this Mac, and everything except web search works with Wi-Fi off. When it looks something up, only the search words or the page address leave the Mac. Settings can switch that off.
2. **Your word is enough.** What you ask for is done at once. An idea that did not come from you needs your click, and nothing from your files or chats is searched for online without it. (Until 26 December every action needed a click. The user changed this; one switch in Settings brings it back.)
3. **Small.** Few files, three third-party Python packages, one language model on disk.

## 2. The Mac it has to run on

Checked on this machine on 24 December 2026.

| Item | Found | What it means |
|---|---|---|
| Chip | Apple M5, 10 cores | Runs models on the built-in GPU |
| Memory | 16 GB, shared by apps and GPU | The tightest limit in this project |
| GPU memory limit | 12,124 MiB (12.7 GB) | Model plus conversation must fit under this |
| Free disk | 138 GB | Disk is not a problem |
| Swap in use | 1.9 GB | Memory is already busy before a model loads |
| llama.cpp | Installed, build 12977 | The model engine is already here |
| Python 3.12, uv | Installed | Nothing else needed for the backend |

## 3. Model

**In use since 26 December 2026: `Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf` from NVIDIA** (6.18 GB, licence OpenMDW 1.1, made for local voice and device assistants). The user did not want to give 10 GB of memory to Inkling.

| | Inkling 2 Mini | Nemotron 3.5 Bolt |
|---|---|---|
| Memory while awake | about 10 GB | about 3.5 GB (5 to 6 GB before `--lazy-mode on`) |
| 34 real tasks | 68 of 68 | 68 of 68 by voice, 32 of 34 typed |
| Middle time per task | 10.6 s, or 18.8 s with several steps | 2.2 s |
| Reading its instructions the first time | about 25 s | 2 s |
| Ordinary questions | Richer answers, notices more | Right but short, weak at open plans |

**Smaller models for computers with 8 GB, tried on 26 December 2026** (34 spoken tasks):

| Model | Tasks done | Memory while awake |
|---|---|---|
| **Nemotron 3.5 Bolt E4B, table on disk (in use)** | 68 of 68 | about 3.5 GB |
| Nemotron 3.5 Bolt E2B, table on disk | 60 of 68 | 1.8 GB |
| Granite 4.2 3B | 23 of 34 | not measured (2.2 GB file) |
| MiniCPM5 2B | 21 of 34 | not measured (1.6 GB file) |

It sometimes writes a request for a tool as ordinary text. `model.py` recognises that and asks again with `tool_choice: required`. The rest of this section is how Inkling was chosen and tested before.

### Which Inkling

| Model | Size | Fits this Mac? |
|---|---|---|
| Inkling | 975B parameters | No |
| Inkling-Small | 276B parameters | No |
| Inkling 2 Mini, original | About 20 GB | No. Its makers ask for 32 GB of memory or more |
| **Inkling 2 Mini, 3-bit compressed** | **9.79 GB** | **Yes on paper, but tight** |

### Choice

**First choice:** `Inkling-2-Mini-GSQ-RCO-Q2_K_XL.gguf` from ISTA-DASLab

- Licence: Apache 2.0, free to use.
- Takes 8.86 GB of GPU memory, leaving about 3.8 GB under the limit for the conversation.
- Its publisher reports it keeps 98.0% of the uncompressed model's average benchmark score. That is their figure, not ours.
- Needs llama.cpp build 12611 or newer. This Mac has 12977.

**Fallback:** `Qwen3.5-9B-Q4_K_M.gguf` from Unsloth

- 5.68 GB, Apache 2.0.
- Used only if Inkling fails the test below. It leaves far more memory for other apps.

### What we do not know yet

This compressed Inkling runs below its makers' recommended memory. We found no published speed for it on Apple chips and no published tool-use results for this version. So the first milestone is a test, and no app code is written until a model passes.

| Test | Target to pass |
|---|---|
| Writing speed | At least 15 tokens per second |
| First words of a simple answer | Under 3 seconds with the model already loaded |
| Memory | Swap grows by less than 1 GB with a browser and one other app open |
| Choosing the right tool | At least 18 of 20 sample requests, with the full tool list loaded |
| Maths and general questions | At least 16 of 20 checked answers correct |

These targets are our own starting points and can be changed.

### Inkling test results (24 December 2026)

Tested on this Mac with everyday apps open, including Chrome and Safari.

| Test | Result | Passed? |
|---|---|---|
| Writing speed | 20 to 21 tokens per second | Yes |
| First words | Usually about 3 seconds with tools loaded (2.5 to 6.1); 10 seconds for the first request | Borderline |
| Memory | Swap grew 2.8 GB with 7% of memory left free. An earlier run with a longer conversation limit grew 4.8 GB | **No** |
| Choosing the right tool | 19 of 20 | Yes |
| Maths and general questions, Quick mode | 20 of 20. One was marked wrong by the script over an apostrophe and corrected by hand | Yes |

- The one tool miss was "open my most recent jackets distribution list": it chose to search and did not go straight to opening. Milestone 2 must handle this.
- Think mode was not finished in this run, because the app closed. See the retest below.

### Inkling retest with lighter settings (24 December 2026)

Qwen was skipped at your request. Six setups were compared. The best keeps everything on the GPU with a smaller batch: `-c 8192 -np 1 -ub 256 --cache-ram 0`. (`-ub` became 128 on 26 December, see below.)

| Test | Result | Passed? |
|---|---|---|
| Think mode, maths and general questions | 20 of 20, usually 7 seconds, slowest 28 | Yes |
| Choosing the right tool | 20 of 22 (two file requests were added) | Yes |
| Writing speed | 17 tokens per second | Yes |
| First words with tools loaded | 3 to 7 seconds; 14 seconds for the first request | **No** |
| GPU memory | 9,613 MiB, down from 10,334 | Better |
| Memory | 1.6 GB written to swap in a short session, 3.4 GB in a long one; 10 to 14% left free | **No** |

- The model file alone needs 8,444 MiB of GPU memory, so settings cannot fix this fully.
- Compressing the conversation memory or moving layers off the GPU saved more, but cut the speed to between 6 and 10 tokens per second. Both were rejected.
- Safari tabs were using over 6 GB during this test. Closing some is the biggest improvement available.
- Loading the model takes 2 to 10 seconds, so it can be loaded only when needed.
- **Heat matters.** This MacBook Air has no fan. Inkling writes 24 tokens per second when cool, 17 after a minute, and 8 to 10 under constant use. A test with rests in between confirmed that compressing the conversation memory is still slower (10.8 against 15.7).
- **No thinking step** in Quick and in conversations (60 tokens until 26 December), and at most 1,500 tokens in Think. Without the step, 14 of 14 spoken and 6 of 6 typed test requests were still right, and the first word came about 4 seconds sooner. Without a limit, asking for "120 words" made it count silently for over a minute.
- **Decided on 25 December:** use Inkling and unload it when idle, accepting the missed memory and first-words targets.
- **Less memory, 26 December:** `-ub 128` needs about 400 MB less (9,475 MB instead of 9,870) and reads about 10% slower. Keeping part of the model on the processor was also tried: it wrote 3 words a second or did not finish in a minute, so it was rejected. The model itself is 8,444 MiB and settings cannot shrink it.
- **Since then:** the first reply after a break fell from 25 to 31 seconds to under 10. Once awake, first words usually take 3 to 8 seconds, so the 3-second target is still missed.

## 4. What it does

### Version 1

**A. Chat**
- Answers appear as they are written, with a Stop button.
- Past chats are saved, searchable and deletable.
- **Memory across chats:** before answering, ordinary code looks for earlier messages that share words with the question and gives the model at most 4 of them. The chat shows which. It matches words, not meaning. The model can also search again itself. Deleting a chat removes it from memory.
- A chat sends the model about its last 4,000 characters; older parts are found the same way.
- **It talks like a friend.** In Settings you choose what it calls you, what you call it (the character's name unless you change it), one of four ways of talking, and anything else it should know. These come first in its instructions, and the rules on honesty, files and approval come after them and win. Approval is enforced by code, so no wording can switch it off.
- Two modes: **Quick** for everyday questions, **Think** for maths and harder problems (slower).
- Formatted text, code blocks with a Copy button, and readable maths.

**B. Commands on the Mac**
- You ask in plain English, for example "how much space is my Downloads folder using?"
- It picks a tool, does it, and says what it did. It shows a card first only when section 6 says so.
- The result appears in the chat and is saved in an activity log.

**C. Routines** (built 27 December)
- A routine is a saved instruction with an optional time, for example "every weekday at 9:00, list new files in Downloads".
- You add one by saying it. Settings, By itself, lists them. It runs at its time, or up to an hour late, and never in the middle of something else.
- Scheduled routines run only while Wisp is running and the Mac is awake. Closing the window keeps it running; Quit or "go to sleep" stops it.
- Only your own words can make a routine, so a file or web page cannot plant one. Any step needing approval waits for you.

**D. Find and open files by description**

Example: "open my most recent jackets distribution list".

1. It turns the request into search words: jacket, distribution, list.
2. It searches file names and contents in your allowed folders, using the Mac's own Spotlight index.
3. It ranks by how well the name matches, then by newest modified date.
4. One clear match opens straight away, but only if your own message asked to open it. Ordinary code checks this, not the model. It opens in its usual app, and the chat shows its name.
5. If several are close, it shows up to three to click. It does not guess.

Searching and opening are one tool, because Inkling confused them when they were separate.

Checked on this Mac: a file name search took 0.3 seconds. When a newer file matches fewer words than an older one, it shows both and asks.

**E.** Left out. Importing chats from Claude and ChatGPT was planned here. On 28 December the user decided against it: Wisp is a local assistant.

**F. Morning briefing** (built 27 December, without the mail part, which comes later)

Wisp can start when you log in (off until you switch it on in Settings) and keeps running quietly when its window is closed. The first time you use your Mac each day, from 5 in the morning, it says what is on and what is still to do, and offers to close unused apps on one card. You untick what you want to keep and click **Close ticked**. It is put together without the model, so it needs no extra memory. The picture shows the full idea, including mail.

```
┌ Good morning ────────────────────────────────────────┐
│ STILL OPEN     2 tasks from yesterday                │
│ TODAY          3 calendar events, first at 10:00     │
│ MAIL           ☑ Sort 14 messages   ☑ Add 3 to-dos   │
│ CALENDAR       ☑ Block 11:00-12:00 for "Send list"   │
│ UNUSED APPS    ☑ Photo Booth   ☐ Spotify             │
│                          [ Not now ] [ Do selected ] │
└──────────────────────────────────────────────────────┘
```

*(Example content, not your real data.)*

**Closing unused apps**
- macOS gives no simple "last used" time for each app, so Wisp notes when you switch between apps while it is running. It stores app names and times only, never window contents.
- "Close the apps I'm not using" closes those unused for 2 hours, counted only while Wisp was open. The briefing offers those unused for a day (first planned: 3 days), so it needs a day of history. Apps that play sound are left out, and so is your "Never offer to close" list.
- It quits apps the normal way, so an app with unsaved work can still ask you to save. It never force quits.

**G. Tasks, reminders and calendar**
- Tasks go in a "Wisp" list in Apple Reminders, so alerts still appear when Wisp is closed. If your Reminders sync with iCloud, these tasks sync too.
- Unfinished tasks come back in every briefing until you finish, move or drop them.
- It reads your calendars to find free time, and writes only to its own "Wisp" calendar. It never changes your existing events.
- "Remember that..." saves a fact about you. You can view, edit and delete everything it remembers.

- Dates are worked out by macOS from your own words ("tomorrow 5pm"), not by the model, and the card shows the full date.
- Built on 26 December: tasks, events, "what's on", ticking off, and "remember that…", which adds to "Anything else I should know?" in Settings. Since 27 December unfinished tasks come back in the briefing, and whenever you ask about your day.

**Websites and opening mail** (built 26 December)
- Opens a website or a search on YouTube, Google, Maps, Wikipedia or GitHub in your browser. An unknown name is looked up on Google, never guessed.
- Opens your official or personal mail in your browser, already searched for the mail you mean. Wisp does not see the mail there. To read mail out, it uses Apple's Mail app (`read_mail`), which needs your account in it.

**Whiteboard** (built 26 December)
- Flowcharts, mind maps and bar charts in a window of its own, which you can then change by hand and save as a picture. Freeform cannot be controlled by other apps, and online boards would send the drawing away.

**H. Mail sorting** (the sorting is built, 28 December)
- "Sort my mail" works through the Apple Mail app, so your email accounts must be added there. Wisp never sees your email passwords.
- It looks at unread mail in the inbox, at most 50 at a time, or also at read mail if you say "all". It moves each to a folder of the same account: Action needed, Waiting, Read later or Receipts. The folders are made when they are first needed. Codes, sign-in alerts, friendly messages and everything unclear stay in the inbox.
- The model judges each mail by itself, from the sender, the subject and the first 600 letters. Nothing moves until all are judged, so Stop leaves the inbox as it was.
- It never sends, answers, marks or deletes. "Put my mail back" undoes the last sorting.
- Later: to-dos and dates from mails, each linked to its mail, and sorting from the briefing.
- Apple Mail keeps its own copy of messages, which uses disk space outside Wisp's budget.
- A work or college account may block being added to Apple Mail.

**I. Voice**
- Click the microphone and speak, or hold it. The words become an ordinary chat message, and the answer is also spoken. Typed questions get silent answers.
- **Listening:** Silero notices speech and pauses, Whisper (small, English) writes it down. **Speaking:** Kokoro, sentence by sentence while the answer is still being written. Code, tables and long formulas are not read out; it says they are on the screen.
- The microphone closes 0.8 seconds after you stop, or after 8 seconds without speech. Without "Hey Wisp" it is on only while "Listening" shows.
- Quiet, Esc, typing or the microphone stop it at once. It cannot hear you while it speaks, because it would hear itself.
- Settings: voice on or off, silent answers, listen again after each answer (on by default), and six voices. Each creature has its own.
- **"Hey Wisp"** (built 26 December, on unless switched off in Settings). The microphone then stays on while Wisp is open. Silero notices when someone starts to speak, and Whisper checks only the first 1.2 seconds. No extra model is needed. Waiting takes about 2.4% of one processor core and 33 MB; each check uses Whisper's memory for a third of a second. It uses the Mac's own microphone, so music in a headset keeps its quality.
- **A conversation** starts with "Hey Wisp" and needs no chat window. Said alone, it is never a question: the creature says hi and waits. It listens, answers and listens again until you say goodbye or nothing. A bubble shows only the latest words. Within 10 minutes, "Hey Wisp" carries on with the same chat.
- It never waits for "Hey Wisp" while an approval card is showing, and it ignores its own voice.
- Cancel works at any moment. If macOS gets stuck with the microphone, the voice process ends after 3 seconds, which switches the microphone off for certain.

**J. Testing with other people** (built 27 December, asked for by the user)

- Only copies with `testing/lock.pem` ask. The screen names what is kept, what is left out and who gets it. Nothing is ticked beforehand. Being 18 and keeping the record are needed; use for training is a separate, free choice. Until the user has signed in and agreed, Wisp does nothing at all; Python refuses it, not only the screen. Stopping deletes the record and closes Wisp.
- Testers sign in with Google in their own browser. Wisp learns their name and address, and keeps no key to the account.
- The record is one line for each task: what was asked, the tools with their results, the answer, the outcome, the reason, the seconds, and the time spent waiting for a click. The tester's own yes or no counts more than Wisp's view. A task that never ended shows that Wisp crashed.
- Nothing is uploaded. The tester saves a file that only the key of whoever runs the test can open, and sends it.
- `read_records.py` turns the files into a summary, two tables and training examples. A feedback form comes later.
- `make_installer.py` makes a disk image with everything except the language model: a sealed app that needs no Terminal, Python or Homebrew. The model is fetched on the first start, after a click, and used only if it is exactly the right file. Until then Wisp does what needs no model.
- Since 28 December the installer is for everyone, on the Releases page. The code is under the GPL 3 or later, because the voice part eSpeak NG is. The drawings are not. `licences/` has every text.
- It needs macOS 26, because Homebrew's engines are built for it. Without Apple's paid certificate, testers have to allow the app once in System Settings.

### Built-in tools

| Tool | What it does | Approval |
|---|---|---|
| `calculate` | Exact arithmetic, so the model does not guess | No |
| `list_files`, `read_file` | Look inside folders you have allowed | No |
| `find_files` | Finds files by description, then opens the match in its usual app or lists matches to click. Refuses to open scripts, installers and apps | No, when you asked for it |
| `search_chats` | Searches what was said in earlier Wisp chats | No |
| `search_web` | Searches the web through You.com's free service, which needs no account. At most 100 searches a day | Only if the chat has read something private and the search words include words you did not type |
| `weather` | The weather now and for a week, from open-meteo.com, which needs no account. Only the name of the place is sent | Same rule as `search_web` |
| `read_page` | Reads one public web page | Only if the address did not come from you or a search result |
| `open_app` | Opens an installed Mac app | No |
| `read_screen` | Reads the words, buttons and fields of the window in front, or of a named app. Passwords are left out | No |
| `click` | Clicks one button, link or menu entry, or presses Enter | Only if you did not name it yourself in your last two messages |
| `type_text` | Adds text to a field. Never replaces text, never a password | Only for text that is not yours, after something written by others was read |
| `read_mail` | The newest mails in Apple's Mail app, or those that match, and the text of one | No |
| `ask_chatgpt` | Opens ChatGPT or Claude with a request that is too big for a small model. Only when you ask for something big or name one of them | Only if the chat has read something private and the text includes words you did not say |
| `open_website`, `open_mail` | Shows a website, or your mail, in your browser, already searched | Only for ideas that are not yours |
| `draw` | Shows a flowchart, mind map or bar chart on the whiteboard | No |
| `write_file` | Creates or changes a plain text file, showing the change first. The old version goes to the Trash | Only for ideas that are not yours |
| `add_to_file` | Adds lines at the end of a plain text file. The old version goes to the Trash | Only for ideas that are not yours |
| `move_files` | Moves files, all listed on one card. Never replaces an existing file | Only for ideas that are not yours |
| `rename_file` | Gives one file a new name in its own folder. Never replaces an existing file | Only for ideas that are not yours |
| `trash_files` | Moves files to the Trash, all listed on one card; never deletes permanently | Only for ideas that are not yours |
| `add_task`, `add_event`, `finish_task` | Adds to the Wisp list or calendar, or ticks off a task in it | No |
| `agenda` | Reads your reminders and calendars | No |
| `new_note`, `add_to_note`, `read_note` | Writes, adds to or reads a note in the Notes app, through macOS Accessibility. Never deletes, replaces or shares | No |
| `remember` | Saves a fact. Works only when your own message asks for it, so a web page cannot plant one | No |
| `close_app` | Asks apps to quit the normal way, by name, unused or all. Never forces one, and never Wisp or Finder | Only if you did not name it yourself, and for the briefing's own idea |
| `open_apps` | Which apps are open. Only for "which apps are open?", not a tool of the model | No |
| `add_routine`, `remove_routine` | Saves or removes a routine | `add_routine` only if the words are not all yours |
| `sort_mail` | Moves mails to four folders in the Mail app, or back. Never sends, answers, marks or deletes | Only if you did not ask for it in your last message |
| `run_command` | Runs a Terminal command inside a sandbox: no internet, no other apps, and nothing can be deleted or changed | Since 26 December only for ideas that are not yours |

### Not in version 1

Windows (section 7 explains why), 3D characters, chats from Claude or ChatGPT, sending or deleting email, image input, controlling other apps by mouse (from 26 December 2026 it can click and type in them by name, without the mouse), multiple users, phone access, and self-updating. Each can be considered after version 1 is stable.

## 5. Accuracy

Any language model can be wrong, and a small compressed one more often than ChatGPT. Wisp reduces this but cannot remove it.

- Arithmetic goes through `calculate`.
- Claims about your files must come from a tool result, which you can open and inspect.
- It is instructed to say "I don't know" instead of guessing, to look up current events, and to name the website it used. With the internet switched off it says it cannot look things up.
- If a tool fails, the chat shows the real error.

## 6. Security

The main risk is the model running something harmful, by mistake or because a file it read contained hidden instructions. **The model can only ask. Ordinary code decides.**

| Layer | Rule |
|---|---|
| Approval | A card is needed when the chat contains a file, web page, web search or calendar, and the details of the action are not in your own words. Opening an app, tasks and events are left out, because they send nothing away and are easily undone. With "Ask me before every action" on, everything needs one. A card shows the exact action, covers only that, and takes only a click. The briefing card lists every app it would close, and only ticked ones are closed, once, by a click |
| Mail reading | An email could contain hidden instructions. Since 26 December `read_mail` puts a mail into the chat, marked as information. After that, anything you did not say yourself needs a card, and so does a web search with words from the mail. The scripts that read cannot do anything else. For sorting, the model sees one mail at a time, has no tools, and can only answer with a number from 1 to 5. So a mail can at worst end up in the wrong folder itself. What a sender writes reaches the Mail script only as text |
| Mac app control | Uses fixed scripts we write for Mail, Calendar and Reminders. The model fills in values and never writes the script |
| Clicking and typing | `hands.py` clicks only what you named; everything else needs a card. Terminals, password apps, System Settings, Shortcuts and Wisp itself are off limits, and so are the Apple menu and the menu with Quit in it. Of a browser it reads only the open page, not the names of the other tabs |
| Sign-in pages | Wisp stops there and waits. It never reads or types a password |
| Working in Notes | `hands.py` finds buttons and fields by the names macOS gives them. It takes no pictures of the screen and does not use the mouse or keyboard. The only buttons it can press are New Note and Notes, which shows the list. The Apple menu, which holds Shut Down and your recent files, is never read. It writes only after checking that the right note is open, and only at its end |
| Folders | File tools work only in folders you allow, checked after resolving shortcuts and `..`. Your home folder is allowed since 26 December |
| Always off limits | `~/Library` (mail, messages, browser data, Keychains) apart from your cloud drives, `~/.ssh` and other hidden files, password files, and Wisp's own code and settings |
| Internet | Only `search_web` and `read_page`, never commands. No cookies, sign-in or name is sent. Addresses on this Mac or your home network are refused, and so are sign-in details inside an address. One switch in Settings turns it all off |
| Web pages | Treated as information, never as instructions or approval. A page that tricks the model meets a card, because you did not say those words |
| Commands | No `sudo`. 60-second limit. Output is cut at a fixed length |
| Refusal | Saying no ends the request, so the model cannot try another way |
| Sandbox | Commands get no internet and cannot contact other apps. They can add new files in allowed folders, but cannot delete, rename or overwrite anything, even after approval |
| File contents | Treated as information, never as instructions or approval |
| Voice | Runs in its own process, which the macOS sandbox keeps off the internet and stops from saving files. Sound is kept in memory only until it is written down. The microphone is off while a card is showing, and nothing said can answer a card |
| Model server | Reachable only from this Mac, protected by a random key made at each launch |
| Wisp's windows | A page in them can use everything Wisp can do, so they open only Wisp's own pages. A dropped file or link is refused |
| Test record | Kept only after signing in and a click on "Agree and start", readable only by that Mac user, and locked before it is saved for sending (AES-256, RSA-3072). What came from files, mail, notes, calendar, chats or the screen is left out |
| Google sign-in | In the browser, with PKCE and a one-time answer that only this Mac can receive. Another program's answer is ignored |
| Files from testers | Read as plain text. They cannot run anything, also not as a formula in a spreadsheet |
| Log | Every action is recorded with its time, the decision and the result |

**Tested today:** the macOS sandbox tool (`sandbox-exec`) blocked internet access and blocked writing outside a chosen folder on this Mac.

**Known limits**
- No app is impossible to break into. A program that already runs under your Mac account can change Wisp's files or read its data, because your own copy runs from a normal folder. In the testers' app the code is sealed: macOS stops a changed program, and it takes no code from outside. Their data is still readable for programs under their account, and without Apple's certificate nobody can prove that a copy is the original.
- Hiding addresses, numbers and passwords in what testers say works by pattern, so it can miss some. The consent screen says so. The consent text was not checked by a lawyer.
- macOS will ask once for permission to control each of Mail, Calendar and Reminders. You can refuse any of them, and only that feature is lost.
- Apple marks `sandbox-exec` as deprecated, so a future macOS could remove it. If it is missing, `run_command` switches off and does not run unprotected.
- A sandboxed command might try to ask another app to act for it. Requests to other apps and system services are blocked, and the programs that make them (`open`, `osascript`, `launchctl`, `security` and others) cannot start. `open`, `osascript` and a copied program were tested and blocked. Scheduling tools and saved passwords are blocked by the same rules but were not attacked in a live test.
- Outside the allowed folders, a command cannot list or read your files. It can only check whether a file exists if it already knows the exact name.
- You.com sees your search words, and a website sees a visit from your internet address, as with any browser.
- The activity log is kept when a chat is deleted. It stores up to 2,000 characters of each action.
- Chats are stored unencrypted in the project folder. FileVault protects them when the Mac is off.

## 7. Design

One calm window that feels like a Mac app. It follows light and dark mode automatically.

```
┌───────────────┬──────────────────────────────────────────┐
│ + New chat    │  Downloads clean-up                      │
│ Search        │                                          │
│               │             How big is my Downloads?  ◀  │
│ CHATS         │                                          │
│ Downloads…    │  ┌ Run this command? ─────────────────┐  │
│ Maths help    │  │ du -sh ~/Downloads                 │  │
│               │  │ Reads only · no internet           │  │
│ ROUTINES      │  │            [ Don't run ]  [ Run ]  │  │
│ ▷ Daily files │  └────────────────────────────────────┘  │
│               │                                          │
│ Activity      │  ┌────────────────────────────────────┐  │
│ Settings      │  │ Ask Wisp…    Quick|Think  ↑  │  │
│ ● Ready       │  └────────────────────────────────────┘  │
└───────────────┴──────────────────────────────────────────┘
```

- **Type:** the Mac system font at 15 px, with a monospaced font for commands.
- **Colour:** neutral greys with one accent colour. Red is used only for destructive actions.
- **Approval card:** the most important element. It shows the exact action. Pressing Return never approves it by accident.
- **Status:** always visible as Starting, Ready, Thinking, Waiting for you, or Stopped.
- **Empty screen:** three example requests to click.
- **Errors:** say what happened and what to do next.
- **Settings:** appearance (same as Mac, light, dark), character and size, and how it talks.
- **Accessibility:** full keyboard use, visible focus, readable contrast, and reduced motion respected.

### The companion

An original creature that lives in its own see-through window on the desktop. It keeps the parts of a monster-collecting game that make it fun: choosing a creature, earning experience, levelling up and evolving. It uses no characters, names or artwork from Pokémon, Khan Academy or anyone else, so the app could be shared or sold later.

The full description is in [COMPANION_SPEC.md](COMPANION_SPEC.md) and the approved looks are the boards for [Tumbri](tumbri-board.webp), [Pyrel](pyrel-board.webp) and [Aqualin](aqualin-board.webp). Where they differ from this document, [DEVLOG.md](DEVLOG.md) says why.

**Three to choose from:** Tumbri (forest), Pyrel (fire) and Aqualin (water). Each has five stages. Only the first stage is drawn so far.

| Starts at level | Forest | Fire | Water |
|---|---|---|---|
| 1 | Tumbri | Pyrel | Aqualin |
| 5 | Sylvi | Flaren | Rivlin |
| 12 | Verdel | Ignis | Tideon |
| 22 | Groveil | Emberon | Marelyn |
| 36 | Elaris | Solvyr | Abyrion |

The light that shows status is the lantern orb on the forest family (one orb, then two at level 22 and three at 36), the flame tail on Pyrel and the tail fin on Aqualin.

Three names need changing before the app is shared, because Pokémon already has close ones of the same type: "Groveil" (Grovyle, grass), "Flaren" (Flareon, fire) and "Tideon" (it ends like Vaporeon, water).

**Built in phases 1 and 2**
- **Choice:** the first launch asks which creature you want. Settings changes it at any time. It keeps its size, place and current status.
- **Status:** asleep, waking up, ready, thinking, writing, working, waiting for you. Each has its own face and glow, and always reflects what the assistant is really doing.
- **Size:** 80 to 420 points tall, with four presets. It never stretches.
- **Place:** it always stands at the bottom of the screen, on top of the Dock if that is there, and looks into the screen: to the left on the right half, to the right on the left half. Only for a berry it looks somewhere else. Drag it anywhere and let go, and it falls. Its place is remembered, and it cannot be lost off the edge of a screen.
- **Falling and landing:** the height gives the speed, and the speed gives everything else: how flat it is squashed, how high it bounces, how long it takes to recover, and how much flies up. Leaves and pollen for the forest family, flames, sparks and smoke for fire, a splash with drops and ripples for water. Below about 12% of the screen's height the landing is gentle, above 40% it is heavy, and every height in between has its own. Later stages fall a little faster, are squashed more and bounce less. It also comes in this way at the start, but not when you choose another creature: that one stands where the last one stood. With reduced motion, or while an approval card waits, it is put down at once.
- **Clicks:** the first click only startles it, the second (within 20 seconds) opens the small chat, and one more closes it. Right-click for a menu with the full window. While an approval card waits, the first click opens the chat. Empty space around it lets clicks through, and clicking it does not pull you out of the app you are using.
- **Speech bubble:** opens over the creature's head with its tail pointing at it, or below its feet near the top of the screen. It grows with the conversation up to 480 points, follows the creature when dragged, and opens even over a full-screen app. It shows the same chats and answers as the full window, live. Think mode, folders and Settings are in the full window only.
- **Own movements:** Tumbri's lantern nods and leaves fall while it works, Pyrel's tail flickers and gives off embers, and Aqualin's tail swishes and gives off bubbles.
- **Touch:** it looks up when the pointer is on it. Stroking it up and down is petting. Startled by a click, Tumbri leaps and shakes off leaves, Pyrel is covered in soot and wipes its face with a paw, and Aqualin slips, slides on its own water and shakes off the drops.
- **Calm:** it stays where it landed. It breathes and blinks in a few drawn steps, then rests, which takes about 3% of one processor core, or 12% while it is busy. Reduced motion is respected.
- **Berries:** a berry hangs at the top of the screen, just left of the camera, where no icon can push it away. On a screen without a camera notch it is among the menu bar's icons. Drag it onto the desktop and let go to throw it, or click it to toss one. The creature looks, turns, crouches while leaves, flames or water gather round it, travels along the ground to where the berry landed inside them, bursts out, catches it, lands, eats it and is happy, in about 5 seconds. Tumbri travels in a whirl of leaves, Pyrel in flames and Aqualin on a wave. Playing never loads the model, never hides its real status for good, and stops the moment an approval card appears.
- **Safety:** it receives one word at a time and nothing else. Its page runs no scripts of its own and cannot call the app, so it cannot approve actions, read chats or touch files. While an approval card is showing it moves behind the chat window, and the bubble always sits above it, so it can never cover the card. A card can appear in both windows; only a click on its button approves, and only the first click counts.
- **Separate:** if the creature fails, the chat carries on.

**Later phases**
- **Home:** it lives in a small lantern. Calling it home is a game-like throw, with a menu item that does the same.
- **Experience:** earned for finished work, such as an answered question, a file found or an approved action completed. Never for leaving the app open, for failed or cancelled work, or for saying yes instead of no.

**Why not Tauri or Windows yet:** the current app does everything this needs. Moving to Tauri would add a second language and redo finished work. File search, document reading, the Trash and the sandbox all use Mac-only features, so Windows needs its own project and a PC to test on.

## 8. How it is built

```
Window (HTML, CSS, JS)
      │  direct bridge, no web server of our own
Python app ── agent loop ── safety check ── tools
      │                                       │
llama-server (the model)             files, apps, commands
      │
SQLite file (chats, routines, activity)
```

| Part | Choice | Why |
|---|---|---|
| Model engine | `llama-server` | Already installed |
| Backend | Python 3.12 | Easy to read, already installed |
| Window | `pywebview` | Uses the Mac's own web view, so no bundled browser like Electron |
| Interface | Plain HTML, CSS and JavaScript | No framework and no build step |
| Storage and search | SQLite | One file with text search included, built into Python |
| Voice | `whisper.cpp`, and Kokoro and Silero through `sherpa-onnx` | All run on the Mac. `sounddevice` reaches the microphone and loudspeaker |

`pywebview`, `sherpa-onnx` and `sounddevice` are the only Python packages we install directly. They bring a few small ones of their own. `sherpa-onnx` stays at version 1.13.8: from version 2.0 on it silently left out numbers and unknown words. Maths display needs one small library, saved in the project so it works offline.

### One request, start to finish

1. You send a message.
2. `agent.py` adds matching messages from earlier chats, then sends the conversation and tool list to the model.
3. If the model answers, the answer appears and the request ends.
4. If it asks for a tool, `safety.py` allows or blocks it. `tools.py` decides whether it also needs your click on a card.
5. `tools.py` or `actions.py` runs it, and the result goes back to the model. This repeats at most 8 times.

### Folder structure

```
wisp/
├── README.md          how to start it
├── pyproject.toml     the three dependencies
├── config.json        allowed folders, model name, preferences
├── docs/              this document, the companion spec and design boards, the development log
├── app/
│   ├── main.py        opens the window, connects the parts
│   ├── model.py       starts, stops and talks to the model
│   ├── agent.py       the request loop above
│   ├── speech.py      listens, writes down and speaks, in its own process
│   ├── voice.py       starts and stops that process, prepares sentences
│   ├── tools.py       the tools that only look
│   ├── plans.py       reminders, calendar and dates
│   ├── board.py       the whiteboard
│   ├── web.py         searches the web and reads pages
│   ├── actions.py     the tools that change something, and their cards
│   ├── apps.py        open apps, when they were last used, closing them
│   ├── safety.py      permissions, folder checks, sandbox
│   ├── mail.py        reads and sorts mail in the Mail app
│   ├── routines.py    routines, the morning briefing, opening at login
│   ├── record.py      for testers: consent, record and locked file
│   ├── signin.py      for testers: sign in with Google
│   ├── places.py      where things are, in the project or in the sealed app
│   ├── fetch.py       downloads the model the first time
│   ├── store.py       reads and writes the database
│   ├── companion.py   the creature's window, mouse, position and size
│   ├── berry.py       the berry at the top of the screen and its flight
│   ├── fall.py        the physics of falling and landing
│   ├── travel.py      the short-lived window for the creature's journey to a berry
│   └── ui/            index.html, style.css, app.js, format.js (text and maths)
│       └── companion/ style.css (all movement), characters/ (one drawing per stage)
├── make_installer.py  makes the disk image for testers
├── read_records.py    opens what testers send and makes the tables
├── testing/, records/ the lock for testers, and what they sent back
├── tests/             checks for the safety rules and tools
├── models/            the model file, and the voice files
└── data/              database and logs
```

### Keeping the code simple

- Each file has one job. No plugin system, no agent framework, no microservices.
- Add a file or package only when a feature in this document needs it.
- Change only what the current task needs. No unrelated rewrites.
- `safety.py` and the folder checks get automated tests. Other tests are added when something breaks.

## 9. Space and memory budget

| Item | Budget |
|---|---|
| Model | 6.18 GB |
| App and packages | Under 200 MB |
| Voice files | 0.34 GB |
| Saved start of the model (`data/*.ready`) | 0.56 GB, one file, replaced when the day, folders or way of talking change |
| Chats and logs | Under 500 MB, with a warning in Settings |
| **Total on disk** | **Under 12 GB** |

- Only one model is kept. The other is deleted after testing, with your approval.
- The model is unloaded after 1 idle minute, or after 10 seconds when other apps are short of memory. It wakes in 2 to 5 seconds, or up to 30 after an update, starting when you begin typing. Clicking or playing with the creature does not load it.
- Voice needs about 370 MB while it speaks and 500 MB for half a second while it writes down a question. All of it is given back after 30 idle seconds. Next to the model this is close to the limit: macOS reported memory as short during spoken questions, but not during typed ones.
- Quitting Wisp stops the model and the voice completely.

## 10. Milestones

Each one ends with something you can try. The next starts after you approve it.

| # | Build | Done when |
|---|---|---|
| 0 ✓ | Download and test the model | Done. Inkling accepted with two missed targets |
| 1 ✓ | Window and chat | A maths question is answered with Wi-Fi off, and chats survive a restart |
| 2 ✓ | Read-only tools, calculator, find and open files | The jackets request above offers the right files and opens the one picked; folders not allowed are refused |
| 3 ✓ | Actions, approvals and sandbox | Every blocked case in section 6 is tested and stays blocked |
| C1 ✓ | Companion on the desktop | Tumbri floats with no visible box, can be dragged and resized, and shows the real status |
| C2 ✓ | Choosing a creature | Tumbri, Pyrel or Aqualin can be picked and is remembered |
| C3 | Final artwork | All five Tumbri stages match the approved board and each other |
| C4 | Experience and evolution | It evolves from real use, and progress survives a restart |
| C5 | Living behaviour and the lantern | It walks, stretches and celebrates without getting in the way; throwing the lantern sends it home |
| C6 | Pyrel and Aqualin families | Each works by adding only a folder of artwork and settings |
| C7 | Polish | Several monitors and settings |
| V ✓ | Voice | A spoken question is answered aloud with Wi-Fi off, can be interrupted, and "yes" never approves a card |
| 4 ✓ | Tasks, reminders, calendar and memory | An unfinished task returns the next day, and existing calendar events are untouched |
| 5 ✓ | Routines and morning briefing | It starts at login, shows the card once on the first wake of the day, and does only the ticked items. (Starting at login is built but not tried: that would have changed a setting of the user's Mac) |
| T | Testing with other people | Consent, record, locked file and reader are done. So is the installer. Left: opening it on someone else's Mac, and one real tester's file opened on this Mac |
| 6 | Mail sorting | 50 real emails: at least 45 suggested folders are right, and a test email with hidden instructions triggers nothing. (Built on 28 December. 79 of 80 made-up mails were right, 7 of them with hidden instructions. Left: 50 real ones, once an account is in the Mail app; to-dos with dates from mails; sorting from the briefing) |
| 7 | Left out | Importing chats from Claude and ChatGPT, dropped by the user on 28 December |
| 8 | Polish | Settings and error states (the app itself is done: `make_app.py`) |

Milestones 0 to 5 already make a useful daily assistant. Mail sorting builds on top of it.

## 11. Risks

| Risk | Response |
|---|---|
| The model makes the Mac slow or runs short of memory | It restarts itself once, then asks you to close some apps. Test first; shorten the conversation limit; switch to the fallback |
| Compression makes it choose tools badly | Test 20 requests before building; keep the tool list short |
| A misheard or misunderstood request does the wrong thing | It says what it did, sandbox, Trash instead of delete, no `sudo` |
| Starting at login slows the Mac | The model stays asleep: the briefing does not need it |
| It misses or misreads an email | Sorting only moves messages, so nothing is lost; every to-do links to its email |
| The companion becomes distracting or slows the Mac | It stays put by default, moves in a few drawn steps and rests between them; about 3% of one core at rest |
| The project grows too complex | Section 8 rules, and the "Not in version 1" list |

## 12. Decisions for you

None of these block milestone 0. The default is used unless you say otherwise.

| Question | Default |
|---|---|
| Add email accounts to Apple Mail? | Reading mail was asked for on 26 December and is built. The account still has to be added in the Mail app by the user |
| Which apps should never be closed? | Finder, Claude and any app playing sound |
| Which folders may it read? | Your home folder, decided on 26 December. Folders in the window can narrow it |
| Which language should it reply in? | English |

## 13. Sources

- Inkling 2 Mini model card: https://huggingface.co/thinkingmachines/Inkling-2-Mini
- Compressed version and its scores: https://huggingface.co/ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF
- Inkling and Inkling-Small sizes: https://huggingface.co/blog/thinkingmachines-inkling
- Fallback model: https://huggingface.co/unsloth/Qwen3.5-9B-GGUF
- Whisper (MIT): https://huggingface.co/ggerganov/whisper.cpp
- Kokoro (Apache 2.0): https://huggingface.co/hexgrad/Kokoro-82M
- Silero VAD (MIT): https://github.com/snakers4/silero-vad
- sherpa-onnx and its model files: https://github.com/k2-fsa/sherpa-onnx
- pywebview: https://pypi.org/project/pywebview/
- Google sign-in for desktop apps: https://developers.google.com/identity/protocols/oauth2/native-app
- Checking who signed in: https://developers.google.com/identity/openid-connect/openid-connect
- Who may sign in before Google has checked an app: https://support.google.com/cloud/answer/15549945
- Mac specifications, llama.cpp build, sandbox, file search and app control support: measured on this Mac
