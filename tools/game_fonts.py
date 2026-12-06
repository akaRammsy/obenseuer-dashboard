"""Export the game's own UI fonts (read-only on the game) to ../fonts and print their licence/name records.
Usage: venv_unity\\Scripts\\python -I game_fonts.py <...\\Obenseuer_Data>"""
import sys, os, struct, UnityPy
D = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fonts')
WANT = {'NotoSans-Bold': 'NotoSans-Bold.ttf'}   # Noto Sans is SIL OFL; the game's Erika Ormig is not used (its licence record says evaluation only)
os.makedirs(OUT, exist_ok=True)

def names(b):
    n = struct.unpack('>H', b[4:6])[0]; out = {}
    for i in range(n):
        tag, _, off, ln = struct.unpack('>4sIII', b[12 + 16 * i:28 + 16 * i])
        if tag != b'name': continue
        fmt, cnt, so = struct.unpack('>HHH', b[off:off + 6])
        for j in range(cnt):
            pid, eid, lid, nid, l, o = struct.unpack('>6H', b[off + 6 + 12 * j:off + 18 + 12 * j])
            raw = b[off + so + o:off + so + o + l]
            s = raw.decode('utf-16-be', 'replace') if pid in (0, 3) else raw.decode('latin-1')
            if nid in (0, 1, 7, 9, 13, 14) and nid not in out: out[nid] = s
    return out

env = UnityPy.load(os.path.join(D, 'sharedassets0.assets'))
for obj in env.objects:
    if obj.type.name != 'Font': continue
    d = obj.read()
    if d.m_Name not in WANT: continue
    data = bytes(d.m_FontData)
    open(os.path.join(OUT, WANT[d.m_Name]), 'wb').write(data)
    print(WANT[d.m_Name], len(data))
    for k, v in sorted(names(data).items()): print('  name', k, ':', v[:300])
