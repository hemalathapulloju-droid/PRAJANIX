const SHELL = "px-shell-v1", PAGES = "px-pages", CACHEABLE_PAGES = ["/complaints/new/", "/ration/tokens/", "/offline/"];
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(["/offline/", "/static/css/prajanix.css", "/static/js/app.js", "/static/js/offline.js", "/static/img/icon.svg"])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.pathname.startsWith("/api/") || url.pathname.includes("/payments/") || url.hostname.endsWith("openstreetmap.org")) return;
  if (req.mode === "navigate") {
    e.respondWith(fetch(req).then((r) => {
      if (r.ok && CACHEABLE_PAGES.includes(url.pathname)) { const copy = r.clone(); caches.open(PAGES).then((c) => c.put(req, copy)); }
      return r;
    }).catch(() => caches.match(req).then((m) => m || caches.match("/offline/"))));
    return;
  }
  if (url.pathname.startsWith("/static/") || url.origin !== location.origin) {
    e.respondWith(caches.open(SHELL).then(async (c) => {
      const hit = await c.match(req);
      const net = fetch(req).then((r) => { if (r.ok || r.type === "opaque") c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || net;
    }));
  }
});
