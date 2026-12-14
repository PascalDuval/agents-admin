/* Mes démarches – service worker (J19) : appli disponible hors connexion.
   Fichiers de l'appli : réseau d'abord (4 s au plus), puis cache. Les requêtes vers l'API ne sont jamais
   interceptées ni mises en cache : questions et réponses ne passent pas par ce fichier. */
"use strict";

const CACHE = "mes-demarches-v2";
const NETWORK_TIMEOUT_MS = 4000;
const FILES = [
  "/", "/index.html", "/app.css", "/app.js", "/conditions.html", "/mentions-legales.html",
  "/donnees-personnelles.html", "/accessibilite.html", "/manifest.webmanifest",
  "/icons/icon-192.png", "/icons/icon-512.png", "/icons/icon-maskable-512.png", "/icons/apple-touch-icon.png",
  "/icons/favicon-32.png",
];

self.addEventListener("install", function (event) {
  event.waitUntil(caches.open(CACHE).then(function (cache) { return cache.addAll(FILES); })
    .then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (event) {
  event.waitUntil(caches.keys().then(function (names) {
    return Promise.all(names.filter(function (name) { return name !== CACHE; })
      .map(function (name) { return caches.delete(name); }));
  }).then(function () { return self.clients.claim(); }));
});

/** Réseau d'abord : la réponse fraîche met le cache à jour ; sans réseau (ou après 4 s), le cache. */
function networkFirst(request) {
  return new Promise(function (resolve, reject) {
    let done = false;
    const fallback = function () {
      return caches.match(request, { ignoreSearch: true }).then(function (cached) {
        if (cached) return cached;
        if (request.mode === "navigate") return caches.match("/index.html");
        return undefined;
      });
    };
    const finish = function (response) { if (!done && response) { done = true; resolve(response); } };
    const timer = setTimeout(function () { fallback().then(finish); }, NETWORK_TIMEOUT_MS);
    fetch(request).then(function (response) {
      clearTimeout(timer);
      if (response.ok && response.type === "basic") {
        const copy = response.clone();
        caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
      }
      if (done) return;
      done = true;
      resolve(response);
    }).catch(function () {
      clearTimeout(timer);
      fallback().then(function (cached) {
        if (cached) finish(cached);
        else if (!done) { done = true; reject(new TypeError("Hors connexion")); }
      });
    });
  });
}

self.addEventListener("fetch", function (event) {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return;  // jamais de cache pour l'API
  event.respondWith(networkFirst(request));
});
