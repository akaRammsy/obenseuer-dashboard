"""Extract every Trade component (and the item pools on the same GameObject) from all scenes. Read-only."""
import sys, os, json, struct, re
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
D = sys.argv[1]; out = sys.argv[2]; probe = len(sys.argv) > 3 and sys.argv[3] == 'probe'
gen = TypeTreeGenerator("6000.0.77f1"); gen.load_local_dll_folder(os.path.join(D, "Managed"))

def tail_fields(raw, pos):
    def i32():
        nonlocal pos; v = struct.unpack_from('<i', raw, pos)[0]; pos += 4; return v
    def align():
        nonlocal pos; pos = (pos + 3) & ~3
    def strlist():
        nonlocal pos
        n = i32(); res = []
        for _ in range(n):
            L = i32(); res.append(raw[pos:pos + L].decode('utf-8', 'replace')); pos += L; align()
        return res
    allowed = strlist(); forbidden = strlist()
    destroy = raw[pos]; pos += 1; align()
    stolen = raw[pos]; pos += 1; align()
    spf = struct.unpack_from('<f', raw, pos)[0]
    return dict(allowedCategories=allowed, forbiddenCategories=forbidden, buysStolen=bool(stolen), stolenPriceFactor=round(spf, 3))

def level_names(path):
    b = open(path, 'rb').read(); n = struct.unpack_from('<i', b, 0)[0]; p = 4; out = []
    for _ in range(n):
        L = b[p]; p += 1; out.append(b[p:p + L].decode('utf-8', 'replace')); p += L
    return out
NAMES = level_names(sys.argv[4] if len(sys.argv) > 4 and not probe else os.path.join(D, 'StreamingAssets', 'LevelNames', 'LevelNames.bytes'))
def storage_info(sc, obj):
    nodes = gen.get_nodes_up(sc.m_AssemblyName, sc.m_ClassName)
    try:
        t = obj.read_typetree(nodes, check_read=False)
    except Exception as e:
        return {'_storage_error': str(e)}
    keep = {}
    for k in ('customItemsToSpawn', 'spawnItemsFromCategory', 'itemSpawnCategory', 'startItems', 'spawnChanceForCommonItems', 'spawnChanceForRareItems', 'itemToSpawn'):
        keep[k] = t.get(k)
    return keep
levels = sorted([f for f in os.listdir(D) if re.fullmatch(r'level\d+', f)], key=lambda x: int(x[5:]))
res = []
for f in levels:
    env = UnityPy.load(os.path.join(D, f))
    trades = []; by_go = {}
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour': continue
        try:
            mb = obj.read(check_read=False); sc = mb.m_Script.read()
        except Exception: continue
        go = mb.m_GameObject.m_PathID if mb.m_GameObject else 0
        by_go.setdefault(go, []).append((sc.m_ClassName, obj, sc))
        if sc.m_ClassName in ('Trade', 'TradeSpecial'): trades.append((obj, sc, go))
    for obj, sc, go in trades:
        nodes = gen.get_nodes_up(sc.m_AssemblyName, sc.m_ClassName)
        kids = nodes.m_Children
        cut = [n.m_Name for n in kids].index('allowedCategories')
        nodes.m_Children = kids[:cut]
        try:
            t = obj.read_typetree(nodes, check_read=False)
            raw = obj.get_raw_data()
            key = struct.pack('<ff', t['baseSellPrice'], t['basePurchasePrice'])
            p0 = raw.rfind(key)
            pos = p0 + 8 + 4 + 4 + 4 + 4   # fixedPrices(u8+align), sellPriceMode, purchaseIgnoreContainerPrice(u8+align), purchasePriceMode
            t.update(tail_fields(raw, pos))
        except Exception as e:
            t = {'_error': str(e)}
        finally:
            nodes.m_Children = kids
        sib = [c for c, _, _ in by_go.get(go, []) if c not in ('Trade',)]
        gname = ''
        try: gname = obj.read(check_read=False).m_GameObject.read().m_Name
        except Exception: pass
        rec = {'level': f, 'scene': NAMES[int(f[5:])] if int(f[5:]) < len(NAMES) else '', 'cls': sc.m_ClassName, 'go': gname, 'siblings': sib}
        for c, o2, s2 in by_go.get(go, []):
            if c == 'Storage': rec['stock'] = storage_info(s2, o2)
        rec.update({k: v for k, v in t.items() if k not in ('m_GameObject', 'm_Script', 'onStartTrade', 'onEndTrade', 'onOpen', 'onClosed', 'onTradeBalance', 'savedTimeAndDay')})
        res.append(rec)
        if probe: print(json.dumps(rec, default=str, ensure_ascii=False)[:1500]); sys.exit()
    print(f, len(res), flush=True)
json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, default=str, indent=0)
print('traders', len(res))
