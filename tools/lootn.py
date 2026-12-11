"""Loot category names for the item pages: readable names (loot_names.json) + shop stock categories (extracted/traders.json).
Used by assemble.py, build_uk.py and build_fi.py to fill /*LOOTN*/ in the template."""
import os, json
HERE = os.path.dirname(os.path.abspath(__file__))
# loot category names (loot_names.json) and shop stock categories (trader -> itemSpawnCategory in extracted/traders.json)
def lootn():
    names = {k: v for k, v in json.load(open(os.path.join(HERE, 'loot_names.json'), encoding='utf-8')).items() if not k.startswith('_')}
    shop = {}
    def walk(o):
        if isinstance(o, dict):
            st = o.get('stock'); c = isinstance(st, dict) and st.get('itemSpawnCategory')
            if c and c != 'PrisonHole': shop.setdefault(c, o.get('title') or o.get('name') or (o.get('owner') or {}).get('name') or c)
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(json.load(open(os.path.join(HERE, 'extracted', 'traders.json'), encoding='utf-8')))
    shop = {c: (n if n and n != '?' else c) for c, n in shop.items() if c and c != 'None'}
    return json.dumps({'names': names, 'shop': shop}, ensure_ascii=False).replace('</', '<' + chr(92) + '/')
