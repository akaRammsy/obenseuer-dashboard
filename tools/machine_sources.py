"""Read-only scan of the game's scenes: where workstation furniture is sold (FurnitureShop -> FurnitureShopItemsList -> Furniture)
and which crafting machines stand in the world (manufacturing / manufacturingProcess placed in a scene).
Usage: venv_unity\\Scripts\\python -I machine_sources.py <...\\Obenseuer_Data> extracted\\machine_sources.json"""
import sys, os, re, json, glob, UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
D, OUT = sys.argv[1], sys.argv[2]
gen = TypeTreeGenerator("6000.0.77f1"); gen.load_local_dll_folder(os.path.join(D, "Managed"))
cut = {}
for cls in ('manufacturing', 'manufacturingProcess'):
    n = gen.get_nodes_up('Assembly-CSharp', cls); names = [c.m_Name for c in n.m_Children]
    n.m_Children = n.m_Children[:names.index('EquipmentQuality') + 1]; cut[cls] = n
SHARED = {}
def shared(name):
    """Objects of another asset file by path id (lists and furniture live in sharedassets/resources)."""
    if name not in SHARED:
        p = os.path.join(D, os.path.basename(name))
        SHARED[name] = UnityPy.load(p) if os.path.exists(p) else None
        if SHARED[name]: SHARED[name].typetree_generator = gen
    return SHARED[name]
def resolve(env_file, pptr):
    fid, pid = pptr.get('m_FileID', 0), pptr.get('m_PathID', 0)
    if not pid: return None, None
    if fid == 0: e = env_file
    else:
        ext = env_file.externals[fid - 1].path
        e2 = shared(ext)
        if not e2: return None, None
        e = list(e2.files.values())[0]
    o = e.objects.get(pid)
    return o, e
def tree(o):
    return o.read_typetree()
def furn_title(env_file, pptr):
    o, e = resolve(env_file, pptr)
    if not o: return None
    try: t = tree(o)
    except Exception: return None
    return t.get('title')
def world(tr):
    """World position: apply each parent's scale, rotation and translation in turn."""
    p=(0.0,0.0,0.0); t=tr
    while t:
        s=t.m_LocalScale; v=(p[0]*s.x,p[1]*s.y,p[2]*s.z)
        q=t.m_LocalRotation; x,y,z,w=q.x,q.y,q.z,q.w
        R=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
        v=tuple(sum(R[i][j]*v[j] for j in range(3)) for i in range(3))
        lp=t.m_LocalPosition; p=(v[0]+lp.x,v[1]+lp.y,v[2]+lp.z)
        t=t.m_Father.read() if t.m_Father and t.m_Father.m_PathID else None
    return p
def pos_of(obj):
    """World position [x, y, z] of a component's GameObject."""
    try:
        go = obj.read(check_read=False).m_GameObject.read()
        for c in go.m_Component:
            r = c.component.read()
            if r.__class__.__name__ in ('Transform', 'RectTransform'):
                x, y, z = world(r); return [round(x, 1), round(y, 1), round(z, 1)]
    except Exception: return None
levels = sorted(glob.glob(os.path.join(D, 'level*')), key=lambda p: int(re.sub(r'\D', '', os.path.basename(p)) or 0))
levels = [p for p in levels if re.fullmatch(r'level\d+', os.path.basename(p))]
if len(sys.argv) > 3: levels = [p for p in levels if os.path.basename(p) in sys.argv[3].split(',')]
shops, placed = [], []
for f in levels:
    try: env = UnityPy.load(f)
    except Exception as e: print('skip', f, e, flush=True); continue
    scene = os.path.basename(f); af = list(env.files.values())[0]
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour': continue
        try: cls = obj.read(check_read=False).m_Script.read().m_ClassName
        except Exception: continue
        if cls in cut:
            try: t = obj.read_typetree(nodes=cut[cls], check_read=False)
            except Exception: continue
            placed.append({'scene': scene, 'name': t.get('ManuName', '').strip(), 'q': round(t.get('EquipmentQuality', 0), 2),
                           'take': t.get('PermissionToTake'), 'owner': str(t.get('owner'))[:120], 'pos': pos_of(obj)})
        elif cls == 'FurnitureShop':
            env.typetree_generator = gen
            try: t = obj.read_typetree()
            except Exception as e: t = {'_error': str(e)}
            items = []
            for lp in t.get('itemsLists') or []:
                lo, le = resolve(af, lp)
                if not lo: continue
                try: lt = tree(lo)
                except Exception: continue
                for fp in lt.get('furnitures') or []:
                    fp = fp.get('furniture', fp) if isinstance(fp, dict) else fp
                    ti = furn_title(le, fp) if isinstance(fp, dict) else None
                    if ti: items.append(ti)
            env.typetree_generator = None
            go = ''
            try: go = obj.read(check_read=False).m_GameObject.read().m_Name
            except Exception: pass
            shops.append({'scene': scene, 'go': go, 'title': t.get('title'), 'buyPercent': t.get('buyPercent'), 'sellPercent': t.get('sellPercent'),
                          'items': sorted(set(items)), '_error': t.get('_error'), 'pos': pos_of(obj)})
    print(scene, 'shops', len(shops), 'placed', len(placed), flush=True)
json.dump({'shops': shops, 'placed': placed}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, default=str)
print('done', len(shops), len(placed))
