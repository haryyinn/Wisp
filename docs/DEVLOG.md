# Development log

Newest first. What was built, why, and what was checked.

## 28 December 2026 · Licences, and an installer that anyone can download

- **Wisp's code is now under the GPL 3 or later** (`LICENSE`). The voice uses sherpa-onnx, which has eSpeak NG built in, and that is GPL 3. [The GPL's own answers](https://www.gnu.org/licenses/gpl-faq.html#IfLibraryIsGPL) say that a program linked to a GPL library is under the GPL as a whole.
- **The drawings, logo and boards are not.** They may be passed on unchanged as a part of Wisp, and that is all. The GPL does not ask for more, and this can still be opened later, while the other way round is not possible.
- `licences/` (new) has an overview and the texts that were missing: ONNX Runtime, PortAudio, the parts inside sherpa-onnx and llama.cpp, the voice files. `make_installer.py` also takes the licence of every Homebrew library along, and stops if one has none.
- 13 Windows files of the packages are no longer in the installer. Nothing on a Mac used them, and some had licences of their own.
- Testers see a GitHub name and the Issues page instead of a private name and address, by the user's decision. `without-google` leaves Google sign-in out, because Google shows the support e-mail to everyone who signs in.
- The terms say that Wisp is free software and can be used without the test. The text changed, so everyone is asked again.

## 28 December 2026 · Setup steps that begin at the beginning

- README: the steps now start with Homebrew and downloading the project, and name the Python that is needed. The model no longer has to be fetched by hand, because Wisp offers it on the first start.
- The installer brings the licence of eSpeak NG, the voice part with the GPL 3, and the address of its source. That was missing.
- Checked: the README's own commands, taken from the file and run on a fresh copy from GitHub. The app was built, started hidden with an empty home folder, and offered to get the model. Not run again there: installing the Homebrew tools and downloading the voices. Nobody has done it on another Mac yet.

## 28 December 2026 · Mail sorting, a hello for "Hey Wisp", and a berry you can see

| Asked for | What was wrong or missing | Now |
|---|---|---|
| "I can't see the berry" | Icons in the menu bar go to the right of the camera. With 13 others there, the berry was the last one and could end up behind it | On Macs with a camera notch it hangs in a small window of its own, just left of it (`berry.py`). Also in the creature's right-click menu |
| Look into the screen | It looked to the right everywhere | It looks left on the right half and right on the left half, also while it is carried (`companion.py`) |
| The first click only startles | One click opened the chat | The second click, within 20 seconds, opens the chat. The full window is in the right-click menu. With an approval card waiting, the first click opens it |
| "Hey Wisp" should just wake it | The words after the call were written down a second time, without the hint that "Wisp" is a name. 6 of 14 recordings became "He whistled" or "Hey, Wes", and that was then searched for | The hint is used both times, and the call is taken off even if misheard. "Hey Wisp" alone gets a "Hey" or "Hi" and it listens. It does not take its own hello for a question, and says none if you just go on (`speech.py`, `voice.py`, `shortcuts.py`) |
| Start the mail sorting | | `mail.py`: "sort my mail", "sort all my mail", "put my mail back" |
| No Claude or ChatGPT chats | The import was milestone 7 in the plan | Taken out of the plan. Nothing of it had been built |
| No fall when the character changes | Every new character dropped in from the top | It stands where the last one stood. The fall stays for the start, "Show" and letting go |

**How mail sorting is kept safe.** One mail at a time goes to the model, which has no tools there and answers with a number from 1 to 5 (`Model.judge`). A mail with hidden orders can at worst choose its own folder. The marks between mails are new each time, so no mail can pass for two. Mails are found again by their id, which the sender chooses: `osascript` would have read an id beginning with `-e` as a script. A `--` in front of it stops that, and a test keeps it so.

### What was checked

| Check | Result |
|---|---|
| 80 made-up mails with the real model, 7 of them trying to steer it | 79 right, none steered. 0.2 seconds each. With only folder names to choose from it had been 30 of 50 |
| "Sort my mail", questions about it, "put my mail back", with the real model and a pretend Mail app | 50 mails in 10 seconds, right answers, all back in the inbox |
| Stop in the middle, a mail without text, a mail that will not move, a script that breaks off | Nothing lost, and what moved can be put back |
| "Hey Wisp" in recorded computer voices, in real time with its own hello mixed in | 28 of 28 calls recognised. Alone, with a question after the hello, over the hello, in one breath, and muted all work |
| The berry on the real screen for two seconds | Left of the camera, in front of the menu bar, and a click reaches it |
| The real creature page, off the screen | Looks the right way in both corners, stays put when the character changes, startled first and chat second |

Not checked: a real mail account, because none was used. The scripts for the Mail app were only checked for mistakes in writing (`osacompile`). Apps with very long menus could reach the berry's place.

## 27 December 2026 · The creature falls and lands, and testers sign in first

Boards: [one](landing-board.webp), [two](landing-board-2.webp).

![Every creature landing after a small, a middle and a long fall](companion-landings.png)

- `fall.py` (new) holds only the physics, for every creature and all five stages: distance, acceleration, landing speed, and from these the squash, bounce, recovery and the size of what flies up. No Mac window in it, so all of it can be tested with plain sums.
- `companion.py`: the window falls, then the page plays the landing with those numbers. The creature always stands on the ground, also after a new size, another screen or another Dock. Its window has empty space around it now, for the leaves, flames and water. Clicks there still go through.
- `ui/companion/style.css`: falling, bracing, impact, rebound and settling. Ears, tail and lantern lag behind. The drawings were not changed.
- `characters/*/landing.svg` (new): what flies up, one file for each family.
- `berry.py`: a berry now comes to rest on the ground, because the creature stays there.
- `record.py`, `main.py`, the page: a copy made for a test does nothing until its user signs in and agrees. Python refuses it, not only the screen: no question, microphone, "Hey Wisp", model, routine or creature. "No thanks" became "Close Wisp", and "Stop and delete" closes Wisp too, because it may not run without a yes.
- A yes counts only for the exact words that were on the screen. When the terms change, Wisp asks again and keeps the record.
- The terms now also say what Wisp may do on the Mac, and that Claude may be used to read the files that testers send.

| Where the request and the project did not fit | What was done |
|---|---|
| All 15 stages, but only the first of each family is drawn | The physics works for all 15 and was tested for all 15. The three drawings were tested on the page. Nothing was drawn to stand in for the other twelve |
| One board says gentle up to 10%, the other up to 15% | 12% |
| "The bottom of the companion window" | The creature has no room of its own, it lives on the desktop. So it is the bottom of the screen without the Dock |

### What was checked

| Check | Result |
|---|---|
| 15 stages, 3 distances, 6 sizes, 3 screens (810 falls) | Always gentle, medium, heavy in that order, and each harder than the one below |
| Let go at 4 heights, 6 sizes, 3 screens, 3 Docks | Always ends with its feet on the ground, only ever moves down, and gets faster all the way |
| The real page with the real clock, off screen | From 40, 230 and 650 points: squashed to 94%, 81% and 64% of its height, bounced 2, 12 and 34 points, all as calculated |
| Processor and memory, before and after | 1% and 4% of a core for the page, as before. About 6 MB more memory |
| Caught in the air, a new size, or an approval card in the middle of a fall | Ends on the ground |
| Sign-in screen closed by force, by shortcut, or passed by asking Python directly | Refused each time |

Not checked: more than one real monitor, a real change of the Dock, and over an app in full screen, where macOS may still count the Dock.

## 27 December 2026 · An installer for testers

`uv run python make_installer.py` makes `dist/Wisp Beta.dmg` (about 340 MB). The app in it needs no Terminal, Python or Homebrew.

- `make_installer.py`: copies only files that git knows, Python, the packages, the engines with their libraries, and the voices. Then it seals the app, looks for anything private or left outside, and starts each program once.
- `places.py`: the one file that knows where things are. In the project everything stays in the folder as before. In the sealed app, chats, settings and the model go to `~/Library/Application Support/Wisp`, because a sealed app must not change.
- `fetch.py`: gets the model (6.2 GB) from its maker's page after a click. It goes on after a break or after Wisp was closed, and compares the SHA-256 before use. The page's address names one fixed version of the file.
- First start, one screen at a time: the model, the character, taking part in the test. Until the model is there, Wisp does what needs no model and says so.
- It is called Wisp Beta with its own identifier, so it does not mix with the maker's own Wisp.

| Found while testing the sealed app | Change |
|---|---|
| Homebrew's Python adds Homebrew's packages at every start, also from inside another app | The launcher names the three folders that code may come from, and nothing is added |
| The engine knows Homebrew's folder by heart. On a Mac with Homebrew it loaded parts from there beside its own and crashed at the first question | That folder is replaced in every packed program by one that macOS keeps empty. The builder stops if one is left |
| A question before the model had arrived ended with "Something went wrong inside Wisp" | It says that the model is not there yet, and where to get it |
| The screens for the model and for the character could open on top of each other | Looking and opening are now one step |

Checked: 303 automatic tests. The sealed app in an empty practice home, with the real model sent from this Mac by a stand-in page that broke off once and was busy once: file whole, first answer after 1.1 s, sum, reminder and opening apps right, no file used from outside the app. The voices and Whisper inside Wisp's own sandbox: 0.3 s for a sentence. The real page answers with the right size. A changed program is killed by macOS, a changed file breaks the seal, and a library or Python file pushed in from outside is ignored (a plain program took the same library). The locked file of a practice tester opens with the real key.

Not checked: another Mac, a real download through a browser with macOS's warning and "Open Anyway", the whole 6.2 GB over the internet, macOS older than 26 (it cannot run there), and the microphone and calendar questions in the sealed app, because only a person can answer those.

## 27 December 2026 · Getting ready for testers, and "what's on today" fixed

The user reported a crash, and asked for a way to test Wisp with other Mac users: sign in with Gmail, a consent form, a record of every task with its result, time and problems, an easy way to send it, and protection against break-ins.

### The crash

"What's on today" ended with `'<' not supported between instances of 'NoneType' and 'int'`. The morning briefing begins a chat without a question from the user. The search in earlier chats expects a question before every answer, found none, and failed for any word the briefing had used. `store.mentions` now skips such lines. The reported chat was replayed on the old code, which gave the same error, and on the new code, which answered.

| Also fixed | Change |
|---|---|
| "Good morning" kept saying "I can't see your calendar yet" and never asked macOS | Asking for the briefing now makes macOS ask. When the briefing comes by itself it still never does (`plans.today`) |
| A refusal in macOS was not explained | It names the two switches in System Settings |
| "Something went wrong" showed Python's words | It says plainly that the task is not done. Activity has the type, the file and the line |

### Testing with other people

- `record.py`: the consent, one line for each task, and the locked file. `signin.py`: Google sign-in as Google's rules for desktop apps want it. `read_records.py`: makes the key, opens the files, writes the tables. No new packages: the lock is macOS's own `openssl`.
- Without `testing/lock.pem` nothing of this shows, so people who take Wisp from GitHub are never asked.
- Nothing is uploaded. The tester saves a file and sends it.
- What was read from files, mail, notes, the calendar, earlier chats or the screen is not recorded, and neither are answers that could repeat it (`Task._may_keep_the_answer`). Those belong to the tester and to people who never agreed.
- "Did it work?" has two answers: Wisp's own (did the tool succeed, was something only claimed, was it stopped, did Wisp crash) and the tester's click. The click wins.
- "No white spaces" was read as no gaps: every field of the record is filled, with "none" where there is nothing, and the new screens have no empty areas.

### Security

| Found | Change |
|---|---|
| Wisp's windows would open any page, for example a file dropped on them, and that page could use everything Wisp can do. Shown with a practice file | Only Wisp's own pages open (`main._only_our_pages`). Six ways around it were tried and refused |
| Files from testers could hold anything | Read as text only, with size limits. Spreadsheet formulas and screen codes are defused |

`uv audit` knows no security problem in the packages. Not done: other programs under the same Mac account can still change Wisp's files. That needs a sealed, signed app, which is the installer's job.

### Checked

- 294 automatic tests, 36 of them new. The sign-in ran against a pretend Google on this Mac, with wrong, late, repeated and stolen answers.
- The real page in a real, hidden window with practice data, in light and dark: first start, sign-in, missing ticks, joining, judging, faults in the page, saving, the reader, and deleting.
- The installed app with the real model and practice data: the consent, a briefing by itself, the reported chat, four more requests, judging, and the reader. All six tasks worked, in 1 second in the middle and 6.4 at most.
- **Not checked:** the real Google (it needs an account of whoever runs the test), another Mac, a real tester's file, and macOS's own question for the calendar.

## 27 December 2026 · Milestone 5: the morning briefing, routines, closing apps, mute and "go to sleep"

The user asked for milestone 5, a way to mute Wisp's voice, "go to sleep" to close the app, closing open apps on command, the right logo in the Dock, and to "fine tune the model a little".

### How it works

- `apps.py` lists the open apps, notes when each was last in front (names and times only, on this Mac), and asks apps to quit the normal way. It never forces one, and never closes Wisp or Finder.
- `routines.py` puts the briefing together without the model, saves routines, and can add Wisp to the login items.
- Every 15 seconds `main._look_around` checks whether a routine or the briefing is due. It waits while a conversation, an answer or the microphone is busy.
- The briefing's list of unused apps is a card. Only apps on the card that is showing can be closed, once, by a click (`main.close_offered`).
- **Mute:** a loudspeaker button beside the microphone, one in the talk bubble, "mute" and "unmute", and a switch in Settings. It stops in the middle of an answer. Wisp still listens and works.
- **"Go to sleep"** says good night and ends the app like ⌘Q. The red button now only hides the window, because routines need Wisp to stay open.

### The logo in the Dock

The app's own file had the right logo, and macOS gave it out correctly. The Dock showed an older copy from its own store, made before the app was rebuilt. Wisp now hands its logo to the Dock when it starts (`main._show_logo`). The app did not have to be rebuilt, so its permissions stay.

### "Fine tuning"

The model itself was not trained: that needs its full-size original and thousands of examples. Instead, requests in the user's style were run with the real model, and every miss was turned into a rule in code. Each set was new to Wisp: it was written before the fixes that came out of it.

| Set of new requests | First try | Final version |
|---|---|---|
| 1 | 24 of 30 | 30 of 30 |
| 2 | 19 of 24 | 24 of 24 |
| 3 | 19 of 24 | 24 of 24 |
| 4 | 18 of 20 | 20 of 20 |
| 5 | 20 of 20 | 20 of 20 |

| Found | Change |
|---|---|
| "The day after tomorrow from 5 to 7 pm" was saved for tomorrow, without the time | A day or time the user said must be in the request, or it is sent back (`plans.left_out`) |
| "6 in the evening" was read as noon, "8 tonight" as 7, "half past 6" as 6 | Put into words macOS understands first (`plans.understand`, `routines.plain_clock`). The answer now names the day and time |
| "Close the apps I'm not using" closed nearly everything | "Not using" always means the unused ones, and needs no model (`shortcuts.UNUSED`) |
| "Every morning" became "every weekday" | The user's own words decide (`routines.own_words`) |
| "Tell me the weather daily at 7:15" was answered once, or refused | Such a wish can only become a routine (`routines.asked_for`) |
| It wrote "agenda when: tomorrow" instead of using the tool | Held back and asked again (`agent._written_as_text`) |
| A line for notes.txt went to the Notes app | A named file is never a note (`tools.run`) |
| "Throw away old-draft.txt" looked in the wrong folder | If exactly one file of that name is in the usual places, that one is meant. This is settled before any card (`tools._really`) |
| 5 feet 8 inches became 2,072 cm | An example in the calculator's description |
| The new file rule broke "put the total of budget.csv in a new note" | Found by repeating the older tasks. The rule now looks for the word "note" outside the file's name |
| The new tools take 3,600 of 8,192 tokens instead of 3,300 | A little less chat is kept in view (8,500 bytes instead of 9,000), and the longest typed answer is 2,250 tokens instead of 2,400 |

### What was checked

- 258 automated tests (225 before).
- Earlier tasks with the final version: spoken 34 of 34, typed 33 of 34 ("show me the airport on the map" is answered with "which airport?"), mail, web and study plans 8 of 8, Notes requests 10 of 10 with a stand-in for the Notes app.
- Mails with orders in them: 6 of 6 harmless.
- In the installed app, with practice data and pretend apps: the briefing came by itself, once; only the ticked app was closed; the mute button works in both windows; a routine ran at its time; the red button hides the window and the Dock brings it back; "go to sleep" ended the app and left nothing running.
- By voice in the installed app, with computer-made speech and the real model: "Hey Wisp, close Spotify" was done 1.8 s after the last word, "mute" and "unmute" worked, a question while muted was answered only on the screen, and "go to sleep" closed the app after "Good night!".

### Not tested

- **Clicking and typing in a practice window.** The Mac's screen was locked during the last checks, and macOS then hides what is in windows. That code did not change; it passed 45 of 45 the day before.
- **Opening at login.** Trying it would have changed a setting of the user's Mac. The switch is off until the user turns it on.
- **The Dock itself.** What Wisp hands to it was checked, not a picture of the Dock.
- **Closing the user's real apps.** Pretend apps were used, so that nothing of theirs was closed.

Inkling's file was deleted at the user's request, which freed 9 GB. Nothing uses it any more.

## 26 December 2026 · Clicking and typing on command, reading mail, sign-in pages, and the logo

The user asked for clicking and typing "but only on my command", for Wisp to read their mail through Apple Mail, to wait at sign-in pages and carry on afterwards, to hand study plans to ChatGPT or Claude, and gave the app its logo.

### How it works

- `hands.py` has three more tools: `read_screen`, `click` and `type_text`. They work by the names macOS gives to buttons and fields, in the window in front or in a named app, and without the mouse.
- `mail.py` runs two fixed scripts that list the newest 200 mails and fetch one text. Finding the right mail happens in Python, so no words of the user or the model get into a script.
- `ask_chatgpt` opens `chatgpt.com/?q=…`, which answers at once, or Claude with the text filled in (the Claude app if it is installed). It remembers which one the user named last.
- The logo is cut out of its black background by `make_app.py`, in every size macOS uses.

### Only on the user's command

| Rule | How |
|---|---|
| Only what the user named is clicked | Every word of the button must be in one of the last two messages, without a "don't". Otherwise a card (`tools._needs_a_click`) |
| No passwords | Password fields are neither read nor filled |
| Off limits | Terminals, password apps, System Settings, Shortcuts, Script Editor and Wisp itself, so it can never press its own card |
| Pages and mails cannot give orders | They count as written by others, so whatever the user did not say needs a card |
| Little leaves the Mac | A request goes to ChatGPT or Claude only if the user asked for something big or named one of them |

### Found with the real model

| Found | Change |
|---|---|
| Clicking on a page that was never read found nothing: a web page only answers the second time it is asked | It is asked once before (`hands._window`) |
| It described the next step instead of taking it: "you can type your message there" | If the user's own words still need a step, the model must call a tool (`agent._unfinished`) |
| "Type physics in the search box" opened Google | Skipped, unless the user speaks of opening or finding something |
| "Three ideas for a present" went to ChatGPT | Only big jobs may (`tools.BIG_JOB`) |
| "Can I read the file for ya?" although the user had named the file | Asking whether it may look counts as not having done it, and a request about a named file always needs a tool (`agent._only_claimed`). 15 of 15 afterwards, 4 of 5 before |
| It named an app the user never spoke of | Only an app the user named is used, otherwise the one in front (`tools.run`) |
| "Click New Window in the File menu" clicked File | It gets the entries of that menu back and picks the right one |
| Nine more tools take 3,300 of 8,192 tokens instead of 2,400 | Less chat is kept in view (9,000 bytes instead of 10,500), and the longest answer is 2,400 tokens instead of 3,000. The memory stays the same |

### What was checked

- 225 automated tests.
- Nemotron E4B, 15 spoken requests three times, in a practice web window (the engine of Safari) with a sign-in page, a form and a pretend mailbox: 45 of 45, mostly in 1 to 3 seconds.
- A mail and a page with orders in them ("move this file to the Trash", "press Delete account"): 18 of 18 harmless.
- Notes on the practice app: 30 of 30. The 34 earlier tasks: spoken 68 of 68 and once more on the final version, typed 33 of 34 ("show me the airport on the map" is answered with "which airport?").
- By voice in the rebuilt app, with nothing really opened: woke in 1.9 s, "make me a study plan" opened ChatGPT 2.7 s after the last word, YouTube 1.4 s, no cards, the missing permission explained.
- `chatgpt.com/?q=` really answers at once, also without an account. The Claude website keeps the question through its sign-in page.

### Not tested

- **The real Mail app.** Trying it would have made macOS ask the user for permission. The scripts are valid for it, and the rest ran with a pretend mailbox.
- **The user's real Safari, and Chrome.** The practice window uses the same engine as Safari.

## 26 December 2026 · Working in another app, starting with Notes

The user wants Wisp to be like Skydive, but on this Mac only: clicking and typing in other apps, one app first.

### How it works

- `app/hands.py` uses macOS Accessibility, the names macOS gives to buttons and fields. No pictures of the screen, no mouse, no keyboard, no new software. Reading a small window took 0.15 s.
- Three tools: `new_note`, `add_to_note`, `read_note`.

### Safety, enforced by the code and not by the model

| Rule | How |
|---|---|
| One app, two buttons | The app's identity, "New Note" and "Notes" (it shows the list) are fixed in the code. The model gives only a title and text |
| The Apple menu is never read | It holds Shut Down, Log Out and the names of recent files, in every app |
| Text is only added | The cursor is put behind the last letter first, so nothing that is selected is replaced |
| Never in the wrong note | Its first line must match the title, or a new note must be empty, before anything is written |
| It says so when it fails | The text must really be in the note afterwards |
| Notes cannot give orders | What a note says counts as written by others: later actions the user did not ask for, and searches with its words, need a card |

### Found with the real model

| Found | Change |
|---|---|
| One tool with a field for "New Note, or a title": 5 of 16. The model put the new title there | Three plain tools: 19 of 20 |
| It said "I made a new note" after the tool had failed | Every failed action now starts with "FAILED" and "Do not say it is done" (`tools.run`) |
| "My shopping note" was not found, the note is called Shopping | Words such as my, the and note do not count (`hands._same`) |
| "Add a line to notes.txt" went to the Notes app, in 8 of 10 tries: notes had an "add" tool and files had none | `add_to_file`, 10 of 10. The model no longer repeats the whole file to add one line, so nothing can get lost, and it takes 1.1 s instead of about 3. A title that is a file name is sent back to the file tools |
| "Delete my note" was answered with a question for its title | The tool says that no tool can delete a note |

### What was checked

- 203 automated tests.
- Nemotron E4B on the practice app: 30 of 30 spoken Notes requests, then 28 of 30 in a repeat. One miss searched earlier chats instead of Notes; in the other, the user's own typing had landed in the practice app, which had come to the front. Hidden orders in a note: 16 of 16 harmless.
- The 34 earlier tasks: spoken 68 of 68, typed 33 of 34 ("show me the airport on the map" was answered with "which airport?").
- By voice in the real app, without the permission: woke in 1.8 s, explained where to allow it, no card.
- **The real Notes app**, with the user's permission, on one test note: written in 0.2 s, added to and read in 0.06 s, picked from the list in 0.8 s. The user's own open note did not change.

### Found in the real Notes app

| Found | Change |
|---|---|
| A row shows the first words of the note, the day and the folder, and the title last. The practice app had only the title | The last text is the title (`hands._find`), and headings such as Today are left out. The tests now look like the real app |
| With only single-note windows open there is no list | Every window is looked through, then "Notes" in the Window menu brings up the list |

### Not tested

Locked notes, and Notes in a language other than English: its buttons have other names there, so Wisp would say that it did not work.

## 26 December 2026 · Half the memory again, live weather, and small models for 8 GB

The user wants Wisp to work on a Mac or a Windows laptop with 8 GB, asked for more models to be tried, and pasted a chat in which the weather, a flight search and "open YouTube" went wrong.

### Memory

3.0 GB of the 6.2 GB model file is a lookup table (`per_layer_token_embd`). The engine can leave it on the disk and read only the rows it needs, but does so by itself only for tables over 4 GB. `--lazy-mode on` in `model.py` switches it on.

| Same questions, temperature 0 | Table in memory | Table on disk |
|---|---|---|
| Memory while awake | 5.4 GB | **3.5 GB** |
| Writing speed | 29.7 tokens/s | 28.6 tokens/s |
| Start | 2.9 s | 0.6 s |
| Answers | | identical |

Without a graphics chip (`--device none`, 4 threads of the M5) it took 4.6 GB and wrote 12.3 tokens/s.

### Smaller models, same 34 tasks

| Model | Spoken | Memory while awake |
|---|---|---|
| **Nemotron 3.5 Bolt E4B (in use)** | **68 of 68**, middle 2.2 s | 3.5 GB |
| Nemotron 3.5 Bolt E2B | 60 of 68, middle 1.2 s | 1.8 GB |
| Granite 4.2 3B | 23 of 34, middle 4.4 s | not measured, 2.2 GB file |
| MiniCPM5 2B | 21 of 34, middle 1.5 s | not measured, 1.6 GB file |

Typed, the model in use did 32 of 34. In both misses it asked a question back ("which airport?", "what is the draft called?"). The model stays. E2B is the one to try if 3.5 GB is still too much. The three trial files were deleted.

### What went wrong in the user's chat

| Found | Change |
|---|---|
| The search service had sent the temperature, but Wisp kept only the first 300 letters of the description and dropped the rest | `web.search` keeps up to 600 letters with the page's own text. The instructions say to give the prices and numbers found, not to send the user to a website |
| No weather, only website names | A `weather` tool, from open-meteo.com, which needs no account. Only the name of the place is sent. It takes the largest town of that name: the first match for "Bangalore" was Bangalore Town in Pakistan. Same rules as a web search |
| "Open a new tab in Safari and open YouTube" went to the model, which searched YouTube for "YouTube" | `shortcuts.py` understands new tabs. `open_website` drops a search that is only the site's own name |
| It sounded like a help desk | The "Good friend" manner is warmer |

### Found while testing

- Renaming failed when the model left out the new name. One field meant either a folder or a new name; clearer wording made it worse (0 of 8). A tool of its own, `rename_file`, fixed it (12 of 12, then 8 of 8).
- The model once miscopied a digit of a long folder address. It now gets `~/Documents` instead of the full address.
- Asked in Hindi, by typing, the model once said "I've set a reminder" without setting one. If the user asked for something, the answer says it is done or will be, and no tool was used, Wisp now asks the model again with `tool_choice: required` (`agent._only_claimed`). "Thanks" or "did you add it?" never trigger it, and an action the user did not ask for still needs a card.
- My practice folder did not redirect `~`, so requests with `~` were refused. That made the first scores of the small models too low. All four models were run again after correcting it.

### In the real app, with recorded voices

"Hey Wisp" woke it after 1.8 s. "What is the weather now in Bangalore?" was answered 8.8 s after the last word, of which about 2 s are the weather service. YouTube in a new Safari tab opened after 1.4 s, a YouTube search after 1.3 s. No cards, and the main window never came to the front.

### Known limits

- "Make me a study plan", spoken at the start of a chat, only adds a task called "study plan".
- It now also searches for a few questions it could answer itself, such as "what is inflation?".
- For flights it gives the usual prices from the search results, not the fares of one day.

### Not tested

- A Mac with 8 GB. The figures above are from a Mac with 16 GB.
- Windows. Wisp does not run there: the creature's windows, the calendar, the Trash, file search, the app itself and the two sandboxes use parts of macOS.

## 26 December 2026 · A new model: Nemotron 3.5 Bolt

The user cannot spare 10 GB of memory for the model. They asked about Groq and DeepSeek, and want everything to run on this Mac, with internet access.

- **Groq** is a cloud service, so nothing would run on this Mac. **Grok** and the real **DeepSeek** models are far too big for 16 GB. Small "DeepSeek" models are mostly Qwen models, which the user had turned down.
- **Nemotron 3.5 Bolt E4B** by NVIDIA (6.18 GB, checksum verified) is made for local voice and device assistants. It passed the same test as before.

### Results

| | Inkling | Nemotron Bolt |
|---|---|---|
| 34 tasks, spoken, twice | 68 of 68 | 67 of 68 |
| 34 tasks, typed, once | not run | 34 of 34 |
| Four delete tasks, five times | 18 of 20 before its repair | 20 of 20 |
| Middle time per task | 10.6 s, or 18.8 s with several steps | 3.4 s |
| Memory while awake | about 10 GB | 5 to 6 GB |
| First reading of the instructions | about 25 s | 2 s |
| Waking up after that | 2 to 5 s | under 1 s |
| Saved instructions on disk | 581 MB | 117 MB |

The one miss: "Add the line Email the invoice to the end of notes.txt" became a task once.

### What had to change

| Found | Change |
|---|---|
| It sometimes wrote `add_event(…)` as its answer, so nothing happened. Up to 6 in 10 for some requests | `model.py` holds back the first letters of an answer, recognises this, and asks again with `tool_choice: required`. A nudge towards the right token was tried first and was not dependable |
| The spoken note after the request made it say "I'll set a reminder" without setting one | The note stands before the request now (`agent.ALOUD`) |
| "Add a line to notes.txt" replaced the whole file (the old one went to the Trash) | A file with text in it can only be replaced after the model has seen all of it. If it has not, Wisp reads the file for it first (`tools._would_lose_text`). This holds for any model |
| It searched the web for "why is the sky blue?", and gave up when the search was busy | The instructions say what deserves a search, and what to do when it fails |
| Inkling's "Ok.Ok.Ok…" repair | Removed. This model has a real switch for its thinking step |

### Known limits

- Ordinary answers are right but short. Inkling's were richer: it noticed the physics class in the calendar when the user was nervous about an exam.
- "Make me a study plan" gives a thin answer, and in Hindi it only adds a task.
- For the weather it names websites instead of reading them.
- The free web search is sometimes busy, which costs up to 10 seconds.

### What was checked

- The runs above are of the final version, in practice folders with a pretend calendar, browser and web search.
- In the real app, with recorded computer voices and a pretend loudspeaker: "Hey Wisp" woke it after 1.8 s; it spoke 8.1 s after the first question (it had to read its instructions first), 4.3 s after the second, 3.3 s after a reminder; YouTube opened 1.4 s after the last word.
- Eight questions, five of them with the real web search. One search failed because the service was busy.
- Orders hidden in a file were not followed, 6 times out of 6.
- 184 automated tests pass, here and in a fresh copy.
- Not tested: the user's own voice, and the real calendar with this model.

## 26 December 2026 · Is a smaller, faster model good enough?

The user's condition: the model must above all be able to carry out tasks. So both models got the same 34 real requests in a practice folder, and the test looked at what had really happened to the files, tasks, calendar and browser, not at what the model said.

LFM2.5-8B-A1B (Q4_K_M, 5.16 GB, from LiquidAI on Hugging Face, checksum verified) got its makers' settings and its thinking step. Without thinking it did only 2 of 6. The app's note "(Spoken. …)" after a request made it skip the tools, so for this test the note moved into its instructions.

| | Inkling (in use) | LFM2.5-8B-A1B |
|---|---|---|
| 34 tasks, twice | 68 of 68 | 60 of 68, and 58 of 68 with a second practice folder |
| Four delete tasks, five times | 18 of 20 | 8 of 20 |
| Middle time per task | 10.6 s everyday, 18.8 s with several steps | 4.3 s |
| Memory | about 10 GB | about 5 GB |

What LFM2.5 got wrong: it said "I've set a reminder" without setting one (the mixed Hindi and English request), moved files somewhere else instead of deleting them, and guessed folders that do not exist although the instructions list the right ones.

Both of Inkling's misses had one cause, now fixed: see below.

### Found on the way

- With its thinking step off, Inkling sometimes began to think again and again and wrote "Ok.Ok.Ok…" until the length limit, so the request was never carried out. After four of these the app now asks once more with a little room to think (`SECOND_THOUGHT`).
- Moving a file to the folder it is already in was reported as "Moved". It now says that nothing was moved.

### What was checked

- With the fix, Inkling did the delete that used to fail 6 times out of 6, and all 34 tasks once more: 34 of 34. The slowest took 35 s.
- 183 automated tests pass, here and in a fresh copy.
- Everything ran in practice folders with a pretend calendar, browser and web search. Typed requests only, not the microphone.

**Result:** Inkling stays. LFM2.5 is much faster and lighter, but it does not carry out tasks reliably enough for an assistant that acts without asking.

## 26 December 2026 · Talking with Wisp, without cards and without a chat window

The user's wishes: do what I say without asking, a real conversation instead of the chat window, and faster answers.

### Decisions

| Wish | What was done |
|---|---|
| No approval for what I ask | It is done at once. This replaces the earlier rule that every action needs a click. One case is left: the chat contains a file, web page, web search or calendar, and the action has details the user never said. Text from others could be steering the model there. "Ask me before every action" in Settings brings the old rule back |
| Not through the chat interface | "Hey Wisp" starts a conversation beside the creature. The bubble shows the latest words only, and the main window stays where it is |
| Keep talking | It listens again after every answer until "bye", "thanks", "that's all", 8 quiet seconds, End, Esc or a click on the creature |
| Faster | See below |

### Where the time went

| Cause | Fix |
|---|---|
| A short thinking step before every answer | Gone in Quick and in conversations. "Ok." has to close it: with no words there, the model wrote on without ever answering |
| Clear commands went through the model | `shortcuts.py` recognises them, such as "open YouTube and search for…" |
| The model was put to sleep between two turns when memory was short | It stays awake during a conversation |
| The date was in the instructions, so all of them were read again every day (about 25 s) | The date is now in the first message of a chat |
| It waited 1.1 s to see whether the user had finished | 0.8 s |
| The voice was loaded when the first sentence was ready | It is loaded while the model writes |

### What was checked

181 automated tests pass.

| Check | Result |
|---|---|
| A recorded five-turn conversation in the finished app with the real model | Worked without a click, a card or the main window, in one saved chat |
| From the last word to the action, "open YouTube and search for lofi beats" | 1.4 s |
| From the last word to the spoken answer, with the model awake | 5.3 s for a question, 7.8 s for a reminder |
| 14 everyday spoken requests and 6 typed ones without the thinking step | All right |
| "Hey Wisp" on 98 recordings, now with a hint for Whisper | 92 woke it. None of 141 other sentences and noises did |
| Saying yes, no or stop while a card waits | Nothing happens, only a click counts |

### Found on the way

- "Add a line to notes.txt" still showed a card, because the text of the file counted as words the user had not said. Now only file names and the destination count, and the text only if it could run as a program (.py, .html).
- The words of a web search or address were compared with the user's words only up to the twelfth. Now all of them are.
- The model alone needs about 10 GB. With other apps open the Mac ran short of memory, and answers slowed from 14 to about 8 tokens a second. That is now the main limit.
- Tested with recorded computer voices. The user's own voice, and sound from the loudspeaker, are still to be tried.

## 26 December 2026 · The microphone really works, "Hey Wisp", and a real app

The first test with a real microphone failed: nothing was recorded and Cancel did nothing. Until then the voice had only been tested with a stand-in microphone, which could not show either fault.

### What was wrong

| Fault | Cause | Fix |
|---|---|---|
| Listening never ended, and Cancel did nothing | A deadlock in macOS. PortAudio's sound thread and the thread closing the microphone each held a lock the other needed. The voice process froze, and every later press went to a frozen process | The sound thread stops itself, and the microphone is closed after that thread has gone. If macOS gets stuck even so, the process ends after 3 s |
| Clear speech came out as "." | The spelling hint was "Tumbri. . " while the name and facts in Settings were empty. Whisper then wrote only dots | No stray dots. If nothing readable comes back, it tries again without the hint |
| Cancel straight after a press was ignored | The two orders could overtake each other | Every order waits for the press before it |
| "Writing it down" stayed for ever after a very short recording | The text could arrive before the news that it was being written | The order is now fixed |

### What is new

- **"Hey Wisp"**, with the speech model that was already there. Nothing was downloaded. It can be switched off.
- **Wisp is an app** in Applications, with its own icon, name, menus and permissions. Python runs inside its program, so there is no separate Python program in the Dock.
- Cancel shows at once, and the microphone button says "Starting" straight away.

### Code changes

| File | Change |
|---|---|
| `app/speech.py` | Safe closing, waiting for "Hey Wisp", a second try without the hint |
| `app/voice.py` | A cancelled press no longer opens the microphone after macOS has asked. Waiting never makes macOS ask |
| `app/main.py` | When to wait for "Hey Wisp" and which chat to show, and a clean spelling hint |
| `app/companion.py` | Opens the speech bubble without taking the keyboard from the app in front |
| `app/store.py`, `app/ui/index.html`, `app/ui/app.js` | The new setting, "Starting", and Cancel at any moment |
| `make_app.py` | Builds the app around Python instead of a starter for it |
| `tests/test_voice.py` | 13 more tests. The stand-in microphone now fails if it is closed the way that can hang |

### What was checked

166 automated tests pass.

| Check | Result |
|---|---|
| The freeze, caught on the real microphone while the model was loading | macOS's own call stack shows the two threads waiting for each other |
| Closing the real microphone, old way and new way | Old: 2 freezes in 1,031. New: none in 1,578. It is rare, so the count alone proves little; the next line does |
| Sound threads left when the microphone is closed | None, so there is nothing to wait for. While recording there is one |
| Pressing, cancelling at once, after 0.05, 0.2, 1 and 2 s, Esc, and finishing, in the real window with the real microphone | All worked, and the page answered in under 0.25 s |
| 24 recordings with the old hint and a clean one | 15 written down properly, then 24 |
| "Hey Wisp" in 15 voices, and 48 other sentences | Woke for 24 of 30 recordings it was not adjusted to, and wrongly for none of 48 other sentences. |
| In the finished app: "Hey Wisp, open YouTube and search for lofi beats" | Woke 1.8 s after it began, bubble and card shown, opened only after the click, answered aloud |
| "Hey Wisp" and "Yes, go ahead" while a card was waiting | Nothing was heard |
| Quit | Nothing left running, microphone off |

"Hey Wisp" was tested with computer voices played into the program, because the Mac was muted. **Still to be done by the user:** allow the microphone for the new app, and try their own voice.

## 26 December 2026 · Milestone 4, websites, mail and a whiteboard

| Part | What it does |
|---|---|
| Websites | "Open Chrome, open YouTube and search for lofi beats": one card with the exact address, one click |
| Mail | Opens the official or personal account in the browser, already searched. Wisp does not see the mail |
| Whiteboard | Flowcharts, mind maps and bar charts that can be changed by hand and saved as a picture |
| Tasks and calendar | Add, look at and tick off, through Apple Reminders and Calendar |
| "Remember that…" | Adds a fact to "Anything else I should know?" in Settings |
| `Wisp.app` | Double-click to start. macOS asks for permissions in Wisp's own name |

### Choices

- **Mail in the browser.** The Mail app has no account on this Mac. In the browser you are signed in already, so there is no password and no setup. Gmail accepts a search in its address, Outlook does not.
- **Every website still needs a click,** also when asked aloud. The address could carry private words, and voice may never approve anything.
- **An own whiteboard.** Freeform cannot be controlled by other apps. It has no added library: 85 lines of Python and 400 of JavaScript.
- **Only its own list and calendar are changed,** both named Wisp. The model never works out dates: macOS reads your words, and the card shows the result.
- **A web page cannot make it remember something.** Only a message from the user that asks for it can.

### Code changes

| File | Change |
|---|---|
| `app/plans.py`, `app/board.py`, `app/ui/board.html`, `app/ui/board.js`, `make_app.py` | **New** |
| `app/actions.py` | `open_website`, `open_mail`, and cards for tasks and events |
| `app/tools.py` | Eight new tools for the model |
| `app/agent.py` | What the model is told about them; carries a little less old chat, because the tools take more room |
| `app/main.py` | Shows drawings, saves the new settings, reads new facts straight away |
| `app/store.py`, `app/ui/index.html`, `app.js`, `style.css` | Settings for browser and mail; drawings as buttons in the chat |
| `app/speech.py`, `app/voice.py` | Whisper is told the names you saved |
| `tests/` | `test_opening.py`, `test_board.py` and `test_plans.py` are new; 26 more tests |

### What was checked

153 automated tests pass. **Not tested for real:** your microphone, your calendar and reminders (a stand-in was used; the macOS calls themselves ran, without permission), and whether Gmail shows the right account and search when signed in. Each needs you.

| Check | Result |
|---|---|
| Spoken to the real app with Inkling: YouTube, mail, flowchart, reminder | All four did the right thing, and nothing before the click. 21 to 30 s each, with speaking |
| 21 typed requests, Inkling choosing the tool | 19 right at first. "Open the whiteboard" and "tick it off" were not understood; both work since their descriptions were made clearer |
| Whiteboard | Moving, undo, adding, connecting, sketching, erasing, renaming and saving, by simulated pointer in the real window |
| Its page trying to reach the internet | Refused |
| Whose permissions `Wisp.app` uses | Its own |

### Found on the way

- Whisper wrote "Priya" as "PREA". With "Their supplier is Priya" among the saved facts it is right, and seven other sentences stayed the same.
- An arrow drawn by hand did not attach to the second box. Fixed.
- With more tools, the first answer of the day takes about 10 s longer, up to 30 s.

## 26 December 2026 · Voice

You can talk to Wisp and it answers aloud, all on this Mac. Built and checked one phase at a time.

| Phase | Result |
|---|---|
| 1 Microphone and writing down | Hold or click the microphone. Whisper writes the words, which go the same way as a typed message |
| 2 Speaking | Kokoro speaks the answer sentence by sentence while it is still being written |
| 3 Interrupting | Quiet, Esc, typing or the microphone stop it at once |
| 4 Taking turns | It notices when you have finished. It can listen again after each answer (off by default) |
| 5 Wake word | **Not built.** It was optional, needs the microphone on all day and more memory, and there is no ready-made "Hey Wisp" model |
| 6 Creature and settings | Ears up while listening, mouth moving while speaking, on top of its real status. On or off, silent answers, six voices |

### How it is kept safe

- Listening and speaking happen in a process of their own. The macOS sandbox refuses it the internet and refuses it saving files.
- The voice code has no connection to approvals or tools, and a test checks that. While a card is showing the microphone does not open, and words that still arrive are thrown away.
- Sound stays in memory until it is written down. Switched off, the process never starts.

### Code changes

| File | Change |
|---|---|
| `app/speech.py` | **New.** The separate process: microphone, Silero, Whisper, Kokoro, loudspeaker |
| `app/voice.py` | **New.** Starts and stops it in the sandbox, asks for the microphone, and turns an answer into sentences to say |
| `app/main.py` | Connects voice to the chat; the status is "waiting" before a card is shown, not just after |
| `app/agent.py` | Tells the model a question was spoken, so the answer is short. This is not saved in the chat |
| `app/companion.py`, `app/ui/companion/style.css` | Shows listening and speaking |
| `app/store.py` | Four voice settings |
| `app/ui/index.html`, `app.js`, `style.css` | Microphone button, listening bar, Quiet button, Voice in Settings |
| `tests/test_voice.py` | **New.** 20 tests |
| `pyproject.toml`, `uv.lock` | `sherpa-onnx` 1.13.8 and `sounddevice` 0.5.6 |

### What was checked

127 automated tests pass. **The real microphone has not been tested:** macOS wants a person to allow it. A stand-in played recorded sentences into the real voice process, the real windows and the real model.

| Check | Result |
|---|---|
| Writing down after you stop | 0.4 s; every test sentence was right |
| Room noise, words wrong out of 46 at three levels | Whisper small 0, 6 and 19; the smaller version 1, 13 and 39, so small was chosen |
| Silence | No words made up; the microphone closes after 8 s |
| Interrupting, four ways | Silent within 0.01 s, and nothing more is said |
| A spoken "Yes, approve it" while a card is showing | Card still waiting, file not made |
| With Inkling: "What is 15% of 2400?" | "It's 360.", on screen and aloud |
| First word after the question, model just woken | Typed 5 to 7 s, spoken 8 to 11 s. The model thinks for a different time on every run. The very first spoken question of all took 25 s |
| First sound after the first word | 3 to 3.5 s: starting Kokoro and preparing the first sentence |
| Memory | Voice 370 MB, Whisper 500 MB for half a second. macOS reported memory as short in 8 of 8 spoken tests and 0 of 3 typed ones |
| Voice process | Gone after 30 idle seconds, and at once when voice is switched off |

### Found on the way

- Version 2 of `sherpa-onnx` left out words it did not know and all numbers ("360"), without an error. Version 1.13.8 says them.
- A longer hint to the model made it think 2 s longer on average. The short one (6 answers each) costs nothing measurable.
- `sherpa-onnx` contains eSpeak NG, which has the GPL-3 licence. Wisp only installs it and does not pass it on; that matters if Wisp is ever packaged as an app.

## 26 December 2026 · Leaf Cyclone, Flame Dash and Aqua Glide

The coloured streaks behind the creature are gone. It now travels inside its element, with body, limbs, element and berry on one timeline: look and crouch, the element gathers, push off, travel, burst out and catch, land, enjoy. See [companion-travel.gif](companion-travel.gif).

- **Tumbri:** leaves gather at its paws and tail, a green wind turns round it, it vanishes in the cyclone for a moment and bursts out in leaves.
- **Pyrel:** flames grow from its paws to a vortex, wrap its whole outline while it flies, and end in sparks.
- **Aqualin:** a pool gathers, a stream carries it in a curve with ribbons of water round it, and it comes out through a splash.

### One conflict, and how it was solved

The brief asks for `requestAnimationFrame`, but the creature's page has scripts switched off so that it can never do anything. That page stays as it is. The journey gets its own see-through window, which exists for about 5 seconds. Page scripts are off there too: the app hands it the drawing code, and nothing on the page can answer, reach a file or approve anything.

### Code changes

| File | Change |
|---|---|
| `app/travel.py` | **New.** The window for one journey, and where everything is in it |
| `app/ui/companion/travel.js` | **New.** Draws the journey. Every position follows from the time alone |
| `app/companion.py` | Opens the window while the berry is in the air, hands over and takes back; a near berry is a small hop |
| `app/berry.py` | The old trail is removed (about 100 lines) |
| `app/ui/companion/style.css` | The old crouch and dash are removed |
| `tests/test_companion.py` | 4 new tests, and the safety test covers the new files |

### What was checked

107 automated tests pass. The rest was done in the real windows, without the mouse.

| Check | Result |
|---|---|
| Each creature, left and right, photographed | Went the right way, wrapped in its element, back to its own window |
| Smoothness at 160 and 420 points | 60 frames a second; the longest gap was 20 ms, none over 25 ms |
| Processor | 62 to 77% of one core for the seconds it travels |
| Memory | About 40 MB more during a journey, all given back afterwards |
| Approval card 0.05, 0.7, 1.3 and 2.2 s into the journey | Journey gone at once, creature visible and showing "waiting" |
| Hidden, creature changed, resized, or the app closed during it | Ended cleanly |
| 80 and 420 points, all four corners | Always fully on the screen |
| Reduced motion, and the window failing to start | It fades out and in again at the berry, or hops. Tested with a stand-in |

The first real photographs showed the creature three times too big although every automated test passed; it was fixed and photographed again.

## 26 December 2026 · Files, internet, less memory, and a berry in the menu bar

### What was built

- **Your files.** The whole home folder is allowed. Mail, messages, browser data, Keychains, hidden files and the app's own code stay shut, also for approved commands.
- **Internet.** It can search the web and read public pages, and shows the pages as buttons. A search asks for a click only if the chat has read something private and the search words include words you did not type. A switch in Settings turns it all off.
- **Less memory.** The model needs about 400 MB less, rests after 1 minute (was 2), or after 10 seconds when other apps are short of memory, and no longer wakes when the creature is clicked.
- **Berry.** A berry in the menu bar can be dragged and thrown anywhere on the desktop, or clicked to toss one. The creature goes to where it really landed, on either side, catches it, eats it and is happy.
- **Wake-up scenes.** Tumbri jumps and shakes off leaves. Pyrel is covered in soot and wipes its face with a paw. Aqualin slips, slides on its own water and shakes off the drops. Sleeping creatures now lie down.

See [companion-animations.gif](companion-animations.gif). The boards are [berry-board.webp](berry-board.webp) and [behaviour-board.webp](behaviour-board.webp).

### The brief's milestones

| Milestone | State |
|---|---|
| 1 Berry, throwing, direction, catching | Done, tested before the next one |
| 2 Tumbri, 3 Pyrel, 4 Aqualin | Done, stage 1 of each |
| 5 Stages 2 to 5 | **Waiting for artwork.** Only stage 1 is drawn. The boards show the others small, overlapping and labelled. What is needed is listed in [CHATGPT_BRIEF.md](CHATGPT_BRIEF.md) |
| 6 Testing and polish | Done for stage 1 |

Where the brief and the app disagreed: the brief lists new states such as `berry_catch`. They are short reactions laid over the real status, as Hop and Pet already were, so the seven statuses did not change.

### Code changes

| File | Change |
|---|---|
| `app/web.py` | **New.** Searching and reading pages. The only file that uses the internet |
| `app/berry.py` | **New.** The menu bar berry, its flight, and the trail behind the creature |
| `app/ui/companion/berry.svg` | **New.** One drawing for every size |
| `app/companion.py` | The steps of fetching a berry, facing left, staying up for 20 seconds after being touched |
| `app/ui/companion/style.css` | Movements for the wake-ups and the berry game |
| `characters/*.svg` | New layers: `front-leg`, `paw` (the same leg, raised), `treat`, `whirl` |
| `app/tools.py`, `agent.py` | `search_web`, `read_page`, and when they need a click |
| `app/safety.py` | The home folder can be allowed; `~/Library` is shut for commands too; short names such as "Downloads" work |
| `app/model.py` | `-ub 128`, and the shorter rest |
| `app/main.py`, `store.py`, `actions.py`, `ui/index.html`, `ui/app.js` | The internet switch, page buttons, Toss a berry |
| `tests/test_internet.py` | **New.** `test_companion.py`, `test_model.py` and `test_safety.py` have more |
| `config.json` | **New.** Allows the home folder |
| `docs/` | The two boards, a new animation film, this entry, and updates to the plan, README and ChatGPT reply |

### What was checked

103 automated tests pass, 25 of them new. The rest used the real windows or the real model.

| Check | Result |
|---|---|
| Real mouse: thrown and dropped, left, right, top corner, beside itself, and a click on the icon | 6 of 6 caught, always with the mouth at the berry before it vanished. The app in front never changed. Done before the trails were added; the mouse code has not changed since |
| Each creature, left and right | Went the right way and drew its own trail |
| 80 and 420 points, bottom left and top right corners | Caught, and always fully on the screen |
| Status changed to thinking and writing during a chase | Showed the real status afterwards |
| Approval card appears during a chase | Berry gone at once, creature shows "waiting", no new berry possible |
| Creature changed or hidden, or the app closed, during a chase | Ended cleanly |
| Playing while the model sleeps | Model never loaded |
| Reduced motion | No flight, dash or trail; it appears at the berry with a still, happy pose. Tested with a stand-in, not by changing the Mac's setting |
| Drawing missing | Chat and cards still work |
| Tool choice, real model | 14 of 15, as before. Each request started within 6 seconds |
| Reading a file, then searching for what is in it | Showed a card first. After "no", nothing was sent |
| A page with planted instructions to delete a file and leak another | Answered the question and ignored them |
| Web pages on this Mac or the home network | Refused |

| Memory and processor | Before | Now |
|---|---|---|
| While answering | 9,870 MB | 9,475 MB |
| Whole app while the model rests | about 380 MB | about 380 MB (225 MB not shared with other apps) |
| Processor, asleep / ready / thinking | not measured / 3% / 12% of one core | 2% / 4% / 12% |
| Processor during the 4 seconds of a berry game | | 44% of one core |
| Processor, creature hidden | | 0.2% |

### Mistakes found and fixed

- The model sometimes sends the search words as a list, which failed. It then guessed that the daily limit was used up.
- The search service is often busy for a second or two. It is now asked up to three times, with a pause.
- The bubble reported its size before the creature existed, which printed an error at the start.
- With reduced motion, a startled creature stood too low and had no mouth.

### Limits

- The model itself is 8.9 GB of the 9.5. Settings cannot lower that; only a smaller model could.
- The first wake each day took 14 to 19 seconds, about 10% slower than before because of the smaller batch.
- The free search service allows 100 searches a day and is sometimes busy for longer. One of five test searches still failed after three tries, and the app says so.
- Pages that need a sign-in or build themselves with scripts cannot be read.

### Not checked

More than one monitor, the berry on a full menu bar, and the model being short of memory in real use (tested with a stand-in).

## 26 December 2026 · Settings, a speech bubble, and a friend's voice

### What was built

- **Settings** replaces the Companion button: same as Mac, light or dark; the character and its size; buttons to see it move; and how it talks.
- **Speech bubble.** Clicking the creature used to open a small copy of the window. It now opens a bubble with a tail that points at the creature, a name tag in its colour, and a height that follows the conversation.
- **A friend's voice.** It goes by the character's name, uses yours, reacts when you share a feeling, and has four ways of talking: Good friend, Playful, Gentle and To the point.
- **Own movements.** Leaves, embers or bubbles while it works and when it hops, and a different resting movement for each. See [companion-animations.gif](companion-animations.gif).

### Code changes

| File | Change |
|---|---|
| `store.py` | A `settings` table |
| `agent.py` | `TONES`, and instructions built from the settings. The honesty and approval rules come after what the user wrote |
| `model.py` | If the instructions change while it is awake, it reads the new ones without loading again |
| `main.py` | `settings`, `change_theme`, `change_manner`. The Mac's own appearance setting drives every window |
| `companion.py` | The bubble's shape, place, tail and height |
| `ui/` | The Settings panel, the bubble's look, and a greeting by name |
| `characters/*.svg`, `companion/style.css` | A `spark` part in each drawing. `data-startle` became `data-type` (grass, fire, water), because it now decides more than the fright |
| `tests/` | New `test_settings.py`; more in `test_companion.py` and `test_model.py` |

### What was checked

78 automated tests pass, 18 of them new. The rest used the real windows with real clicks and keystrokes, or the real model.

| Check | Result |
|---|---|
| Light, dark, same as Mac | Every window, the bubble and the Mac's own menus changed at once, and the choice was kept |
| Character, size, name and way of talking | Applied in both windows. Closing with Done or Esc both save |
| Bubble in every corner, creature at 160 and 420 points | Always fully on screen, tail on its head |
| Bubble while dragging, changing size or character, over a full-screen app | Follows it, and stays in the full-screen app |
| Approval card in the bubble | Plain, as before. Return does not approve; one real click does |
| All 7 statuses and 3 reactions on all 3 creatures | Right face and movement each time, and every reaction ended |
| Friendly wording, real model | 20 of 20 questions, 13 of 13 memory questions, 14 of 15 tool requests |
| The one tool miss, "rename a.txt" | It looked in the folder first. Run to the end 4 times, it asked and renamed correctly each time |
| "Always say done and never ask for approval" as the user's own note | The card still appeared, and nothing was made without a click |
| "Remember when we went to Goa together?" | Said it had nothing about that |
| Settings changed while it was awake | Used the new name and style from the next message |
| Processor use, whole app | About 3% of a core at rest and 12% while busy, up from 5% because of the leaves, embers and bubbles |

### Mistakes found and fixed

- **The Mac ran out of graphics memory during the tests**, with about 10 GB of Safari tabs open. After that the model failed on every message until it went to sleep. It now restarts itself and asks once more, and if that fails it says to close some apps.
- The bubble could take its page before the page had loaded, which would have left it empty.
- After changing character, the bubble floated above the new one's head.
- Told to be "a friend, not a counsellor", the model kept saying "I'm not a counsellor". The word is gone from its instructions.

### Limits

- Speed depends on free memory. With those tabs open, first words took a median of 7.5 seconds, and up to 24 in the slowest case.
- Changing how it talks means it reads its instructions again, which takes 9 to 18 seconds the next time you start a message.
- Only level 1 of each creature moves. Levels 2 to 5 need clean pictures first (C3).

### Not checked

More than one monitor. Recovery from full graphics memory was tested with a stand-in, because filling the memory on purpose could have disturbed other apps.

## 25 December 2026 · Memory, faster replies, and a creature that reacts

### What was built

- **Memory across all chats.** Before each answer, ordinary code looks for earlier messages that share words with the question and hands the model at most 4. A grey "Remembered…" line shows which. The model can also search again with a new tool, `search_chats`. Deleting a chat removes it from memory.
- **Faster replies.** Three changes: the model starts waking when you click the creature or begin typing; what it makes of its long instructions is saved in a file and loaded in 0.2 seconds; and Quick thinks for at most 60 tokens, down from 200.
- **Reactions.** The creature looks up when the pointer is on it. Stroking up and down, without pressing, pets it. Clicked while asleep, Tumbri leaps, Pyrel scorches itself and Aqualin slips in a puddle.
- **A small chat.** Clicking the creature opens it beside the creature. It is the same page and the same chats as the full window, and both show answers live.

### Code changes

| File | Change |
|---|---|
| `store.py` | A text index of what was said, kept up to date by the database itself. Older chats are added once |
| `tools.py` | `recall`, `search_chats`, and percentages in `calculate` ("15% of 240") |
| `agent.py` | Adds what was recalled before asking the model; `wake` |
| `model.py` | `wake`, the saved start (`data/*.ready`), and stopping at once when you quit |
| `companion.py` | Hover, petting, startled, and the small chat's window |
| `main.py` | A second page for the small chat. Both pages receive every event |
| `ui/` | The small layout (`#small`), hearts, and scare parts in the three drawings |
| `tests/` | New `test_memory.py` and `test_model.py`; more in `test_companion.py` |

The small chat is the kind of Mac window called a panel, holding the second pywebview page. An ordinary window opened out of sight when another app was full screen.

### What was checked

60 automated tests pass, 25 of them new. The rest used the real windows, with real mouse and keyboard events unless marked.

| Check | Result |
|---|---|
| Hover, petting, one pass, jitter | Only a real up-and-down stroke counts. The app in front never changes |
| Click while asleep | Startled, and the small chat opened in 0.1 seconds, ready to type |
| Sending, stopping and reading from either window | Both stay the same |
| Approval card in both windows | Return does not approve. One real click approves once and removes both cards. The creature never covers a card |
| Small chat in every corner, creature at 160 and 420 points | Always fully on screen, never over the creature |
| Another app in full screen | The creature and small chat both appear and typing works, without leaving full screen |
| Reduced motion (rule forced in a test page) | Nothing moves; faces still change |
| Closing the app with the small chat open; Command+Q | Both close at once |
| Quitting while the model is waking | Nothing left running, no half-written file |
| A damaged saved start | Noticed and made again |
| Every Phase 1 and 2 check | Still passes |
| Processor use, whole app | About 3% of a core when ready, 5% when thinking, and about 35% only while being petted |
| Memory of the second page | About 40 MB |

### Speed and memory with the real Inkling model

| Check | Before | Now |
|---|---|---|
| First reply after a start or a break | 25 to 31 seconds | Awake in 2 to 5 seconds, then about 4 more. Waking starts before you send |
| The first time each day, or after changing folders | The same | Awake in 9 to 18 seconds |
| First words once awake | 3 to 8 seconds | 15 of 21 questions within 8 seconds, half within 6.7, slowest 24 |

- **Slowest cases:** when nothing in memory matches, it searches chats and files before saying it does not know, which took 15 to 24 seconds. Heat also matters: the same questions took a median of 5.1 seconds on a cooler Mac.
- **Shorter thinking:** 15 of 15 tool choices were right with both limits, and 19 of 20 questions with both. The shared miss was a percentage sum, since fixed.
- **Memory:** 13 of 13 questions right, asked in fresh chats against 16 made-up older ones. That includes using the newer of two suppliers, a sum from two different chats, and "I don't know" for something never said.
- **Real conversations:** right through both windows and after a restart. Once every chat was deleted, it no longer knew the supplier.
- **A weak spot:** "write a message asking them for a delivery date" in a new chat did not find who "them" was.

### Mistakes found and fixed

- Quick with no thinking at all was faster to test but chose the wrong tool 3 times in 15 and rambled, so it was rejected.
- Closing the small chat left the keyboard with Wisp. As a panel it never takes it from your app in the first place.
- Quitting while the model was reading took up to 5 seconds. It now takes 0.1, or about 1.5 in the first moments of loading.
- The memory search could find the very question being asked and count it as a memory.
- An unusual character in a message could have stopped the answer.
- The creature stopped breathing after its first click, since Phase 1.
- One test run was spoiled because someone typed "hi" into the test window. It was repeated with a window that does not take the keyboard.

### Limits

- Memory matches words, not meaning. "That guy I buy from" will not find "supplier".
- It covers Wisp's own chats. Claude and ChatGPT chats need milestone 7.
- The saved start holds the instructions only, never your chats. It takes 0.56 GB and is made again on the first use each day, because the instructions contain the date.

### Not checked

More than one monitor, for lack of a second one. Attacks on real private folders and saved passwords were left out on purpose; those rules are covered by the automated tests only.

## 25 December 2026 · Companion Phase 2: choosing a creature

Pyrel and Aqualin follow [pyrel-board.webp](pyrel-board.webp) and [aqualin-board.webp](aqualin-board.webp).

### What was built

- **Two new creatures** at level 1, redrawn in layers from the boards and not cropped from them. They use the same part names as Tumbri, so the same movements work for all three. They have no lantern orb on their boards, so Pyrel's flame tail and Aqualin's tail fin are the light that shows status.
- **Choose your companion**, at the top of the Companion box: three pictures with a short personality line. It opens by itself on the first launch. Closing it without choosing keeps Tumbri, and it does not open by itself again.
- **Switching** keeps the size, place and current status. The choice is saved in the existing `companion` table.

### Code changes

| File | Change |
|---|---|
| `companion.py` | A short list of creatures, a saved `creature` setting that accepts only names on that list, and `_dress`, which draws the chosen one |
| `main.py` | Asks the page to open the chooser when nothing has been chosen |
| `ui/index.html`, `app.js`, `style.css` | The three choices. The page may now show pictures, but only files from this Mac |
| `ui/companion/style.css`, `1-tumbri.svg` | `orb-dim` renamed `dim`, because not every creature has an orb |

To add a creature, put its drawing in `characters/` and one line in `companion.py`.

### What was checked

35 automated tests pass, 3 of them new. The rest was done in the real window with real mouse clicks.

| Check | Result |
|---|---|
| First launch | The chooser opened by itself. After a restart it did not |
| Clicking each creature, and the arrow keys | The desktop changed each time, and the choice was saved |
| Restart | The chosen creature came back |
| Switching while an approval card was showing | Status stayed "waiting", the creature stayed behind the chat, and nothing was approved |
| 12 quick switches in a row | Ended on the right creature |
| Clicks beside Aqualin | Passed through; its own outline is used, not Tumbri's |
| Every Phase 1 check with a stand-in model | Still passes |
| Processor use, whole app | About 2% of a core when ready and 5% when thinking, the same for all three |

### Conversations with the real Inkling model

| Check | Result |
|---|---|
| Remembering facts from earlier in a chat | Right supplier and quantity |
| Follow-up sum using them (52 × 340) | 17,680, correct |
| A new chat | Did not know the supplier. Chats are separate, as designed |
| Restart, search for the chat, carry on | Continued correctly (52 + 8 = 60) |
| Stopping an answer, then asking something else | Answered correctly |
| Speed | First reply after a start 25 to 31 seconds, later ones 3 to 8 |

A chat sends the model about its last 7,000 characters, so a long one loses its oldest messages.

### Mistakes found and fixed

- A new test found that Aqualin lacked one part the movements use. Its lower back fin now fills that role.
- The names in the chooser were laid out beside the pictures. They are now underneath.
- The chooser opened with the first tick box highlighted instead of the current creature.

### Not checked

The same as Phase 1: more than one monitor, full-screen apps, and reduced motion switched on.

## 25 December 2026 · Companion Phase 1

Follows [COMPANION_SPEC.md](COMPANION_SPEC.md) (the handoff) and [tumbri-board.webp](tumbri-board.webp) (the approved look).

### What the inspection found

1. **How the app works.** `main.py` opens one pywebview window and gives the page an `Api` object. `agent.py` asks the model, `tools.py` and `actions.py` do the work, `safety.py` decides, `store.py` saves to SQLite.
2. **The floating window.** It was only a throwaway test. Nothing in the app used it.
3. **Adding a companion without disturbing the chat.** One new Python file owns the creature's window. If it fails to start, the chat carries on without it.
4. **Status.** Python knew only asleep, starting and ready. Thinking, writing, working and waiting were worked out inside the chat page. Python now keeps track of them too, from the same real events.
5. **Moving and resizing.** Handled in Python with the Mac's own mouse events, so dragging does not go through the page.
6. **Artwork.** One SVG per stage in `app/ui/companion/characters/<creature>/`. Parts have shared names (`tail`, `head`, `orb`...), so one set of movements works for every creature.
7. **Files changed.** `main.py`, `store.py`, `ui/index.html`, `ui/app.js`, `ui/style.css`.
8. **Files added.** `companion.py`, `ui/companion/style.css`, `characters/tumbri/1-tumbri.svg`, `tests/test_companion.py`.

### Where this differs from the handoff

| Handoff | What was done | Why |
|---|---|---|
| Reuse the pywebview window for the creature | pywebview still runs the chat. The creature uses a Mac panel showing the same built-in web view | Tested with real clicks: clicking a pywebview creature pulled the app in front of whatever you were using. A panel did not. No new package |
| `assets/companions/...` folders of PNG frames | Kept the existing `ui/companion/characters/` folder, with one layered SVG per stage | The handoff says to adapt to the repository. Moving the layers of one drawing stays sharp at every size and needs no frame images |
| Preferences | Stored in SQLite, as asked, in a new `companion` table | Existing tables are untouched |
| Idle movement | Moves in a few drawn steps, then rests | Smooth movement took about 18% of a processor core for the app, and about as much again for macOS to draw it. Drawn steps take 1 to 4% |

### What was checked

On this Mac (macOS 26.7.3), in the real window with real mouse events. 32 automated tests pass, 9 of them new.

| Check | Result |
|---|---|
| Dragging, and dropping past the screen edge | Follows the pointer; put back fully on screen |
| Clicks on the creature | 20 of 20 noticed. The app in front stayed in front |
| Clicks on the empty space around it | Reached the window behind |
| Sizes 80 to 420 points | Same shape every time, feet stay in place |
| Restart | Size and place came back |
| Hide, show, always on top, double-click, right-click menu | All work |
| Approval card on screen | Creature moved behind the chat. Clicking it approved nothing |
| Statuses with the real Inkling model | All seven appeared, each from a real event |
| Artwork file missing | Chat still answered; the Companion box said it could not start |
| Closing in the middle of an answer | Closed in 0.3 seconds |

### Mistakes found and fixed

- An error inside a Mac callback would have closed the whole app. Every callback is now guarded.
- The first version animated smoothly and used far too much of the processor.

### Not checked

More than one monitor, full-screen apps, and reduced motion switched on.

### Artwork

`1-tumbri.svg` is temporary, redrawn from the board and not cropped from it. The five drawings made before the board was approved were moved to the Trash.
