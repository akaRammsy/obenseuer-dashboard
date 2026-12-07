"""Export the game's tenement blueprint drawings (read-only on the game folder) into ../blueprint/ for the Tenement tab.
Usage: venv_unity\\Scripts\\python -I blueprint_art.py <...\\Obenseuer_Data>"""
import sys, os
import UnityPy
D = os.path.join(sys.argv[1], 'resources.assets')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'blueprint')
os.makedirs(OUT, exist_ok=True)
want = {'blueprint_front', 'blueprint_top', 'blueprint_top_basement', 'blueprint_top_first_floor', 'blueprint_top_roof', 'blueprint_top_yard'}
for o in UnityPy.load(D).objects:
    if o.type.name != 'Texture2D': continue
    d = o.read()
    if d.m_Name not in want: continue
    im = d.image
    if im.width > 1200: im = im.resize((im.width // 2, im.height // 2))
    im.save(os.path.join(OUT, d.m_Name[len('blueprint_'):] + '.png')); print(d.m_Name, im.size); want.discard(d.m_Name)
# upgrade-level icons (level_sauna_3 ...) -> ../blueprint/levels/, shown on the drawings
LV = os.path.join(OUT, 'levels'); os.makedirs(LV, exist_ok=True)
for o in UnityPy.load(D).objects:
    if o.type.name != 'Sprite': continue
    n = o.peek_name()
    if n and n.startswith('level_') and not n.startswith('level_size'): o.read().image.save(os.path.join(LV, n[6:] + '.png'))
