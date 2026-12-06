"""Economy / "ask" features for the Obenseuer dashboard -> extracted/feat_ask_econ.json (game folder is only read).
Sections: ore (N07), traders (N09), planters (N10, N27), containers (N25), distill (N26), laundering (N29), sources (N02), money_methods (N05).
Run: venv_unity\\Scripts\\python -I feat_ask_econ.py [GAME_DATA_DIR] [OUT_JSON]      (about 3-5 minutes: scans resources/sharedassets and all level files)
Inputs: gamedata\\*.json (Items, Recipes, StorageSpawnCategory), extracted\\{traders,market_stock,grow,machines,machine_sources,res,scan_levels,
feat_survival,feat_home,feat_money}.json, Assembly-CSharp.dll IL (ildump.exe), prefab MonoBehaviours (UnityPy, cut-typetree trick).
Marking: everything under a key "derived" / "*_derived" / flagged derived=true was worked out from IL by hand-read formulas (see 'il' field for the method);
plain values are read straight from the game files. No forum numbers are used. Prices are at difficulty price multiplier x1 (Item.BaseValue)."""
import os, sys, re, json, struct, subprocess, collections, glob
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1] if len(sys.argv) > 1 else r'C:\Program Files (x86)\Steam\steamapps\common\Obenseuer\Obenseuer_Data'
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'extracted', 'feat_ask_econ.json')
X = os.path.join(HERE, 'extracted'); GD = os.path.join(HERE, '..', 'gamedata')
DLL = os.path.join(D, 'Managed', 'Assembly-CSharp.dll')
ILDUMP = os.path.normpath(os.path.join(HERE, '..', 'uk-mod', 'tools', 'ildump.exe'))


def L(p):
    b = open(p, 'rb').read()
    for e in ('utf-16', 'utf-8-sig'):
        try: return json.loads(b.decode(e).lstrip('\ufeff'))
        except Exception: pass
    raise ValueError(p)


def J(name): return json.load(open(os.path.join(X, name + '.json'), encoding='utf-8'))


# ---------------------------------------------------------------- IL helpers
_ilc = {}
def il(type_sub, meth=None):
    k = (type_sub, meth)
    if k not in _ilc:
        a = [ILDUMP, DLL, type_sub] + ([meth] if meth else [])
        _ilc[k] = subprocess.run(a, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout.split('\n')
    return _ilc[k]


def method_body(lines, header_sub):
    out, on = [], False
    for l in lines:
        if l.startswith('  M '): on = header_sub in l
        elif l.startswith('TYPE '): on = False
        elif on: out.append(re.sub(r'^\s*IL_[0-9a-f]+: ', '', l))
    return out


def enum_of(type_name):
    """enum member names in declaration order (value = index) from the IL dump"""
    names, on = [], False
    for l in il(type_name):
        if l.startswith('TYPE '): on = l.split(' ')[1] == type_name
        elif on and l.startswith('  F ') and 'value__' not in l: names.append(l.split(' ')[-1])
    return names


def consts(lines):
    res = []
    for l in lines:
        m = re.match(r'ldc\.r4 (\S+)', l)
        if m:
            try: res.append(float(m.group(1)))
            except ValueError: pass
            continue
        m = re.match(r'ldc\.i4(?:\.s)? (-?\d+)', l)
        if m: res.append(int(m.group(1))); continue
        m = re.match(r'ldc\.i4\.(\d)$', l)
        if m: res.append(int(m.group(1)))
        elif l == 'ldc.i4.m1': res.append(-1)
    return res


ITEMS = {i['ID']: i for i in L(os.path.join(GD, 'Items.json'))}
RECIPES = L(os.path.join(GD, 'Recipes.json'))['Recipes']
SPAWN = {s['Name']: s for s in L(os.path.join(GD, 'StorageSpawnCategory.json'))['$content'] if s['Name']}
TRAD = J('traders'); MSTOCK = J('market_stock'); GROW = J('grow'); MACH = J('machines'); MSRC = J('machine_sources')
RES = J('res'); SCAN = J('scan_levels')['out']; SURV = J('feat_survival'); HOME = J('feat_home'); LV10 = J('level10')


def lst(x): return x if isinstance(x, list) else []


def title(i): return ITEMS[i]['Title'] if i in ITEMS else '?%s' % i
def cats(i): return ITEMS[i]['Categories'] if i in ITEMS else []
def metas(i, t): return [m for m in (ITEMS[i].get('Meta') or []) if m.get('$type', '').endswith(t)] if i in ITEMS else []
def val(i): return ITEMS[i]['BaseValue'] if i in ITEMS else None
def rd(x, n=4): return round(x, n) if isinstance(x, float) else x


RT = enum_of('RecipeType'); SK = enum_of('PlayerStats/PlayerSkillType'); SPT = enum_of('SpawnSettings/SpawnTime')
PRICEMODE = enum_of('Trade/PriceMode'); DM = enum_of('DefaultMultiplier')
print('enums', len(RT), len(SK), SPT, PRICEMODE, len(DM))

# ================================================================ UnityPy scans
gen = TypeTreeGenerator('6000.0.77f1'); gen.load_local_dll_folder(os.path.join(D, 'Managed'))
CUT = {}
def cut_nodes(cls, upto='Recipes'):
    if cls not in CUT:
        n = gen.get_nodes_up('Assembly-CSharp', cls); names = [c.m_Name for c in n.m_Children]
        n.m_Children = n.m_Children[:names.index(upto) + 1]; CUT[cls] = n
    return CUT[cls]


def strlist(raw, pos):
    n = struct.unpack_from('<i', raw, pos)[0]
    if n < 0 or n > 200: return None
    pos += 4; res = []
    for _ in range(n):
        ln = struct.unpack_from('<i', raw, pos)[0]
        if ln < 0 or ln > 100: return None
        s = raw[pos + 4:pos + 4 + ln]
        if not all(32 <= b < 127 for b in s): return None
        res.append(s.decode()); pos += 4 + ln; pos = (pos + 3) & ~3
    return res, pos


def dishwasher_tail(raw):
    """tail of the Dishwasher MonoBehaviour: lists, processTimePerOC, difficultyPerOC, min/max process time, washingpowder ItemReference
    (the PowerSource typetree drifts, so the fixed-size tail is located by pattern from the end of the raw data)"""
    end = len(raw)
    for p in range(end - 400, end - 24):
        try:
            f1, f2, i1, i2, ln = struct.unpack_from('<ffiii', raw, p)
            if not (0 < f1 < 1e6 and 0 <= f2 < 10 and 0 <= i1 <= i2 < 10 ** 8 and 0 < ln < 64): continue
            s = raw[p + 20:p + 20 + ln]
            if not all(32 <= b < 127 for b in s): continue
            pos = (p + 20 + ln + 3) & ~3
            if struct.unpack_from('<i', raw, pos)[0] != 0 or pos + 8 != end: continue
            wid = struct.unpack_from('<i', raw, pos + 4)[0]
            for st in range(max(0, p - 600), p - 3):
                a = strlist(raw, st)
                if not a: continue
                b = strlist(raw, a[1])
                if b and b[1] == p:
                    return dict(categoryWhitelist=a[0], categoryBlacklist=b[0], processTimePerOC=rd(f1), difficultyPerOC=rd(f2), minProcesstime=i1,
                                maxProcesstime=i2, washingpowder=s.decode(), washingpowderId=wid)
        except struct.error:
            continue
    return None


files = [os.path.join(D, 'resources.assets')] + sorted(glob.glob(os.path.join(D, 'sharedassets*.assets')), key=lambda f: int(re.findall(r'\d+', os.path.basename(f))[0]))
CLS_WANT = {'grow', 'GrowSpoil', 'Growing', 'Dishwasher', 'LiquidStorage', 'manufacturing', 'manufacturingProcess', 'GrowingSpot'}
plants_raw, planters, dish, tanks, mach_tanks = {}, [], [], [], []
for f in files:
    env = UnityPy.load(f); objs = {o.path_id: o for o in env.objects}; cc = {}
    want = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour': continue
        try:
            mb = o.read(check_read=False); key = mb.m_Script.m_PathID
            if key not in cc: cc[key] = mb.m_Script.read().m_ClassName
            if cc[key] in CLS_WANT: want.append((o, cc[key], mb))
        except Exception: continue
    if not want: continue

    def root_go(go_id):
        for _ in range(50):
            go = objs[go_id].read(check_read=False); tr = None
            for c in go.m_Component:
                p = c.component if hasattr(c, 'component') else c[1] if isinstance(c, (list, tuple)) else c
                if p.m_PathID in objs and objs[p.m_PathID].type.name in ('Transform', 'RectTransform'): tr = objs[p.m_PathID].read(check_read=False); break
            if not tr or not tr.m_Father or not tr.m_Father.m_PathID: return go_id
            go_id = tr.m_Father.read().m_GameObject.m_PathID
        return go_id

    spoil = {}
    byroot = collections.defaultdict(lambda: {'mach': [], 'tank': [], 'spots': 0})
    for o, cls, mb in want:
        fn = os.path.basename(f)
        try:
            if cls == 'GrowSpoil':
                env.typetree_generator = gen; t = o.read_typetree(); env.typetree_generator = None
                spoil[o.path_id] = {k: t[k] for k in ('spoilTime', 'spoilTimeVariation', 'startManually', 'stopVisibleGrowItems')}
            elif cls in ('manufacturing', 'manufacturingProcess', 'Growing', 'Dishwasher'):
                t = o.read_typetree(nodes=cut_nodes(cls), check_read=False)
                rg = root_go(mb.m_GameObject.m_PathID)
                rec = {'cls': cls, 'file': fn, 'name': t['ManuName'].strip(), 'q': rd(t['EquipmentQuality'], 2), 'types': [RT[x] if 0 <= x < len(RT) else x for x in t['Recipes']],
                       'skillGainFactor': None, 'go': mb.m_GameObject.read().m_Name}
                if cls == 'Dishwasher':
                    tail = dishwasher_tail(o.get_raw_data()); rec['tail'] = tail; dish.append(rec)
                if cls == 'Growing': planters.append(rec)
                byroot[rg]['mach'].append(rec)
            elif cls == 'GrowingSpot':
                byroot[root_go(mb.m_GameObject.m_PathID)]['spots'] += 1
            elif cls == 'LiquidStorage':
                env.typetree_generator = gen; t = o.read_typetree(); env.typetree_generator = None
                rg = root_go(mb.m_GameObject.m_PathID)
                rec = {'file': fn, 'title': t['title'], 'capacity': t['Capacity'], 'fillSpeed': t['FillingSpeed'], 'unfillSpeed': t['UnfillingSpeed'],
                       'liquid': (t['Liquid'] or {}).get('name') or None, 'refrigeration': t['StorageRefigeration'], 'go': mb.m_GameObject.read().m_Name}
                tanks.append(rec); byroot[rg]['tank'].append(rec)
            elif cls == 'grow':
                env.typetree_generator = gen; t = o.read_typetree(); env.typetree_generator = None
                rec = {k: t[k] for k in ('title', 'FullGrownAge', 'FullGrownAgeVariation', 'TimeResolution', 'GrowOnlyDuringDay', 'failChance', 'skillFactor', 'disableRandomRotation')}
                rec['relevantSkill'] = SK[t['relevantSkill']] if 0 <= t['relevantSkill'] < len(SK) else t['relevantSkill']
                rec['grown'] = [[x['item']['name'], x['item']['ID'], x['amount']['x'], x['amount']['y']] for x in t['grownItems'] if x['item']['ID']]
                rec['uproot'] = [[x['item']['name'], x['item']['ID'], x['amount']['x'], x['amount']['y']] for x in t['uprootItems'] if x['item']['ID']]
                rec['seed'] = t['seedItem']['item']['name'] or None
                rec['nextGrowStageItem'] = (t['nextGrowStageItem'] or {}).get('name') or None
                rec['stages'] = len(t['growthStages'])
                rec['_spoil'] = t['growSpoil']['m_PathID']; rec['_file'] = fn
                plants_raw.setdefault((fn, o.path_id), rec)
        except Exception as e:
            print('  skip', fn, cls, str(e)[:60])
        finally:
            env.typetree_generator = None
    for rec in plants_raw.values():
        if rec.get('_file') == os.path.basename(f) and rec['_spoil'] in spoil: rec['spoil'] = spoil[rec['_spoil']]
    for rg, v in byroot.items():
        gm = [m for m in v['mach'] if m['cls'] == 'Growing']
        if len(v['mach']) == 1 and gm: gm[0]['slots'] = v['spots']
        if len(v['mach']) == 1 and v['tank']:
            for m in v['mach']:
                mach_tanks.append({'machine': m['name'], 'q': m['q'], 'types': m['types'], 'tanks': [{'title': t['title'], 'capacity': t['capacity'], 'liquid': t['liquid']} for t in v['tank']], 'file': m['file']})
    print(os.path.basename(f), 'plants', len(plants_raw), 'planters', len(planters), 'dish', len(dish), 'tanks', len(tanks), flush=True)

# ---- level scan: FurnitureShop (shop cash + restock), TimeOfDayAzure (real minutes per game day)
fshops, tod = [], []
lv = sorted(glob.glob(os.path.join(D, 'level[0-9]*')), key=lambda f: int(re.findall(r'\d+', os.path.basename(f))[0]))
lv = [f for f in lv if re.fullmatch(r'level\d+', os.path.basename(f))]
b = open(os.path.join(D, 'StreamingAssets', 'LevelNames', 'LevelNames.bytes'), 'rb').read()
n = struct.unpack_from('<i', b, 0)[0]; p = 4; LVN = []
for _ in range(n):
    ln = b[p]; p += 1; LVN.append(b[p:p + ln].decode('utf-8', 'replace')); p += ln
for f in lv:
    env = UnityPy.load(f); cc = {}; fn = os.path.basename(f); idx = int(fn[5:])
    for o in env.objects:
        if o.type.name != 'MonoBehaviour': continue
        try:
            mb = o.read(check_read=False); key = mb.m_Script.m_PathID
            if key not in cc: cc[key] = mb.m_Script.read().m_ClassName
            cls = cc[key]
            if cls not in ('FurnitureShop', 'TimeOfDayAzure'): continue
            sc = mb.m_Script.read(); nodes = gen.get_nodes_up(sc.m_AssemblyName, cls)
            if cls == 'FurnitureShop':
                names = [c.m_Name for c in nodes.m_Children]
                nodes.m_Children = nodes.m_Children[:names.index('maxRestockingTime') + 1]
            t = o.read_typetree(nodes, check_read=False)
            go = mb.m_GameObject.read().m_Name
            if cls == 'FurnitureShop':
                fshops.append({'level': fn, 'scene': LVN[idx] if idx < len(LVN) else fn, 'go': go, 'title': t.get('title'),
                               **{k: t[k] for k in ('shopMoneyOcAmountMin', 'shopMoneyOcAmountMax', 'shopMoneyRmAmountMin', 'shopMoneyRmAmountMax', 'sellPercent', 'buyPercent',
                                                    'restockEveryDay', 'minRestockingTime', 'maxRestockingTime')}})
            else:
                tod.append({'level': fn, 'dayLenghtInMinutes': t['dayLenghtInMinutes'], 'timeSpeedOverrideFactor': t['timeSpeedOverrideFactor']})
        except Exception:
            continue
print('furniture shops', len(fshops), 'time objects', len(tod), flush=True)

# ================================================================ common: machines by recipe type
MBYT = collections.defaultdict(list)
for m in MACH:
    for t in m['types']:
        if 0 <= t < len(RT): MBYT[RT[t]].append({'name': m['name'], 'q': m['q'], 'buy': m['buy']})
# planters/dishwashers are not in machines.json (different classes): add
for m in planters + dish:
    for t in m['types']:
        MBYT[t].append({'name': m['name'], 'q': m['q'], 'buy': []})
for t in MBYT:
    seen, u = set(), []
    for m in MBYT[t]:
        k = (m['name'], m['q'])
        if k not in seen: seen.add(k); u.append(m)
    MBYT[t] = u


def lines(lst_): return [[e['Key']['ID'], e['Value']] for e in lst(lst_)]


def group_members(gid):
    g = metas(gid, 'ItemGroupData')
    return [[x['item']['ID'], x['groupItemTag'], x['craftingValues']['failFactor']] for x in g[0]['itemGroup']] if g else []


def recipe_row(r, with_value=True):
    ins, outs, fo = lines(r['input']), lines(r['output']), lines(r['outputFail'])
    row = {'id': r['ID'], 'name': r['Name'], 'type': r['Type'], 'machines': [m['name'] for m in MBYT.get(r['Type'], [])],
           'in': ins, 'out': outs, 'outFail': fo, 'fail': rd(r['FailChance']), 'skill': r['RelevantSkill'], 'minSkill': r['MinimumSkill'],
           'skillFactor': r['SkillFactor'], 'seconds': r['ProcessTime']}
    row['groupsIn'] = {str(i): group_members(i) for i, _ in ins if 'ItemGroup' in cats(i)}
    if with_value:
        def tot(ls):
            s = 0
            for i, a in ls:
                v = val(i)
                if v is None or 'ItemGroup' in cats(i): return None
                s += v * a
            return rd(s, 3)
        vi, vo, vf = tot(ins), tot(outs), tot(fo)
        row['derived'] = {'inValue': vi, 'outValue': vo, 'failOutValue': vf}
        if None not in (vi, vo, vf):
            ev = (1 - r['FailChance']) * vo + r['FailChance'] * vf
            row['derived']['expectedProfit'] = rd(ev - vi, 3)
            row['derived']['expectedProfitPerHour'] = rd((ev - vi) / (r['ProcessTime'] / 3600), 2) if r['ProcessTime'] else None
    return row


# ================================================================ ORE (N07)
seed = {i for i, it in ITEMS.items() if set(it['Categories']) & {'Ore', 'Metallurgy'}}
seed |= {i for i, it in ITEMS.items() if re.search(r'\b(gravel|sand|limestone|slag|asbestos|coke|charcoal|mercury|sulphuric acid)\b', it['Title'], re.I) and 'ItemGroup' not in it['Categories']}
chain_recipes = []
for r in RECIPES:
    ins = {e['Key']['ID'] for e in lst(r['input'])}; outs = {e['Key']['ID'] for e in lst(r['output'])}
    grp = {m[0] for i in ins if 'ItemGroup' in cats(i) for m in group_members(i)}
    gold_group = any('extraction' in title(i).lower() for i in ins)
    if r['Type'] == 'Crusher' and not re.search(r'glass', r['Name'], re.I): chain_recipes.append(r); continue
    if r['Type'] in ('Furnace', 'ChemicalLab', 'Anvil', 'Machining', 'ChemicalRefinery') and ((ins | outs | grp) & seed) and (
            any(set(cats(i)) & {'Ore', 'Metallurgy'} for i in ins | outs) or gold_group):
        chain_recipes.append(r)
ore_items = sorted(seed, key=lambda i: (cats(i)[:1], i))
ore = {
    'note': 'Item prices are Item.BaseValue at difficulty price x1; the shown trade price multiplies by the trader factors in section traders.price_formula_derived. '
            'Expected profit uses recipe FailChance and outFail items; liquids/groups without a fixed price are left null. All profits are derived, never read.',
    'items': [{'id': i, 'name': title(i), 'value': val(i), 'cats': cats(i), 'stack': ITEMS[i].get('Stackable')} for i in ore_items],
    'recipes': [recipe_row(r) for r in chain_recipes],
    'goldGroups': {str(i): {'name': title(i), 'members': [[m[0], title(m[0]), m[2]] for m in group_members(i)]} for i in ITEMS if re.search(r'^Gold (extraction|Recycle)|^Copper Recycle', title(i)) and 'ItemGroup' in cats(i)},
    'permit': {
        'items': [{'id': i, 'name': title(i), 'value': val(i)} for i, it in ITEMS.items() if re.search(r'mining permit|mining claim|claim', it['Title'], re.I)],
        'madeBy': [r['ID'] for r in RECIPES if any(re.search('mining permit', title(e['Key']['ID']), re.I) for e in lst(r['output']))],
        'usedBy': [r['ID'] for r in RECIPES if any(re.search('mining permit', title(e['Key']['ID']), re.I) for e in lst(r['input']))],
        'cost_found': False,
        'note': 'Only the item "Mining Permit Filled Form" exists in Items.json; no price/fee field or claim object for mining was found in items, recipes or scanned level classes. Quest/dialogue cost (if any) lives in dialogue data not read here.'},
    'miningSkillRecipes': [r['ID'] for r in RECIPES if r['RelevantSkill'] == 'Mining'],
}
print('ore: items', len(ore['items']), 'recipes', len(ore['recipes']))

# ================================================================ TRADERS (N09)
SPAWN_H = consts([l for l in method_body(il('SpawnSettings', 'SetSpawnTime'), 'SetSpawnTime') if True])
sb = method_body(il('SpawnSettings', 'SetSpawnTime'), 'SetSpawnTime')
args = []
for k, l in enumerate(sb):
    if 'GetSpawnTimeInSeconds' in l:
        c = consts([sb[k - 1]]); args.append(c[0] if c else None)
pairs = [args[i:i + 2] for i in range(0, len(args), 2)]
# switch(spawnTime-1): VeryShort, Short, Long, VeryLong, EveryDay(daily check), default branch last
spawn_hours = {}
for name, pr in zip(['VeryShort', 'Short', 'Long', 'VeryLong'], pairs[:4]): spawn_hours[name] = pr
spawn_hours['Default'] = pairs[4] if len(pairs) > 4 else None
spawn_hours['EveryDay'] = 'restocks when the game day number increases (SpawnSettings.TimeToSpawn: daySpawned < currentDay)'
ctor_sp = consts(method_body(il('SpawnSettings', '.ctor'), '.ctor'))

pres = SURV['difficulty']['presets']
wealth = {p['name']: p['multipliers']['traderWealth'] for p in pres}
pricesm = {p['name']: p['multipliers']['prices'] for p in pres}
CUR = ['RM', 'OC']   # Trade.GetCurrency: mode 0 (OnlyRM) -> currency 1, mode 1 (OnlyOC) -> currency 0; GetItemPrice converts OC->RM when currency==1


def spawn_info(s):
    if not s: return None
    d = {'respawnEnabled': bool(s.get('respawnEnabled')), 'spawnTime': SPT[s['spawnTime']] if 0 <= s.get('spawnTime', -1) < len(SPT) else s.get('spawnTime'),
         'useCustomSpawnTime': bool(s.get('useCustomSpawnTime'))}
    if d['useCustomSpawnTime']:
        d['customSeconds'] = [s['minRespawnTime'], s['maxRespawnTime']]; d['customHours'] = [rd(s['minRespawnTime'] / 3600, 2), rd(s['maxRespawnTime'] / 3600, 2)]
    else:
        h = spawn_hours.get(d['spawnTime']); d['hours'] = h if isinstance(h, list) else None
    return d


def meta_names_for(item):
    return {m.get('$type', '').split('.')[-1] for m in (item.get('Meta') or [])}


def allowed(iid, allow, forbid):
    """SlotController.CheckIfInAllowedCategoy (IL): forbidden list first, then allowed list (empty = all); tokens: category, _item_<title>, _meta_<Type>"""
    it = ITEMS[iid]; low = it['Title'].lower(); cs = set(it['Categories']); mn = {m.lower() for m in meta_names_for(it)}
    def hit(tok):
        t = tok.lower()
        if t == '_item_' + low: return True
        if t.startswith('_meta_'): return any(t[6:] in m for m in mn)
        return tok in cs
    if any(hit(t) for t in forbid or []): return False
    if not allow: return True
    return any(hit(t) for t in allow)


trade_rows = []
for k, t in enumerate(TRAD):
    stock = t.get('stock') or {}
    row = {'idx': k, 'level': t['level'], 'scene': t.get('scene'), 'go': t.get('go'), 'title': (t.get('title') or '').strip(), 'cls': t['cls'],
           'cash': {'min': t.get('traderMoneyAmountMin'), 'max': t.get('traderMoneyAmountMax'), 'currency': CUR[0 if t.get('purchasePriceMode') == 0 else 1] if t.get('purchasePriceMode') in (0, 1) else None,
                    'furnitureShopLinked': bool((t.get('furniture') or {}).get('m_PathID'))},
           'restock': spawn_info(t.get('traderMoneySpawnSettings')),
           'playerSellsAtFactor': rd(t.get('baseSellPrice'), 4), 'playerBuysAtFactor': rd(t.get('basePurchasePrice'), 4),
           'stolenPriceFactor': t.get('stolenPriceFactor'), 'buysStolen': t.get('buysStolen'), 'fixedPrices': bool(t.get('fixedPrices')),
           'sellPriceMode': PRICEMODE[t['sellPriceMode']] if t.get('sellPriceMode') in (0, 1) else t.get('sellPriceMode'),
           'purchasePriceMode': PRICEMODE[t['purchasePriceMode']] if t.get('purchasePriceMode') in (0, 1) else t.get('purchasePriceMode'),
           'purchaseIgnoreContainerPrice': bool(t.get('purchaseIgnoreContainerPrice')),
           'allowedCategories': t.get('allowedCategories'), 'forbiddenCategories': t.get('forbiddenCategories'),
           'sharedId': t.get('sharedId') or None, 'ownerId': (t.get('owner') or {}).get('ID'),
           'open': {d: [t['openingTimes'].get('opensOn' + d), t['openingTimes'].get('closesOn' + d)] for d in ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')} if t.get('openingTimes') else None,
           'autoOpenClose': bool(t.get('autoOpenClose')),
           'stockRefill': {'category': stock.get('itemSpawnCategory') or None, 'fromCategory': bool(stock.get('spawnItemsFromCategory')),
                           'itemsPerRefill': stock.get('itemToSpawn'), 'commonChancePct': stock.get('spawnChanceForCommonItems'), 'rareChancePct': stock.get('spawnChanceForRareItems'),
                           'customItems': stock.get('customItemsToSpawn') or None, 'startItems': stock.get('startItems') or None}}
    if row['cash']['min'] is not None:
        row['cashByDifficulty_derived'] = {n: ([int(row['cash']['min'] * w['value']), int(row['cash']['max'] * w['value'])] if w['enum'] != 'Infinite' else 'infinite')
                                           for n, w in wealth.items()}
    trade_rows.append(row)

traders = {
    'note': 'cash = traderMoneyAmountMin..Max (Trade fields). A refill draws Random.Range(min,max) then multiplies by DifficultyInfo.GetTraderWealth (derived from IL). '
            'Prices: see price_formula_derived. Stolen goods: Trade.IsStolen/CanSell/GetItemPrice. Everything under *_derived is IL-derived.',
    'rows': trade_rows,
    'difficultyTraderWealth': wealth, 'difficultyPrices': pricesm,
    'infiniteWealthFlag': 'DifficultyController.InfiniteTraderWealth / DifficultyInfo.GetTraderWealth: multiplier enum value index 17 = Infinite -> GetTraderWealth returns the unmodified amount and Trade.CheckIfTraderHasMoney always passes',
    'multiplierEnum': DM,
    'restockRules_derived': {
        'il': 'Trade.DeltaSeconds -> SpawnSettings.TimeToSpawn(seconds) -> Trade.MoneyRestock (currentMoney = GetTraderWealth(Random.Range(min,max))); SpawnSettings.SetSpawnTime sets the next wait',
        'spawnTimeEnum': SPT, 'hoursByEnum_derived': spawn_hours,
        'useCustomSpawnTime': 'when true the wait is Random.Range(minRespawnTime, maxRespawnTime) seconds (default 80000..90000 s = 22.2..25 h)',
        'difficultyRespawningTime': 'every non-EveryDay wait is passed through DifficultyInfo.GetRespawningTime = wait x respawningTime multiplier (feat_survival presets, key respawningTime)',
        'ctorDefaults': {'spawnChance': ctor_sp[0] if ctor_sp else None, 'playerDistance': ctor_sp[1] if len(ctor_sp) > 1 else None, 'minRespawnTime': ctor_sp[2] if len(ctor_sp) > 2 else None,
                         'maxRespawnTime': ctor_sp[3] if len(ctor_sp) > 3 else None},
        'tickUnit': 'DeltaSeconds(int) subtracts game seconds from timetospawn',
        'cashChangeOnTrade': 'Trade.Buy and Trade.Sell both call set_CurrentMoney(CurrentMoney +/- trade value): the trader pays out of its cash when the player sells and gains cash when the player buys (sign read as such; if cash < price the sale is refused: CheckIfTraderHasMoney)',
        'furnitureShops': 'Furniture traders (Trade.furniture set) use BaseShop.currentOcMoney/currentRmMoney instead: BaseShop.Restock/MoneyRestock redraw shopMoney*Min..Max x GetTraderWealth; restockEveryDay or after Random.Range(minRestockingTime,maxRestockingTime) seconds'},
    'price_formula_derived': {
        'il': 'Trade.GetItemStackPrice -> Trade.GetItemPrice(item, owner, meta, currency, basePrice, stolenPriceFactor, ignoreContainers) x stack amount; Item.GetItemSalePriceUnrounded',
        'unitPrice': 'round( Item.Value x qualityAndMetaAdjust ) x basePrice x ownerFactor, Item.Value = BaseValue x prices multiplier (DifficultyInfo.GetItemPrices)',
        'basePrice': 'player SELLS (item in a player slot): trader.baseSellPrice ("playerSellsAtFactor"); player BUYS: trader.basePurchasePrice ("playerBuysAtFactor")',
        'ownerFactor': 'item.owner > 0 (item belongs to an NPC = stolen goods): multiplied by trader.stolenPriceFactor, else 1.0. There is NO separate "mined" or "found" factor: ownerless items (mined ore, looted unowned items) get 1.0',
        'stolenRule': 'Trade.CanSell/IsStolen: an item whose owner equals this trader owner id (>0) is refused; an item with owner>0 is refused unless trader.buysStolen',
        'purchaseIgnoreContainerPrice': 'when true the price of a container item excludes the liquid value (liquid item BaseValue x basePrice) and consumable ItemsToSpawn values are subtracted; result clamped to >=1 and rounded',
        'currency': 'sellPriceMode/purchasePriceMode: 0=OnlyRM, 1=OnlyOC (Trade.GetCurrency); when the price currency is RM the OC price is converted with Money.OcToRmConvert',
        'qualityAdjust': 'ItemQualityData.ApplyQuality(flag price=1): q<=1: price x (0.5 q^2 + 0.25 q + 0.25); q>1: price x q^2',
        'perishable': 'price x ItemPerishabledata.integrity (1.0 fresh .. 0 spoiled)',
        'liquidContainer': 'price + liquidAmount x liquidItem.Value x liquidValueFactor (ApplyQuality with the liquid meta)',
        'package': 'price + sum(contained item sale prices) x ItemPackageData.valueFactor',
        'ammo': 'price x ammo/maxAmmo when ammoAffectsPrice',
        'certificates': 'certificate with targetValue>0 and no linked item: price = max(price, targetValue x 0.03); linked item: linked item price x 0.03 (IL constants)'},
}
fs_rows = []
for s in MSRC['shops']:
    fs_rows.append({'scene': s['scene'], 'go': s['go'], 'title': s['title'], 'buyPercent': s['buyPercent'], 'sellPercent': s['sellPercent'], 'items': len(s['items'])})
traders['furnitureShops'] = {'fromScan': fshops, 'fromMachineSources': fs_rows,
                             'note': 'fromScan: BaseShop fields read from level files (cash OC/RM, restock). buyPercent/sellPercent: BaseShop.GetOcBuyPrice = furniture.PriceOC x buyPercent/100; GetOcSellPrice uses sellPercent (derived from IL).'}
mk_rows = []
for m in MSTOCK.values():
    pass
traders['marketCheckouts'] = [{'file': x['file'], 'market': x['data'].get('marketName'), 'priceFactor': x['data'].get('priceFactor'), 'currency': x['data'].get('currency')}
                              for x in J('markets') if x['cls'] == 'MarketShop' and isinstance(x['data'], dict)]
# buyers per item (N01 helper, for items of the ore chain only)
traders['oreBuyers_derived'] = {str(i): [r['idx'] for r in trade_rows if allowed(i, r['allowedCategories'], r['forbiddenCategories'])] for i in ore_items if 'ItemGroup' not in cats(i)}
print('traders', len(trade_rows), 'furniture shops', len(fshops))

# ================================================================ PLANTERS (N10, N27)
plants = {}
for rec in plants_raw.values():
    t = rec['title'] or '?'
    if t == '?' and rec['grown']: t = '(untitled) ' + rec['grown'][0][0]
    if t in plants: continue
    sp = rec.get('spoil')
    plants[t] = {'plant': t, 'growSeconds': rec['FullGrownAge'], 'growVariation': rec['FullGrownAgeVariation'], 'growHours': rd(rec['FullGrownAge'] / 3600, 2),
                 'dayOnly': bool(rec['GrowOnlyDuringDay']), 'timeResolution': rec['TimeResolution'], 'seed': rec['seed'], 'grown': rec['grown'], 'uproot': rec['uproot'],
                 'nextStageItem': rec['nextGrowStageItem'], 'stages': rec['stages'],
                 'spoilAfterRipe': ({'spoilSeconds': sp['spoilTime'], 'variation': sp['spoilTimeVariation'], 'hours': [rd((sp['spoilTime'] - sp['spoilTimeVariation']) / 3600, 2), rd((sp['spoilTime'] + sp['spoilTimeVariation']) / 3600, 2)]} if sp else None)}
plant_recipes = []
for r in RECIPES:
    if r['Type'] in ('Grow', 'GrowVines', 'GrowMushrooms', 'GrowAquatic', 'BreedAnimals'):
        plant_recipes.append({'id': r['ID'], 'name': r['Name'], 'type': r['Type'], 'in': lines(r['input']), 'out': lines(r['output']), 'outFail': lines(r['outputFail']),
                              'fail': rd(r['FailChance']), 'skill': r['RelevantSkill'], 'minSkill': r['MinimumSkill'], 'skillFactor': r['SkillFactor'], 'skillGainFactor': r['SkillGainFactor'], 'seconds': r['ProcessTime']})
gstart = method_body(il('Growing', 'StartGrow'), 'Growing::StartGrow(Recipe')
gc = [c for c in consts(gstart) if isinstance(c, float)]
upd = method_body(il('grow', 'UpdateGrow'), 'grow::UpdateGrow')
grow_il = {
    'il': 'Growing.StartGrow(Recipe,...), grow.UpdateGrow/DeltaSeconds, GrowSpoil.Start/UpdateSpoilTime',
    'growthSpeed_derived': 'grow.Age += elapsed game seconds (DeltaSeconds batches > 60 s); NO planter or light speed multiplier exists in code. Age stops at FullGrownAge (+ FullGrownAgeVariation per plant). GrowOnlyDuringDay is stored (Day flag) but the Age increment itself is unconditional in UpdateGrow',
    'plantingFail_derived': 'On planting, PlayerStats.SkillSuccess(skill, Recipe.CurrentFailChance(skill,1,1)) is rolled per plant. On failure grow.RottingOverride = true, growSpoil spoil time set to a random fraction (Random.Range(0,1) of spoil time) and every grownItems amount (min and max) is multiplied by %s (int-truncated)' % (0.33),
    'plantingFailYieldFactor': 0.33 if 0.33 in gc else None,
    'rotting_derived': 'while Rotting the spoil timer GrowSpoil.UpdateSpoilTime advances at x10 (grow.UpdateGrow passes sec*10); a plant ripens -> GrowSpoil counts up to randomSpoilTime = Random.Range(spoilTime - variation, spoilTime + variation); when reached it spoils',
    'skillGainPerPlant_derived': '(0.001 + 0.003 x CurrentFailChance(skill, EquipmentQualityWithUpgrades, SkillFactor)) x CraftingBase.SkillGainFactor x 5 (Growing.StartGrow constants)',
    'equipmentQuality': 'CraftingBase.EquipmentQuality (+ upgrades AddEquipmentQuality) only feeds the fail chance via Recipe.CurrentFailChance, not growth time',
    'plantSkillGainMultiplier': 'Growing.plantSkillGainMultiplier exists but its value could not be read (Growing typetree drifts after _Power)',
    'quickPlantFields': 'Growing has quick-plant/harvest fields (quickPlantAimRadius, QuickFarmRepeatInterval ...) - value fields not readable',
}
gi = {g['item']: g for g in HOME['farming']['growItems']}
autofarm_il = {'fields': ['growPercentageMin', 'growPercentageMax', 'replantTimes', 'plantInOrder'],
               'rules_derived': 'Autofarm.CurrentTime(TimeAndDay) replants at replantTimes (weekday/hour) with plants starting at a random growth percentage between growPercentageMin and growPercentageMax (read from IL field names; exact replant branch not decompiled)'}
planters_out = {'note': 'planter prefab data: ManuName, EquipmentQuality and recipe types read with a cut typetree (only fields up to Recipes read); growth speed has no planter factor (see il_notes).',
                'types': None,
                'il_notes': grow_il, 'plants': sorted(plants.values(), key=lambda p: p['plant']), 'plantingRecipes': plant_recipes,
                'growItems_fromFeatHome': HOME['farming']['growItems'], 'autofarm': HOME['farming']['autofarm'], 'autofarmNotes': autofarm_il,
                'levelPlanterObjects': dict(collections.Counter(x['go'] for x in SCAN if x['cls'] == 'Growing').most_common(40)),
                'levelPlanterCount': sum(1 for x in SCAN if x['cls'] == 'Growing')}
_pt = collections.OrderedDict()
for p_ in sorted(planters, key=lambda p: (p['name'], p['q'], p['go'])):
    e = _pt.setdefault((p_['name'], p['q'] if False else p_['q'], tuple(p_['types'])), {'name': p_['name'], 'quality': p_['q'], 'recipeTypes': p_['types'], 'prefabs': [], 'slotsInPrefab': []})
    e['prefabs'].append(p_['go'])
    if p_.get('slots') is not None: e['slotsInPrefab'].append(p_['slots'])
planters_out['types'] = [dict(e, slotsInPrefab=sorted(set(e['slotsInPrefab']))) for e in _pt.values()]
print('planters', len(planters_out['types']), 'plants', len(plants), 'recipes', len(plant_recipes))

# ================================================================ CONTAINERS (N25)
pk, lq, ec = [], [], []
for i, it in ITEMS.items():
    for m in it.get('Meta') or []:
        t = m.get('$type', '')
        if t.endswith('ItemPackageData'):
            pk.append({'id': i, 'name': it['Title'], 'baseValue': it['BaseValue'], 'valueFactor': m['valueFactor'], 'perishableRateFactor': m['perishableRateFactor'], 'capacity': m['capacity'],
                       'displayItems': m['displayItems'], 'allowedCategories': m['allowedCategories'], 'forbiddenCategories': m['forbiddenCategories']})
        elif t.endswith('ItemLiquidData'):
            lq.append({'id': i, 'name': it['Title'], 'baseValue': it['BaseValue'], 'liquidValueFactor': m['liquidValueFactor'], 'liquidMaxAmount': m['liquidMaxAmount'],
                       'startAmount': m['liquidAmount'], 'startLiquid': (m['liquidItem'] or {}).get('name') or None, 'emptyItem': (m['emptyContainerItem'] or {}).get('name') or None})
        elif t.endswith('ItemEmptyLiquidContainerData'):
            ec.append({'id': i, 'name': it['Title'], 'baseValue': it['BaseValue'], 'filledItem': (m['filledItem'] or {}).get('name')})
pdata = {}
for i, it in ITEMS.items():
    for m in it.get('Meta') or []:
        if m.get('$type', '').endswith('ItemPerishabledata'):
            pdata[i] = {'lossPerHour': m.get('integrityLossPerHour'), 'refrigerationFactor': m.get('refigerationFactor')}
containers = {
    'packages': pk, 'liquidContainers': lq, 'emptyLiquidContainers': ec,
    'valueFactor_derived': {
        'il': 'Item.GetItemSalePriceUnrounded, ItemPackageData.GetContentsValue, ItemLiquidData branch',
        'package': 'price(package) = round( BaseValue x prices + sum over contained items of ( contained.GetItemSalePriceUnrounded x valueFactor ) ) -> valueFactor multiplies ONLY the contents, not the container item itself',
        'liquidContainer': 'price(filled container) = BaseValue + liquidAmount(L) x liquidItem.BaseValue x liquidValueFactor (ApplyQuality with the liquid quality)',
        'perishableRateFactor': 'multiplies the spoil rate of items stored inside the package (ItemPackageData.CountPerishingTimes) - see feat_survival shelf notes',
        'emptyContainer': 'bottles marked ItemEmptyLiquidContainerData become filledItem when filled (a recipe or tap); the filled item is an ItemLiquidData container with liquidMaxAmount litres'},
    'liquidItemsPerLitreValue': [{'id': i, 'name': it['Title'], 'valuePerLitre': it['BaseValue']} for i, it in ITEMS.items() if 'Liquid' in it['Categories'] and it['BaseValue'] > 0],
}
print('containers', len(pk), len(lq), len(ec))

# ================================================================ DISTILL (N26)
DR = ('Mashing', 'Fermenter', 'Distillery', 'Malting', 'Bottler')


def action_drink(i):
    for a in ITEMS[i].get('Actions') or []:
        if a.get('Type') == 'Drink': return {'amount': a.get('Amount'), 'intoxication': a.get('Intoxication'), 'depression': a.get('Depression'), 'alcoholAddiction': a.get('AlcoholAddiction')}
    return None


drec = []
for r in RECIPES:
    if r['Type'] not in DR: continue
    ins, outs, fo = lines(r['input']), lines(r['output']), lines(r['outputFail'])
    litres_in = rd(sum(a for i, a in ins if 'Liquid' in cats(i) and 'ItemGroup' not in cats(i)), 4)
    litres_water = rd(sum(a for i, a in ins if 'ItemGroup' in cats(i) and 'Liquid' in cats(i)), 4)
    litres_out = rd(sum(a for i, a in outs if 'Liquid' in cats(i)), 4)
    row = recipe_row(r)
    row['litres'] = {'inLiquidItems': litres_in, 'inWaterGroup': litres_water, 'out': litres_out, 'failOut': rd(sum(a for i, a in fo if 'Liquid' in cats(i)), 4)}
    mo = [(i, a) for i, a in outs if 'Liquid' in cats(i)]
    if mo:
        mi = max(mo, key=lambda x: x[1])
        row['mainOut'] = {'id': mi[0], 'name': title(mi[0]), 'valuePerLitre': val(mi[0]), 'drink': action_drink(mi[0])}
        denom = (litres_in + litres_water) or None
        d = row['derived']
        if denom and d.get('outValue') is not None and d.get('inValue') is not None:
            d['yieldLitresOutPerLitreIn'] = rd(litres_out / denom, 4)
            if d.get('expectedProfit') is not None: d['expectedProfitPerLitreIn'] = rd(d['expectedProfit'] / denom, 3)
        if litres_out and d.get('expectedProfit') is not None: d['expectedProfitPerLitreOut'] = rd(d['expectedProfit'] / litres_out, 3)
    drec.append(row)
distill = {
    'note': 'Amounts of items in the Liquid category are litres (liquid items have Stackable 1; value is per litre). Water is an ItemGroup (no fixed price) and counted in inWaterGroup. '
            'The game has no "alcohol percent" field: strength is the Drink action Intoxication per Amount of the final drink (shown as drink.intoxication / drink.amount) and the dashboard must label it so.',
    'recipes': drec,
    'machines': {t: MBYT.get(t, []) for t in DR},
    'machineTanks': [dict(json.loads(k)) for k in sorted({json.dumps({kk: vv for kk, vv in m.items() if kk != 'file'}, sort_keys=True) for m in mach_tanks if set(m['types']) & set(DR)})],
    'liquidStoragePrefabs': sorted({(t['title'], t['capacity'], t['fillSpeed'], t['unfillSpeed']) for t in tanks}),
    'bottler': [r for r in drec if r['type'] == 'Bottler'][:0],
    'capacityNote': 'machineTanks is empty when no mashing/fermenting/distilling machine sits alone in its prefab (true in 0.5.19): use liquidStoragePrefabs (barrel, IBC, canister capacities in litres) and Items.json liquidMaxAmount for bottles; machine-internal buffers were not readable. machineTanks = LiquidStorage components on the same prefab root as a single-machine prefab (Capacity in litres, -1 = unlimited source such as a sink/hose); a prefab may also hold unrelated tanks, so treat as tanks next to this machine. Machines without a tank here use the item stack inputs (Stackable per item). Per-machine item-slot counts live in Storage components that did not read cleanly.',
}
distill['liquidStoragePrefabs'] = [{'title': a, 'capacity': b_, 'fillSpeed': c, 'unfillSpeed': d_} for a, b_, c, d_ in distill['liquidStoragePrefabs']]
print('distill recipes', len(drec), 'tanked machines', len(mach_tanks))

# ================================================================ LAUNDERING (N29)
d0 = dish[0] if dish else None
tails = {(d['name'], d['q']): d['tail'] for d in dish}
launder = {'machines': [{'name': d['name'], 'q': d['q'], 'go': d['go'], 'file': d['file'], 'tail': d['tail'], 'buy': next((m['buy'] for m in MACH if m['name'] == d['name']), [])} for d in dish]}
ctor_d = consts(method_body(il('Dishwasher', '.ctor'), 'Dishwasher::.ctor'))
launder['ctorDefaults_derived'] = {'processTimePerOC': ctor_d[0] if ctor_d else None, 'difficultyPerOC': ctor_d[1] if len(ctor_d) > 1 else None,
                                   'minProcesstime': ctor_d[2] if len(ctor_d) > 2 else None, 'maxProcesstime': ctor_d[3] if len(ctor_d) > 3 else None}
launder['rules_derived'] = {
    'il': 'Dishwasher.CheckItems / Dishwasher.GenerateRecipe',
    'eligible': 'an item stack in the machine input is washable when: stack ownerId >= 1 (it is stolen goods), amount >= 1, it is not the washing powder, and it passes the category whitelist/blacklist (SlotController.CheckIfInAllowedCategoy). Non-stolen items and blacklisted categories are not offered',
    'recipePerStack': 'one generated recipe per distinct item id: input = 1 washing powder (washingpowder item) + the stolen stack, output = the same item (ownership removed), outFail = the same item (keepItemOwnerOnFail: owner kept). useOnlyStolenItems = true',
    'failChance': 'clamp(Item.Value x difficultyPerOC, 0, 0.99)  (Item.Value includes the difficulty price multiplier)',
    'processTimeSeconds': 'clamp(int(Item.Value x processTimePerOC), minProcesstime, maxProcesstime)',
    'skill': 'Recipe.RelevantSkill enum index 16 = %s' % (SK[16] if len(SK) > 16 else '?'),
    'valueCap': 'No hard cap on item value: the only limits are the 0.99 fail ceiling (reached at Item.Value = 0.99 / difficultyPerOC) and the process time ceiling (reached at Item.Value = maxProcesstime / processTimePerOC). Size of the item is not checked (only the input slots capacity of the machine, not readable)'}
if dish and all(d['tail'] for d in dish):
    launder['thresholds_derived'] = {d['go']: {'valueAtFail99': rd(0.99 / d['tail']['difficultyPerOC'], 1), 'valueAtMaxTime': rd(d['tail']['maxProcesstime'] / d['tail']['processTimePerOC'], 1),
                                               'valueAtMinTime': rd(d['tail']['minProcesstime'] / d['tail']['processTimePerOC'], 1)} for d in dish}
    tl = dish[0]['tail']; wl, bl = tl['categoryWhitelist'], tl['categoryBlacklist']
    elig = []
    for i, it in ITEMS.items():
        if it['BaseValue'] <= 0 or i == tl['washingpowderId'] or 'ItemGroup' in it['Categories']: continue
        if all(allowed(i, d['tail']['categoryWhitelist'], d['tail']['categoryBlacklist']) for d in dish):
            v = it['BaseValue']; row = [i, v]
            for d in dish:
                t_ = d['tail']; row += [rd(min(max(v * t_['difficultyPerOC'], 0), 0.99), 4), min(max(int(v * t_['processTimePerOC']), t_['minProcesstime']), t_['maxProcesstime'])]
            elig.append(row)
    launder['eligibleItems_derived'] = {'columns': ['itemId', 'value(x1 prices)'] + [c for d in dish for c in ('failChance[%s]' % d['go'], 'seconds[%s]' % d['go'])],
                                        'rows': sorted(elig, key=lambda e: -e[1]), 'note': 'category filter only; meta tokens (_meta_*) approximated by type-name match; whether an item is stolen at runtime is not static'}
    launder['washingPowder'] = {'id': tl['washingpowderId'], 'name': title(tl['washingpowderId']), 'value': val(tl['washingpowderId'])}
launder['recipeFlags'] = [{'id': r['ID'], 'name': r['Name'], 'type': r['Type'], 'useOnlyStolenItems': r['useOnlyStolenItems'], 'allowedNonStolenItemsIds': r['allowedNonStolenItemsIds'],
                           'keepItemOwnerOnFail': r['keepItemOwnerOnFail']} for r in RECIPES if r['useOnlyStolenItems'] or r['keepItemOwnerOnFail']]
launder['otherOwnershipHandling'] = 'Growing/CraftingBase set ItemOwnerPermission when PermissionToTake; owner ids on items come from the world object that held them. Only the Dishwasher recipes use useOnlyStolenItems in code (GenerateRecipe).'
print('laundering machines', len(dish), 'eligible', len(launder.get('eligibleItems_derived', {}).get('rows', [])))

# ================================================================ SOURCES (N02)
src = collections.defaultdict(lambda: collections.defaultdict(list))


def ids_in(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ('ID', 'itemId') and isinstance(v, int) and v > 0 and v in ITEMS: acc.add(v)
            else: ids_in(v, acc)
    elif isinstance(o, list):
        for v in o: ids_in(v, acc)


for r in trade_rows:
    st = r['stockRefill']; got = {}
    cat = SPAWN.get(st['category']) if st['category'] else None
    if cat:
        for i in cat['ItemCommon']: got.setdefault(i, 0)
        for i in cat['ItemRare']: got.setdefault(i, 1)
    a = set(); ids_in(st['customItems'], a); ids_in(st['startItems'], a)
    for i in a: got[i] = 0
    for i, rare in got.items():
        if i in ITEMS: src[i]['shops'].append([r['idx'], rare])
for lvk, m in MSTOCK.items():
    for key in ('shelf', 'custom'):
        for _n, i, _c in m.get(key, []):
            if i in ITEMS and lvk not in src[i]['markets']: src[i]['markets'].append(lvk)
    for cname, _c in m.get('cats', []):
        cat = SPAWN.get(cname)
        if cat:
            for i in set(cat['ItemCommon']) | set(cat['ItemRare']):
                if i in ITEMS and lvk not in src[i]['markets']: src[i]['markets'].append(lvk)
spawn_count = collections.Counter(); custom_count = collections.Counter()
for x in SCAN:
    if x['cls'] == 'CollectibleItemSpawner':
        d = x['data']; spawn_count[d.get('itemSpawnCategory') or ''] += 1
        a = set(); ids_in(d.get('customItemsToSpawn'), a)
        for i in a: custom_count[i] += 1
for cname, c in SPAWN.items():
    for rare, key in ((0, 'ItemCommon'), (1, 'ItemRare')):
        for i in set(c[key]):
            if i in ITEMS: src[i]['loot'].append([cname, rare])
for i in custom_count: src[i]['placedCustom'].append(custom_count[i])
dis_tab = []
for f in HOME['dismantle']['furniture']:
    ids = [d['itemId'] for d in f['dismantleItems'] if d.get('itemId')]
    if ids:
        dis_tab.append(f['furniture'])
        for d in f['dismantleItems']:
            if d.get('itemId') in ITEMS: src[d['itemId']]['dismantle'].append([len(dis_tab) - 1, d['amount']])
for r in RECIPES:
    if r['Type'] in ('Debug', 'WaterSource'): continue
    for e in lst(r['output']):
        i = e['Key']['ID']
        if i in ITEMS: src[i]['recipes'].append(r['ID'])
plant_tab = []
for k, g in GROW.items():
    plant_tab.append(k)
    pid = len(plant_tab) - 1
    for _n, i, a, b_ in g['grown']:
        if i in ITEMS: src[i]['farm'].append([pid, a, b_])
    for fr in g['fruit']:
        if fr[1] in ITEMS and [pid, fr[2], fr[3]] not in src[fr[1]]['farm']: src[fr[1]]['farm'].append([pid, fr[2], fr[3]])
vend = {}
for x in LV10:
    if x['cls'] == 'VendingMachine' and isinstance(x['data'], dict):
        a = set(); ids_in(x['data'], a)
        vend[x['go']] = sorted(a)
        for i in a: src[i]['vending'].append(x['go'])
sources = {
    'note': 'Compact index: items[itemId] = {shops:[[traderIdx (section traders.rows idx), rareOnly]], markets:[market level key in market_stock.json], loot:[[spawn category, rareOnly]], '
            'placedCustom:[count of placed spawners listing it], dismantle:[[furnitureIdx, amount]], recipes:[recipe ids], farm:[[plantIdx, min, max]], vending:[machine go]}. '
            'Loot categories are StorageSpawnCategory.json lists; spawnersPerCategory says how many placed CollectibleItemSpawner objects use each category (all levels).',
    'tables': {'furniture': dis_tab, 'plants': plant_tab, 'traders': [[r['idx'], r['title'] or r['go'], r['scene']] for r in trade_rows]},
    'spawnersPerCategory': dict(spawn_count.most_common()), 'vendingMachines': vend,
    'items': {str(i): {k: v for k, v in d.items()} for i, d in sorted(src.items())},
    'itemsWithNoSource': [i for i in ITEMS if i not in src and 'ItemGroup' not in ITEMS[i]['Categories'] and ITEMS[i]['BaseValue'] > 0][:400],
    'notCovered': 'quest rewards, mail/parcel deliveries, NPC gifts, achievement rewards, animal products (BreedAnimals recipes are included under recipes), unscanned chest contents',
}
print('sources items', len(sources['items']), 'without', len(sources['itemsWithNoSource']))

# ================================================================ MONEY METHODS (N05)
tod_min = sorted({t['dayLenghtInMinutes'] for t in tod})
money_methods = {
    'note': 'No ranking is invented here. A page can rank money methods per game day by combining the fields below; "missing" lists constants the game files did not give.',
    'combine': {
        'jobs': {'file': 'feat_money.json', 'key': 'jobs.list', 'fields': ['salary_per_hour_oc', 'salary_per_hour_rm', 'shift_hours', 'shift_pay_oc', 'shift_pay_rm', 'required_skill_level', 'need_effects_per_hour', 'job_hardness'],
                 'formula': 'pay per game day = shift_pay x shifts/day; costs = need_effects_per_hour x hours'},
        'recipes': {'file': 'feat_ask_econ.json', 'key': 'ore.recipes / distill.recipes (derived.expectedProfit, expectedProfitPerHour); feat_skills.json recipes for all others',
                    'fields': ['in', 'out', 'outFail', 'fail', 'seconds', 'minSkill'], 'formula': 'profit per recipe = expected output value - input value; per hour = / (seconds / 3600); sell at trader factors (traders.rows playerSellsAtFactor)'},
        'farming': {'file': 'feat_ask_econ.json', 'key': 'planters.plants + plantingRecipes', 'fields': ['growSeconds', 'grown min..max', 'spoilAfterRipe', 'fail'], 'formula': 'yield x value / grow hours'},
        'trading': {'file': 'feat_ask_econ.json', 'key': 'traders.rows', 'fields': ['cash.min/max', 'restock.hours', 'playerSellsAtFactor', 'playerBuysAtFactor', 'allowedCategories'], 'formula': 'daily sell cap = trader cash per refill; refill timing from restock'},
        'bank_exchange': {'file': 'feat_money.json', 'key': 'banks', 'fields': ['oc_to_rm_ratio', 'rm_to_oc_ratio', 'total_*_supply', 'daily_*']},
        'dismantle_loot': {'file': 'feat_home.json / feat_ask_econ.json', 'key': 'dismantle.furniture, sources.items[*].loot', 'fields': ['dismantleItems', 'loot categories', 'value']},
        'laundering': {'file': 'feat_ask_econ.json', 'key': 'laundering', 'fields': ['eligibleItems rows (value, failChance, seconds)'], 'formula': 'washing makes stolen goods sellable to any trader (stolen items get stolenPriceFactor or are refused)'},
        'renting': {'file': 'feat_home.json', 'key': 'tenants', 'fields': ['income per rent period']},
    },
    'present': {'realMinutesPerGameDay': tod_min, 'gameSecondsPerGameDay': 86400, 'timeObjects': tod[:5],
                'note': 'TimeOfDayAzure.dayLenghtInMinutes = real minutes for one game day (read from level files); timeSpeedOverrideFactor scales it. Shift lengths are game minutes (InteractableWaitWork.WaitInMinutes).'},
    'missing': ['working/awake hours per game day (no constant; sleep mechanics are in PlayerStats: Exhaustionrate/RestRate in feat_survival needs)', 'walking/travel time between places',
                'trader queue/refill timing in real time (restock is game-time based; combine with realMinutesPerGameDay)', 'shift availability per weekday for jobs (not in InteractableWaitWork)',
                'chance of a trader having a given item in stock (spawn chance per category is given, item rolls are random)', 'claim/permit fee for mining (not found)'],
}

out = {'_meta': {'script': 'feat_ask_econ.py', 'game_dir': D, 'rows': 'N07 ore, N09 traders, N10/N27 planters, N25 containers, N26 distill, N29 laundering, N02 sources, N05 money_methods',
                 'derived_marker': 'keys ending _derived or named derived/*_derived are formulas worked out from IL; unmarked values are read from game files'},
       'ore': ore, 'traders': traders, 'planters': planters_out, 'containers': containers, 'distill': distill, 'laundering': launder, 'sources': sources, 'money_methods': money_methods}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), default=str)
print('wrote', OUT, os.path.getsize(OUT) // 1024, 'KB')
print('SUMMARY ore items %d recipes %d | traders %d (+%d furniture shops) | plants %d planters %d | containers %d/%d | distill recipes %d | laundering eligible %d | sources items %d'
      % (len(ore['items']), len(ore['recipes']), len(trade_rows), len(fshops), len(plants), len(planters_out['types']), len(pk), len(lq), len(drec),
         len(launder.get('eligibleItems_derived', {}).get('rows', [])), len(sources['items'])))
