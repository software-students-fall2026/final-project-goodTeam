(function () {
  "use strict";

  var menu = document.getElementById("site-menu");
  if (!menu) {
    return;
  }

  function close(returnFocus) {
    if (!menu.open) {
      return;
    }
    menu.open = false;
    if (returnFocus) {
      menu.querySelector("summary").focus();
    }
  }

  document.addEventListener("click", function (event) {
    if (!menu.contains(event.target)) {
      close(false);
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      close(true);
    }
  });
})();
