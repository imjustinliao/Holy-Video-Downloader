// Counts visits with Google Analytics. Only on the public website: never on the
// player on your own computer, never on a fork, and never when the address holds a link.
(function () {
  if (location.hostname !== "imjustinliao.github.io" || location.hash.includes("url=")) return;
  var id = "G-W8XPNH704H";
  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  gtag("js", new Date());
  gtag("config", id, { allow_google_signals: false, allow_ad_personalization_signals: false });
  var tag = document.createElement("script");
  tag.async = true;
  tag.src = "https://www.googletagmanager.com/gtag/js?id=" + id;
  document.head.appendChild(tag);
})();
