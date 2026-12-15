(function () {
  "use strict";

  function messageFor(field) {
    var value = field.value;
    var message = field.dataset.message;
    if (field.hasAttribute("data-required") && value === "") {
      return message;
    }
    if (field.dataset.minLength && value.length < Number(field.dataset.minLength)) {
      return message;
    }
    if (field.dataset.match && field.form) {
      var other = field.form.elements[field.dataset.match];
      if (other && other.value !== value) {
        return message;
      }
    }
    if (field.dataset.pattern) {
      var whole = new RegExp("^(?:" + field.dataset.pattern + ")$");
      if (!whole.test(value)) {
        return message;
      }
    }
    return "";
  }

  function showError(field, message) {
    var element = document.getElementById(field.id + "-error");
    element.textContent = message;
    element.hidden = false;
  }

  function clearErrors(name) {
    var selector = '[data-clear-on~="' + name + '"]';
    document.querySelectorAll(selector).forEach(function (element) {
      element.hidden = true;
    });
  }

  function checkForm(event) {
    var form = event.currentTarget;
    var first = null;
    form.querySelectorAll("[data-message]").forEach(function (field) {
      var message = messageFor(field);
      if (message) {
        showError(field, message);
        first = first || field;
      }
    });
    if (first) {
      event.preventDefault();
      first.focus();
    }
  }

  document.querySelectorAll("form[data-validate]").forEach(function (form) {
    form.addEventListener("submit", checkForm);
    form.addEventListener("input", function (event) {
      clearErrors(event.target.name);
    });
  });
})();
