"""Export the game's own map textures (read-only from the game folder).
usage: venv_unity python -I game_maps.py <...\\Obenseuer_Data> <out dir>
Writes town.png (map_tenement_001), mines.png (map_mines_001) and mines_drawings.png (its overlay)."""
import UnityPy, os, sys
G, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
want = {('resources.assets', 'map_tenement_001'): 'town.png',
        ('sharedassets32.assets', 'map_mines_001'): 'mines.png',
        ('sharedassets32.assets', 'map_mines_001_drawings'): 'mines_drawings.png'}
for f in sorted({k[0] for k in want}):
    env = UnityPy.load(os.path.join(G, f))
    for o in env.objects:
        if o.type.name != 'Texture2D': continue
        d = o.read()
        key = (f, d.m_Name)
        if key in want:
            d.image.save(os.path.join(OUT, want.pop(key)))
            print('saved', d.m_Name, d.m_Width, d.m_Height)
print('missing', list(want.values()))
