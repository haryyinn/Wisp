// Carries a creature to a berry in leaves, flames or water. travel.py opens a window for one throw, runs this in it and closes it.
// It only draws: nothing here can reach the app. Every position is worked out from the time alone, so all parts stay together.
// Distances are in the drawings' own units, where a creature is about 1000 tall. The way to the berry always runs to the
// right in here; for a berry on the left the whole scene is mirrored.

const { sin, cos, PI, min, max, abs, hypot, atan2, exp, sqrt } = Math;
const mix = (a, b, part) => a + (b - a) * part;
const clamp = (x, low = 0, high = 1) => min(max(x, low), high);
const smooth = (x) => ((x = clamp(x)), x * x * (3 - 2 * x));
const during = (t, from, to) => smooth((t - from) / (to - from));
const flicker = (x, n) => (sin(x + n * 5.1) + sin(x * 1.7 + n * 3.3) + sin(x * 0.6 + n * 7.7)) / 3;
const random = (n) => ((n = sin(n * 127.1 + 311.7) * 43758.5453), n - Math.floor(n)); // the same every time
const add = ([x, y], [a, b], times = 1) => [x + a * times, y + b * times];

// Glide through [time, value] pairs.
function follow(t, ...steps) {
  const next = steps.findIndex(([time]) => t < time);
  if (next < 1) return steps.at(next)[1];
  const [[from, a], [to, b]] = [steps[next - 1], steps[next]];
  return mix(a, b, smooth((t - from) / (to - from)));
}

const LOOKS = {
  // colours from the outside in, their outline, how solid they are, the haze between them, how high the way curves, how it swings, and how fast the element turns
  grass: { colours: ["#58b43d", "#a9df62", "#f4ffdf"], line: "none", clear: [0.6, 0.72, 0.9], mist: "#8bd05a", curve: 0.17, swing: 90, turn: 12 },
  fire: { colours: ["#ee4a22", "#ff9d1f", "#ffe07a"], line: "#b92314", clear: [1, 1, 1], mist: "none", curve: 0.09, swing: 30, turn: 11 },
  water: { colours: ["#2f8fe2", "#6bd8f0", "#f2feff"], line: "#0c2350", clear: [1, 1, 1], mist: "none", curve: 0.12, swing: 120, turn: 9 },
};
const PIECES = {
  grass: '<path stroke="#1f5130" stroke-width="7" fill="#a6cd2c" d="M-46 4C-30 -30 14 -38 48 -10C24 22 -18 30 -46 4Z"/><path stroke="#5f9a24" stroke-width="5" fill="none" d="M-34 2C-10 -8 14 -12 34 -9"/>',
  fire: '<path stroke="#c5281a" stroke-width="5" fill="#ff9d1f" d="M0 30C-26 20 -24 -6 -8 -24C-6 -12 2 -10 4 -34C24 -14 30 14 0 30Z"/><path fill="#ffe07a" d="M0 22C-12 14 -10 2 0 -8C10 4 12 14 0 22Z"/>',
  water: '<path stroke="#0c2350" stroke-width="7" fill="#7fe0f3" d="M0 -40C16 -14 28 2 24 18C18 36 -18 36 -24 18C-28 2 -16 -14 0 -40Z"/><path stroke="#fff" stroke-width="6" fill="none" d="M-10 14C-10 20 -6 23 -2 24"/>',
};

// When each part of the journey happens, in seconds. The rest follow from how far it is.
const LOW = 0.4; // crouched
const OFF = 0.95; // pushes off
const FALL = 0.24; // from the catch to the ground
const LEAP = 170; // how high above its landing place it catches the berry
const BODY = [480, 620]; // the middle of the body in the drawing
const HELD = [365, 80]; // where it holds a berry, seen from there

let handedOver = false; // travel.py says when the creature's own window shows it again
let kind, look, from, to, roof, way, far, CATCH, DOWN, HOME, ground, berrySize, mirrored;
let parts, ghosts, bits, back, front, coarse;
const find = (name) => document.getElementById(name);

function prepare(scene) {
  ({ kind, berrySize, mirrored } = scene);
  look = LOOKS[kind];
  const turned = ([x, y]) => [mirrored ? scene.width - x : x, y];
  [from, to, ground] = [turned(scene.from), add(turned(scene.to), [0, -LEAP]), turned(scene.berry)];
  roof = scene.roof;
  far = max(hypot(to[0] - from[0], to[1] - from[1]), 1);
  way = [(to[0] - from[0]) / far, (to[1] - from[1]) / far];
  CATCH = OFF + clamp(0.45 + far / 11000, 0.55, 1.15);
  DOWN = CATCH + FALL;
  HOME = DOWN + 0.34;
  find("scene").setAttribute("viewBox", `0 0 ${scene.width} ${scene.height}`);
  find("world").setAttribute("transform", mirrored ? `translate(${scene.width} 0) scale(-1 1)` : "");

  const hero = find("hero");
  ghosts = [0, 1].map(() => find("ghosts").appendChild(hero.cloneNode(true)));
  ghosts.forEach((ghost) => ghost.removeAttribute("id"));
  parts = limbs(hero);
  ghosts.forEach((ghost, n) => pose(limbs(ghost), (OFF + CATCH) / 2 - 0.05 * n));
  const layers = (group) => [...look.colours, look.mist].map((colour, n) => {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("fill", colour);
    path.setAttribute("fill-opacity", look.clear[n] ?? 0.3);
    if (n === 0) path.setAttribute("stroke", look.line);
    return find(group).appendChild(path);
  });
  [back, front] = [layers("back"), layers("front")];
  bits = pieces();
  draw(0);
  return HOME;
}

function start() {
  find("world").removeAttribute("display");
  const began = performance.now();
  let before = began, slow = 0;
  const step = (now) => {
    slow = mix(slow, now - before, 0.1);
    before = now;
    coarse = coarse || slow > 26; // a busy Mac gets fewer pieces instead of a jerky picture
    draw((now - began) / 1000);
    if (now - began < (HOME + 0.6) * 1000) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// ---------- Where the body is ----------

const share = (t) => smooth(clamp((t - OFF) / (CATCH - OFF)) ** 1.12); // how much of the way is done

function road(part) {
  const lift = min(max(far * look.curve, 130), max(min(from[1], to[1]) - roof - 560, 40));
  const [a, b] = [add(add(from, way, far * 0.3), [0, -lift * 1.3]), add(add(to, way, -far * 0.28), [0, -lift])];
  const rest = 1 - part;
  const bend = (n) => rest ** 3 * from[n] + 3 * rest * rest * part * a[n] + 3 * rest * part * part * b[n] + part ** 3 * to[n];
  const swing = min(look.swing, far * 0.05) * sin(part * 2 * PI * max(1, Math.round(far / 3200))) * sin(PI * part);
  return add([bend(0), bend(1)], [way[1], -way[0]], swing);
}

const body = (t) => (t < CATCH ? road(share(t)) : add(to, [0, LEAP * clamp((t - CATCH) / FALL) ** 2]));

function motion(t) {
  const [a, b] = [body(t - 0.012), body(t + 0.012)];
  const speed = clamp(hypot(b[0] - a[0], b[1] - a[1]) / 0.024 / ((1.7 * far) / (CATCH - OFF))) * min(far / 1200, 1);
  const flying = t > OFF && t < CATCH ? speed : 0;
  return { flying, angle: clamp(atan2(b[1] - a[1], max(b[0] - a[0], 1)), -0.75, 0.75) * smooth(flying * 2) };
}

const strength = (t) => during(t, LOW - 0.12, OFF - 0.05); // the element grows
const fading = (t) => during(t, CATCH - 0.12, CATCH + 0.42); // and comes apart

// ---------- The creature ----------

const NAMES = ["tail", "head", "near-ear", "far-ear", "near-legs", "far-legs", "front-leg", "paw", "treat", "eyes-open", "eyes-happy", "glow", "shadow", "stalk"];
const limbs = (hero) => Object.fromEntries([["hero", [hero]], ...NAMES.map((name) => [name, [...hero.querySelectorAll(`.${name}`)]])]);
const move = (part, transform) => part.forEach((element) => (element.style.transform = transform));
const show = (part, amount) => part.forEach((element) => (element.style.opacity = amount));

function pose(p, t) {
  const { flying, angle } = motion(t);
  const height = follow(t, [0, 1], [0.16, 1.03], [LOW, 0.85], [0.6, 0.8], [0.78, 0.84], [OFF, 0.7], [OFF + 0.1, 1.17], [OFF + 0.24, 1], [CATCH - 0.12, 0.98], [CATCH, 1.1], [DOWN, 1.06], [DOWN + 0.07, 0.8], [DOWN + 0.2, 1.05], [HOME, 1]);
  const standing = 1 - during(t, OFF, OFF + 0.08) + during(t, DOWN - 0.03, DOWN);
  const shiver = strength(t) * (1 - during(t, OFF - 0.05, OFF + 0.05)) * sin(t * 75) * 6;
  const [x, y] = body(t);
  const wide = (1 + (1 - height) * 0.55) * (1 + 0.16 * flying), tall = height * (1 - 0.1 * flying);
  p.hero[0].setAttribute("transform", `translate(${x + shiver} ${y + 300 * (1 - tall) * standing}) rotate(${(angle * 180) / PI}) scale(${wide} ${tall}) translate(${-BODY[0]} ${-BODY[1]})`);

  const caught = t >= CATCH, wave = sin(t * 24);
  move(p.tail, `rotate(${follow(t, [0, 5], [LOW, -8], [OFF, -14], [OFF + 0.12, 16], [CATCH - 0.1, 8], [CATCH, -10], [DOWN + 0.08, 12], [HOME, 0]) + 12 * wave * flying + 7 * sin(t * 13) * (1 - flying)}deg)`);
  move(p.head, `translate(0, ${follow(t, [0, -12], [LOW, 14], [OFF, 22], [OFF + 0.12, -14], [CATCH, -10], [DOWN + 0.07, 16], [HOME, -4])}px) rotate(${follow(t, [0, -9], [LOW, 5], [OFF, 9], [OFF + 0.14, -13], [CATCH - 0.2, -4], [CATCH, -15], [DOWN + 0.07, 8], [HOME, -2])}deg)`);
  const ears = follow(t, [0, 11], [0.16, 16], [LOW, -4], [OFF, -14], [OFF + 0.16, -26], [CATCH - 0.12, -20], [CATCH, 14], [DOWN + 0.07, -10], [DOWN + 0.2, 16], [HOME, 11]);
  move(p["near-ear"], `rotate(${ears + 5 * wave * flying}deg)`);
  move(p["far-ear"], `rotate(${-0.7 * ears - 5 * sin(t * 24 + 1) * flying}deg)`);
  move(p.stalk, `rotate(${-14 * flying + 5 * wave * flying - follow(t, [DOWN, 0], [DOWN + 0.07, -9], [DOWN + 0.2, 6], [HOME, 0])}deg)`);
  // In the air the legs trail behind and paddle; reaching for the berry they swing forward.
  const trailing = -30 * flying + follow(t, [OFF - 0.1, 0], [OFF, 10], [OFF + 0.1, -22], [OFF + 0.3, 0], [CATCH - 0.16, 0], [CATCH, 13], [DOWN, 5], [DOWN + 0.1, 0]);
  move(p["near-legs"], `skewX(${trailing + 11 * wave * flying}deg) scaleY(${1 - 0.18 * flying})`);
  move(p["far-legs"], `skewX(${trailing - 11 * wave * flying}deg) scaleY(${1 - 0.18 * flying})`);
  const reach = during(t, CATCH - 0.16, CATCH - 0.02);
  move(p.paw, `rotate(${mix(38, 0, reach)}deg)`);
  show(p.paw, reach > 0 ? 1 : 0);
  show(p["front-leg"], reach > 0 ? 0 : 1);
  show(p.treat, caught ? 1 : 0);
  show(p["eyes-open"], caught ? 0 : 1);
  show(p["eyes-happy"], caught ? 1 : 0);
  move(p.glow, `scale(${1 + 0.35 * strength(t) * (1 - fading(t))})`);
  show(p.shadow, 0.2 * standing);
}

// ---------- The element ----------

const line = (points) => `M${points.map(([x, y]) => `${Math.round(x)} ${Math.round(y)}`).join("L")}Z`;

// A band through these points, as wide at each as the third number says.
function band(points) {
  const [one, other] = [[], []];
  points.forEach(([x, y, width], n) => {
    const [[a, b], [c, d]] = [points[max(n - 1, 0)], points[min(n + 1, points.length - 1)]];
    const long = hypot(c - a, d - b) || 1, side = [(-(d - b) / long) * width * 0.5, ((c - a) / long) * width * 0.5];
    one.push([x + side[0], y + side[1]]);
    other.unshift([x - side[0], y - side[1]]);
  });
  return line([...one, ...other]);
}

// A flame or a finger of water: from a root, in a direction, with a tip that sways.
function tongue([x, y], [along, up], long, wide, sway) {
  const tip = [x + along * long - up * sway, y + up * long + along * sway], side = [-up * wide, along * wide];
  const n = Math.round, half = [x + along * long * 0.45, y + up * long * 0.45];
  return `M${n(x + side[0])} ${n(y + side[1])}Q${n(half[0] + side[0] * 1.15)} ${n(half[1] + side[1] * 1.15)} ${n(tip[0])} ${n(tip[1])}Q${n(half[0] - side[0] * 0.75)} ${n(half[1] - side[1] * 0.75)} ${n(x - side[0])} ${n(y - side[1])}Q${n(x - along * wide)} ${n(y - up * wide)} ${n(x + side[0])} ${n(y + side[1])}Z`;
}

// Standing, the element turns around an upright line. Flying, that line lies along the way, so it becomes a tunnel.
function axis(t) {
  const { flying, angle } = motion(t), lying = smooth(flying * 1.6);
  const [x, y] = [mix(0, -cos(angle), lying), mix(-1, -sin(angle), lying)], long = hypot(x, y) || 1;
  return { lying, along: [x / long, y / long], across: [-y / long, x / long] };
}

// Bands that turn around the body. Each is cut where it passes behind, so it really goes around.
function rings(t, count, thick, paint) {
  const grown = strength(t), gone = fading(t);
  if (!grown || gone === 1) return;
  for (let n = 0; n < count; n++) {
    const high = n / (count - 1), place = axis(min(t, CATCH - 0.03));
    const centre = body(min(t, CATCH) - place.lying * high * 0.1);
    const radius = mix(mix(210, 460, high), mix(430, 220, high), place.lying) * mix(0.55, 1, grown) * (1 + 0.75 * gone);
    const begins = t * look.turn * (1 + 0.12 * (n % 3)) + n * 2.4, length = PI * (1 + 0.5 * random(n));
    let run = [], before;
    const finish = () => (run.length > 2 && paint(before ? front : back, n, run), (run = run.slice(-1)));
    for (let step = 0; step <= 24; step++) {
      const part = step / 24, turn = begins + part * length, near = sin(turn) > 0;
      if (step && near !== before) finish();
      before = near;
      const off = mix((high - 0.46) * 700, (high - 0.24) * 640, place.lying) + part * 80; // leaves the face free
      const [x, y] = add(add(add(centre, place.along, off), place.across, radius * cos(turn)), place.along, -radius * 0.3 * sin(turn));
      run.push([x, y, thick * sin(PI * part) ** 0.8 * (0.62 + 0.38 * sin(turn)) * grown * (1 - gone)]);
    }
    finish();
  }
}

function element(t, ink) {
  const grown = strength(t), gone = fading(t), left = grown * (1 - gone), { flying, angle } = motion(t);
  const place = axis(min(t, CATCH - 0.03)), centre = body(min(t, CATCH));
  const slim = (run, width) => run.map(([x, y, wide]) => [x, y, wide * width]);
  const behind = (seconds, count, make) => Array.from({ length: count + 1 }, (_, n) => make(n / count, body(min(t, CATCH) - (n / count) * seconds)));

  // the haze of the funnel, thicker behind the creature than in front of it
  if (look.mist !== "none" && left > 0.02) {
    const funnel = Array.from({ length: 33 }, (_, n) => {
      const high = (1 - cos((n / 32) * PI)) / 2, at = body(min(t, CATCH) - place.lying * high * 0.1);
      const wide = mix(mix(200, 450, high), mix(440, 200, high), place.lying) * (1 + 0.6 * gone) * left;
      return [...add(at, place.along, mix((high - 0.46) * 760, (high - 0.36) * 760, place.lying)), 1.9 * wide * min(1, 2.6 * sqrt(high * (1 - high)))]; // round at both ends
    });
    ink(back[3], band(funnel));
    ink(front[3], band(funnel));
  }

  if (kind === "grass") {
    rings(t, 7, 190, (side, n, run) => {
      ink(side[0], band(run));
      ink(side[1], band(slim(run, 0.62)));
      ink(side[2], band(slim(run, 0.16)));
    });
    // the wind it leaves behind: three bands twisted around the way it came
    if (t > OFF)
      for (const twist of [0, 2.1, 4.2]) {
        const wind = behind(0.44, 26, (part, at) => {
          const round = sin(part * 8 - t * 13 + twist);
          return [...add(at, place.across, round * 250 * (1 - 0.55 * part)), 175 * (1 - part) ** 0.8 * (0.35 + 0.65 * abs(cos(part * 8 - t * 13 + twist))) * left * smooth(part * 4)];
        });
        [1, 0.62, 0.14].forEach((width, layer) => ink(back[layer], band(slim(wind, width))));
      }
  }

  if (kind === "fire") {
    for (let layer = 0; layer < 3 && left > 0.02; layer++) {
      const size = [1, 0.74, 0.46][layer];
      // a ball of fire behind it, flames all around its outline, and licks in front of its legs and back
      if (layer < 2)
        ink(back[layer], line(Array.from({ length: 30 }, (_, n) => {
          const turn = (n / 30) * 2 * PI, size = [1, 0.84][layer] * left * (1 + 0.05 * flicker(t * 13, n));
          return add(centre, [cos(turn) * 400 * size, -40 + sin(turn) * 335 * size]);
        })));
      for (let n = 0; n < 17; n++) {
        const inFront = n > 11, turn = inFront ? 0.35 + (n - 12) * 0.62 : (n / 12) * 2 * PI + t * 1.5;
        const root = add(centre, [cos(turn) * (inFront ? 400 : 350), -40 + sin(turn) * (inFront ? 300 : 290)]);
        const [x, y] = add(place.along, [cos(turn) * 0.5, sin(turn) * 0.35]), long = hypot(x, y) || 1;
        const beat = 0.75 + 0.45 * flicker(t * 17, n), rear = 1 + flying * (0.7 - 0.7 * cos(turn));
        if (!inFront || layer) ink((inFront ? front : back)[layer], tongue(root, [x / long, y / long], (inFront ? 190 : 330) * beat * rear * size * left, (inFront ? 62 : 125) * size * left, 60 * sin(t * 15 + n * 2.1)));
      }
      // the stream it flies through, with licks along both edges
      if (flying > 0.06)
        ink(back[layer], band(behind(0.36, 26, (part, at) => {
          const lick = 1 - ((part * 5 + t * 7 + layer * 0.2) % 1);
          return [...add(at, place.across, 55 * sin(part * 7 - t * 16) * part), 640 * size * (1 - part) ** 1.3 * (0.72 + 0.42 * lick) * left * smooth(flying * 2)];
        })));
    }
    rings(t, 5, 70, (side, n, run) => {
      ink(side[0], band(run.map(([x, y, wide], step) => [x, y, wide * (0.8 + 0.6 * ((step * 0.27 + t * 6) % 1))])));
      ink(side[1], band(slim(run, 0.6)));
      ink(side[2], band(slim(run, 0.22)));
    });
  }

  if (kind === "water") {
    // a pool gathers under its paws and stays behind when it leaves; it comes down into another
    const landed = t > CATCH - 0.3, floor = landed ? add(to, [40, 320 + LEAP]) : add(from, [70, 300]);
    const pool = landed ? follow(t, [CATCH - 0.22, 0], [CATCH, 0.95], [CATCH + 0.5, 0]) : during(t, 0.18, OFF) * (1 - during(t, OFF + 0.12, OFF + 0.4));
    if (pool > 0.02)
      for (let layer = 0; layer < 3; layer++) {
        const size = [1, 0.76, 0.3][layer] * pool;
        ink(back[layer], line(Array.from({ length: 28 }, (_, n) => {
          const turn = (n / 28) * 2 * PI;
          return add(floor, [cos(turn) * 520 * size, sin(turn) * 74 * size * (1 + 0.16 * sin(turn * 5 + t * 12))]);
        })));
      }
    // the current: it runs ahead of the body, carries it, and thins out behind
    const [head, end] = [min(share(t) + 0.13 * during(t, OFF - 0.16, OFF + 0.1), 1), share(t - 0.4 - 0.5 * gone)];
    const current = during(t, OFF - 0.16, OFF + 0.06) * (1 - gone);
    const wave = (first, last, low, thick, ahead) => band(Array.from({ length: 31 }, (_, n) => {
      const part = mix(last, first, n / 30), [x, y] = road(part), shape = sin(PI * clamp(n / 30) ** ahead) ** 0.6;
      return [x, y + low + 34 * sin((part * far) / 210 - t * 15), thick * shape * current];
    }));
    if (current > 0.02 && head - end > 0.004) {
      const near = max(share(t) - 420 / far, end);
      ink(back[0], wave(head, end, 190, 290, 1.7));
      ink(back[1], wave(head, end, 160, 190, 1.7));
      ink(back[2], wave(head, end, 105, 34, 1.7));
      ink(front[0], wave(min(head, share(t) + 480 / far), near, 280, 235, 1));
      ink(front[1], wave(min(head, share(t) + 460 / far), near, 246, 140, 1));
      ink(front[2], wave(min(head, share(t) + 430 / far), near, 200, 26, 1));
    }
    rings(t, 4, 135, (side, n, run) => {
      ink(side[0], band(run));
      ink(side[1], band(slim(run, 0.62)));
      ink(side[2], band(slim(run, 0.16)));
    });
    // the splash it bursts out of: jets that shoot up, lean outwards and fall
    const splash = t - CATCH + 0.16;
    if (splash > 0 && splash < 0.7)
      for (let n = 0; n < 9; n++) {
        const lean = (n - 4) / 4, high = (2700 - 1100 * abs(lean)) * (0.8 + 0.4 * random(n + 3)) * (n % 2 ? 0.62 : 1), root = add(to, [40 + lean * 300, 330 + LEAP]);
        const [first, last] = [splash * 2.1 - 0.62, splash * 2.1].map((at) => clamp(at, 0, 1));
        if (last - first < 0.02) continue;
        const jet = Array.from({ length: 15 }, (_, step) => {
          const part = step / 14, at = mix(first, last, part);
          return [...add(root, [lean * 760 * at, -high * at + high * 0.95 * at * at]), 135 * min(1, 4 * part + (first ? 0 : 1)) * (1 - part) ** 0.65 * (1 - 0.7 * during(splash, 0.3, 0.7))];
        });
        [1, 0.66, 0.2].forEach((width, layer) => ink((n % 2 ? front : back)[layer], band(slim(jet, width))));
      }
  }
}

// ---------- Leaves, embers and drops ----------

// Each piece says when it appears, how long it lasts and where it is after a while. The same few elements are used throughout.
function pieces() {
  const list = [], heavy = { grass: 420, fire: -520, water: 1900 }[kind];
  const piece = (at, life, size, where) => {
    const groups = ["bits-back", "bits-front"].map((name) => {
      const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
      group.innerHTML = PIECES[kind];
      group.style.display = "none";
      return find(name).appendChild(group);
    });
    list.push({ at, life, size, where, groups, seen: null });
  };
  const thrown = (start, speed, after, weight = heavy) => {
    const slowed = (1 - exp(-3.2 * after)) / 3.2;
    return [start[0] + speed[0] * slowed, start[1] + speed[1] * slowed + 0.5 * weight * after * after];
  };
  const size = { grass: 1.75, fire: 1.35, water: 1.15 }[kind];
  for (let n = 0; n < 12; n++) // gather at its paws and tail
    piece(0.12 + 0.045 * n, 0.55, size * 0.8, (after, part) => {
      const turn = n * 2.1 + after * 7, wide = mix(760, 230, smooth(part));
      return { at: add(from, [cos(turn) * wide, 240 - 150 * part + sin(turn) * wide * 0.22]), near: sin(turn) > 0, turn: after * 400 };
    });
  for (let n = 0; n < 14; n++) // turn with the element
    piece(LOW + 0.03 * n, CATCH - LOW + 0.05 - 0.03 * n, size * (0.9 + 0.5 * random(n)), (after) => {
      const t = LOW + 0.03 * n + after, place = axis(min(t, CATCH - 0.03)), turn = n * 1.7 + after * look.turn * 0.95;
      const high = random(n + 20) - 0.45, radius = mix(330 + 260 * high, 420 - 180 * high, place.lying) + (kind === "water" ? 190 : 90);
      const centre = body(min(t, CATCH) - place.lying * 0.09 * (high + 0.45));
      return { at: add(add(add(centre, place.along, high * 760), place.across, radius * cos(turn)), place.along, -radius * 0.3 * sin(turn)), near: sin(turn) > 0, turn: after * 520 };
    });
  for (let n = 0; n < 14; n++) { // left behind on the way
    const at = mix(OFF + 0.08, CATCH - 0.12, n / 13), start = add(body(at), [0, (random(n + 40) - 0.45) * 520]);
    const speed = [(body(at + 0.02)[0] - body(at)[0]) * 11, (random(n + 60) - 0.6) * 700];
    piece(at, 0.62, size * (0.6 + 0.6 * random(n + 80)), (after) => ({ at: thrown(start, speed, after), near: n % 2, turn: (random(n) - 0.5) * 900 * after }));
  }
  for (let n = 0; n < 18; n++) { // thrown out when it breaks free, then they settle
    const turn = (n / 18) * 2 * PI + random(n), fast = 1300 + 1500 * random(n + 100), start = add(to, [cos(turn) * 180, sin(turn) * 150 + (kind === "water" ? 260 : 40)]);
    const speed = [cos(turn) * fast, sin(turn) * fast * 0.8 - (kind === "water" ? 900 : 250)];
    piece(CATCH - 0.1 + 0.05 * random(n + 5), 0.75 + 0.35 * random(n + 7), size * (0.7 + 0.6 * random(n + 9)), (after) => ({ at: thrown(start, speed, after), near: n % 3, turn: (random(n) - 0.5) * 1100 * after }));
  }
  return list;
}

function scatter(t) {
  bits.forEach((bit, n) => {
    const after = t - bit.at, part = after / bit.life, alive = part > 0 && part < 1 && !(coarse && n % 2);
    const { at, near, turn } = alive ? bit.where(after, part) : {};
    const seen = alive ? bit.groups[near ? 1 : 0] : null;
    if (seen !== bit.seen) {
      if (bit.seen) bit.seen.style.display = "none";
      if (seen) seen.style.display = "";
      bit.seen = seen;
    }
    if (!alive) return;
    const size = bit.size * min(part * 7, 1) * (kind === "grass" ? 1 : 1 - 0.6 * part);
    const flat = kind === "grass" ? 0.55 + 0.45 * abs(cos(after * 9 + n)) : 1; // a leaf tumbles
    seen.setAttribute("transform", `translate(${at[0]} ${at[1]}) rotate(${kind === "water" ? 0 : turn + n * 50}) scale(${size} ${size * flat})`);
    seen.style.opacity = min((1 - part) * 3, 1);
  });
}

// ---------- One moment ----------

function draw(t) {
  const lines = new Map([...back, ...front].map((path) => [path, ""]));
  element(t, (path, shape) => lines.set(path, lines.get(path) + shape));
  lines.forEach((shape, path) => path.setAttribute("d", shape));
  const gone = fading(t), outline = (kind === "water" ? 7 : 9) * strength(t) * (1 - gone);
  [back[0], front[0]].forEach((path) => path.setAttribute("stroke-width", outline));
  for (const [name, most] of [["back", 1], ["front", { grass: 0.95, fire: 0.88, water: 0.86 }[kind]]]) find(name).style.opacity = most * (1 - gone * gone);

  pose(parts, t);
  const { flying } = motion(t);
  const hidden = kind === "grass" ? during(t, OFF + 0.04, OFF + 0.2) * (1 - during(t, CATCH - 0.28, CATCH - 0.08)) : 0; // lost in the leaves for a moment
  find("hero").style.opacity = handedOver ? 0 : 1 - 0.9 * hidden;
  ghosts.forEach((ghost, n) => {
    const at = body(t - 0.035 * (n + 1)), here = body(t);
    ghost.setAttribute("transform", `translate(${at[0] - here[0]} ${at[1] - here[1]}) ${parts.hero[0].getAttribute("transform")}`);
    ghost.style.opacity = coarse ? 0 : (0.3 - 0.13 * n) * flying * (1 - hidden);
  });

  // The berry waits on the ground until the element throws it up, and the paws meet it in the air.
  const up = clamp((t - CATCH + 0.34) / 0.34), hands = add(to, HELD);
  const berry = [mix(ground[0], hands[0], smooth(up)), mix(ground[1], hands[1], up) - 4 * 130 * up * (1 - up)];
  find("berry").setAttribute("transform", `translate(${berry}) rotate(${360 * up}) scale(${((mirrored ? -1 : 1) * mix(berrySize, 200, up)) / 200} ${mix(berrySize, 200, up) / 200})`);
  find("berry").style.display = t < CATCH ? "" : "none";
  scatter(t);
}
