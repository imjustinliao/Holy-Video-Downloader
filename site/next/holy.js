"use strict";
const HOME = "https://imjustinliao.github.io/Holy-Video-Downloader";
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
const BEST = { 480: "480p", 720: "720p", 1080: "1080p", best: "Best" };
const SIZE = { same: "Same size", 25: "25%", 50: "50%", 200: "2×", 400: "4×" };

const $ = (id) => document.getElementById(id);
const hero = document.querySelector(".hero");
const local = /^(localhost|\d+\.\d+\.\d+\.\d+)$/.test(location.hostname) && !location.search.includes("public");
const kindOf = (format) => Object.keys(KINDS).find((kind) => format in KINDS[kind]);
const nameOf = (format) => format === "pack" ? "ZIP" : KINDS[kindOf(format)][format];

let format = "mp4", quality = "1080", files = [], job = null, last = null, turn = 0;

/* ---------- words: one of a few, and the chosen one wears the halo ---------- */

function words(box, name, options, value, pick) {
  box.replaceChildren(...Object.entries(options).map(([key, text]) => {
    const label = document.createElement("label"), input = document.createElement("input");
    Object.assign(input, { type: "radio", name, value: key, checked: key === value });
    input.addEventListener("change", () => { place(box); pick(key); });
    label.append(input, text);
    return label;
  }));
  box.insertAdjacentHTML("beforeend", '<svg class="ring" viewBox="0 0 38 15" aria-hidden="true"><ellipse cx="19" cy="7.5" rx="16" ry="5" transform="rotate(-7 19 7.5)"/></svg>');
  place(box);
}
function place(box) {
  const label = box.querySelector("input:checked")?.parentElement, ring = box.querySelector(".ring");
  if (!ring) return;
  ring.style.visibility = label?.offsetWidth ? "" : "hidden";
  if (!label?.offsetWidth) return;
  const text = document.createRange(); text.selectNodeContents(label.lastChild);
  const a = text.getBoundingClientRect(), b = box.getBoundingClientRect();
  ring.style.transform = `translate(${a.left - b.left + a.width / 2}px, ${label.offsetTop}px)`;
}
const placeAll = () => document.querySelectorAll(".words").forEach(place);

/* ---------- choosing ---------- */

const every = Object.assign({}, ...Object.values(KINDS));
function choose(next) {
  format = next;
  if (kindOf(format)) for (const img of document.querySelectorAll(".choir-seat img")) img.classList.toggle("on", img.dataset.kind === kindOf(format));
  words($("all"), "all", every, kindOf(format) ? format : "mp4", choose);
  offer();
}
function offer() {
  const kinds = files.length ? files.map((f) => f.offers).reduce((a, b) => a.filter((k) => b.includes(k))) : ["video", "audio", "image"];
  if (files.length && format !== "pack" && !kinds.includes(kindOf(format))) format = Object.keys(KINDS[kinds[0]] || { pack: 1 })[0];
  const few = files.length
    ? [...(kinds[0] in KINDS ? Object.keys(KINDS[kinds[0]]).slice(0, 3) : []), "pack"]
    : ["mp4", "mp3", "gif"];
  if (!few.includes(format)) few[few.length - (files.length ? 2 : 1)] = format;
  words($("formats"), "format", Object.fromEntries(few.map((f) => [f, nameOf(f)])), format, (f) => choose(f));
  if (kinds.some((k) => k in KINDS)) {
    const more = Object.assign(document.createElement("button"), { type: "button", className: "text", textContent: "All" });
    more.addEventListener("click", () => {
      const open = Object.assign({}, ...kinds.filter((k) => k in KINDS).map((k) => KINDS[k]));
      $("sheet").showModal();
      words($("more"), "more", open, format, (f) => { choose(f); setTimeout(() => $("sheet").close(), 420); });
    });
    $("formats").append(more);
  }
  const plain = files.length || kindOf(format) === "image";
  const scale = plain ? SIZE : BEST;
  if (!(quality in scale)) quality = plain ? "same" : "1080";
  const none = ["wav", "flac", "ico", "pack", "gif"].includes(format) || kindOf(format) === "audio" || (files.length && kindOf(format) === "video");
  $("quality").hidden = none;
  if (!none) words($("quality"), "quality", scale, quality, (q) => { quality = q; });
}

/* ---------- states ---------- */

function state(name) {
  hero.dataset.state = name;
  const idle = name === "idle";
  document.querySelector(".intro").hidden = !idle && name !== "reading";
  document.querySelector(".found").hidden = idle || name === "reading";
  $("sign").setAttribute("d", name === "working" ? SIGN.stop : SIGN.save);
  $("go").setAttribute("aria-label", name === "working" ? "Stop" : "Save");
  document.querySelector(".found").inert = name === "working";
  if (name !== "working") halo(100);
  requestAnimationFrame(placeAll);
}
// Only the arc above the shoulders can be seen, so 0 to 100 runs over that part.
const halo = (share) => { $("halo").style.strokeDashoffset = hero.dataset.state === "reading" ? "" : share >= 100 ? 0 : 78 - share * .65; };
let act = null;
function say(text, word, fn) {
  $("note").textContent = text;
  $("act").hidden = !word;
  $("act").textContent = word || "";
  act = fn;
}
const clock = (s) => !s ? "" : `${s >= 3600 ? `${Math.floor(s / 3600)}:` : ""}${String(Math.floor(s / 60) % 60).padStart(s >= 3600 ? 2 : 1, "0")}:${String(Math.round(s) % 60).padStart(2, "0")}`;
function reset() {
  turn++; if (files.length) ask("/api/files/forget", { ids: files.map((f) => f.id) }).catch(() => {});
  files = []; $("link").value = ""; $("link").readOnly = false;
  if (!kindOf(format)) format = "mp4";
  offer(); state("idle"); say("", "Or choose your files", pickFiles);
}
const pickFiles = () => local ? $("files").click() : begin();
function begin() { $("start").scrollIntoView(); $("copy").focus({ preventScroll: true }); }
function show(name, picture, note) {
  $("name").textContent = name;
  $("picture").hidden = !picture; if (picture) $("picture").src = picture;
  state("ready"); offer(); say(note, "Clear", reset);
}

/* ---------- the helper ---------- */

async function ask(path, body) {
  let reply;
  try { reply = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
  catch { throw new Error("The helper is off. Start it again."); }
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error);
  return data;
}
const isLink = (text) => /^https?:\/\/[^\s/]+\.[^\s]+$/i.test(text);

async function look() {
  const url = $("link").value.trim(), mine = ++turn;
  if (!url) return reset();
  if (!isLink(url)) return;
  if (!local) return;
  state("reading"); say("Reading the link");
  try {
    const it = await ask("/api/look", { url });
    if (mine === turn) show(it.title, it.picture, [it.site, clock(it.seconds)].filter(Boolean).join(", "));
  } catch (error) { if (mine === turn) { state("idle"); say(error.message, "Clear", reset); } }
}

async function take(list) {
  if (!list.length) return;
  if (!local) return begin();
  $("top").scrollIntoView();
  if (files.length) reset();
  const mine = ++turn;
  $("link").value = list.length > 1 ? `${list.length} files` : list[0].name; $("link").readOnly = true;
  state("reading"); say("Reading your files");
  try {
    const got = [];
    for (const file of list) {
      const reply = await fetch(`/api/files?name=${encodeURIComponent(file.name)}`, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file });
      const data = await reply.json(); if (!reply.ok) throw new Error(data.error);
      got.push(data);
    }
    if (mine !== turn) return;
    files = got;
    const one = got[0];
    show(got.length > 1 ? `${got.length} files` : one.name, got.find((f) => f.picture)?.picture, one.width && got.length === 1 ? `${one.width} × ${one.height}` : "");
  } catch (error) { if (mine === turn) { reset(); say(error.message, "Choose another", pickFiles); } }
}

async function save() {
  if (job) return ask(`/api/jobs/${job}/stop`, {}).catch(() => {});
  const url = $("link").value.trim();
  if (!files.length && !isLink(url)) { $("link").focus(); return say(url ? "That isn't a link." : "Paste a link first.", "Or choose your files", pickFiles); }
  if (!local) return begin();
  if (hero.dataset.state === "reading") return;
  state("working"); halo(0); say("Starting");
  try {
    let now = await ask("/api/jobs", { ...(files.length ? { files: files.map((f) => f.id) } : { url }), format, quality: $("quality").hidden ? (kindOf(format) === "image" || (files.length && kindOf(format) === "video") ? "same" : "best") : quality });
    job = now.id;
    while (["downloading", "converting"].includes(now.state)) {
      halo(now.percent); say(`${now.state === "converting" ? "Converting" : "Saving"}, ${now.percent}%`);
      await new Promise((r) => setTimeout(r, 300));
      now = await ask(`/api/jobs/${job}`);
    }
    state("ready");
    if (now.state === "done") { last = now.id; hero.dataset.state = "done"; say(`Saved in ${now.folder}.`, "Show", () => ask(`/api/jobs/${last}/show`, {}).catch((e) => say(e.message))); }
    else say(now.state === "stopped" ? "Stopped." : now.note, "Clear", reset);
  } catch (error) { state("ready"); say(error.message, "Clear", reset); }
  job = null;
}

/* ---------- hands ---------- */

let wait;
$("link").addEventListener("input", () => { clearTimeout(wait); wait = setTimeout(look, 250); });
$("link").addEventListener("focus", (e) => e.target.select());
$("form").addEventListener("submit", (e) => { e.preventDefault(); save(); });
$("act").addEventListener("click", () => act?.());
$("choose").addEventListener("click", pickFiles);
$("files").addEventListener("change", ({ target }) => { take([...target.files]); target.value = ""; });
$("close").addEventListener("click", () => $("sheet").close());
$("sheet").addEventListener("click", (e) => { if (e.target === $("sheet")) $("sheet").close(); });
addEventListener("dragover", (e) => e.preventDefault());
addEventListener("drop", (e) => { e.preventDefault(); take([...e.dataTransfer.files]); });
$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("command").textContent); } catch { return getSelection().selectAllChildren($("command")); }
  $("copy-sign").setAttribute("d", SIGN.done);
  setTimeout(() => $("copy-sign").setAttribute("d", SIGN.copy), 1600);
});
addEventListener("resize", placeAll);

/* ---------- start ---------- */

const system = /Win/.test(navigator.userAgent) ? "windows" : "unix";
const command = (which) => { $("command").textContent = COMMAND[which]; $("app").textContent = which === "windows" ? "PowerShell" : "Terminal"; };
words($("system"), "system", { unix: "Mac or Linux", windows: "Windows" }, system, command);
command(system);
$("copy-sign").setAttribute("d", SIGN.copy);
choose("mp4"); state("idle"); say("", "Or choose your files", pickFiles);
document.body.classList.add("arrive");
document.fonts.ready.then(() => { placeAll(); requestAnimationFrame(() => document.body.classList.add("settled")); });
