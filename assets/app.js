(function () {
  "use strict";

  // tabs inside a card
  document.querySelectorAll(".touch").forEach(function (touch) {
    var tabs = touch.querySelectorAll(".tabs button");
    var panels = touch.querySelectorAll(".panel");
    tabs.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var name = btn.getAttribute("data-tab");
        tabs.forEach(function (b) { b.classList.toggle("on", b === btn); });
        panels.forEach(function (p) {
          p.hidden = p.getAttribute("data-panel") !== name;
        });
      });
    });
  });

  // copy letter text
  document.querySelectorAll(".copy").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var letter = btn.closest(".letter");
      var subj = letter.querySelector(".letter-subj");
      var body = letter.querySelector(".letter-body");
      var text = (subj ? subj.innerText.replace(/^Тема:\s*/i, "Тема: ") + "\n\n" : "") +
                 (body ? body.innerText : "");
      var done = function () {
        btn.classList.add("done");
        var old = btn.textContent;
        btn.textContent = "Скопировано";
        setTimeout(function () { btn.classList.remove("done"); btn.textContent = old; }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(function () { fallback(text, done); });
      } else {
        fallback(text, done);
      }
    });
  });

  function fallback(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); done(); } catch (e) {}
    document.body.removeChild(ta);
  }

  // deal type filter + search over cards
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card[data-type]"));
  var filterBtns = document.querySelectorAll(".filters button");
  var input = document.querySelector(".search input");
  var currentType = "all";

  function apply() {
    var q = (input ? input.value : "").trim().toLowerCase();
    cards.forEach(function (card) {
      var typeOk = currentType === "all" || card.getAttribute("data-type") === currentType;
      var textOk = !q || card.innerText.toLowerCase().indexOf(q) !== -1;
      card.hidden = !(typeOk && textOk);
    });
    document.querySelectorAll(".card[data-type]").forEach(function () {});
  }

  filterBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      filterBtns.forEach(function (b) { b.classList.toggle("on", b === btn); });
      currentType = btn.getAttribute("data-filter");
      apply();
    });
  });
  if (input) input.addEventListener("input", apply);

  // watch list filter
  var wrows = Array.prototype.slice.call(document.querySelectorAll(".wrow"));
  var wbtns = document.querySelectorAll(".watch-filters button");
  wbtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      wbtns.forEach(function (b) { b.classList.toggle("on", b === btn); });
      var f = btn.getAttribute("data-wfilter");
      wrows.forEach(function (row) {
        row.hidden = !(f === "all" || row.getAttribute("data-wtype") === f);
      });
    });
  });
})();
