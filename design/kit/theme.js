/* Theme toggle: auto (system) -> light -> dark. Progressive enhancement: without JS the system preference applies. */
(function () {
  var r = document.documentElement, k = "muelle-theme", s = null;
  try { s = localStorage.getItem(k); } catch (e) {}
  if (s) r.dataset.theme = s;
  function label() { var b = document.querySelector("[data-theme-toggle]"); if (b) b.textContent = "theme: " + (r.dataset.theme || "auto"); }
  document.addEventListener("DOMContentLoaded", label);
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-theme-toggle]"); if (!b) return;
    var next = { auto: "light", light: "dark", dark: "auto" }[r.dataset.theme || "auto"];
    if (next === "auto") { delete r.dataset.theme; try { localStorage.removeItem(k); } catch (e) {} }
    else { r.dataset.theme = next; try { localStorage.setItem(k, next); } catch (e) {} }
    label();
  });
})();
