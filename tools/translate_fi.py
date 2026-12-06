"""Translate the dashboard interface to Finnish with the free NVIDIA Nemotron route (the uk-mod's llm_uk.py).
Collects: page text segments (i18n_segments.json), data display labels (uk_strings.json "data" keys + uk_extra2.DATA),
and code-level literals (English side of uk_extra*.LITS). Item, recipe, place and person names stay as they are.
Writes fi_strings.json {"ui":{}, "data":{}, "lits":[[en, fi], ...]}; re-run to fill gaps (cached)."""
import json, os, re, sys, importlib.util as U
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'obenseuer', 'uk-mod', 'tools'))
import llm_uk
P = lambda f: os.path.join(HERE, f)
OUT = P('fi_strings.json')

def mod(n):
    s = U.spec_from_file_location(n, P(n + '.py')); m = U.module_from_spec(s); s.loader.exec_module(m); return m
SEG = json.load(open(P('i18n_segments.json'), encoding='utf-8'))
UKS = json.load(open(P('uk_strings.json'), encoding='utf-8'))
EX, EX2 = mod('uk_extra'), mod('uk_extra2')
T = open(P('template.html'), encoding='utf-8').read()
cyr = re.compile('[а-яіїєґА-ЯІЇЄҐ]')
todo = {'ui': sorted({s['text'] for s in SEG}),
        'data': sorted(set(UKS['data']) | set(EX2.DATA)),
        'lits': sorted({a for a, b in EX.LITS + EX2.LITS if not cyr.search(a) and a in T and re.search('[A-Za-z]{3}', a)})}
have = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {'ui': {}, 'data': {}, 'lits': []}
litd = dict(have['lits'])

KEEP = ('Keep unchanged: item, recipe, workstation-free proper names of items, places, shops, traders and people '
        '(e.g. One Stop Shop, Mine Market, O-Market, Emma-Maija, Torsten, Tenement A, Bazaar names, Moca-Cola), '
        'brand names, currency codes OC and RM, units (L, h, kg, %), numbers, HTML tags and entities, ${...} code, '
        '{0}-style placeholders, arrows and symbols.')
SYS_TXT = ('You translate the user interface of a fan-made crafting guide for the Finnish game Obenseuer into natural, concise Finnish. '
           + KEEP + ' Game terms: Tenement = vuokratalo, recipe = resepti, workstation = työpiste, profit = voitto, ingredient = ainesosa, '
           'trader = kauppias, upgrade = parannus, renovation = remontti, crime = rikos, bounty = etsintäpalkkio, scam = huijaus, '
           'bottle = pullo, mash = mäski, brewing = oluenpano, distilling = tislaus. '
           'Return ONLY a JSON object mapping each given key (exactly as given) to its Finnish translation. No English words may remain '
           'except the kept names.')
SYS_LIT = ('You translate the human-visible English text inside small fragments of JavaScript/HTML source code into Finnish, for a '
           'fan-made Obenseuer crafting guide. Change ONLY words a reader sees (text inside string literals and between tags). Keep every '
           'character of code identical: identifiers, operators, ${...} expressions, quotes, backticks, HTML tags and attributes, '
           'object keys before a colon, CSS. ' + KEEP + ' A Ukrainian version of each fragment is given as a hint of what is visible text. '
           'Return ONLY a JSON object mapping each given fragment (exactly as given) to its Finnish fragment.')

TOK = re.compile(r'\$\{[^}]*\}|\{\d+\}|<[^>]+>|&[a-z#0-9]+;|\d+(?:[.,]\d+)?')
ENG = re.compile(r'\b(the|and|with|for|from|your|you|not|each|only|this|that|are|is|of|to|in|or|at|by|when|which|what|how)\b', re.I)
def check(en, fi, lit=False):
    if not isinstance(fi, str) or not fi.strip(): return 'empty'
    if sorted(TOK.findall(en)) != sorted(TOK.findall(fi)): return 'placeholders/numbers/tags changed'
    if lit:
        for q in '"\'`':
            if en.count(q) != fi.count(q): return 'quote count changed'
        code = lambda s: sorted(re.findall(r'[A-Za-z_$][\w$]*(?=\s*[(.=\[:])', re.sub(r'"[^"]*"|`[^`]*`|>[^<]*<', '', s)))
        if code(en) != code(fi): return 'code changed'
        vis = ' '.join(re.findall(r'"([^"]*)"|>([^<]*)<', fi) and [x for t in re.findall(r'"([^"]*)"|>([^<]*)<', fi) for x in t])
    else:
        vis = re.sub(r'<[^>]+>|\$\{[^}]*\}', ' ', fi)
    m = ENG.search(vis)
    if m and fi != en: return 'English word left: ' + m.group(0)
    return None

def run(kind, keys, store, lit=False, batch=30):
    keys = [k for k in keys if k not in store]
    print(kind, 'to do', len(keys), flush=True)
    uk = dict(EX.LITS + EX2.LITS)
    for i in range(0, len(keys), batch):
        chunk = keys[i:i + batch]
        for attempt in range(3):
            if lit: msg = json.dumps({k: {'ukrainian_hint': uk.get(k, '')} for k in chunk}, ensure_ascii=False)
            else: msg = json.dumps({k: '' for k in chunk}, ensure_ascii=False)
            try: res, raw = llm_uk.ask_json(SYS_LIT if lit else SYS_TXT, msg, max_tokens=16000)
            except Exception as e: print('  bad reply', e); continue
            bad = {}
            for k in chunk:
                v = res.get(k)
                if isinstance(v, dict): v = v.get('fi') or v.get('finnish')
                why = check(k, v, lit) if v is not None else 'missing'
                if why: bad[k] = why
                else: store[k] = v
            chunk = list(bad)
            if not chunk: break
            print('  retry', len(chunk), list(bad.items())[:3], flush=True)
        save()
        print(' ', kind, min(i + batch, len(keys)), '/', len(keys), flush=True)

def save():
    have['lits'] = sorted(litd.items())
    json.dump(have, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    run('ui', todo['ui'], have['ui'])
    run('data', todo['data'], have['data'])
    run('lits', todo['lits'], litd, lit=True, batch=15)
    save()
    miss = {k: [x for x in todo[k] if x not in (have[k] if k != 'lits' else litd)] for k in todo}
    print('missing', {k: len(v) for k, v in miss.items()})
    for k, v in miss.items(): print(k, v[:10])
