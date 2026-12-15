(function () {
  "use strict";

  var root = document.documentElement;
  var query = window.matchMedia("(prefers-color-scheme: dark)");

  try {
    var stored = window.localStorage.getItem("theme");
    if (stored === "light" || stored === "dark") {
      root.dataset.theme = stored;
    }
  } catch (error) {
    root.removeAttribute("data-theme");
  }

  function current() {
    return root.dataset.theme || (query.matches ? "dark" : "light");
  }

  function setUp() {
    var button = document.getElementById("theme-toggle");
    if (!button) {
      return;
    }
    function refresh() {
      var dark = current() === "dark";
      button.textContent = dark ? "Light mode" : "Dark mode";
      button.setAttribute("aria-pressed", String(dark));
    }
    button.hidden = false;
    button.addEventListener("click", function () {
      var next = current() === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      try {
        window.localStorage.setItem("theme", next);
      } catch (error) {
        root.dataset.theme = next;
      }
      refresh();
    });
    query.addEventListener("change", refresh);
    refresh();
  }

  document.addEventListener("DOMContentLoaded", setUp);
})();
