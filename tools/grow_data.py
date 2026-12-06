"""Read-only: harvest data of every plant in the game ('grow' components), for farm-plot yields without the wiki.
For each plant title: grow time (FullGrownAge, game seconds), whether it grows only by day, grownItems (min..max per harvest),
and for bushes/vines the number of fruit nodes (GrowItem children) with their amounts and regrow times.
Usage: venv_unity\\Scripts\\python -I grow_data.py <Obenseuer_Data> extracted\\grow.json"""
import sys, os, glob, json, UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
D, OUT = sys.argv[1], sys.argv[2]
gen = TypeTreeGenerator("6000.0.77f1"); gen.load_local_dll_folder(os.path.join(D, "Managed"))
files = [os.path.join(D, 'resources.assets')] + sorted(glob.glob(os.path.join(D, 'sharedassets*.assets')))
out = {}
def tt(obj):
    env.typetree_generator = gen
    try: return obj.read_typetree()
    except Exception: return None
    finally: env.typetree_generator = None
for f in files:
    env = UnityPy.load(f)
    byGo = {}
    for o in env.objects:
        if o.type.name != 'MonoBehaviour': continue
        try:
            mb = o.read(check_read=False); cls = mb.m_Script.read().m_ClassName
        except Exception: continue
        if cls not in ('grow', 'GrowItem'): continue
        t = tt(o)
        if not t: continue
        root = None
        try:   # the prefab root: walk up the Transform parents
            tr = [c.read() for c in mb.m_GameObject.read().m_Components if c.type.name == 'Transform'][0]
            while tr.m_Father and tr.m_Father.m_PathID: tr = tr.m_Father.read()
            root = tr.m_GameObject.m_PathID
        except Exception: pass
        byGo.setdefault(root, []).append((cls, t))
    for root, comps in byGo.items():
        g = [t for c, t in comps if c == 'grow']
        if not g: continue
        g = g[0]; title = g.get('title') or '?'
        fruit = [t for c, t in comps if c == 'GrowItem']
        rec = {'file': os.path.basename(f), 'grow': g.get('FullGrownAge'), 'dayOnly': g.get('GrowOnlyDuringDay'),
               'grown': [[x['item']['name'], x['item']['ID'], x['amount']['x'], x['amount']['y']] for x in g.get('grownItems', []) if x['item']['ID']],
               'fruit': [[x['item']['item']['name'], x['item']['item']['ID'], x['item']['amount']['x'], x['item']['amount']['y'], x.get('fullGrownAge'), x.get('startGrowAgain')] for x in fruit]}
        out.setdefault(title, rec)
    print(os.path.basename(f), len(out), flush=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
for k, v in sorted(out.items()): print(k, v['grow'], v['dayOnly'], v['grown'], len(v['fruit']), v['fruit'][:1])
