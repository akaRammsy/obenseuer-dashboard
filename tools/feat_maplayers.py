"""Map layers for the dashboard: loot spawners, locks, banks/exchanges, mail.  Read-only on the game folder.
Usage (from tools\\):  venv_unity\\Scripts\\python -I feat_maplayers.py [<...\\Obenseuer_Data>] [extracted\\feat_maplayers.json]
Inputs:
  * extracted\\scan_levels.json  (CACHED scan of all level files: spawners, start packages, keypads, banks, mailboxes, parcel lockers with world positions;
    re-create it with the discovery scan if the game updates)
  * ..\\gamedata\\StorageSpawnCategory.json, Items.json, LevelNames.bytes (copies of the game's StreamingAssets files, see README step 1)
  * the level files themselves (read directly here): Door, DoorChangelevel, BreakableLock (locks incl. key item names) and the scene graph (which door leads where)
Map coordinates (same as machine_sources.py world positions; Unity y is height):  map x = world x, map y = world z.
  Outdoor scenes: level2 'Open Sewer Tenement' + level112 'Open Sewer Bazaar' -> 'town', level111 'Open Sewer Mines' -> 'mines'.
  Checked: Tenement A door at world (-14.3, z 37.6) vs dashboard SCENELOC (-14.1, 36.2).
  Interiors are drawn at their building's door: SCENELOC from template.html when listed, else the position of the DoorChangelevel that leads in
  (nested interiors inherit their parent's door).  Interior markers of the same kind in one building are merged into one marker (count).
Respawn units (IL: SpawnSettings.SetSpawnTime/GetSpawnTimeInSeconds): spawnTime enum Default 22-25 h, VeryShort 1-2 h, Short 5-7 h, Long 48-72 h,
  VeryLong 144-192 h, EveryDay once per in-game day; all in game time, then scaled by the difficulty 'respawningTime' setting (Default and Casual = x1).
No keypad codes are written."""
import sys, os, re, json, glob, math, collections
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1] if len(sys.argv) > 1 else r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer\Obenseuer_Data"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'extracted', 'feat_maplayers.json')
GD = os.path.join(HERE, '..', 'gamedata')
SCAN = os.path.join(HERE, 'extracted', 'scan_levels.json')

# ---------------------------------------------------------------- names, enums, map definitions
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
def place(scene_idx):
    n = NAMES[scene_idx] if scene_idx < len(NAMES) else 'level%d' % scene_idx
    if n in PLACE_OUT: return PLACE_OUT[n]
    return re.sub(r'^Interior Bazaar ', 'Bazaar: ', re.sub(r'^Interior Mines ', 'Mines: ', re.sub(r'^Interior Tenement ', 'Tenement: ', n)))
def sidx(scene): return int(re.sub(r'\D', '', scene))
def sname(scene): return NAMES[sidx(scene)] if sidx(scene) < len(NAMES) else scene

# door positions of interiors (copied from template.html SCENELOC; game scene name -> map, x, y)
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

SPAWN_TIME = {0: ('Default', 22, 25), 1: ('VeryShort', 1, 2), 2: ('Short', 5, 7), 3: ('Long', 48, 72), 4: ('VeryLong', 144, 192), 5: ('EveryDay', None, None)}
BANK_MODE = {0: 'Exchange', 1: 'Deposit', 2: 'Both', 3: 'WithdrawOnly'}
BANK_CUR = {0: 'RM and OC', 1: 'RM', 2: 'OC'}
MAIL_MODE = {0: 'Receive', 1: 'Send'}
KEYPAD_TYPE = {0: 'Keypad', 1: 'RotaryLock'}
RESPAWN_MULT = {0: 'x1', 1: 'off'}      # DifficultyInfo.GetRespawningTime multiplier enum (see feat notes); 2.. = x0.25, x0.5, ... step 0.25

def round1(v): return round(v + 0.0, 1)
def to_map(scene, pos, interior_pos):
    """-> (map or None, x, y, interior?) for a world position in `scene`."""
    n = sname(scene)
    if n in OUTDOOR:
        if not pos: return None, None, None, False
        m = OUTDOOR[n]; x, y = pos[0], pos[2]; e = EXTENT[m]
        if (abs(x) < 1e-6 and abs(pos[2]) < 1e-6) or not (e[0] <= x <= e[2] and e[1] <= y <= e[3]): return None, None, None, False
        return m, round1(x), round1(y), False
    ip = interior_pos.get(scene)
    if ip: return ip[0], ip[1], ip[2], True
    return None, None, None, True

# ---------------------------------------------------------------- game data
def load_json(p):
    for enc in ('utf-8-sig', 'utf-16', 'utf-8'):
        try: return json.load(open(p, encoding=enc))
        except Exception: pass
    raise SystemExit('cannot read ' + p)
ITEMS = {str(i['ID']): i.get('Title') or str(i['ID']) for i in load_json(os.path.join(GD, 'Items.json'))}
def iname(i): return ITEMS.get(str(i), 'item %s' % i)
CATS = {}
for c in load_json(os.path.join(GD, 'StorageSpawnCategory.json'))['$content']:
    CATS[c['Name'].strip()] = {'id': c['ID'], 'common': [iname(i) for i in c.get('ItemCommon', [])], 'rare': [iname(i) for i in c.get('ItemRare', [])]}

# ---------------------------------------------------------------- direct level scan: doors, locks, scene graph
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
def pos_of(obj):
    try:
        go = obj.read(check_read=False).m_GameObject.read()
        for c in go.m_Component:
            r = c.component.read()
            if r.__class__.__name__ in ('Transform', 'RectTransform'):
                x, y, z = world(r); return [round(x, 1), round(y, 1), round(z, 1)]
    except Exception: return None
SHARED = {}
def shared(name):
    if name not in SHARED:
        p = os.path.join(D, os.path.basename(name))
        SHARED[name] = UnityPy.load(p) if os.path.exists(p) else None
        if SHARED[name]: SHARED[name].typetree_generator = gen
    return SHARED[name]
KEYCACHE = {}
def key_name(af, pptr):
    fid, pid = pptr.get('m_FileID', 0), pptr.get('m_PathID', 0)
    if not pid: return None
    ck = (fid, pid) if fid == 0 else (af.externals[fid - 1].path, pid)
    if ck in KEYCACHE: return KEYCACHE[ck]
    name = None
    try:
        if fid == 0: e = af
        else:
            e2 = shared(af.externals[fid - 1].path); e = list(e2.files.values())[0] if e2 else None
        o = e.objects.get(pid) if e else None
        if o:
            if fid == 0: af_env = None
            t = o.read_typetree(); name = t.get('itemName') or t.get('m_Name') or t.get('title')
    except Exception: name = None
    KEYCACHE[ck] = name or ('key #%s' % pid)
    return KEYCACHE[ck]
LOCK_CLASSES = ('Door', 'DoorChangelevel', 'BreakableLock')
doors = []          # raw lock-bearing objects
osrat = []          # Osrat signal triggers
bodies = []         # Osrat: red glowing bodies and touchable red things (GameObjects by name)
containers = []     # Storage objects that spawn loot from a category
edges = []          # scene graph: (scene, OtherLevel name, pos)
CLS = {}
levels = sorted([p for p in glob.glob(os.path.join(D, 'level*')) if re.fullmatch(r'level\d+', os.path.basename(p))], key=lambda p: int(re.sub(r'\D', '', os.path.basename(p))))
for f in levels:
    scene = os.path.basename(f)
    try: env = UnityPy.load(f)
    except Exception as e: print('skip', scene, e, flush=True); continue
    env.typetree_generator = None
    af = list(env.files.values())[0]
    for obj in env.objects:
        if obj.type.name == 'GameObject':   # Osrat: red glowing bodies (best signal, per the in-game "Osrat device" note) and touchable red things
            try:
                g = obj.read(check_read=False); gn = g.m_Name
                bk = 'body' if gn.startswith('wasteland_red_body_glow') else 'redthing' if gn.startswith('wasteland_glow_001_usable') else None
                if bk:
                    for c in g.m_Component:
                        r = c.component.read()
                        if r.__class__.__name__ in ('Transform', 'RectTransform'):
                            x, y, z = world(r); bodies.append({'scene': scene, 'kind': bk, 'pos': [round(x, 1), round(y, 1), round(z, 1)]}); break
            except Exception: pass
            continue
        if obj.type.name != 'MonoBehaviour': continue
        try:
            sp = obj.read(check_read=False).m_Script
            ck = (sp.m_FileID, sp.m_PathID)
            if ck not in CLS: CLS[ck] = sp.read().m_ClassName
            cls = CLS[ck]
        except Exception: continue
        if cls not in LOCK_CLASSES and cls not in ('OsratTrigger', 'Storage'): continue
        try:
            env.typetree_generator = gen
            t = obj.read_typetree()
        except Exception: continue
        finally: env.typetree_generator = None
        pos = pos_of(obj)
        go = ''
        try: go = obj.read(check_read=False).m_GameObject.read().m_Name
        except Exception: pass
        if cls == 'Storage':   # containers (cabinets, lockers, wardrobes...) that fill themselves from a loot category
            c = (t.get('itemSpawnCategory') or '').strip()
            if t.get('spawnItemsFromCategory') and c not in ('', 'None'):
                lk = t.get('_Lock') or {}
                containers.append({'scene': scene, 'go': go, 'pos': pos, 'cls': 'Storage', 'title': t.get('title') or '',
                                   'locked': bool(lk.get('Locked')), 'pick': bool(lk.get('Lockpickable')), 'difficulty': lk.get('Difficulty'),
                                   'data': {'itemSpawnCategory': c, 'spawnSettings': t.get('spawnSettings') or {}, 'rareItemSpawnChance': min(1, (t.get('spawnChanceForRareItems') or 0) / 99)}})   # IL: rare roll per item slot, Random.Range(1,100) <= value -> value/99
            continue
        if cls == 'OsratTrigger':   # Osrat signal zones (the red glow the Osrat device picks up); events = a scripted encounter
            ev = [t.get(k) or {} for k in ('onEnter', 'onExit', 'onWastelandEnter', 'onWastelandExit')] + [e2 for le in (t.get('lightEvents') or []) for e2 in (le.get('onLightOnEvent') or {}, le.get('onLightOffEvent') or {})]
            osrat.append({'scene': scene, 'go': go, 'pos': pos, 'outer': t.get('outerRadius'), 'inner': t.get('innerRadius'), 'guid': t.get('GUID'),
                          'disabled': bool(t.get('IsDisabled')), 'encounter': any(e.get('m_PathID') for e in ev)})
            continue
        lk = t.get('_Lock') or {}
        other = t.get('OtherLevel') if cls == 'DoorChangelevel' else None
        if other: edges.append((scene, other, pos))
        if lk.get('Locked'):
            doors.append({'scene': scene, 'cls': cls, 'go': go, 'title': t.get('title') or '', 'pos': pos, 'other': other,
                          'difficulty': lk.get('Difficulty'), 'lockpickable': bool(lk.get('Lockpickable')),
                          'key': key_name(af, lk.get('keyItem') or {}), 'inc': bool(lk.get('increaseLockDifficulty')),
                          'inc_amount': lk.get('difficultIncreaseAmount'), 'strength': t.get('strength')})
    print(scene, 'locks', len(doors), 'edges', len(edges), 'osrat', len(osrat), 'bodies', len(bodies), flush=True)

# ---------------------------------------------------------------- interior positions at their building's door
interior_pos = {}      # scene file -> (map, x, y)
name_to_scene = {n: 'level%d' % i for i, n in enumerate(NAMES)}
out_scenes = [name_to_scene[n] for n in OUTDOOR if n in name_to_scene]
interior_src = {}
for sc, other, pos in edges:   # SCENELOC first
    pass
for n, (m, x, y) in SCENELOC.items():
    if n in name_to_scene: interior_pos[name_to_scene[n]] = (m, x, y); interior_src[name_to_scene[n]] = 'SCENELOC'
frontier = list(out_scenes); seen = set(out_scenes)
by_from = collections.defaultdict(list)
for sc, other, pos in edges:
    if other in name_to_scene: by_from[sc].append((name_to_scene[other], pos))
while frontier:
    nxt = []
    for s in frontier:
        outdoor = sname(s) in OUTDOOR
        here = interior_pos.get(s)
        tgt = collections.defaultdict(list)
        for t, pos in by_from.get(s, []):
            if t in seen: continue
            tgt[t].append(pos)
        for t, ps in tgt.items():
            seen.add(t); nxt.append(t)
            if t in interior_pos: continue            # SCENELOC wins
            if outdoor:
                m = OUTDOOR[sname(s)]; ps = [p for p in ps if p]
                if not ps: continue
                x, y = ps[0][0], ps[0][2]
                e = EXTENT[m]
                if not (e[0] <= x <= e[2] and e[1] <= y <= e[3]): continue
                interior_pos[t] = (m, round1(x), round1(y)); interior_src[t] = 'door in %s' % sname(s)
            elif here:
                interior_pos[t] = here; interior_src[t] = 'inside %s' % sname(s)
    frontier = nxt

# ---------------------------------------------------------------- cached scan
scan = json.load(open(SCAN))['out']
def bycls(c): return [x for x in scan if x['cls'] == c]

markers = []
nopos_reasons = collections.Counter()
def add(layer, scene, pos, label, details, merge_key=None):
    m, x, y, interior = to_map(scene, pos, interior_pos)
    mk = {'layer': layer, 'level': scene, 'scene': sname(scene), 'place': place(sidx(scene)), 'map': m, 'x': x, 'y': y,
          'interior': interior, 'label': label, 'details': details}
    if m is None: nopos_reasons[(layer, 'unplaced interior' if interior else 'outdoor, off map / no position')] += 1
    markers.append(mk)
    return mk

def dedupe(items, keyf):
    """drop copies of the same object (same name+position) from non-outdoor scenes when an outdoor map scene has it too."""
    grp = collections.defaultdict(list)
    for it in items: grp[keyf(it)].append(it)
    out = []
    for k, v in grp.items():
        if len(v) > 1 and any(sname(i['scene']) in OUTDOOR for i in v):
            out.extend([i for i in v if sname(i['scene']) in OUTDOOR][:1])
        else: out.extend(v)
    return out

def cluster(items, scene_of, pos_of_, key_of, radius=2.0):
    """outdoor: greedy 2 m clusters per key; interiors: one cluster per (scene, key) because they share the building door."""
    res = []
    by = collections.defaultdict(list)
    for it in items: by[(scene_of(it), key_of(it))].append(it)
    for (scene, key), v in by.items():
        if sname(scene) not in OUTDOOR:
            res.append((scene, key, v)); continue
        cl = []
        for it in sorted(v, key=lambda i: (pos_of_(i) or [0, 0, 0])):
            p = pos_of_(it)
            for c in cl:
                q = pos_of_(c[0])
                if p and q and math.dist(p, q) <= radius: c.append(it); break
            else: cl.append([it])
        for c in cl: res.append((scene, key, c))
    return res
def centroid(v, pos_of_):
    ps = [pos_of_(i) for i in v if pos_of_(i)]
    return [sum(p[k] for p in ps) / len(ps) for k in range(3)] if ps else None
def rng(vals):
    vals = sorted(set(round(v, 3) for v in vals)); return vals[0] if len(vals) == 1 else [vals[0], vals[-1]]

# ---- loot
def spawn_info(s):
    st = s['data']['spawnSettings']; k = st['spawnTime']
    if st.get('useCustomSpawnTime'): return 'custom', st['minRespawnTime'] / 3600, st['maxRespawnTime'] / 3600
    lab, lo, hi = SPAWN_TIME.get(k, ('?%s' % k, None, None)); return lab, lo, hi
spawners = dedupe(bycls('CollectibleItemSpawner'), lambda x: (x['go'], tuple(x['pos'] or ())))
def loot_key(s):
    c = s['data']['itemSpawnCategory']
    if c in ('None', '', None):
        names = sorted({i['name'] for i in s['data']['customItemsToSpawn']})
        return 'custom: ' + (', '.join(names) if names else 'nothing set')
    return c.strip()
for scene, key, v in cluster(spawners, lambda s: s['scene'], lambda s: s['pos'], loot_key):
    d0 = v[0]['data']; cat = CATS.get(key)
    on = sum(1 for s in v if s['data']['spawnSettings']['respawnEnabled'])
    times = collections.Counter(spawn_info(s) for s in v)
    items = {'common': cat['common'], 'rare': cat['rare']} if cat else {'custom_items': sorted({i['name'] for s in v for i in s['data']['customItemsToSpawn']}),
                                                                      'pick': 'one random of the list' if d0['randomCustomItems'] else 'all of the list'}
    det = {'kind': 'item spawner', 'category': key, 'count': len(v), 'respawn': 'on' if on == len(v) else ('off' if on == 0 else 'mixed (%d of %d on)' % (on, len(v))),
           'spawn_time': [{'name': k[0], 'hours_min': k[1], 'hours_max': k[2], 'n': n} for k, n in times.most_common()],
           'chance': rng([s['data']['spawnSettings']['spawnChance'] for s in v]), 'rare_chance': rng([s['data']['rareItemSpawnChance'] for s in v]),
           'player_distance': rng([s['data']['spawnSettings']['playerDistance'] for s in v]), 'items': items}
    rq = sorted({s['data']['requiredStartSelectionId'] for s in v if s['data']['requiredStartSelectionId']})
    if rq: det['requires_start_choice'] = rq
    add('loot', scene, centroid(v, lambda s: s['pos']), '%s%s' % (key, ' x%d' % len(v) if len(v) > 1 else ''), det)
# ---- containers: same loot categories as the free spawners, but inside a cabinet/locker (often locked)
for scene, key, v in cluster(dedupe(containers, lambda x: (x['go'], tuple(x['pos'] or ()))), lambda s: s['scene'], lambda s: s['pos'],
                             lambda s: (s['data']['itemSpawnCategory'], s['locked'])):
    cat_name, locked = key; cat = CATS.get(cat_name)
    st = [s['data']['spawnSettings'] for s in v]
    on = sum(1 for x in st if x.get('respawnEnabled'))
    times = collections.Counter(spawn_info(s) for s in v if s['data']['spawnSettings'].get('spawnTime') is not None)
    det = {'kind': 'locked container' if locked else 'container', 'category': cat_name, 'count': len(v),
           'respawn': 'on' if on == len(v) else ('off' if on == 0 else 'mixed (%d of %d on)' % (on, len(v))),
           'spawn_time': [{'name': k[0], 'hours_min': k[1], 'hours_max': k[2], 'n': n} for k, n in times.most_common()],
           'chance': rng([x.get('spawnChance', 1) for x in st]), 'rare_chance': rng([s['data']['rareItemSpawnChance'] for s in v]),
           'items': {'common': cat['common'], 'rare': cat['rare']} if cat else {}, 'titles': sorted({s['title'] for s in v if s['title']})[:5]}
    if locked:
        det['lockpickable'] = all(s['pick'] for s in v); det['difficulty'] = rng([s['difficulty'] or 0 for s in v])
    add('loot', scene, centroid(v, lambda s: s['pos']), '%s%s' % (v[0]['title'] or cat_name, ' x%d' % len(v) if len(v) > 1 else ''), det)
for s in dedupe(bycls('PrefabSpawner'), lambda x: (x['go'], tuple(x['pos'] or ()))):
    st = s['data']['spawnSettings']; lab, lo, hi = spawn_info(s)
    det = {'kind': 'prefab spawner', 'category': re.sub(r'\s*\(\d+\)$', '', s['go']), 'count': 1, 'respawn': 'on' if st['respawnEnabled'] else 'off',
           'spawn_time': [{'name': lab, 'hours_min': lo, 'hours_max': hi, 'n': 1}], 'chance': round(st['spawnChance'], 3), 'rare_chance': None,
           'player_distance': st['playerDistance'], 'prefab_variants': len(s['data'].get('prefabsToSpawn') or []), 'spawn_points': len(s['data'].get('locations') or []),
           'items': {'note': 'spawns a prefab (recipe book, graffiti, trash) at one of its spawn points; prefab names are not stored as text'}}
    add('loot', s['scene'], s['pos'], s['go'], det)
for s in bycls('CollectibleStartPackage'):
    d = s['data']
    det = {'kind': 'one-time box', 'category': 'start package', 'count': 1, 'respawn': 'off', 'chance': round(d['spawnSettings']['spawnChance'], 3),
           'items': {'list': ['%s x%d' % (iname(i['itemReference']['ID']) if iname(i['itemReference']['ID']) != str(i['itemReference']['ID']) else i['itemReference']['name'], i['itemAmount']) for i in d.get('items', [])],
                     'oc': d.get('oc'), 'rm': d.get('rm')}}
    add('loot', s['scene'], s['pos'], s['go'] or 'start package', det)

# ---- locks
def lock_sig(l):
    kind = 'key' if l['key'] else ('lockpick' if l['lockpickable'] else 'no key, not pickable')
    return (l['cls'] == 'BreakableLock', kind, l['key'], round(l['difficulty'] or 0, 2), l['lockpickable'], l['other'] if l['cls'] == 'DoorChangelevel' else None, l['strength'])
for scene, key, v in cluster(dedupe(doors, lambda x: (x['cls'], x['go'], tuple(x['pos'] or ()))), lambda l: l['scene'], lambda l: l['pos'], lock_sig):
    l = v[0]; br, kind, kn, diff, pick, other, strength = key
    det = {'kind': 'breakable lock' if br else 'door lock', 'count': len(v), 'lock': kind, 'difficulty': diff, 'lockpickable': pick, 'key_item': kn,
           'difficulty_rises_per_attempt': l['inc'], 'difficulty_step': round(l['inc_amount'], 3) if l['inc'] and l['inc_amount'] is not None else None}
    if br: det['strength'] = strength
    dest = place(int(name_to_scene[other][5:])) if other in name_to_scene else other
    if other: det['leads_to'] = dest
    lab = ('Breakable lock (strength %s)' % strength) if br else ('Locked door' + (' to %s' % dest if other else '') + ' - ' + (('key: ' + kn) if kn else ('lockpick, difficulty %g' % diff if pick else 'not pickable, no key set (opened by script, keypad or task)')))
    add('locks', scene, centroid(v, lambda i: i['pos']), lab + (' x%d' % len(v) if len(v) > 1 else ''), det)
kps = dedupe(bycls('Keypad'), lambda x: (x['go'], tuple(x['pos'] or ())))
for scene, key, v in cluster(kps, lambda k: k['scene'], lambda k: k['pos'], lambda k: KEYPAD_TYPE.get(k['data']['type'], '?')):
    det = {'kind': key, 'count': len(v), 'note': 'code not included'}
    add('locks', scene, centroid(v, lambda k: k['pos']), ('Rotary lock' if key == 'RotaryLock' else 'Keypad') + (' x%d' % len(v) if len(v) > 1 else ''), det)

# ---- banks
test_banks_skipped = 0
for b in dedupe(bycls('Bank'), lambda x: (x['data']['BankName'], tuple(x['pos'] or ()))):
    d = b['data']; mode = BANK_MODE.get(d['mode'], '?%s' % d['mode'])
    if d['BankName'].lower().startswith('test'): test_banks_skipped += 1; continue      # developer test objects, not real places
    det = {'kind': {'Exchange': 'money exchange', 'WithdrawOnly': 'ATM'}.get(mode, 'bank / vault'), 'name': d['BankName'], 'mode': mode, 'currencies': BANK_CUR.get(d['currencies'], '?'),
           'object': b['go'], 'test_object': d['BankName'].lower().startswith('test')}
    if mode != 'Exchange':
        det.update({'rm_supply': d['TotalRMSupply'], 'oc_supply': d['TotalOCSupply'], 'daily_rm_income': d['DailyAverageRmIncome'], 'interest': round(d['Interest'], 5),
                    'max_rm_loan': d['Max_RM_Loan'], 'max_oc_loan': d['Max_OC_Loan'], 'loan_months': d['PaymentTimemonths']})
    else:
        det.update({'os_per_rm': d['OS_RM_Ratio'], 'rm_per_os': d['RM_OS_Ratio']})
    add('banks', b['scene'], b['pos'], '%s (%s)' % (d['BankName'], det['kind']), det)

# ---- mail
for m in dedupe(bycls('Mailbox'), lambda x: (x['go'], tuple(x['pos'] or ()))):
    mode = MAIL_MODE.get(m['data']['mode'], '?%s' % m['data']['mode'])
    add('mail', m['scene'], m['pos'], '%s (%s)' % (m['data']['title'] or 'Mailbox', mode.lower()), {'kind': 'mailbox', 'mode': mode, 'object': m['go']})
for p in dedupe(bycls('ParcelLocker'), lambda x: (x['go'], tuple(x['pos'] or ()))):
    ls = p['data']['lockers']; dim = ls[0]['maxDimensions'] if ls else {}
    add('mail', p['scene'], p['pos'], 'Parcel locker (%d hatches)' % len(ls),
        {'kind': 'parcel locker', 'hatches': len(ls), 'max_size_m': [round(dim.get(k, 0), 2) for k in 'xyz']})

# ---- Osrat signals: one marker per trigger (same GUID in two scenes = the same spot seen from two levels, keep the first)
seen_g = set()
for o in osrat:
    if o['disabled'] or (o['guid'] and o['guid'] in seen_g): continue
    seen_g.add(o['guid'])
    enc = o['encounter'] or not o['go'].startswith('WastelandGlowTrigger')
    det = {'kind': 'encounter' if enc else 'glow', 'object': o['go'], 'radius': o['outer'], 'inner_radius': o['inner']}
    add('osrat', o['scene'], o['pos'], ('Osrat encounter' if enc else 'Osrat signal (red glow)'), det)

# ---- Osrat bodies and red things: glow objects closer than 1.5 m in one scene are one spot
bseen = set()
for b in bodies:
    k = (b['scene'], b['kind'], round(b['pos'][0] / 1.5), round(b['pos'][2] / 1.5))
    if k in bseen: continue
    bseen.add(k)
    add('osrat', b['scene'], b['pos'], 'Red glowing body' if b['kind'] == 'body' else 'Red thing (touch it)', {'kind': b['kind'], 'object': '', 'radius': None, 'inner_radius': None})
print('osrat bodies', sum(1 for b in bodies if b['kind'] == 'body'), 'red things', sum(1 for b in bodies if b['kind'] == 'redthing'), 'spots', len(bseen), flush=True)

# ---------------------------------------------------------------- summary
diffs = []
for dc in bycls('DifficultyController'):
    for df in dc['data']['difficulties']:
        diffs.append({'name': df['difficultyName'], 'respawningTime_enum': df['respawningTime']})
summ = {'markers': len(markers), 'by_layer': collections.Counter(m['layer'] for m in markers), 'by_map': collections.Counter(str(m['map']) for m in markers),
        'by_layer_map': {l: dict(collections.Counter(str(m['map']) for m in markers if m['layer'] == l)) for l in sorted({m['layer'] for m in markers})},
        'no_map_position': sum(1 for m in markers if m['map'] is None),
        'no_map_position_by_layer': dict(collections.Counter(m['layer'] for m in markers if m['map'] is None)),
        'no_map_position_reasons': {'%s: %s' % k: v for k, v in nopos_reasons.items()},
        'raw_objects': {'item spawners': len(spawners), 'prefab spawners': len(bycls('PrefabSpawner')), 'locked doors/locks': len(doors), 'keypads': len(kps)}}
meta = {'source_files': ['extracted/scan_levels.json (cached)', 'level files (doors)', 'gamedata/StorageSpawnCategory.json', 'gamedata/Items.json', 'gamedata/LevelNames.bytes'],
        'map_coordinates': 'map x = world x, map y = world z; same as machine_sources.py world positions. Interiors drawn at their building door (SCENELOC else DoorChangelevel).',
        'spawn_time_units': 'game hours, from IL SpawnSettings.SetSpawnTime; enum Default 22-25 h, VeryShort 1-2 h, Short 5-7 h, Long 48-72 h, VeryLong 144-192 h, EveryDay once per game day; then scaled by difficulty respawningTime',
        'difficulty_respawningTime': diffs, 'respawningTime_enum': 'GetRespawningTime multiplier enum: 0 = x1, 1 = off, 2 = x0.25, 3 = x0.5, 4 = x0.75, 5 = x1.25 ... (from discovery_B C14)',
        'interior_sources': {sname(k): v for k, v in sorted(interior_src.items(), key=lambda kv: sidx(kv[0]))},
        'interior_pos': {sname(k): list(v) for k, v in sorted(interior_pos.items(), key=lambda kv: sidx(kv[0])) if v and v[0]},   # building door per interior scene (map, x, y); used by Live
        'bank_mode_enum': BANK_MODE, 'mailbox_mode_enum': MAIL_MODE, 'notes': ['keypad codes deliberately not included', 'developer test banks (name starts with Test) left out: %d objects' % test_banks_skipped]}
json.dump({'meta': meta, 'summary': summ, 'loot_categories': CATS, 'markers': markers}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(json.dumps(summ, indent=1, default=str))
