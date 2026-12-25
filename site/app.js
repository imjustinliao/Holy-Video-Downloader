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
};
const AUDIO = ["mp3", "m4a", "wav", "flac", "ogg", "opus"];
const FIXED = ["wav", "flac", "gif"]; // these have no quality to choose
const QUALITY = {
  video: [["480", "480p"], ["720", "720p"], ["1080", "1080p"], ["best", "Best"]],
  audio: [["128", "128k"], ["192", "192k"], ["320", "320k"], ["best", "Best"]],
};

const $ = (id) => document.getElementById(id);
const chosen = (name) => document.querySelector(`input[name="${name}"]:checked`).value;

// The same page is served by the helper (it works) and by GitHub Pages (it shows how to start).
// A phone reaches the helper through a plain network address.
const local = /^(localhost|\d+\.\d+\.\d+\.\d+)$/.test(location.hostname) && !location.search.includes("public");
let phone = false;

const quality = { video: "1080", audio: "best" };
let job = null;      // the running download's id
let last = null;     // the finished one, for Show
let reading = 0;     // only the newest link may write to the page

/* ---------- the parts ---------- */

function setNeedles() {
  for (const tuner of document.querySelectorAll(".tuner")) {
    const label = tuner.querySelector("input:checked")?.parentElement;
    if (!label || !label.offsetWidth) continue;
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
  $("word").textContent = running ? "Stop" : "Download";
}

// The record always finishes its turn, so the picture comes to rest upright.
let spinning = false;
function turn(on) {
  spinning = on;
  if (on || matchMedia("(prefers-reduced-motion: reduce)").matches) $("player").classList.toggle("turning", on);
}

function tune() {
  const format = chosen("format");
  const kind = AUDIO.includes(format) ? "audio" : "video";
  const inputs = [...document.querySelectorAll('input[name="quality"]')];
  inputs.forEach((input, i) => {
    [input.value, input.nextElementSibling.textContent] = QUALITY[kind][i];
    input.checked = input.value === quality[kind];
  });
  $("quality").disabled = FIXED.includes(format);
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
    if (found.picture) { $("picture").src = found.picture; $("picture").hidden = false; }
    say(found.title, [found.site, clock(found.seconds)].filter(Boolean).join(", "));
    $("signin").hidden = !signin();
  } catch (error) {
    if (mine === reading) fail(error);
  }
  if (mine === reading && !job) turn(false);
}

async function download() {
  if (!link()) { say("Paste a link first"); return $("link").focus(); }
  if (!isLink(link())) { say("That isn't a link", "It should start with https://"); return $("link").focus(); }
  if (!local) {
    $("open").href = `http://localhost:4873/#${new URLSearchParams({ url: link(), format: chosen("format") })}`;
    say("Start the helper first", "The line is just below.");
    return $("copy").focus();
  }
  const mine = ++reading;
  const title = $("picture").hidden ? "" : $("title").textContent;
  $("show").hidden = true;
  setKey(true);
  turn(true);
  setArm(0);
  say(title || "Starting", title ? "Starting" : "");
  try {
    let now = await ask("/api/jobs", {
      url: link(), format: chosen("format"), signin: signin(),
      quality: $("quality").disabled ? "best" : chosen("quality"),
    });
    job = now.id;
    while (now.state === "downloading" || now.state === "converting") {
      const word = now.state === "converting" ? "Converting" : "Downloading";
      say(title || word, `${title ? `${word} ` : ""}${now.percent}%`);
      setArm(now.state === "converting" ? .85 + now.percent * .0015 : now.percent * .0085);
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

$("player").addEventListener("submit", (event) => {
  event.preventDefault();
  if (job) ask(`/api/jobs/${job}/stop`, {}).catch(() => {});
  else if ($("word").textContent === "Download") download();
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
  if (target.name === "quality") quality[AUDIO.includes(chosen("format")) ? "audio" : "video"] = target.value;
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
  }).catch(() => {});
} else {
  needHelper();
}
document.fonts.ready.then(() => {
  setNeedles();
  requestAnimationFrame(() => document.body.classList.add("settled"));
});
