/* Service worker: lets the site open with no connection.

   With a connection, every file comes from the network, so a change to the
   site reaches readers on their next visit. There is no version number to
   bump. Each answer is also kept, and the kept copy is used when the network
   is down, answers with an error, or (for the site's own files) takes longer
   than WAIT_MS.

   Reports are kept apart from the site's own files, so nothing done to one
   cache can throw away what a phone has saved of the other. */
var SHELL_CACHE = "ga-shell";
var DATA = "ga-data-v1";
var WAIT_MS = 3000;

// Fetched when the worker is installed, so the site opens offline even if
// the first visit never needed one of these. tests/test_site.py checks that
// each one exists.
var SHELL = [
  "./",
  "index.html",
  "css/fonts.css",
  "css/style.css",
  "css/seasonal.css",
  "js/app.js",
  "js/flap.js",
  "js/share.js",
  "js/seasonal.js",
  "vendor/chart.umd.min.js",
  "manifest.webmanifest",
  "icons/logo-dark.png",
  "icons/favicon-32.png",
  // the Latin cut of each typeface; the Latin-Extended files are kept the
  // first time a page needs one
  "fonts/fraunces-latin.woff2",
  "fonts/source-serif-4-latin.woff2",
  "fonts/source-serif-4-italic-latin.woff2",
  "fonts/jetbrains-mono-latin.woff2",
];

self.addEventListener("install", function (e) {
  e.waitUntil(
    caches.open(SHELL_CACHE).then(function (c) { return c.addAll(SHELL); })
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener("activate", function (e) {
  // Clears the numbered caches (ga-v1 ... ga-v10) of earlier versions.
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k !== SHELL_CACHE && k !== DATA; })
        .map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
});

/** Keep a copy without holding up the answer. Only a real answer is kept:
    a 404 or a server error that got kept would be served again and again
    in place of the file. */
function keep(e, cacheName, key, resp) {
  if (resp.ok && resp.type === "basic") {
    var copy = resp.clone();
    var stored = caches.open(cacheName).then(function (c) { return c.put(key, copy); })
      .catch(function () {});
    try { e.waitUntil(stored); } catch (err) {}   // let the write finish
  }
  return resp;
}

function kept(cacheName, key) {
  return caches.open(cacheName).then(function (c) { return c.match(key); });
}

/** The network's answer, kept for later; the kept copy when the network
    fails or answers with an error and there is one. With waitMs, the kept
    copy also steps in when the network is slower than that, and the late
    answer is still kept for next time. */
function networkFirst(e, cacheName, key, waitMs) {
  var answer = fetch(e.request).then(function (resp) {
    if (resp.ok) return keep(e, cacheName, key, resp);
    return kept(cacheName, key).then(function (hit) { return hit || resp; });
  }, function () {
    return kept(cacheName, key).then(function (hit) { return hit || Response.error(); });
  });
  if (!waitMs) return answer;

  e.waitUntil(answer);   // never rejects; keeps the worker up for a late answer
  var slow = new Promise(function (resolve) { setTimeout(resolve, waitMs); })
    .then(function () { return kept(cacheName, key); })
    .then(function (hit) { return hit || answer; });
  return Promise.race([answer, slow]);
}

self.addEventListener("fetch", function (e) {
  var url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;

  // The page reads its own query string (?theme=...), so one kept copy
  // answers whatever the query is.
  var key = url.origin + url.pathname;

  if (url.pathname.indexOf("/data/") >= 0) {
    // Reports: always wait for the network when there is one. A slow
    // connection should still show today's report, not yesterday's.
    e.respondWith(networkFirst(e, DATA, key, 0));
  } else {
    e.respondWith(networkFirst(e, SHELL_CACHE, key, WAIT_MS));
  }
});
