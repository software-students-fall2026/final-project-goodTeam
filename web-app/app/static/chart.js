(function () {
  "use strict";

  var container = document.getElementById("response-chart");
  if (!container) {
    return;
  }

  var monitorId = container.getAttribute("data-monitor-id");
  var canvas = document.getElementById("response-canvas");
  var message = document.getElementById("chart-message");
  var buttons = container.querySelectorAll("button[data-hours]");
  var chart = null;
  var latestRequest = 0;
  var shown = null;
  var STORAGE_KEY = "pulsecheck-chart-hours";
  var ALLOWED_HOURS = [1, 24, 168];
  var DEFAULT_HOURS = 24;

  function savedHours() {
    try {
      var value = Number(window.localStorage.getItem(STORAGE_KEY));
      return ALLOWED_HOURS.indexOf(value) === -1 ? DEFAULT_HOURS : value;
    } catch (error) {
      return DEFAULT_HOURS;
    }
  }

  function saveHours(hours) {
    try {
      window.localStorage.setItem(STORAGE_KEY, String(hours));
    } catch (error) {
      return;
    }
  }

  function markPressed(hours) {
    Array.prototype.forEach.call(buttons, function (button) {
      var pressed = Number(button.getAttribute("data-hours")) === hours;
      button.setAttribute("aria-pressed", pressed ? "true" : "false");
    });
  }

  function pad(number) {
    return number < 10 ? "0" + number : String(number);
  }

  function label(isoTime, hours) {
    var moment = new Date(isoTime);
    var time = pad(moment.getUTCHours()) + ":" + pad(moment.getUTCMinutes());
    if (hours > 24) {
      return pad(moment.getUTCMonth() + 1) + "-" + pad(moment.getUTCDate()) + " " + time;
    }
    return time;
  }

  function cssColor(name, fallback) {
    var probe = document.createElement("span");
    probe.style.color = "var(" + name + ", " + fallback + ")";
    container.appendChild(probe);
    var value = getComputedStyle(probe).color;
    container.removeChild(probe);
    return value || fallback;
  }

  function clearChart() {
    if (chart) {
      chart.destroy();
      chart = null;
    }
  }

  function showMessage(text, className) {
    clearChart();
    shown = null;
    canvas.hidden = true;
    message.textContent = text;
    message.className = className;
    message.hidden = false;
  }

  function tickLimit(width, hours) {
    var spacing = hours > 24 ? 120 : 80;
    return Math.max(2, Math.min(8, Math.floor(width / spacing)));
  }

  function draw(checks, hours) {
    var danger = cssColor("--danger", "#c62828");
    var primary = cssColor("--primary", "#2457c5");
    var muted = cssColor("--muted", "#5b6676");
    var border = cssColor("--border", "#d8dee8");

    shown = { checks: checks, hours: hours };
    message.hidden = true;
    canvas.hidden = false;
    clearChart();
    chart = new window.Chart(canvas, {
      type: "line",
      data: {
        labels: checks.map(function (check) {
          return label(check.t, hours) + " UTC";
        }),
        datasets: [
          {
            label: "Response time (ms)",
            data: checks.map(function (check) {
              return check.ok ? check.ms : null;
            }),
            borderColor: primary,
            backgroundColor: primary,
            pointRadius: checks.length > 200 ? 0 : 2,
            borderWidth: 2,
            spanGaps: false
          },
          {
            label: "Failed check",
            data: checks.map(function (check) {
              return check.ok ? null : 0;
            }),
            showLine: false,
            borderColor: danger,
            backgroundColor: danger,
            pointStyle: "crossRot",
            pointRadius: 6,
            pointBorderWidth: 2
          }
        ]
      },
      options: {
        animation: false,
        interaction: { mode: "index", intersect: false },
        onResize: function (resized, size) {
          resized.options.scales.x.ticks.maxTicksLimit = tickLimit(size.width, hours);
        },
        scales: {
          x: {
            ticks: {
              color: muted,
              autoSkip: true,
              autoSkipPadding: 16,
              maxTicksLimit: tickLimit(container.clientWidth, hours),
              maxRotation: 0,
              callback: function (value) {
                return this.getLabelForValue(value).replace(" UTC", "");
              }
            },
            grid: { color: border }
          },
          y: {
            beginAtZero: true,
            title: { display: true, text: "ms", color: muted },
            ticks: { color: muted },
            grid: { color: border }
          }
        },
        plugins: {
          legend: { labels: { color: muted } },
          tooltip: {
            filter: function (item) {
              return item.raw !== null;
            },
            callbacks: {
              label: function (item) {
                if (item.datasetIndex === 1) {
                  return "Failed";
                }
                return item.raw + " ms";
              }
            }
          }
        }
      }
    });
  }

  function load(hours) {
    latestRequest += 1;
    var request = latestRequest;
    if (typeof window.Chart === "undefined") {
      showMessage("Could not load the chart library.", "error");
      return;
    }
    fetch("/api/monitors/" + encodeURIComponent(monitorId) + "/checks?hours=" + hours, {
      credentials: "same-origin",
      headers: { Accept: "application/json" }
    })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("HTTP " + response.status);
        }
        return response.json();
      })
      .then(function (body) {
        if (request !== latestRequest) {
          return;
        }
        var checks = body && Array.isArray(body.checks) ? body.checks : null;
        if (checks === null) {
          throw new Error("Bad response");
        }
        if (checks.length === 0) {
          showMessage("No checks in this window", "muted");
          return;
        }
        draw(checks, hours);
      })
      .catch(function () {
        if (request === latestRequest) {
          showMessage("Could not load chart data.", "error");
        }
      });
  }

  Array.prototype.forEach.call(buttons, function (button) {
    button.addEventListener("click", function () {
      var hours = Number(button.getAttribute("data-hours"));
      markPressed(hours);
      saveHours(hours);
      load(hours);
    });
  });

  new MutationObserver(function () {
    if (shown) {
      draw(shown.checks, shown.hours);
    }
  }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

  var startHours = savedHours();
  markPressed(startHours);
  load(startHours);
})();
