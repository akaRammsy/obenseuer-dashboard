r"""Read-only: what each market scene stocks (O-Market, Mine Market, Bazaar markets) from the game's scene files:
items placed on shelves (CollectibleItem), freezer/shelf storages (customItemsToSpawn) and their spawn categories (StorageSpawnCategory).
Usage: venv_unity\Scripts\python -I market_stock.py <Obenseuer_Data> extracted\market_stock.json"""
import sys, os, re, json, collections, UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
D, OUT = sys.argv[1], sys.argv[2]
gen = TypeTreeGenerator("6000.0.77f1"); gen.load_local_dll_folder(os.path.join(D, "Managed"))
REF = re.compile(r'"name": "([^"]+)", "itemnamespace": [^,]+, "ID": (\d+)')
res = {}
for lv in ['level13', 'level14', 'level107', 'level118']:
    env = UnityPy.load(os.path.join(D, lv))
    shelf = collections.Counter(); custom = collections.Counter(); cats = collections.Counter(); market = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour': continue
        try: c = o.read(check_read=False).m_Script.read().m_ClassName
        except Exception: continue
        if c not in ('CollectibleItem', 'Storage', 'MarketShop'): continue
        env.typetree_generator = gen
        try: t = o.read_typetree()
        except Exception: t = None
        env.typetree_generator = None
        if not t: continue
        if c == 'MarketShop': market.append(t.get('marketName'))
        elif c == 'CollectibleItem':
            for m in REF.finditer(json.dumps(t, default=str)):
                if m.group(2) != '0': shelf[(m.group(1), int(m.group(2)))] += 1
        else:
            for x in t.get('customItemsToSpawn') or []:
                r = x.get('itemReference') or {}
                if r.get('ID'): custom[(r['name'], r['ID'])] += x.get('itemAmount', 1)
            if t.get('spawnItemsFromCategory') and t.get('itemSpawnCategory') not in (None, 'None'): cats[t['itemSpawnCategory']] += 1
    res[lv] = {'markets': market, 'shelf': [[n, i, k] for (n, i), k in shelf.most_common()], 'custom': [[n, i, k] for (n, i), k in custom.most_common()], 'cats': cats.most_common()}
    print(lv, market, len(shelf), len(custom), cats.most_common(), flush=True)
json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
