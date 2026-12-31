"use strict";

const HOME = "https://imjustinliao.github.io/Holy-Video-Downloader"; // build.sh puts a fork's own address here
const COMMAND = { unix: `curl -fsSL ${HOME}/start.sh | sh`, windows: `irm ${HOME}/start.ps1 | iex` };
// The same pack, started by an AI app instead of a person. The README and llms.txt show it too.
const PACK = ["--refresh", "--from", `${HOME}/app.tar.gz`, "holy-agent"];
const AGENT = {
  claude: { how: "Copy this line. Paste it in Terminal.", line: `claude mcp add --scope user holy-video-downloader -- uvx ${PACK.join(" ")}` },
  other: { how: "Copy this. Paste it in the MCP settings of Cursor, Claude Desktop or your app.", line: JSON.stringify({ mcpServers: { "holy-video-downloader": { command: "uvx", args: PACK } } }) },
};
const SIGN = {
  save: "M12 4.5v11M7 11l5 5 5-5M5.5 19.5h13", stop: "M8 8h8v8H8z",
  copy: "M9 9h10v10H9zM15 9V5H5v10h4", done: "M5.5 12.5 10 17l8.5-9.5", clear: "M7 7l10 10M17 7 7 17",
  send: "M12 15V4M7.5 8 12 3.5 16.5 8M6 12v8h12v-8",
  video: "M4 5.5h16v13H4zM10.3 9.2v5.6l4.7-2.8z", audio: "M9 17.5V6l10-2v11.5M9 17.5a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0M19 15.5a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0",
  gif: "M5 11.5a7 7 0 0 1 12-4.4l2 2M19 4.6v4.5h-4.5M19 12.5a7 7 0 0 1-12 4.4l-2-2M5 19.4v-4.5h4.5", image: "M4 5h16v14H4zM4 16l5-5 4.5 4.5L16 13l4 4M15.6 9h.01",
  zip: "M5 4h14v16H5zM12 4v2.4M12 8.4v2.2M10.4 13h3.2v3.6h-3.2z", unzip: "M4 10h16v10H4zM4 10l3-5h10l3 5M12 17.5V13M9.6 15l2.4-2.4 2.4 2.4",
  options: "M4 8h7M17 8h3M4 16h3M13 16h7M16.4 8a2.4 2.4 0 1 1-4.8 0 2.4 2.4 0 0 1 4.8 0M12.4 16a2.4 2.4 0 1 1-4.8 0 2.4 2.4 0 0 1 4.8 0",
  file: "M6 3.5h8l4 4v13H6zM14 3.5v4h4M12 11v6M9 14h6", phone: "M7.5 3h9v18h-9zM11 18h2", folder: "M4 7.5V18h16V8.5h-8.5L9.5 6H4z",
  link: "M10.5 14a4 4 0 0 0 5.7 0l2.6-2.6a4 4 0 0 0-5.7-5.7l-1 1M13.5 10a4 4 0 0 0-5.7 0l-2.6 2.6a4 4 0 0 0 5.7 5.7l1-1", play: "M8 5.5v13l10.5-6.5z",
  back: "M10 6l-6 6 6 6M4 12h16", note: "M4 6h16v12H4zM4 7l8 6.5L20 7", about: "M12 11v6M12 7.4h.01M20.5 12a8.5 8.5 0 1 1-17 0 8.5 8.5 0 0 1 17 0", off: "M12 4v8M7.5 7a7 7 0 1 0 9 0",
};
const KINDS = {
  video: { mp4: "MP4", mov: "MOV", mkv: "MKV", webm: "WebM", avi: "AVI" },
  audio: { mp3: "MP3", m4a: "M4A", wav: "WAV", flac: "FLAC", ogg: "OGG", opus: "Opus" },
  gif: { gif: "GIF" },
  image: { jpg: "JPG", png: "PNG", webp: "WebP", avif: "AVIF", ico: "ICO", pdf: "PDF" },
  zip: { pack: "Zip" }, unzip: { unpack: "Unzip" },
};
const NAMES = { video: "Video", audio: "Sound", gif: "GIF", image: "Picture", zip: "Zip", unzip: "Unzip" };
const EVERY = Object.assign({}, ...Object.values(KINDS));
// Every kind has its first of its kind. One press brings it in, so you can see how this works.
const CLASSICS = {
  video: { picture: "elephant.webp", text: "First YouTube video, 2005", url: "https://www.youtube.com/watch?v=jNQXAC9IVRw" },
  audio: { picture: "machine.webp", text: "First recorded song, 1860", url: "https://commons.wikimedia.org/wiki/File:Au_Clair_de_la_Lune_(1860).ogg" },
  gif: { picture: "film.webp", text: "Oldest film, 1888", url: "https://commons.wikimedia.org/wiki/File:Roundhay_Garden_Scene_(1888).webm" },
  image: { picture: "photo.webp", text: "Oldest photo, 1827", file: "oldest-photo.jpg" },
};
// A link has a best version. Your own file can stay as it is, shrink or grow. Lists, because the order matters.
const SOUND = ["best", [["128", "128k"], ["192", "192k"], ["320", "320k"], ["best", "Best"]]];
const PICTURE = ["same", [["same", "Same"], ["25", "25%"], ["50", "50%"], ["200", "2×"], ["400", "4×"]]];
const OWN = ["same", [["same", "Same"], ["480", "480p"], ["720", "720p"], ["1080", "1080p"], ["2160", "4K"]]];
const QUALITY = {
  link: { video: ["1080", [["480", "480p"], ["720", "720p"], ["1080", "1080p"], ["best", "Best"]]], audio: SOUND, image: PICTURE },
  file: { video: OWN, gif: OWN, audio: SOUND, image: PICTURE },
};
const NO_QUALITY = ["wav", "flac", "ico", "pack", "unpack"];
const NO_LIMIT = ["gif", "wav", "flac", "png", "ico", "pdf", "pack", "unpack"];
const LIMIT = [["", "Off"], ["10", "10 MB"], ["20", "20 MB"], ["50", "50 MB"], ["100", "100 MB"]];
const BROWSERS = [["chrome", "Chrome"], ["safari", "Safari"], ["firefox", "Firefox"], ["edge", "Edge"], ["brave", "Brave"]];

// Each angel's size, where its halo sits, and the part of the ring that shows above the shoulders.
const ANGELS = {
  viola: { size: [1112, 1438], halo: [616, 378, 254], arc: [22, 65] },
  lute: { size: [1139, 1448], halo: [461, 392, 265], arc: [1, 74] },
  drum: { size: [1189, 1443], halo: [509, 410, 295], arc: [22, 45] },
  tambourine: { size: [1169, 1425], halo: [330, 268, 235], arc: [20, 43] },
};
const PLAYS = { video: "viola", audio: "lute", gif: "tambourine", image: "drum", zip: "drum", unzip: "drum" };
// What lies under each panel, who sits on it, and what the slab says there.
const PANELS = {
  more: { sheet: "wine", angel: "drum" }, signin: { sheet: "wine", angel: "lute" }, start: { sheet: "wine", angel: "lute" }, agent: { sheet: "wine", angel: "tambourine" },
  about: { sheet: "white", angel: "drum", line: "Free and open source" }, pair: { sheet: "white", angel: "tambourine" },
};

const $ = (id) => document.getElementById(id);
const stage = document.querySelector(".stage");
const still = matchMedia("(prefers-reduced-motion: reduce)");
// The same page is served by the helper (it works) and by GitHub Pages (it shows how to start).
// A phone reaches the helper through a plain network address.
const local = /^(localhost|\d+\.\d+\.\d+\.\d+)$/.test(location.hostname) && !location.search.includes("public");
const kindOf = (format) => Object.keys(KINDS).find((kind) => format in KINDS[kind]);

const formats = { link: "mp4" };  // the last choice for a link and for files, so neither changes the other
const typed = { video: "mp4", audio: "mp3", gif: "gif", image: "jpg", zip: "pack", unzip: "unpack" };  // the last file type of each kind
const picked = {};                // the last quality for each kind of thing
let files = [];                   // your own files, once the helper has them
let format = "mp4", limit = "", signin = "";
let job = null, phone = false;
let halt = false;                 // Stop was pressed, perhaps before the helper had begun
let eager = false;                // the button was pressed before the link had been read
let turn = 0;                     // only the newest link or file may write to the page

/* ---------- cut paper: pieces move in small steps, as if by hand ---------- */

const move = (el, frames, duration, steps, options) => still.matches || !el ? null : el.animate(frames, { duration, easing: steps ? `steps(${steps})` : "cubic-bezier(.3,0,.1,1)", ...options });

function piece(seat, name) {
  let el = seat.querySelector(`[data-name="${name}"]`);
  if (el) return el;
  const { size: [w, h], halo: [x, y, r] } = ANGELS[name];
  el = document.createElement("div");
  el.className = "piece";
  el.dataset.name = name;
  const at = `cx="${x}" cy="${y}" r="${r}"`;
  el.innerHTML = `<img src="art/${name}.webp" width="${w}" height="${h}" alt=""><svg viewBox="0 0 ${w} ${h}"><circle class="faint" ${at}/><circle class="halo" ${at} pathLength="100"/><circle class="burst" ${at}/></svg><img class="front" src="art/${name}-front.webp" width="${w}" height="760" alt="">`;
  seat.append(el);
  return el;
}

const sitting = (seat) => seat.querySelector(".piece.on:not(.leaving)");

function sit(seat, name, wait = 0) {
  const old = sitting(seat);
  if (old?.dataset.name === name) return;
  if (old) {
    old.classList.add("leaving");
    const gone = () => { if (old.classList.contains("leaving")) old.classList.remove("on", "leaving"); };
    const away = move(old, [{ transform: "none" }, { transform: "translate(-3%, 0) rotate(-3deg)", offset: .22 }, { transform: "translate(125%, 14%) rotate(24deg)" }], 460, 7, { fill: "forwards" });
    if (away) away.onfinish = () => { gone(); away.cancel(); }; else gone();
  }
  if (!name) return;
  const el = piece(seat, name);
  el.getAnimations().forEach((a) => a.cancel());
  el.classList.remove("leaving");
  el.classList.add("on");
  const ring = el.querySelector(".halo");
  ring.style.strokeDashoffset = "";
  move(el, [
    { transform: "translate(118%, 18%) rotate(22deg)" }, { transform: "translate(-2.5%, -1%) rotate(-3.4deg)", offset: .62 },
    { transform: "translate(.8%, 0) rotate(1.4deg)", offset: .82 }, { transform: "none" },
  ], 760, 11, { delay: wait + (old ? 160 : 0), fill: "backwards" });
  move(ring, [{ strokeDashoffset: 100 }, { strokeDashoffset: 0 }], 800, 0, { delay: wait + 620, fill: "backwards" });
}

// Saved: a hop, and the punched dots fly off the halo.
function cheer() {
  const el = sitting($("under"));
  move(el, [{ transform: "none" }, { transform: "translateY(1%) rotate(-1deg)", offset: .15 }, { transform: "translateY(-5%) rotate(2.4deg)", offset: .45 }, { transform: "translateY(.6%) rotate(-1.2deg)", offset: .75 }, { transform: "none" }], 720, 11);
  move(el?.querySelector(".burst"), [{ opacity: 1, transform: "scale(1.02)" }, { opacity: 1, transform: "scale(1.22) rotate(10deg)", offset: .6 }, { opacity: 0, transform: "scale(1.36) rotate(14deg)" }], 900, 0);
}

/* ---------- panels: one screen, and what is on it ---------- */

let home = "intro", now = "intro";

function open(name) {
  if (name === now) return;
  const plan = PANELS[name], before = PANELS[now], next = $(name);
  $(now).classList.remove("on");
  $(now).inert = true;
  next.classList.add("below");
  next.offsetWidth;  // start from below
  next.classList.remove("below");
  next.style.setProperty("--wait", plan && !before ? "300ms" : "120ms");
  next.classList.add("on");
  next.inert = false;
  now = stage.dataset.panel = name;
  if (!plan) home = name;
  for (const sheet of document.querySelectorAll(".sheet")) sheet.classList.toggle("up", sheet.classList.contains(plan?.sheet));
  sit($("over"), plan?.angel, plan && !before ? 380 : 0);
  $("kinds").hidden = !!plan;
  classic();
  slab();
  tell();
  requestAnimationFrame(placeAll);
}
const back = () => open(home);
const hands = () => now === "start" || now === "agent";  // the two that give you a line to copy

// The slab and the disc are always there. This is what they are for just now.
function slab() {
  const line = hands() ? (carried ? location.href.split(/[?#]/)[0] : now === "agent" ? AGENT[app].line : COMMAND[system]) : now === "more" ? summary() : now === "pair" ? $("address").textContent : PANELS[now]?.line, state = stage.dataset.state;
  const was = $("line").hidden ? "" : $("line").textContent;
  $("link").hidden = !!line;
  $("line").hidden = !line;
  $("line").textContent = line || "";
  if ((line || "") !== was) move(line ? $("line") : $("link"), [{ opacity: 0, transform: "translateX(-14px)" }, { opacity: 1, transform: "none" }], 360, 0);
  $("slab-sign").setAttribute("d", SIGN[hands() ? (carried ? "link" : "copy") : now === "more" ? kindOf(format) : now === "about" ? "about" : now === "pair" ? "link" : files.length || $("link").readOnly ? "file" : "link"]);
  const [sign, label] = hands() ? (carried ? ["send", "Send"] : ["copy", "Copy"])
    : now === "signin" ? ["clear", "Clear"] : now === "about" ? ["back", "Back"] : PANELS[now] ? ["done", "Done"]
    : state === "working" ? ["stop", "Stop"] : ["save", keep ? "Keep" : "Save"];
  face(sign, label);
}
function face(sign, label) {
  if ($("sign").getAttribute("d") !== SIGN[sign]) move($("sign").parentElement, [{ transform: "scale(.4) rotate(-40deg)", opacity: 0 }, { transform: "none", opacity: 1 }], 260, 0);
  $("sign").setAttribute("d", SIGN[sign]);
  $("go").setAttribute("aria-label", label);
  $("verb").textContent = label;
}

/* ---------- strips of tickets: one of a few, and the chosen one is lifted and wears the halo ---------- */

const RING = '<svg class="ring" viewBox="0 0 38 15" aria-hidden="true"><ellipse cx="19" cy="7.5" rx="16" ry="5" transform="rotate(-7 19 7.5)"/></svg>';

function words(box, options, value, pick) {
  const same = [...box.querySelectorAll("input")].map((i) => i.value).join() === options.map(([key]) => key).join();
  if (!same) {
    box.replaceChildren(...options.map(([key, text, sign]) => {
      const label = document.createElement("label"), input = document.createElement("input"), word = document.createElement("span");
      Object.assign(input, { type: "radio", name: box.id || box.parentElement.id, value: key });
      word.textContent = text;
      label.append(input, word);
      if (sign) word.insertAdjacentHTML("beforebegin", `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${SIGN[sign]}"/></svg>`);
      return label;
    }));
    box.insertAdjacentHTML("beforeend", RING);
    delete box.querySelector(".ring").at;
  }
  for (const input of box.querySelectorAll("input")) {
    input.checked = input.value === value;
    input.onchange = () => { place(box); pick(input.value); };
  }
  place(box);
}

function place(box) {
  const label = box.querySelector("input:checked")?.parentElement, ring = box.querySelector(".ring");
  if (!ring) return;
  ring.style.visibility = label?.offsetWidth ? "" : "hidden";
  if (!label?.offsetWidth) return;
  const x = label.offsetLeft + label.offsetWidth / 2, y = label.offsetTop;
  const [a, b] = ring.at || [x, y];
  ring.at = [x, y];
  ring.style.transform = `translate(${x}px, ${y}px)`;
  // It hops from word to word.
  if (a !== x || b !== y) move(ring, [{ transform: `translate(${a}px, ${b}px)` }, { transform: `translate(${(a + x) / 2}px, ${Math.min(b, y) - 16}px) rotate(${x > a ? 14 : -14}deg)`, offset: .5 }, { transform: `translate(${x}px, ${y}px)` }], 380, 0);
}
const placeAll = () => document.querySelectorAll(".strip").forEach(place);

/* ---------- what can be chosen now ---------- */

function choose(next) {
  format = next;
  typed[kindOf(format)] = format;
  if (stage.dataset.state === "done") { keep = null; state("ready"); }
  offer();
  tell();
}

// Only what makes sense for what you brought: the kinds on the first screen, and the settings of one kind under its options.
function offer() {
  const own = files.length > 0;
  const rows = own ? files.map((f) => f.offers).reduce((kept, next) => kept.filter((row) => next.includes(row))) : ["video", "audio", "image"];
  const kinds = ["video", "audio", "gif", "image", "unzip", "zip"].filter((k) => k === "gif" ? rows.includes("video") : k === "unzip" ? rows.includes(k) && !phone : rows.includes(k));
  if (!kinds.includes(kindOf(format))) format = typed[kinds[0]];
  const kind = kindOf(format), source = own ? "file" : "link";
  words($("kinds"), kinds.map((k) => [k, NAMES[k], k]), kind, (k) => choose(typed[k]));

  const strip = (id) => $(id).querySelector(".strip"), types = Object.entries(KINDS[kind]);
  $("kind-name").textContent = `${NAMES[kind]} options`;
  $("types").hidden = types.length < 2;
  words(strip("types"), types, format, choose);
  $("quality").hidden = NO_QUALITY.includes(format) || !QUALITY[source][kind];
  if (!$("quality").hidden) {
    const [usual, steps] = QUALITY[source][kind];
    $("quality-name").textContent = steps[0][0] === "same" ? "Size" : "Quality";
    words(strip("quality"), steps, picked[source + kind] || usual, (q) => { picked[source + kind] = q; tell(); });
  }
  $("limit").hidden = NO_LIMIT.includes(format);
  words(strip("limit"), LIMIT, limit, (n) => { limit = n; tell(); });
  $("cut").hidden = !["video", "audio", "gif"].includes(kind);
  sit($("under"), PLAYS[kind]);
  classic();
  requestAnimationFrame(placeAll);
}

// The classic of this kind lies on the angel until there is something of your own.
let shown = "";
function classic() {
  const card = $("classic"), kind = now === "intro" && stage.dataset.state === "idle" && CLASSICS[kindOf(format)] ? kindOf(format) : "";
  if (kind === shown) return;
  const lay = () => {
    if (!shown) return;
    const { picture, text } = CLASSICS[shown];
    card.querySelector("img").src = `classic/${shown === "gif" && still.matches ? "film-still.webp" : picture}`;
    card.querySelector("span").textContent = text;
    card.inert = false;
    card.classList.add("on");
    move(card, [{ transform: "translate(-30%, 120%) rotate(-24deg)", opacity: 0 }, { transform: "translate(1%, -3%) rotate(1deg)", opacity: 1, offset: .65 }, {}], 520, 8, { delay: 420, fill: "backwards" });
  };
  const was = shown;
  shown = kind;
  card.inert = true;
  const away = was ? move(card, [{}, { transform: "translate(-20%, 140%) rotate(-20deg)", opacity: 0 }], 260, 5) : null;
  const next = () => { card.classList.remove("on"); lay(); };
  if (away) away.onfinish = next; else next();
}

async function bring() {
  const { url, file } = CLASSICS[kindOf(format)];
  document.body.classList.add("fresh");  // Save calls for the next press
  if (file) {
    if (!local) return begin();
    const reply = await fetch(`classic/${file}`);
    return take([new File([await reply.blob()], file, { type: "image/jpeg" })]);
  }
  $("link").value = url;
  if (local) look(); else say("Now press Save.", "Clear", letGo);
}

/* ---------- states: idle, reading, ready, working, done ---------- */

function state(name) {
  stage.dataset.state = name;
  $("kinds").inert = name === "working";
  classic();
  if (name !== "working") halo(100);
  slab();
}

function halo(share) {
  const el = sitting($("under")), ring = el?.querySelector(".halo");
  if (!ring) return;
  const [from, length] = ANGELS[el.dataset.name].arc;
  ring.style.strokeDashoffset = stage.dataset.state === "reading" ? "" : share >= 100 ? 0 : 100 - from - share / 100 * length;
}

// A slip is an icon and a word.
function slip(button, sign, word) {
  button.innerHTML = `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${SIGN[sign]}"/></svg>`;
  button.append(word);
}
const SLIPS = { Files: "file", Clear: "clear", Show: "folder", Back: "back", "Open it": "play", "Turn off": "off", "Try again": "gif", "Justin's note": "note", Start: "play" };

// What you will get, in a few words: "MP4, 1080p".
function summary() {
  return [EVERY[format], $("quality").hidden ? "" : $("quality").querySelector("input:checked")?.nextSibling.textContent,
    $("limit").hidden || !limit ? "" : `${limit} MB`, $("cut").hidden || !($("from").value || $("to").value) ? "" : "cut"].filter((w) => w && w !== "Same").join(", ");
}

// The rail says where you are, with the same halo.
function rail() {
  const here = $({ start: "nav-start", agent: carried ? "nav-home" : "nav-agent", pair: "phone", about: "info" }[now] || "nav-home"), ring = document.querySelector(".rail .ring");
  for (const b of document.querySelectorAll(".rail button")) b.toggleAttribute("aria-current", b === here);
  const wide = here.offsetWidth > 70, x = here.offsetLeft + (wide ? here.offsetWidth - 30 : here.offsetWidth / 2), y = here.offsetTop,  // over the icon
    [a, b] = ring.at || [x, y];
  ring.at = [x, y];
  ring.style.transform = `translate(${x}px, ${y}px)`;
  if (a !== x || b !== y) move(ring, [{ transform: `translate(${a}px, ${b}px)` }, { transform: `translate(${(a + x) / 2 + (a === x ? 26 : 0)}px, ${(b + y) / 2 - (b === y ? 16 : 0)}px) rotate(20deg)`, offset: .5 }, { transform: `translate(${x}px, ${y}px)` }], 420, 0);
}

let act = null, said = [];
function say(...what) {
  said = what;
  tell();
}
// The line under the slab: the news on the first screen, or the one other thing to do on the others.
function tell() {
  let [text = "", word, go] = said;
  if (now === "start") [text, word, go] = carried ? ["", "Back", back] : [copied ? "Copied. Now paste it there." : "Started it already?", "Open it", () => location.assign($("start").dataset.open)];
  if (now === "agent") [text, word, go] = carried || local ? [copied ? "Copied. Now paste it there." : "", "Back", back] : [copied ? "Copied. Now paste it there." : "New here? Start it once first.", "Start", begin];
  if (now === "pair") [text, word, go] = ["", "Turn off", () => { ask("/api/phone/off", {}).catch(fail); back(); }];
  if (now === "about") [text, word, go] = ["", "Justin's note", letter];
  if (["more", "signin"].includes(now)) [text, word, go] = [];
  $("note").textContent = text || "";
  $("act").hidden = !word;
  if (word) slip($("act"), SLIPS[word], word);
  act = go;
  const kind = kindOf(format), state = stage.dataset.state;
  $("options").hidden = !!PANELS[now] || !["idle", "ready", "done"].includes(state) || kind === "zip" || kind === "unzip";
  slip($("options"), "options", summary());
  $("ai").hidden = !!PANELS[now] || !["idle", "ready", "done"].includes(state);
  if (now === "more") $("line").textContent = summary();
  $("phone").hidden = !local || phone;
  rail();
}

const ready = () => say("", "Files", pickFiles);
const forget = (list) => { if (list.length) ask("/api/files/forget", { ids: list.map((f) => f.id) }).catch(() => {}); };

function letGo() {
  turn++;
  forget(files);
  if (files.length) { formats.file = format; format = formats.link; }
  files = [];
  signin = "";
  keep = null;
  shown = "";
  $("link").value = $("from").value = $("to").value = limit = "";
  $("link").readOnly = false;
  state("idle");
  open("intro");
  offer();
  ready();
}

function show(name, picture, note) {
  $("name").textContent = $("name").title = name;
  $("picture").hidden = !picture;
  if (picture) $("picture").src = picture;
  state("ready");
  offer();
  open("found");
  say(note, "Clear", letGo);
}

function fail(error) {
  if (error.code === "off") {
    state("idle");
    open("start");
    return say(error.message, "Try again", letGo);
  }
  if (error.code === "signin" && !phone) {
    $("signin-title").textContent = signin ? "That browser isn't signed in" : error.message.replace(/\.$/, "");
    state("idle");
    words($("browsers"), BROWSERS, signin, (browser) => { signin = browser; setTimeout(() => { open("intro"); look(); }, 420); });
    return open("signin");
  }
  if (stage.dataset.state !== "ready") state("idle");
  say(error.code === "signin" ? `${error.message} Open this link on the computer instead.` : error.message, "Clear", letGo);
}

/* ---------- talking to the helper ---------- */

async function ask(path, body) {
  let reply;
  try {
    reply = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw Object.assign(new Error("The helper is off."), { code: "off" });
  }
  const data = await reply.json();
  if (!reply.ok) throw Object.assign(new Error(data.error), { code: data.code });
  return data;
}

const link = () => $("link").value.trim();
const isLink = (text) => /^https?:\/\/[^\s/]+\.[^\s]+$/i.test(text);
const bytes = (n) => n < 1e6 ? `${Math.max(1, Math.round(n / 1e3))} KB` : n < 1e9 ? `${(n / 1e6).toFixed(1)} MB` : `${(n / 1e9).toFixed(2)} GB`;

function clock(seconds) {
  if (!seconds) return "";
  const s = Math.round(seconds), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return `${h ? `${h}:${String(m).padStart(2, "0")}` : m}:${String(s % 60).padStart(2, "0")}`;
}

let copied = false;
function begin() {
  $("start").dataset.open = `http://127.0.0.1:4873/#${new URLSearchParams({ url: link(), format })}`;
  copied = false;
  open("start");
}

async function look() {
  const mine = ++turn;
  if (!link()) return letGo();
  if (!isLink(link()) || !local) return;
  eager = false;
  state("reading");
  say("Reading");
  try {
    const it = await ask("/api/look", { url: link(), signin: signin || undefined });
    if (mine !== turn) return;
    show(it.title, it.picture, [it.site, clock(it.seconds)].filter(Boolean).join(", "));
    if (eager) setTimeout(() => { if (mine === turn && stage.dataset.state === "ready") save(); }, 500);  // long enough to see what it found
  } catch (error) { if (mine === turn) fail(error); }
}

function send(file, onProgress) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", `/api/files?name=${encodeURIComponent(file.name)}`);
    request.setRequestHeader("Content-Type", "application/octet-stream");
    request.upload.onprogress = (e) => onProgress(e.loaded);
    request.onload = () => {
      let data = {};
      try { data = JSON.parse(request.responseText); } catch { /* handled below */ }
      if (request.status === 200) resolve(data);
      else reject(new Error(data.error || "The file couldn't be read."));
    };
    request.onerror = () => reject(new Error("The file didn't reach the helper. Try again."));
    request.send(file);
  });
}

const pickFiles = () => local ? $("files").click() : begin();

async function take(list) {
  if (!list.length || job || stage.dataset.state === "working") return;
  if (!local) return begin();
  letGo();
  const mine = ++turn, total = list.reduce((sum, f) => sum + f.size, 0), got = [];
  $("link").value = list.length === 1 ? list[0].name : `${list.length} files`;
  $("link").readOnly = true;
  state("reading");
  say(`Reading ${bytes(total)}`);
  let before = 0;
  try {
    for (const file of list) {
      got.push(await send(file, (n) => { if (mine === turn && total > 5e7) say(`Reading, ${Math.round((before + n) / total * 100)}%`); }));
      before += file.size;
      if (mine !== turn) return forget(got);
    }
    files = got;
    formats.link = format;
    if (formats.file) format = formats.file;
    const one = got[0];
    show(got.length === 1 ? one.name : `${got.length} files`, got.find((f) => f.picture)?.picture,
      got.length === 1 ? [one.width && `${one.width} × ${one.height}`, clock(one.seconds), bytes(one.size)].filter(Boolean).join(", ") : bytes(total));
  } catch (error) {
    forget(got);
    if (mine === turn) { letGo(); fail(error); }
  }
}

// The one button. On the first screen it takes the link you copied, reads it and saves it.
async function press() {
  document.body.classList.remove("fresh");
  if (hands()) return hand();
  if (now === "signin") return letGo();
  if (PANELS[now]) return back();
  if (stage.dataset.state === "working") { halt = true; say("Stopping"); if (job) ask(`/api/jobs/${job}/stop`, {}).catch(() => {}); return; }
  if (!local) return begin();
  if (keep) { const go = keep; keep = null; return go(); }
  const old = stage.dataset.state === "done" ? link() : null;
  if (old !== null || (!link() && !files.length)) {
    const text = await navigator.clipboard?.readText?.().then((t) => t.trim(), () => "") || "";
    if (old !== null) letGo();
    if (isLink(text) && text !== old) {
      $("link").value = text;
      move($("form"), [{ transform: "none" }, { transform: "translateY(5px) rotate(-.5deg)" }, { transform: "none" }], 260, 4);
      look();
      eager = true;
      return;
    }
    say(text && text === old ? "That one is saved. Copy another." : "Copy a link first.", "Files", pickFiles);
    return $("link").focus();
  }
  if (!files.length && !isLink(link())) {
    say("That isn't a link.", "Clear", letGo);
    return $("link").focus();
  }
  if (stage.dataset.state === "reading") { if (!$("link").readOnly) { eager = true; say("Reading, then saving"); } return; }
  if (now !== "found") { look(); eager = true; return; }
  save();
}

// On the start sheet the button hands you the line, or sends a phone's visitor the page.
async function hand() {
  const text = $("line").textContent;
  if (carried && navigator.share) return navigator.share({ title: document.title, url: text }).catch(() => {});
  try { await navigator.clipboard.writeText(text); } catch { return getSelection().selectAllChildren($("line")); }
  copied = true;
  face("done", "Copied");
  tell();
  setTimeout(() => { if (hands()) slab(); }, 1800);
}

let keep = null;  // on a phone: the finished file, waiting for one more press
async function save() {
  const own = files.length > 0, visible = (id) => !$(id).hidden;
  $("link").blur();
  state("working");
  halt = false;
  halo(0);
  say("Starting");
  try {
    let job_ = await ask("/api/jobs", {
      ...(own ? { files: files.map((f) => f.id) } : { url: link(), signin: signin || undefined }),
      format,
      quality: visible("quality") ? $("quality").querySelector("input:checked")?.value : "best",
      limit: visible("limit") ? Number(limit) || undefined : undefined,
      start: visible("cut") ? $("from").value : undefined,
      end: visible("cut") ? $("to").value : undefined,
    });
    job = job_.id;
    if (halt) await ask(`/api/jobs/${job}/stop`, {});
    while (job_.state === "downloading" || job_.state === "converting") {
      // A link is saved first and converted after, and the halo should never go back.
      halo(own ? job_.percent : job_.state === "converting" ? 85 + job_.percent * .15 : job_.percent * .85);
      if (!halt) say(`${job_.state === "converting" ? "Converting" : "Saving"}, ${job_.percent}%`);
      await new Promise((r) => setTimeout(r, 300));
      job_ = await ask(`/api/jobs/${job}`);
    }
    const last = job_.id;
    if (job_.state === "done") {
      state("done");
      cheer();
      $("name").textContent = $("name").title = job_.file;
      const note = job_.note ? `${job_.note} ` : "";
      if (phone) {
        keep = () => { location.assign(`/api/jobs/${last}/file`); slab(); say("Kept on this phone.", "Clear", letGo); };
        slab();
        say(`${note}Ready.`, "Clear", letGo);
      } else say(`${note}Saved in ${job_.folder}.`, "Show", () => ask(`/api/jobs/${last}/show`, {}).catch((e) => say(e.message)));
    } else {
      state("ready");
      if (job_.state === "stopped") say("Stopped.", "Clear", letGo);
      else fail(Object.assign(new Error(job_.note), { code: job_.code }));
    }
  } catch (error) { state("ready"); fail(error); }
  job = null;
}

/* ---------- Justin's note: it greets you once, and waits under About after that ---------- */

const SEEN = "holy-note";
function letter() {
  const note = $("letter");
  if (note.open) return;
  try { localStorage.setItem(SEEN, "1"); } catch { /* private windows may refuse: then it greets again */ }
  note.showModal();
  note.focus();  // the letter itself, so no button looks already chosen
  move(note, [{ transform: "translate(30%, -130%) rotate(26deg)" }, { transform: "translate(-1%, 2%) rotate(-4deg)", offset: .6 }, { transform: "translate(0, -.6%) rotate(-.4deg)", offset: .82 }, {}], 760, 11);
}
function greet() {
  let seen = true;
  try { seen = localStorage.getItem(SEEN); } catch { /* no storage, no greeting */ }
  // Only a visitor who has just arrived and hasn't started anything.
  if (!seen && !local && !location.hash) setTimeout(() => { if (now === "intro" && stage.dataset.state === "idle" && !$("link").value && document.activeElement !== $("link")) letter(); }, 2400);
}
$("letter-close").addEventListener("click", () => $("letter").close());
$("letter").addEventListener("click", (e) => { if (e.target === $("letter")) $("letter").close(); });

/* ---------- the launch film ---------- */

// The player on your own computer doesn't carry the film, to keep its download small.
$("watch").hidden = local;
$("watch").addEventListener("click", () => { $("cinema").showModal(); $("reel").play().catch(() => {}); });
$("cinema-close").addEventListener("click", () => $("cinema").close());
$("cinema").addEventListener("click", (e) => { if (e.target === $("cinema")) $("cinema").close(); });
$("cinema").addEventListener("close", () => $("reel").pause());

/* ---------- hands ---------- */

let wait;
$("link").addEventListener("input", () => {
  clearTimeout(wait);
  if (stage.dataset.state !== "working") wait = setTimeout(() => { signin = ""; look(); }, 250);
});
$("link").addEventListener("focus", (e) => e.target.select());
$("form").addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(wait); press(); });
$("act").addEventListener("click", () => act?.());
$("classic").addEventListener("click", bring);
$("info").addEventListener("click", () => open("about"));
$("nav-home").addEventListener("click", () => { if (PANELS[now]) back(); else if (stage.dataset.state !== "working") letGo(); });
$("nav-start").addEventListener("click", begin);
$("nav-start").hidden = local;
for (const id of ["nav-agent", "ai"]) $(id).addEventListener("click", () => { copied = false; open("agent"); });
$("files").addEventListener("change", ({ target }) => { take([...target.files]); target.value = ""; });
for (const id of ["from", "to"]) $(id).addEventListener("input", tell);
for (const id of ["from", "to"]) $(id).addEventListener("keydown", (e) => { if (e.key === "Enter") back(); });
addEventListener("keydown", (e) => { if (e.key === "Escape" && PANELS[now]) back(); });

$("phone").addEventListener("click", async () => {
  try {
    const door = await ask("/api/phone", {});
    $("code").src = door.code;
    $("address").textContent = door.address;
    open("pair");
  } catch (error) { fail(error); }
});

// Drop or paste files, or paste a link, anywhere on the page.
const carries = (e) => e.dataTransfer?.types.includes("Files");
addEventListener("dragover", (e) => { if (carries(e)) e.preventDefault(); });
addEventListener("drop", (e) => { if (carries(e)) { e.preventDefault(); take([...e.dataTransfer.files]); } });
addEventListener("paste", (e) => {
  const list = [...(e.clipboardData?.files || [])], text = e.clipboardData?.getData("text").trim() || "";
  if (list.length) { e.preventDefault(); take(list); }
  else if (e.target.tagName !== "INPUT" && isLink(text) && !PANELS[now] && stage.dataset.state !== "working") { letGo(); $("link").value = text; look(); }
});
addEventListener("resize", () => { placeAll(); rail(); });
$("options").addEventListener("click", () => open("more"));

// The piece leans a little towards the hand, as loose paper would.
if (matchMedia("(hover: hover)").matches && !still.matches) {
  let x = 0, y = 0, tx = 0, ty = 0, going = false;
  const lean = () => {
    x += (tx - x) * .09; y += (ty - y) * .09;
    for (const seat of document.querySelectorAll(".seat")) seat.style.transform = `translate(${x * 9}px, ${y * 6}px) rotate(${x * .9}deg)`;
    going = Math.abs(tx - x) + Math.abs(ty - y) > .002;
    if (going) requestAnimationFrame(lean);
  };
  addEventListener("pointermove", (e) => { tx = e.clientX / innerWidth * 2 - 1; ty = e.clientY / innerHeight * 2 - 1; if (!going) { going = true; requestAnimationFrame(lean); } });
}

/* ---------- start ---------- */

let system = /Win/.test(navigator.userAgent) ? "windows" : "unix";
const carried = !local && matchMedia("(max-width: 860px) and (pointer: coarse)").matches;  // a visitor on a phone
const command = (which) => { system = which; $("app").textContent = which === "windows" ? "PowerShell" : "Terminal"; if (now === "start") slab(); };
words($("system"), [["unix", "Mac, Linux"], ["windows", "Windows"]], system, command);
command(system);

let app = "claude";
$("nav-agent").hidden = carried;  // the apps are on a computer, and a phone's row of tabs is full
const appKind = (which) => { app = which; copied = false; $("agent-how").textContent = AGENT[which].how; if (now === "agent") { slab(); tell(); } };
words($("app-kind"), [["claude", "Claude Code"], ["other", "Any MCP app"]], app, appKind);
appKind(app);

const handed = new URLSearchParams(location.hash.slice(1));
if (handed.get("format") in EVERY) format = handed.get("format");
state("idle");
offer();
ready();
if (["#ai", "#agents", "#mcp"].includes(location.hash)) { history.replaceState(null, "", location.pathname + location.search); open("agent"); }
if (location.hash === "#about") { history.replaceState(null, "", location.pathname + location.search); open("about"); }
if (!local && handed.get("url")) { $("link").value = handed.get("url"); say("Now press Save.", "Clear", letGo); }
if (local) {
  if (handed.get("url")) { $("link").value = handed.get("url"); history.replaceState(null, "", "/"); look(); }
  ask("/api/status").then((status) => { phone = status.phone; tell(); }).catch(() => {});
}
move(sitting($("under")), [{ transform: "translate(118%, 18%) rotate(22deg)" }, { transform: "translate(-2.5%, -1%) rotate(-3.4deg)", offset: .62 }, { transform: "translate(.8%, 0) rotate(1.4deg)", offset: .82 }, { transform: "none" }], 820, 12, { fill: "backwards" });
// Have the other angels ready before they are called.
addEventListener("load", () => setTimeout(() => { for (const name of Object.keys(ANGELS)) { piece($("under"), name); if (name !== "viola") piece($("over"), name); } for (const c of Object.values(CLASSICS)) new Image().src = `classic/${c.picture}`; }, 1200));
document.body.classList.add("arrive", "fresh");
greet();
document.fonts.ready.then(() => { placeAll(); rail(); });
