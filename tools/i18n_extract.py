"""Find user-visible English text in template.html with exact spans. Writes [{text, spans:[[start,end],...]}].
Walks the script recursively: strings, template literals and nested ${...} expressions."""
import re, json, sys
sys.setrecursionlimit(10000)
T = open(sys.argv[1], encoding='utf-8').read()
D = json.load(open(sys.argv[2], encoding='utf-8'))
PROTECT = {i['n'] for i in D['items'].values()} | {r['n'] for r in D['recipes']} | {t['n'] for t in D['traders']}
PROTECT |= {'Food', 'Brewing', 'Metalwork', 'Materials', 'Chemistry & paper', 'Electronics', 'Farming', 'All', 'None', 'Valuable', 'Liquid', 'Alcohol'}
BS = chr(92)
segs = {}

def add(text, s, e):
    raw = text
    lead = len(raw) - len(raw.lstrip()); trail = len(raw) - len(raw.rstrip())
    text = raw.strip(); s += lead; e -= trail
    if not text or not re.search(r'[A-Za-z]{2,}', text): return
    if text in PROTECT: return
    if '="' in text or (re.match(r'^/?[a-z][a-z0-9]*(\s|$)', text) and (len(text.split()) == 1 or '=' in text)): return
    if re.search(r'(=>|\bfunction\b|\bconst\b|\breturn\b|;\s*$|\$\{|\bvar\(|https?:|\.png|\.jpg|^#|^[.#]?[a-z]+[A-Z][A-Za-z]*$|^[a-z_\-]+$|^[a-z]+\.[a-z]+|\bpx\b|system-ui)', text): return
    if re.search(r'(\|\||&&|===|\?\s|\bMath\.|\bfmt\(|\bIT\[|\.n\b|\bst\.)', text): return
    if re.fullmatch(r'[A-Za-z0-9_\-]+', text) and not re.match(r'^[A-Z][a-z]', text): return
    segs.setdefault(text, []).append([s, e])

sc = T.index('<script>'); se = T.index('</script>', sc)
sty = (T.index('<style>'), T.index('</style>'))
for a, b in [(0, sc), (se, len(T))]:
    for m in re.finditer(r'>([^<>]+)<', T[a:b]):
        s = a + m.start(1); e = a + m.end(1)
        if sty[0] <= s <= sty[1]: continue
        add(T[s:e], s, e)
    for m in re.finditer(r'(?:placeholder|title|aria-label)="([^"]+)"', T[a:b]):
        add(m.group(1), a + m.start(1), a + m.end(1))

js = T[sc:se]; off = sc; n = len(js)
COMPARE = re.compile(r'(===|!==|==|startsWith\(|endsWith\(|includes\(|itemByName\(|replace\(|indexOf\(|fp\(|\[|case |getElementById\(|querySelector|\$\(|closest\(|dataset|localStorage|setItem|getItem|addEventListener|\.has\(|\.find\(|\.get\()\s*$')

def text_chunks(s, base):
    for m in re.finditer(r'([^<>]+)', s):
        part = m.group(1); ps = base + m.start(1)
        add(part, ps, ps + len(part))

def handle_string(i):
    q = js[i]; j = i + 1
    while j < n and js[j] != q:
        j += 2 if js[j] == BS else 1
    lit = js[i + 1:j]
    before = js[max(0, i - 40):i]; after = js[j + 1:j + 4]
    display_call = re.search(r'(tile|card|box|label|title|placeholder)\($', before.replace(' ', ''))
    if display_call or (not COMPARE.search(before) and not after.startswith(']') and not re.search(r'[:,{]\s*$', before)):
        if '<' in lit: text_chunks(lit, off + i + 1)
        elif re.search(r'[a-z] [a-z]|^[A-Z][a-z]+[ :]|[.!?]$|^[A-Z][a-z]+$', lit): add(lit, off + i + 1, off + j)
    elif re.search(r'\b(l|t|d|n|title|label|how|where|b|k):\s*$', before) and ' ' in lit:
        add(lit, off + i + 1, off + j)
    return j + 1

def scan_code(i, stop):
    depth = 0
    while i < n:
        c = js[i]
        if c == '/' and i + 1 < n and js[i + 1] == '/':
            j = js.find('\n', i); i = n if j < 0 else j; continue
        if c == '/' and i + 1 < n and js[i + 1] == '*':
            j = js.find('*/', i + 2); i = n if j < 0 else j + 2; continue
        if c in '"\'':
            i = handle_string(i); continue
        if c == '`':
            i = scan_template(i); continue
        if stop:
            if c in '{(': depth += 1
            elif c == ')': depth -= 1
            elif c == '}':
                if depth == 0: return i + 1
                depth -= 1
        i += 1
    return i

def scan_template(i):
    j = i + 1; start = j
    while j < n and js[j] != '`':
        if js[j] == BS: j += 2; continue
        if js[j] == '$' and j + 1 < n and js[j + 1] == '{':
            text_chunks(js[start:j], off + start)
            j = scan_code(j + 2, True); start = j; continue
        j += 1
    text_chunks(js[start:j], off + start)
    return j + 1

scan_code(0, False)
out = [{'text': k, 'spans': v} for k, v in sorted(segs.items(), key=lambda x: x[1][0][0])]
json.dump(out, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(out), 'segments,', sum(len(x['spans']) for x in out), 'spans')
