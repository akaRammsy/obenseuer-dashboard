"""Static crafting workstations placed in the game world (read-only on the game folder).
Usage:  <project>\\venv_unity\\Scripts\\python -I find_stations.py [<...\\Obenseuer_Data>] [out stations.json] [--rescan]
Needs (project folder <project>\\obenseuer): gamedata\\LevelNames.bytes, tools\\extracted\\machines.json.
Step 1 (slow, ~minutes): scan every levelNN file for `manufacturing` / `manufacturingProcess` components (ManuName, quality, recipe types, owner,
  PermissionToTake, interactDisabled, own _Lock, ...) and for DoorChangelevel (scene graph + lock). Result cached next to the output as
  stations_scan_cache.json (use --rescan to redo).
Step 2: reuse feat_maplayers.py logic unchanged: world() transform chain, OUTDOOR/EXTENT, SCENELOC door positions, interior position =
  SCENELOC else the DoorChangelevel that leads in (nested interiors inherit the parent's door); map x = world x, map y = world z.
Step 3: access = least restrictive entry path from an outdoor scene (door locks along the path) combined with the machine's own lock."""
import sys, os, re, json, glob, math, collections, heapq
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, '..')
args = [a for a in sys.argv[1:] if not a.startswith('--')]
D = args[0] if args else r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer\Obenseuer_Data"
OUT = args[1] if len(args) > 1 else os.path.join(HERE, 'stations.json')
CACHE = os.path.join(os.path.dirname(os.path.abspath(OUT)), 'stations_scan_cache.json')
GD = os.path.join(PROJ, 'gamedata')

# ---------------- copied from tools\feat_maplayers.py ----------------
def level_names():
    b = open(os.path.join(GD, 'LevelNames.bytes'), 'rb').read(); i, n = 4, []
    while i < len(b):
        l = b[i]; n.append(b[i + 1:i + 1 + l].decode('utf8')); i += 1 + l
    return n
NAMES = level_names()
OUTDOOR = {'Open Sewer Tenement': 'town', 'Open Sewer Bazaar': 'town', 'Open Sewer Mines': 'mines'}
EXTENT = {'town': [-71.19140625005, -105.17578124995, 128.78417968745, 94.79980468755],
          'mines': [-394.939062748352683, -425.907102001661315, 504.92648880860969, 473.958449555301058]}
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
PLACE_OUT = {'Open Sewer Tenement': 'Residential district', 'Open Sewer Bazaar': 'Bazaar streets', 'Open Sewer Mines': 'Mines',
             'Open Sewer Intro': 'Intro', 'Interior Start': 'Start room'}
def place(i):
    n = NAMES[i] if i < len(NAMES) else 'level%d' % i
    if n in PLACE_OUT: return PLACE_OUT[n]
    return re.sub(r'^Interior Bazaar ', 'Bazaar: ', re.sub(r'^Interior Mines ', 'Mines: ', re.sub(r'^Interior Tenement ', 'Tenement: ', n)))
def sidx(scene): return int(re.sub(r'\D', '', scene))
def sname(scene): return NAMES[sidx(scene)] if sidx(scene) < len(NAMES) else scene
def round1(v): return round(v + 0.0, 1)
def to_map(scene, pos, interior_pos):
    n = sname(scene)
    if n in OUTDOOR:
        if not pos: return None, None, None, False
        m = OUTDOOR[n]; x, y = pos[0], pos[2]; e = EXTENT[m]
        if (abs(x) < 1e-6 and abs(pos[2]) < 1e-6) or not (e[0] <= x <= e[2] and e[1] <= y <= e[3]): return None, None, None, False
        return m, round1(x), round1(y), False
    ip = interior_pos.get(scene)
    if ip: return ip[0], ip[1], ip[2], True
    return None, None, None, True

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
def go_info(obj):
    """(world pos, GameObject name, active flag, [parent names up to 4])"""
    try:
        go = obj.read(check_read=False).m_GameObject.read()
        for c in go.m_Component:
            r = c.component.read()
            if r.__class__.__name__ in ('Transform', 'RectTransform'):
                x, y, z = world(r)
                par, t = [], r
                for _ in range(4):
                    if not (t.m_Father and t.m_Father.m_PathID): break
                    t = t.m_Father.read(); par.append(t.m_GameObject.read().m_Name)
                return [round(x, 1), round(y, 1), round(z, 1)], go.m_Name, int(go.m_IsActive), par
    except Exception: pass
    return None, '', 1, []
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
            t = o.read_typetree(); name = t.get('itemName') or t.get('m_Name') or t.get('title')
    except Exception: name = None
    KEYCACHE[ck] = name or ('key #%s' % pid)
    return KEYCACHE[ck]

# ---------------- step 1: scan ----------------
def cut_nodes(cls, last):
    n = gen.get_nodes_up('Assembly-CSharp', cls); names = [c.m_Name for c in n.m_Children]
    n.m_Children = n.m_Children[:names.index(last) + 1]; return n
def scan():
    machines, edges = [], []
    CLS = {}
    levels = sorted([p for p in glob.glob(os.path.join(D, 'level*')) if re.fullmatch(r'level\d+', os.path.basename(p))], key=lambda p: sidx(os.path.basename(p)))
    for f in levels:
        scene = os.path.basename(f)
        try: env = UnityPy.load(f)
        except Exception as e: print('skip', scene, e, flush=True); continue
        env.typetree_generator = None
        af = list(env.files.values())[0]
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour': continue
            try:
                sp = obj.read(check_read=False).m_Script; ck = (sp.m_FileID, sp.m_PathID)
                if ck not in CLS: CLS[ck] = sp.read().m_ClassName
                cls = CLS[ck]
            except Exception: continue
            if cls in ('manufacturing', 'manufacturingProcess'):
                t = None
                for last in ('lockOnExit', 'EquipmentQuality'):
                    try: t = obj.read_typetree(nodes=cut_nodes(cls, last), check_read=False); break
                    except Exception: t = None
                if not t: print('unreadable', scene, cls, flush=True); continue
                pos, goname, active, par = go_info(obj)
                lk = t.get('_Lock') or {}
                machines.append({'scene': scene, 'cls': cls, 'name': t['ManuName'].strip(), 'q': round(t['EquipmentQuality'], 2),
                                 'types': list(t.get('Recipes') or []), 'title': (t.get('title') or '').strip(), 'global': t.get('global'),
                                 'interactDisabled': t.get('interactDisabled'), 'broken': t.get('broken'), 'take': t.get('PermissionToTake'),
                                 'owner': t.get('owner'), 'lock': {'locked': lk.get('Locked'), 'lockpickable': lk.get('Lockpickable'),
                                 'difficulty': lk.get('Difficulty'), 'key': key_name(af, lk.get('keyItem') or {}) if lk.get('Locked') else None} if lk else None,
                                 'pos': pos, 'go': goname, 'active': active, 'parents': par})
            elif cls == 'DoorChangelevel':
                try:
                    env.typetree_generator = gen; t = obj.read_typetree()
                except Exception: continue
                finally: env.typetree_generator = None
                pos, goname, active, par = go_info(obj)
                lk = t.get('_Lock') or {}
                edges.append({'scene': scene, 'other': t.get('OtherLevel'), 'pos': pos, 'go': goname, 'title': t.get('title') or '',
                              'locked': lk.get('Locked'), 'lockpickable': lk.get('Lockpickable'), 'difficulty': lk.get('Difficulty'),
                              'key': key_name(af, lk.get('keyItem') or {}) if lk.get('Locked') else None})
        print(scene, 'machines', len(machines), 'edges', len(edges), flush=True)
    return {'machines': machines, 'edges': edges}

if '--rescan' in sys.argv or not os.path.exists(CACHE):
    S = scan(); json.dump(S, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False)
else:
    S = json.load(open(CACHE, encoding='utf-8'))
machines, edges = S['machines'], S['edges']

# ---------------- step 2: interior positions (feat_maplayers BFS) ----------------
name_to_scene = {n: 'level%d' % i for i, n in enumerate(NAMES)}
interior_pos, interior_src = {}, {}
for n, (m, x, y) in SCENELOC.items():
    if n in name_to_scene: interior_pos[name_to_scene[n]] = (m, x, y); interior_src[name_to_scene[n]] = 'SCENELOC'
out_scenes = [name_to_scene[n] for n in OUTDOOR if n in name_to_scene]
by_from = collections.defaultdict(list)
for e in edges:
    if e['other'] in name_to_scene: by_from[e['scene']].append((name_to_scene[e['other']], e['pos']))
frontier, seen = list(out_scenes), set(out_scenes)
while frontier:
    nxt = []
    for s in frontier:
        outdoor = sname(s) in OUTDOOR; here = interior_pos.get(s)
        tgt = collections.defaultdict(list)
        for t, pos in by_from.get(s, []):
            if t in seen: continue
            tgt[t].append(pos)
        for t, ps in tgt.items():
            seen.add(t); nxt.append(t)
            if t in interior_pos: continue
            if outdoor:
                m = OUTDOOR[sname(s)]; ps = [p for p in ps if p]
                if not ps: continue
                x, y = ps[0][0], ps[0][2]; ex = EXTENT[m]
                if not (ex[0] <= x <= ex[2] and ex[1] <= y <= ex[3]): continue
                interior_pos[t] = (m, round1(x), round1(y)); interior_src[t] = 'door in %s' % sname(s)
            elif here:
                interior_pos[t] = here; interior_src[t] = 'inside %s' % sname(s)
    frontier = nxt

# ---------------- step 3: entry restriction per scene (Dijkstra over doors; rank = least restrictive path) ----------------
def door_rank(e):
    """(rank, text): 0 free, 1 lockpick, 2 key, 3 locked without key (script/keypad/task opens it)"""
    if not e['locked']: return 0, 'open'
    if e['key']: return 2, 'key: %s' % e['key']
    if e['lockpickable']: return 1, 'lockpick (difficulty %s)' % e['difficulty']
    return 3, 'locked, no key, not pickable (opened by script/keypad/task)'
best = {s: (0, [], 'start') for s in out_scenes}
pq = [(0, s) for s in out_scenes]
while pq:
    r, s = heapq.heappop(pq)
    if best[s][0] != r: continue
    for e in edges:
        if e['scene'] != s or e['other'] not in name_to_scene: continue
        t = name_to_scene[e['other']]; rr, tx = door_rank(e)
        nr = max(r, rr); path = best[s][1] + [('%s -> %s' % (sname(s), e['other']), tx)]
        if t not in best or nr < best[t][0] or (nr == best[t][0] and len(path) < len(best[t][1])):
            best[t] = (nr, path, ''); heapq.heappush(pq, (nr, t))

# ---------------- step 4: station records ----------------
MAC = json.load(open(os.path.join(PROJ, 'tools', 'extracted', 'machines.json'), encoding='utf-8'))
TYPES = ('None Basic Oven Stove Mashing Fermenter Distillery WaterSource Grinder Machining ChemicalLab Woodworking Microwave CoffeeMaker PaperWork '
         'Grow GrowMushrooms BreedAnimals Misc SludgeTank Engineering Electronics GrowVines Debug Inventory Furnace Printer3D Assembly Compost Kitchen '
         'Malting Sewing Crusher Loom Anvil ChemicalRefinery GrowAquatic Press Bottler').split()
mac_idx = {(m['name'], round(m['q'], 2)): i for i, m in enumerate(MAC)}
RANK_ACCESS = {0: 'always', 1: 'key/door', 2: 'key/door', 3: 'unknown'}
stations = []
skipped = collections.Counter()
for m in machines:
    sc = m['scene']; n = sname(sc)
    if re.search(r'Test|Debug', n): skipped['test/debug scene'] += 1; continue
    mp, x, y, inside = to_map(sc, m['pos'], interior_pos)
    ow = m.get('owner') or {}
    idx = mac_idx.get((m['name'], m['q']))
    ev = []
    lk = m.get('lock')
    if lk and lk.get('locked'):
        if lk.get('key'): acc, note = 'key/door', 'machine _Lock locked, key item "%s"' % lk['key']
        elif lk.get('lockpickable'): acc, note = 'key/door', 'machine _Lock locked, lockpick difficulty %s' % lk.get('difficulty')
        else: acc, note = 'unknown', 'machine _Lock locked, no key, not pickable (script-opened)'
        ev.append(note)
    else:
        if sc in best:
            r, path, _ = best[sc]; acc = RANK_ACCESS[r]
            if sname(sc) in OUTDOOR: ev.append('outdoor scene %s: no door' % n)
            else: ev.append('entry path %s' % ('; '.join('%s [%s]' % p for p in path) or 'n/a'))
            if r == 1: ev.append('door can be lockpicked')
        else:
            acc = 'unknown'; ev.append('scene not reachable through DoorChangelevel graph from outdoor scenes')
    if m.get('interactDisabled'): ev.append('interactDisabled=1 (decor/disabled in the scene file; script may enable)')
    if m.get('broken'): ev.append('broken=1 in scene file')
    if not m.get('active', 1): ev.append('GameObject inactive in scene file')
    if ow.get('ID') == 0 and ow.get('name') == 'Player': ev.append('owner Player (player\'s own home/property)')
    elif ow.get('name') and ow.get('ID', 0) not in (0, -1, 10001): ev.append('owner NPC %s (id %s)' % (ow['name'], ow['ID']))
    if m.get('take'): ev.append('PermissionToTake=1')
    qname = None
    st = [TYPES[t] for t in m['types'] if t < len(TYPES) and TYPES[t] not in ('Basic',)]
    stations.append({
        'type': m['name'], 'machine_idx': idx, 'quality': m['q'], 'recipe_types': st, 'display_name': m['title'] or None,
        'scene': n, 'level': sc, 'place': place(sidx(sc)), 'map': mp, 'x': x, 'y': y, 'inside': inside,
        'building': n if inside else None, 'position_source': ('object world pos' if not inside else interior_src.get(sc, 'unplaced')),
        'world_pos': m['pos'], 'go': m['go'], 'parents': m['parents'],
        'access': acc, 'access_detail': None, 'access_evidence': '; '.join(ev),
        'owner': ow.get('name') or None, 'owner_id': ow.get('ID'), 'interact_disabled': bool(m.get('interactDisabled')),
        'player_property': bool(ow.get('ID') == 0 and ow.get('name') == 'Player')})
# access_detail: key name / lockpick difficulty
for s in stations:
    mm = re.search(r'key item "([^"]+)"|key: ([^\]\);]+)', s['access_evidence'])
    if s['access'] == 'key/door':
        if mm: s['access_detail'] = (mm.group(1) or mm.group(2)).strip()
        else:
            m2 = re.search(r'lockpick[^;\]]*', s['access_evidence'])
            if m2: s['access_detail'] = m2.group(0).strip()
# hint: locked internal doors (flat/room doors, plain Door objects) near the machine, from the cached level scan of tools\extracted\scan_levels.json
SCAN = os.path.join(PROJ, 'tools', 'extracted', 'scan_levels.json')
if os.path.exists(SCAN):
    ldoors = collections.defaultdict(list)
    for x in json.load(open(SCAN))['out']:
        if x['cls'] == 'Door' and (x['data'].get('_Lock') or {}).get('Locked') and x.get('pos'):
            lk = x['data']['_Lock']; ldoors[x['scene']].append((x['pos'], lk.get('Difficulty'), bool(lk.get('Lockpickable')), bool((lk.get('keyItem') or {}).get('m_PathID'))))
    for s in stations:
        L = ldoors.get(s['level'], []); s['locked_internal_doors_in_scene'] = len(L)
        if L and s['world_pos']:
            d, p = min((math.dist(s['world_pos'], q[0]), q) for q in L)
            if d <= 4.0:
                s['near_locked_door_m'] = round(d, 1)
                s['access_evidence'] += '; locked internal door %.1f m away (%s) - machine may sit behind it' % (d, 'lockpick diff %s' % p[1] if p[2] else ('has key item' if p[3] else 'no key, not pickable'))
method = ('Scanned every levelNN file (UnityPy, same TypeTreeGenerator as machine_sources.py) for manufacturing/manufacturingProcess components, '
          'reading fields up to lockOnExit (ManuName, EquipmentQuality, Recipes, owner, PermissionToTake, interactDisabled, broken, _Lock) and for DoorChangelevel '
          '(OtherLevel + _Lock). Reused feat_maplayers.py unchanged: world() transform chain, OUTDOOR/EXTENT, SCENELOC, door-based interior positions; map x = world x, '
          'map y = world z. Machine type/idx matched to tools\\extracted\\machines.json by (ManuName, quality). Access = machine _Lock, else least restrictive door path '
          'from outdoor scenes. Quests/jobs/rent are NOT read (not stored on these objects).')
gaps = [
    'No rent / tenement-upgrade / job / quest unlock is stored on the machine objects or doors; access is only the door/machine locks. Doors "locked, no key, not pickable" are opened by scripts, keypads or tasks and are marked unknown.',
    'Plain interior Door objects (flat and room doors inside apartment blocks) are not on the path graph; only DoorChangelevel (building entrances) are. A near_locked_door_m hint is added but not decisive.',
    'Many interiors are apartment blocks/shops (Murju, Mentti, Kolhola, Mallment...): kitchens there may be tenant flats or shop displays; the scene files do not say whether the player may use them. Owner field is only a note (Default Male id 10001 = generic).',
    'interactDisabled/broken/inactive flags are read from the scene file only; scripts can change them at runtime.',
    'Interiors are drawn at the building door (like feat_maplayers), so interior stations of one building share one map point; their world_pos is inside the interior scene.']
res = {'stations': stations, 'method': method, 'gaps': gaps}
json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
c = collections.Counter(s['type'] for s in stations)
print('stations', len(stations), 'unplaced', sum(1 for s in stations if s['map'] is None), 'skipped', dict(skipped))
print(collections.Counter(s['access'] for s in stations))
