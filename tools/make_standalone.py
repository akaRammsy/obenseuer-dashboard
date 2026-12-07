"""Build ONE single-file page with all languages (EN, УКР, FI): obenseuer/standalone/obenseuer-dashboard-standalone.html
Shared assets are embedded once (icons, both map images, the map library OpenLayers, the font); the three built pages
(obenseuer-dashboard[-uk|-fi].html) are embedded as text and shown in a full-window frame. The EN | УКР | FI switch swaps
the page inside the file and keeps the open recipe or tab. Run after assemble.py / build_uk.py / build_fi.py."""
import os, re, json, base64
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OB = os.path.join(ROOT, 'obenseuer'); OUT = os.path.join(OB, 'standalone'); os.makedirs(OUT, exist_ok=True)
MIME = {'.png': 'image/png', '.jpg': 'image/jpeg', '.ttf': 'font/ttf'}
try:
    from PIL import Image   # optional: re-encode images as WebP to keep the file small (run with venv_unity python)
except ImportError:
    Image = None
import io
def uri(rel, webp_q=None):
    p = os.path.join(ROOT, rel.replace('/', os.sep)); ext = os.path.splitext(p)[1].lower()
    if Image and webp_q and ext in ('.png', '.jpg'):
        buf = io.BytesIO(); im = Image.open(p); im.save(buf, 'WEBP', quality=webp_q, method=6); im.close()
        return 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')
    return f'data:{MIME[ext]};base64,' + base64.b64encode(open(p, 'rb').read()).decode('ascii')
PAGES = {'en': 'obenseuer-dashboard.html', 'uk': 'obenseuer-dashboard-uk.html', 'fi': 'obenseuer-dashboard-fi.html'}
FONT = 'url("obenseuer/fonts/NotoSans-Bold.ttf")'
pages, icons = {}, set()
for lang, f in PAGES.items():
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    if 'window.__OB' not in t and 'location.href=href+"#/"+curTab;' not in t:
        print('skip (page built from an older template):', f); continue
    icons |= set(re.findall(r'obenseuer/icons/\d+\.png', t))
    # hooks: icons and map images from the shared store, language switch handled by the outer file
    for a, b in [('const iconUrl = id => IT[id].ic;', 'const iconUrl = id => (window.ICO && ICO[IT[id].ic]) || IT[id].ic;'),
                 ('url:FS+M.img', 'url:(window.MAPDATA&&MAPDATA[M.img])||FS+M.img'),
                 ('location.href=href+location.hash; return;', 'window.__OB.go(href, location.hash); return;'),
                 ('location.href=href+"#/"+curTab;', 'window.__OB.go(href, "#/"+curTab);'),
                 (FONT, 'url("__FONT__")')]:
        assert a in t, (f, a); t = t.replace(a, b)
    t = t.replace('<head>', '<head>\n<style>__OLCSS__</style>\n<script>__OLJS__</script>', 1)
    pages[lang] = t
ico = {p: uri(p, 85) for p in sorted(icons)}
maps = {f: uri('obenseuer/maps/' + f, 80) for f in os.listdir(os.path.join(OB, 'maps')) if f.endswith('.jpg')}
maps.update({'bp_' + f: uri('obenseuer/blueprint/' + f, 80) for f in os.listdir(os.path.join(OB, 'blueprint')) if f.endswith('.png')})
maps.update({'bpl_' + f: uri('obenseuer/blueprint/levels/' + f, 80) for f in os.listdir(os.path.join(OB, 'blueprint', 'levels')) if f.endswith('.png')})
store = {'pages': pages, 'olcss': open(os.path.join(OB, 'lib', 'ol.css'), encoding='utf-8').read(),
         'oljs': open(os.path.join(OB, 'lib', 'ol.js'), encoding='utf-8').read(), 'font': uri('obenseuer/fonts/NotoSans-Bold.ttf')}
J = lambda o: json.dumps(o, ensure_ascii=False).replace('</', '<\\/')
html = '''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Obenseuer — Crafting, Tenement &amp; Sourcing</title>
<style>html,body{margin:0;background:#101013;color:#bdb7a7;font:16px system-ui,sans-serif}</style>
</head><body><p style="padding:20px">Loading…</p>
<script>var ICO=''' + J(ico) + ''', MAPDATA=''' + J(maps) + ''';</script>
<script>var __OB={S:''' + J(store) + ''',
  FILES:{"obenseuer-dashboard.html":"en","obenseuer-dashboard-uk.html":"uk","obenseuer-dashboard-fi.html":"fi"},
  go:function(href,hash){ var l=__OB.FILES[href.split("#")[0]]||"en"; try{ localStorage.setItem("ob-lang",l); }catch(e){}
    try{ history.replaceState(null,"",location.pathname+location.search+(hash||"")); }catch(e){ location.hash=hash||""; } location.reload(); }};
window.addEventListener("load",function(){
  var S=__OB.S, lang="en";
  try{ lang=localStorage.getItem("ob-lang")||({uk:"uk",fi:"fi"})[(navigator.language||"").slice(0,2)]||"en"; }catch(e){}
  if(!S.pages[lang]) lang="en";
  var t=S.pages[lang].replace("__OLCSS__",function(){return S.olcss;}).replace("__OLJS__",function(){return S.oljs.replace(/<\/script/g,"<\\/script");}).replace("__FONT__",function(){return S.font;});
  document.open(); document.write(t); document.close();
});
</script>
</body></html>'''
dst = os.path.join(OUT, 'obenseuer-dashboard-standalone.html')
open(dst, 'w', encoding='utf-8').write(html)
for old in ('obenseuer-dashboard-uk-standalone.html', 'obenseuer-dashboard-fi-standalone.html'):
    if os.path.exists(os.path.join(OUT, old)): os.remove(os.path.join(OUT, old))
print(dst, round(len(html.encode('utf-8')) / 1e6, 1), 'MB;', len(ico), 'icons; languages', list(pages))
