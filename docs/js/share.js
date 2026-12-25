/* Copy-for-chat: rebuilds the plain-text daily message from a day's JSON,
   exactly mirroring the Python text renderer (src/report.py).

   Privacy: personas can be remapped to real display names via a small
   settings panel stored ONLY in this browser's localStorage — nothing is
   ever sent anywhere or committed anywhere. Without saved names, the copied
   text uses personas. */
(function () {
  "use strict";

  var DEFAULT_HEADER = "🗞️ THE GATEWAY ALMANAC";

  /** Safe in element text and in attributes quoted either way. */
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  /** 1904 -> "1904"; -44 -> "44 BC". Mirrors year_label() in src/sections/history.py. */
  window.yearLabel = function (y) {
    return typeof y === "number" && y < 0 ? (-y) + " BC" : String(y);
  };

  function prefs() {
    try { return JSON.parse(localStorage.getItem("ga-chat-prefs") || "{}"); }
    catch (e) { return {}; }
  }

  function savePrefs(p) {
    try { localStorage.setItem("ga-chat-prefs", JSON.stringify(p)); } catch (e) {}
  }

  function mapName(persona) {
    var names = prefs().names || {};
    return names[persona] || persona;
  }

  /** A team's finished games from the day before, in the order played:
      nearly always one, two for a doubleheader. Mirrors games_played() in
      src/publish.py. */
  window.gamesPlayed = function (t) {
    var games = (t.yesterday_also || []).slice();
    if (t.yesterday) games.push(t.yesterday);
    return games;
  };

  function resultText(y) {
    return (y.draw ? "D" : (y.won ? "W" : "L")) + " " + y.team_score + "-" + y.opp_score +
      (y.overtime ? " (" + y.overtime + ")" : "");
  }

  /** Mirrors _yesterday_text() in src/sections/stl_sports.py. */
  function yesterdayText(games) {
    var where = function (y) { return (y.is_home ? "vs. " : "@ ") + y.opponent; };
    var sameOpponent = games.every(function (y) { return where(y) === where(games[0]); });
    if (sameOpponent) {
      return "Yesterday: " + games.map(resultText).join(", ") + " " + where(games[0]);
    }
    return "Yesterday: " + games.map(function (y) { return resultText(y) + " " + where(y); }).join(", ");
  }

  function trimQuote(q) {
    if (q.length <= 250) return q;
    var first = q.split(/(?<=[.!?])\s+/)[0];
    if (first.length <= 250) return first;
    var cut = q.slice(0, 240);
    cut = cut.slice(0, cut.lastIndexOf(" "));
    return cut.replace(/[ ,;:]+$/, "") + "...";
  }

  window.buildChatText = function (rep) {
    var s = rep.sections || {};
    var blocks = [(prefs().header || DEFAULT_HEADER) + "\n" + rep.display_date];

    if (s.word) {
      var pos = s.word.part_of_speech ? " (" + s.word.part_of_speech + ")" : "";
      blocks.push("📖 WORD OF THE DAY\n" + s.word.word.toUpperCase() + pos + " — " + s.word.definition);
    }
    if (s.sports_fact) {
      blocks.push("🏆 SPORTS FACT OF THE DAY\n" + s.sports_fact.text);
    }
    if (s.stl_sports && s.stl_sports.teams && s.stl_sports.teams.length) {
      var lines = s.stl_sports.teams.map(function (t) {
        var parts = [];
        var games = window.gamesPlayed(t);
        if (games.length) parts.push(yesterdayText(games));
        if (t.next) {
          parts.push("Next: " + t.next.label + " " + (t.next.is_home ? "vs." : "@") + " " + t.next.opponent);
        }
        return t.emoji + " " + t.team + ": " + parts.join(" | ");
      });
      blocks.push("🦁 ST. LOUIS SPORTS\n" + lines.join("\n"));
    }
    if (s.market) {
      var head = s.market.headline.replace(/\.+$/, "");
      blocks.push("📰 WHAT'S MOVING THE MARKET\n" + head + "." +
        (s.market.summary ? " " + s.market.summary : ""));
    }
    if (s.quote) {
      blocks.push("💬 QUOTE OF THE DAY\n\"" + trimQuote(s.quote.text) + "\"" +
        (s.quote.author ? " — " + s.quote.author : ""));
    }
    if (s.history) {
      blocks.push("📜 THIS DAY IN HISTORY\nOn this day in " + window.yearLabel(s.history.year) + ", " + s.history.text);
    }
    if (s.spotlight) {
      blocks.push("⭐ SPOTLIGHT\n" +
        (s.spotlight.is_new ? "This week's spotlight: " : "This week: ") +
        mapName(s.spotlight.persona));
    }
    if (s.song) {
      blocks.push("🎵 SONG OF THE DAY\n" + mapName(s.song.persona));
    }
    return blocks.join("\n\n");
  };

  window.copyChatText = function (rep, btn) {
    var text = window.buildChatText(rep);
    var done = function (ok) {
      var orig = btn.textContent;
      btn.textContent = ok ? "Copied ✓" : "Copy failed";
      btn.disabled = true;
      setTimeout(function () { btn.textContent = orig; btn.disabled = false; }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); },
        function () { done(fallbackCopy(text)); });
    } else {
      done(fallbackCopy(text));
    }
  };

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) {}
    document.body.removeChild(ta);
    return ok;
  }

  /* settings panel HTML for the day view */
  window.chatSettingsHTML = function (personas) {
    var p = prefs();
    var names = p.names || {};
    var rows = personas.map(function (per) {
      return '<label class="names-row"><span>' + esc(per) + ' →</span>' +
        '<input data-persona="' + esc(per) + '" value="' + esc(names[per] || "") +
        '" placeholder="' + esc(per) + '" autocomplete="off"></label>';
    }).join("");
    return '<details class="chat-setup"><summary>⚙ chat names (stored only on this device)</summary>' +
      '<div class="names-grid">' +
      '<label class="names-row"><span>header</span>' +
      '<input id="pref-header" value="' + esc(p.header || "") +
      '" placeholder="' + esc(DEFAULT_HEADER) + '" autocomplete="off"></label>' +
      rows +
      '<button class="save-names" id="save-names">Save</button>' +
      "</div></details>";
  };

  window.bindChatSettings = function (container) {
    var btn = container.querySelector("#save-names");
    if (!btn) return;
    btn.addEventListener("click", function () {
      var names = {};
      container.querySelectorAll("input[data-persona]").forEach(function (inp) {
        if (inp.value.trim()) names[inp.dataset.persona] = inp.value.trim();
      });
      var header = container.querySelector("#pref-header").value.trim();
      savePrefs({ names: names, header: header || undefined });
      btn.textContent = "Saved ✓";
      setTimeout(function () { btn.textContent = "Save"; }, 1400);
    });
  };
})();
