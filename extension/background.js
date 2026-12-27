"use strict";
const api = globalThis.browser ?? globalThis.chrome;
const HELPER = "http://127.0.0.1:4873";
const DEFAULTS = { video: "mp4", quality: "1080", audio: "mp3" };
const web = (url) => /^https?:\/\//i.test(url || "");

const MENUS = [
  ["video", "Save video", ["page", "video", "link"]],
  ["audio", "Save sound", ["page", "video", "audio", "link"]],
  ["gif", "Save as GIF", ["page", "video", "link"]],
  ["image", "Save picture", ["image"]],
];
api.runtime.onInstalled.addListener(() => {
  api.contextMenus.removeAll(() => {
    for (const [id, title, contexts] of MENUS) api.contextMenus.create({ id, title, contexts });
  });
});

api.contextMenus.onClicked.addListener((info, tab) => {
  // A picture is already a file, so the browser can keep it by itself.
  if (info.menuItemId === "image") return api.downloads.download({ url: info.srcUrl, saveAs: false });
  const page = info.frameUrl || info.pageUrl || tab?.url;
  save(info.menuItemId, info.linkUrl || page, info.srcUrl);
});

api.runtime.onMessage.addListener((message, sender, reply) => {
  if (message?.kind) { save(message.kind, message.url); reply(true); }
});

function tell(title, text) {
  api.notifications.create({ type: "basic", iconUrl: "icons/128.png", title, message: text });
}

const badge = (text) => {
  api.action.setBadgeBackgroundColor({ color: "#0d2566" });
  api.action.setBadgeText({ text });
};

async function ask(path, body) {
  let reply;
  try {
    reply = await fetch(HELPER + path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The helper is off. Press the extension's button to see how to start it.");
  }
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error);
  return data;
}

async function save(kind, url, direct) {
  const status = (text, more) => api.storage.local.set({ last: { text, ...more } });
  if (!web(url)) return tell("Nothing to save", "Open a web page with a video first.");
  const settings = await api.storage.local.get(DEFAULTS);
  const format = kind === "video" ? settings.video : kind === "audio" ? settings.audio : "gif";
  const quality = kind === "video" ? settings.quality : "best";
  try {
    badge("…");
    let job = await ask("/api/jobs", { url, format, quality });
    while (job.state === "downloading" || job.state === "converting") {
      badge(`${job.percent}%`);
      await status(`${job.state === "converting" ? "Converting" : "Saving"}, ${job.percent}%`);
      await new Promise((done) => setTimeout(done, 700));
      job = await ask(`/api/jobs/${job.id}`);
    }
    // The page had nothing to read, but the player pointed at a plain file.
    if (job.state === "failed" && web(direct) && direct !== url) return save(kind, direct);
    if (job.state !== "done") throw new Error(job.note || "Stopped.");
    badge("✓");
    await status(`${job.file} is in ${job.folder}.`, { done: job.id });
    tell("Saved", `${job.file} is in ${job.folder}.`);
  } catch (error) {
    badge("!");
    await status(error.message);
    tell("Couldn't save", error.message);
  }
  setTimeout(() => badge(""), 6000);
}
