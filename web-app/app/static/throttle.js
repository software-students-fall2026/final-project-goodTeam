(function () {
  var WAIT_MS = 3000;

  function throttle(callback, wait) {
    var last = null;
    return function (event) {
      var now = Date.now();
      if (last !== null && now - last < wait) {
        event.preventDefault();
        return;
      }
      last = now;
      callback(event);
    };
  }

  var form = document.getElementById("demo-toggle");
  if (!form) {
    return;
  }
  var button = form.querySelector("button");
  var label = button.textContent;

  function showWorking() {
    button.textContent = "Working…";
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
  }

  function reset() {
    button.textContent = label;
    button.disabled = false;
    button.removeAttribute("aria-busy");
  }

  form.addEventListener("submit", throttle(function () {
    window.setTimeout(showWorking, 0);
  }, WAIT_MS));
  window.addEventListener("pageshow", reset);
})();
