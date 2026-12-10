"""Build the Finnish dashboard (obenseuer-dashboard-fi.html).
Interface text: fi_strings.json (translate_fi.py, Nemotron) with the game's own Finnish preferred where it has the same text.
Item, recipe and place names stay as the game has them (it ships no Finnish item names, so they stay English).
Needs extracted/strings_en.json and strings_fi.json (export_lang.py)."""
import json, os, re, sys, subprocess
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))   # folder that holds the .html pages
P = lambda f: os.path.join(HERE, f)
subprocess.run([sys.executable, '-I', P('i18n_extract.py'), P('template.html'), P('data2.json'), P('i18n_segments.json')], check=True)
T = open(P('template.html'), encoding='utf-8').read()
SEG = json.load(open(P('i18n_segments.json'), encoding='utf-8'))
D = json.load(open(P('data2.json'), encoding='utf-8'))

# English -> Finnish pairs the game really translates (Items table excluded: its "Finnish" is English)
en = json.load(open(P('extracted/strings_en.json'), encoding='utf-8'))
fi = json.load(open(P('extracted/strings_fi.json'), encoding='utf-8'))
F = {(r['table'], r['id']): r['text'] for r in fi if r['text']}
FI = {}
for r in en:
    if r['table'] == 'Items' or not r['text']: continue
    v = F.get((r['table'], r['id']))
    if v and v != r['text'] and '{' not in r['text']: FI.setdefault(r['text'].strip(), v.strip())
FIL = {k.lower(): v for k, v in FI.items()}
def fi_of(s):
    if s in FI: return FI[s]
    v = FIL.get(s.lower())
    if v is None: return None
    if s.isupper(): return v.upper()
    if s[:1].isupper(): return v[:1].upper() + v[1:]
    return v

FS = json.load(open(P('fi_strings.json'), encoding='utf-8')) if os.path.exists(P('fi_strings.json')) else {'ui': {}, 'data': {}, 'lits': []}
# fi_extra.json: hand-written Finnish for interface text the Nemotron cache does not have yet (the cache wins where both exist)
if os.path.exists(P('fi_extra.json')):
    _ex = json.load(open(P('fi_extra.json'), encoding='utf-8')); _xl = _ex.pop('__lits__', []); FS['data'] = {**_ex.pop('__data__', {}), **FS.get('data', {})}
    FS['feat'] = _ex.pop('__feat__', {}); FS['jobs'] = _ex.pop('__jobs__', {})   # display texts inside data2.json 'feat' (notes, tooltips, labels) and job names
    FS['ui'] = {**_ex, **FS['ui']}
    FS['lits'] = list({**dict(_xl), **dict(FS.get('lits', []))}.items())
def ui_of(x):
    return fi_of(x) or FS['ui'].get(x)

def FI_TWEAKS(FS):
    u = lambda x, d=None: FS['ui'].get(x, d if d is not None else x)
    bought = u('bought from ', 'bought from ').strip().split(' ')[0]
    sold, notsold = 'Sold in shops', 'Not sold in any shop (est. = item value)'
    return [
        ('startsWith("bought")', 'startsWith(' + json.dumps(bought) + ')'),
        ('grp[shopPrice(id)?' + json.dumps(u(sold), ensure_ascii=False) + ':' + json.dumps(u(notsold), ensure_ascii=False) + ']', 'grp[shopPrice(id)?"Sold in shops":"Not sold in any shop (est. = item value)"]'),
        ('Object.entries(grp).map(([g,list])=>`<div class="pgroup"><h3>${g}', 'Object.entries(grp).map(([g,list])=>`<div class="pgroup"><h3>${(' + json.dumps({sold: u(sold), notsold: u(notsold)}, ensure_ascii=False) + ')[g]||g}'),
        ('${g==="All"?"All":GL[g]}<span class="c">', '${g==="All"?' + json.dumps(u('All', 'Kaikki'), ensure_ascii=False) + ':GL[g]}<span class="c">'),
        ('${esc(s==="All"?"All":SECL[s])}<span class="c">', '${esc(s==="All"?' + json.dumps(u('All', 'Kaikki'), ensure_ascii=False) + ':SECL[s])}<span class="c">'),
    ]

# 1) page text by exact spans (same mechanism as build_uk.py)
spans = []; missing = []
for s in SEG:
    tr = ui_of(s['text'])
    if tr is None: missing.append(s['text'])
    if tr is None: continue
    for a, b in s['spans']: spans.append((a, b, tr))
spans.sort(key=lambda x: -x[0])
for a, b, tr in spans:
    if T[a-1:a] == '"' and T[b:b+1] == '"': tr = tr.replace('"', '\\"') if T.rfind('<script>', 0, a) > T.rfind('</script>', 0, a) else tr.replace('"', '&quot;')
    if T[a-1:a] == "'" and T[b:b+1] == "'": tr = tr.replace("'", "\\'")
    T = T[:a] + tr.replace('`', "'") + T[b:]

# 2) language and the EN | УКР | FI switch
_UK = '<a id="langLink%s" href="obenseuer-dashboard-uk.html" title="Українська версія">УКР</a>'
_FI = '<a href="obenseuer-dashboard-fi.html" title="Suomeksi">FI</a>'
_EN = '<a id="langLink%s" href="obenseuer-dashboard.html" title="English version">EN</a>'
for a, b in [('<html lang="en">', '<html lang="fi">'),
             ('<b>EN</b>' + _UK % '' + _FI, _EN % '' + _UK % '' + '<b>FI</b>'),
             ('<b>EN</b>' + _UK % '2' + _FI, _EN % '2' + _UK % '2' + '<b>FI</b>')]:
    if a in T: T = T.replace(a, b)
    else: print('tweak not found:', a[:70])

for a, b in FS['lits']:
    if a in T: T = T.replace(a, b)
for a, b in FI_TWEAKS(FS):
    if a in T: T = T.replace(a, b)
    else: print('fi tweak not found:', a[:70])

# 3) data display fields (same fields build_uk.py translates); game Finnish first
# language-independent copies for logic, saved state and lookups (display fields below get translated)
for r in D['recipes']:
    r['st0'] = r['st']; r['g0'] = r['g']
    if r.get('sk'): r['sk0'] = r['sk']
for r in D['reno']: r['sec0'] = r['sec']
for c in D['rent']: c['bath0'] = c['bath']; c['heat0'] = c['heat']
dt = FS['data']
tr = lambda v: (fi_of(v) or dt.get(v, v)) if isinstance(v, str) else v
for m in D.get('machines', []) + D.get('skills', []): m[1] = tr(m[0])   # display names; m[0] stays the English settings key
for r in D['recipes']:
    r['st'] = tr(r['st']); r['g'] = tr(r['g'])
    if r.get('sk') and r['sk'] != 'None': r['sk'] = tr(r['sk'])
    if r.get('note'): r['note'] = tr(r['note'])
for i in D['items'].values():
    if i.get('loot'): i['loot'] = [(tr(l[:-7]) + ' (' + tr('rare') + ')') if l.endswith(' (rare)') else tr(l) for l in i['loot']]
for t in D['traders']:
    t['loc'] = ' · '.join(tr(x) for x in t['loc'].split(' · '))
    t['cats'] = [tr(c) for c in t.get('cats', [])]
for r in D['reno']:
    r['a'] = tr(r['a']); r['sec'] = tr(r['sec'])
    if r.get('note'): r['note'] = tr(r['note'])
    lv, nmz = r['rk'].split(' - ', 1); r['rk'] = lv + ' - ' + tr(nmz)
    r['dur'] = r['dur'].replace(' h', ' t')
    r['who'] = tr(r['who']) if r.get('who') == 'nobody yet' else r.get('who', '')
for c in D['rent']:
    c['cond'] = [tr(x) for x in c['cond']]; c['size'] = [tr(x) for x in c['size']]; c['bath'] = tr(c['bath']); c['heat'] = tr(c['heat'])

# 3b) display texts of the new tabs inside D['feat'] (hand-written Finnish in fi_extra.json '__feat__' / '__jobs__'); logic keys stay English
FT = FS.get('feat', {}); ft = lambda x: FT.get(x, x) if isinstance(x, str) else x
_w = D['feat']['ask_world']; _m = _w['mood']
for k in _m['rules']: _m['rules'][k] = ft(_m['rules'][k])
_m['bars'] = {ft(k): ft(v) for k, v in _m['bars'].items()}
for a in _m['act']: a[1] = ft(a[1]); a[4] = [[ft(x[0])] + x[1:] for x in a[4]]
_j = _w['jail']
for k in _j['f']: _j['f'][k] = ft(_j['f'][k])
_j['note'] = ft(_j['note'])
for a in _j['act']: a[1] = ft(a[1]); a[3] = [[ft(x[0])] + x[1:] for x in a[3]]
_w['gates']['note'] = ft(_w['gates']['note'])
for k in _w['gates']['rules']: _w['gates']['rules'][k] = ft(_w['gates']['rules'][k])
_t = _w['timed']; _t['notes'] = [ft(x) for x in _t['notes']]; _t['qt'] = [ft(x) for x in _t['qt']]; _t['auction'] = ft(_t['auction'])
_w['sauna']['skill'] = ft(_w['sauna']['skill']); _w['ore']['note'] = ft(_w['ore']['note']); _w['npc']['note'] = ft(_w['npc']['note'])
_w['codes']['note'] = ft(_w['codes']['note'])
for k in _w['codes']['kp']: k[4] = ft(k[4]); k[6] = ft(k[6])
_w['rr']['stolen'] = ft(_w['rr']['stolen'])
for k in _w['rr']['rules']: _w['rr']['rules'][k] = ft(_w['rr']['rules'][k])
for r in _w['gates']['up']:
    if r[3] == 'nobody yet': r[3] = 'ei vielä ketään'
for j in D['feat']['money']['jobs']: j['l'] = FS.get('jobs', {}).get(j['l'], j['l'])

def _nob(o):   # contractor not known yet, inside the feature data
    if isinstance(o, list): return [_nob(x) for x in o]
    if isinstance(o, dict): return {k: _nob(v) for k, v in o.items()}
    return 'ei vielä ketään' if o == 'nobody yet' else o
D['feat'] = _nob(D['feat'])
# 4) assemble like assemble.py
css = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read()
data = json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<' + chr(92) + '/')
GV = D.get('feat', {}).get('version', {}).get('v') or '0.5.19'
T = T.replace('0.5.19', GV)   # game version from the data (FI quest text stays English)
open(os.path.join(ROOT, 'obenseuer-dashboard-fi.html'), 'w', encoding='utf-8').write(T.replace('<!--CREDITS-->', json.load(open(os.path.join(HERE, 'credits.json'), encoding='utf-8'))['fi']).replace('/*CSS*/', css).replace('/*DATA*/', data).replace('/*LOOTN*/', __import__('lootn').lootn()))
used = sorted({s['text'] for s in SEG if fi_of(s['text'])})
print('missing ui', len(missing), missing[:8]); print('ok; game Finnish pairs', len(FI), '| page texts in Finnish', len(used), 'of', len(SEG), '|', used[:40])
