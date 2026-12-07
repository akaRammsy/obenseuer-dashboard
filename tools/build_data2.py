"""Build dashboard data from the installed game (Obenseuer 0.5.19): StreamingAssets JSON + extracted MonoBehaviours."""
import json, re, sys, collections, os
sys.stdout.reconfigure(encoding='utf-8')
GD, SP, OUT = sys.argv[1], sys.argv[2], sys.argv[3]   # gamedata dir, scratchpad dir, output json
def lj(p, enc=None):
    b = open(p, 'rb').read()
    if enc is None: enc = 'utf-16' if b[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig'
    return json.loads(b.decode(enc))
ITEMS = {i['ID']: i for i in lj(f'{GD}/Items.json')}
BYNAME = {}
for i in ITEMS.values(): BYNAME.setdefault(i['Title'].lower(), i)
RECIPES = lj(f'{GD}/Recipes.json')['Recipes']
SPAWN = {s['Name']: s for s in lj(f'{GD}/StorageSpawnCategory.json')['$content'] if s['Name']}
RENT = lj(f'{GD}/CharactersRent.json')
TRAD = json.load(open(f'{SP}/gd/traders.json', encoding='utf-8'))
RES = json.load(open(f'{SP}/gd/res.json', encoding='utf-8'))
L10 = json.load(open(f'{SP}/gd/level10.json', encoding='utf-8'))
MKT = json.load(open(f'{SP}/gd/markets.json', encoding='utf-8'))
GROW = json.load(open(f'{SP}/gd/grow.json', encoding='utf-8'))            # grow_data.py: harvest per plant
MSTOCK = json.load(open(f'{SP}/gd/market_stock.json', encoding='utf-8'))  # market_stock.py: what market scenes stock

STATION = {'Basic':'By hand','Oven':'Oven','Stove':'Stove','Mashing':'Mashing tun','Fermenter':'Fermenter','Distillery':'Distillery','Grinder':'Meat grinder',
 'Machining':'Metalworking lathe','ChemicalLab':'Chemistry lab','ChemicalRefinery':'Chemical refinery','Woodworking':'Woodworking bench','Microwave':'Microwave',
 'CoffeeMaker':'Coffee maker','PaperWork':'Printing press / printer','Engineering':'Engineering desk','Electronics':'Electronics bench','Furnace':'Furnace',
 'Printer3D':'3D printer','Compost':'Composter','Kitchen':'Kitchen','Malting':'Malter','Sewing':'Sewing machine','Crusher':'Crusher','Loom':'Loom','Anvil':'Anvil',
 'Bottler':'Bottle corker','Press':'Press','Misc':'Plate press'}
GROUP = {'Basic':'Food','Oven':'Food','Stove':'Food','Grinder':'Food','Microwave':'Food','CoffeeMaker':'Food','Kitchen':'Food',
 'Mashing':'Brewing','Fermenter':'Brewing','Distillery':'Brewing','Malting':'Brewing','Bottler':'Brewing',
 'Furnace':'Metalwork','Anvil':'Metalwork','Machining':'Metalwork','Press':'Metalwork','Misc':'Metalwork',
 'Woodworking':'Materials','Crusher':'Materials','Loom':'Materials','Sewing':'Materials','Printer3D':'Materials','Compost':'Materials',
 'ChemicalLab':'Chemistry & paper','ChemicalRefinery':'Chemistry & paper','PaperWork':'Chemistry & paper','Engineering':'Chemistry & paper','Electronics':'Electronics'}

used = set()
def take(lst, scale=1):
    out = []
    for e in lst or []:
        k = e['Key']['ID']
        if k not in ITEMS: continue
        used.add(k); out.append([k, round(e['Value'] * scale, 4)])
    return out
R = []
for r in RECIPES:
    if r['Type'] not in STATION: continue
    ins = {e['Key']['ID']: e['Value'] for e in r['input']}
    mx = max(ins.values()) if ins else 1
    sc = 1 / mx if 0 < mx < 1 else 1
    o = dict(id=r['ID'], n=r['Name'].replace('  ', ' ').strip(), st=STATION[r['Type']], g=GROUP[r['Type']], sk=r.get('RelevantSkill') or '',
             i=take(r['input'], sc), o=take(r['output'], sc), fo=take(r['outputFail'], sc), f=round(r['FailChance'], 4))
    if not o['o']: continue
    if r.get('ProcessTime'): o['t'] = round(r['ProcessTime'] / 60, 2); o['ts'] = 'game'
    if r.get('MinimumSkill'): o['ms'] = r['MinimumSkill']
    if r.get('RecipeRequired'): o['req'] = 1
    if sc != 1: o['sc'] = round(sc, 2)
    R.append(o)

# farm plots from the game files: Grow* recipes give seed -> plant; the plant item's ItemGrowdata gives the grow time;
# the plant's 'grow' component (grow_data.py) gives the harvest: grownItems min..max per plant, or fruit nodes for bushes and vines.
def _norm(s): return re.sub(r'[^a-z]', '', re.sub(r'\b(plant|stalk|tree|bush|vine)\b', '', s.lower()))
GROWN = {_norm(k): v for k, v in GROW.items()}
def growtime(iid):
    for mt in ITEMS.get(iid, {}).get('Meta') or []:
        if mt.get('$type') == 'OS.Items.ItemGrowdata': return mt.get('growtime') or 0, mt.get('growOnlyDuringDay')
    return 0, False
FSTATION = {'Grow': 'Farm plot', 'GrowVines': 'Vine farm', 'GrowAquatic': 'Water farm', 'GrowMushrooms': 'Mushroom farm'}
fid, seen = 900000, set()
for r in RECIPES:
    if r['Type'] not in FSTATION or not r['input'] or not r['output']: continue
    seed = r['input'][0]['Key']['ID']; plant = r['output'][0]['Key']['ID']
    if seed not in ITEMS or plant not in ITEMS: continue
    g = GROWN.get(_norm(ITEMS[plant]['Title']))
    if not g: continue
    secs, day = growtime(plant)
    if g['grown']:
        main = [x for x in g['grown'] if x[0] != 'Plant Matter' and x[3] > 0]
        if not main: continue
        pid_, amt, rng = main[0][1], (main[0][2] + main[0][3]) / 2, f"{main[0][2]}–{main[0][3]}"
        extra = [[x[1], (x[2] + x[3]) / 2] for x in g['grown'] if x is not main[0] and x[3] > 0 and x[1] in ITEMS]
        regrow = 0
    elif g['fruit']:
        fr = [x for x in g['fruit'] if x[3] > 0]
        if not fr: continue
        pid_, amt = fr[0][1], sum((x[2] + x[3]) / 2 for x in fr); rng = f"{len(fr)} × {fr[0][2]}–{fr[0][3]}"
        secs += fr[0][4] or 0; extra = []
        regrow = round((fr[0][5] or fr[0][4]) / 3600, 1) if (fr[0][5] or fr[0][4]) else 0
    else: continue
    if pid_ not in ITEMS or not secs or (seed, pid_) in seen: continue
    seen.add((seed, pid_)); used.update([seed, pid_]); fid += 1
    st_ = ITEMS[seed]['Title']; replant = not re.search(r'seed|cone|nut', st_, re.I) and r['Type'] != 'GrowMushrooms'
    rec = dict(id=fid, n=f'Grow {ITEMS[pid_]["Title"]}' + (f' (replant {st_})' if replant else ''), st=FSTATION[r['Type']], g='Farming', sk='Farming',
               i=[[seed, 1]], o=[[pid_, amt]] + extra, fo=[], f=0, t=secs / 60, hv=rng)   # hv: harvest range per plant (the page shows it in each language)
    if day: rec['day'] = 1
    if regrow: rec['rg'] = regrow
    R.append(rec)

_fc = collections.Counter(x['n'] for x in R if x['g'] == 'Farming')
for x in R:
    if x['g'] == 'Farming' and _fc[x['n']] > 1 and '(' not in x['n']: x['n'] += f" ({ITEMS[x['i'][0][0]]['Title']})"
# slaughter outputs (item action 'Slaughter': ItemsToSpawn; needs an axe)
SLAUGHTER = {}
for it in ITEMS.values():
    for a_ in it.get('Actions') or []:
        if a_.get('Type') == 'Slaughter' and a_.get('ItemsToSpawn'):
            c_ = collections.Counter(x['ID'] for x in a_['ItemsToSpawn'] if x['ID'] in ITEMS)
            SLAUGHTER[it['Title']] = [[k, v] for k, v in c_.items()]; used.update(c_); used.add(it['ID'])
# ---------- traders ----------
SCENE = {'Open Sewer Tenement':'Residential market square','Interior Tenement A':'Tenement A','Interior Tenement B':'Tenement B (Passmore)',
 'Interior Tenement Deekula C':'Deekula C','Interior Tenement General Store':'One Stop Shop','Interior Tenement Speakeasy':'Speakeasy, Tenement A basement',
 'Interior Tenement Gatehouse':'Gatehouse jail','Interior Mines Shroom Farm Apartment':'Mines shroom farm','Interior Mines Canteen':'Mines canteen',
 'Interior Mines Office':'Mines office','Interior Mines Potato Mine':'Potato Mine (Mines)','Open Sewer Mines':'Mines','Open Sewer Bazaar':'Bazaar streets'}
def scene_label(s): return SCENE.get(s, re.sub(r'^Interior Bazaar ', 'Bazaar: ', s))
NICK = {'Interior Tenement Speakeasy':'Pentti Penttilä','Interior Tenement Gatehouse':'Colton','Interior Mines Canteen':'Anna Markkanen (Canteen)',
 'Interior Bazaar Slum Shack 5':'Slum shack 5 (meat & flour buyer)','Interior Bazaar Metal Shop':'Metal Shop','Interior Bazaar Gold Shop':'Torsten (Gold Jewellery Store)',
 'Interior Bazaar Butchershop':'Butcher shop','Interior Bazaar Ratfighting Arena':'Rat fighting arena','Interior Bazaar Pawn':'Pawn Shop'}
def liquids_of(s):   # liquids come inside bottles/canisters: MetaValues.liquid.liquidItems
    return {l['ID'] for l in (((s.get('MetaValues') or {}).get('liquid') or {}).get('liquidItems') or []) if isinstance(l, dict) and l.get('ID') in ITEMS}
def pool_of(stock):
    ids = set()
    if not stock: return ids
    if stock.get('spawnItemsFromCategory') and stock.get('itemSpawnCategory') in SPAWN:
        s = SPAWN[stock['itemSpawnCategory']]; ids |= set(s['ItemCommon']) | set(s['ItemRare']) | liquids_of(s)
    for e in stock.get('customItemsToSpawn') or []:
        it = (e.get('itemReference') or e.get('item') or e.get('Item') or {}) if isinstance(e, dict) else {}
        if isinstance(it, dict) and it.get('ID') in ITEMS: ids.add(it['ID'])
    return {i for i in ids if i in ITEMS}
TR, pools, seen = [], [], {}
for t in TRAD:
    if 'Test Map' in t['scene'] or '_error' in t: continue
    st = t.get('stock') or {}
    name = (t.get('title') or '').strip() or NICK.get(t['scene']) or (st.get('itemSpawnCategory') if st.get('spawnItemsFromCategory') else '') or (t['go'] if t['go'] not in ('Trade',) else '') or scene_label(t['scene'])
    if t['scene'] == 'Interior Bazaar Gold Shop': name = 'Torsten (Gold Jewellery Store)'
    if t['scene'] == 'Interior Bazaar Mentti A' and not t.get('title'): name = 'Ari Pulsunmäki'
    key = (name, round(t['basePurchasePrice'], 3), round(t['baseSellPrice'], 3))
    pool = pool_of(st)
    if key in seen:
        k = seen[key]; pools[k] |= pool
        if scene_label(t['scene']) not in TR[k]['loc']: TR[k]['loc'] += ' · ' + scene_label(t['scene'])
        TR[k]['scenes'].append(t['scene']); continue
    oh = t.get('openingTimes') or {}
    days = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
    hours = [[oh.get(f'opensOn{d}', 0), oh.get(f'closesOn{d}', 24)] for d in days]
    seen[key] = len(TR)
    TR.append(dict(n=name, loc=scene_label(t['scene']), scenes=[t['scene']], bx=round(t['basePurchasePrice'], 3), sx=round(t['baseSellPrice'], 3),
                   bc='RM' if t['purchasePriceMode'] == 0 else 'OC', sc='RM' if t['sellPriceMode'] == 0 else 'OC',
                   cats=t.get('allowedCategories') or [], forb=t.get('forbiddenCategories') or [], money=[t['traderMoneyAmountMin'], t['traderMoneyAmountMax']],
                   stolen=t.get('buysStolen', False), spf=t.get('stolenPriceFactor'), hours=hours, cert=t['scene'] == 'Interior Bazaar Gold Shop'))
    pools.append(pool)
# vending machines (scene level10 = Deekula C etc.) and markets
for v in [x for x in L10 if x['cls'] == 'VendingMachine'] + [x for x in MKT if x['cls'] == 'VendingMachine']:
    items = v['data'].get('sellableItems') or []
    if not items: continue
    nm = 'Vending: ' + ', '.join(sorted({e['item']['name'] for e in items if e['item']['name']}))[:60]
    bx = items[0].get('basePurchasePrice', 1.5)
    if any(t2['n'] == nm for t2 in TR): continue
    TR.append(dict(n=nm, loc='Vending machine' + (' (Deekula C / residential)' if v['file'] == 'level10' else ' (Bazaar)'), scenes=[v['file']], bx=round(bx, 3), sx=0, bc='OC', sc='OC',
                   cats=['(sells only)'], forb=[], money=[0, 0], stolen=False, spf=None, hours=None, cert=False, vend=True))
    pools.append({e['item']['ID'] for e in items if e['item']['ID'] in ITEMS})
_om = MSTOCK.get('level13', {})
OMK_IDS = {x[1] for x in _om.get('shelf', []) + _om.get('custom', []) if x[1] in ITEMS and ITEMS[x[1]]['BaseValue'] > 0}
for c, _n in _om.get('cats', []):
    if c in SPAWN: OMK_IDS |= {i for i in SPAWN[c].get('ItemCommon', []) + SPAWN[c].get('ItemRare', []) if i in ITEMS} if c == 'DiscountBasket' else set()
mk = next((m['data'] for m in MKT if m['cls'] == 'MarketShop' and m['data'].get('marketName') == 'O-Market Trade Road'), {})
TR.append(dict(n='O-Market', loc='O-Market (residential) · Mine Market', scenes=['Interior Tenement O Market'], bx=mk.get('priceFactor', 1.5), sx=0, bc='OC', sc='OC',
               cats=['(sells only; price factor and stock from the game files)'], forb=[], money=[0, 0], stolen=False, spf=None, hours=None, cert=False, market=True))
pools.append(OMK_IDS)
for p in pools: used.update(p)

# ---------- renovations (TenementUpgrade) ----------
ups = [x for x in RES if x['cls'] == 'TenementUpgrade' and isinstance(x['data'], dict) and 'm_Name' in x['data']]
pid = {(x['file'], x['path_id']): x['data']['m_Name'] for x in ups}
AREA = {'Stairwell':'Stairwell','Elevator':'Elevator','Courtyard':'Courtyard','Facade':'Facade','Sauna and pier':'Sauna & Pier','Basement':'Basement','Workshop':'Workshop',
 'Electricity':'Tenement electricity','Water':'Tenement plumbing','Heating':'Tenement heating room','Sauna':'Basement sauna','Shrooms':'Mushroom Farm','Mines':'Mines',
 'Roof':'Rooftop Greenhouse','Small-Electricity':'Apartment electricity','Small-Water':'Apartment water','Small-Heating':'Apartment heating','Small-Walls':'Walls',
 'Small-Bathroom':'Bathroom','Small-Kitchen':'Kitchen','Small-Balcony':'Balcony (front)','Large-Balcony-Back':'Balcony (back, large flats)',
 'Player-Extension-Front':'Extension front (your apartment)','Player-Extension-Back':'Extension back (your apartment)','Shop-Bathroom':'Shop bathroom'}
SEC = {'Stairwell':'Stairwell and elevator','Elevator':'Stairwell and elevator','Courtyard':'Yard','Facade':'Yard','Sauna & Pier':'Yard','Rooftop Greenhouse':'Roof'}
APT = {'Apartment electricity','Apartment water','Apartment heating','Walls','Bathroom','Kitchen','Balcony (front)','Balcony (back, large flats)','Extension front (your apartment)','Extension back (your apartment)','Shop bathroom'}
WALIAS = {'Tenement electricity':'Electricity','Sauna & Pier':'Sauna & Pier','Balcony (front)':'Other apartments - Balconies','Extension front (your apartment)':"Player's apartment - Extensions",
 'Extension back (your apartment)':"Player's apartment - Extensions",'Balcony (back, large flats)':'Other apartments - Balconies'}
RN, names = [], {}
for x in ups:
    u = x['data']; m = re.match(r'(.+)-(\d)-(.+)$', u['m_Name'])
    if not m: continue
    area_key, lvl, rk = m.group(1), int(m.group(2)), m.group(3)
    if lvl == 0: continue
    area = AREA.get(area_key, area_key)
    mats = []
    for e in u['requiredItems']:
        iid = e['Item']['ID']
        if iid in ITEMS: used.add(iid); mats.append([iid, e['itemAmount']])
    req = [pid.get((x['file'], r['m_PathID']), '') if r['m_FileID'] == 0 else '' for r in u['requiredUpgrades']]
    priced = u['priceStartOC'] > 0 or u['priceFinalRM'] > 0
    rec = dict(a=area, key=u['m_Name'], sec=SEC.get(area, 'Apartments' if area in APT else 'Basement'), lvl=lvl, rk=f"{['','I','II','III','IV','V'][lvl]} - {rk}",
               who='', reqn=[q for q in req if q], m=mats, oc=u['priceStartOC'], rm=u['priceFinalRM'],
               h=u['requiredTimeHours'], dur=f"{u['requiredTimeHours']} h", apt=area in APT, val=u['value'])
    if not priced: rec['note'] = 'In the game files but not priced yet (not buyable in 0.5.19).'
    names[u['m_Name']] = len(RN); RN.append(rec)
# contractors from the game (TenementContractor: highest level each one builds per category)
CON = [x['data'] for x in json.load(open(f'{SP}/gd/contractors.json', encoding='utf-8')) if x['cls'] == 'TenementContractor']
CFIELD = {'Tenement electricity':'maxTenementElectricityUpgrade','Tenement plumbing':'maxTenementWaterUpgrade','Tenement heating room':'maxTenementHeatingUpgrade',
 'Elevator':'maxTenementElevatorUpgrade','Stairwell':'maxTenementStairsUpgrade','Facade':'maxTenementFacadeUpgrade','Rooftop Greenhouse':'maxTenementRoofUpgrade',
 'Shop bathroom':'maxShopUpgrade','Courtyard':'maxCourtyardUpgrade','Sauna & Pier':'maxSaunaAndPierUpgrade','Basement':'maxTenementBasementUpgrade',
 'Basement sauna':'maxBasementSaunaUpgrade','Mushroom Farm':'maxBasementShroomsUpgrade','Workshop':'maxBasementWorkShopUpgrade','Mines':'maxBasementMineUpgrade'}
for r in RN:
    f = CFIELD.get(r['a'], 'maxApartmentUpgrade' if r['apt'] else None)
    can = [c['contractorName'] for c in CON if f and c.get(f, 0) >= r['lvl']]
    r['who'] = ', '.join(can) if can else ('nobody yet' if f else '')
    r['whosrc'] = 'game'
for r in RN:
    r['pi'] = [names[q] for q in r['reqn'] if q in names]; r['pu'] = [q for q in r['reqn'] if q not in names]; r['pre'] = r['reqn']

# ---------- containers for bottling (ItemLiquidData on filled containers) ----------
CONT = {}
for it in ITEMS.values():
    for mt in it.get('Meta') or []:
        if mt.get('$type') == 'OS.Items.ItemLiquidData' and mt.get('liquidMaxAmount'):
            e = mt['emptyContainerItem']['ID'] if mt.get('emptyContainerItem') else it['ID']   # no empty item = reusable vessel (glass, jar, pint)
            if ITEMS.get(e, {}).get('Title') in ('Paper Trash', None): continue
            if e not in ITEMS: continue
            c = CONT.setdefault(e, dict(n=ITEMS[e]['Title'], cap=mt['liquidMaxAmount'], m=mt.get('liquidValueFactor', 1), cv=ITEMS[e]['BaseValue'], items=[ITEMS[e]['Title']]))
            used.add(e)
cont = sorted(CONT.values(), key=lambda c: c['cap'])

# ---------- items ----------
for iid in list(used):
    for mt in ITEMS[iid].get('Meta') or []:
        if mt.get('$type') == 'OS.Items.ItemGroupData':
            for g in mt.get('itemGroup') or []:
                if g['item']['ID'] in ITEMS: used.add(g['item']['ID'])
LOOT = collections.defaultdict(list)
TRADER_CATS = {'General Store Trader','Hardware Store Stall','Flower Stall','CannedVegetablesStall','Kurahaara Stall','GiftStall','StoveFuel','AlcoholBottles','Fredrik','Svamppatrullen',
 'Anna Markkanen','OS Mining Services','Saunaklonkku','Welhö_secret','Welhö_normal','GoldShop','Pawnshop','General Store Bazaar','Broms','Keke Roinaneva','Berrystall','Vices',
 'Mikael Arnaldur','Kalle Ketku','Ari Pulsunmäki','Tonie Savisaar','Bookstore','PrisonHole','Testing'}
for name, s in SPAWN.items():
    if name in TRADER_CATS: continue
    for i in s['ItemCommon']: LOOT[i].append(name)
    for i in s['ItemRare']: LOOT[i].append(name + ' (rare)')
    for i in liquids_of(s):
        if name not in LOOT[i]: LOOT[i].append(name + ' (in a container)')
IT = {}
for iid in sorted(used):
    it = ITEMS[iid]; cats = it['Categories'] or []
    keys = {c.lower() for c in cats} | {('_item_' + it['Title']).lower(), ('item_' + it['Title']).lower()}
    v = it['BaseValue']
    buy = [[k, round(v * TR[k]['bx'], 2)] for k in range(len(TR)) if iid in pools[k] and v > 0]
    sell = []
    for k, t in enumerate(TR):
        if t['sx'] <= 0 or t.get('cert'): continue
        cl = {c.lower() for c in t['cats'] if not c.startswith('(')}
        if t['cats'] and not (cl & keys): continue
        if {c.lower() for c in t['forb']} & keys: continue
        val = v * t['sx']
        if val > 0: sell.append([k, round(val, 2)])
    sell.sort(key=lambda x: -x[1])
    e = dict(n=it['Title'], v=v, c=[c for c in cats][:5], ic=f'obenseuer/icons/{iid}.png' if os.path.exists(f'{GD}/../icons/{iid}.png') else '')
    if buy: e['b'] = buy
    if sell: e['s'] = sell[:5]
    grp = [g['item']['ID'] for mt in it.get('Meta') or [] if mt.get('$type') == 'OS.Items.ItemGroupData' for g in mt.get('itemGroup') or [] if g['item']['ID'] in ITEMS]
    if grp: e['grp'] = grp
    if LOOT.get(iid): e['loot'] = LOOT[iid][:6]
    IT[iid] = e

# ---------- risk tags ----------
def nms(lst): return [ITEMS[k]['Title'] for k, _ in lst if k in ITEMS]
def cts(lst): return {c for k, _ in lst if k in ITEMS for c in (ITEMS[k]['Categories'] or [])}
SHROOM = re.compile(r'green mushroom|glowing|^mushroom |shroom|mushroom (kilju|moonshine|wine|beer|coffee|mash|dough|sahti|ale|väkisahti|rich whiskey)', re.I)
for r in R:
    tags = []; ins, outs = nms(r['i']), nms(r['o']); oc = cts(r['o'])
    if r['n'] == 'Scam Invoice': tags.append('fraud')
    if r['n'].startswith(('Forge ', 'Blank Certificate')) or r['n'] == 'Counterfeit Money': tags.append('forgery')
    if any(SHROOM.search(n) for n in ins + outs): tags.append('shroom')
    if oc & {'Alcohol','Bottled Alcohol','Mushroom Alcohol','Distillery','Fermenter'}: tags.append('alcohol')
    if 'Methanol' in outs: tags.append('methanol')
    if any(n in ('Polonium-210','Cobalt-60','Heavy Water') for n in ins + outs): tags.append('radiation')
    if 'Smokes' in oc: tags.append('smoke')
    if 'Valuable' in oc and r['st'] in ('Furnace','Anvil','Metalworking lathe','Chemistry lab'): tags.append('valuable')
    if r['st'] in ('Meat grinder','Furnace','Crusher'): tags.append('launder')
    if tags: r['risk'] = tags

fr = next((x['data'] for x in L10 if x['cls'] == 'FakeInvoiceReceiver'), {}); cr = next((x['data'] for x in L10 if x['cls'] == 'Crime'), {})
consts = dict(freeze=fr.get('accountFreezingChance'), fineMult=cr.get('crimeFineMultiplier'), crimePerJailHour=cr.get('crimePerPrisonHour'))
furn = {f['data']['title']: [f['data']['priceOC'], f['data']['priceRM']] for f in RES if f['cls'] == 'Furniture' and isinstance(f['data'], dict) and f['data'].get('title')}
rent = [dict(n=c['name'], inc=[c[f'Income{i}'] for i in range(1, 7)], cur=c['Method'], cond=[c['MinCondition'], c['MaxCondition']], size=[c['Smallest'], c['Biggest']],
             floor=[c['FloorMin'], c['FloorMax']], bath=c['MinBathroom'], el=c['Electricity'], heat=c['MinHeating'], kit=c['Kitchen'], water=c['Water']) for c in RENT]
D = dict(ver='0.5.19 (installed game files)', items=IT, recipes=R, traders=TR, reno=RN, cont=cont, consts=consts, rent=rent,
         furn={k: v for k, v in furn.items() if re.search(r'cage|coop|aquarium|pool', k, re.I)})
D["slaughter"] = SLAUGHTER
json.dump(D, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('items', len(IT), 'recipes', len(R), 'traders', len(TR), 'reno', len(RN), 'containers', len(cont), 'consts', consts)
print('timed', sum(1 for r in R if 't' in r), 'icons', sum(1 for i in IT.values() if i['ic']), 'loot', sum(1 for i in IT.values() if i.get('loot')))
print('reno unresolved prereqs', [(r['key'], r['pu']) for r in RN if r['pu']][:5])
print('traders', [(t['n'], len(p)) for t, p in zip(TR, pools)])
