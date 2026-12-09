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
    # favicons: a browser tab icon (32 px, solid so it reads on light and dark tabs) and the Apple home-screen icon (180 px)
    big = Image.open(os.path.join(OB, 'pwa', 'icon-512.png'))
    big.resize((32, 32), Image.LANCZOS).save(os.path.join(OB, 'pwa', 'favicon-32.png'))
    big.resize((180, 180), Image.LANCZOS).save(os.path.join(OB, 'pwa', 'apple-touch-icon.png'))

# head tags for link previews (LinkedIn, Discord, Facebook, X) and favicons; written between markers so a rerun replaces them
SITE = 'https://akarammsy.github.io/obenseuer-dashboard/'
SHARE = {
    'obenseuer-dashboard.html': ('en', 'en_US', 'Obenseuer field guide: crafting, tenement upgrades & sourcing',
        'Free browser guide for Obenseuer: which recipes pay, what tenement upgrades need, where to get every item, maps and shop hours. English, Ukrainian, Finnish.'),
    'obenseuer-dashboard-uk.html': ('uk', 'uk_UA', 'Довідник Obenseuer: крафт, житло та де що взяти',
        'Безкоштовний довідник Obenseuer у браузері: які рецепти вигідні, що потрібно для покращень житла, де взяти кожен предмет, мапи та години роботи крамниць.'),
    'obenseuer-dashboard-fi.html': ('fi', 'fi_FI', 'Obenseuer-opas: valmistus, vuokratalo ja hankinta',
        'Ilmainen selainopas Obenseueriin: mitkä reseptit kannattavat, mitä vuokratalon parannukset vaativat, mistä jokaisen esineen saa, kartat ja kauppojen aukioloajat.'),
}
def head_tags(page):
    import html
    lang, loc, title, desc = SHARE[page]; e = lambda x: html.escape(x, quote=True)
    alts = ''.join(f'<link rel="alternate" hreflang="{SHARE[p][0]}" href="{SITE}{p}">' for p in SHARE)
    return ('<!--share-->'
        f'<meta name="description" content="{e(desc)}">'
        f'<meta property="og:type" content="website"><meta property="og:site_name" content="Obenseuer field guide">'
        f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">'
        f'<meta property="og:url" content="{SITE}{page}"><meta property="og:locale" content="{loc}">'
        f'<meta property="og:image" content="{SITE}obenseuer/pwa/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
        f'<meta property="og:image:alt" content="{e(title)}">'
        f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SITE}obenseuer/pwa/og.png">'
        f'<link rel="canonical" href="{SITE}{page}">{alts}'
        '<link rel="icon" type="image/png" sizes="32x32" href="obenseuer/pwa/favicon-32.png">'
        '<link rel="icon" type="image/png" sizes="192x192" href="obenseuer/pwa/icon-192.png">'
        '<link rel="apple-touch-icon" href="obenseuer/pwa/apple-touch-icon.png">'
        '<!--/share-->')

def share_tags():
    import re
    for page in SHARE:
        fn = os.path.join(ROOT, page); s = open(fn, encoding='utf-8', newline='').read()
        s = re.sub(r'<!--share-->.*?<!--/share-->', '', s, flags=re.S)
        s = re.sub(r'<meta name="description"[^>]*>', '', s, count=1)
        i = s.index('</title>') + len('</title>'); s = s[:i] + head_tags(page) + s[i:]
        open(fn, 'w', encoding='utf-8', newline='').write(s)
    # start page (index.html): the address people share; redirect for browsers, preview tags for link cards
    en = 'obenseuer-dashboard.html'; t = head_tags(en).replace(f'<link rel="canonical" href="{SITE}{en}">', '').replace(f'content="{SITE}{en}"', f'content="{SITE}"')
    page = ['<!DOCTYPE html>', '<html lang="en">', '<head>', '<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1">',
            f'<title>{SHARE[en][2]}</title>', t, f'<meta http-equiv="refresh" content="0; url={en}">', '</head>', '<body>',
            '<p>Obenseuer field guide: <a href="obenseuer-dashboard.html">English</a> · <a href="obenseuer-dashboard-uk.html" hreflang="uk">Українська</a> · <a href="obenseuer-dashboard-fi.html" hreflang="fi">Suomi</a></p>',
            '</body>', '</html>', '']
    # kept in the project folder (the site root is shared with other files); the publish step copies it to the repo as index.html
    os.makedirs(os.path.join(OB, 'site'), exist_ok=True)
    open(os.path.join(OB, 'site', 'index.html'), 'w', encoding='utf-8').write(chr(10).join(page))

def main():
    icons()
    share_tags()   # before hashing: the pages change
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
