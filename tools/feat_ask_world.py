"""Ask-the-world data for the dashboard: mood sources, NPC/room locations, recipe visibility rules, timed events, sauna,
safe codes (spoiler), prison, tenement gates, ore deposits.  Read-only on the game folder.
Usage (from tools\\):  venv_unity\\Scripts\\python -I feat_ask_world.py [<...\\Obenseuer_Data>] [extracted\\feat_ask_world.json]
Env ASK_CACHE=<file.json> caches the ~2 min level scan (delete the file after a game update).
Inputs: the game's level files + resources.assets/sharedassets0.assets (UnityPy typetrees), Assembly-CSharp.dll through
  uk-mod\\tools\\ildump.exe (IL read, constants copied by hand into IL_FACTS below and marked 'derived'), gamedata\\*.json,
  extracted\\strings_en.json, extracted\\res.json, extracted\\contractors.json, extracted\\feat_survival.json, extracted\\scan_levels.json.
Map coordinates: map x = world x, map y = world z, same rules as feat_maplayers.py (outdoor scenes direct, interiors drawn at their building door).
Marking: every block has "source": "game file" (read from data) or "derived" (read from code/IL by hand, constant copied) ; nothing from forums/wikis."""
import sys, os, re, json, glob, math, collections, subprocess, copy
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1] if len(sys.argv) > 1 else r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer\Obenseuer_Data"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'extracted', 'feat_ask_world.json')
GD = os.path.join(HERE, '..', 'gamedata')
X = os.path.join(HERE, 'extracted')
CACHE = os.environ.get('ASK_CACHE')
ILDUMP = os.path.join(HERE, '..', 'uk-mod', 'tools', 'ildump.exe')
SA = os.path.join(D, 'StreamingAssets')

def load_json(p, encs=('utf-8-sig', 'utf-16', 'utf-8')):
    for enc in encs:
        try: return json.load(open(p, encoding=enc))
        except Exception: pass
    raise SystemExit('cannot read ' + p)

# ------------------------------------------------------------------ names / maps (same rules as feat_maplayers.py)
def level_names():
    b = open(os.path.join(GD, 'LevelNames.bytes'), 'rb').read(); i, n = 4, []
    while i < len(b):
        l = b[i]; n.append(b[i + 1:i + 1 + l].decode('utf8')); i += 1 + l
    return n
NAMES = level_names()
OUTDOOR = {'Open Sewer Tenement': 'town', 'Open Sewer Bazaar': 'town', 'Open Sewer Mines': 'mines'}
EXTENT = {'town': [-71.19140625005, -105.17578124995, 128.78417968745, 94.79980468755],
          'mines': [-394.939062748352683, -425.907102001661315, 504.92648880860969, 473.958449555301058]}
PLACE_OUT = {'Open Sewer Tenement': 'Residential district', 'Open Sewer Bazaar': 'Bazaar streets', 'Open Sewer Mines': 'Mines',
             'Open Sewer Intro': 'Intro', 'Interior Start': 'Start room'}
def sidx(scene): return int(re.sub(r'\D', '', scene))
def sname(scene): i = sidx(scene); return NAMES[i] if i < len(NAMES) else scene
def place(scene):
    n = sname(scene)
    if n in PLACE_OUT: return PLACE_OUT[n]
    return re.sub(r'^Interior Bazaar ', 'Bazaar: ', re.sub(r'^Interior Mines ', 'Mines: ', re.sub(r'^Interior Tenement ', 'Tenement: ', n)))
SCENELOC = {
 "Interior Tenement A": ("town", -14.1, 36.2), "Interior Tenement B": ("town", -7.8, 17.6), "Interior Tenement Deekula C": ("town", 56.2, -11.8),
 "Interior Tenement General Store": ("town", 93.4, -26.9), "Interior Tenement Speakeasy": ("town", -12.4, 36.1), "Interior Tenement Gatehouse": ("town", 46.1, -10.2),
 "Interior Tenement O Market": ("town", 12.2, 27.8), "Interior Bazaar Slum Shack 3": ("town", -27.6, 2.8), "Interior Bazaar Slum Shack 5": ("town", -44.1, -10.5),
 "Interior Bazaar Welho": ("town", 17.5, -15.0), "Interior Bazaar Pawn": ("town", 0.0, -1.8), "Interior Bazaar General Store": ("town", 42.5, -31.5),
 "Interior Bazaar Metal Shop": ("town", 105.0, -66.0), "Interior Bazaar Gold Shop": ("town", -32.6, -42.2), "Interior Bazaar Alco": ("town", 23.1, -42.1),
 "Interior Bazaar Butchershop": ("town", 66.2, -38.4), "Interior Bazaar Books": ("town", -42.3, -41.1), "Interior Bazaar Ratfighting Arena": ("town", -48.4, 15.8),
 "Interior Bazaar Restaurant": ("town", 14.6, -49.7), "Interior Bazaar Mentti A": ("town", -9.0, -15.0), "Interior Bazaar Pontikka": ("town", -58.0, -14.8),
 "Interior Bazaar Mallment": ("town", 5.9, -53.0), "Interior Bazaar Murju A": ("town", -48.5, 23.2), "Interior Bazaar Ankea": ("town", 35.3, -26.3),
 "Interior Mines Shroom Farm Apartment": ("mines", 51.4, -16.0), "Interior Mines Canteen": ("mines", 83.3, -5.9), "Interior Mines Office": ("mines", 74.2, -23.6)}
def round1(v): return round(v + 0.0, 1)

# ------------------------------------------------------------------ UnityPy helpers
gen = TypeTreeGenerator("6000.0.77f1"); gen.load_local_dll_folder(os.path.join(D, "Managed"))
def world(tr):
    p = (0.0, 0.0, 0.0); t = tr
    while t:
        s = t.m_LocalScale; v = (p[0] * s.x, p[1] * s.y, p[2] * s.z)
        q = t.m_LocalRotation; x, y, z, w = q.x, q.y, q.z, q.w
        R = [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]
        v = tuple(sum(R[i][j] * v[j] for j in range(3)) for i in range(3))
        lp = t.m_LocalPosition; p = (v[0] + lp.x, v[1] + lp.y, v[2] + lp.z)
        t = t.m_Father.read() if t.m_Father and t.m_Father.m_PathID else None
    return p
def go_of(obj):
    try: return obj.read(check_read=False).m_GameObject.read()
    except Exception: return None
def pos_of_go(go):
    try:
        for c in go.m_Component:
            r = c.component.read()
            if r.__class__.__name__ in ('Transform', 'RectTransform'):
                x, y, z = world(r); return [round(x, 1), round(y, 1), round(z, 1)]
    except Exception: return None
def parent_name(go):
    try:
        for c in go.m_Component:
            r = c.component.read()
            if r.__class__.__name__ in ('Transform', 'RectTransform'):
                f = r.m_Father
                if f and f.m_PathID: return f.read().m_GameObject.read().m_Name
    except Exception: pass
    return None
SHARED = {}
def shared(name):
    if name not in SHARED:
        p = os.path.join(D, os.path.basename(name))
        SHARED[name] = UnityPy.load(p) if os.path.exists(p) else None
        if SHARED[name]: SHARED[name].typetree_generator = gen
    return SHARED[name]
NAMECACHE = {}
def pptr_name(env, pptr):
    """Name (m_Name / title / id) of the asset behind a PPtr, in this file or a shared asset file."""
    fid, pid = pptr.get('m_FileID', 0), pptr.get('m_PathID', 0)
    if not pid: return None
    af = list(env.files.values())[0]
    try: ck = (fid, pid) if fid == 0 else (af.externals[fid - 1].path, pid)
    except Exception: return None
    if fid == 0: ck = (id(af), pid)
    if ck in NAMECACHE: return NAMECACHE[ck]
    name = None
    try:
        if fid == 0: e = af
        else:
            e2 = shared(af.externals[fid - 1].path); e = list(e2.files.values())[0] if e2 else None
        o = e.objects.get(pid) if e else None
        if o:
            t = o.read_typetree()
            name = t.get('itemName') or t.get('contractorName') or t.get('title') or t.get('m_Name') or t.get('id')
            if not name:
                try: name = o.read(check_read=False).m_GameObject.read().m_Name
                except Exception: name = None
    except Exception: name = None
    NAMECACHE[ck] = name
    return name
def strip(x):
    """drop engine noise and replace event blocks by their method names"""
    if isinstance(x, dict):
        if 'm_PersistentCalls' in x:
            return [c.get('m_MethodName') for c in x['m_PersistentCalls']['m_Calls']]
        if 'Clip' in x and 'SoundVolume' in x: return None
        return {k: strip(v) for k, v in x.items() if k not in ('m_GameObject', 'm_Script', 'm_Enabled', 'm_Name')}
    if isinstance(x, list): return [strip(v) for v in x]
    return x

# ------------------------------------------------------------------ level scan
WANT = {'Sleep', 'Sauna', 'InteractableWait', 'InteractableWaitWork', 'InteractableWaitResident', 'RelayWeekdays', 'Logic_openingTimes', 'DoorSchedule',
        'RelayOnDayChange', 'RelayTimer', 'DateRelay', 'Prison', 'logic_crime', 'TrespassingArea', 'StrictArea', 'RelayGoToPrison', 'Keypad', 'CollectibleNote',
        'NPCInfo', 'NPCController', 'NpcBehavior', 'TenementNpcSpawn', 'TenementRentApartment', 'OnScheduleChange', 'WorkableResourceSource',
        'InteractableDynamiteCone', 'DoorChangelevel', 'TenementController', 'SaunaContestParticipant', 'Logic_gate', 'logic_wait', 'DoorLockBypass', 'PajatsoCoinGate'}
def calls_of(env, pptr, depth=2, seen=None):
    """follow a Relay-like PPtr: list of 'GameObject.Method' it triggers (depth-limited)"""
    seen = seen or set(); res = []
    fid, pid = pptr.get('m_FileID', 0), pptr.get('m_PathID', 0)
    if fid != 0 or not pid or pid in seen: return res
    seen.add(pid)
    af = list(env.files.values())[0]; o = af.objects.get(pid)
    if not o: return res
    try:
        env.typetree_generator = gen; t = o.read_typetree()
    except Exception: return res
    finally: env.typetree_generator = None
    outs = t.get('outputs') or t.get('outputsOpen') or []
    def walk(v):
        if isinstance(v, dict):
            if 'm_PersistentCalls' in v:
                for c in v['m_PersistentCalls']['m_Calls']:
                    tp = c['m_Target']['m_PathID']; tg = af.objects.get(tp) if tp and c['m_Target']['m_FileID'] == 0 else None
                    nm = None; cl = None
                    if tg is not None:
                        try:
                            if tg.type.name == 'GameObject': nm = tg.read(check_read=False).m_Name
                            else: nm = tg.read(check_read=False).m_GameObject.read().m_Name
                        except Exception: nm = None
                        cl = tg.type.name
                    res.append('%s.%s' % (nm or ('#%s' % tp), c['m_MethodName']))
                    if depth > 1 and tg is not None and c['m_MethodName'] in ('triggerOutputs', 'Trigger', 'enableOutputs'):
                        try:
                            r2 = tg.read(check_read=False).m_GameObject.read()
                        except Exception: r2 = None
            else:
                for vv in v.values(): walk(vv)
        elif isinstance(v, list):
            for vv in v: walk(vv)
    walk(outs)
    return res

def scan_levels():
    files = sorted([p for p in glob.glob(os.path.join(D, 'level*')) if re.fullmatch(r'level\d+', os.path.basename(p))], key=lambda p: sidx(os.path.basename(p)))
    out = []; CLS = {}
    for f in files:
        scene = os.path.basename(f)
        try: env = UnityPy.load(f)
        except Exception as e: print('skip', scene, e, flush=True); continue
        env.typetree_generator = None
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour': continue
            try:
                sp = obj.read(check_read=False).m_Script; ck = (sp.m_FileID, sp.m_PathID)
                if ck not in CLS: CLS[ck] = sp.read().m_ClassName
                cls = CLS[ck]
            except Exception: continue
            if cls not in WANT: continue
            try:
                env.typetree_generator = gen; t = obj.read_typetree()
            except Exception: continue
            finally: env.typetree_generator = None
            go = go_of(obj); rec = {'scene': scene, 'cls': cls, 'go': go.m_Name if go else '', 'parent': parent_name(go) if go else None,
                                    'pos': pos_of_go(go) if go else None, 'path_id': obj.path_id}
            if cls == 'RelayTimer':
                tm = t.get('time') or {}
                if not any(tm.get(k) for k in ('seconds', 'minutes', 'hours', 'weekDay', 'day', 'month', 'year')): continue
            # per-class extras (names behind PPtrs, event targets)
            if cls == 'Keypad':
                rec['opens'] = {'onSuccess': calls_of(env, t.get('onSuccess') or {}), 'onFailure': calls_of(env, t.get('onFailure') or {}),
                                'sourceLock': pptr_name(env, t.get('sourceLock') or {})}
            if cls == 'CollectibleNote': rec['note'] = pptr_name(env, t.get('noteInfo') or {})
            if cls == 'NPCInfo': rec['character'] = pptr_name(env, t.get('character') or {})
            if cls == 'NPCController': rec['character'] = pptr_name(env, t.get('character') or {})
            if cls == 'TenementRentApartment': rec['resident_name'] = pptr_name(env, t.get('resident') or {})
            if cls == 'WorkableResourceSource':
                rec['bonus'] = pptr_name(env, t.get('bonusDrops') or {})
            if cls == 'Prison': rec['cells'] = len(t.get('prisonCells') or [])
            d = strip(t)
            if cls == 'NPCInfo':
                d = {k: d.get(k) for k in ('GUID', 'state', 'apartmentSpawn', 'npcProperty', 'ignoreNpcState', 'preventDestroy', 'preventRentedDestroy', 'onHitDialogue')}
            if cls == 'WorkableResourceSource':
                d = {k: d.get(k) for k in ('title', 'actiontitle', 'toolname', 'skillType', 'skillGain', 'outputItems', 'currentStock', 'maximumStock',
                                           'damageVartiationForYield', 'spawnSettings', 'permissionToTake', 'owner', 'allowedDamageTypes')}
            if cls == 'TenementController':
                d = {'general': {k: v for k, v in (d.get('general') or {}).items() if k.startswith('min') or k.endswith('Examined') or k == 'minesHasTrain'}}
            if cls == 'Prison': d = {k: d.get(k) for k in ('prisonInSeconds', 'clearStorage', 'onPassTimeCooldown', 'entrypoint')}
            rec['data'] = d
            out.append(rec)
        print(scene, len(out), flush=True)
    return out

def get_scan():
    if CACHE and os.path.exists(CACHE): return json.load(open(CACHE, encoding='utf-8'))
    res = scan_levels()
    if CACHE: json.dump(res, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=True, default=str)
    return res

# ================================================================== analysis
SCAN = get_scan()
def of(c): return [x for x in SCAN if x['cls'] == c]
def jl(p): return load_json(p)
STR = jl(os.path.join(X, 'strings_en.json'))
RES = jl(os.path.join(X, 'res.json'))
D2 = jl(os.path.join(HERE, 'data2.json'))
ITEMS = {str(i['ID']): i for i in jl(os.path.join(GD, 'Items.json'))}
DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

# ---- scene -> map position (door of the building), same method as feat_maplayers.py
name_to_scene = {n: 'level%d' % i for i, n in enumerate(NAMES)}
edges = [(x['scene'], x['data'].get('OtherLevel'), x['pos']) for x in of('DoorChangelevel') if x['data'].get('OtherLevel')]
interior_pos = {}
for n, (m, x_, y_) in SCENELOC.items():
    if n in name_to_scene: interior_pos[name_to_scene[n]] = (m, x_, y_)
by_from = collections.defaultdict(list)
for sc, other, pos in edges:
    if other in name_to_scene: by_from[sc].append((name_to_scene[other], pos))
seen = set(name_to_scene[n] for n in OUTDOOR if n in name_to_scene); frontier = list(seen)
while frontier:
    nxt = []
    for s in frontier:
        outdoor = sname(s) in OUTDOOR; here = interior_pos.get(s); tgt = collections.defaultdict(list)
        for t, pos in by_from.get(s, []):
            if t not in seen: tgt[t].append(pos)
        for t, ps in tgt.items():
            seen.add(t); nxt.append(t)
            if t in interior_pos: continue
            if outdoor:
                m = OUTDOOR[sname(s)]; ps = [p for p in ps if p]
                if not ps: continue
                x_, y_ = ps[0][0], ps[0][2]; e = EXTENT[m]
                if e[0] <= x_ <= e[2] and e[1] <= y_ <= e[3]: interior_pos[t] = (m, round1(x_), round1(y_))
            elif here: interior_pos[t] = here
    frontier = nxt
def to_map(scene, pos):
    n = sname(scene)
    if n in OUTDOOR:
        if not pos: return None
        m = OUTDOOR[n]; e = EXTENT[m]; x_, y_ = pos[0], pos[2]
        if not (e[0] <= x_ <= e[2] and e[1] <= y_ <= e[3]): return None
        return {'map': m, 'x': round1(x_), 'y': round1(y_), 'interior': False}
    ip = interior_pos.get(scene)
    if ip: return {'map': ip[0], 'x': ip[1], 'y': ip[2], 'interior': True}
    return None
def loc(x):
    r = {'scene': sname(x['scene']), 'place': place(x['scene']), 'level': x['scene']}
    r.update(to_map(x['scene'], x['pos']) or {'map': None})
    if x['pos']: r['local_xz'] = [round1(x['pos'][0]), round1(x['pos'][2])]
    return r
def is_test(scene): return sname(scene).startswith('Test Map')

# ================================================================== IL FACTS (derived: read from Assembly-CSharp IL by hand)
MOOD_IL = {
 'scale': 'mental health (depression) bar runs 0..100, HIGHER = WORSE. Two numbers: currentStatus (the bar) and mentalHealthTarget (where the bar drifts to).',
 'drift': 'every game minute the bar moves toward the target by mentalHealthChangeRate/60 (0.5 per game hour in the prefab) times the smoking-factor; sleeping instead lowers the bar by rate/60 per minute.',
 'floor_from_needs': 'MentalHealthStatsUpdate: sum of generalStatusEffectCurve(stat/100) over health lost, tiredness, hunger, thirst, bowel, bladder, alcohol need, mushroom need, smoking need and gambling need is the minimum the bar is clamped to (curve 0..1 per stat). Mushroom high subtracts its curve value from target and bar. Magnitude of the curve asset is only read as 2 keys (0->0, 1->1).',
 'effective_mood': 'effectiveMentalHealth = bar / (1 + 0.1 x alcohol in blood) + hygiene term; hygiene term = (1 - hygiene/50) x HygieneMentalhealthEffect(10) - expectationOffset, so hygiene 0 = +10, 50 = 0, 100 = -10. Clamped 0..100.',
 'breakdown_at_100': 'when effective mood reaches 100 a random roll 0..100 decides: >99 suicide; >60 hurts yourself; >30 uses random mushrooms from the inventory; else tries random alcohol; if none worked you hurt yourself. Afterwards bar and target both -20.',
 'expectation': 'expectationLevel (0..100, starts 25) is a hidden adaptation value: expectationOffset = (-1 + expectationLevel/50) x 1.5. It moves by lerp 0.025 toward a value derived from each change; achievements MIN_EXPECTATIONS (<0.25) and MAX_EXPECTATIONS (>99.75). A positive offset weakens later pleasures (applied to items, sleep quality, waiting effects).',
 'change_rules': 'ChangeMentalHealth(v): v>0 adds to target and bar; v<0 adds v/10 to the target only when the bar is above 50, and always adds v to the bar. ChangeMentalHealthTarget(v, mode): adds to target only; mode 1 divides positive v by (bar-74) when bar>=75; mode 2 divides by (76-bar) when bar<=25.',
 'item_rule': 'GetItemMentalHealt: item Depression value; if Type 4 and negative it is scaled by bar/100, other negatives by (1 - bar/100) (a good item helps less when already fine); mushroom addiction and item quality modify it; integrity below 0.7 scales negatives down, below 0.3 turns them into penalties; the same item again soon after is reduced (3600 s x nutrition/5 per use, 36000 s for type 4); items you stole add abs(value) x 0.25 + 0.85 (guilt); then + expectationOffset.',
 'withdrawal': 'when a need (alcohol, mushroom, smoking, gambling) is at 100: bar += WithdrawalsymptomMentalhealthLoss(50) x addiction x 0.01 / 60 per game minute.',
 'accidents': 'bladder accident: target +10 (hygiene -20) when it can be dropped as liquid, else target +33; bowel accident: target +25 and 30 damage.',
 'sleep': 'Sleep.Use: target -= (bed quality - expectationOffset x 10) when you go to sleep; the same adjusted value sets the label: <-20 Torturous, <-10 Aching, <-3.33 Uncomfortable, <3.33 Okay, <10 Pleasant, <20 Relaxing, else Comfy; ", Unsafe" when not a safe bed and safety factor < 0.5, else ", Safeish".',
 'waiting_effects': 'InteractableWait (TV, reading, arcade, prison activities, jobs): each entry EffectPerHour x hours: type 2 = bar now, 3 = target, 4 = SMV progression, 8 = thirst, 9 = tiredness, 12 = bladder+bowel, 1 = health (negative damages); positive = harmful direction. With ApplyExpectationlevel the expectationOffset is added. Types 5,6,7,10,11 have no branch.',
 'sauna': 'ApplySauna: bar -= ReduceDepression x loyly x time x (1 + 0.1 x (skill-1)); target -= ReduceDepression x loyly x time (loyly = steam thrown on the stove).',
 'gambling': 'win: ChangeMentalHealth(sqrt(OC won) x GamblingSatisfactionByOCWon(10) ...) within 0.1..25; loss: bar += loss x LossMentalHealthFactor(0.05), capped at MaxMentalHealthPerLoss 10 (see constants).',
 'duck': 'duck need rises when you hold too few rubber ducks; once it passes negativeEffects (40) it hurts the mood target.',
 'special_effects': 'ItemSpecialEffects effect with val1: ChangeMentalHealthTarget(val1).',
 'readables': 'ItemReadable.Invoke: ChangeMentalHealthTarget(MentalHealth) (negative = better).',
 'electronics': 'ItemElectronic.Invoke: ChangeMentalHealthTarget(-MentalHealth x factors) (positive field = better).'}
BARS = {'Health': 'Unkept well will drift the life away into a helpless silence.', 'Bleeding': 'See a doctor or find a bandage if you bleed too much.',
  'Hunger': 'Basic need for nutrition to maintain physical health.', 'Thirst': 'Basic need for hydration to maintain physical health.',
  'Tiredness': 'Exceeded over physical capabilities may meet with sudden collapse into a sleep helplessly.',
  'Bowel and bladder': 'Unsatisfied in time will forcefully get satisfied, immediately affecting the physical health negatively.',
  'Alcohol need': 'Unsatisfied need for alcohol will drastically start to affect the mental health negatively.',
  'Mushroom need': 'Unsatisfied need for hallucinogenics will drastically start to affect the mental health negatively.',
  'Smokes need': 'Unsatisfied need for nicotine will drastically start to affect the mental health negatively.',
  'Mental health': 'Constant deterioration takes away effectiveness of pleasures, exceeded may meet with sudden self-harm and reckless behaviour helplessly.',
  'Ducks need': 'Unsatisfied need for a little bit of comfort will suddenly start to affect the mental health negatively.',
  'Hygiene': 'Lack of hygiene leaves you vulnerable for many preventable diseases.',
  'Gambling': 'Unsatisfied need for gambling will drastically start to affect the mental health negatively.'}
STATSTYPE = {1: 'health', 2: 'mood bar (now)', 3: 'mood target', 4: 'SMV progression', 8: 'thirst', 9: 'tiredness', 12: 'bladder+bowel'}
SKILL = ['None', 'Lockpicking', 'Drinking', 'Cooking', 'Mashing', 'Brewing', 'Distilling', 'Farming', 'Malting', 'Manufacturing', 'Paperwork', 'Chemistry', 'Carpentry', 'Machining',
         'Engineering', 'Bribery', 'Cleaning', 'Sewing', 'Electronics', 'Mining', 'Music', 'Smithing', 'Medical', 'Computers', 'Sauna']
CRIME = ['Unspecified', 'Theft', 'Violence', 'Fraud', 'PrisonEscape', 'Administrative', 'AnimalCruelty', 'Trespassing', 'Burglary', 'None', 'Harassment', 'Vandalism', 'Terrorism']
def sk(i): return SKILL[i] if isinstance(i, int) and 0 <= i < len(SKILL) else i
def src(kind): return {'source': kind}
OUTJ = {'meta': {'script': 'tools/feat_ask_world.py', 'game_folder': os.path.dirname(D),
  'marking': '"source": "game file" = read straight from data files / level scan; "derived" = constants and logic read from the game code (IL) by hand. No forum or wiki numbers.',
  'map_coordinates': 'map x = world x, map y = world z (maps "town" and "mines"); interiors are drawn at their building door and carry local_xz (position inside).',
  'dashboard_ids': 'mood=N04 npcs=N06,N23 recipe_rules=N08 timed=N11,N12 sauna=N14 safe_codes=N18 (spoiler) prison=N20 tenement_gates=N22 golden_ore=N30'}}

# ================================================================== mood (N04)
ps = load_json(os.path.join(HERE, 'discovery', 'ps.json'))
psd = [x for x in ps if x['cls'] == 'PlayerStats'][0]['data']
cur = psd['mentalHealth']['generalStatusEffectCurve']['m_Curve']
surv = jl(os.path.join(X, 'feat_survival.json'))
item_rows = [{'id': i['id'], 'name': i['name'], 'action': i['action_type'], 'depression': i['effects'].get('Depression')} for i in surv['items'] if i['effects'].get('Depression')]
read_rows = []
for it in ITEMS.values():
    for a in it.get('Actions') or []:
        t = a.get('$type', '')
        if t.endswith('ItemReadable') and a.get('MentalHealth'):
            read_rows.append({'id': it['ID'], 'name': it['Title'], 'kind': 'reading', 'mental_health': a['MentalHealth'], 'time': a.get('ReadingTime'), 'sign': 'negative = better'})
        if t.endswith('ItemElectronic') and a.get('MentalHealth'):
            read_rows.append({'id': it['ID'], 'name': it['Title'], 'kind': 'electronics (%s)' % a.get('type'), 'mental_health': a['MentalHealth'], 'time': a.get('UseTime'), 'sign': 'positive = better'})
sleep_q = collections.Counter(x['data']['quality'] for x in of('Sleep') if not is_test(x['scene']))
waits = []
for x in of('InteractableWait') + of('InteractableWaitWork') + of('InteractableWaitResident'):
    d = x['data']
    if is_test(x['scene']): continue
    waits.append(dict(loc(x), name=d.get('title') or x['go'], kind=x['cls'], minutes=d.get('WaitInMinutes'),
                      effects=[{'stat': STATSTYPE.get(e['StatsType'], 'type %s (no branch)' % e['StatsType']), 'per_hour': round(e['EffectPerHour'], 3)} for e in d.get('NegativeEffects') or []]))
OUTJ['mood'] = dict(
  constants_prefab=dict(src('game file'), mentalHealth={k: v for k, v in psd['mentalHealth'].items() if k != 'generalStatusEffectCurve'}, need_curve_keys=[{'t': k['time'], 'v': k['value'], 'slope': k['inSlope']} for k in cur],
      hygiene={k: v for k, v in psd['hygiene'].items() if k in ('Hygiene', 'HygieneRate', 'HygieneMentalhealthEffect', 'SMVChanceLowHygiene')},
      alcohol=psd['alcohol'], addictions=psd['addictions'], duck={k: v for k, v in psd['duck'].items() if k == 'negativeEffects'}, gambling=psd['gambling'], sauna=psd['sauna']),
  il_rules=dict(src('derived'), **MOOD_IL),
  items_with_depression=dict(src('game file'), rows=item_rows, note='Depression field of the item action; negative = better mood'),
  readables_and_electronics=dict(src('game file'), rows=read_rows),
  beds_quality_histogram=dict(src('game file'), counts={str(k): v for k, v in sorted(sleep_q.items())}, note='Sleep.quality of every bed/mattress/hammock in level files (test maps excluded); higher = more comfortable'),
  activities_with_mood_effects=dict(src('game file'), rows=waits),
  status_bar_names=dict(src('derived'), bars=BARS, note='tooltip texts of the stat bars (PlayerStatsToolTipInfo strings); the game has no separate moodlet/icon list'))

# ================================================================== npcs (N06, N23)
nb = load_json(os.path.join(SA, 'NPCBehavior.json'))
if isinstance(nb, dict): nb = next((v for v in nb.values() if isinstance(v, list)), [])
nbrows = []
for e in nb:
    tt = (e.get('scheduler') or {}).get('Timetable') or []
    if e.get('startScene') or tt:
        nbrows.append({'id': e.get('ID'), 'prefab': e.get('prefabPath'), 'startScene': e.get('startScene'), 'startPosition': e.get('startPosition'),
                       'timetable': [{'name': t.get('name'), 'weekDay': (t.get('starts') or {}).get('weekDay'), 'hours': (t.get('starts') or {}).get('hours'), 'duration_hours': (t.get('duration') or {}).get('hours')} for t in tt]})
placements = {}
for x in of('NPCInfo'):
    if is_test(x['scene']): continue
    nm = x['character'] or x['go']; key = (nm, x['scene'])
    if key in placements: placements[key]['count'] += 1; continue
    placements[key] = dict(loc(x), name=nm, object=x['go'], count=1)
beds = []
for x in of('Sleep'):
    o = x['data'].get('owner') or {}
    if is_test(x['scene']) or (o.get('ID') or 0) <= 1: continue
    beds.append(dict(loc(x), owner=o.get('name'), owner_id=o.get('ID'), title=x['data'].get('title'), quality=x['data'].get('quality'), safe=bool(x['data'].get('safe'))))
jobs = [dict(loc(x), name=x['data'].get('title') or x['go'], minutes=x['data'].get('WaitInMinutes'), pay_per_hour=x['data'].get('SalaryPerHour'),
             skill=sk(x['data'].get('Skill')), required_skill=sk(x['data'].get('RequiredSkill'))) for x in of('InteractableWaitWork') if not is_test(x['scene'])]
tenants = jl(os.path.join(X, 'feat_home.json'))['tenants']
rent_events = [dict(loc(x), resident=x['resident_name'], apartment_number=x['data'].get('apartmentNumber'), rent_at_start=bool(x['data'].get('rentAtStart')), move_time_hours=x['data'].get('moveTimeInHours'), object=x['go']) for x in of('TenementRentApartment') if not is_test(x['scene'])]
ten_rows = []
for t in tenants:
    nm = t['name']
    ten_rows.append({'name': nm, 'income_oc': t.get('incomeOC'), 'income_rm': t.get('incomeRM'), 'apartment_sizes': t.get('apartmentSizes'),
                     'placed_in': sorted({place(k[1]) for k in placements if k[0] == nm}), 'event_count': t.get('tenementEventCount'),
                     'start_data': t.get('behavior'), 'rent_event_objects': sorted({r['object'] for r in rent_events if r['resident'] == nm})})
task_re = re.compile(r'tenant|resident|evict|flyer|move in|moves in|apartment|rent', re.I)
tenant_text = [{'key': s['key'], 'text': s['text'][:300]} for s in STR if s['table'] == 'Tasks' and task_re.search(s['text'])]
OUTJ['npcs'] = dict(src('game file'),
  placements=sorted(placements.values(), key=lambda r: (r['scene'], r['name'])),
  placements_note='NPCInfo objects placed in level files (test maps excluded). Interiors are drawn at the building door. Daily schedules/patrols are not stored in the scenes; NPCs without a placement appear through events.',
  beds_with_named_owner=beds, work_points=jobs, npc_behavior_json_start_data=nbrows,
  tenants=ten_rows, tenant_rent_events=rent_events, tenant_task_text=tenant_text,
  scene_schedule_names=[{'scene': sname(x['scene']), 'object': x['go'], 'schedules': [s['scheduleName'] for s in x['data']['onChangeSchedules']]} for x in of('OnScheduleChange')])

# ================================================================== recipe_rules (N08)
RAW = json.loads(open(os.path.join(GD, 'Recipes.json'), 'rb').read().decode('utf-16'))['Recipes']
minh = collections.Counter(); hard = []; reqd = collections.Counter(); conds = collections.defaultdict(collections.Counter); excl = collections.defaultdict(collections.Counter); tags = collections.Counter(); none_tag = []
for r in RAW:
    minh[r['MinimumSkill']] += 1
    if r['HardMinimumSkill']: hard.append({'id': r['ID'], 'name': r['Name'], 'type': r['Type'], 'skill': r['RelevantSkill'], 'minimum': r['MinimumSkill']})
    if r['RecipeRequired']: reqd[r['Type']] += 1
    for c in r['RequiredConditions']: conds[c][r['Type']] += 1
    for c in r['ExcludingConditions']: excl[c][r['Type']] += 1
    for t in r['RecipeTags']: tags[t] += 1
    if 'NONE' in r['RecipeTags']: none_tag.append(r['Name'])
OUTJ['recipe_rules'] = dict(
  data=dict(src('game file'), recipes=len(RAW), minimum_skill_histogram={str(k): v for k, v in sorted(minh.items())}, hard_minimum_recipes=hard,
      learned_required_total=sum(reqd.values()), learned_required_by_station=dict(reqd), required_conditions={c: dict(v) for c, v in conds.items()}, excluding_conditions={c: dict(v) for c, v in excl.items()},
      recipe_tags=dict(tags), none_tagged_recipes=none_tag,
      stolen_flags={'useOnlyStolenItems_true': sum(1 for r in RAW if r['useOnlyStolenItems']), 'keepItemOwnerOnFail_true': sum(1 for r in RAW if r['keepItemOwnerOnFail']),
                    'note': 'flags exist on every recipe but are false for all of them in 0.5.19'}),
  rules=dict(src('derived'),
    listing='RecipeListUI.UpdateRecipes: a recipe with RecipeRequired=true is listed only if RecipeController.HasRecipe or HasLearnedRecipe is true (recipe learned from a book/note/event). Others of that station are listed.',
    station='RecipeInfoUI.CheckModifiers: the station modifier list must contain EVERY RequiredConditions entry and NONE of the ExcludingConditions entries, else the recipe cannot be made there.',
    tags='RecipeTags: untagged recipes always pass; in normal station lists a recipe carrying the tag "NONE" is never shown; with a tag filter (a book) only recipes with that tag are shown, again never the NONE ones.',
    skill_listing='FetchRecipes keeps recipes whose MinimumSkill lies within the requested skill range. RecipeInfoUI.CheckSkill: usable if MinimumSkill < 0 or MinimumSkill <= your skill.',
    soft_gate='CheckSkillSoft (greys a recipe out): MinimumSkill <= skill -> usable; else if HardMinimumSkill=true -> NOT usable; else usable while Recipe.CurrentFailChance < 1.',
    fail_chance_below_minimum='Recipe.CurrentFailChance: base FailChance is lowered by 0.03 x (skill above minimum) x factor and scaled by alcohol in blood; if skill < MinimumSkill the result is multiplied by (1 + chance)^(MinimumSkill - skill) and station quality is divided by 1 + 0.5 x (minimum - skill). Clamped 0..1.',
    stolen='useOnlyStolenItems / allowedNonStolenItemsIds / keepItemOwnerOnFail are read by crafting but unused (all false) in 0.5.19 data.'))

# ================================================================== timed (N11, N12)
def ot_row(t): return [[t['opensOn' + d], t['closesOn' + d]] for d in DAYS]
opening = []
for x in of('RelayWeekdays') + of('Logic_openingTimes'):
    if is_test(x['scene']): continue
    opening.append(dict(loc(x), object=x['go'], parent=x['parent'], kind=x['cls'], hours_mon_to_sun=ot_row(x['data']['openingTimes']),
                        starts_open=bool(x['data'].get('open')) if x['cls'] == 'RelayWeekdays' else None))
doors = [dict(loc(x), object=x['go'], closed_text=x['data'].get('UsableClosedMessage'), open_text=x['data'].get('UsableClosedUse'), open_times_day_from_to=[[t['x'], t['y'], t['z']] for t in x['data'].get('OpenTimes', [])]) for x in of('DoorSchedule')]
dater = []
for x in of('DateRelay'):
    iv = x['data'].get('interval') or {}
    dater.append(dict(loc(x), object=x['go'], fires=[o['OnTrigger'] for o in x['data'].get('outputs') or []], on_weekday=iv.get('onWeekday'), on_hour=iv.get('onHour'), every_days=iv.get('onDays'), uses_interval=bool(x['data'].get('useInterval'))))
timers = []
for x in of('RelayTimer'):
    tm = x['data']['time']; h = tm['hours'] + tm['minutes'] / 60 + tm['seconds'] / 3600 + 24 * tm['day']
    timers.append(dict(loc(x), object=x['go'], parent=x['parent'], delay_game_hours=round(h, 3), once_only=bool(x['data'].get('fireOnceOnly')), starts_active=bool(x['data'].get('startActive'))))
time_re = re.compile(r'\b\d{1,2}[:.]\d{2}\b|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|\bweekday|\bevery (day|week)|o\'clock|\bopen(s|ing)? (at|from)|\bmidnight|\bdeadline', re.I)
task_time = [{'key': s['key'], 'text': s['text'][:260]} for s in STR if s['table'] == 'Tasks' and time_re.search(s['text'])]
bazaar = [o for o in opening if re.search(r'Gate|Border|Bazaar|Slum', (o['object'] or '') + ' ' + (o['parent'] or ''), re.I)]
auction = [s for s in STR if re.search(r'auction', s['text'], re.I)]
OUTJ['timed'] = dict(src('game file'),
  opening_times=opening, opening_note='[open, close] game hours Monday..Sunday; close < open = past midnight; [0,0] = closed that day. All RelayWeekdays / Logic_openingTimes objects; shop hours already shown on the Hours tab (Trade.openingTimes) appear here too under their relay names. Also: movies (Kino), prison schedule, courses (Tue/Thu), boxing job, bank unlock window, bells.',
  door_schedules=doors, date_relays=dater, date_relay_note='onWeekday 7 / onHour -1 / onDays -1 look like the "any" default values (inferred).', timers=timers, timers_note='RelayTimer delays are in game time (day field x 24 h added).',
  bazaar_gates_and_exits=bazaar,
  bazaar_note='Bazaar slum gates/border announcements are time-gated as listed; who may pass is dialogue/code, not data.',
  quest_task_text_with_times=task_time,
  auction=dict(found=bool(auction), strings=[a['text'][:200] for a in auction], note='no auction string found in the 0.5.19 string tables; no auction class in the level scan'))

# ================================================================== sauna (N14)
sauna_objs = []
for x in of('Sauna'):
    d = x['data']
    sauna_objs.append(dict(loc(x), object=x['go'], parent=x['parent'], target_temp=d['targetTemperature'], min_working_temp=d['minimumWorkingTemperature'], warmup=d['warmupRate'], cooldown=d['cooldownRate'],
        reduce_drunk=d['ReduceDrunk'], increase_thirst=d['IncreaseThirst'], reduce_smv=d['ReduceSMV'], reduce_alcoholism=d['ReduceAlcoholism'], reduce_smoking=d['ReduceSmokingAddiction'],
        reduce_depression=d['ReduceDepression'], improve_hygiene=d['ImproveHygiene'], overheat_temp=d['OverheatThresholdTemp'], overheat_rate=d['Overheatrate'], passive=bool(d['passive']),
        loyly_per_throw=d['loylyPerThrow'], loyly_max=d['loylyMeterMax']))
reno = [r for r in D2['reno'] if re.search(r'sauna', r['a'], re.I)]
OUTJ['sauna'] = dict(
  objects=dict(src('game file'), list=sauna_objs, note='every Sauna component in the level files; effect strengths differ per object. Which object is the player tenement basement sauna is not marked in the data.'),
  player_stats=dict(src('game file'), **psd['sauna']),
  skill=dict(src('derived'), text='Overheat threshold = OverheatThreshold(50) + OverheatThesholdPerSkillLevel(5) x Sauna skill; ReduceDepression acts as bar -= ReduceDepression x loyly x time x (1 + 0.1 x (skill-1)); addiction reductions, ReduceDrunk, IncreaseThirst, ImproveHygiene and ReduceSMV apply while inside the heated sauna.'),
  upgrades=dict(src('game file (data2.json reno rows from TenementUpgrade assets)'), rows=[{k: r.get(k) for k in ('a', 'key', 'lvl', 'rk', 'who', 'oc', 'rm', 'h', 'pre')} for r in reno]),
  contest=[dict(loc(x), object=x['go'], parent=x['parent']) for x in of('SaunaContestParticipant')])

# ================================================================== safe_codes (N18)
notes = collections.defaultdict(dict)
for s in STR:
    if s['table'] == 'Notes':
        k, _, f = s['key'].rpartition('.'); notes[k][f] = s['text']
code_re = re.compile(r'code|safe|vault|combination|keypad|\b\d{1,2}[ .]\d{1,2}[ .]\d{1,2}', re.I)
note_hits = []
for k, v in notes.items():
    t = v.get('title', '') + ' ' + v.get('content', '')
    if k.startswith('TEST') or not code_re.search(t): continue
    note_hits.append({'key': k, 'title': v.get('title'), 'content': v.get('content', '')[:600], 'numbers': [int(n) for n in re.findall(r'\d+', v.get('content', ''))]})
keypads = []
for x in of('Keypad'):
    if is_test(x['scene']) or x['parent'] in ('Test', 'Test Items'): continue
    code = x['data']['code']; n = len(code)
    nf = [h['key'] for h in note_hits if any(h['numbers'][i:i + n] == code for i in range(len(h['numbers']) - n + 1))]
    keypads.append(dict(loc(x), object=x['go'], parent=x['parent'], type='rotary lock' if x['data']['type'] == 1 else 'keypad', code=code, opens=x['opens']['onSuccess'], on_failure=x['opens']['onFailure'], notes_with_this_code=nf))
dup = collections.Counter(tuple(k['code']) for k in keypads)
for k in keypads: k['same_code_used_n_times'] = dup[tuple(k['code'])]
OUTJ['safe_codes'] = dict(src('game file'), spoiler=True, keypads=keypads, notes_mentioning_codes=note_hits,
  note='Keypad.code arrays of the level files (test-map/test keypads left out). "opens" = objects its success event triggers (safe_storage = a safe). A code repeated many times (e.g. 5 30 6 29) looks like a default repeated across safes: unconfirmed. notes_with_this_code matches note text numbers to the code.')

# ================================================================== prison (N20)
def ct(i): return CRIME[i] if isinstance(i, int) and i < len(CRIME) else i
crime_lo = [dict(loc(x), object=x['go'], parent=x['parent'], victim=(x['data'].get('victim') or {}).get('name') or None, crime=ct(x['data']['type']),
                 severity_multiplier=x['data']['severityMultiplier'], severity_multiplier_prison=x['data']['severityMultiplierPrison']) for x in of('logic_crime') if not is_test(x['scene'])]
tres = [dict(loc(x), object=x['go'], victim=(x['data'].get('victim') or {}).get('name') or None, severity=x['data']['severity'], crime=ct(x['data']['crimeType']),
             sentence_hours_alone=max(1, round(x['data']['severity'] / 250.0))) for x in of('TrespassingArea') if not is_test(x['scene'])]
strict = [dict(loc(x), object=x['go'], victim=(x['data'].get('victim') or {}).get('name') or None, severity=x['data']['severity'], crime_flags=x['data']['crimes']) for x in of('StrictArea')]
sev_table = [{'severity': s, 'sentence_hours': max(1, round(s / 250.0)), 'fine': round(s * 1.5)} for s in (10, 50, 100, 250, 500, 800, 1000, 3000, 10000)]
jail_waits = [w for w in waits if 'Jail' in w['place'] or 'Gatehouse' in w['place']]
OUTJ['prison'] = dict(
  constants=dict(src('game file'), crimeFineMultiplier=1.5, crimePerPrisonHour=250.0, onPassTimeCooldown=43200, prison_scenes=[dict(loc(x), cells=x['cells']) for x in of('Prison')]),
  formula=dict(src('derived'),
    sentence_hours='Crime.GetSentenceLengthInHours = clamp( round( sum of crime record amounts / crimePerPrisonHour(250) ), 1, 100 + 12 x timesInJail ). 250 severity points = 1 hour; minimum 1 h; maximum 100 h on a first arrest, +12 h per earlier sentence.',
    maxPrisonTimeInHours='the field exists on Crime but the sentence code uses the 100 + 12 x timesInJail cap',
    arrest='Crime.GoToPrison(m): carried stolen goods add a Theft record worth stolen value x 0.1; every record amount is multiplied by m (the area severityMultiplierPrison); you pass out (tiredness set to 10) and wake in a random cell; timesInJail += 1.',
    serving='Prison.DeltaSeconds: every game second each record loses 250/3600; released when all records reach 0 (not before 300 s) or after (100 + 12 x timesInJail) h at the latest; release clears the record.',
    confiscated='Prison.ConfiscateItems: items you stole (owner id > 0) are destroyed; your own items go to the cell confiscated storage; the backpack in character slot 5 is dropped at the cell backpack spot; overflow spawns a package; guard dialogue variable HasBagItems lets you ask for items back.',
    fine='Crime.GetCrimeFineAmount = round( sum of records x 1.5 ). PayFine deletes ALL stolen items you carry, charges the fine and clears the record.',
    bribe='Crime.TryToBribe: once per arrest; Bribery skill roll; price = round( total x 1.2 / bribeQuality ) with bribeQuality = Bribery SkillQuality (x0.35) clamped 0.24..1.2; price 0 clears the crime free; failing the roll or lacking money keeps the arrest.',
    escape='Prison.Escape fires OnEscape with the remaining sentence (crime type PrisonEscape exists).'),
  examples=sev_table, crime_types=CRIME,
  crime_sources=dict(src('game file'), logic_crime_objects=crime_lo, trespassing_areas=tres, strict_areas=strict,
      note='severities set by dialogue (Commit*Crime Lua calls) are not in readable data; these objects carry their own severity.'),
  jail_activities=jail_waits)

# ================================================================== tenement_gates (N22)
conts = []
for c in [q for q in jl(os.path.join(X, 'contractors.json')) if q.get('cls') == 'TenementContractor' and 'contractorName' in q['data']]:
    d = c['data']; conts.append({'id': d.get('id'), 'name': d['contractorName'], 'max_levels': {k[3:]: v for k, v in d.items() if k.startswith('max') and isinstance(v, int)}})
ENUMS = {'Electricity': ['None', 'Shit', 'Good', 'Best'], 'Water': ['None', 'Dirty', 'Good', 'Best'], 'Heating': ['None', 'Bare', 'Central', 'District'], 'Elevator': ['None', 'Small', 'Large'],
         'Roof': ['None', 'Shabby', 'Decent', 'Fine'], 'general': ['Bare', 'Makeshift', 'Shabby', 'Decent', 'Fine', 'Luxurious']}
AREAS = [('upgradeTenementElectricity', 'tenementElectricityType', 'Tenement electricity', 'TenementElectricityUpgrade', 'Electricity'), ('upgradeTenementWater', 'tenementWaterType', 'Tenement water', 'TenementWaterUpgrade', 'Water'),
  ('upgradeHeating', 'heatingType', 'Tenement heating', 'TenementHeatingUpgrade', 'Heating'), ('upgradeElevator', 'elevatorType', 'Elevator', 'TenementElevatorUpgrade', 'Elevator'),
  ('upgradeStairs', 'stairsType', 'Stairs', 'TenementStairsUpgrade', 'general'), ('upgradeRoof', 'roofType', 'Roof', 'TenementRoofUpgrade', 'Roof'), ('upgradeOuterWalls', 'outerWallType', 'Facade', 'TenementFacadeUpgrade', 'general'),
  ('upgradeCourtyard', 'courtyardType', 'Courtyard', 'CourtyardUpgrade', 'general'), ('upgradeSaunaAndPier', 'saunaAndPierType', 'Sauna and pier', 'SaunaAndPierUpgrade', 'general'),
  ('upgradeBasement', 'basementType', 'Basement', 'TenementBasementUpgrade', 'general'), ('upgradeBasementSauna', 'basementSaunaType', 'Basement sauna', 'BasementSaunaUpgrade', 'general'),
  ('upgradeBasementShrooms', 'basementShroomsType', 'Mushroom farm', 'BasementShroomsUpgrade', 'general'), ('upgradeWorkshop', 'workshopType', 'Workshop', 'BasementWorkShopUpgrade', 'general'),
  ('upgradeMine', 'mineType', 'Mines', 'BasementMineUpgrade', 'general')]
ups = {u['path_id']: u['data'] for u in RES if u['cls'] == 'TenementUpgrade'}
gate_rows = []
for pid, d in ups.items():
    for flag, typ, area, mx, en in AREAS:
        if d.get(flag):
            lvl = d[typ]; names = ENUMS[en]
            able = [c['name'] for c in conts if c['max_levels'].get(mx, 0) >= lvl and lvl > 0]
            gate_rows.append({'area': area, 'level': lvl, 'level_name': names[lvl] if lvl < len(names) else lvl, 'upgrade': d['m_Name'], 'price_oc': d['priceStartOC'], 'price_rm': d['priceFinalRM'], 'hours': d['requiredTimeHours'],
                              'needs_upgrades': [ups[r['m_PathID']]['m_Name'] for r in d['requiredUpgrades'] if r['m_PathID'] in ups], 'needs_item_kinds': len(d['requiredItems']), 'contractors_who_can': able})
gate_rows.sort(key=lambda r: (r['area'], r['level']))
sc = (of('TenementController') or [{'data': {'general': {}}}])[0]['data']['general']
OUTJ['tenement_gates'] = dict(
  contractors=dict(src('game file'), list=conts, enums=ENUMS, note='max_levels = highest enum level each contractor can build per area; the contractor file has no entry for apartment interior areas other than maxApartmentUpgrade / maxShopUpgrade (general scale).'),
  rules=dict(src('derived'), contractor='TenementContractor.CanUpgrade: an upgrade is offered only if the contractor max level for that area >= the upgrade level; apartment interior upgrades use maxApartmentUpgrade, shop apartments use maxShopUpgrade.',
    roof='TenementGeneral.RoofAvailable: roof unlocks when current stairs level >= minStairsToUnlockRoof = %s (TenementStairs: Bare0 Makeshift1 Shabby2 Decent3 Fine4 Luxurious5).' % sc.get('minStairsToUnlockRoof'),
    examine='TenementController keeps stairsExamined and minesExamined flags (set by the examine tasks) and minesHasTrain.',
    residents='TenementResident.CheckRequirements: a tenant moves in only when the listed minimum levels are met (see feat_home.json tenants.minRequirements).'),
  scene_flags=dict(src('game file'), general=sc),
  upgrades=dict(src('game file'), rows=gate_rows))

# ================================================================== golden_ore (N30)
ore = collections.defaultdict(list)
for x in of('WorkableResourceSource'):
    d = x['data']; outs = [o['name'] for o in d.get('outputItems') or []]
    if not outs: continue
    ore[(d.get('title'), outs[0])].append((x, to_map(x['scene'], x['pos'])))
ore_out = []
for (title, first), v in sorted(ore.items(), key=lambda kv: -len(kv[1])):
    d0 = v[0][0]['data']
    rec = {'title': title, 'node_type': first, 'count': len(v), 'tool': d0.get('toolname'), 'skill': sk(d0.get('skillType')), 'outputs': [o['name'] for o in d0['outputItems']],
           'stock': d0.get('maximumStock'), 'damage_variation_for_yield': d0.get('damageVartiationForYield'), 'respawn': d0.get('spawnSettings'),
           'scenes': dict(collections.Counter(place(x['scene']) for x, _ in v)), 'bonus_drops_asset': sorted({x['bonus'] for x, _ in v if x.get('bonus')})}
    if 'Gold' in first or len(v) < 100:
        rec['nodes'] = [dict(loc(x), object=x['go']) for x, _ in v]
    else:
        rec['positions_xy_mines_map'] = [[m['x'], m['y']] for x, m in v if m and m['map'] == 'mines']
        rec['no_map_position'] = sum(1 for x, m in v if not m)
    ore_out.append(rec)
OUTJ['golden_ore'] = dict(src('game file'), nodes=ore_out, gold_count=sum(r['count'] for r in ore_out if 'Gold' in r['node_type']),
  note='WorkableResourceSource components of every level file; "Gold Ore Rock" nodes are the gold deposits (count read from the files). outputs = item names the node drops (first = rock type); respawn = spawnSettings of the node.')

# ================================================================== write
def clean(o):
    if isinstance(o, str): return re.sub('[\ud800-\udfff]', '?', o)
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    return o
OUTJ['meta']['not_found'] = ['full NPC daily schedules/patrol routes (only NPCBehavior.json start data and scene placements)', 'auction objects (none in files)', 'Bazaar entry rules beyond gate hours',
                             'crime severities set by dialogue Lua', 'magnitude of the need-pressure curve asset in mood', 'which Sauna object is the player basement sauna']
json.dump(clean(OUTJ), open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, default=str)
for sec, v in OUTJ.items():
    if sec != 'meta': print(sec, {k: (len(x) if isinstance(x, (list, dict)) else '') for k, x in v.items()})
print('gold nodes', OUTJ['golden_ore']['gold_count'], 'keypads', len(keypads), 'size', os.path.getsize(OUT))
