"""Dump MonoBehaviour typetrees of given classes from given asset files to JSON (read-only on the game folder)."""
import sys, os, json
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
D = sys.argv[1]; files = sys.argv[2].split(','); classes = set(sys.argv[3].split(',')); out = sys.argv[4]
gen = TypeTreeGenerator("6000.0.77f1"); gen.load_local_dll_folder(os.path.join(D, "Managed"))
res = []
for f in files:
    env = UnityPy.load(os.path.join(D, f))
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour': continue
        try: cls = obj.read(check_read=False).m_Script.read().m_ClassName
        except Exception: continue
        if cls not in classes: continue
        env.typetree_generator = gen
        try: tree = obj.read_typetree()
        except Exception as e: tree = {'_error': str(e)}
        env.typetree_generator = None
        # name of the owning GameObject
        go = ''
        try:
            g = obj.read(check_read=False).m_GameObject
            if g and g.m_PathID: go = g.read().m_Name
        except Exception: pass
        res.append({'file': f, 'cls': cls, 'path_id': obj.path_id, 'go': go, 'data': tree})
    print(f, 'total so far', len(res), flush=True)
json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, default=str)
print('wrote', len(res))
