// The whiteboard. show() gets boxes and arrows from board.py, arrange() finds a place for each, paint() draws them. Afterwards the user can change everything.
"use strict";

const find = (id) => document.getElementById(id);
const paper = find("paper");
const drawing = find("drawing");
const ruler = document.createElement("canvas").getContext("2d");
const mean = (numbers) => numbers.reduce((sum, number) => sum + number, 0) / numbers.length;

let board = { title: "", boxes: [], arrows: [], strokes: [], bars: [] };
let past = [];        // earlier versions, for Undo
let view = { x: -400, y: -250, w: 800, h: 500 };
let tool = "move";

function show(given) {
  if (board.boxes.length || board.strokes.length) remember();
  board = { title: given.title || "", boxes: given.boxes || [], arrows: given.arrows || [], strokes: [], bars: given.bars || [] };
  const led = new Set(board.arrows.map((arrow) => arrow.to));
  const leads = new Set(board.arrows.map((arrow) => arrow.from));
  board.boxes.forEach((box, number) => {
    const flow = given.kind === "flowchart" && board.boxes.length > 1;
    box.look = given.kind === "mindmap" ? (led.has(number) ? "box" : "end") : box.text.endsWith("?") ? "question" : flow && !(led.has(number) && leads.has(number)) ? "end" : "box";
    measure(box);
  });
  arrange(given.kind === "mindmap");
  paint();
  fit();
}

// ---------- Sizes and places ----------

function measure(box) {
  ruler.font = "15px -apple-system, system-ui, sans-serif";
  box.lines = [""];
  for (const word of box.text.split(" ")) {
    const last = box.lines.at(-1);
    const longer = last ? `${last} ${word}` : word;
    if (last && ruler.measureText(longer).width > 170) box.lines.push(word);
    else box.lines[box.lines.length - 1] = longer;
  }
  const words = Math.max(...box.lines.map((line) => ruler.measureText(line).width));
  const question = box.look === "question";
  box.w = Math.max(question ? words * 1.35 + 60 : words + 40, 90);
  box.h = question ? box.lines.length * 32 + 44 : box.lines.length * 20 + 26;
}

// Every box goes one row after the boxes that lead to it. Rows go down the page, or across it for a mind map.
function arrange(across) {
  const { boxes, arrows } = board;
  if (!boxes.length) return;

  const back = new Set(); // arrows that return to an earlier step
  const seen = [];
  const visit = (number) => {
    seen[number] = "open";
    arrows.forEach((arrow, a) => {
      if (arrow.from !== number) return;
      if (seen[arrow.to] === "open") back.add(a);
      else if (!seen[arrow.to]) visit(arrow.to);
    });
    seen[number] = "done";
  };
  const led = new Set(arrows.map((arrow) => arrow.to));
  [...boxes.keys()].sort((a, b) => led.has(a) - led.has(b) || a - b).forEach((number) => seen[number] || visit(number));

  const row = boxes.map(() => 0);
  for (let changed = true; changed;) {
    changed = false;
    arrows.forEach(({ from, to }, a) => {
      if (!back.has(a) && row[to] <= row[from]) { row[to] = row[from] + 1; changed = true; }
    });
  }

  // An arrow that skips rows gets a small place of its own in each, so that it goes round the boxes there
  const cells = boxes.map((box, number) => ({ row: row[number], breadth: across ? box.h : box.w, near: [], at: 0 }));
  const ways = arrows.map(({ from, to }, a) => {
    if (back.has(a)) return [];
    const way = [from];
    for (let r = row[from] + 1; r < row[to]; r++) way.push(cells.push({ row: r, breadth: 16, near: [], at: 0 }) - 1);
    way.push(to);
    for (let n = 1; n < way.length; n++) { cells[way[n]].near.push(way[n - 1]); cells[way[n - 1]].near.push(way[n]); }
    return way.slice(1, -1);
  });
  const rows = [];
  cells.forEach((cell, number) => (rows[cell.row] ??= []).push(number));

  // Boxes near what they are connected to, first in order, then in place
  for (let pass = 0; pass < 8; pass++) {
    for (const list of pass % 2 ? [...rows].reverse() : rows) {
      list.forEach((number, place) => { cells[number].at = place; });
    }
    for (const list of pass % 2 ? [...rows].reverse() : rows) {
      const wish = new Map(list.map((number) => {
        const near = cells[number].near.filter((other) => pass % 2 ? cells[other].row > cells[number].row : cells[other].row < cells[number].row);
        return [number, near.length ? mean(near.map((other) => cells[other].at / rows[cells[other].row].length)) : cells[number].at / list.length];
      }));
      list.sort((a, b) => wish.get(a) - wish.get(b));
      list.forEach((number, place) => { cells[number].at = place; });
    }
  }
  const gap = across ? 22 : 44;
  for (const list of rows) {
    let edge = 0;
    for (const number of list) { cells[number].at = edge + cells[number].breadth / 2; edge += cells[number].breadth + gap; }
    for (const number of list) cells[number].at -= edge / 2;
  }
  for (let pass = 0; pass < 24; pass++) {
    for (const list of pass % 2 ? [...rows].reverse() : rows) {
      const wish = list.map((number) => cells[number].near.length ? mean(cells[number].near.map((other) => cells[other].at)) : cells[number].at);
      let edge = -Infinity;
      list.forEach((number, place) => {
        cells[number].at = Math.max(wish[place], edge + cells[number].breadth / 2);
        edge = cells[number].at + cells[number].breadth / 2 + gap;
      });
      const shift = mean(list.map((number, place) => wish[place] - cells[number].at));
      for (const number of list) cells[number].at += shift;
    }
  }

  let depth = 0;
  rows.forEach((list, r) => {
    const deepest = Math.max(...list.map((number) => boxes[number] ? (across ? boxes[number].w : boxes[number].h) : 0));
    for (const number of list) cells[number].deep = depth + deepest / 2;
    depth += deepest + (across ? 70 : 58);
  });
  const point = (number) => across ? [cells[number].deep, cells[number].at] : [cells[number].at, cells[number].deep];
  boxes.forEach((box, number) => { [box.x, box.y] = point(number); });
  let side = Math.max(...boxes.map((box) => box.x + box.w / 2), ...cells.map((_, number) => point(number)[0])) + 36;
  arrows.forEach((arrow, a) => {
    arrow.way = ways[a].map(point);
    if (back.has(a)) { // round the right-hand side
      arrow.way = [[side, boxes[arrow.from].y + 6], [side, boxes[arrow.to].y - 6]];
      side += 26;
    }
  });
}

// ---------- Drawing ----------

function make(name, parent, attributes = {}, text) {
  const part = parent.appendChild(document.createElementNS(paper.namespaceURI, name));
  for (const [key, value] of Object.entries(attributes)) part.setAttribute(key, value);
  if (text !== undefined) part.textContent = text;
  return part;
}

function paint() {
  drawing.replaceChildren();
  board.arrows.forEach((arrow, number) => paintArrow(arrow, make("g", drawing, { "data-arrow": number })));
  board.boxes.forEach((box, number) => {
    const group = make("g", drawing, { "data-box": number });
    const { x, y, w, h } = box;
    if (box.look === "question") make("path", group, { class: "box question", d: `M${x} ${y - h / 2}L${x + w / 2} ${y}L${x} ${y + h / 2}L${x - w / 2} ${y}Z` });
    else make("rect", group, { class: `box ${box.look}`, x: x - w / 2, y: y - h / 2, width: w, height: h, rx: box.look === "end" ? Math.min(h / 2, 24) : 9 });
    box.lines.forEach((line, place) => make("text", group, { x, y: y + (place - (box.lines.length - 1) / 2) * 20 }, line));
  });
  board.strokes.forEach((stroke, number) => {
    const group = make("g", drawing, { "data-stroke": number });
    for (const look of ["pen", "hit"]) make("path", group, { class: look, d: `M${stroke.join("L")}` });
  });
  paintBars();
  if (board.title) {
    const all = drawing.getBBox();
    make("text", drawing, { class: "title", x: board.bars.length ? 0 : all.x + all.width / 2, y: all.y - 34 }, board.title);
  }
}

function paintArrow(arrow, group) {
  const from = board.boxes[arrow.from], to = board.boxes[arrow.to];
  const way = arrow.way || [];
  const points = [edge(from, way[0] || [to.x, to.y]), ...way, edge(to, way.at(-1) || [from.x, from.y])];
  let path = `M${points[0]}`;
  for (let n = 1; n < points.length - 1; n++) path += `L${towards(points[n], points[n - 1], 14)}Q${points[n]} ${towards(points[n], points[n + 1], 14)}`;
  const [tip, before] = [points.at(-1), points.at(-2)];
  const turn = Math.atan2(tip[1] - before[1], tip[0] - before[0]);
  path += `L${towards(tip, before, 8)}`;
  for (const look of ["arrow", "hit"]) make("path", group, { class: look, d: path });
  const corner = (angle) => [tip[0] - 12 * Math.cos(turn + angle), tip[1] - 12 * Math.sin(turn + angle)];
  make("path", group, { class: "tip", d: `M${tip}L${corner(0.42)}L${corner(-0.42)}Z` });
  if (!arrow.text) return;
  ruler.font = "600 13px -apple-system, system-ui, sans-serif";
  const width = ruler.measureText(arrow.text).width + 10;
  const [x, y] = [(points[0][0] + points[1][0]) / 2, (points[0][1] + points[1][1]) / 2];
  make("rect", group, { class: "label", x: x - width / 2, y: y - 10, width, height: 20 });
  make("text", group, { x, y }, arrow.text);
}

// Where the line from the middle of a box to a point leaves the box
function edge(box, [x, y]) {
  const [dx, dy] = [x - box.x || 0.01, y - box.y];
  const share = box.look === "question" ? 1 / (Math.abs(dx) / (box.w / 2) + Math.abs(dy) / (box.h / 2)) : Math.min(box.w / 2 / Math.abs(dx), box.h / 2 / Math.abs(dy || 0.01));
  return [box.x + dx * share, box.y + dy * share];
}

function towards([x, y], [toX, toY], distance) {
  const length = Math.hypot(toX - x, toY - y) || 1;
  const share = Math.min(distance / length, 0.5);
  return [x + (toX - x) * share, y + (toY - y) * share];
}

function paintBars() {
  const most = Math.max(...board.bars.map((bar) => bar.value), 0) || 1;
  board.bars.forEach(({ text, value }, number) => {
    const y = number * 42;
    make("text", drawing, { class: "right", x: -14, y }, text);
    make("rect", drawing, { class: "bar", x: 0, y: y - 13, width: Math.max((value / most) * 420, 2), height: 26, rx: 4 });
    make("text", drawing, { class: "left", x: (value / most) * 420 + 12, y }, value.toLocaleString());
  });
}

// ---------- Looking around ----------

function look() { paper.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`); }

function fit() {
  const all = drawing.getBBox();
  const room = paper.getBoundingClientRect();
  const scale = Math.max((all.width + 80) / room.width, (all.height + 80) / room.height, 0.75);
  view = { w: room.width * scale, h: room.height * scale };
  view.x = all.x + all.width / 2 - view.w / 2;
  view.y = all.y + all.height / 2 - view.h / 2;
  look();
}

function place(event) {
  const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(paper.getScreenCTM().inverse());
  return [Math.round(point.x), Math.round(point.y)];
}

paper.onwheel = (event) => { // two fingers move the board, pinching zooms
  event.preventDefault();
  const scale = view.w / paper.clientWidth;
  if (event.ctrlKey) {
    const [x, y] = place(event);
    const zoom = Math.min(Math.max(Math.exp(event.deltaY / 120), 200 / view.w), 12000 / view.w);
    view = { x: x - (x - view.x) * zoom, y: y - (y - view.y) * zoom, w: view.w * zoom, h: view.h * zoom };
  } else {
    view.x += event.deltaX * scale;
    view.y += event.deltaY * scale;
  }
  look();
};

// ---------- Changing it ----------

function remember() {
  past.push(JSON.stringify(board));
  if (past.length > 60) past.shift();
}

function undo() {
  if (past.length) board = JSON.parse(past.pop());
  paint();
}

const under = (event, kind) => {
  const part = document.elementFromPoint(event.clientX, event.clientY)?.closest?.(`[data-${kind}]`);
  return part ? Number(part.dataset[kind]) : null;
};

paper.onpointerdown = (event) => {
  if (event.button) return;
  write(); // finish any words being typed
  paper.setPointerCapture(event.pointerId);
  const start = place(event);
  const number = under(event, "box");
  const box = board.boxes[number];

  if (tool === "erase") return erase(event);
  if (tool === "box" && !box) return addBox(start);
  if (tool === "pen") {
    remember();
    const stroke = [start];
    board.strokes.push(stroke);
    paper.onpointermove = (move) => { stroke.push(place(move)); paint(); };
  } else if (tool === "arrow" && box) {
    const line = make("path", drawing, { class: "arrow", "pointer-events": "none" });
    paper.onpointermove = (move) => line.setAttribute("d", `M${box.x} ${box.y}L${place(move)}`);
  } else if (box) {
    let moved = false;
    paper.onpointermove = (move) => {
      const [x, y] = place(move);
      if (!moved && Math.hypot(x - start[0], y - start[1]) < 4) return;
      if (!moved) { remember(); moved = true; board.boxes[number] = { ...box }; }
      Object.assign(board.boxes[number], { x: box.x + x - start[0], y: box.y + y - start[1] });
      for (const arrow of board.arrows) if (arrow.from === number || arrow.to === number) arrow.way = [];
      paint();
    };
  } else {
    let last = [event.clientX, event.clientY];
    paper.onpointermove = (move) => {
      const scale = view.w / paper.clientWidth;
      view.x -= (move.clientX - last[0]) * scale;
      view.y -= (move.clientY - last[1]) * scale;
      last = [move.clientX, move.clientY];
      look();
    };
  }
  paper.onpointerup = (up) => {
    paper.onpointermove = paper.onpointerup = null;
    const other = under(up, "box");
    if (tool === "arrow" && box && other !== null && other !== number) {
      remember();
      board.arrows.push({ from: number, to: other, text: "" });
    }
    paint();
  };
};

function addBox([x, y]) {
  remember();
  const box = { text: "", look: "box", x, y };
  measure(box);
  board.boxes.push(box);
  paint();
  edit(box);
}

function erase(event) {
  const [box, arrow, stroke] = ["box", "arrow", "stroke"].map((kind) => under(event, kind));
  if (box === null && arrow === null && stroke === null) return;
  remember();
  if (box !== null) removeBox(box);
  else if (arrow !== null) board.arrows.splice(arrow, 1);
  else board.strokes.splice(stroke, 1);
  paint();
}

function removeBox(number) {
  board.boxes.splice(number, 1);
  board.arrows = board.arrows.filter(({ from, to }) => from !== number && to !== number);
  for (const arrow of board.arrows) for (const end of ["from", "to"]) if (arrow[end] > number) arrow[end] -= 1;
}

// Change the words in a box or on an arrow
let editing = null;
function edit(what, event) {
  const words = find("words");
  const middle = what.lines ? new DOMPoint(what.x, what.y).matrixTransform(paper.getScreenCTM()) : { x: event.clientX, y: event.clientY };
  editing = what;
  words.value = what.text;
  words.hidden = false;
  words.style.left = `${middle.x - 110}px`;
  words.style.top = `${middle.y - 18}px`;
  words.focus();
  words.select();
}

function write() {
  if (!editing) return;
  const [what, text] = [editing, find("words").value.trim()];
  editing = null;
  find("words").hidden = true;
  if (what.lines && !text && !what.text) removeBox(board.boxes.indexOf(what)); // a new box left empty
  else if (text !== what.text && (text || !what.lines)) {
    if (what.text) remember();
    what.text = text;
    if (what.lines) measure(what);
  }
  paint();
}

paper.ondblclick = (event) => {
  const box = under(event, "box"), arrow = under(event, "arrow");
  if (tool === "move" && (box ?? arrow) !== null) edit(box === null ? board.arrows[arrow] : board.boxes[box], event);
};
find("words").onblur = write;
find("words").onkeydown = (event) => { if (event.key === "Enter" || event.key === "Escape") write(); };

// ---------- Buttons ----------

function choose(name) {
  tool = name;
  for (const button of find("tools").children) button.setAttribute("aria-pressed", button.value === name);
}
find("tools").onclick = (event) => event.target.value && choose(event.target.value);
find("undo").onclick = undo;
find("fit").onclick = fit;
find("clear").onclick = () => { remember(); board = { title: "", boxes: [], arrows: [], strokes: [], bars: [] }; paint(); };
window.onkeydown = (event) => { if (event.metaKey && event.key === "z" && !editing) { event.preventDefault(); undo(); } };

async function picture() {
  const all = drawing.getBBox();
  const [x, y, w, h] = [all.x - 40, all.y - 40, all.width + 80, all.height + 80];
  const copy = paper.cloneNode(true);
  for (const [key, value] of Object.entries({ viewBox: `${x} ${y} ${w} ${h}`, width: w * 2, height: h * 2, style: "color-scheme: light" })) copy.setAttribute(key, value);
  const image = new Image();
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(copy))}`;
  await image.decode();
  const canvas = Object.assign(document.createElement("canvas"), { width: w * 2, height: h * 2 });
  canvas.getContext("2d").drawImage(image, 0, 0);
  return canvas.toDataURL("image/png");
}
find("save").onclick = async () => { find("said").textContent = (await window.pywebview.api.save(await picture())) || ""; };

choose("move");
look();
