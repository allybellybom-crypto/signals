(function () {
  "use strict";

  // tabs inside the first-touch block
  document.querySelectorAll(".touch").forEach(function (touch) {
    var tabs = Array.prototype.slice.call(touch.querySelectorAll(".tabs button"));
    var panels = Array.prototype.slice.call(touch.querySelectorAll(".panel"));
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

  // copy the whole letter: subject plus body plus signature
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

  // copy a single contact value (email, phone)
  document.querySelectorAll(".ccopy").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var text = btn.getAttribute("data-copy") || "";
      var done = function () {
        btn.classList.add("done");
        var old = btn.textContent;
        btn.textContent = "скопировано";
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

  // watch list filters
  var wrows = Array.prototype.slice.call(document.querySelectorAll(".wrow"));
  var wbtns = Array.prototype.slice.call(document.querySelectorAll(".watch-filters button"));
  wbtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      wbtns.forEach(function (b) { b.classList.toggle("on", b === btn); });
      var f = btn.getAttribute("data-wfilter");
      wrows.forEach(function (row) {
        row.hidden = !(f === "all" || row.getAttribute("data-wtype") === f);
      });
    });
  });
  // second look filters
  var slc = Array.prototype.slice.call(document.querySelectorAll(".sl-card"));
  var slb = Array.prototype.slice.call(document.querySelectorAll(".sl-filters button"));
  slb.forEach(function (btn) {
    btn.addEventListener("click", function () {
      slb.forEach(function (b) { b.classList.toggle("on", b === btn); });
      var f = btn.getAttribute("data-sfilter");
      var slm = document.querySelector(".sl-more");
      if (f !== "all" && slm) slm.open = true;
      slc.forEach(function (card) {
        card.hidden = !(f === "all" || card.getAttribute("data-sdecision") === f);
      });
    });
  });

  // analytics: tabs now / trend
  var atabs = Array.prototype.slice.call(document.querySelectorAll(".an-tabs button"));
  var apanels = Array.prototype.slice.call(document.querySelectorAll(".an-panel"));
  atabs.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var name = btn.getAttribute("data-atab");
      atabs.forEach(function (b) { b.classList.toggle("on", b === btn); });
      apanels.forEach(function (p) {
        p.hidden = p.getAttribute("data-apanel") !== name;
      });
    });
  });

  // analytics: feed filter by signal group
  var aevs = Array.prototype.slice.call(document.querySelectorAll(".an-ev"));
  var abtns = Array.prototype.slice.call(document.querySelectorAll(".an-filters button"));
  abtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      abtns.forEach(function (b) { b.classList.toggle("on", b === btn); });
      var f = btn.getAttribute("data-afilter");
      aevs.forEach(function (ev) {
        var types = (ev.getAttribute("data-types") || "").split(",");
        ev.hidden = !(f === "all" || types.indexOf(f) !== -1);
      });
    });
  });
})();
