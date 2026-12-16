(function () {
  var note = document.getElementById("demo-countdown");
  if (!note) {
    return;
  }
  var deadline = Date.now() + Number(note.dataset.seconds) * 1000;

  function tick() {
    var left = Math.ceil((deadline - Date.now()) / 1000);
    if (left <= 0) {
      window.location.reload();
      return;
    }
    note.textContent = "Switches in " + left + " seconds.";
  }

  window.setInterval(tick, 1000);
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      window.location.reload();
    }
  });
})();
