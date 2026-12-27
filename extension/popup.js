"use strict";
const api = globalThis.browser ?? globalThis.chrome;
const HELPER = "http://127.0.0.1:4873";
const $ = (id) => document.getElementById(id);
const DEFAULTS = { video: "mp4", quality: "1080", audio: "mp3" };

api.storage.local.get(DEFAULTS).then((settings) => {
  for (const id of Object.keys(DEFAULTS)) {
    $(id).value = settings[id];
    $(id).onchange = () => api.storage.local.set({ [id]: $(id).value });
  }
});

let done = "";
async function paint() {
  const { last } = await api.storage.local.get("last");
  $("status").textContent = last?.text || "";
  done = last?.done || "";
  $("show").hidden = !done;
}
api.storage.onChanged.addListener(paint);
paint();

for (const button of document.querySelectorAll("[data-kind]")) {
  button.onclick = async () => {
    const [tab] = await api.tabs.query({ active: true, currentWindow: true });
    api.runtime.sendMessage({ kind: button.dataset.kind, url: tab?.url });
  };
}
$("show").onclick = () => fetch(`${HELPER}/api/jobs/${done}/show`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });

fetch(`${HELPER}/api/status`).then((reply) => { if (!reply.ok) throw 0; }).catch(() => { $("on").hidden = true; $("off").hidden = false; });
