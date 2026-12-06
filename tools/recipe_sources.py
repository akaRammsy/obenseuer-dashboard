"""Read-only scan of the game's scene files for MonoBehaviours that teach recipes (recipe books, pickups, notes).
Pass 1 lists class names containing Recipe/Learn/Blueprint per scene; pass 2 dumps their typetrees.
Usage: venv_unity\\Scripts\\python -I recipe_sources.py <...\\Obenseuer_Data> <out.json>"""
import sys, os, re, json, glob, collections, UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
D, OUT = sys.argv[1], sys.argv[2]
gen = TypeTreeGenerator("6000.0.77f1"); gen.load_local_dll_folder(os.path.join(D, "Managed"))
PAT = re.compile(r'recipe|learn|blueprint', re.I)
levels = sorted(glob.glob(os.path.join(D, 'level*')), key=lambda p: int(re.sub(r'\D', '', os.path.basename(p)) or 0))
levels = [p for p in levels if re.fullmatch(r'level\d+', os.path.basename(p))]
res, classes = [], collections.Counter()
for f in levels:
    try: env = UnityPy.load(f)
    except Exception as e: print('skip', f, e, flush=True); continue
    scene = os.path.basename(f)
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour': continue
        try: cls = obj.read(check_read=False).m_Script.read().m_ClassName
        except Exception: continue
        if not PAT.search(cls): continue
        classes[cls] += 1
        env.typetree_generator = gen
        try: tree = obj.read_typetree()
        except Exception as e: tree = {'_error': str(e)}
        env.typetree_generator = None
        go = ''
        try:
            g = obj.read(check_read=False).m_GameObject
            if g and g.m_PathID: go = g.read().m_Name
        except Exception: pass
        res.append({'scene': scene, 'cls': cls, 'go': go, 'data': tree})
    print(scene, len(res), flush=True)
json.dump({'classes': classes.most_common(), 'objs': res}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, default=str)
print('classes', classes.most_common(30))
