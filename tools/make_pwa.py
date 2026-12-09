"""Install-as-app files for the hosted dashboard: manifest, service worker, app icons.

Writes next to the built pages (the site root): manifest.webmanifest and sw.js,
and obenseuer/pwa/icon-192.png, icon-512.png (needs Pillow: run with the venv python).
The service worker caches the three pages and the shared assets, so the site works
offline after the first visit. Pages are network-first (updates show at once),
assets cache-first. CACHE changes whenever a cached file changes, which drops old caches.
"""
import os, json, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))      # site root: the built pages live here
OB = os.path.join(ROOT, 'obenseuer')
PAGES = ['obenseuer-dashboard.html', 'obenseuer-dashboard-uk.html', 'obenseuer-dashboard-fi.html']
PRE_DIRS = ['lib', 'fonts', 'maps', 'pwa']
HASH_DIRS = ['icons', 'blueprint', 'live', 'ua']   # cached on use; in the hash so a changed file reaches returning visitors   # blueprint art and item icons are cached as they are viewed

def icons():
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(os.path.join(OB, 'pwa'), exist_ok=True)
    font = os.path.join(OB, 'fonts', 'NotoSans-Bold.ttf')
    for n in (192, 512):
        im = Image.new('RGBA', (n, n), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, n - 1, n - 1], radius=n // 6, fill=(27, 30, 34, 255))
        w = n // 14
        m = n // 5
        d.ellipse([m, m, n - m, n - m], outline=(240, 160, 40, 255), width=w)
        f = ImageFont.truetype(font, int(n * 0.30))
        d.text((n / 2, n / 2), 'OB', font=f, fill=(240, 160, 40, 255), anchor='mm')
        im.save(os.path.join(OB, 'pwa', f'icon-{n}.png'))
    n = 512; im = Image.new('RGBA', (n, n), (27, 30, 34, 255)); d = ImageDraw.Draw(im)
    m = int(n * 0.24); d.ellipse([m, m, n - m, n - m], outline=(240, 160, 40, 255), width=n // 18)
    d.text((n / 2, n / 2), 'OB', font=ImageFont.truetype(font, int(n * 0.22)), fill=(240, 160, 40, 255), anchor='mm')
    im.save(os.path.join(OB, 'pwa', 'icon-maskable-512.png'))

def main():
    icons()
    files = list(PAGES)
    for sub in PRE_DIRS:
        p = os.path.join(OB, sub)
        for dp, _, fs in os.walk(p):
            for f in sorted(fs):
                files.append(os.path.relpath(os.path.join(dp, f), ROOT).replace('\\', '/'))
    h = hashlib.sha1()
    extra = [os.path.relpath(os.path.join(dp, f), ROOT).replace('\\', '/') for sub in HASH_DIRS for dp, _, fs in os.walk(os.path.join(OB, sub)) for f in sorted(fs)]
    for f in files + extra:
        h.update(f.encode())
        h.update(open(os.path.join(ROOT, f), 'rb').read())
    ver = h.hexdigest()[:10]
    man = {
        "name": "Obenseuer — Crafting, Tenement & Sourcing",
        "short_name": "Obenseuer guide",
        "start_url": "./obenseuer-dashboard.html", "id": "./obenseuer-dashboard.html",
        "scope": "./",
        "display": "standalone",
        "background_color": "#1b1e22",
        "theme_color": "#1b1e22",
        "icons": [{"src": "obenseuer/pwa/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "obenseuer/pwa/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                  {"src": "obenseuer/pwa/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
    }
    for suf, page, short in [('', 'obenseuer-dashboard.html', 'Obenseuer guide'), ('-uk', 'obenseuer-dashboard-uk.html', 'Obenseuer довідник'), ('-fi', 'obenseuer-dashboard-fi.html', 'Obenseuer-opas')]:
        man.update(start_url='./' + page, short_name=short, id='./' + page)
        json.dump(man, open(os.path.join(ROOT, f'manifest{suf}.webmanifest'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sw = """// Obenseuer dashboard: offline cache (built by make_pwa.py)
const CACHE = "ob-%s";
const PRE = %s;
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
""" % (ver, json.dumps(files))
    open(os.path.join(ROOT, 'sw.js'), 'w', encoding='utf-8', newline='\n').write(sw)
    size = sum(os.path.getsize(os.path.join(ROOT, f)) for f in files)
    print(f'sw.js cache ob-{ver}: {len(files)} files, {size/1e6:.1f} MB precached; manifest + icons written')

if __name__ == '__main__':
    main()
