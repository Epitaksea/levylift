(function () {
  // Address suggestions
  var q = document.getElementById("q"), box = document.getElementById("suggest");
  if (q && box) {
    var timer, items = [], active = -1;
    function render() {
      box.innerHTML = "";
      items.forEach(function (it, i) {
        var li = document.createElement("li");
        li.textContent = it.label;
        li.id = "s-" + i;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", i === active ? "true" : "false");
        li.addEventListener("mousedown", function (e) { e.preventDefault(); go(i); });
        box.appendChild(li);
      });
      box.hidden = items.length === 0;
      q.setAttribute("aria-expanded", items.length ? "true" : "false");
      if (active >= 0) q.setAttribute("aria-activedescendant", "s-" + active);
      else q.removeAttribute("aria-activedescendant");
    }
    function go(i) { window.location = "/home/" + encodeURIComponent(items[i].id); }
    q.addEventListener("input", function () {
      clearTimeout(timer);
      var v = q.value.trim();
      if (v.length < 3) { items = []; render(); return; }
      timer = setTimeout(function () {
        fetch("/api/suggest?q=" + encodeURIComponent(v))
          .then(function (r) { return r.json(); })
          .then(function (d) { items = d; active = -1; render(); })
          .catch(function () {});
      }, 150);
    });
    q.addEventListener("keydown", function (e) {
      if (!items.length) return;
      if (e.key === "ArrowDown") { active = Math.min(active + 1, items.length - 1); render(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { active = Math.max(active - 1, -1); render(); e.preventDefault(); }
      else if (e.key === "Enter" && active >= 0) { go(active); e.preventDefault(); }
      else if (e.key === "Escape") { items = []; render(); }
    });
    q.addEventListener("blur", function () { setTimeout(function () { items = []; render(); }, 120); });
  }

  // Homepage: fan out the sample packet's sheets when the section scrolls into view; Replay runs it again.
  var stage = document.getElementById("inside-stage");
  if (stage) {
    var play = function () { stage.classList.add("play"); };
    if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      var io = new IntersectionObserver(function (es) {
        if (es[0].isIntersecting) { play(); io.disconnect(); }
      }, { threshold: 0.35 });
      io.observe(stage);
    } else {
      play();
    }
    var again = document.getElementById("inside-replay");
    if (again) again.addEventListener("click", function () {
      stage.classList.remove("play");
      void stage.offsetWidth;  // restart the transition
      setTimeout(play, 60);
    });
  }

  // Meta Pixel and Google events on clicks, if they're installed
  var GOOGLE = { InitiateCheckout: "begin_checkout", Lead: "generate_lead" };
  document.querySelectorAll("[data-track]").forEach(function (el) {
    el.addEventListener("click", function () {
      var p = el.dataset.value ? { value: +el.dataset.value, currency: "USD" } : {};
      if (el.dataset.name) p.content_name = el.dataset.name;
      if (window.fbq) window.fbq("track", el.dataset.track, p);
      if (window.gtag && GOOGLE[el.dataset.track]) window.gtag("event", GOOGLE[el.dataset.track], p);
    });
  });
})();
