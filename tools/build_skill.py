"""Add what the fail chance needs to data2.json. Run after build_data2.py (and machines.py).
Game rule (Assembly-CSharp, Recipe.CurrentFailChance, 0.5.19), with s = your skill, m = MinimumSkill, q = machine quality:
  if m > s: q = q / (0.5*(m-s) + 1)
  fail = 1 - ((1 - base/max(q,1)) * min(q,1) * sober + 0.03 * max(0, s-m) * SkillFactor)
  if m > s: fail = fail * (1+fail)^(m-s);  clamp 0..1;  base 0 or 1 stays as is.  Skill is capped at 15.
Adds per recipe: sf (SkillFactor, when not 1), hms (HardMinimumSkill); D.machines = {station: [[name, quality], ...]}."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); GD = os.path.join(HERE, '..', 'gamedata')
RJ = json.loads(open(os.path.join(GD, 'Recipes.json'), 'rb').read().decode('utf-16').lstrip('﻿'))['Recipes']
MAC = json.load(open(os.path.join(HERE, 'extracted', 'machines.json'), encoding='utf-8'))
TYPES = ('None Basic Oven Stove Mashing Fermenter Distillery WaterSource Grinder Machining ChemicalLab Woodworking Microwave CoffeeMaker PaperWork '
         'Grow GrowMushrooms BreedAnimals Misc SludgeTank Engineering Electronics GrowVines Debug Inventory Furnace Printer3D Assembly Compost Kitchen '
         'Malting Sewing Crusher Loom Anvil ChemicalRefinery GrowAquatic Press Bottler').split()   # enum RecipeType, in order
P = os.path.join(HERE, 'data2.json'); D = json.load(open(P, encoding='utf-8'))
BY = {r['ID']: r for r in RJ}
st_of_type = {}
for r in D['recipes']:
    g = BY.get(r['id'])
    if not g: continue
    st_of_type.setdefault(g['Type'], r['st'])
    sf = g.get('SkillFactor', 1)
    if sf != 1: r['sf'] = round(sf, 3)
    else: r.pop('sf', None)
    if g.get('HardMinimumSkill'): r['hms'] = 1
SRCP = os.path.join(HERE, 'extracted', 'machine_sources.json')
SRC = json.load(open(SRCP, encoding='utf-8')) if os.path.exists(SRCP) else {'shops': [], 'placed': []}
import struct, re
b_ = open(os.path.join(GD, 'LevelNames.bytes'), 'rb').read(); n_ = struct.unpack_from('<i', b_, 0)[0]; p_ = 4; LV = []
for _ in range(n_):
    L_ = b_[p_]; p_ += 1; LV.append(b_[p_:p_ + L_].decode('utf-8', 'replace')); p_ += L_
import sys; sys.path.insert(0, HERE)
from build_learn_place import place          # same place labels as the "where to learn" box
def scene_name(f): i = int(re.sub(r'\D', '', f)); return LV[i] if i < len(LV) else f
TOWN = (-71.2, -105.2, 128.8, 94.8); MINES = (-394.9, -425.9, 504.9, 474.0)   # map extents (template MAPS), map units = world x, z
def mappos(scene, pos):
    if not pos: return [None, None, None]
    x, z = pos[0], pos[2]
    if 'Mines' in scene: ext, mp = MINES, 'mines'
    elif re.search(r'Tenement|Bazaar|Deekula', scene): ext, mp = TOWN, 'town'
    else: return [None, None, None]                      # metro, city gates: not on our two maps
    return [mp, x, z] if ext[0] <= x <= ext[2] and ext[1] <= z <= ext[3] else [None, None, None]
# D.mach[i] = {n, q, buy: [[furniture, OC, RM]], shops: [[shop, place, map, x, z, scene]], world: [[place, count, map, x, z, scene]]}
# x, z: the object's own world position; the page uses the building's door (SCENELOC) instead when it knows one, since interiors sit apart
MI = []
for m in MAC:
    titles = {b[0] for b in m.get('buy', [])}
    shops = {}
    for s in SRC['shops']:
        if s.get('go') in ('Relay_custom_painting', 'Test Cube') or re.search(r'Test|Debug', scene_name(s['scene'])): continue
        if titles & set(s['items']):
            sc = scene_name(s['scene']); shops[((s.get('title') or '').strip() or 'Furniture shop', place(sc))] = mappos(sc, s.get('pos')) + [sc]
    world = {}
    for p in SRC['placed']:
        if p['name'] == m['name'] and abs(p['q'] - m['q']) < 0.01:
            sc = scene_name(p['scene']); k = place(sc)
            if re.search(r'Test|Debug', sc): continue
            if k in world: world[k][1] += 1
            else: world[k] = [k, 1] + mappos(sc, p.get('pos')) + [sc]
    MI.append({'n': m['name'], 'q': m['q'], 'buy': m.get('buy', []), 'shops': [[a, b] + v for (a, b), v in sorted(shops.items())], 'world': sorted(world.values()), **({'mods': m['mods']} if m.get('mods') else {})})
# output quality (game: PlayerStats.SkillQuality, ItemQualityData.ApplyQuality): items with a non-fixed quality get q=1, q=2 when it changes their value
b_ = open(os.path.join(GD, 'Items.json'), 'rb').read(); enc_ = 'utf-16' if b_[:2] in (bytes([255, 254]), bytes([254, 255])) else 'utf-8-sig'
ITJ = json.loads(b_.decode(enc_)); ITJ = ITJ if isinstance(ITJ, list) else next(v for v in ITJ.values() if isinstance(v, list))
for it in ITJ:
    e = D['items'].get(str(it['ID']))
    if not e: continue
    e.pop('q', None)
    for m in it.get('Meta') or []:
        if isinstance(m, dict) and m.get('$type') == 'OS.Items.ItemQualityData' and not m.get('fixedQuality'):
            e['q'] = 2 if 'Value' in (m.get('modifies') or '') else 1
for r in D['recipes']:
    g = BY.get(r['id']); ms_ = (g or {}).get('metaSettings') or {}
    r.pop('qf', None); r.pop('fq', None); r.pop('rc', None); r.pop('xc', None)
    # machine conditions (RecipeInfoUI.CheckModifiers): the machine needs every RequiredConditions entry and none of the ExcludingConditions
    if g and g.get('RequiredConditions'): r['rc'] = g['RequiredConditions']
    if g and g.get('ExcludingConditions'): r['xc'] = g['ExcludingConditions']
    if ms_.get('qualityFactor', 1) != 1: r['qf'] = ms_['qualityFactor']
    if ms_.get('useFixedQuality'): r['fq'] = ms_.get('fixedQuality', 1)
mach = {}
for i, m in enumerate(MAC):
    for t in m['types']:
        ty = TYPES[t]
        if ty == 'Basic': continue            # stoves and kitchens also run "by hand" recipes; by hand itself has no machine
        st = st_of_type.get(ty)
        if not st: continue
        e = [m['name'], m['q'], i]
        if e not in mach.setdefault(st, []): mach[st].append(e)
for st in mach: mach[st].sort(key=lambda e: (e[1], e[0]))
# [English key, display name (translated by build_uk/build_fi), [[name, quality, index into D.mach], ...]]; settings use the English key
D['machines'] = [[st, st, mach[st]] for st in sorted(mach)]
D['mach'] = MI
D['skills'] = [[s, s] for s in sorted({r['sk'] for r in D['recipes'] if r.get('sk') and r['sk'] != 'None'})]
json.dump(D, open(P, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('machines for', len(mach), 'stations;', sum(1 for r in D['recipes'] if 'sf' in r), 'recipes with a skill factor')
print('skills', [s[0] for s in D['skills']])
