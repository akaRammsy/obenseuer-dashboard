"""Export one locale of the Unity Localization string tables: python export_lang.py <aa dir> <out.json> <bundle name>"""
import sys, os, json, UnityPy
D = sys.argv[1]; out = sys.argv[2]
shared = {}
env = UnityPy.load(os.path.join(D, 'localization-assets-shared_assets_all.bundle'))
for obj in env.objects:
    if obj.type.name != 'MonoBehaviour': continue
    try: t = obj.read_typetree()
    except Exception: continue
    if 'm_Entries' in t and 'm_TableCollectionName' in t:
        shared[t['m_TableCollectionName']] = {e['m_Id']: e['m_Key'] for e in t['m_Entries']}
        print('shared', t['m_TableCollectionName'], len(t['m_Entries']))
env = UnityPy.load(os.path.join(D, sys.argv[3]))
rows = []
for obj in env.objects:
    if obj.type.name != 'MonoBehaviour': continue
    try: t = obj.read_typetree()
    except Exception: continue
    if 'm_TableData' not in t: continue
    name = t['m_Name']; coll = name[:-3]
    keys = shared.get(coll, {})
    for e in t['m_TableData']:
        rows.append({'table': coll, 'id': e['m_Id'], 'key': keys.get(e['m_Id'], ''), 'text': e['m_Localized'],
                     'smart': bool(e.get('m_Metadata', {}).get('m_Items')) })
    pass
json.dump(rows, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('rows', len(rows), 'nonempty', sum(1 for r in rows if r['text']))
