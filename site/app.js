"use strict";

const HOME = "https://imjustinliao.github.io/Holy-Video-Downloader"; // build.sh puts a fork's own address here
const COMMAND = { unix: `curl -fsSL ${HOME}/start.sh | sh`, windows: `irm ${HOME}/start.ps1 | iex` };
const SIGN = {
  save: "M12 4.5v11M7 11l5 5 5-5M5.5 19.5h13", stop: "M8 8h8v8H8z",
  copy: "M9 9h10v10H9zM15 9V5H5v10h4", done: "M5.5 12.5 10 17l8.5-9.5",
};
const KINDS = {
  video: { mp4: "MP4", mov: "MOV", mkv: "MKV", webm: "WebM", avi: "AVI", gif: "GIF" },
  audio: { mp3: "MP3", m4a: "M4A", wav: "WAV", flac: "FLAC", ogg: "OGG", opus: "Opus" },
  image: { jpg: "JPG", png: "PNG", webp: "WebP", avif: "AVIF", ico: "ICO", pdf: "PDF" },
};
const ZIP = { pack: "Zip", unpack: "Unzip" };
const EVERY = Object.assign({}, ...Object.values(KINDS));
// A link has a best version. Your own file can stay as it is, shrink or grow. Lists, because the order matters.
const SOUND = ["best", [["128", "128k"], ["192", "192k"], ["320", "320k"], ["best", "Best"]]];
const PICTURE = ["same", [["same", "Same size"], ["25", "25%"], ["50", "50%"], ["200", "2×"], ["400", "4×"]]];
const QUALITY = {
  link: { video: ["1080", [["480", "480p"], ["720", "720p"], ["1080", "1080p"], ["best", "Best"]]], audio: SOUND, image: PICTURE },
  file: { video: ["same", [["same", "Same size"], ["480", "480p"], ["720", "720p"], ["1080", "1080p"], ["2160", "4K"]]], audio: SOUND, image: PICTURE },
};
const NO_QUALITY = ["wav", "flac", "ico", "pack", "unpack"];
const NO_LIMIT = ["gif", "wav", "flac", "png", "ico", "pdf", "pack", "unpack"];
const LIMIT = [["", "Any size"], ["10", "10 MB"], ["25", "25 MB"], ["100", "100 MB"]];
const BROWSERS = [["chrome", "Chrome"], ["safari", "Safari"], ["firefox", "Firefox"], ["edge", "Edge"], ["brave", "Brave"]];

const $ = (id) => document.getElementById(id);
const hero = document.querySelector(".hero"), intro = document.querySelector(".intro"), found = document.querySelector(".found");
// The same page is served by the helper (it works) and by GitHub Pages (it shows how to start).
// A phone reaches the helper through a plain network address.
const local = /^(localhost|\d+\.\d+\.\d+\.\d+)$/.test(location.hostname) && !location.search.includes("public");
const kindOf = (format) => Object.keys(KINDS).find((kind) => format in KINDS[kind]);

const formats = { link: "mp4" };  // the last choice for a link and for files, so neither changes the other
const picked = {};                // the last quality for each kind of thing
let files = [];                   // your own files, once the helper has them
let format = "mp4", limit = "", signin = "";
let job = null, phone = false;
let eager = false;                // the button was pressed before the link had been read
let turn = 0;                     // only the newest link or file may write to the page

/* ---------- words: one of a few, and the chosen one wears the halo ---------- */

const RING = '<svg class="ring" viewBox="0 0 38 15" aria-hidden="true"><ellipse cx="19" cy="7.5" rx="16" ry="5" transform="rotate(-7 19 7.5)"/></svg>';

function words(box, options, value, pick) {
  const same = [...box.querySelectorAll("input")].map((i) => i.value).join() === options.map(([key]) => key).join();
  if (!same) {
    box.replaceChildren(...options.map(([key, text]) => {
      const label = document.createElement("label"), input = document.createElement("input");
      Object.assign(input, { type: "radio", name: box.id, value: key });
      label.append(input, text);
      return label;
    }));
    box.insertAdjacentHTML("beforeend", RING);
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
  const text = document.createRange();
  text.selectNodeContents(label.lastChild);
  const a = text.getBoundingClientRect(), b = box.getBoundingClientRect();
  ring.style.transform = `translate(${a.left - b.left + a.width / 2}px, ${label.offsetTop}px)`;
}
const placeAll = () => document.querySelectorAll(".words").forEach(place);

/* ---------- what can be chosen now ---------- */

function choose(next) {
  format = next;
  const kind = kindOf(format);
  if (kind) {
    for (const img of document.querySelectorAll(".choir-seat img")) img.classList.toggle("on", img.dataset.kind === kind);
    words($("all"), Object.entries(EVERY), format, choose);
  }
  offer();
}

// Only what makes sense for what you brought.
function offer() {
  const own = files.length > 0;
  const rows = own ? files.map((f) => f.offers).reduce((kept, next) => kept.filter((row) => next.includes(row))) : ["video", "audio", "image"];
  const kinds = rows.filter((row) => row in KINDS), unzip = rows.includes("unzip") && !phone;
  if (!(kinds.includes(kindOf(format)) || (own && (format === "pack" || (format === "unpack" && unzip))))) {
    format = unzip ? "unpack" : kinds.length ? Object.keys(KINDS[kinds[0]])[0] : "pack";
  }

  const few = own ? (kinds.length ? Object.keys(KINDS[kinds[0]]).slice(0, 3) : []) : ["mp4", "mp3", "gif"];
  if (kindOf(format) && !few.includes(format)) few[2] = format;
  if (own) few.push(...(unzip ? ["unpack"] : []), "pack");
  words($("formats"), few.map((f) => [f, EVERY[f] || ZIP[f]]), format, choose);
  $("formats").querySelector("button")?.remove();
  if (kinds.length) {
    const all = Object.assign(document.createElement("button"), { type: "button", className: "text", textContent: "All" });
    all.addEventListener("click", () => {
      $("sheet").showModal();
      words($("more"), kinds.flatMap((kind) => Object.entries(KINDS[kind])), format, (f) => { choose(f); setTimeout(() => $("sheet").close(), 450); });
    });
    $("formats").append(all);
  }

  const kind = kindOf(format), source = own ? "file" : "link";
  $("quality").hidden = NO_QUALITY.includes(format) || (format === "gif" && !own);
  if (!$("quality").hidden) {
    const [usual, steps] = QUALITY[source][kind];
    words($("quality"), steps, picked[source + kind] || usual, (q) => { picked[source + kind] = q; });
  }
  $("limit").hidden = NO_LIMIT.includes(format);
  if (!$("limit").hidden) words($("limit"), LIMIT, limit, (n) => { limit = n; });
  $("cut").hidden = !["video", "audio"].includes(kind);
  tools();
}

/* ---------- states: idle, reading, ready, signin, working, done ---------- */

function state(name) {
  hero.dataset.state = name;
  const open = !["idle", "reading"].includes(name);
  intro.hidden = open;
  found.hidden = !open;
  found.inert = name === "working";
  $("formats").hidden = name === "signin";
  if (name === "signin") $("quality").hidden = $("extras").hidden = true;
  $("signin").hidden = name !== "signin";
  $("sign").setAttribute("d", name === "working" ? SIGN.stop : SIGN.save);
  $("go").setAttribute("aria-label", name === "working" ? "Stop" : "Save");
  if (name !== "working") halo(100);
  tools();
  requestAnimationFrame(placeAll);
}

// The second quiet button: the phone while nothing is happening, cutting and shrinking once something is.
function tools() {
  const name = hero.dataset.state, more = name === "ready" || name === "done";
  const some = !$("cut").hidden || !$("limit").hidden;
  $("phone").hidden = !((name === "idle" && local && !phone) || (more && some));
  $("phone").textContent = more ? ($("extras").hidden ? "Cut or shrink" : "Don't cut or shrink") : "Use on your phone";
  if (!some) $("extras").hidden = true;
}

// Only the arc above the shoulders can be seen, so 0 to 100 runs over that part.
function halo(share) {
  $("halo").style.strokeDashoffset = hero.dataset.state === "reading" ? "" : share >= 100 ? 0 : 78 - share * .65;
}

let act = null;
function say(text, word, go) {
  $("note").textContent = text;
  $("act").hidden = !word;
  $("act").textContent = word || "";
  act = go;
}

const ready = () => say("", "Or choose your files", pickFiles);
const forget = (list) => { if (list.length) ask("/api/files/forget", { ids: list.map((f) => f.id) }).catch(() => {}); };

function letGo() {
  turn++;
  forget(files);
  if (files.length) { formats.file = format; format = formats.link; }
  files = [];
  signin = "";
  $("link").value = $("from").value = $("to").value = limit = "";
  $("link").readOnly = false;
  $("extras").hidden = true;
  state("idle");
  choose(format);
  ready();
}

function show(name, picture, note) {
  $("name").textContent = $("name").title = name;
  $("picture").hidden = !picture;
  if (picture) $("picture").src = picture;
  state("ready");
  offer();
  placeAll();
  say(note, "Clear", letGo);
}

function fail(error) {
  if (error.code === "off") {
    state("idle");
    $("start").hidden = false;
    return say(error.message, "Start it again", begin);
  }
  if (error.code === "signin" && !phone) {
    $("name").textContent = signin ? "That browser isn't signed in" : error.message;
    $("picture").hidden = true;
    state("signin");
    words($("signin"), BROWSERS, signin, (browser) => { signin = browser; look(); });
    return say("Choose the browser you're signed in with. It stays on this computer.", "Clear", letGo);
  }
  if (hero.dataset.state !== "ready") state("idle");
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

function begin() {
  $("open").href = `http://localhost:4873/#${new URLSearchParams({ url: link(), format })}`;
  $("start").scrollIntoView();
  $("copy").focus({ preventScroll: true });
}

async function look() {
  const mine = ++turn;
  if (!link()) return letGo();
  if (!isLink(link()) || !local) return;
  eager = false;
  state("reading");
  say("Reading the link");
  try {
    const it = await ask("/api/look", { url: link(), signin: signin || undefined });
    if (mine !== turn) return;
    show(it.title, it.picture, [it.site, clock(it.seconds)].filter(Boolean).join(", "));
    if (eager) save();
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
  if (!list.length || job || hero.dataset.state === "working") return;
  if (!local) return begin();
  letGo();
  hero.scrollIntoView();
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

async function save() {
  if (hero.dataset.state === "working") { if (job) ask(`/api/jobs/${job}/stop`, {}).catch(() => {}); return; }
  const own = files.length > 0;
  if (!own && !isLink(link())) {
    say(link() ? "That isn't a link. It should start with https://" : "Paste a link first.", "Or choose your files", pickFiles);
    return $("link").focus();
  }
  if (!local) return begin();
  if (hero.dataset.state === "signin") return;
  if (hero.dataset.state === "reading" && !own && !$("link").readOnly) { eager = true; return say("Reading the link, then saving"); }
  if (hero.dataset.state === "reading") return;
  if (found.hidden) { look(); eager = true; return; }
  const extra = !$("extras").hidden, chosen = $("quality").querySelector("input:checked")?.value;
  $("link").blur();
  state("working");
  halo(0);
  say("Starting");
  try {
    let now = await ask("/api/jobs", {
      ...(own ? { files: files.map((f) => f.id) } : { url: link(), signin: signin || undefined }),
      format,
      quality: $("quality").hidden ? "best" : chosen,
      limit: extra && !$("limit").hidden ? Number(limit) || undefined : undefined,
      start: extra && !$("cut").hidden ? $("from").value : undefined,
      end: extra && !$("cut").hidden ? $("to").value : undefined,
    });
    job = now.id;
    while (now.state === "downloading" || now.state === "converting") {
      // A link is saved first and converted after, and the halo should never go back.
      halo(own ? now.percent : now.state === "converting" ? 85 + now.percent * .15 : now.percent * .85);
      say(`${now.state === "converting" ? "Converting" : "Saving"}, ${now.percent}%`);
      await new Promise((r) => setTimeout(r, 300));
      now = await ask(`/api/jobs/${job}`);
    }
    const last = now.id;
    if (now.state === "done") {
      state("done");
      $("name").textContent = $("name").title = now.file;
      const note = now.note ? `${now.note} ` : "";
      if (phone) say(`${note}Ready.`, "Save on this phone", () => location.assign(`/api/jobs/${last}/file`));
      else say(`${note}Saved in ${now.folder}.`, "Show", () => ask(`/api/jobs/${last}/show`, {}).catch((e) => say(e.message)));
    } else {
      state("ready");
      if (now.state === "stopped") say("Stopped.", "Clear", letGo);
      else fail(Object.assign(new Error(now.note), { code: now.code }));
    }
  } catch (error) { state("ready"); fail(error); }
  job = null;
}

/* ---------- hands ---------- */

let wait;
$("link").addEventListener("input", () => {
  clearTimeout(wait);
  if (hero.dataset.state !== "working") wait = setTimeout(() => { signin = ""; look(); }, 250);
});
$("link").addEventListener("focus", (e) => e.target.select());
$("form").addEventListener("submit", (e) => { e.preventDefault(); save(); });
$("act").addEventListener("click", () => act?.());
$("choose").addEventListener("click", pickFiles);
$("files").addEventListener("change", ({ target }) => { take([...target.files]); target.value = ""; });
for (const id of ["from", "to"]) $(id).addEventListener("keydown", (e) => { if (e.key === "Enter") save(); });

$("phone").addEventListener("click", async () => {
  if (hero.dataset.state !== "idle") {
    $("extras").hidden = !$("extras").hidden;
    tools();
    return placeAll();
  }
  try {
    const door = await ask("/api/phone", {});
    $("code").src = door.code;
    $("address").textContent = door.address;
    $("pair").showModal();
  } catch (error) { fail(error); }
});
$("pair-off").addEventListener("click", () => { ask("/api/phone/off", {}).catch(fail); $("pair").close(); });
$("pair-close").addEventListener("click", () => $("pair").close());
$("close").addEventListener("click", () => $("sheet").close());
for (const box of document.querySelectorAll("dialog")) box.addEventListener("click", (e) => { if (e.target === box) box.close(); });

// Drop or paste files anywhere on the page.
const carries = (e) => e.dataTransfer?.types.includes("Files");
addEventListener("dragover", (e) => { if (carries(e)) e.preventDefault(); });
addEventListener("drop", (e) => { if (carries(e)) { e.preventDefault(); take([...e.dataTransfer.files]); } });
addEventListener("paste", (e) => {
  const list = [...(e.clipboardData?.files || [])];
  if (list.length) { e.preventDefault(); take(list); }
});

$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("command").textContent); } catch { return getSelection().selectAllChildren($("command")); }
  $("copy-sign").setAttribute("d", SIGN.done);
  setTimeout(() => $("copy-sign").setAttribute("d", SIGN.copy), 1600);
});
addEventListener("resize", placeAll);

/* ---------- start ---------- */

const command = (system) => {
  $("command").textContent = COMMAND[system];
  $("app").textContent = system === "windows" ? "PowerShell" : "Terminal";
};
const system = /Win/.test(navigator.userAgent) ? "windows" : "unix";
words($("system"), [["unix", "Mac or Linux"], ["windows", "Windows"]], system, command);
command(system);
$("copy-sign").setAttribute("d", SIGN.copy);
$("start").hidden = local;

const handed = new URLSearchParams(location.hash.slice(1));
state("idle");
choose(handed.get("format") in EVERY ? handed.get("format") : "mp4");
ready();
if (local) {
  if (handed.get("url")) { $("link").value = handed.get("url"); history.replaceState(null, "", "/"); look(); }
  ask("/api/status").then((status) => { phone = status.phone; tools(); }).catch(() => {});
}
document.body.classList.add("arrive");
document.fonts.ready.then(() => { placeAll(); requestAnimationFrame(() => document.body.classList.add("settled")); });
