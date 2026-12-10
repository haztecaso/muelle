/* Prototype helper, not part of the design: reads ?bare and ?theme into <html> data attributes. */
(function () {
  var root = document.documentElement, q = new URLSearchParams(location.search);
  ["bare", "theme"].forEach(function (k) { if (q.has(k)) root.dataset[k] = q.get(k) || "1"; });
})();
