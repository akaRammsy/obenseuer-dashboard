"""Workstations from the game files (read-only): every manufacturing machine prefab in sharedassets0.assets, its in-game
name (ManuName), EquipmentQuality, the recipe types it runs, and the build-menu furniture that places it (title, OC / RM price).
Usage: venv_unity\\Scripts\\python -I machines.py <Obenseuer_Data> extracted\\machines.json
The full machine typetree does not read cleanly (layout drift after 'owner'), so only the fields up to 'Modifiers' are read.
Modifiers = the station's RecipeCondition list (a recipe needs all its RequiredConditions and none of its ExcludingConditions)."""
import sys, os, json, UnityPy
COND = ['None','Clean','Dirty','Infested','Makeshift','Crude','Normal','Upgraded','Advanced','Industrial','Special','Wasteland','Water','Electricity','Steam','Sun','Moist','Large','Small','Variant1','Variant2','Variant3','Variant4']   # RecipeCondition enum order
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
D, OUT = sys.argv[1], sys.argv[2]
g = TypeTreeGenerator("6000.0.77f1"); g.load_local_dll_folder(os.path.join(D, "Managed"))
cut = {}
for cls in ('manufacturing', 'manufacturingProcess'):
    n = g.get_nodes_up('Assembly-CSharp', cls); names = [c.m_Name for c in n.m_Children]
    n.m_Children = n.m_Children[:names.index('Modifiers') + 1]; cut[cls] = n
env = UnityPy.load(os.path.join(D, 'sharedassets0.assets'))
objs = {o.path_id: o for o in env.objects}

def root_go(go_id):
    """Top GameObject of a prefab, following Transform parents."""
    seen = 0
    while seen < 50:
        seen += 1
        go = objs[go_id].read(check_read=False)
        tr = None
        for c in go.m_Component:
            p = c.component if hasattr(c, 'component') else c[1] if isinstance(c, (list, tuple)) else c
            if p.m_PathID in objs and objs[p.m_PathID].type.name in ('Transform', 'RectTransform'): tr = objs[p.m_PathID].read(check_read=False); break
        if not tr or not tr.m_Father or not tr.m_Father.m_PathID: return go_id
        go_id = tr.m_Father.read().m_GameObject.m_PathID
    return go_id

mach = {}   # root GameObject -> machine
furn = []
for obj in env.objects:
    if obj.type.name != 'MonoBehaviour': continue
    try: cls = obj.read(check_read=False).m_Script.read().m_ClassName
    except Exception: continue
    if cls in cut:
        t = obj.read_typetree(nodes=cut[cls], check_read=False)
        go = obj.read(check_read=False).m_GameObject.m_PathID
        mach.setdefault(root_go(go), []).append({'name': t['ManuName'].strip(), 'q': round(t['EquipmentQuality'], 2), 'types': list(t['Recipes']), 'mods': [COND[x] if 0 <= x < len(COND) else str(x) for x in t['Modifiers']]})
    elif cls == 'Furniture':
        env.typetree_generator = g
        try: t = obj.read_typetree()
        except Exception: t = None
        env.typetree_generator = None
        if t and t.get('title'): furn.append((t['title'].strip(), t['priceOC'], t['priceRM'], t['prefab']['m_PathID'], [a['m_PathID'] for a in t.get('alternativePrefabs') or [] if isinstance(a, dict) and 'm_PathID' in a]))
out = {}
for ms in mach.values():
  for m in ms:
    out[(m['name'], m['q'], tuple(m['types']), tuple(m['mods']))] = dict(m, buy=[])
for title, oc, rm, pf, alts in furn:
    for p in [pf] + alts:
        for m in mach.get(p, []):
            e = out[(m['name'], m['q'], tuple(m['types']), tuple(m['mods']))]
            if [title, oc, rm] not in e['buy']: e['buy'].append([title, oc, rm])
# same machine in two prefab variants that differ only in Modifiers: keep the one players can build (it has a build-menu item)
bought = {(m['name'], m['q'], tuple(m['types'])) for m in out.values() if m['buy']}
res = sorted([m for m in out.values() if m['buy'] or (m['name'], m['q'], tuple(m['types'])) not in bought], key=lambda m: (m['name'], m['q']))
json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('machines', len(res), 'with a build-menu item', sum(1 for m in res if m['buy']))
for m in res: print(' ', m['name'], m['q'], m['buy'])
