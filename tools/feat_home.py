"""Tenants, power, dismantle, trees, hidden mechanics, farming/fuel for the Obenseuer dashboard (read-only on the game folder).
Usage: venv_unity\\Scripts\\python -I feat_home.py [<Obenseuer_Data>] [extracted\\feat_home.json]
Reads: gamedata\\*.json, extracted\\{res,grow,machines,scan_levels}.json, StreamingAssets\\NPCBehavior.json,
sharedassets0.assets (TenementResident, PowerGridListener, Generator, Dishwasher, BatteryPowerSource, ElectricitySubscription, manufacturing).
Where a value is derived from IL it says so in the 'notes' fields."""
import sys, os, json, re, struct, collections
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1] if len(sys.argv) > 1 else r'C:\Program Files (x86)\Steam\steamapps\common\Obenseuer\Obenseuer_Data'
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'extracted', 'feat_home.json')
GD = os.path.join(HERE, '..', 'gamedata'); X = os.path.join(HERE, 'extracted')


def L(p):
    b = open(p, 'rb').read()
    for e in ('utf-16', 'utf-8-sig'):
        try: return json.loads(b.decode(e).lstrip('\ufeff'))
        except Exception: pass
    raise ValueError(p)


items = L(os.path.join(GD, 'Items.json'))
recipes = L(os.path.join(GD, 'Recipes.json'))['Recipes']
rent = L(os.path.join(GD, 'CharactersRent.json'))
res = json.load(open(os.path.join(X, 'res.json'), encoding='utf-8'))
grow = json.load(open(os.path.join(X, 'grow.json'), encoding='utf-8'))
machines = json.load(open(os.path.join(X, 'machines.json'), encoding='utf-8'))
scan = json.load(open(os.path.join(X, 'scan_levels.json'), encoding='utf-8'))['out']
npcb = json.load(open(os.path.join(D, 'StreamingAssets', 'NPCBehavior.json'), encoding='utf-8'))
ITEM = {i['ID']: i for i in items}
out = {'notes': {}}

# ---------- enums (read from IL with ildump, UpgradeType + PowerSource + DefaultMultiplier) ----------
LV = ['Bare', 'Makeshift', 'Shabby', 'Decent', 'Fine', 'Luxurious']
ENUM = {
    'bathroom': LV, 'walls': LV, 'balcony': LV, 'heating': ['None', 'Makeshift', 'Shabby', 'Decent', 'Fine', 'Luxurious'],
    'kitchen': ['None', 'Makeshift', 'Shabby', 'Decent', 'Fine', 'Luxurious'], 'water': ['Off', 'Dirty', 'Good', 'Best'],
    'elevator': ['None', 'Small', 'Large'], 'stairs': LV, 'basement': LV, 'basementSauna': LV, 'outerWalls': LV,
    'courtyard': LV, 'mine': ['None', 'Makeshift', 'Shabby', 'Decent', 'Fine'],
    'tenementElectricity': ['None', 'Shit', 'Good', 'Best'], 'tenementWater': ['None', 'Dirty', 'Good', 'Best'],
    'tenementHeating': ['None', 'Bare', 'Central', 'District'],
}
POWERTYPE = ['Electricity', 'Combustion', 'Kinetic']
MULT = {0: 1, 1: 0, 2: .25, 3: .5, 4: .75, 5: 1.25, 6: 1.5, 7: 1.75, 8: 2, 9: 2.25, 10: 2.5, 11: 2.75, 12: 3, 13: 3.25, 14: 3.5, 15: 3.75, 16: 4}
RECIPE_TYPES = ('None Basic Oven Stove Mashing Fermenter Distillery WaterSource Grinder Machining ChemicalLab Woodworking Microwave CoffeeMaker PaperWork '
                'Grow GrowMushrooms BreedAnimals Misc SludgeTank Engineering Electronics GrowVines Debug Inventory Furnace Printer3D Assembly Compost Kitchen '
                'Malting Sewing Crusher Loom Anvil ChemicalRefinery GrowAquatic Press Bottler').split()


def en(kind, v):
    e = ENUM[kind]
    return e[v] if isinstance(v, int) and 0 <= v < len(e) else v


# ---------- unity ----------
gen = TypeTreeGenerator('6000.0.77f1'); gen.load_local_dll_folder(os.path.join(D, 'Managed'))
env = UnityPy.load(os.path.join(D, 'sharedassets0.assets'))
objs = {o.path_id: o for o in env.objects}


def cls_of(o):
    try: return o.read(check_read=False).m_Script.read().m_ClassName
    except Exception: return None


def root_go(go_id):
    for _ in range(50):
        go = objs[go_id].read(check_read=False); tr = None
        for c in go.m_Component:
            p = c.component if hasattr(c, 'component') else c[1] if isinstance(c, (list, tuple)) else c
            if p.m_PathID in objs and objs[p.m_PathID].type.name in ('Transform', 'RectTransform'):
                tr = objs[p.m_PathID].read(check_read=False); break
        if not tr or not tr.m_Father or not tr.m_Father.m_PathID: return go_id
        go_id = tr.m_Father.read().m_GameObject.m_PathID
    return go_id


def goname(i):
    try: return objs[i].read(check_read=False).m_Name
    except Exception: return None


def full(o):
    env.typetree_generator = gen
    try: return o.read_typetree()
    except Exception: return None
    finally: env.typetree_generator = None


by_cls = collections.defaultdict(list)
for o in env.objects:
    if o.type.name == 'MonoBehaviour':
        c = cls_of(o)
        if c in ('TenementResident', 'PowerGridListener', 'Generator', 'Dishwasher', 'BatteryPowerSource', 'ElectricitySubscription',
                 'manufacturing', 'manufacturingProcess'):
            by_cls[c].append(o)

# furniture: prefab / alternative prefab root -> titles (build menu)
furn = [a for a in res if a['cls'] == 'Furniture']
FUR_BY_PATH = {a['path_id']: a['data'] for a in furn}
prefab2furn = collections.defaultdict(list)
for a in furn:
    d = a['data']
    for p in [d['prefab']['m_PathID']] + [x['prefab']['m_PathID'] for x in d.get('alternativePrefabs') or []]:
        t = d['title'] or d['m_Name']
        if t not in prefab2furn[p]: prefab2furn[p].append(t)

# ================= tenants =================
nb_by_id = {n['ID']: n for n in npcb}


def sched(n):
    if not n: return None
    tt = (n.get('scheduler') or {}).get('Timetable') or []
    return {'startScene': n.get('startScene'), 'startPosition': n.get('startPosition') if n.get('startScene') else None,
            'prefab': n.get('prefabPath'), 'schedulerName': (n.get('scheduler') or {}).get('Name') or None,
            'timetable': [{'weekDay': t['starts']['weekDay'], 'startHour': t['starts']['hours'], 'durationHours': t['duration']['hours'],
                           'name': t['name']} for t in tt] or None}


tres = {}
for o in by_cls['TenementResident']:
    t = full(o)
    if t: tres[t['resident']['name'].strip()] = t
rent_by_name = {r['name'].strip(): r for r in rent}
tenants = []
for name in sorted(set(tres) | set(rent_by_name)):
    r = rent_by_name.get(name); t = tres.get(name)
    e = {'name': name, 'inCharactersRent': bool(r), 'inTenementResident': bool(t)}
    if t:
        e['id'] = t['resident']['ID']
        e['assetName'] = t['m_Name']
        e['incomeOC'] = t['incomeOc']; e['incomeRM'] = t['incomeRm']
        e['apartmentSizes'] = [n for n, k in (('small', 'smallApartment'), ('medium', 'mediumApartment'), ('large', 'largeApartment')) if t[k]]
        e['otherResidents'] = [x['name'] for x in t['otherResidents']]
        e['minRequirements'] = {
            'bathroom': en('bathroom', t['bathroomMin']), 'walls': en('walls', t['wallMin']), 'heating': en('heating', t['heatingMin']),
            'water': en('water', t['waterMin']), 'kitchen': en('kitchen', t['kitchenMin']), 'balcony': en('balcony', t['balconyMin']),
            'electricity': bool(t['electricity']), 'elevator': en('elevator', t['elevator']), 'stairs': en('stairs', t['stairsMin']),
            'basement': en('basement', t['basementMin']), 'basementSauna': en('basementSauna', t['basementSaunaMin']),
            'outerWalls': en('outerWalls', t['outerWallsMin']), 'courtyard': en('courtyard', t['courtyardMin']), 'mine': en('mine', t['mineMin'])}
        e['flags'] = {'cantUpgradeApartment': bool(t['cantUpgradeApartment']), 'disableEvictButton': bool(t['disableEvictButton'])}
        e['tenementEventCount'] = len(t['tenementEvents'].get('tenementEvents') or [])
    if r:
        e.setdefault('id', r['id'])
        e['rentRecord'] = {'incomeByLevel': [r['Income%d' % i] for i in range(1, 7)], 'method': r['Method'],
                           'minCondition': r['MinCondition'], 'maxCondition': r['MaxCondition'], 'smallestApartment': r['Smallest'],
                           'biggestApartment': r['Biggest'], 'floorMin': r['FloorMin'], 'floorMax': r['FloorMax'],
                           'minBathroom': r['MinBathroom'], 'electricity': r['Electricity'], 'minHeating': r['MinHeating'],
                           'kitchen': r['Kitchen'], 'water': r['Water'], 'family': [r['Family%d' % i] for i in range(1, 5) if r['Family%d' % i] != 'None']}
    e['behavior'] = sched(nb_by_id.get(e.get('id')))
    tenants.append(e)
out['tenants'] = tenants
out['notes']['tenants'] = ('Merged by name. TenementResident (31 assets) holds the requirements as numbers; enum names come from UpgradeType IL '
                           '(levels Bare<Makeshift<Shabby<Decent<Fine<Luxurious; heating/kitchen start at None). CharactersRent (11) holds income by '
                           'level and payment method. NPCBehavior.json start scene/position exists for only 8 NPCs; tenants arrive by events, so "behavior" is mostly null. '
                           'Apartment flags: small/medium/large (a resident may accept several).')

# ================= power =================
# machines: _Power head (Type, RequiresFuel, PowerInput, isGenerator, powerConsumption) via cut typetree
class Cut:
    """Cut typetree: read a class only up to one field (nodes are shared objects, so the full child list is kept and re-sliced)."""
    def __init__(self, cls):
        self.n = gen.get_nodes_up('Assembly-CSharp', cls); self.ch = list(self.n.m_Children); self.names = [c.m_Name for c in self.ch]
        self.ps = self.ch[self.names.index('_Power')] if '_Power' in self.names else None
        self.psch = list(self.ps.m_Children) if self.ps is not None else None

    def read(self, o, upto, ps_keep=None):
        if self.ps is not None: self.ps.m_Children = self.psch[:ps_keep] if ps_keep else self.psch
        self.n.m_Children = self.ch[:self.names.index(upto) + 1]
        return o.read_typetree(nodes=self.n, check_read=False)


def tail_float(b, i): return struct.unpack('<f', b[i:i + 4])[0]


mach_power = []
seen_mach = set()
for cls in ('manufacturing', 'manufacturingProcess', 'Generator', 'Dishwasher'):
    objs_c = by_cls[cls]
    if not objs_c: continue
    cut = Cut(cls)
    for o in objs_c:
        try:
            t = cut.read(o, 'Recipes')
            p = cut.read(o, '_Power', 5)['_Power'] if cut.ps is not None else {'Type': -1, 'RequiresFuel': 0, 'PowerInput': 0, 'isGenerator': 0, 'powerConsumption': None}
        except Exception as ex:
            print('skip', cls, o.path_id, ex); continue
        go = o.read(check_read=False).m_GameObject.m_PathID
        r = root_go(go)
        e = {'machine': t['ManuName'].strip(), 'class': cls, 'rootPrefab': goname(r), 'quality': round(t['EquipmentQuality'], 2),
             'recipeTypes': [RECIPE_TYPES[x] if x < len(RECIPE_TYPES) else x for x in t['Recipes']],
             'buyAs': prefab2furn.get(r, []), 'powerType': POWERTYPE[p['Type']] if 0 <= p['Type'] < 3 else p['Type'],
             'requiresFuel': bool(p['RequiresFuel']), 'powerInput': bool(p['PowerInput']), 'isGenerator': bool(p['isGenerator']),
             'powerConsumptionW': p['powerConsumption']}
        raw = o.get_raw_data()
        if cls == 'Generator':
            pg, lk, sg = struct.unpack('<iii', raw[-12:])
            e['powergenerationW'] = pg; e['linkToGrid'] = bool(lk); e['showGridStatus'] = bool(sg)
            e['fuelCategories'] = re.findall(rb'(?<=\x00\x00)(Diesel|Charcoal|Wood|Gas|Fuel|Liquid Container|Battery)(?=\x00)', raw)
            e['fuelCategories'] = sorted({x.decode() for x in e['fuelCategories']})
        if cls == 'Dishwasher':
            i = raw.rfind(b'\x02\x00\x00\x00\x04\x00\x00\x00Food')
            if i >= 0:
                j = i + 8 + 4 + 4 + 6 + 2   # after 'Food',len,'Liquid' + padding
                j = raw.find(b'Liquid', i) + 6
                j = (j + 3) & ~3
                ptpo, dpo, mn, mx = struct.unpack('<ffii', raw[j:j + 16])
                k = raw.find(b'Dishwashing powder')
                e['dishwasher'] = {'blacklistCategories': ['Food', 'Liquid'], 'whitelistCategories': [],
                                   'processTimePerOC': round(ptpo, 3), 'failChancePerOC': round(dpo, 6),
                                   'minProcessTime': mn, 'maxProcessTime': mx, 'washingPowder': 'Dishwashing powder',
                                   'washingPowderId': struct.unpack('<i', raw[k + 24:k + 28])[0] if k > 0 else None}
        key = (e['machine'], e['rootPrefab'], cls)
        if key in seen_mach: continue
        seen_mach.add(key)
        mach_power.append(e)
mach_power.sort(key=lambda e: (e['machine'], e['rootPrefab'] or ''))

# listeners (consumers): W per furniture
cons = {}
for o in by_cls['PowerGridListener']:
    try: t = o.read_typetree(nodes=gen.get_nodes_up('Assembly-CSharp', 'PowerGridListener'), check_read=False)
    except Exception: t = full(o)
    if not t: continue
    go = t['m_GameObject']['m_PathID']
    r = root_go(go) if go else None
    rn = goname(r) if r else None
    titles = prefab2furn.get(r, [])
    e = {'prefab': rn, 'furniture': titles, 'watts': t['PowerConsumption'], 'onAtStart': bool(t['On'])}
    cons[(rn, t['PowerConsumption'])] = e
consumers = sorted(cons.values(), key=lambda e: (e['watts'] == 0, e['furniture'][0] if e['furniture'] else 'zz' + (e['prefab'] or '')))
tenement_upgrade_nodes = [e for e in consumers if e['prefab'] and e['prefab'].startswith('Upgrade_')]
appliances = [e for e in consumers if not (e['prefab'] or '').startswith('Upgrade_')]
joined = [e for e in appliances if e['furniture']]
unjoined = [e for e in appliances if not e['furniture']]

# batteries
bat = []
for o in by_cls['BatteryPowerSource']:
    t = full(o)
    if not t: continue
    go = t['m_GameObject']['m_PathID']; r = root_go(go) if go else None
    bat.append({'prefab': goname(r) if r else None, 'furniture': prefab2furn.get(r, []), 'fuelType': [n for b, n in ((1, 'ItemLiquidData'), (2, 'ItemAmmoData (charge)'), (4, 'ItemPerishableData')) if t['fuelType'] & b] or t['fuelType'],
                'fuelDrainPerHour': t['fuelDrainPerHour'], 'powerBalancePerStackW': t['powerbalanceperstack'], 'bidirectional': bool(t['bidirectional'])})

# subscriptions
subs = []
for o in by_cls['ElectricitySubscription']:
    t = full(o)
    if t: subs.append({'name': t['subscriptionName'], 'id': t['id'], 'gridName': t['gridName'], 'costOC': t['cost']['OC'], 'costRM': t['cost']['RM'],
                       'paymentTimeDays': t['paymentTime'], 'invoicingIntervalDays': t['invoicingInterval']})

# tenement electricity upgrades from res.json
tup = []
for a in res:
    if a['cls'] != 'TenementUpgrade': continue
    d = a['data']
    if d.get('upgradeTenementElectricity') or d.get('upgradeElectricity'):
        tup.append({'name': d['m_Name'], 'path': d['addressableAssetPath'].split('Upgrades/')[-1],
                    'tenementElectricity': en('tenementElectricity', d['tenementElectricityType']) if d['upgradeTenementElectricity'] else None,
                    'apartmentElectricityOn': (bool(d['electricityType']) if d['upgradeElectricity'] else None),
                    'priceStartOC': d['priceStartOC'], 'priceFinalRM': d['priceFinalRM'], 'value': d['value'], 'requiredTimeHours': d['requiredTimeHours'],
                    'requiredItems': [[x['Item']['name'], x['itemAmount']] for x in d['requiredItems']]})
tup.sort(key=lambda e: (e['path']))

# difficulty electricity multipliers (DifficultyController in level0)
diffs = []
for x in scan:
    if x['cls'] == 'DifficultyController':
        for d in x['data']['difficulties']:
            diffs.append({'difficulty': d['difficultyName'], 'electricityPriceMultiplier': MULT.get(d['electricityPrice'], d['electricityPrice']),
                          'electricityAmountMultiplier': MULT.get(d['electricityAmount'], d['electricityAmount'])})
        break

out['power'] = {
    'consumersWatts': joined, 'consumersUnjoined': unjoined, 'tenementUpgradeNpcNodes': tenement_upgrade_nodes,
    'machines': mach_power,
    'generators': [e for e in mach_power if e['class'] == 'Generator'],
    'batteries': bat, 'subscriptions': subs, 'tenementElectricityUpgrades': tup, 'difficultyElectricity': diffs,
    'priceLogic': {
        'formula': 'cost_OC = round( kWh_used * electricityPriceMultiplier ), kWh_used = -cumulativeBalance/1000',
        'detail': ('IL: PowerGrid.MinutePassed adds (minutes/3600) * NetBalance each game minute to cumulativeBalance (watt-hours, negative when the '
                   'grid consumes); PowerGridsController.SavedGrid.GetElectricityCost = cumulative * -1 / 1000 (so OC per kWh at base), x '
                   'DifficultyInfo.GetElectricityPrice (multiplier table DefaultMultiplier: Default 1x, Disabled 0, Quarter .25 ... Fourfold 4). '
                   'ElectricitySubscription.GetCost returns that OC amount; the subscription asset cost field (1 OC) is not used there. '
                   'Base price is therefore 1 OC per kWh; no per-tier price table exists.'),
        'source': 'IL PowerGrid.MinutePassed, SavedGrid.GetElectricityCost, DifficultyInfo.GetElectricityPrice'}}
out['notes']['power'] = ('Watts from PowerGridListener.PowerConsumption joined to Furniture titles through the prefab root; "onAtStart" = default switch state. '
                         'Machines: PowerSource.powerConsumption (head of _Power read via cut typetree; PowerConsumptionIdle could not be read, the typetree drifts '
                         'inside Fuel). Generator powergeneration read from the last bytes of the component. Negative = consumer (Compressor -750). '
                         'Scene-placed listeners in level files are not scanned. Battery drain: fuelDrainPerHour units of ammo(charge) per game hour per stack (IL: /3600 per second); '
                         'each active stack adds powerbalanceperstack W.')

# ================= dismantle =================
dis = []
for a in furn:
    d = a['data']; lst = []
    for x in d['dismantleItems']:
        if x['item']['name']:
            lst.append({'item': x['item']['name'], 'itemId': x['item']['ID'], 'amount': x['amount']})
        elif x['furniture']['m_PathID'] in FUR_BY_PATH:
            f = FUR_BY_PATH[x['furniture']['m_PathID']]
            lst.append({'furniture': f['title'] or f['m_Name'], 'amount': x['amount']})
        elif x['furnitureGroup']['m_PathID']:
            lst.append({'furnitureGroup': x['furnitureGroup']['m_PathID'], 'amount': x['amount']})
    dis.append({'furniture': d['title'] or d['m_Name'], 'priceOC': d['priceOC'], 'priceRM': d['priceRM'], 'category': d['category'],
                'dismantleItems': lst})
dis.sort(key=lambda e: e['furniture'])
out['dismantle'] = {'furniture': dis, 'count': len(dis), 'withItems': sum(1 for e in dis if e['dismantleItems'])}
out['notes']['dismantle'] = 'Furniture.dismantleItems; entries that reference another furniture (not an item) carry "furniture". Same title may appear for several variants. Furniture category is a raw enum number.'

# ================= trees =================
TREES = ['Pine Tree', 'Spruce Tree', 'Juniper Tree', 'Apple Tree']
trees = {}
for k in TREES:
    g = grow.get(k)
    if g: trees[k] = {'growSeconds': g['grow'], 'dayOnly': bool(g['dayOnly']),
                      'grownYield': [{'item': n, 'min': a, 'max': b} for n, _i, a, b in g['grown']],
                      'fruit': (lambda f: {'nodes': len(f), 'item': f[0][0], 'min': f[0][2], 'max': f[0][3], 'fullGrownSeconds': f[0][4], 'regrowSeconds': f[0][5]} if f else None)(g['fruit'])}
WOOD_OUT = re.compile(r'^(Wood Log|Plank|Junk Wood|Sawdust|Firewood|Charcoal)$', re.I)
WOOD_IN = re.compile(r'^(Wood Log|Plank|Junk Wood|Firewood)$', re.I)
mach_by_type = collections.defaultdict(list)
for m in machines:
    for t in m['types']: mach_by_type[RECIPE_TYPES[t]].append(m['name'])
wood_recipes = []
for r in recipes:
    ins = [(x['Key']['name'], x['Value']) for x in r['input']]; outs = [(x['Key']['name'], x['Value']) for x in r['output']]
    if any(WOOD_IN.search(n) for n, _ in ins) or any(WOOD_OUT.search(n) for n, _ in outs):
        wood_recipes.append({'id': r['ID'], 'name': r['Name'], 'type': r['Type'], 'machines': sorted(set(mach_by_type.get(r['Type'], []))),
                             'input': [{'item': n, 'amount': v} for n, v in ins], 'output': [{'item': n, 'amount': v} for n, v in outs],
                             'timeSeconds': r['ProcessTime'], 'failChance': r['FailChance'], 'skill': r['RelevantSkill'], 'minSkill': r['MinimumSkill']})
out['trees'] = {'trees': trees, 'woodRecipes': wood_recipes}
out['notes']['trees'] = ('Yields are what the plant gives when grown/harvested (grow.json); felling vs. growing not separately stored. grow time in game seconds. '
                         'woodRecipes = recipes that use log/plank/junk wood/firewood as input or make log/plank/junk wood/sawdust/firewood/charcoal (sawdust as a mere ingredient is ignored).')

# ================= hidden =================
flagged = [{'id': r['ID'], 'name': r['Name'], 'type': r['Type'], 'useOnlyStolenItems': r['useOnlyStolenItems'],
            'allowedNonStolenItemsIds': r['allowedNonStolenItemsIds'], 'keepItemOwnerOnFail': r['keepItemOwnerOnFail'], 'disableJunkSpawn': r['disableJunkSpawn']}
           for r in recipes if r['useOnlyStolenItems'] or r['allowedNonStolenItemsIds'] or r['keepItemOwnerOnFail'] or r['disableJunkSpawn']]
bott = []
for r in recipes:
    if r['Type'] != 'Bottler': continue
    ins = [(x['Key']['name'], x['Value']) for x in r['input']]
    bott.append({'id': r['ID'], 'name': r['Name'], 'machines': sorted(set(mach_by_type.get('Bottler', []))),
                 'input': [{'item': n, 'amount': v} for n, v in ins], 'output': [{'item': x['Key']['name'], 'amount': x['Value']} for x in r['output']],
                 'outputFail': [{'item': x['Key']['name'], 'amount': x['Value']} for x in r['outputFail']],
                 'needsLabel': any('label' in n.lower() for n, _ in ins), 'needsGlue': any(n == 'Glue' for n, _ in ins),
                 'timeSeconds': r['ProcessTime'], 'failChance': r['FailChance']})
alt = []
for a in furn:
    d = a['data']
    if d['alternativePrefabs'] or d['skins']:
        alt.append({'furniture': d['title'] or d['m_Name'], 'alternativePrefabs': [goname(x['prefab']['m_PathID']) for x in d['alternativePrefabs']],
                    'skins': [s['id'] for s in d['skins']]})
alt.sort(key=lambda e: e['furniture'])
variants = []
vm = None
try:
    env2 = UnityPy.load(os.path.join(D, 'resources.assets'))
    for o in env2.objects:
        if o.type.name == 'MonoBehaviour' and cls_of(o) == 'ItemVariantManager':
            env2.typetree_generator = gen; vm = o.read_typetree(); env2.typetree_generator = None; break
except Exception as ex:
    vm = None
if vm:
    for c in vm['variantCategories']:
        variants.append({'category': c['category'], 'defaultName': c['defaultName'], 'itemCategory': c['itemCategory'] or None,
                         'variants': [{'name': v['name'], 'item': v['item']['name'], 'itemId': v['item']['ID']} for v in c['variants']]})
item_variants = [{'item': i['Title'], 'id': i['ID']} for i in items if any(m.get('$type') == 'OS.Items.ItemVariantData' for m in (i.get('Meta') or []))]
dw = [e for e in mach_power if e['class'] == 'Dishwasher']
out['hidden'] = {
    'dishwasher': {'machines': dw, 'facts': [
        'Dishwasher (class Dishwasher) builds its recipes at runtime for owned (stolen) items in the input; IL sets useOnlyStolenItems=true, keepItemOwnerOnFail=true, disableJunkSpawn=true.',
        'Dishwashing powder (1 per run) is an extra input; items in the blacklist categories (Food, Liquid) are refused.',
        'Run time = item base value x processTimePerOC, clamped to min..max process time; fail chance = item base value x failChancePerOC, clamped 0..0.99 (IL GenerateRecipe).',
        'Furniture text: "You can use this to wash away the ownership of the items" (Dishwasher, Commercial Dishwasher).'],
        'source': 'IL Dishwasher.GenerateRecipe/CheckItems + prefab fields'},
    'recipeFlagsInRecipesJson': {'recipesWithFlags': flagged, 'count': len(flagged),
                                 'note': 'useOnlyStolenItems / allowedNonStolenItemsIds / keepItemOwnerOnFail / disableJunkSpawn are false/empty in all 935 shipped recipes unless listed; the flags are only set by code for dishwasher recipes.'},
    'bottler': {'recipes': bott, 'count': len(bott), 'machines': sorted(set(mach_by_type.get('Bottler', [])))},
    'furnitureAlternativesAndSkins': alt,
    'itemVariantManager': variants, 'itemsWithVariantData': item_variants}
out['notes']['hidden'] = 'Alternative prefab names are the prefab GameObject names (not display names). Skins are ids (e.g. Squares, Comfy). Aquarium->algae link and similar are not in data.'

# ================= farming + fuel =================
plants = []
for k, g in sorted(grow.items()):
    plants.append({'plant': k, 'growSeconds': g['grow'], 'growHours': round(g['grow'] / 3600, 2), 'dayOnly': bool(g['dayOnly']),
                   'grown': [{'item': n, 'min': a, 'max': b} for n, _i, a, b in g['grown']],
                   'fruit': (lambda f: {'nodes': len(f), 'item': f[0][0], 'min': f[0][2], 'max': f[0][3], 'fullGrownSeconds': f[0][4], 'regrowSeconds': f[0][5]} if f else None)(g['fruit'])})
# GrowItem assets (seed and fail/spoil data) from res.json
gi = {}
for a in res:
    if a['cls'] != 'GrowItem': continue
    d = a['data']
    it = d['item']['item']['name']
    if not it: continue
    gi.setdefault(it, {'item': it, 'seed': d['seedItem']['item']['name'] or None, 'fullGrownSeconds': d['fullGrownAge'], 'regrowAfterSeconds': d['startGrowAgain'],
                       'spoilSeconds': d['spoilTime'], 'spoiledItem': d['spoiledItem']['item']['name'] or None})
af = collections.defaultdict(list)
for x in scan:
    if x['cls'] == 'Autofarm':
        af[x['go']].append(x)
autofarm = []
for go, xs in sorted(af.items()):
    d0 = xs[0]['data']
    autofarm.append({'name': go, 'count': len(xs), 'scenes': sorted({x['scene'] for x in xs}), 'growPercentageMin': d0['growPercentageMin'], 'growPercentageMax': d0['growPercentageMax'],
                     'plantInOrder': bool(d0['plantInOrder']),
                     'replantTimes': [{'weekDay': r['weekDay'], 'hour': r['hours']} for r in d0['replantTimes']] or None,
                     'positions': [x['pos'] for x in xs][:6]})
fuel = []
for i in items:
    for m in i.get('Meta') or []:
        if m.get('$type') == 'OS.Items.ItemFueldata':
            bi = m.get('burntItem') or {}
            fuel.append({'item': i['Title'], 'id': i['ID'], 'burntime': m['burntime'], 'burnMinutesPerItem': round(m['burntime'] / 60, 2),
                         'burnHoursPerItem': round(m['burntime'] / 3600, 3), 'burntItem': bi.get('name') or None, 'burntItemAmount': m.get('burntItemAmount')})
fuel.sort(key=lambda e: -e['burntime'])
out['farming'] = {'plants': plants, 'growItems': sorted(gi.values(), key=lambda e: e['item']), 'autofarm': autofarm, 'furnaceFuel': fuel,
                  'fuelNotes': ('Fuel.Consume IL: BurnTimeRemaining += burntime * itemAmount * BurnTimeFactor (liquids: burntime * liquidAmount * factor); '
                                'Fuel.DeltaSeconds(int) subtracts elapsed game SECONDS. So burntime is game seconds per item at factor 1 (hours = burntime/3600; '
                                'minutes = burntime/60). Items without ItemFueldata that are accepted as fuel burn 60 s each. Ash/burnt item = burntItem x burntItemAmount per item. '
                                'BurnTimeFactor is a per-stove field that could not be read (typetree drift in Fuel); assume 1 unless noted.'),
                  'autofarmNotes': 'Autofarm = scene object (63 in level files) driving a Growing bed: growPercentageMin/Max = growth stage range of plants it replants; replantTimes = weekday/hour when it replants. Plants themselves come from the child GrowingSpots.'}
out['notes']['farming'] = 'Plants: grow.json (grow = game seconds to full growth, dayOnly = only grows in daylight). growItems from GrowItem assets: seed, regrow and spoil times.'

# ================= write + summary =================
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('tenants', len(tenants), '(with requirements %d, with rent record %d)' % (sum(1 for e in tenants if e['inTenementResident']), sum(1 for e in tenants if e['inCharactersRent'])))
print('power: consumers joined', len(joined), 'unjoined', len(unjoined), 'upgrade nodes', len(tenement_upgrade_nodes), 'machines', len(mach_power),
      'generators', len(out['power']['generators']), 'batteries', len(bat), 'subs', len(subs), 'tenement elec upgrades', len(tup))
print('dismantle furniture', len(dis), 'with items', out['dismantle']['withItems'])
print('trees', list(trees), 'wood recipes', len(wood_recipes))
print('hidden: flagged recipes', len(flagged), 'bottler', len(bott), 'alt/skin furniture', len(alt), 'variant cats', len(variants))
print('farming: plants', len(plants), 'growItems', len(gi), 'autofarm kinds', len(autofarm), 'fuels', len(fuel))
