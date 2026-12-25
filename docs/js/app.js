/* The Gateway Almanac — vanilla SPA: Today / Archive / Stats.
   Data (static, committed daily):
     data/index.json                 dates, months, result badges
     data/reports/YYYY-MM-DD.json    one day; what the day view asks for
     data/months/YYYY-MM.json        a month of days in one file; what Stats
                                     and Search ask for */
(function () {
  "use strict";

  var $view = document.getElementById("view");
  var $flap = document.getElementById("flap-date");
  var $dayNav = document.getElementById("day-nav");
  var $prevBtn = document.getElementById("prev-day");
  var $nextBtn = document.getElementById("next-day");

  var state = {
    index: null,
    dates: [],          // ascending
    reports: {},        // date -> report
    loading: {},        // date -> request for that day still on its way
    months: {},         // month -> request for that month's file
    current: null,      // date shown in day view
    chartsReady: false,
    charts: [],         // live Chart instances to destroy on view change
    seq: 0,             // bumped by every render; a late answer for an older one is dropped
  };

  /* ---------------- utils ---------------- */

  /** Safe in element text and in attributes quoted either way. Everything
      that comes out of a data file goes through this, feed text or not. */
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  /** Links come from outside feeds: the only place a report may link to is
      the dictionary the word came from. */
  var LINK_PREFIX = "https://www.merriam-webster.com/";
  function safeUrl(u) {
    return typeof u === "string" && u.indexOf(LINK_PREFIX) === 0 ? u : "";
  }

  var DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

  function fetchJSON(url) {
    return fetch(url, { cache: "no-cache" }).then(function (r) {
      if (!r.ok) throw new Error(url + " -> " + r.status);
      return r.json();
    });
  }

  function monthOf(date) { return date.slice(0, 7); }

  /** True when the index says there is a month file holding this day. */
  function inMonthFile(date) {
    return !!state.index && state.dates.indexOf(date) >= 0 &&
      (state.index.months || []).indexOf(monthOf(date)) >= 0;
  }

  /** A month of reports in one request. Never fails: a month that can't be
      had just leaves its days to be asked for one at a time. */
  function getMonth(month) {
    if (!state.months[month]) {
      state.months[month] = fetchJSON("data/months/" + month + ".json").then(function (reports) {
        Object.keys(reports || {}).forEach(function (d) {
          var rep = reports[d];
          if (DATE_RE.test(d) && rep && rep.date === d && !state.reports[d]) state.reports[d] = rep;
        });
      }).catch(function () { delete state.months[month]; });
    }
    return state.months[month];
  }

  /** One day. Two askers at once (the day view and the masthead scenery both
      want today) share one request. With no connection, a day that was never
      opened can still come from its month's file, which the phone keeps once
      Stats or Search has been used. */
  function getReport(date) {
    if (state.reports[date]) return Promise.resolve(state.reports[date]);
    if (!state.loading[date]) {
      state.loading[date] = fetchJSON("data/reports/" + date + ".json").then(function (rep) {
        delete state.loading[date];
        state.reports[date] = rep;
        return rep;
      }, function (err) {
        delete state.loading[date];
        if (!inMonthFile(date)) throw err;
        return getMonth(monthOf(date)).then(function () {
          if (state.reports[date]) return state.reports[date];
          throw err;
        });
      });
    }
    return state.loading[date];
  }
  window.almanacReport = getReport;

  /** Every report: the month files first, then one request for each day
      they didn't bring (an older index, a file that failed to load). */
  function getAllReports() {
    var months = {};
    state.dates.forEach(function (d) { if (inMonthFile(d)) months[monthOf(d)] = 1; });
    return Promise.all(Object.keys(months).map(getMonth)).then(function () {
      return Promise.all(state.dates.map(function (d) {
        return getReport(d).catch(function () { return null; });
      }));
    }).then(function (list) { return list.filter(Boolean); });
  }

  function parseDate(s) {
    var p = s.split("-");
    return new Date(+p[0], +p[1] - 1, +p[2]);
  }

  var MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
  var DOWS = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];

  var TEAM_EMOJI = { "Cardinals": "⚾", "Blues": "🏒", "City SC": "⚽" };
  // Standings convention per sport: hockey counts OT/shootout losses separately
  var TEAM_RECORD = { "Cardinals": ["W", "L"], "Blues": ["W", "L", "OTL"], "City SC": ["W", "L", "D"] };
  var BADGE_LABEL = { W: "win", L: "loss", OTL: "OT/SO loss", D: "draw" };
  var BADGE_CHIP = { W: "W", L: "L", OTL: "OT", D: "D" };

  /** A team's results on one day, in the order played: nearly always one,
      two for a doubleheader ("L,W" in the index). Only the known result
      codes come back, so each is safe to use as a class name. */
  function badgesOn(team, day) {
    var v = (state.index.team_badges[team] || {})[day];
    return typeof v === "string" ? v.split(",").filter(function (b) { return BADGE_LABEL[b]; }) : [];
  }

  /** Teams with results, most recently active first. */
  function teamOrder() {
    var tb = state.index.team_badges || {};
    var last = function (t) { return Object.keys(tb[t] || {}).sort().pop() || ""; };
    return Object.keys(tb).sort(function (a, b) { return last(a) < last(b) ? 1 : -1; });
  }

  function flapDate(dateStr) {
    var d = parseDate(dateStr);
    window.flapSet($flap, DOWS[d.getDay()] + " " + MONTHS[d.getMonth()] + " " + d.getDate());
  }

  function destroyCharts() {
    state.charts.forEach(function (c) { try { c.destroy(); } catch (e) {} });
    state.charts = [];
  }

  function setTab(name) {
    document.querySelectorAll(".tab").forEach(function (t) {
      t.classList.toggle("active", t.dataset.tab === name);
    });
  }

  /* ---------------- read streak (localStorage) ---------------- */

  function readSet() {
    try { return JSON.parse(localStorage.getItem("ga-read") || "{}"); }
    catch (e) { return {}; }
  }

  function markRead(date) {
    var r = readSet();
    if (!r[date]) {
      r[date] = 1;
      try { localStorage.setItem("ga-read", JSON.stringify(r)); } catch (e) {}
    }
  }

  function streakCount() {
    var r = readSet();
    var n = 0;
    for (var i = state.dates.length - 1; i >= 0; i--) {
      if (r[state.dates[i]]) n++;
      else break;
    }
    return n;
  }

  /* ---------------- day view ---------------- */

  function card(kicker, emoji, bodyHTML) {
    return '<article class="card"><h3 class="kicker"><span class="emoji">' + emoji +
      "</span>" + kicker + "</h3>" + bodyHTML + "</article>";
  }

  function renderDay(date) {
    setTab("today");
    state.current = date;
    flapDate(date);
    $dayNav.hidden = false;
    var i = state.dates.indexOf(date);
    $prevBtn.disabled = i <= 0;
    $nextBtn.disabled = i >= state.dates.length - 1;

    $view.innerHTML = '<div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div>';

    var seq = ++state.seq;
    getReport(date).then(function (rep) {
      if (seq !== state.seq) return;   // the reader has moved on
      var s = rep.sections || {};
      var html = "";

      // read streak
      markRead(date);
      var streak = streakCount();
      if (streak >= 2) {
        html += '<div class="streak"><span class="streak-chip">🔥 ' + streak + "-day reading streak</span></div>";
      }

      // copy-for-chat action row
      html += '<div class="action-row"><button class="copy-btn" id="copy-chat">📋 Copy for chat</button></div>';

      if (s.stl_sports && s.stl_sports.teams && s.stl_sports.teams.length) {
        var lines = s.stl_sports.teams.map(function (t) {
          var bits = "";
          window.gamesPlayed(t).forEach(function (y) {   // two for a doubleheader
            var res = y.draw ? "D" : (y.won ? "W" : "L");
            bits += "<div><span class='badge " + res + "'>" + res + "</span>" +
              esc(y.team_score) + "–" + esc(y.opp_score) +
              (y.overtime ? " (" + esc(y.overtime) + ")" : "") + " " +
              (y.is_home ? "vs. " : "@ ") + esc(y.opponent) + "</div>";
          });
          if (t.next) {
            bits += "<div class='next-label'>next: <b>" + esc(t.next.label) + "</b> " +
              (t.next.is_home ? "vs. " : "@ ") + esc(t.next.opponent) + "</div>";
          }
          return "<div class='gameline'><span class='team-emoji'>" + esc(t.emoji) +
            "</span><span class='team-name'>" + esc(t.team) +
            "</span><div class='game-bits'>" + bits + "</div></div>";
        }).join("");
        html += '<article class="card board-card"><h3 class="kicker"><span class="emoji">🦁</span>St. Louis Sports</h3>' + lines + "</article>";
      }

      if (s.word) {
        html += card("Word of the Day", "📖",
          '<div class="word-head"><span class="word-word">' + esc(s.word.word) + "</span>" +
          (s.word.part_of_speech ? '<span class="word-pos">' + esc(s.word.part_of_speech) + "</span>" : "") +
          "</div><p class='word-def'>" + esc(s.word.definition) + "</p>" +
          (safeUrl(s.word.url) ? '<p class="src-note"><a href="' + esc(safeUrl(s.word.url)) + '" target="_blank" rel="noopener noreferrer">Merriam-Webster ↗</a></p>' : ""));
      }

      if (s.sports_fact) {
        html += card("Sports Fact of the Day", "🏆",
          "<p class='body-text'>" + esc(s.sports_fact.text) + "</p>" +
          "<p class='src-note'>" + esc(s.sports_fact.sport) + "</p>");
      }

      if (s.market) {
        html += card("What's Moving the Market", "📰",
          "<p class='lead' style='font-size:18px'>" + esc(s.market.headline) + "</p>" +
          (s.market.summary ? "<p class='body-text' style='margin-top:6px'>" + esc(s.market.summary) + "</p>" : "") +
          "<p class='src-note'>" + esc(s.market.source) + "</p>");
      }

      if (s.quote) {
        html += card("Quote of the Day", "💬",
          "<p class='quote-text'>" + esc(s.quote.text) + "</p>" +
          (s.quote.author ? "<p class='quote-author'>" + esc(s.quote.author) + "</p>" : ""));
      }

      if (s.history) {
        html += card("This Day in History", "📜",
          "<p class='body-text'><strong>" + esc(window.yearLabel(s.history.year)) + ".</strong> " + esc(s.history.text) + "</p>");
      }

      if (s.spotlight || s.song) {
        var chips = "";
        if (s.spotlight) {
          chips += '<div class="roster-chip"><div class="what">' +
            (s.spotlight.is_new ? "New spotlight this week" : "Spotlight this week") +
            '</div><div class="who">⭐ ' + esc(s.spotlight.persona) + "</div></div>";
        }
        if (s.song) {
          chips += '<div class="roster-chip"><div class="what">Picks today’s song</div>' +
            '<div class="who">🎵 ' + esc(s.song.persona) + "</div></div>";
        }
        html += card("The Roster", "🖐", '<div class="roster-row">' + chips + "</div>");
      }

      // chat-name settings (stored only in this browser)
      html += window.chatSettingsHTML(state.index.personas || []);

      $view.innerHTML = html || '<p class="empty-note">No report for this day.</p>';

      var copyBtn = document.getElementById("copy-chat");
      if (copyBtn) {
        copyBtn.addEventListener("click", function () {
          window.copyChatText(rep, copyBtn);
        });
      }
      window.bindChatSettings($view);
    }).catch(function () {
      if (seq !== state.seq) return;
      $view.innerHTML = '<p class="empty-note">Couldn’t load this day’s report.</p>';
    });
  }

  function shiftDay(delta) {
    var i = state.dates.indexOf(state.current);
    var j = i + delta;
    if (j >= 0 && j < state.dates.length) {
      location.hash = "#/day/" + state.dates[j];
    }
  }

  $prevBtn.addEventListener("click", function () { shiftDay(-1); });
  $nextBtn.addEventListener("click", function () { shiftDay(1); });

  /** True when the arrow keys belong to whatever has focus: a text field
      (the chat-names panel) or a picker (theme, motion). */
  function typingIn(el) {
    return !!(el && el.closest && el.closest("input, textarea, select, [contenteditable]"));
  }

  document.addEventListener("keydown", function (e) {
    if (!state.current || $dayNav.hidden) return;
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || typingIn(e.target)) return;
    if (e.key === "ArrowLeft") shiftDay(-1);
    if (e.key === "ArrowRight") shiftDay(1);
  });

  // swipe between days
  var touchX = null, touchY = null;
  $view.addEventListener("touchstart", function (e) {
    touchX = touchY = null;
    if (e.touches.length === 1 && !typingIn(e.target)) {
      touchX = e.touches[0].clientX;
      touchY = e.touches[0].clientY;
    }
  }, { passive: true });
  $view.addEventListener("touchend", function (e) {
    if (touchX == null || $dayNav.hidden) return;
    var dx = e.changedTouches[0].clientX - touchX;
    var dy = e.changedTouches[0].clientY - touchY;
    if (Math.abs(dx) > 64 && Math.abs(dx) > Math.abs(dy) * 1.6) {
      shiftDay(dx < 0 ? 1 : -1); // swipe left -> next (newer)
    }
    touchX = touchY = null;
  }, { passive: true });

  /* ---------------- archive view ---------------- */

  var calCursor = null; // {y, m}

  function renderArchive() {
    setTab("archive");
    $dayNav.hidden = true;
    window.flapSet($flap, "ARCHIVE");
    destroyCharts();
    state.seq++;

    var latest = parseDate(state.dates[state.dates.length - 1]);
    var earliest = parseDate(state.dates[0]);
    if (!calCursor) calCursor = { y: latest.getFullYear(), m: latest.getMonth() };

    var html =
      '<input type="search" class="search-box" id="search" placeholder="Search every report…" autocomplete="off">' +
      '<div id="search-results"></div>' +
      '<div id="cal-zone"></div>';
    $view.innerHTML = html;

    drawCalendar(earliest, latest);

    var $s = document.getElementById("search");
    var t = null;
    $s.addEventListener("input", function () {
      clearTimeout(t);
      t = setTimeout(function () { runSearch($s.value.trim()); }, 220);
    });
  }

  function drawCalendar(earliest, latest) {
    var zone = document.getElementById("cal-zone");
    if (!zone) return;
    var y = calCursor.y, m = calCursor.m;
    var monthName = ["January", "February", "March", "April", "May", "June", "July",
      "August", "September", "October", "November", "December"][m];

    var atMin = y === earliest.getFullYear() && m === earliest.getMonth();
    var atMax = y === latest.getFullYear() && m === latest.getMonth();

    var html = '<div class="cal-head"><span class="cal-title">' + monthName + " " + y + "</span>" +
      '<span class="cal-btns">' +
      '<button class="cal-btn" id="cal-prev"' + (atMin ? " disabled" : "") + ">‹</button>" +
      '<button class="cal-btn" id="cal-next"' + (atMax ? " disabled" : "") + ">›</button>" +
      "</span></div>";

    html += '<div class="cal-grid">';
    DOWS.forEach(function (d) { html += '<div class="cal-dow">' + d[0] + "</div>"; });

    var first = new Date(y, m, 1);
    for (var i = 0; i < first.getDay(); i++) html += "<div></div>";
    var daysInMonth = new Date(y, m + 1, 0).getDate();
    var todayStr = state.dates[state.dates.length - 1];
    var teams = teamOrder();   // once per draw, not once per day cell

    for (var day = 1; day <= daysInMonth; day++) {
      var ds = y + "-" + String(m + 1).padStart(2, "0") + "-" + String(day).padStart(2, "0");
      var has = state.dates.indexOf(ds) >= 0;
      var dots = "";
      teams.forEach(function (team) {
        badgesOn(team, ds).forEach(function (b) {
          dots += '<span class="cal-dot ' + b + '" title="' + esc(team + " " + BADGE_LABEL[b]) + '"></span>';
        });
      });
      if (!dots && has) dots = '<span class="cal-dot"></span>';
      var dot = dots ? '<span class="cal-dots">' + dots + "</span>" : "";
      if (has) {
        html += '<a class="cal-cell has-report' + (ds === todayStr ? " today-cell" : "") +
          '" href="#/day/' + ds + '">' + day + dot + "</a>";
      } else {
        html += '<div class="cal-cell">' + day + dot + "</div>";
      }
    }
    html += "</div>";
    html += '<div class="cal-legend">' +
      '<span><span class="cal-dot W"></span>win</span>' +
      '<span><span class="cal-dot L"></span>loss</span>' +
      '<span><span class="cal-dot OTL"></span>OT loss / draw</span>' +
      '<span><span class="cal-dot"></span>no game</span></div>' +
      '<p class="stat-note" style="text-align:center">one dot per game an STL team played</p>';

    zone.innerHTML = html;
    var prev = document.getElementById("cal-prev");
    var next = document.getElementById("cal-next");
    if (prev) prev.onclick = function () {
      calCursor.m--; if (calCursor.m < 0) { calCursor.m = 11; calCursor.y--; }
      drawCalendar(earliest, latest);
    };
    if (next) next.onclick = function () {
      calCursor.m++; if (calCursor.m > 11) { calCursor.m = 0; calCursor.y++; }
      drawCalendar(earliest, latest);
    };
  }

  function reportText(rep) {
    var s = rep.sections || {};
    var parts = [];
    if (s.word) parts.push(s.word.word + " " + s.word.definition);
    if (s.sports_fact) parts.push(s.sports_fact.text + " " + s.sports_fact.sport);
    if (s.market) parts.push(s.market.headline + " " + (s.market.summary || ""));
    if (s.quote) parts.push(s.quote.text + " " + (s.quote.author || ""));
    if (s.history) parts.push(s.history.year + " " + s.history.text);
    if (s.spotlight) parts.push("spotlight " + s.spotlight.persona);
    if (s.song) parts.push("song " + s.song.persona);
    if (s.stl_sports) (s.stl_sports.teams || []).forEach(function (t) {
      parts.push(t.team);
      window.gamesPlayed(t).forEach(function (y) { parts.push(y.opponent); });
      if (t.next) parts.push(t.next.opponent);
    });
    return parts.join(" • ");
  }

  function runSearch(q) {
    var box = document.getElementById("search-results");
    var zone = document.getElementById("cal-zone");
    if (!box) return;
    var seq = ++state.seq;   // any earlier search still loading is now stale
    if (!q || q.length < 2) {
      box.innerHTML = "";
      if (zone) zone.style.display = "";
      return;
    }
    box.innerHTML = '<div class="skeleton" style="height:48px"></div>';
    getAllReports().then(function (reports) {
      if (seq !== state.seq) return;   // a newer search, or another page
      var needle = q.toLowerCase();
      var hits = [];
      reports.forEach(function (rep) {
        var text = reportText(rep);
        var at = text.toLowerCase().indexOf(needle);
        if (at >= 0 && DATE_RE.test(rep.date)) {
          var start = Math.max(0, at - 46);
          hits.push({
            date: rep.date,
            display: rep.display_date,
            snip: (start > 0 ? "…" : "") +
              esc(text.slice(start, at)) +
              "<mark>" + esc(text.substr(at, q.length)) + "</mark>" +
              esc(text.slice(at + q.length, at + q.length + 90)),
          });
        }
      });
      hits.sort(function (a, b) { return a.date < b.date ? 1 : -1; });
      if (zone) zone.style.display = hits.length ? "none" : "";
      box.innerHTML = hits.length
        ? hits.map(function (h) {
            return '<a class="result-item" href="#/day/' + h.date + '">' +
              '<div class="result-date">' + esc(h.display) + "</div>" +
              '<div class="result-snip">' + h.snip + "…</div></a>";
          }).join("")
        : '<p class="empty-note">No matches in ' + state.dates.length + " reports.</p>";
    });
  }

  /* ---------------- stats view ---------------- */

  function loadChartJs() {
    if (state.chartsReady) return Promise.resolve();
    return new Promise(function (resolve, reject) {
      var s = document.createElement("script");
      s.src = "vendor/chart.umd.min.js";
      s.onload = function () { state.chartsReady = true; resolve(); };
      s.onerror = reject;
      document.head.appendChild(s);
    });
  }

  var PALETTE = ["#c8102e", "#ffb81c", "#11294e", "#1f7a4d", "#7a4df0", "#e8743b"];

  function renderStats() {
    setTab("stats");
    $dayNav.hidden = true;
    window.flapSet($flap, "THE NUMBERS");
    destroyCharts();
    $view.innerHTML = '<div class="skeleton"></div><div class="skeleton"></div>';

    var seq = ++state.seq;
    Promise.all([getAllReports(), loadChartJs()]).then(function (res) {
      if (seq !== state.seq) return;   // the reader has moved on
      var reports = res[0];
      var s = computeStats(reports);
      var html = "";

      s.teams.forEach(function (t) {
        html += card(esc(t.team) + " Results", TEAM_EMOJI[t.team] || "🏟",
          '<div class="team-record">' + t.record + '<span>' + t.recordFormat + "</span></div>" +
          '<div class="resultstrip">' + t.recent.map(function (r) {
            return '<span class="chip ' + r.badge + '" title="' + esc(r.date + " " + BADGE_LABEL[r.badge]) +
              '">' + BADGE_CHIP[r.badge] + "</span>";
          }).join("") + "</div>" +
          "<p class='stat-note'>last " + t.recent.length + " games, oldest → newest · last 10: " +
          t.last10 + " · " + t.games + " games in the archive</p>");
      });

      html += card("Song Picker Tally", "🎵",
        '<div class="chart-wrap"><canvas id="ch-song" height="190"></canvas></div>' +
        "<p class='stat-note'>fair share ≈ " + s.songFair + " picks each</p>");

      html += card("Spotlight Rotation", "⭐",
        '<div class="chart-wrap"><canvas id="ch-spot" height="200"></canvas></div>' +
        "<p class='stat-note'>" + s.spotWeeks + " weeks so far</p>");

      html += card("Words Collected", "📖",
        '<div class="word-wall">' + s.words.map(function (w) {
          return '<a href="' + esc(w.url) + '" target="_blank" rel="noopener noreferrer">' + esc(w.word.toLowerCase()) + "</a>";
        }).join("") + "</div>");

      html += card("Time Machine", "📜",
        '<div class="chart-wrap"><canvas id="ch-years" height="190"></canvas></div>' +
        "<p class='stat-note'>which centuries our history entries visit</p>");

      html += card("Fact Sport Mix", "🏆",
        '<div class="chart-wrap"><canvas id="ch-sports" height="' + (24 * s.sportMix.labels.length + 40) + '"></canvas></div>');

      html += card("Quote Roster", "💬",
        '<ul class="author-list">' + s.authors.map(function (a) {
          return "<li><span>" + esc(a[0]) + '</span><span class="n">×' + a[1] + "</span></li>";
        }).join("") + "</ul>");

      $view.innerHTML = html;

      var mono = { family: "'JetBrains Mono', monospace", size: 10 };

      state.charts.push(new Chart(document.getElementById("ch-song"), {
        type: "bar",
        data: {
          labels: s.song.labels,
          datasets: [{ data: s.song.values, backgroundColor: PALETTE, borderRadius: 6 }],
        },
        options: {
          plugins: { legend: { display: false } },
          scales: {
            y: { ticks: { stepSize: 1, font: mono }, grid: { color: "#e7decb" } },
            x: { ticks: { font: mono }, grid: { display: false } },
          },
        },
      }));

      state.charts.push(new Chart(document.getElementById("ch-spot"), {
        type: "doughnut",
        data: {
          labels: s.spot.labels,
          datasets: [{ data: s.spot.values, backgroundColor: PALETTE, borderWidth: 2, borderColor: "#fffdf7" }],
        },
        options: {
          cutout: "62%",
          plugins: { legend: { position: "right", labels: { font: mono, boxWidth: 12 } } },
        },
      }));

      state.charts.push(new Chart(document.getElementById("ch-years"), {
        type: "bar",
        data: {
          labels: s.eras.labels,
          datasets: [{ data: s.eras.values, backgroundColor: "#11294e", borderRadius: 6 }],
        },
        options: {
          plugins: { legend: { display: false } },
          scales: {
            y: { ticks: { stepSize: 1, font: mono }, grid: { color: "#e7decb" } },
            x: { ticks: { font: mono }, grid: { display: false } },
          },
        },
      }));

      state.charts.push(new Chart(document.getElementById("ch-sports"), {
        type: "bar",
        data: {
          labels: s.sportMix.labels,
          datasets: [{ data: s.sportMix.values, backgroundColor: "#c8102e", borderRadius: 6 }],
        },
        options: {
          indexAxis: "y",
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { stepSize: 1, font: mono }, grid: { color: "#e7decb" } },
            y: { ticks: { font: mono }, grid: { display: false } },
          },
        },
      }));
    }).catch(function (e) {
      if (seq !== state.seq) return;
      $view.innerHTML = '<p class="empty-note">Stats unavailable: ' + esc(e.message) + "</p>";
    });
  }

  function computeStats(reports) {
    var songCounts = {}, spotByWeek = {}, words = [], eras = {}, authors = {}, sports = {};

    reports.forEach(function (rep) {
      var s = rep.sections || {};
      if (s.song) songCounts[s.song.persona] = (songCounts[s.song.persona] || 0) + 1;
      if (s.spotlight) {
        // one count per distinct week — key by the persona+week boundary via date math
        var d = parseDate(rep.date);
        var monday = new Date(d); monday.setDate(d.getDate() - ((d.getDay() + 6) % 7));
        spotByWeek[monday.toISOString().slice(0, 10)] = s.spotlight.persona;
      }
      if (s.word) words.push({ word: s.word.word, url: safeUrl(s.word.url) || "#" });
      if (s.history && s.history.year != null) {
        var y = +s.history.year;
        var label = y < 1500 ? "pre-1500" : (Math.floor(y / 100) * 100) + "s";
        eras[label] = (eras[label] || 0) + 1;
      }
      if (s.quote && s.quote.author) authors[s.quote.author] = (authors[s.quote.author] || 0) + 1;
      if (s.sports_fact) sports[s.sports_fact.sport] = (sports[s.sports_fact.sport] || 0) + 1;
    });

    var teams = teamOrder().map(function (team) {
      var games = [];
      Object.keys(state.index.team_badges[team] || {}).sort().forEach(function (d) {
        badgesOn(team, d).forEach(function (b) { games.push({ date: d, badge: b }); });
      });
      var fmt = TEAM_RECORD[team] || ["W", "L"];
      function rec(list) {
        return fmt.map(function (code) {
          return list.filter(function (g) { return g.badge === code; }).length;
        }).join("-");
      }
      return {
        team: team,
        games: games.length,
        record: rec(games),
        recordFormat: fmt.join("-"),
        last10: rec(games.slice(-10)),
        recent: games.slice(-20),
      };
    });

    var spotCounts = {};
    Object.keys(spotByWeek).forEach(function (wk) {
      spotCounts[spotByWeek[wk]] = (spotCounts[spotByWeek[wk]] || 0) + 1;
    });

    function toSorted(obj) {
      var keys = Object.keys(obj).sort(function (a, b) { return obj[b] - obj[a]; });
      return { labels: keys, values: keys.map(function (k) { return obj[k]; }) };
    }

    var eraKeys = Object.keys(eras).sort(function (a, b) {
      var na = a === "pre-1500" ? 0 : parseInt(a, 10);
      var nb = b === "pre-1500" ? 0 : parseInt(b, 10);
      return na - nb;
    });

    return {
      song: toSorted(songCounts),
      songFair: Math.round(reports.length / Math.max(1, (state.index.personas || []).length) * 10) / 10,
      spot: toSorted(spotCounts),
      spotWeeks: Object.keys(spotByWeek).length,
      words: words.reverse(),
      eras: { labels: eraKeys, values: eraKeys.map(function (k) { return eras[k]; }) },
      authors: Object.keys(authors).sort(function (a, b) { return authors[b] - authors[a]; })
        .slice(0, 10).map(function (k) { return [k, authors[k]]; }),
      sportMix: toSorted(sports),
      teams: teams,
    };
  }

  /* ---------------- router ---------------- */

  function route() {
    var h = location.hash || "#/today";
    destroyCharts();
    if (!state.dates.length) {
      state.seq++;
      $dayNav.hidden = true;
      $view.innerHTML = '<p class="empty-note">No data yet. Run the daily report once.</p>';
      window.flapSet($flap, "NO DATA");
      return;
    }
    if (h.indexOf("#/day/") === 0) {
      var d = h.slice(6);
      if (state.dates.indexOf(d) >= 0) return renderDay(d);
      return renderDay(state.index.latest);
    }
    if (h === "#/archive") return renderArchive();
    if (h === "#/stats") return renderStats();
    return renderDay(state.index.latest);
  }

  window.addEventListener("hashchange", route);

  /* ---------------- boot ---------------- */

  // legacy ?date= permalinks -> hash
  var qd = new URLSearchParams(location.search).get("date");
  if (qd) {
    history.replaceState(null, "", location.pathname + "#/day/" + qd);
  }

  window.flapSet($flap, "LOADING");

  fetchJSON("data/index.json").then(function (index) {
    state.index = index;
    if (!index.team_badges) index.team_badges = { Cardinals: index.badges || {} };
    state.dates = (index.dates || []).filter(function (d) { return DATE_RE.test(d); }).sort();
    route();
  }).catch(function () {
    $view.innerHTML = '<p class="empty-note">No data yet. Run the daily report once.</p>';
    window.flapSet($flap, "NO DATA");
  });

  if ("serviceWorker" in navigator && location.protocol === "https:") {
    navigator.serviceWorker.register("sw.js").catch(function () {});
  }
})();
