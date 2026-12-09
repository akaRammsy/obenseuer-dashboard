// Obenseuer dashboard: offline cache (built by make_pwa.py)
const CACHE = "ob-bde2ac3632";
const PRE = ["obenseuer-dashboard.html", "obenseuer-dashboard-uk.html", "obenseuer-dashboard-fi.html", "obenseuer/lib/ol.css", "obenseuer/lib/ol.js", "obenseuer/fonts/NotoSans-Bold.ttf", "obenseuer/maps/mines.jpg", "obenseuer/maps/town.jpg", "obenseuer/pwa/apple-touch-icon.png", "obenseuer/pwa/favicon-32.png", "obenseuer/pwa/icon-192.png", "obenseuer/pwa/icon-512.png", "obenseuer/pwa/icon-maskable-512.png", "obenseuer/pwa/og.png"];
const OWN = p => PRE.includes(p) || p.startsWith("obenseuer/") || p === "" || p === "index.html";
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(PRE)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith("ob-") && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url); if (e.request.method !== "GET" || u.origin !== location.origin) return;
  const base = new URL("./", self.registration.scope).pathname; if (!u.pathname.startsWith(base)) return;
  const p = u.pathname.slice(base.length); if (!OWN(p)) return;
  if (p.endsWith(".html") || p === "") {   // pages: network first, so updates show at once
    const net = Promise.race([fetch(e.request), new Promise((_, no) => setTimeout(() => no(new Error("slow")), 4000))]);
    e.respondWith(net.then(r => { if (r.status === 200) { const c = r.clone(); caches.open(CACHE).then(x => x.put(e.request, c)); } return r; })
      .catch(() => caches.match(e.request, {ignoreSearch: true}).then(r => r || caches.match("obenseuer-dashboard.html"))));
  } else {                                  // assets: cache first, fill the cache as they are used (icons, map tiles)
    e.respondWith(caches.match(e.request).then(r => r || fetch(e.request).then(r2 => { if (r2.status === 200) { const c = r2.clone(); caches.open(CACHE).then(x => x.put(e.request, c)); } return r2; })));
  }
});
