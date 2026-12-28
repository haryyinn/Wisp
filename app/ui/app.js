// Runs the window: sends messages to Python and shows what comes back.

const find = (id) => document.getElementById(id);
const STATUS = { asleep: "Asleep, wakes when you ask", starting: "Waking up", ready: "Ready" };

let api;
let openChat = null;   // id of the chat on screen, or null for a new one
let live = null;       // the answer being written, shown in both windows: { chat, text, stage, element, writing, card }
let modelStatus = "asleep";
let fetching = ""; // how far the model is, while it is on its way to this Mac
const small = location.hash === "#small"; // this page is also the speech bubble beside the creature
document.body.classList.toggle("small", small);

// ---------- Saved chats ----------

async function showChats() {
  const search = find("search").value.trim();
  const chats = await api.list_chats(search);
  if (search !== find("search").value.trim()) return; // a newer search is on its way
  find("chats").replaceChildren(...chats.map(chatRow));
  if (!chats.length) {
    const empty = document.createElement("p");
    empty.textContent = search ? "No chats match." : "Your chats will appear here.";
    find("chats").append(empty);
  }
}

function chatRow({ id, title }) {
  const row = document.createElement("div");
  row.className = id === openChat ? "chat open" : "chat";

  const name = document.createElement("button");
  name.className = "title";
  name.textContent = name.title = title;
  name.onclick = () => showChat(id);

  const remove = document.createElement("button");
  remove.className = "delete";
  remove.textContent = "Delete";
  remove.setAttribute("aria-label", `Delete ${title}`);
  remove.onblur = () => { remove.textContent = "Delete"; remove.classList.remove("sure"); };
  remove.onclick = async () => {
    if (!remove.classList.contains("sure")) {
      remove.textContent = "Sure?";
      remove.classList.add("sure");
      remove.focus();
      return;
    }
    if (live?.chat === id) await api.stop();
    await api.delete_chat(id);
    if (openChat === id) showChat(null);
    else showChats();
  };

  row.append(name, remove);
  return row;
}

async function showChat(id) {
  openChat = id;
  notify("");
  const messages = id ? await api.messages(id) : [];
  if (openChat !== id) return; // another chat was opened meanwhile
  if (live && live.chat === id) messages.length = messages.findLastIndex(({ role }) => role === "user") + 1; // the rest is in live
  find("messages").replaceChildren(...messages.map(({ role, content }) => (role === "step" ? stepRow(JSON.parse(content)) : bubble(role, content))));
  if (live && live.chat === id) find("messages").append(live.element);
  find("welcome").hidden = messages.length > 0 || Boolean(id && live?.chat === id);
  find("scroll").scrollTop = find("scroll").scrollHeight;
  find("input").focus();
  showChats();
}

// ---------- Messages ----------

function bubble(role, text) {
  const element = document.createElement("article");
  element.className = `message ${role}`;
  if (role === "user") element.textContent = text;
  else element.innerHTML = formatMessage(text);
  return element;
}

// Shows what a tool did. Click it to see exactly what it returned.
function stepRow({ title, result, files }) {
  const row = document.createElement("div");
  const details = document.createElement("details");
  details.className = "step";
  const summary = document.createElement("summary");
  summary.textContent = title;
  const output = document.createElement("pre");
  output.textContent = result;
  details.append(summary, output);
  row.append(details);

  if (files.length) {
    const list = document.createElement("div");
    list.className = "files";
    list.append(...files.map((file) => {
      const button = document.createElement("button");
      button.className = "file";
      button.title = file.path || file.url || file.name;
      const about = document.createElement("span");
      about.textContent = file.about;
      button.append(file.name, about);
      button.onclick = async () => notify((await (file.drawing ? api.open_drawing(file.drawing) : file.url ? api.open_page(file.url) : api.open_file(file.path))) || "");
      return button;
    }));
    row.append(list);
  }
  return row;
}

// Shows exactly what will happen and waits for a click. Return never approves it.
function showCard({ id, title, detail, note, button }) {
  addStep(null);
  const card = live.card = document.createElement("section");
  card.className = "card";
  card.setAttribute("aria-label", "Approval needed");
  const heading = document.createElement("h2");
  heading.textContent = title;
  const exact = document.createElement("pre");
  exact.textContent = detail;
  const about = document.createElement("p");
  about.textContent = note;

  const [yes, no] = [button, "Don't"].map((text) => {
    const choice = document.createElement("button");
    choice.type = "button";
    choice.textContent = text;
    choice.onclick = () => {
      card.querySelectorAll("button").forEach((each) => { each.disabled = true; });
      api.decide(id, choice === yes);
    };
    return choice;
  });
  yes.className = "yes";
  yes.disabled = true; // a click meant for something else must not land here
  setTimeout(() => { yes.disabled = false; }, 700);

  card.append(heading, exact, about, yes, no);
  live.writing.before(card);
  live.stage = "Waiting for you";
  drawLive();
  card.scrollIntoView({ block: "nearest" });
}

// The briefing's list of unused apps. Nothing waits for it: only what stays ticked is closed, and only by a click.
function showOffer({ id, apps }) {
  const card = document.createElement("section");
  card.className = "card";
  const heading = document.createElement("h2");
  heading.textContent = apps.length > 1 ? "Close these apps?" : "Close this app?";
  const rows = apps.map(({ name, since }) => {
    const row = document.createElement("label");
    const tick = Object.assign(document.createElement("input"), { type: "checkbox", checked: true, value: name });
    const last = document.createElement("span");
    last.textContent = since;
    row.append(tick, name, last);
    return row;
  });
  const [yes, no] = ["Close ticked", "Not now"].map((text) => {
    const choice = Object.assign(document.createElement("button"), { type: "button", textContent: text });
    choice.onclick = async () => {
      card.querySelectorAll("button, input").forEach((each) => { each.disabled = true; });
      const ticked = choice === yes ? [...card.querySelectorAll(":checked")].map((each) => each.value) : [];
      card.replaceWith(bubble("assistant", await api.close_offered(id, ticked)));
    };
    return choice;
  });
  yes.className = "yes";
  yes.disabled = true; // a click meant for something else must not land here
  setTimeout(() => { yes.disabled = false; }, 700);
  card.append(heading, ...rows, yes, no);
  find("messages").append(card);
  card.scrollIntoView({ block: "nearest" });
}

function startLive(chat) {
  live = { chat, text: "", stage: "Thinking", element: document.createElement("div"), writing: bubble("assistant", "") };
  live.element.append(live.writing);
}

async function send(text, aloud = false) {
  if (live || !text.trim()) return;
  const mode = document.querySelector("[name=mode]:checked").value;
  const chat = openChat;
  startLive(chat);
  notify("");
  find("welcome").hidden = true;
  const question = bubble("user", text.trim());
  find("messages").append(question, live.element);
  find("input").value = "";
  resizeInput();
  drawLive();
  find("scroll").scrollTop = find("scroll").scrollHeight;

  const result = await api.send(chat, text, mode, aloud);
  if (result.error) {
    question.remove();
    live.element.remove();
    live = null;
    find("input").value = text;
    resizeInput();
    find("welcome").hidden = find("messages").childElementCount > 0;
    drawStatus();
    notify(result.error);
    return;
  }
  if (live) live.chat = result.chat_id;
  if (openChat === chat) openChat = result.chat_id;
  showChats();
}

// Python calls this for every piece of news.
function receive(event) {
  if (event.kind === "status") {
    modelStatus = event.status;
    drawLive();
  } else if (event.kind === "done") {
    finish(event);
  } else if (event.kind === "choose") { // the first time the app runs
    firstSteps();
  } else if (event.kind === "fetch") {
    fetching = event.text;
    if (event.problem) notify(event.problem);
    find("model-button").hidden = !event.problem;
    drawStatus();
  } else if (event.kind === "settings") {
    personalise();
  } else if (event.kind === "offer") {
    if (openChat === event.chat_id) showOffer(event.piece);
  } else if (event.kind === "voice") {
    if (event.small === small) hear(event);
  } else if (event.kind === "talk") {
    if (small) talk(event.on);
  } else if (event.kind === "hello") {
    if (small && talks()) find("messages").append(bubble("assistant", event.text));
  } else {
    if (event.kind === "asked" && talks()) openChat = event.chat_id;
    if (!live) { // the question was asked in the other window, or aloud
      startLive(event.chat_id);
      if (openChat === event.chat_id) showChat(openChat);
    }
    live.chat = event.chat_id;
    if (event.kind === "card") {
      showCard(event.piece);
    } else if (event.kind === "decided") {
      live.card?.remove();
      live.card = null;
      live.stage = "Working";
    } else {
      if (event.kind === "step") addStep(event.piece);
      else if (event.kind === "text") live.text += event.piece;
      live.stage = live.text ? "Writing" : "Thinking";
    }
    if (!live.waitingToDraw) {
      live.waitingToDraw = true;
      requestAnimationFrame(drawLive);
    }
  }
}

// Finish the text so far, show the step if there is one, and carry on writing below it.
function addStep(step) {
  if (live.text) live.writing.innerHTML = formatMessage(live.text);
  else live.writing.remove();
  live.text = "";
  live.writing = bubble("assistant", "");
  live.card?.remove();
  live.card = null;
  if (step) live.element.append(stepRow(step));
  live.element.append(live.writing);
}

function drawLive() {
  if (live) {
    live.waitingToDraw = false;
    const scroll = find("scroll");
    const atBottom = scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 60;
    if (live.text) live.writing.innerHTML = formatMessage(live.text);
    else live.writing.innerHTML = live.card ? "" : `<p class="waiting">${live.stage === "Working" ? "Working…" : modelStatus === "ready" ? "Thinking…" : "Waking up the model…"}</p>`;
    if (atBottom) scroll.scrollTop = scroll.scrollHeight;
  }
  drawStatus();
}

function finish({ chat_id, error, task }) {
  const ended = live;
  live = null;
  if (ended?.text) ended.writing.innerHTML = formatMessage(ended.text);
  else ended?.writing.remove();
  ended?.card?.remove();
  if (error && openChat === chat_id) notify(error);
  if (task && ended) ended.element.append(verdict(task));
  drawStatus();
  showChats();
}

function drawStatus() {
  find("status").textContent = fetching || (live && (live.card || modelStatus === "ready") ? live.stage : STATUS[modelStatus]);
  if (talks()) find("listening-text").textContent = talking || (speaking ? "Talking" : live?.card ? "Click to answer" : live ? (modelStatus === "ready" ? "Thinking" : "Waking up") : "");
  find("send").textContent = live ? "Stop" : "Send";
  find("send").classList.toggle("stop", Boolean(live));
}

function notify(text) {
  find("notice").textContent = text;
}

// ---------- Voice ----------

const talks = () => document.body.classList.contains("talk"); // the bubble shows only the latest words, and nothing to type in

function talk(on) {
  document.body.classList.toggle("talk", on);
  find("stop-listening").textContent = on ? "End" : "Cancel";
  if (on) { openChat = null; notify(""); find("messages").replaceChildren(); }
  else find("listening").hidden = !talking;
  drawStatus();
}

let talking = ""; // "", then "Starting", then "Listening" while the microphone is on, then "Writing it down"
let speaking = false;
let holding;      // held down, not just clicked: undefined, or a timer, or true
let opening = Promise.resolve(); // the last press reached the microphone, so nothing overtakes it

function startTalking() {
  if (live?.card) return notify("Answer the card first. It needs a click.");
  if (talking) return;
  notify("");
  hear({ event: "starting" });
  wake();
  opening = api.listen(small);
}

function doneTalking() {
  opening.then(() => api.finish_listening());
}

// Works at any moment, and shows at once, whatever the microphone is doing.
function stopTalking() {
  hear({ event: "cancelled" });
  opening.then(() => api.stop_listening());
}

// News from the microphone. What was said is sent exactly like a typed message.
function hear({ event, text, value }) {
  if (event === "level") {
    find("level").style.setProperty("--loud", value);
    return;
  }
  if (["speaking", "listening", "said", "hushed", "off"].includes(event)) {
    speaking = event === "speaking";
    find("quiet").hidden = !speaking;
    drawStatus();
  }
  if (["speaking", "said", "hushed"].includes(event)) return;
  if (event === "heard" && !talking) return; // cancelled while it was being written down
  if (event === "off" && talking) notify("The microphone stopped. Please try again.");
  talking = { starting: "Starting", listening: "Listening", hearing: "Writing it down" }[event] || "";
  find("listening").hidden = !talking;
  find("listening-text").textContent = talking;
  find("listening").classList.toggle("on", talking === "Listening");
  find("talk").classList.toggle("on", talking === "Listening");
  find("talk").setAttribute("aria-label", talking === "Listening" ? "Done talking" : "Talk");
  drawStatus();
  if (event === "problem") notify(text);
  if (event === "heard" && !text) notify("I did not hear anything. Try again a little closer to the microphone.");
  if (event === "heard" && text) {
    if (live) { find("input").value = text; resizeInput(); } // the last answer has not quite stopped
    else send(text, true);
  }
}

find("talk").onpointerdown = () => {
  if (talking === "Listening") return doneTalking();
  startTalking();
  holding = setTimeout(() => { holding = true; opening.then(() => api.hold_listening()); }, 400);
};
window.addEventListener("pointerup", () => {
  if (holding === true) doneTalking();
  clearTimeout(holding);
  holding = undefined;
});
find("talk").onclick = (event) => { if (!event.detail) talking === "Listening" ? doneTalking() : startTalking(); }; // the keyboard
find("stop-listening").onclick = () => (talks() ? api.end_talk() : stopTalking());
find("quiet").onclick = () => api.hush();
for (const button of document.querySelectorAll(".mute")) button.onclick = () => api.change_voice("speak", button.classList.contains("on"));

function showMute(muted, voice) {
  for (const button of document.querySelectorAll(".mute")) {
    button.classList.toggle("on", muted);
    button.hidden = !voice;
    button.title = button.ariaLabel = muted ? "Muted. Click to hear me again" : "Mute: answer only on the screen";
    if (!button.firstElementChild) button.textContent = muted ? "Unmute" : "Mute";
  }
}
for (const name of ["voice", "wake", "speak", "hands_free"]) find(name).onchange = (event) => api.change_voice(name, event.target.checked);

find("speaker").onchange = (event) => api.change_voice("speaker", event.target.value);
find("try-voice").onclick = () => api.try_voice();

// ---------- Folders ----------

async function showFolders(problem = "") {
  const folders = await api.folders();
  find("choose-folders").hidden = folders.length > 0;
  find("folder-problem").textContent = problem;
  find("folder-list").replaceChildren(...folders.map((folder) => {
    const item = document.createElement("li");
    const remove = document.createElement("button");
    remove.textContent = "Remove";
    remove.setAttribute("aria-label", `Remove ${folder}`);
    remove.onclick = async () => { await api.remove_folder(folder); showFolders(); };
    item.append(folder, remove);
    return item;
  }));
}

find("folders-button").onclick = find("choose-folders").onclick = () => { showFolders(); find("folders").showModal(); };
find("add-folder").onclick = async () => showFolders((await api.add_folder()) || "");
find("close-folders").onclick = () => find("folders").close();

// ---------- Settings ----------

// Greets the user by name. Both windows do this at the start and whenever the settings change.
async function personalise() {
  const { call_me, name, creature, internet, voice, speak } = await api.settings();
  showMute(speak !== "on", voice === "on");
  find("speak").checked = speak === "on";
  find("privacy").textContent = internet === "on" ? "Your chats and files stay on this Mac. Only search words go out." : "Everything you type stays on this Mac.";
  find("hello").textContent = `Hey${call_me ? ` ${call_me}` : ""}! What are we doing today?`;
  find("input").placeholder = `Message ${name}`;
  find("name-tag").textContent = name;
  document.body.dataset.creature = creature;
  find("talk").hidden = voice !== "on";
}

function choice(name, value, label, checked) {
  const row = document.createElement("label");
  const input = document.createElement("input");
  Object.assign(input, { type: "radio", name, value, checked });
  const text = document.createElement("span");
  text.textContent = label;
  row.append(input, text);
  return row;
}

async function showSettings() {
  const { theme, tone, tones, internet, ask, voice, wake: call, speak, hands_free, speaker, voices, login, briefing, keep_open, routines, ...chosen } = await api.settings();
  find("login").checked = login;
  find("briefing").checked = briefing === "on";
  find("keep-open").value = keep_open;
  find("routine-problem").textContent = "";
  find("routine-list").replaceChildren(...routines.map((routine) => {
    const row = document.createElement("li");
    const remove = Object.assign(document.createElement("button"), { textContent: "Remove", ariaLabel: `Remove ${routine}` });
    remove.onclick = async () => { await api.change_routines("remove", routine); row.remove(); };
    row.append(routine, remove);
    return row;
  }));
  find("hands_free").checked = hands_free === "on";
  find("speaker").replaceChildren(new Option("The character's own", "own"), ...voices.map((name) => new Option(name, name)));
  find("speaker").value = speaker;
  find("voice").checked = voice === "on";
  find("wake").checked = call === "on";
  find("speak").checked = speak === "on";
  find("internet").checked = internet === "on";
  find("ask").checked = ask === "on";
  document.querySelector(`[name=theme][value=${theme}]`).checked = true;
  find("tones").replaceChildren(find("tones").firstElementChild, ...Object.entries(tones).map(([id, label]) => choice("tone", id, label, id === tone)));
  for (const field of [...find("manner").elements, ...find("browsing").elements]) if (field.name in chosen) field.value = chosen[field.name];
  await showCompanion();
}

async function showCompanion() {
  const chosen = await api.companion();
  find("companion-choices").hidden = !chosen;
  find("companion-problem").textContent = chosen ? "" : "The character could not start. The chat is not affected.";
  if (!chosen) return;
  find("creatures").replaceChildren(...chosen.creatures.map(({ id, name, about, picture }) => {
    const label = choice("creature", id, about, id === chosen.creature);
    label.firstElementChild.autofocus = id === chosen.creature;
    label.firstElementChild.onchange = () => api.change_companion("creature", id);
    const image = document.createElement("img");
    image.src = picture;
    image.alt = "";
    const title = document.createElement("strong");
    title.textContent = name;
    label.firstElementChild.after(image, title);
    return label;
  }));
  find("companion-shown").checked = chosen.shown;
  find("companion-on-top").checked = chosen.on_top;
  const height = find("companion-height");
  height.min = chosen.smallest;
  height.max = chosen.largest;
  height.value = chosen.height;
  find("companion-sizes").replaceChildren(...Object.entries(chosen.sizes).map(([name, points]) => {
    const button = document.createElement("button");
    button.textContent = name;
    button.onclick = async () => { await api.change_companion("height", points); height.value = points; };
    return button;
  }));
}

find("settings-button").onclick = async () => {
  if (find("settings").open) return;
  await showSettings();
  find("settings").showModal();
  find("settings").scrollTop = 0;
};
find("settings").onclose = async () => { // closing without choosing keeps the one on the desktop
  const picked = document.querySelector("[name=creature]:checked");
  if (picked) await api.change_companion("creature", picked.value);
  api.change_manner(Object.fromEntries(new FormData(find("manner"))));
  await api.change_browsing(Object.fromEntries(new FormData(find("browsing"))));
  await personalise();
  firstSteps();
};
document.querySelectorAll("[name=theme]").forEach((input) => { input.onchange = () => api.change_theme(input.value); });
find("internet").onchange = (event) => api.change_internet(event.target.checked);
for (const name of ["login", "briefing"]) find(name).onchange = async (event) => { find("routine-problem").textContent = (await api.change_routines(name, event.target.checked)) || ""; };
find("keep-open").onchange = (event) => api.change_routines("keep_open", event.target.value);
find("ask").onchange = (event) => api.change_asking(event.target.checked);
find("play").onclick = (event) => { if (event.target.value) api.play(event.target.value); };
find("companion-shown").onchange = (event) => api.change_companion("shown", event.target.checked);
find("companion-on-top").onchange = (event) => api.change_companion("on_top", event.target.checked);
find("companion-height").oninput = (event) => api.change_companion("height", Number(event.target.value), false); // saved on release
find("companion-height").onchange = (event) => api.change_companion("height", Number(event.target.value));
find("manner").onsubmit = find("browsing").onsubmit = (event) => { event.preventDefault(); find("settings").close(); };
find("close-settings").onclick = () => find("settings").close();

// ---------- The first time ----------

// In a copy made for a test, signing in and agreeing to the terms. Then getting the model and choosing a character. One screen at a time.
async function firstSteps() {
  if (small) return;
  const [model, { creature }, test, ready] = await Promise.all([api.model_state(), api.settings(), api.testing(), api.companion()]);
  locked = test.locked;
  if (locked) { if (!find("testing").open) showTesting(); return; }
  find("testing-button").hidden = !test.available;
  find("model-button").hidden = !model.needed || Boolean(fetching) || model.begun;
  if (model.needed && model.begun) api.get_model(); // the user said yes before Wisp was closed
  if (document.querySelector("dialog[open]")) return;
  if (model.needed && !model.begun && !askedForModel) showModel(model);
  else if (!creature && ready) find("settings-button").click();
}

let askedForModel = false;
let locked = false; // until this tester signed in and agreed. Python does nothing before that either

function showModel({ size, free, fits }) {
  askedForModel = true;
  find("model-size").textContent = size;
  find("model-room").textContent = fits ? `This Mac has ${free} GB free.` : `This Mac has only ${free} GB free, which is not enough. Free some space first.`;
  find("model-get").disabled = !fits;
  find("model").showModal();
}

find("model-button").onclick = async () => showModel(await api.model_state());
find("model-later").onclick = () => find("model").close();
find("model-get").onclick = async () => { await api.get_model(); find("model").close(); };
find("model").onclose = firstSteps;

// ---------- Taking part in the test ----------

let testing; // what Python knows about it, once the screen was open. Nothing is ticked beforehand, and only a click counts.

async function showTesting() {
  if (!small && !find("testing").open) find("testing").showModal();
  testing = await api.testing();
  find("join").hidden = testing.joined;
  find("joined").hidden = !testing.joined;
  if (testing.joined) return showRecord();
  find("told").replaceChildren(...Object.entries(testing.told).flatMap(([title, lines]) => {
    const list = document.createElement("ul");
    list.append(...lines.map((line) => Object.assign(document.createElement("li"), { textContent: line })));
    return [Object.assign(document.createElement("h3"), { textContent: title }), list];
  }));
  find("asked").replaceChildren(...Object.entries(testing.asked).map(([name, line]) => {
    const label = document.createElement("label");
    label.append(Object.assign(document.createElement("input"), { type: "checkbox", name }), Object.assign(document.createElement("span"), { textContent: line }));
    return label;
  }));
  find("with-google").hidden = !testing.google;
  find("by-hand").hidden = testing.google;
  find("signed-in").textContent = find("join-problem").textContent = "";
  find("testing").scrollTop = 0;
}

async function showRecord() {
  const lines = await api.test_record();
  const judged = Object.fromEntries(lines.filter(({ kind }) => kind === "verdict").map(({ id, worked }) => [id, worked]));
  const shown = lines.filter(({ kind }) => kind !== "verdict").reverse();
  find("joined-as").textContent = `You take part as ${testing.person.name}, ${testing.person.email}. This is what is written down, newest first. Send the file whenever you like.`;
  find("test-list").replaceChildren(...shown.map((line) => {
    const title = line.kind === "task" ? `${line.time.slice(0, 16).replace("T", " ")}  ${line.asked}  ·  ${line.outcome}` : `${line.time.slice(0, 16).replace("T", " ")}  Problem with the ${line.where}`;
    const plain = Object.entries(line).map(([name, value]) => `${name.replaceAll("_", " ")}: ${typeof value === "object" ? JSON.stringify(value) : value}`);
    const row = stepRow({ title, result: plain.join("\n"), files: [] });
    if (line.kind === "task") row.append(judged[line.id] ? Object.assign(document.createElement("p"), { textContent: judged[line.id] === "yes" ? "You said it worked." : "You said it did not work." }) : verdict(line.id));
    return row;
  }));
  if (!shown.length) find("test-list").textContent = "Nothing yet. Ask Wisp something.";
}

// Only the tester knows whether Wisp did what they meant.
function verdict(task) {
  const row = Object.assign(document.createElement("form"), { className: "verdict" });
  const button = (text, act) => Object.assign(document.createElement("button"), { type: "button", textContent: text, onclick: act });
  const thanks = () => row.replaceChildren("Thanks, noted.");
  row.append("Did that work?", button("Yes", () => { api.judge(task, true); thanks(); }), button("No", () => {
    api.judge(task, false);
    const note = Object.assign(document.createElement("input"), { placeholder: "What went wrong?", maxLength: 500, ariaLabel: "What went wrong?" });
    row.onsubmit = (event) => { event.preventDefault(); if (note.value.trim()) api.judge(task, false, note.value); thanks(); };
    row.replaceChildren(note, Object.assign(document.createElement("button"), { textContent: "Save" }));
    note.focus();
  }));
  return row;
}

find("testing-button").onclick = showTesting;
find("google").onclick = async () => {
  if (find("google").textContent === "Cancel") return api.cancel_sign_in();
  find("google").textContent = "Cancel";
  find("signed-in").textContent = "Sign in on Google's page in your browser, then come back here.";
  const { name, email, error } = await api.sign_in();
  find("google").textContent = error ? "Sign in with Google" : "Use another account";
  find("signed-in").textContent = error || `Signed in as ${name}, ${email}`;
};
find("join").onsubmit = async (event) => {
  event.preventDefault();
  const form = find("join");
  const ticks = Object.fromEntries(Object.keys(testing.asked).map((name) => [name, form.elements[name].checked]));
  const problem = await api.join_test(ticks, form.elements.name.value, form.elements.email.value);
  if (problem) {
    find("join-problem").textContent = problem;
    find("testing").scrollTop = problem.includes("boxes") ? find("testing").scrollHeight : 0; // to what is missing
  } else {
    locked = false;
    find("testing").close();
    firstSteps();
  }
};
find("close-wisp").onclick = () => api.close_wisp();
find("testing").oncancel = (event) => { if (locked) event.preventDefault(); };
find("testing").onclose = () => {
  api.cancel_sign_in();
  if (locked) showTesting();
};
find("close-testing").onclick = () => find("testing").close();
find("save-test").onclick = async () => { find("saved-file").textContent = await api.save_test_file(); };
find("leave-test").onblur = () => { find("leave-test").textContent = "Stop and delete"; };
find("leave-test").onclick = async () => {
  if (find("leave-test").textContent === "Stop and delete") { find("leave-test").textContent = "Delete it and close Wisp?"; return find("leave-test").focus(); }
  api.leave_test();
};

// Mistakes in this page are worth knowing too.
let pageProblems = 0;
const report = (what) => { if (api && pageProblems++ < 20) api.page_problem(String(what)); };
window.addEventListener("error", ({ message, filename, lineno }) => report(`${message} (${String(filename).split("/").pop()}, line ${lineno})`));
window.addEventListener("unhandledrejection", ({ reason }) => report(reason));

// ---------- Activity ----------

find("activity-button").onclick = async () => {
  const rows = (await api.activity()).map(({ time, action, details, decision, result }) =>
    stepRow({ title: `${time.slice(0, 16)}  ${action}`, result: [`Approval: ${decision}`, details, result].filter(Boolean).join("\n\n"), files: [] }));
  find("activity-list").replaceChildren(...rows);
  if (!rows.length) find("activity-list").textContent = "Nothing yet.";
  find("activity").showModal();
};
find("close-activity").onclick = () => find("activity").close();

// ---------- Buttons and keys ----------

// Get the model ready as soon as a message is started. Python does nothing if it already is.
function wake() {
  api.wake(openChat);
}

// The bubble is as tall as the conversation, up to a limit.
function fitBubble() {
  const { paddingTop, paddingBottom } = getComputedStyle(find("scroll"));
  const around = innerHeight - find("scroll").clientHeight + parseFloat(paddingTop) + parseFloat(paddingBottom);
  api.fit_small(around + find("welcome").offsetHeight + find("messages").offsetHeight);
}

function resizeInput() {
  const input = find("input");
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
}

find("composer").onsubmit = (event) => {
  event.preventDefault();
  if (live) api.stop();
  else send(find("input").value);
};
find("input").oninput = (event) => {
  resizeInput();
  if (speaking) api.hush(); // typing interrupts it too
  if (find("input").value.length < 2 || event.inputType === "insertFromPaste") wake();
};
find("input").onkeydown = (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!live) send(find("input").value);
  }
};
find("new-chat").onclick = find("small-new").onclick = () => showChat(null);
find("open-full").onclick = () => api.open_full(openChat);
find("close-small").onclick = () => api.close_small();
find("search").oninput = showChats;
find("messages").onclick = async (event) => {
  const button = event.target.closest(".code button");
  if (!button) return;
  await navigator.clipboard.writeText(button.nextElementSibling.textContent);
  button.textContent = "Copied";
  setTimeout(() => { button.textContent = "Copy"; }, 1500);
};
document.querySelectorAll(".example").forEach((button) => {
  button.onclick = () => send(button.textContent);
});
document.onkeydown = (event) => {
  if (locked) return;
  if (event.metaKey && event.key === "n") { event.preventDefault(); showChat(null); }
  if (event.metaKey && event.key === "f") { event.preventDefault(); find("search").focus(); }
  if (event.metaKey && event.key === "," && !small) { event.preventDefault(); find("settings-button").click(); }
  if (event.key === "Escape" && talks()) api.end_talk();
  else if (event.key === "Escape" && talking) stopTalking();
  else if (event.key === "Escape" && live) api.stop();
  else if (event.key === "Escape" && speaking) api.hush();
  else if (event.key === "Escape" && small) api.close_small();
};
if (small) window.onfocus = () => find("input").focus();

window.addEventListener("pywebviewready", async () => {
  api = window.pywebview.api;
  modelStatus = await api.status();
  drawStatus();
  personalise().then(firstSteps);
  showFolders();
  showChat(null);
  if (small) [find("welcome"), find("messages"), find("composer")].forEach((part) => new ResizeObserver(fitBubble).observe(part));
});
