(function () {
  "use strict";

  var REFRESH_MS = 30000;
  var container = document.getElementById("dashboard-content");
  var note = document.getElementById("refresh-note");
  if (!container || !note) {
    return;
  }

  var lastUpdate = Date.now();
  var failed = false;
  var busy = false;

  function showNote() {
    var seconds = Math.round((Date.now() - lastUpdate) / 1000);
    note.textContent = failed
      ? "Could not refresh. Showing data from " + seconds + " seconds ago."
      : "Updated " + seconds + " seconds ago";
  }

  function swapContent(text) {
    var fresh = new DOMParser()
      .parseFromString(text, "text/html")
      .getElementById("dashboard-content");
    if (!fresh) {
      throw new Error("no dashboard content");
    }
    var nodes = Array.prototype.map.call(fresh.childNodes, function (node) {
      return document.importNode(node, true);
    });
    container.replaceChildren.apply(container, nodes);
  }

  function refresh() {
    if (busy) {
      return;
    }
    busy = true;
    fetch("/dashboard", { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok || response.redirected) {
          throw new Error("refresh failed");
        }
        return response.text();
      })
      .then(function (text) {
        swapContent(text);
        lastUpdate = Date.now();
        failed = false;
      })
      .catch(function () {
        failed = true;
      })
      .then(function () {
        busy = false;
        showNote();
      });
  }

  setInterval(function () {
    if (!document.hidden) {
      refresh();
    }
  }, REFRESH_MS);
  setInterval(showNote, 1000);
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) {
      refresh();
    }
  });
  showNote();
})();
