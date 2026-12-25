/* Minimal service worker: cache-first shell, network-first data.
   Bump VERSION on every change to the site's own files. The data cache has
   its own name so a bump doesn't throw away the reports a phone has saved
   for offline reading. */
var VERSION = "ga-v10";
var DATA = "ga-data-v1";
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
    caches.open(VERSION).then(function (c) { return c.addAll(SHELL); })
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener("activate", function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k !== VERSION && k !== DATA; })
        .map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
});

/** Keep a copy, but only of a real answer: a 404 or a server error that got
    cached would be served again and again in place of the file. */
function keep(cacheName, request, resp) {
  if (resp && resp.ok && resp.type === "basic") {
    var copy = resp.clone();
    caches.open(cacheName).then(function (c) { return c.put(request, copy); }).catch(function () {});
  }
  return resp;
}

self.addEventListener("fetch", function (e) {
  var url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;

  if (url.pathname.indexOf("/data/") >= 0) {
    // data: network first, fall back to cache (offline reads yesterday's copy)
    e.respondWith(
      fetch(e.request).then(function (resp) { return keep(DATA, e.request, resp); })
        .catch(function () {
          return caches.match(e.request).then(function (hit) { return hit || Response.error(); });
        })
    );
  } else {
    // shell: cache first. The page reads its own query string (?theme=...),
    // so the same cached file answers whatever the query is.
    e.respondWith(
      caches.match(e.request, { ignoreSearch: true }).then(function (hit) {
        return hit || fetch(e.request).then(function (resp) { return keep(VERSION, e.request, resp); });
      })
    );
  }
});
