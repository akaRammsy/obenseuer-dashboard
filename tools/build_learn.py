"""Add 'learn' (where each recipe is learned) to data2.json. Run after build_data2.py and recipe_sources.py.
Sources: Items.json readables (magazines, books: tag pools), Recipes.json (RecipeRequired, RecipeTags, skill),
extracted/recipe_sources.json (recipe notes and recipe books placed in scenes), LevelNames.bytes.
learn[rid] = list of entries:
  ["known"]                                  not RecipeRequired: known from the start
  ["read", itemId, pool, max]                a readable item teaches `max` random recipes from a pool of `pool`
  ["item", itemId]                           a readable item that teaches this recipe for sure
  ["book", place, scene, pool, max, n]       recipe books placed in a scene (n copies), random from a pool
  ["note", place, scene, n]                  a recipe note for exactly this recipe, placed in a scene"""
import json, os, re, struct, collections
HERE = os.path.dirname(os.path.abspath(__file__)); GD = os.path.join(HERE, '..', 'gamedata')
items = json.loads(open(os.path.join(GD, 'Items.json'), 'rb').read().decode('utf-8-sig'))
RJ = json.loads(open(os.path.join(GD, 'Recipes.json'), 'rb').read().decode('utf-16').lstrip('﻿'))['Recipes']
SRC = json.load(open(os.path.join(HERE, 'extracted', 'recipe_sources.json'), encoding='utf-8'))['objs']
b = open(os.path.join(GD, 'LevelNames.bytes'), 'rb').read(); n = struct.unpack_from('<i', b, 0)[0]; p = 4; LV = []
for _ in range(n):
    L = b[p]; p += 1; LV.append(b[p:p + L].decode('utf-8', 'replace')); p += L
SCENE = {'Open Sewer Tenement': 'Residential market square', 'Interior Tenement A': 'Tenement A', 'Interior Tenement B': 'Tenement B (Passmore)',
         'Interior Tenement Deekula C': 'Deekula C', 'Interior Tenement General Store': 'One Stop Shop', 'Interior Tenement Speakeasy': 'Speakeasy, Tenement A basement',
         'Interior Tenement Gatehouse': 'Gatehouse jail', 'Interior Mines Shroom Farm Apartment': 'Mines shroom farm', 'Interior Mines Canteen': 'Mines canteen',
         'Interior Mines Office': 'Mines office', 'Interior Mines Potato Mine': 'Potato Mine (Mines)', 'Open Sewer Mines': 'Mines', 'Open Sewer Bazaar': 'Bazaar streets'}
def place(scene):
    s = SCENE.get(scene) or re.sub(r'^Interior Bazaar ', 'Bazaar: ', re.sub(r'^Interior Tenement ', '', re.sub(r'^Interior Mines ', 'Mines: ', scene)))
    return s
RBY = {r['ID']: r for r in RJ}
req = [r for r in RJ if r['RecipeRequired']]
def pool(tag=None, types=None, lo=0, hi=99, ids=(), mode='Any'):
    """Recipes a readable/book can teach. Mode Any: has the tag OR its station type is listed; Required: tag AND type."""
    out = {i for i in ids if i in RBY}
    for r in RJ:
        if not (lo <= r['MinimumSkill'] <= hi): continue
        ht = bool(tag) and tag in r['RecipeTags']; ty = bool(types) and r['Type'] in types
        if (ht and (ty or not types)) if mode == 'Required' else (ht or ty): out.add(r['ID'])
    return out
learn = collections.defaultdict(list)
for r in RJ:
    if not r['RecipeRequired']: learn[r['ID']].append(['known'])
# readables
for it in items:
    for a in (it['Actions'] or []):
        if 'RecipeTag' not in a: continue
        fixed = [x['ID'] for x in (a['Recipes'].get('$content', []) if isinstance(a['Recipes'], dict) else a['Recipes'])]
        tag = a.get('RecipeTag') or None
        if fixed and not tag:
            for rid in fixed: learn[rid].append(['item', it['ID']])
            continue
        if not tag: continue
        pl = pool(tag, a.get('RecipeTypes') or None, a.get('RecipeSkillRangeMin', 0), a.get('RecipeSkillRangeMax', 99), mode=a.get('RecipeTagMode', 'Any'))
        mx = a.get('MaxRecipes', 1)
        for rid in pl:
            if RBY[rid]['RecipeRequired']: learn[rid].append(['read', it['ID'], len(pl), mx if mx > 0 else len(pl)])
# scene objects
books = collections.Counter(); notes = collections.Counter()
for o in SRC:
    d = o['data']; sc = LV[int(o['scene'][5:])] if int(o['scene'][5:]) < len(LV) else o['scene']
    if o['cls'] == 'CollectibleRecipe' and d.get('recipe', {}).get('ID'):
        notes[(d['recipe']['ID'], sc)] += 1
    elif o['cls'] == 'CollectibleRecipes':
        for x in d.get('recipes', []): notes[(x['ID'], sc)] += 1
    elif o['cls'] == 'CollectibleRecipeBook':
        sr = d.get('SkillRange', {'x': 0, 'y': 99})
        books[(d.get('RecipeTag') or '', tuple(d.get('Recipes') or []), sr.get('x', 0), sr.get('y', 99), d.get('maxRecipes', 1), sc)] += 1
for (rid, sc), k in notes.items(): learn[rid].append(['note', place(sc), sc, k])
for (tag, ids, lo, hi, mx, sc), k in books.items():
    pl = pool(tag or None, None, lo, hi, ids)
    for rid in pl:
        if RBY[rid]['RecipeRequired']: learn[rid].append(['book', place(sc), sc, len(pl), mx, k])
P = os.path.join(HERE, 'data2.json')
D = json.load(open(P, encoding='utf-8'))
ids = {r['id'] for r in D['recipes']}
D['learn'] = {str(k): v for k, v in learn.items() if k in ids}
json.dump(D, open(P, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
need = [r for r in D['recipes'] if r.get('req')]
print('recipes with learn info', len(D['learn']), '| must-learn recipes', len(need), 'without a source', sum(1 for r in need if not any(e[0] != 'known' for e in D['learn'].get(str(r['id']), []))))
print('kinds', collections.Counter(e[0] for v in D['learn'].values() for e in v))
