"use strict";

const HOME = "https://imjustinliao.github.io/Holy-Video-Downloader"; // build.sh puts a fork's own address here
const COMMAND = {
  unix: `curl -fsSL ${HOME}/start.sh | sh`,
  windows: `irm ${HOME}/start.ps1 | iex`,
};
const SIGN = {
  download: "M12 5v10M7.5 11 12 15.5 16.5 11M6 19h12",
  stop: "M8 8h8v8H8z",
  copy: "M9 9h10v10H9zM15 9V5H5v10h4",
  done: "M5.5 12.5 10 17l8.5-9.5",
  add: "M12 6v12M6 12h12",
  clear: "M7 7l10 10M17 7 7 17",
};
const ROWS = {
  video: ["mp4", "mov", "mkv", "webm", "avi", "gif"],
  audio: ["mp3", "m4a", "wav", "flac", "ogg", "opus"],
  image: ["jpg", "png", "webp", "avif", "ico", "pdf"],
  zip: ["pack", "unpack"],
};
// The second scale. A link has a best version; your own file can stay as it is, shrink or grow.
const QUALITY = {
  link: {
    video: ["Quality", "1080", [["480", "480p"], ["720", "720p"], ["1080", "1080p"], ["best", "Best"]]],
    audio: ["Quality", "best", [["128", "128k"], ["192", "192k"], ["320", "320k"], ["best", "Best"]]],
    image: ["Size", "same", [["same", "Same"], ["25", "25%"], ["50", "50%"], ["200", "2×"], ["400", "4×"]]],
  },
  file: {
    video: ["Size", "same", [["same", "Same"], ["480", "480p"], ["720", "720p"], ["1080", "1080p"], ["2160", "4K"]]],
    audio: ["Quality", "best", [["128", "128k"], ["192", "192k"], ["320", "320k"], ["best", "Best"]]],
    image: ["Size", "same", [["same", "Same"], ["25", "25%"], ["50", "50%"], ["200", "2×"], ["400", "4×"]]],
  },
};
const NO_QUALITY = ["wav", "flac", "ico", "pack", "unpack"];
const NO_LIMIT = ["gif", "wav", "flac", "png", "ico", "pdf", "pack", "unpack"];

const $ = (id) => document.getElementById(id);
const chosen = (name) => document.querySelector(`input[name="${name}"]:checked`)?.value ?? "";

// The same page is served by the helper (it works) and by GitHub Pages (it shows how to start).
// A phone reaches the helper through a plain network address.
const local = /^(localhost|\d+\.\d+\.\d+\.\d+)$/.test(location.hostname) && !location.search.includes("public");
let phone = false;

const picked = {};    // what was last chosen on the second scale, for each kind
const formats = {};   // the format last chosen for a link and for files, so neither changes the other
let files = [];      // your own files, once the helper has them
let job = null;      // the running download's id
let last = null;     // the finished one, for Show
let reading = 0;     // only the newest link may write to the page

/* ---------- the parts ---------- */

function setNeedles() {
  for (const tuner of document.querySelectorAll(".tuner")) {
    const label = tuner.querySelector("input:checked")?.parentElement;
    tuner.querySelector(".needle").hidden = !label?.offsetWidth;
    if (!label?.offsetWidth) continue;
    const a = label.getBoundingClientRect(), b = tuner.getBoundingClientRect();
    tuner.querySelector(".needle").style.transform =
      `translate(${Math.round(a.left - b.left + a.width / 2)}px, ${Math.round(a.top - b.top)}px)`;
  }
}

// Where the needle of a real arm would be: it crosses the record as the file arrives.
function setArm(share) {
  if (share === null) return void ($("arm").style.transform = "");
  const far = 266.27, length = 242;
  const radius = 170 - share * 96;
  const angle = Math.acos((far ** 2 + length ** 2 - radius ** 2) / (2 * far * length)) * 180 / Math.PI;
  $("arm").style.transform = `rotate(${55.7 - angle}deg)`;
}

function say(title, note = "") {
  $("title").textContent = title;
  $("title").title = title;
  $("note").textContent = note;
}

function setKey(running) {
  $("sign").setAttribute("d", running ? SIGN.stop : SIGN.download);
  $("word").textContent = running ? "Stop" : verb();
}

const kindOf = (format) => Object.keys(ROWS).find((kind) => ROWS[kind].includes(format));
const running = () => $("word").textContent === "Stop";

function verb() {
  if (!files.length) return "Download";
  return { pack: "Zip", unpack: "Unzip" }[chosen("format")] || "Convert";
}

// The record always finishes its turn, so the picture comes to rest upright.
let spinning = false;
function turn(on) {
  spinning = on;
  if (on || matchMedia("(prefers-reduced-motion: reduce)").matches) $("player").classList.toggle("turning", on);
}

// Only the rows that make sense for what you brought.
function offer() {
  const all = files.length ? files.map((f) => f.offers) : [["video", "audio", "image"]];
  const rows = all.reduce((kept, next) => kept.filter((row) => next.includes(row)));
  const unzip = files.length && files.every((f) => f.offers.includes("unzip"));
  for (const scale of document.querySelectorAll("[data-offer]")) scale.hidden = !rows.includes(scale.dataset.offer);
  document.querySelector('input[value="unpack"]').parentElement.hidden = !unzip || phone;
  if (!rows.includes(kindOf(chosen("format"))) || (chosen("format") === "unpack" && !unzip)) {
    const first = unzip && !phone ? "unpack" : ROWS[rows[0]][0];
    document.querySelector(`input[name="format"][value="${first}"]`).checked = true;
  }
  tune();
}

function tune() {
  const format = chosen("format"), kind = kindOf(format), source = files.length ? "file" : "link";
  const fixed = NO_QUALITY.includes(format) || (format === "gif" && source === "link");
  const [name, usual, stops] = QUALITY[source][kind] || QUALITY.file.image;
  const now = fixed ? "" : picked[source + kind] || usual;
  $("quality-name").textContent = name;
  $("quality").querySelector(".stops").replaceChildren(...stops.map(([value, text]) => {
    const label = document.createElement("label"), input = document.createElement("input"), span = document.createElement("span");
    Object.assign(input, { type: "radio", name: "quality", value, checked: value === now });
    span.textContent = text;
    label.append(input, span);
    return label;
  }));
  $("quality").disabled = fixed;
  $("limit").disabled = NO_LIMIT.includes(format);
  $("cut").disabled = !["video", "audio"].includes(kind);
  if (!job && !running()) $("word").textContent = verb();
  setNeedles();
}

/* ---------- talking to the helper ---------- */

async function ask(path, body) {
  let reply;
  try {
    reply = await fetch(path, body && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    needHelper("The helper is off.", "Run this line in Terminal to start it again.");
    throw Object.assign(new Error("The helper is off."), { code: "off" });
  }
  const data = await reply.json();
  if (!reply.ok) throw Object.assign(new Error(data.error), { code: data.code });
  return data;
}

function needHelper(title, text) {
  if (title) $("setup-title").textContent = title;
  if (text) $("setup-text").textContent = text;
  $("running").hidden = local;
  $("setup").hidden = false;
  setNeedles();
}

function setCommand() {
  $("command").textContent = COMMAND[chosen("system")];
  const app = document.querySelector(".app");
  if (app) app.textContent = chosen("system") === "windows" ? "PowerShell" : "Terminal";
}

const link = () => $("link").value.trim();
const isLink = (text) => /^https?:\/\/[^\s/]+\.[^\s]+$/i.test(text);
const signin = () => chosen("signin") || undefined;

function clock(seconds) {
  if (!seconds) return "";
  const s = Math.round(seconds), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return `${h ? `${h}:${String(m).padStart(2, "0")}` : m}:${String(s % 60).padStart(2, "0")}`;
}

function fail(error) {
  say(error.message, "");
  if (error.code === "signin" && phone) say(error.message, "Open this link on the computer instead.");
  else if (error.code === "signin") {
    $("signin-title").textContent = error.message;
    say("Sign-in needed", signin() ? "That browser isn't signed in. Try another." : "Choose a browser below.");
    $("signin").hidden = false;
    setNeedles();
  }
}

/* ---------- your own files ---------- */

const bytes = (n) => n < 1e6 ? `${Math.max(1, Math.round(n / 1e3))} KB` : n < 1e9 ? `${(n / 1e6).toFixed(1)} MB` : `${(n / 1e9).toFixed(2)} GB`;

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

async function take(list) {
  if (!list.length || running()) return;
  if (!local) return startFirst();
  letGo();
  const mine = ++reading, total = [...list].reduce((sum, f) => sum + f.size, 0);
  $("link").value = list.length === 1 ? list[0].name : `${list.length} files`;
  $("link").readOnly = true;
  setPick(true);
  turn(true);
  say("Reading", bytes(total));
  const got = [];
  let before = 0;
  try {
    for (const file of list) {
      got.push(await send(file, (n) => {
        if (mine === reading && total > 5e7) say("Reading", `${Math.round((before + n) / total * 100)}%`);
      }));
      before += file.size;
      if (mine !== reading) return forget(got);
    }
    files = got;
    formats.link = chosen("format");
    setFormat(formats.file);
    showPicture(got.find((f) => f.picture)?.picture);
    const one = got[0];
    say(got.length === 1 ? one.name : `${got.length} files`,
      got.length === 1 ? [one.width && `${one.width} × ${one.height}`, clock(one.seconds), bytes(one.size)].filter(Boolean).join(", ") : bytes(total));
    offer();
  } catch (error) {
    forget(got);
    if (mine === reading) { letGo(); fail(error); }
  }
  if (mine === reading) turn(false);
}

const forget = (list) => { if (list.length) ask("/api/files/forget", { ids: list.map((f) => f.id) }).catch(() => {}); };

function letGo() {
  reading++;
  forget(files);
  if (files.length) { formats.file = chosen("format"); setFormat(formats.link); }
  files = [];
  $("link").value = "";
  $("link").readOnly = false;
  $("show").hidden = true;
  setPick(false);
  showPicture(null);
  say("");
  turn(false);
  offer();
}

function setFormat(format) {
  if (format) document.querySelector(`input[name="format"][value="${format}"]`).checked = true;
}

function setPick(full) {
  $("pick-sign").setAttribute("d", full ? SIGN.clear : SIGN.add);
  $("pick-word").textContent = full ? "Clear" : "Files";
}

function showPicture(address) {
  if (address) $("picture").src = address;
  $("picture").hidden = !address;
}

function startFirst() {
  $("open").href = `http://localhost:4873/#${new URLSearchParams({ url: link(), format: chosen("format") })}`;
  const small = getComputedStyle(document.querySelector(".only-phone")).display !== "none";
  say("Start the helper first", small ? "It runs on your computer. See below." : "The line is just below.");
  $("setup").scrollIntoView({ block: "nearest", behavior: "smooth" });
  if (!small) $("copy").focus({ preventScroll: true });
}

async function look() {
  const mine = ++reading;
  $("picture").hidden = true;
  $("show").hidden = true;
  say("");
  setArm(null);
  if (!isLink(link()) || !local) return turn(false);
  turn(true);
  say("Reading the link");
  try {
    const found = await ask("/api/look", { url: link(), signin: signin() });
    if (mine !== reading) return;
    showPicture(found.picture);
    say(found.title, [found.site, clock(found.seconds)].filter(Boolean).join(", "));
    $("signin").hidden = !signin();
  } catch (error) {
    if (mine === reading) fail(error);
  }
  if (mine === reading && !job) turn(false);
}

async function download() {
  if (!link()) { say("Paste a link or add files first"); return $("link").focus(); }
  if (!files.length && !isLink(link())) { say("That isn't a link", "It should start with https://"); return $("link").focus(); }
  if (!local) return startFirst();
  const mine = ++reading;
  const own = files.length > 0, title = own || !$("picture").hidden ? $("title").textContent : "";
  $("show").hidden = true;
  setKey(true);
  turn(true);
  setArm(0);
  say(title || "Starting", title ? "Starting" : "");
  if (phone) {  // the keyboard and the browser's own bar would cover the progress
    $("link").blur();
    $("note").scrollIntoView({ block: "center", behavior: "smooth" });
  }
  try {
    let now = await ask("/api/jobs", {
      ...(own ? { files: files.map((f) => f.id) } : { url: link(), signin: signin() }),
      format: chosen("format"),
      quality: $("quality").disabled ? "best" : chosen("quality"),
      limit: $("more").open && !$("limit").disabled ? Number(chosen("limit")) || undefined : undefined,
      start: $("more").open && !$("cut").disabled ? $("start").value : undefined,
      end: $("more").open && !$("cut").disabled ? $("end").value : undefined,
    });
    job = now.id;
    while (now.state === "downloading" || now.state === "converting") {
      const word = now.state === "converting" ? "Converting" : "Downloading";
      say(title || word, `${title ? `${word} ` : ""}${now.percent}%`);
      setArm(own ? now.percent / 100 : now.state === "converting" ? .85 + now.percent * .0015 : now.percent * .0085);
      await new Promise((r) => setTimeout(r, 400));
      now = await ask(`/api/jobs/${job}`);
    }
    if (now.state === "done") {
      last = now.id;
      say(now.file, now.note || (phone ? "Ready to save on this phone" : `Saved in ${now.folder}`));
      $("show").hidden = false;
      setArm(1);
      setTimeout(() => job || setArm(null), 1200);
    } else {
      setArm(null);
      if (now.state === "stopped") say(title || "Stopped", title ? "Stopped" : "");
      else fail(Object.assign(new Error(now.note), { code: now.code }));
    }
  } catch (error) {
    setArm(null);
    if (mine === reading) fail(error);
  }
  job = null;
  setKey(false);
  turn(false);
}

/* ---------- hands ---------- */

document.querySelector(".label").addEventListener("animationiteration", () => {
  if (!spinning) $("player").classList.remove("turning");
});

let wait;
$("link").addEventListener("input", () => { clearTimeout(wait); wait = setTimeout(() => job || look(), 250); });
$("link").addEventListener("focus", (e) => e.target.select());

$("pick").addEventListener("click", () => {
  if (running()) return;
  if ($("link").readOnly) { letGo(); $("link").focus(); } else $("files").click();
});
$("files").addEventListener("change", ({ target }) => { take([...target.files]); target.value = ""; });

// Drop or paste files anywhere on the page.
const carries = (event) => event.dataTransfer?.types.includes("Files");
addEventListener("dragover", (event) => { if (carries(event)) { event.preventDefault(); $("player").classList.add("over"); } });
addEventListener("dragleave", (event) => { if (!event.relatedTarget) $("player").classList.remove("over"); });
addEventListener("drop", (event) => {
  $("player").classList.remove("over");
  if (carries(event)) { event.preventDefault(); take([...event.dataTransfer.files]); }
});
addEventListener("paste", (event) => {
  const list = [...(event.clipboardData?.files || [])];
  if (list.length) { event.preventDefault(); take(list); }
});
$("more").addEventListener("toggle", setNeedles);

$("player").addEventListener("submit", (event) => {
  event.preventDefault();
  if (job) ask(`/api/jobs/${job}/stop`, {}).catch(() => {});
  else if (!running()) download();
});

$("show").addEventListener("click", () => {
  if (phone) location.assign(`/api/jobs/${last}/file`);
  else ask(`/api/jobs/${last}/show`, {}).catch(fail);
});

$("phone").addEventListener("click", async () => {
  const opening = $("pair").hidden;
  try {
    const door = await ask(opening ? "/api/phone" : "/api/phone/off", {});
    if (opening) { $("code").src = door.code; $("address").textContent = door.address; }
    $("pair").hidden = !opening;
    $("phone").textContent = opening ? "Turn off phone" : "Use on your phone";
    if (opening) $("pair").scrollIntoView({ block: "nearest", behavior: "smooth" });
  } catch (error) { fail(error); }
});

$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("command").textContent); } catch {
    getSelection().selectAllChildren($("command"));
    return;
  }
  $("copy-sign").setAttribute("d", SIGN.done);
  setTimeout(() => $("copy-sign").setAttribute("d", SIGN.copy), 1600);
});

document.addEventListener("change", ({ target }) => {
  if (target.name === "format") tune();
  if (target.name === "quality") picked[(files.length ? "file" : "link") + kindOf(chosen("format"))] = target.value;
  if (target.name === "system") setCommand();
  if (target.name === "signin" && !job) look();
  setNeedles();
});
addEventListener("resize", setNeedles);

/* ---------- start ---------- */

if (/Win/.test(navigator.userAgent)) document.querySelector('input[value="windows"]').checked = true;
setCommand();

const handed = new URLSearchParams(location.hash.slice(1));
const format = document.querySelector(`input[name="format"][value="${CSS.escape(handed.get("format") || "mp4")}"]`);
if (format) format.checked = true;
tune();
if (local) {
  if (handed.get("url")) { $("link").value = handed.get("url"); history.replaceState(null, "", "/"); look(); }
  ask("/api/status").then((status) => {
    phone = status.phone;
    $("phone").hidden = phone;
    if (phone) $("show").lastElementChild.textContent = "Save";
    offer();
  }).catch(() => {});
} else {
  needHelper();
}
document.fonts.ready.then(() => {
  setNeedles();
  requestAnimationFrame(() => document.body.classList.add("settled"));
});
