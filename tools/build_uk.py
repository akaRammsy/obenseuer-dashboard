"""Build the Ukrainian dashboard: obenseuer-dashboard-uk.html (same data, icons and maps as the English page)."""
import json, re, os, sys
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))   # folder that holds the .html pages
P = lambda f: os.path.join(HERE, f)
import subprocess
subprocess.run([sys.executable, '-I', P('i18n_extract.py'), P('template.html'), P('data2.json'), P('i18n_segments.json')], check=True)   # spans must match the current template
T = open(P('template.html'), encoding='utf-8').read()
SEG = json.load(open(P('i18n_segments.json'), encoding='utf-8'))
UK = json.load(open(P('uk_strings.json'), encoding='utf-8'))
D = json.load(open(P('data2.json'), encoding='utf-8'))
NAMES = {}
for cand in [os.path.join(HERE, 'names_uk.json'), os.path.join(ROOT, 'obenseuer', 'uk-mod', 'names_uk.json')]:
    if os.path.exists(cand):
        NAMES = json.load(open(cand, encoding='utf-8')); break

# 1) UI text by exact spans (from the end so offsets stay valid)
import importlib.util as _u
_sp=_u.spec_from_file_location('uk_extra', P('uk_extra.py')); EX=_u.module_from_spec(_sp); _sp.loader.exec_module(EX)
ui = dict(UK['ui']); ui.update(EX.UI)
_sp2=_u.spec_from_file_location('uk_extra2', P('uk_extra2.py')); EX2=_u.module_from_spec(_sp2); _sp2.loader.exec_module(EX2)
ui.update(getattr(EX2,'UI',{}))
_sp3=_u.spec_from_file_location('uk_extra3', P('uk_extra3.py')); _EX3=_u.module_from_spec(_sp3); _sp3.loader.exec_module(_EX3); ui.update(getattr(_EX3,'UI',{}))
_sp4=_u.spec_from_file_location('uk_extra4', P('uk_extra4.py')); EX4=_u.module_from_spec(_sp4); _sp4.loader.exec_module(EX4); ui.update(EX4.UI); spans = []
missing = []
for s in SEG:
    tr = ui.get(s['text'])
    if tr is None: missing.append(s['text']); continue
    for a, b in s['spans']: spans.append((a, b, tr))
spans.sort(key=lambda x: -x[0])
for a, b, tr in spans:
    src = T[a:b]
    # the span covers the stripped text; keep any escaping style of the source context
    if T[a-1:a] == '"' and T[b:b+1] == '"': tr = tr.replace('"', '\\"') if T.rfind('<script>', 0, a) > T.rfind('</script>', 0, a) else tr.replace('"', '&quot;')
    if T[a-1:a] == "'" and T[b:b+1] == "'": tr = tr.replace("'", "\\'")
    if '`' in tr: tr = tr.replace('`', "'")
    T = T[:a] + tr + T[b:]

# 2) small code-level display tweaks (labels built from keys)
tweaks = [
    ('<html lang="en">', '<html lang="uk">'),
    ('startsWith("bought")', 'startsWith("куплено")'),
    ('grp[shopPrice(id)?"Продається в магазинах":"Not sold in any shop (est. = item value)"]', 'grp[shopPrice(id)?"Sold in shops":"Not sold in any shop (est. = item value)"]'),
    ('Object.entries(grp).map(([g,list])=>`<div class="pgroup"><h3>${g}', 'Object.entries(grp).map(([g,list])=>`<div class="pgroup"><h3>${({"Sold in shops":"Продається в магазинах","Not sold in any shop (est. = item value)":"Не продається в жодному магазині (оцінка = вартість предмета)"})[g]||g}'),
    ('card(A.n+"с на день"', 'card({cat:"Котів",chicken:"Курей",rat:"Щурів"}[faAn]+" на день"'),
    ('card("Вартість за "+A.n.toLowerCase()', 'card("Вартість: "+{cat:"кіт",chicken:"курка",rat:"щур"}[faAn]'),
    ('<option value="cat">Cat</option><option value="chicken">Курка</option><option value="rat">Rat</option>', '<option value="cat">Кіт</option><option value="chicken">Курка</option><option value="rat">Щур</option>'),
    ('${g==="All"?"All":GL[g]}<span class="c">', '${g==="All"?"Усі":GL[g]}<span class="c">'),
    ('${esc(s==="All"?"All":SECL[s])}<span class="c">', '${esc(s==="All"?"Усі":SECL[s])}<span class="c">'),
]
_sp2=_u.spec_from_file_location('uk_extra2', P('uk_extra2.py')); EX2=_u.module_from_spec(_sp2); _sp2.loader.exec_module(EX2)
_sp3=_u.spec_from_file_location('uk_extra3', P('uk_extra3.py')); EX3=_u.module_from_spec(_sp3); _sp3.loader.exec_module(EX3)
tweaks += EX.LITS + EX2.LITS + EX3.LITS + EX4.LITS
for a, b in tweaks:
    if a in T: T = T.replace(a, b)
    else: print('tweak not found:', a[:60])
for _pat, _rep in getattr(EX4, 'REGEX', []): T = re.sub(_pat, _rep, T)   # unit suffixes after ${...}

# 3) data display fields
# language-independent copies for logic, saved state and lookups (display fields below get translated)
for r in D['recipes']:
    r['st0'] = r['st']; r['g0'] = r['g']
    if r.get('sk'): r['sk0'] = r['sk']
for r in D['reno']: r['sec0'] = r['sec']
for c in D['rent']: c['bath0'] = c['bath']; c['heat0'] = c['heat']
dt = dict(UK['data']); dt.update(EX2.DATA); dt.update(EX4.DATA)
tr = lambda v: dt.get(v, v) if isinstance(v, str) else v
for m in D.get('machines', []) + D.get('skills', []): m[1] = tr(m[0])   # display names; m[0] stays the English settings key
for r in D['recipes']:
    r['st'] = tr(r['st']); r['g'] = tr(r['g'])
    if r.get('sk'): r['sk'] = tr(r['sk'])
    if r.get('note'): r['note'] = tr(r['note'])
    if r['n'] in NAMES: r['nd'] = NAMES[r['n']]
    elif r['n'].startswith('Grow '):   # farm recipes built from the game's plant data: "Grow X (replant Y)" / "Grow X (Y)"
        m_ = re.match(r'Grow (.+?)(?: \((replant )?(.+)\))?$', r['n'])
        x_, rp_, y_ = m_.group(1), m_.group(2), m_.group(3)
        r['nd'] = 'Виростити: ' + NAMES.get(x_, x_) + ((' (' + ('пересадити ' if rp_ else '') + NAMES.get(y_, y_) + ')') if y_ else '')
for i in D['items'].values():
    if i['n'] in NAMES: i['nd'] = NAMES[i['n']]
# names of items that are only in the feature data (survival / skills / money 'nn' maps)
_NL = {k.lower(): v for k, v in NAMES.items()}
for _f in D.get('feat', {}).values():
    if isinstance(_f, dict) and isinstance(_f.get('nn'), dict):
        for _k, _v in _f['nn'].items(): _f['nn'][_k] = NAMES.get(_v) or _NL.get(_v.lower(), _v)
    if i.get('loot'): i['loot'] = [(tr(l[:-7]) + ' (' + tr('rare') + ')') if l.endswith(' (rare)') else tr(l) for l in i['loot']]
for t in D['traders']:
    t['loc'] = ' · '.join(tr(x) for x in t['loc'].split(' · '))
    t['cats'] = [tr(c) for c in t.get('cats', [])]
for r in D['reno']:
    r['a'] = tr(r['a']); r['sec'] = tr(r['sec'])
    if r.get('note'): r['note'] = tr(r['note'])
    lv, nmz = r['rk'].split(' - ', 1); r['rk'] = lv + ' - ' + tr(nmz)
    r['dur'] = r['dur'].replace(' h', ' год')
    r['who'] = tr(r['who']) if r.get('who') == 'nobody yet' else r.get('who', '')
for c in D['rent']:
    c['cond'] = [tr(x) for x in c['cond']]; c['size'] = [tr(x) for x in c['size']]; c['bath'] = tr(c['bath']); c['heat'] = tr(c['heat'])

# 3b) display-only names for traders, shops, map labels and bottle containers.
#     English stays as the internal key; uN() translates at render time.
#     Sources: names_uk.json, then the mod's uk.json "exact" table (in-game wording).
EXACT = {}
_ukj = os.path.join(ROOT, 'obenseuer', 'uk-mod', 'uk.json')
if os.path.exists(_ukj):
    EXACT = json.load(open(_ukj, encoding='utf-8')).get('exact', {})
_ukn_file = os.path.join(HERE, 'uk_display_names.json')
_pieces = set()
def _split(s):
    for p in re.split(r' · |, |: | — ', s):   # whole names with a bracket part, e.g. "Bag of Green Mushrooms (High Potency)"
        if p.strip(): _pieces.add(p.strip())
    for p in re.split(r' · |, |: | — | \(|\)', s):
        p = p.strip()
        if p: _pieces.add(p)
    _pieces.add(s)
for t in D['traders']:
    _split(t['n']); _split(t['loc'])
for _m in D.get('machines', []):   # machine names in the recipe chips and the Machines dialog
    for _e in _m[2]: _split(_e[0])
for _p in D.get('feat',{}).get('ask_econ',{}).get('pl',{}).get('plants',[]): _split(_p[0])   # planter names in the Money per-day table
for s in re.findall(r'"([A-Z][^"\n]{2,60})"', T): _split(s)
UKN = {}
# place names the game's Ukrainian files do not cover (used only when nothing else translates them)
PLACE_UK = {'Tenement': 'Житловий район', 'Police and Jail': 'Поліція та в’язниця', 'Clock Tower': 'Годинникова вежа',
            'Chamber of Commerce': 'Торгова палата', 'Residential district': 'Житловий район', 'Bazaar streets': 'Вулиці Базару', 'Mines': 'Шахти', 'Mine': 'Шахта', 'Deekula Mine Entrance': 'Вхід до шахти Deekula'}
for p in _pieces:
    v = NAMES.get(p) or EXACT.get(p)
    if v and v != p: UKN[p] = v
for k, v in PLACE_UK.items(): UKN.setdefault(k, v)
def _nob(o):   # contractor not known yet, inside the feature data
    if isinstance(o, list): return [_nob(x) for x in o]
    if isinstance(o, dict): return {k: _nob(v) for k, v in o.items()}
    return 'поки ніхто' if o == 'nobody yet' else o
D['feat'] = _nob(D['feat'])
if EXACT: json.dump(UKN, open(_ukn_file, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
elif os.path.exists(_ukn_file): UKN = json.load(open(_ukn_file, encoding='utf-8'))
ukn_js = 'const UKN=' + json.dumps(UKN, ensure_ascii=False, separators=(',', ':')) + ';\n' + r'''const uN=s=>{ if(typeof s!=="string") return s; if(UKN[s]) return UKN[s]; let m;
  if((m=/^Vending: (.*)$/.exec(s))) return "Автомат: "+m[1].split(", ").map(uN).join(", ");
  if(s.includes(" · ")) return s.split(" · ").map(uN).join(" · ");
  if((m=/^([^:]+): (.*)$/.exec(s))) return uN(m[1])+": "+uN(m[2]);
  if((m=/^(.*) \(([^()]*)\)$/.exec(s))) return uN(m[1])+" ("+uN(m[2])+")";
  return s; };
'''
name_tweaks = [
    ('const nm = id =>', ukn_js + 'const nm = id =>'),
    ('${esc(c.n)}${best', '${esc(uN(c.n))}${best'),
    ('<b>${esc(t.n)}</b></td><td>${esc(t.loc)}', '<b>${esc(uN(t.n))}</b></td><td>${esc(uN(t.loc))}'),
    ('${TR[k].n} — ${lab}', '${uN(TR[k].n)} — ${uN(lab)}'),
    ('(offmap[TR[k].n] ||= {where:TR[k].loc', '(offmap[uN(TR[k].n)] ||= {where:uN(TR[k].loc)'),
    ('${esc(c.n)} (${c.cap}', '${esc(uN(c.n))} (${c.cap}'),
]
for a, b in name_tweaks:
    if a in T: T = T.replace(a, b)
    else: print('name tweak not found:', a[:60])
T = T.replace('esc(TR[k].n)', 'esc(uN(TR[k].n))')
# trader names shown in many places: translate in the data, keep English (ne) for the map lookup
def uN(s):
    if s in UKN: return UKN[s]
    m = re.match(r'^Vending: (.*)$', s)
    if m: return 'Автомат: ' + ', '.join(uN(x) for x in m.group(1).split(', '))
    if ' · ' in s: return ' · '.join(uN(x) for x in s.split(' · '))
    m = re.match(r'^([^:]+): (.*)$', s)
    if m: return uN(m.group(1)) + ': ' + uN(m.group(2))
    m = re.match(r'^(.*) \(([^()]*)\)$', s)
    if m: return uN(m.group(1)) + ' (' + uN(m.group(2)) + ')'
    m = re.match(r'^(.*?) (\d+)$', s)
    if m and m.group(1) in UKN: return UKN[m.group(1)] + ' ' + m.group(2)
    return s
for t in D['traders']:
    t['ne'] = t['n']; t['n'] = uN(t['n']); t['loc'] = uN(t['loc'])
for r in D['reno']:
    if r.get('who'): r['who'] = uN(r['who'])
# where-to-learn place labels (scene names): main areas in Ukrainian, building names via uN()
_PL = {'Tenement A': 'Будинок A', 'Tenement B (Passmore)': 'Будинок B (Пассмор)', 'Mines': 'Шахти', 'Bazaar streets': 'Вулиці Базару',
       'Residential market square': 'Ринкова площа', 'One Stop Shop': 'One Stop Shop', 'Gatehouse jail': 'В’язниця Gatehouse'}
def _pl(x):
    if x in _PL: return _PL[x]
    for a_, b_ in (('Bazaar: ', 'Базар: '), ('Mines: ', 'Шахти: ')):
        if x.startswith(a_): return b_ + uN(x[len(a_):])
    return uN(x)
for _v in D.get('learn', {}).values():
    for _e in _v:
        if _e[0] in ('note', 'book'): _e[1] = _pl(_e[1])
for a, b in [('MAPLOC[TR[k].n]', 'MAPLOC[TR[k].ne||TR[k].n]')]:
    if a in T: T = T.replace(a, b)
    else: print('name tweak not found:', a)
print('display names (UKN):', len(UKN))

# 3c) display strings inside data2.json 'feat' (rules text, job and activity labels, status bar names); canonical keys stay English
EX4.fix_feat(D, uN, EX4.FEAT)
if os.path.exists(P('changelog.json')): D['changelog'] = json.load(open(P('changelog.json'), encoding='utf-8'))   # picks up the uk array without rebuilding data2.json

# 4) assemble like assemble.py
css = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read()
data = json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<' + chr(92) + '/')
GV = D.get('feat', {}).get('version', {}).get('v') or '0.5.19'
T = T.replace('0.5.19', GV).replace('const QUK = false;', 'const QUK = true;')   # game version from the data; Ukrainian quest text from the game
out = T.replace('<!--CREDITS-->', json.load(open(os.path.join(HERE, 'credits.json'), encoding='utf-8'))['uk']).replace('/*CSS*/', css).replace('/*DATA*/', data).replace('/*LOOTN*/', __import__('lootn').lootn())
open(os.path.join(ROOT, 'obenseuer-dashboard-uk.html'), 'w', encoding='utf-8').write(out)
print('ok; ui spans', len(spans), 'missing ui', len(missing), 'names', len(NAMES), 'items with uk name', sum(1 for i in D['items'].values() if 'nd' in i))
if missing: print('missing sample', missing[:40])
