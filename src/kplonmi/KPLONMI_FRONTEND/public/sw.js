/* Service worker minimal de KPLON MI.
   - Il garde en cache la « coquille » de l'appli (pages, scripts, polices) : elle s'ouvre même hors ligne.
   - Il ne touche JAMAIS à l'API (/api), aux WebSockets ni aux autres sites : les données restent toujours fraîches.
   Pour forcer une mise à jour du cache après un déploiement : changer VERSION. */
const VERSION = "kplonmi-v3";
const SHELL = ["/", "/manifest.json", "/icons/icon-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api")) return;

  // Fichiers versionnés (nom avec empreinte) : cache d'abord, ils ne changent jamais
  if (url.pathname.startsWith("/assets/")) {
    e.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
        return res;
      }))
    );
    return;
  }

  // Pages, config.json, icônes… : réseau d'abord, cache si hors ligne
  e.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req.mode === "navigate" ? "/" : req, copy)); }
        return res;
      })
      .catch(() => caches.match(req.mode === "navigate" ? "/" : req).then((hit) => hit || Response.error()))
  );
});
