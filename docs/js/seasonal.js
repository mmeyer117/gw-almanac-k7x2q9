/* Scenery for the masthead. The calendar picks a theme (same calendar as the
   sister dashboard); the reader can pick another, or none, and how lively it
   is, at the bottom of any page. Their choice stays on their device.

   Everything is drawn inside the dark scoreboard masthead or hung from its
   bottom edge, so the reading page underneath is never touched:
     - something drifting in the masthead (snow, petals, fireflies, ...)
     - on holidays, a trim under it (bulbs or bunting) and a one-line greeting
     - on a day a St. Louis team plays, pennants in that team's colors
     - the morning after a win, one short burst of fireworks

   It pauses while the page is hidden and holds still for anyone who asked
   their device for less motion. Add ?theme=<name> to the address to preview. */
(function () {
  "use strict";

  var TAU = Math.PI * 2;
  var STORE = "ga-theme";
  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var masthead = document.getElementById("masthead");
  var tabbar = document.querySelector(".tabbar");
  if (!masthead || !tabbar) return;

  /* ---------------- themes ---------------- */

  var BULBS = ["#d5202b", "#ffb81c", "#1f8a4c", "#2f6fd0", "#f07a1f"];
  var PARTY = ["#ffd166", "#6f9bff", "#ffffff", "#5fd3c4"];
  var USA = ["#e0273c", "#ffffff", "#3b78e0"];

  // falls: what drifts in the masthead. amount: how much of it, before the
  // reader's Motion setting. strand: what hangs under the masthead.
  var SEASONAL = {
    winter:       { name: "Winter", falls: "snow", amount: 0.55, glow: "rgba(120,160,220,.16)" },
    christmas:    { name: "Christmas", falls: "snow", strand: { kind: "bulbs", colors: BULBS } },
    newyear:      { name: "New Year", falls: "fireworks", colors: PARTY, glow: "rgba(255,209,102,.14)",
                    strand: { kind: "bulbs", colors: ["#ffd166", "#ffffff", "#ffd166", "#9fb8ff"] } },
    valentines:   { name: "Valentine’s", falls: "hearts", glow: "rgba(255,92,127,.20)" },
    stpatricks:   { name: "St. Patrick’s", falls: "clover", glow: "rgba(76,203,116,.18)" },
    spring:       { name: "Spring", falls: "petals", amount: 0.6, glow: "rgba(255,179,201,.12)" },
    summer:       { name: "Summer", falls: "fireflies", glow: "rgba(217,242,106,.08)" },
    july4:        { name: "Fourth of July", falls: "fireworks", colors: USA, glow: "rgba(47,111,208,.20)",
                    strand: { kind: "bunting", colors: ["#c8102e", "#ffffff", "#2f5fb3"] } },
    autumn:       { name: "Autumn", falls: "leaves", amount: 0.6, glow: "rgba(232,138,36,.14)" },
    halloween:    { name: "Halloween", falls: "bats", glow: "rgba(143,90,220,.24)",
                    strand: { kind: "bulbs", colors: ["#f07a1f", "#8f5adc", "#f07a1f", "#58c26a"] } },
    thanksgiving: { name: "Thanksgiving", falls: "leaves", glow: "rgba(232,138,36,.18)" },
  };
  var ANYTIME = {
    space:    { name: "Deep space", falls: "stars", glow: "rgba(90,80,200,.24)" },
    city:     { name: "Rainy city", falls: "rain", glow: "rgba(110,140,190,.18)" },
    fireside: { name: "Fireside", falls: "embers", glow: "rgba(240,122,31,.28)" },
    reef:     { name: "Under the sea", falls: "bubbles", glow: "rgba(40,170,170,.24)" },
  };
  var MOTION = { off: 0, calm: 0.45, normal: 1, lively: 1.9 };
  var MOTION_NAMES = { off: "Off", calm: "Calm", normal: "Normal", lively: "Lively" };
  var MONTH_SEASON = ["winter", "winter", "spring", "spring", "spring", "summer", "summer", "summer",
                      "autumn", "autumn", "autumn", "winter"];

  // Team pennants for game days, and fireworks colors after a win.
  var TEAM_COLORS = {
    "Cardinals": ["#c41e3a", "#ffffff", "#0c2340"],
    "Blues": ["#1d4fb8", "#fcb514", "#ffffff"],
    "City SC": ["#dd004a", "#0a1e3f", "#fed141"],
  };

  // own entries only: spec("constructor") must not find Object's own
  function spec(name) {
    var own = Object.prototype.hasOwnProperty;
    if (own.call(SEASONAL, name)) return SEASONAL[name];
    if (own.call(ANYTIME, name)) return ANYTIME[name];
    return null;
  }

  function thanksgiving(year) {
    var first = new Date(year, 10, 1).getDay();           // 0 = Sunday
    return new Date(year, 10, 1 + ((4 - first + 7) % 7) + 21);  // fourth Thursday
  }

  /** The theme the calendar asks for. */
  function forDay(d) {
    var k = (d.getMonth() + 1) * 100 + d.getDate();
    if (k >= 1231 || k === 101) return "newyear";
    if (k >= 1201 && k <= 1226) return "christmas";
    if (k >= 211 && k <= 214) return "valentines";
    if (k >= 314 && k <= 317) return "stpatricks";
    if (k >= 701 && k <= 704) return "july4";
    if (k >= 1018 && k <= 1031) return "halloween";
    var day = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    var off = Math.round((day - thanksgiving(d.getFullYear())) / 864e5);
    if (off >= -7 && off <= 1) return "thanksgiving";
    return MONTH_SEASON[d.getMonth()];
  }

  /** The one line under the masthead. Most days there is nothing to say. */
  function greeting(d) {
    var day = d.getDate(), k = (d.getMonth() + 1) * 100 + day;
    if (k >= 1201 && k <= 1223) return "🎄 " + (25 - day) + " days to Christmas";
    if (k === 1224) return "🎄 Christmas Eve";
    if (k === 1225) return "🎄 Merry Christmas";
    if (k >= 1226 && k <= 1230) return "🥂 " + (32 - day) + " days to the new year";
    if (k === 1231) return "🥂 New Year’s Eve";
    if (k === 101) return "🎆 Happy New Year";
    if (k === 214) return "❤️ Happy Valentine’s Day";
    if (k === 317) return "☘️ Happy St. Patrick’s Day";
    if (k === 704) return "🎆 Happy Fourth of July";
    if (k === 1031) return "🎃 Happy Halloween";
    var t = thanksgiving(d.getFullYear());
    if (d.getMonth() === 10 && day === t.getDate()) return "🦃 Happy Thanksgiving";
    return "";
  }

  /* ---------------- the reader's choice ---------------- */

  function readChoice() {
    var c = { theme: "auto", motion: "normal" };
    try {
      var saved = JSON.parse(localStorage.getItem(STORE) || "{}");
      if (saved.theme === "auto" || saved.theme === "none" || spec(saved.theme)) c.theme = saved.theme;
      if (Object.prototype.hasOwnProperty.call(MOTION, saved.motion)) c.motion = saved.motion;
      // the first version had only an on/off switch
      if (localStorage.getItem("ga-season-off") === "1") {
        c.theme = "none";
        localStorage.removeItem("ga-season-off");
        localStorage.setItem(STORE, JSON.stringify(c));
      }
    } catch (e) {}
    return c;
  }
  function saveChoice(c) {
    try { localStorage.setItem(STORE, JSON.stringify(c)); } catch (e) {}
  }

  var today = new Date();
  var choice = readChoice();
  var preview = (location.search.match(/[?&]theme=([a-z0-9]+)/) || [])[1];
  if (/[?&]holiday=1\b/.test(location.search)) preview = "christmas";

  function themeNow() {
    if (preview && spec(preview)) return preview;
    if (choice.theme === "none") return "";
    return choice.theme === "auto" ? forDay(today) : choice.theme;
  }

  /* ---------------- things that drift ---------------- */

  function rnd(a, b) { return a + Math.random() * (b - a); }
  function pick(list) { return list[Math.floor(Math.random() * list.length)]; }

  function heart(c, s) {
    c.beginPath();
    c.moveTo(0, s * 0.9);
    c.bezierCurveTo(-s * 1.3, -s * 0.1, -s * 0.6, -s * 1.1, 0, -s * 0.35);
    c.bezierCurveTo(s * 0.6, -s * 1.1, s * 1.3, -s * 0.1, 0, s * 0.9);
    c.fill();
  }

  // Each kind: how many (relative), how one is born, how it moves, how it is
  // drawn. `still` kinds also make a pleasant frozen picture for reduced motion.
  var KINDS = {
    snow: {
      thick: 1, still: true,
      make: function () { return { r: rnd(0.7, 2.4), vy: rnd(7, 22), sway: rnd(4, 14), a: rnd(0.3, 0.85) }; },
      draw: function (c, p) {
        c.fillStyle = "#fff";
        c.beginPath(); c.arc(0, 0, p.r, 0, TAU); c.fill();
      },
    },
    petals: {
      thick: 0.5, still: true,
      make: function () {
        return { r: rnd(2.2, 3.8), vy: rnd(9, 20), sway: rnd(10, 24), a: rnd(0.6, 0.9),
                 rot: rnd(0, TAU), vr: rnd(-1.5, 1.5), color: pick(["#ffd0de", "#ffb3c9", "#fff0f4", "#f79ab8"]) };
      },
      draw: function (c, p) {
        c.fillStyle = p.color;
        c.beginPath(); c.ellipse(0, 0, p.r, p.r * 0.58, 0, 0, TAU); c.fill();
      },
    },
    leaves: {
      thick: 0.45, still: true,
      make: function () {
        return { r: rnd(3, 5), vy: rnd(14, 30), sway: rnd(12, 30), a: rnd(0.7, 0.95),
                 rot: rnd(0, TAU), vr: rnd(-2.2, 2.2), color: pick(["#c8451f", "#e88a24", "#f2b53a", "#a63a24", "#b9822c"]) };
      },
      draw: function (c, p) {
        var s = p.r;
        c.fillStyle = p.color;
        c.beginPath();
        c.moveTo(0, -s);
        c.quadraticCurveTo(s * 0.95, -s * 0.1, 0, s);
        c.quadraticCurveTo(-s * 0.95, -s * 0.1, 0, -s);
        c.fill();
        c.strokeStyle = "rgba(58,21,8,.55)"; c.lineWidth = 0.6;
        c.beginPath(); c.moveTo(0, -s * 0.7); c.lineTo(0, s * 1.3); c.stroke();
      },
    },
    hearts: {
      thick: 0.4, still: true,
      make: function () {
        return { r: rnd(2.6, 4.4), vy: rnd(8, 18), sway: rnd(6, 14), a: rnd(0.6, 0.95),
                 rot: rnd(-0.35, 0.35), vr: 0, color: pick(["#ff5c7f", "#ff8fab", "#ffd0dc", "#e83e6b"]) };
      },
      draw: function (c, p) { c.fillStyle = p.color; heart(c, p.r); },
    },
    clover: {
      thick: 0.45, still: true,
      make: function () {
        return { r: rnd(3, 4.6), vy: rnd(9, 18), sway: rnd(8, 18), a: rnd(0.7, 0.95),
                 rot: rnd(0, TAU), vr: rnd(-1.2, 1.2), color: pick(["#4ccb74", "#2fa85a", "#8fe08a"]) };
      },
      draw: function (c, p) {
        var s = p.r;
        c.strokeStyle = p.color; c.lineWidth = 0.8;
        c.beginPath(); c.moveTo(0, 0); c.quadraticCurveTo(s * 0.2, s * 0.8, s * 0.6, s * 1.3); c.stroke();
        c.fillStyle = p.color;
        for (var n = 0; n < 3; n++) {
          var a = n * TAU / 3 - Math.PI / 2;
          c.beginPath(); c.arc(Math.cos(a) * s * 0.5, Math.sin(a) * s * 0.5, s * 0.48, 0, TAU); c.fill();
        }
      },
    },
    fireflies: {
      thick: 0.35, wander: true,
      make: function () { return { r: rnd(1.1, 1.8), vy: 0, sway: rnd(8, 20), a: 1, blink: rnd(0.6, 1.6), dir: rnd(0, TAU) }; },
      move: function (p, dt, w, h) {
        p.dir += rnd(-1.6, 1.6) * dt;
        p.x += Math.cos(p.dir) * 9 * dt;
        p.y += Math.sin(p.dir) * 6 * dt;
        if (p.x < -6) p.x = w + 6; if (p.x > w + 6) p.x = -6;
        if (p.y < 4) { p.y = 4; p.dir = -p.dir; }
        if (p.y > h - 4) { p.y = h - 4; p.dir = -p.dir; }
      },
      draw: function (c, p, t) {
        var lit = Math.max(0, Math.sin(t * p.blink + p.phase));
        c.fillStyle = "#e3f77a";
        c.globalAlpha = 0.16 * lit; c.beginPath(); c.arc(0, 0, p.r * 3.4, 0, TAU); c.fill();
        c.globalAlpha = 0.25 + 0.75 * lit; c.beginPath(); c.arc(0, 0, p.r, 0, TAU); c.fill();
      },
    },
    stars: {
      thick: 1.3, still: true, fixed: true,
      make: function () { return { r: rnd(0.5, 1.4), vy: 0, sway: 0, a: 1, blink: rnd(0.5, 1.8) }; },
      draw: function (c, p, t) {
        c.globalAlpha = 0.35 + 0.65 * Math.abs(Math.sin(t * p.blink + p.phase));
        c.fillStyle = "#fff";
        c.beginPath(); c.arc(0, 0, p.r, 0, TAU); c.fill();
      },
    },
    rain: {
      thick: 1.2,
      make: function () { return { r: rnd(7, 13), vy: rnd(190, 270), vx: -42, sway: 0, a: rnd(0.3, 0.6) }; },
      draw: function (c, p) {
        c.strokeStyle = "#b9cbe6"; c.lineWidth = 1;
        c.beginPath(); c.moveTo(0, 0); c.lineTo(p.r * 0.16, -p.r); c.stroke();
      },
    },
    embers: {
      thick: 0.6, rises: true,
      make: function () { return { r: rnd(0.8, 1.8), vy: -rnd(12, 30), sway: rnd(4, 12), a: 1, color: pick(["#ff9d3c", "#ffc24b", "#ff6a2b"]) }; },
      draw: function (c, p, t, w, h) {
        c.globalAlpha = Math.max(0, Math.min(1, p.y / h)) * 0.95;   // fades as it climbs
        c.fillStyle = p.color;
        c.beginPath(); c.arc(0, 0, p.r, 0, TAU); c.fill();
      },
    },
    bubbles: {
      thick: 0.5, rises: true, still: true,
      make: function () { return { r: rnd(1.5, 4), vy: -rnd(8, 20), sway: rnd(4, 10), a: rnd(0.5, 0.85) }; },
      draw: function (c, p) {
        c.strokeStyle = "#c8ebff"; c.lineWidth = 0.8;
        c.beginPath(); c.arc(0, 0, p.r, 0, TAU); c.stroke();
        c.fillStyle = "#fff";
        c.beginPath(); c.arc(-p.r * 0.35, -p.r * 0.35, p.r * 0.22, 0, TAU); c.fill();
      },
    },
    bats: {
      count: function (w) { return 3 + Math.round(w / 220); }, wander: true,
      make: function () { return { r: rnd(5, 7.5), vy: 0, sway: 0, a: rnd(0.7, 0.92), vx: pick([-1, 1]) * rnd(26, 52), flap: rnd(9, 14), bob: rnd(3, 7) }; },
      move: function (p, dt, w, h) {
        p.x += p.vx * dt;
        if (p.x < -14 || p.x > w + 14) { p.vx = -p.vx; p.y = rnd(8, h - 14); }
      },
      draw: function (c, p, t) {
        var s = p.r, f = Math.sin(t * p.flap + p.phase), up = 0.5 + 0.5 * f;
        c.translate(0, Math.sin(t * 2 + p.phase) * p.bob * 0.35);
        c.fillStyle = "#9a86dc";
        c.beginPath(); c.ellipse(0, 0, s * 0.26, s * 0.4, 0, 0, TAU); c.fill();
        for (var side = -1; side <= 1; side += 2) {
          var span = s * (0.75 + 0.55 * up), lift = s * (0.75 * up - 0.2);
          c.beginPath();
          c.moveTo(side * s * 0.18, -s * 0.12);
          c.lineTo(side * span, -lift);
          c.lineTo(side * span * 0.72, s * 0.14 - lift * 0.3);
          c.lineTo(side * span * 0.42, -lift * 0.25);
          c.lineTo(side * s * 0.18, s * 0.22);
          c.fill();
        }
      },
    },
  };

  /* ---------------- the canvas ---------------- */

  var canvas = null, ctx = null, rafId = null;
  var W = 0, H = 0, clock = 0;
  var pieces = [], sparks = [], kind = "", amount = 1;
  var showColors = null, nextBurst = 0, cheerQueue = [];
  var shooting = null, nextShooting = 6;

  function born(k, anywhere) {
    var p = KINDS[k].make();
    p.x = rnd(0, W);
    p.y = anywhere ? rnd(0, H) : (KINDS[k].rises ? H + 6 : -6);
    p.phase = rnd(0, TAU);
    if (p.rot == null) p.rot = 0;
    return p;
  }

  function wanted() {
    var k = KINDS[kind];
    if (!k) return 0;
    var base = k.count ? k.count(W) : Math.max(18, Math.min(70, W * H / 1500)) * k.thick;
    return Math.max(k.count ? 2 : 6, Math.round(base * amount));
  }

  /** Match the canvas to the masthead; false when nothing changed (phones
      fire resize constantly as the address bar shows and hides). */
  function sizeCanvas() {
    var w = masthead.clientWidth, h = masthead.clientHeight;
    if (w === W && h === H) return false;
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(w * dpr);     // note: this wipes the drawing state,
    canvas.height = Math.round(h * dpr);    // so every draw sets its own colors
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    for (var i = 0; i < pieces.length; i++) {
      if (W) pieces[i].x = pieces[i].x / W * w;
      if (pieces[i].y > h) pieces[i].y = rnd(0, h);
    }
    W = w; H = h;
    var n = wanted();
    while (pieces.length < n) pieces.push(born(kind, true));
    pieces.length = n;
    return true;
  }

  function burst(colors, x, y) {
    var color = pick(colors), n = Math.round(rnd(18, 30));
    for (var i = 0; i < n; i++) {
      var a = i / n * TAU + rnd(-0.08, 0.08), sp = rnd(26, 62);
      sparks.push({ x: x, y: y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: 0, max: rnd(0.9, 1.5), color: color });
    }
  }

  function paint(dt) {
    clock += dt;
    ctx.clearRect(0, 0, W, H);
    var k = KINDS[kind];

    if (k) {
      for (var i = 0; i < pieces.length; i++) {
        var p = pieces[i];
        if (k.move) {
          k.move(p, dt, W, H);
        } else if (!k.fixed) {
          p.y += p.vy * dt;
          p.x += (p.vx || 0) * dt;
          p.phase += dt * 0.8;
          p.rot += (p.vr || 0) * dt;
          if (p.y - 14 > H || p.y + 14 < 0 || p.x < -20) { pieces[i] = p = born(kind, false); if (p.vx) p.x = rnd(0, W * 1.2); }
        }
        ctx.save();
        ctx.globalAlpha = p.a;
        ctx.translate(p.x + (k.fixed || k.move ? 0 : Math.sin(p.phase) * p.sway), p.y);
        if (p.rot) ctx.rotate(p.rot);
        k.draw(ctx, p, clock, W, H);
        ctx.restore();
      }
    }

    // a shooting star now and then, in deep space
    if (kind === "stars" && dt) {
      if (!shooting && clock > nextShooting) {
        shooting = { x: rnd(W * 0.1, W * 0.7), y: rnd(4, H * 0.4), age: 0 };
        nextShooting = clock + rnd(6, 14) / Math.max(0.4, amount);
      }
      if (shooting) {
        shooting.age += dt;
        var sx = shooting.x + shooting.age * 300, sy = shooting.y + shooting.age * 110;
        var fade = 1 - shooting.age / 0.6;
        if (fade <= 0) shooting = null;
        else {
          var tail = ctx.createLinearGradient(sx, sy, sx - 46, sy - 17);
          tail.addColorStop(0, "rgba(255,255,255," + (0.9 * fade) + ")");
          tail.addColorStop(1, "rgba(255,255,255,0)");
          ctx.strokeStyle = tail; ctx.lineWidth = 1.4;
          ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(sx - 46, sy - 17); ctx.stroke();
        }
      }
    }

    // fireworks: a running show for the theme, plus any one-off cheers
    if (dt) {
      if (showColors && clock > nextBurst) {
        burst(showColors, rnd(W * 0.08, W * 0.92), rnd(H * 0.18, H * 0.62));
        nextBurst = clock + rnd(1.1, 2.9) / Math.max(0.4, amount);
      }
      while (cheerQueue.length && clock >= cheerQueue[0].at) {
        var q = cheerQueue.shift();
        burst(q.colors, rnd(W * 0.15, W * 0.85), rnd(H * 0.2, H * 0.6));
      }
    }
    if (sparks.length) {
      ctx.globalCompositeOperation = "lighter";
      for (var s = sparks.length - 1; s >= 0; s--) {
        var f = sparks[s];
        f.life += dt;
        if (f.life >= f.max) { sparks.splice(s, 1); continue; }
        f.vy += 36 * dt; f.vx *= 0.985; f.vy *= 0.985;
        f.x += f.vx * dt; f.y += f.vy * dt;
        ctx.globalAlpha = 1 - f.life / f.max;
        ctx.fillStyle = f.color;
        ctx.beginPath(); ctx.arc(f.x, f.y, 1.3, 0, TAU); ctx.fill();
      }
      ctx.globalCompositeOperation = "source-over";
    }
    ctx.globalAlpha = 1;
  }

  function startLoop() {
    if (rafId != null || reducedMotion || !amount) return;
    var last = null;
    function frame(t) {
      var dt = last == null ? 0 : Math.min(0.05, (t - last) / 1000);
      last = t;
      paint(dt);
      rafId = requestAnimationFrame(frame);
    }
    rafId = requestAnimationFrame(frame);
  }
  function stopLoop() {
    if (rafId != null) cancelAnimationFrame(rafId);
    rafId = null;
  }

  /* ---------------- what hangs under the masthead ---------------- */

  var SVG_NS = "http://www.w3.org/2000/svg";
  function el(name, attrs) {
    var n = document.createElementNS(SVG_NS, name);
    for (var a in attrs) n.setAttribute(a, attrs[a]);
    return n;
  }
  // steady pseudo-random per item, so a resize doesn't reshuffle the strand
  function wobble(i, salt) {
    var x = Math.sin(i * 127.1 + salt * 311.7) * 43758.5453;
    return x - Math.floor(x);
  }

  function drawStrand(svg, strand) {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var w = masthead.clientWidth;
    var swags = Math.max(4, Math.round(w / 66));
    var span = w / swags, top = 1, sag = 9;
    svg.setAttribute("viewBox", "0 0 " + w + " 40");
    svg.setAttribute("width", w);

    var d = "M 0 " + top;
    for (var s = 0; s < swags; s++) {
      d += " Q " + (s * span + span / 2) + " " + (top + sag * 2) + " " + ((s + 1) * span) + " " + top;
    }
    svg.appendChild(el("path", { d: d, class: "wire" }));

    function timing(i) {
      return ";animation-duration:" + (4 + wobble(i, 2) * 4).toFixed(2) + "s" +
             ";animation-delay:-" + (wobble(i, 3) * 8).toFixed(2) + "s";
    }

    if (strand.kind === "bunting") {
      var count = Math.max(8, Math.round(w / 23)), step = w / count;
      for (var b = 0; b < count; b++) {
        var x = (b + 0.5) * step;
        var u = (x % span) / span;
        var y = top + 4 * sag * u * (1 - u);                       // the wire's height here
        var slope = Math.atan2(4 * sag * (1 - 2 * u), span) * 180 / Math.PI;
        var g = el("g", {
          class: "pennant",
          transform: "translate(" + x.toFixed(1) + " " + y.toFixed(1) + ") rotate(" + slope.toFixed(1) + ")",
        });
        g.appendChild(el("path", {
          d: "M -7.5 0 L 7.5 0 L 0 16 Z",
          style: "fill:" + strand.colors[b % strand.colors.length] + timing(b),
        }));
        svg.appendChild(g);
      }
      return;
    }

    // bulbs: one at each low point and one at each peg between swags
    for (var i = 0; i < swags * 2 - 1; i++) {
      var low = i % 2 === 0;
      var bx = low ? (Math.floor(i / 2) * span + span / 2) : ((i + 1) / 2 * span);
      var by = low ? top + sag : top;
      var bulb = el("g", {
        class: "bulb",
        transform: "translate(" + bx.toFixed(1) + " " + by + ") rotate(" + ((wobble(i, 1) - 0.5) * 22).toFixed(1) + ")",
        style: "color:" + strand.colors[i % strand.colors.length] + timing(i),
      });
      bulb.appendChild(el("rect", { x: -2.6, y: 0, width: 5.2, height: 5, rx: 1.2, class: "socket" }));
      bulb.appendChild(el("path", { d: "M -3.4 5 C -5.6 9, -4.6 16.5, 0 18 C 4.6 16.5, 5.6 9, 3.4 5 Z", class: "glass" }));
      bulb.appendChild(el("ellipse", { cx: -1.5, cy: 9.5, rx: 1, ry: 2.6, class: "shine" }));
      svg.appendChild(bulb);
    }
  }

  /* ---------------- build / teardown ---------------- */

  var parts = [], strandSvg = null, strandSpec = null, strandW = 0, stripEl = null;
  var observer = null, resizeTimer = null, gameStrand = null;

  function onResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      if (strandSvg && masthead.clientWidth !== strandW) {
        strandW = masthead.clientWidth;
        drawStrand(strandSvg, strandSpec);
      }
      if (canvas && sizeCanvas() && rafId == null) paint(0);
    }, 120);
  }
  function onVisibility() {
    if (!canvas) return;
    if (document.hidden) stopLoop(); else startLoop();
  }

  function setStrand(strand) {
    if (strandSvg) { strandSvg.parentNode.removeChild(strandSvg); strandSvg = null; }
    strandSpec = strand || null;
    if (strandSpec) {
      strandSvg = el("svg", { class: "season-lights", height: 40, "aria-hidden": "true" });
      masthead.appendChild(strandSvg);
      strandW = masthead.clientWidth;
      drawStrand(strandSvg, strandSpec);
    }
    layoutStrip();
  }

  // The strip holds the greeting, and leaves room for whatever hangs above it.
  function layoutStrip() {
    var text = greeting(today);
    if (!text && !strandSpec) {
      if (stripEl) { stripEl.parentNode.removeChild(stripEl); stripEl = null; }
      return;
    }
    if (!stripEl) {
      stripEl = document.createElement("p");
      stripEl.className = "season-strip";
      masthead.parentNode.insertBefore(stripEl, masthead.nextSibling);
    }
    stripEl.textContent = text;
    stripEl.classList.toggle("under-strand", !!strandSpec);
    stripEl.classList.toggle("empty", !text);
  }

  function build() {
    var name = themeNow();
    var theme = spec(name);
    if (!theme) return;

    document.documentElement.classList.add("seasonal");
    document.documentElement.dataset.theme = name;
    amount = MOTION[choice.motion] * (theme.amount || 1);
    kind = KINDS[theme.falls] ? theme.falls : "";
    showColors = theme.falls === "fireworks" && amount ? theme.colors : null;
    nextBurst = 0.4;

    if (theme.glow) {
      var glow = document.createElement("div");
      glow.className = "season-glow";
      glow.style.setProperty("--glow", theme.glow);
      masthead.insertBefore(glow, masthead.firstChild);
      parts.push(glow);
    }

    canvas = document.createElement("canvas");
    canvas.className = "season-snow";
    canvas.setAttribute("aria-hidden", "true");
    masthead.insertBefore(canvas, masthead.firstChild);
    ctx = canvas.getContext("2d");
    parts.push(canvas);
    W = H = 0; pieces = []; sparks = []; cheerQueue = []; shooting = null; clock = 0; nextShooting = 5;
    sizeCanvas();

    setStrand(theme.strand || gameStrand);

    if (amount && reducedMotion) { if (KINDS[kind] && KINDS[kind].still) paint(0); }
    else if (amount) startLoop();
    document.documentElement.classList.toggle("season-still", !amount || reducedMotion);

    window.addEventListener("resize", onResize);
    if (window.ResizeObserver) { observer = new ResizeObserver(onResize); observer.observe(masthead); }
    document.addEventListener("visibilitychange", onVisibility);
  }

  function teardown() {
    stopLoop();
    clearTimeout(resizeTimer);
    if (observer) { observer.disconnect(); observer = null; }
    window.removeEventListener("resize", onResize);
    document.removeEventListener("visibilitychange", onVisibility);
    parts.forEach(function (p) { if (p.parentNode) p.parentNode.removeChild(p); });
    parts = [];
    if (strandSvg) { strandSvg.parentNode.removeChild(strandSvg); strandSvg = null; }
    if (stripEl) { stripEl.parentNode.removeChild(stripEl); stripEl = null; }
    strandSpec = null; canvas = ctx = null;
    document.documentElement.classList.remove("seasonal", "season-still");
    delete document.documentElement.dataset.theme;
  }

  /* ---------------- game day and wins, from today's report ---------------- */

  function localISO(d) {
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }

  function readTodaysGames() {
    if (!window.almanacReport) return;   // app.js, loaded before this file
    // the same request the day view makes, not a second one
    window.almanacReport(localISO(today))
      .then(function (rep) {
        var teams = rep && rep.sections && rep.sections.stl_sports && rep.sections.stl_sports.teams || [];
        var playing = [], won = [];
        teams.forEach(function (t) {
          if (!TEAM_COLORS[t.team]) return;
          if (t.next && /^Today\b/.test(t.next.label || "")) playing.push(t.team);
          var games = (t.yesterday_also || []).concat(t.yesterday || []);
          if (games.some(function (g) { return g.won === true; })) won.push(t.team);
        });

        if (playing.length) {
          var colors = [];
          playing.forEach(function (team) { colors = colors.concat(TEAM_COLORS[team]); });
          gameStrand = { kind: "bunting", colors: colors };
          var theme = spec(themeNow());
          if (theme && !theme.strand) setStrand(gameStrand);    // holiday trim wins over pennants
        }

        // one short cheer, the first visit of the morning after a win
        if (won.length && canvas && amount && !reducedMotion) {
          var key = "ga-cheer", stamp = localISO(today);
          var seen = "";
          try { seen = localStorage.getItem(key) || ""; } catch (e) {}
          if (seen !== stamp) {
            try { localStorage.setItem(key, stamp); } catch (e) {}
            var cheerColors = [];
            won.forEach(function (team) { cheerColors = cheerColors.concat(TEAM_COLORS[team]); });
            [0.5, 0.9, 1.4, 2.0, 2.5].forEach(function (delay) {
              cheerQueue.push({ at: clock + delay, colors: cheerColors });
            });
          }
        }
      })
      .catch(function () {});
  }

  /* ---------------- the pickers, at the bottom of every page ---------------- */

  function option(value, text) {
    var o = document.createElement("option");
    o.value = value; o.textContent = text;
    return o;
  }
  function group(label, table) {
    var g = document.createElement("optgroup");
    g.label = label;
    Object.keys(table).forEach(function (name) { g.appendChild(option(name, table[name].name)); });
    return g;
  }
  function picker(id, labelText) {
    var label = document.createElement("label");
    label.className = "season-pick";
    var span = document.createElement("span");
    span.textContent = labelText;
    var select = document.createElement("select");
    select.id = id;
    label.appendChild(span); label.appendChild(select);
    return { label: label, select: select };
  }

  var foot = document.createElement("footer");
  foot.className = "season-foot";
  var themePick = picker("season-theme", "Theme");
  themePick.select.appendChild(option("auto", "Follow the calendar (" + SEASONAL[forDay(today)].name + ")"));
  themePick.select.appendChild(group("Seasons and holidays", SEASONAL));
  themePick.select.appendChild(group("Any time", ANYTIME));
  themePick.select.appendChild(option("none", "Plain, no theme"));
  var motionPick = picker("season-motion", "Motion");
  Object.keys(MOTION_NAMES).forEach(function (m) { motionPick.select.appendChild(option(m, MOTION_NAMES[m])); });
  foot.appendChild(themePick.label);
  foot.appendChild(motionPick.label);
  tabbar.parentNode.insertBefore(foot, tabbar);

  themePick.select.value = choice.theme;
  motionPick.select.value = choice.motion;

  function changed() {
    preview = "";                        // a deliberate choice ends any ?theme= preview
    choice = { theme: themePick.select.value, motion: motionPick.select.value };
    saveChoice(choice);
    teardown();
    build();
  }
  themePick.select.addEventListener("change", changed);
  motionPick.select.addEventListener("change", changed);

  build();
  readTodaysGames();
})();
