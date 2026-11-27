(function () {
  "use strict";

  // Clamped text opens on click or Enter, so cards stay short at a glance.
  document.querySelectorAll("[data-expand]").forEach(function (element) {
    function toggle() { element.classList.toggle("open"); }
    element.addEventListener("click", function (event) {
      if (!event.target.closest("a")) toggle();
    });
    element.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); toggle(); }
    });
  });

  // Live refresh. The generator writes `<this page>.stamp.js` beside the page,
  // holding the hash of the page it wrote. Every few seconds the page loads that
  // stamp with a script tag (which, unlike fetch, can read a local file) and
  // reloads only when the hash differs from its own, keeping the scroll
  // position. With no stamp beside it, the page says it is not live and keeps
  // checking slowly, without reloading.
  var POLL_MS = 3000;
  var RETRY_MS = 20000;
  var meta = document.querySelector('meta[name="page-hash"]');
  var currentHash = meta ? meta.content : "";
  var pageName = decodeURIComponent(location.pathname.split("/").pop() || "index.html");
  var stampUrl = encodeURIComponent(pageName) + ".stamp.js";
  var scrollKey = "dev3-spec-dashboard-scroll:" + location.pathname;
  var liveState = document.getElementById("live-state");

  try {
    var saved = sessionStorage.getItem(scrollKey);
    if (saved !== null) {
      sessionStorage.removeItem(scrollKey);
      window.scrollTo(0, Number(saved) || 0);
    }
  } catch (error) { /* storage unavailable: start at the top */ }

  function setLive(isLive) {
    if (!liveState) return;
    liveState.classList.toggle("off", !isLive);
    liveState.textContent = isLive ? "Refreshes when the spec changes" : "Not live: no stamp file beside this page";
  }

  function reload() {
    try { sessionStorage.setItem(scrollKey, String(window.scrollY)); } catch (error) { /* ignore */ }
    location.reload();
  }

  window.specDashboardStamp = function (hash) {
    if (hash && hash !== currentHash) reload();
  };

  function check() {
    if (document.hidden) { setTimeout(check, POLL_MS); return; }
    var script = document.createElement("script");
    script.src = stampUrl + "?t=" + Date.now();
    script.onload = function () { script.remove(); setLive(true); setTimeout(check, POLL_MS); };
    script.onerror = function () { script.remove(); setLive(false); setTimeout(check, RETRY_MS); };
    document.head.appendChild(script);
  }

  check();
})();
