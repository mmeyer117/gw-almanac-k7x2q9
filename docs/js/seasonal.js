/* Seasonal dressing. December 1 through January 1 (by the reader's own
   clock): snow falls inside the dark scoreboard masthead, a strand of big
   retro bulbs hangs from its bottom edge, and one line counts the days.
   Readers can switch it off (remembered on their device). Outside the
   window this file does nothing. Add ?holiday=1 to the address to preview. */
(function () {
  "use strict";

  var OFF_KEY = "ga-season-off";
  var forced = /[?&]holiday=1\b/.test(location.search);
  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function inSeason(d) {
    return forced || d.getMonth() === 11 || (d.getMonth() === 0 && d.getDate() === 1);
  }

  function message(d) {
    var m = d.getMonth(), day = d.getDate();
    if (m === 0 && day === 1) return "Happy New Year";
    if (m !== 11) return "Happy holidays";
    if (day < 24) return (25 - day) + " days to Christmas";
    if (day === 24) return "Christmas Eve";
    if (day === 25) return "Merry Christmas";
    if (day < 31) return (32 - day) + " days to the new year";
    return "New Year’s Eve";
  }

  function isOff() {
    try { return localStorage.getItem(OFF_KEY) === "1"; } catch (e) { return false; }
  }
  function setOff(off) {
    try {
      if (off) localStorage.setItem(OFF_KEY, "1");
      else localStorage.removeItem(OFF_KEY);
    } catch (e) {}
  }

  var today = new Date();
  if (!inSeason(today)) return;

  var masthead = document.getElementById("masthead");
  var tabbar = document.querySelector(".tabbar");
  if (!masthead || !tabbar) return;

  var parts = [];      // elements to remove on teardown
  var rafId = null;
  var resizeTimer = null;
  var flakes = [];
  var canvas = null, ctx = null;

  /* ---------- lights ---------- */

  var BULBS = ["#d5202b", "#ffb81c", "#1f8a4c", "#2f6fd0", "#f07a1f"];
  var SVG_NS = "http://www.w3.org/2000/svg";

  function el(name, attrs) {
    var n = document.createElementNS(SVG_NS, name);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    return n;
  }

  // steady pseudo-random per bulb, so a resize doesn't reshuffle the strand
  function wobble(i, salt) {
    var x = Math.sin(i * 127.1 + salt * 311.7) * 43758.5453;
    return x - Math.floor(x);
  }

  function drawLights(svg) {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var w = masthead.clientWidth;
    var swags = Math.max(4, Math.round(w / 66));
    var span = w / swags;
    var top = 1, sag = 9;
    svg.setAttribute("viewBox", "0 0 " + w + " 40");
    svg.setAttribute("width", w);

    var d = "M 0 " + top;
    for (var s = 0; s < swags; s++) {
      d += " Q " + (s * span + span / 2) + " " + (top + sag * 2) + " " + ((s + 1) * span) + " " + top;
    }
    svg.appendChild(el("path", { d: d, class: "wire" }));

    // one bulb at each low point and one at each peg between swags
    var n = 0;
    for (var i = 0; i < swags * 2 - 1; i++) {
      var low = i % 2 === 0;
      var x = low ? (Math.floor(i / 2) * span + span / 2) : ((i + 1) / 2 * span);
      var y = low ? top + sag : top;
      var tilt = (wobble(i, 1) - 0.5) * 22;
      var color = BULBS[n++ % BULBS.length];
      var g = el("g", {
        class: "bulb",
        transform: "translate(" + x.toFixed(1) + " " + y + ") rotate(" + tilt.toFixed(1) + ")",
        style: "color:" + color +
          ";animation-duration:" + (4 + wobble(i, 2) * 4).toFixed(2) + "s" +
          ";animation-delay:-" + (wobble(i, 3) * 8).toFixed(2) + "s",
      });
      g.appendChild(el("rect", { x: -2.6, y: 0, width: 5.2, height: 5, rx: 1.2, class: "socket" }));
      g.appendChild(el("path", {
        d: "M -3.4 5 C -5.6 9, -4.6 16.5, 0 18 C 4.6 16.5, 5.6 9, 3.4 5 Z",
        class: "glass",
      }));
      g.appendChild(el("ellipse", { cx: -1.5, cy: 9.5, rx: 1, ry: 2.6, class: "shine" }));
      svg.appendChild(g);
    }
  }

  /* ---------- snow ---------- */

  var snowW = 0, snowH = 0;

  function newFlake(w, h) {
    return {
      x: Math.random() * w,
      y: Math.random() * h,
      r: 0.7 + Math.random() * 1.7,
      vy: 7 + Math.random() * 15,
      sway: 4 + Math.random() * 10,
      phase: Math.random() * Math.PI * 2,
      a: 0.3 + Math.random() * 0.55,
    };
  }

  /** Match the canvas to the masthead. Returns false when nothing changed
      (phones fire resize constantly as the address bar shows and hides). */
  function sizeCanvas() {
    var w = masthead.clientWidth, h = masthead.clientHeight;
    if (w === snowW && h === snowH) return false;
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    // Resizing a canvas wipes its drawing state, so paint() sets the
    // color itself on every frame rather than relying on it surviving.
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    // keep the flakes already falling; just fit them to the new area
    for (var i = 0; i < flakes.length; i++) {
      if (snowW) flakes[i].x = flakes[i].x / snowW * w;
      if (flakes[i].y > h) flakes[i].y = Math.random() * h;
    }
    var want = Math.max(18, Math.min(70, Math.round(w * h / 1500)));
    while (flakes.length < want) flakes.push(newFlake(w, h));
    flakes.length = want;
    snowW = w; snowH = h;
    return true;
  }

  function paint(dt) {
    var w = snowW, h = snowH;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#fff";
    for (var i = 0; i < flakes.length; i++) {
      var f = flakes[i];
      f.y += f.vy * dt;
      f.phase += dt * 0.8;
      if (f.y - f.r > h) { f.y = -f.r; f.x = Math.random() * w; }
      ctx.globalAlpha = f.a;
      ctx.beginPath();
      ctx.arc(f.x + Math.sin(f.phase) * f.sway, f.y, f.r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  function startSnow() {
    if (reducedMotion) { paint(0); return; }  // a still snowy night
    var last = null;
    function frame(t) {
      var dt = last == null ? 0 : Math.min(0.05, (t - last) / 1000);
      last = t;
      paint(dt);
      rafId = requestAnimationFrame(frame);
    }
    rafId = requestAnimationFrame(frame);
  }
  function stopSnow() {
    if (rafId != null) cancelAnimationFrame(rafId);
    rafId = null;
  }

  /* ---------- build / teardown ---------- */

  var lightsSvg = null;
  var lightsW = 0;
  var observer = null;

  // Fires for window resizes AND when the masthead itself changes height
  // (the day arrows are hidden on the Archive and Stats pages).
  function onResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      if (!lightsSvg) return;
      if (masthead.clientWidth !== lightsW) {
        lightsW = masthead.clientWidth;
        drawLights(lightsSvg);
      }
      if (sizeCanvas() && reducedMotion) paint(0);
    }, 120);
  }
  function onVisibility() {
    if (!canvas || reducedMotion) return;
    if (document.hidden) stopSnow();
    else if (rafId == null) startSnow();
  }

  function build() {
    document.documentElement.classList.add("holiday");

    canvas = document.createElement("canvas");
    canvas.className = "season-snow";
    canvas.setAttribute("aria-hidden", "true");
    masthead.insertBefore(canvas, masthead.firstChild);
    ctx = canvas.getContext("2d");
    snowW = snowH = 0;
    flakes = [];
    sizeCanvas();

    lightsSvg = el("svg", { class: "season-lights", height: 40, "aria-hidden": "true" });
    masthead.appendChild(lightsSvg);
    lightsW = masthead.clientWidth;
    drawLights(lightsSvg);

    var strip = document.createElement("p");
    strip.className = "season-strip";
    strip.textContent = "🎄 " + message(today);
    masthead.parentNode.insertBefore(strip, masthead.nextSibling);

    parts = [canvas, lightsSvg, strip];
    startSnow();
    window.addEventListener("resize", onResize);
    if (window.ResizeObserver) {
      observer = new ResizeObserver(onResize);
      observer.observe(masthead);
    }
    document.addEventListener("visibilitychange", onVisibility);
  }

  function teardown() {
    stopSnow();
    clearTimeout(resizeTimer);
    if (observer) { observer.disconnect(); observer = null; }
    window.removeEventListener("resize", onResize);
    document.removeEventListener("visibilitychange", onVisibility);
    parts.forEach(function (p) { if (p.parentNode) p.parentNode.removeChild(p); });
    parts = [];
    canvas = ctx = lightsSvg = null;
    document.documentElement.classList.remove("holiday");
  }

  /* ---------- on/off switch (bottom of every page) ---------- */

  var foot = document.createElement("footer");
  foot.className = "season-foot";
  var toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "season-toggle";
  foot.appendChild(toggle);
  tabbar.parentNode.insertBefore(foot, tabbar);

  function label() {
    toggle.textContent = isOff() ? "Turn on holiday decorations" : "Turn off holiday decorations";
  }
  toggle.addEventListener("click", function () {
    var nowOff = !isOff();
    setOff(nowOff);
    if (nowOff) teardown(); else build();
    label();
  });

  label();
  if (!isOff()) build();
})();
