"""Export item sprites from the game's resources.assets as 64px PNGs named by item ID. Read-only on the game."""
import sys, os, json
import UnityPy
D = sys.argv[1]; items_json = sys.argv[2]; out = sys.argv[3]
os.makedirs(out, exist_ok=True)
items = json.loads(open(items_json, 'rb').read().decode('utf-8-sig'))
want = {}
for it in items:
    sp = (it.get('Appearance') or {}).get('SpritePath') or ''
    if sp: want.setdefault(sp.split('/')[-1].lower(), []).append(it['ID'])
import glob
env = UnityPy.load(os.path.join(D, 'resources.assets'), *glob.glob(os.path.join(D, 'StreamingAssets', 'aa', 'StandaloneWindows64', 'defaultlocalgroup*.bundle')))
done = 0
for obj in env.objects:
    if obj.type.name != 'Sprite': continue
    key = (obj.peek_name() or '').lower()
    ids = want.get(key)
    if not ids: continue
    try:
        img = obj.read().image
        img.thumbnail((64, 64))
        for i in ids:
            img.save(os.path.join(out, f'{i}.png')); done += 1
        want.pop(key, None)
    except Exception as e:
        print('fail', key, e)
print('exported', done, 'icons;', sum(len(v) for v in want.values()), 'items without a sprite')
