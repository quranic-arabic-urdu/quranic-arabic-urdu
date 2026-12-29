// Display toggles (saved in localStorage) and self-test mode for the study pages.
(function () {
  var KEY = "quran-study-toggles";
  var saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
  document.querySelectorAll("input[data-toggle]").forEach(function (box) {
    var cls = box.getAttribute("data-toggle");
    var invert = cls.indexOf("hide-") === 0;      // checkbox "show X" maps to body class "hide-X"
    if (cls in saved) box.checked = saved[cls];
    function apply() {
      var on = box.checked;
      document.body.classList.toggle(cls, invert ? !on : on);
      saved[cls] = on;
      try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) {}
    }
    box.addEventListener("change", apply);
    apply();
  });
  document.addEventListener("click", function (ev) {
    if (!document.body.classList.contains("quiz")) return;
    var w = ev.target.closest(".w");
    if (w) { w.classList.toggle("shown"); return; }
    var t = ev.target.closest(".tr");
    if (t) t.closest(".ayah").classList.toggle("shown");
  });
})();
