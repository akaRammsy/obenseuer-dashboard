"""Quests, achievements and NPC directory for the Obenseuer dashboard (C05, C19, C21).
Run with: <project>\\venv_unity\\Scripts\\python.exe -I feat_quests.py
Reads (read-only): game Obenseuer_Data assets (TaskInfo/TaskObjective), StreamingAssets\\NPCBehavior.json,
gamedata\\Characters.json, extracted\\strings_en.json / strings_fi.json, extracted\\scan_levels.json, uk-mod\\uk.json.
Writes extracted\\feat_quests.json.
"""
import os, sys, json, collections
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer"
DATA = os.path.join(GAME, "Obenseuer_Data")
HERE = os.path.dirname(os.path.abspath(__file__))
X = os.path.join(HERE, "extracted")
OUT = os.path.join(X, "feat_quests.json")
UKJSON = os.path.join(HERE, "..", "uk-mod", "uk.json")
FILES = ["sharedassets0.assets", "resources.assets", "sharedassets6.assets"]
CLASSES = {"TaskInfo", "TaskObjective"}


def jload(p):
    b = open(p, "rb").read()
    for e in ("utf-16", "utf-8-sig", "utf-8"):
        try:
            return json.loads(b.decode(e))
        except Exception:
            pass
    raise SystemExit("cannot read " + p)


def concat_objects(p):
    txt = open(p, "rb").read().decode("utf-16")
    dec = json.JSONDecoder(); i = 0; out = []
    while True:
        while i < len(txt) and txt[i] in " \r\n\t,[":
            i += 1
        if i >= len(txt) or txt[i] == "]":
            break
        o, i = dec.raw_decode(txt, i); out.append(o)
    return out


def dump_tasks():
    gen = TypeTreeGenerator("6000.0.77f1"); gen.load_local_dll_folder(os.path.join(DATA, "Managed"))
    res = []
    for f in FILES:
        env = UnityPy.load(os.path.join(DATA, f))
        for obj in env.objects:
            if obj.type.name != "MonoBehaviour":
                continue
            try:
                cls = obj.read(check_read=False).m_Script.read().m_ClassName
            except Exception:
                continue
            if cls not in CLASSES:
                continue
            env.typetree_generator = gen
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            finally:
                env.typetree_generator = None
            res.append({"file": f, "cls": cls, "pid": obj.path_id, "d": tree})
    return res


def main():
    en = jload(os.path.join(X, "strings_en.json"))
    fi = jload(os.path.join(X, "strings_fi.json"))
    uk = jload(UKJSON)
    uk_exact = uk.get("exact", {})
    en_by = {(x["table"], x["key"]): x for x in en}
    fi_by = {(x["table"], x["key"]): x for x in fi}

    def txt(key_id, field, fallback):
        """text record: English text, string-table ref, FI/UK translations where the data has them."""
        k = key_id + "." + field
        e = en_by.get(("Tasks", k))
        text = e["text"] if e else fallback
        r = {"text": text}
        if e:
            r["table"] = "Tasks"; r["id"] = e["id"]; r["key"] = k
        f = fi_by.get(("Tasks", k))
        if f: r["fi"] = f["text"]
        if text and text in uk_exact: r["uk"] = uk_exact[text]
        return r

    raw = dump_tasks()
    # path ids: check uniqueness across files; objective links use m_FileID 0 (same file)
    by_pid = {}
    for r in raw:
        by_pid.setdefault(r["pid"], []).append(r)
    coll = [p for p, v in by_pid.items() if len(v) > 1]
    def ref(p, file):
        if not p or not p.get("m_PathID"):
            return None
        c = by_pid.get(p["m_PathID"], [])
        if len(c) > 1:
            c = [r for r in c if r["file"] == file] or c
        return c[0] if c else None

    tasks = [r for r in raw if r["cls"] == "TaskInfo"]
    objs = [r for r in raw if r["cls"] == "TaskObjective"]
    obj_info = {}
    for o in objs:
        d = o["d"]
        t = ref(d.get("task"), o["file"])
        obj_info[(o["file"], o["pid"])] = (o, t)

    def objective_rec(o, step, depth):
        d = o["d"]
        nxt = []
        for k in ("onFinishedObjectives",):
            for n in d.get(k, []):
                r = ref(n["objective"], o["file"])
                if r: nxt.append({"id": r["d"]["id"], "optional": bool(n.get("optional"))})
        rec = {"id": d["id"], "step": step, "depth": depth,
               "title": txt(d["id"], "title", d.get("title", "")),
               "counterAmount": d.get("counterAmount", 0), "next": nxt}
        desc = txt(d["id"], "description", d.get("description", ""))
        if desc["text"]: rec["description"] = desc
        for k, nm in (("onFailedObjectives", "onFailed"), ("onAbandonedObjectives", "onAbandoned")):
            l = [ref(n["objective"], o["file"]) for n in d.get(k, [])]
            l = [r["d"]["id"] for r in l if r]
            if l: rec[nm] = l
        if d.get("cannotBeCompleted"): rec["cannotBeCompleted"] = True
        return rec

    quests = []
    for t in sorted(tasks, key=lambda r: r["pid"]):
        d = t["d"]
        mine = [o for o in objs if (o["file"], ref(o["d"].get("task"), o["file"]) and ref(o["d"].get("task"), o["file"])["pid"]) == (t["file"], t["pid"])]
        mine_ids = {o["pid"]: o for o in mine}
        # BFS from first objectives along onFinished; unreachable ones appended after
        order = []; depth = {}
        q = collections.deque()
        for fo in d.get("firstObjectives", []):
            r = ref(fo["objective"], t["file"])
            if r and r["pid"] not in depth:
                depth[r["pid"]] = 0; q.append(r)
        while q:
            r = q.popleft(); order.append(r)
            for n in r["d"].get("onFinishedObjectives", []):
                c = ref(n["objective"], r["file"])
                if c and c["pid"] not in depth:
                    depth[c["pid"]] = depth[r["pid"]] + 1; q.append(c)
        first = [ref(fo["objective"], t["file"])["d"]["id"] for fo in d.get("firstObjectives", []) if ref(fo["objective"], t["file"])]
        orphans = [o for o in mine if o["pid"] not in depth]
        steps = [objective_rec(r, i + 1, depth[r["pid"]]) for i, r in enumerate(order)]
        for j, o in enumerate(sorted(orphans, key=lambda r: r["pid"])):
            s = objective_rec(o, len(steps) + 1, None); s["unreachedFromStart"] = True; steps.append(s)
        ap = d.get("addressableAssetPath", "")
        parts = ap.split("/")
        quests.append({
            "id": d["id"], "name": d.get("m_Name"),
            "title": txt(d["id"], "title", d.get("title", "")),
            "description": txt(d["id"], "description", d.get("description", "")),
            "assetFile": t["file"], "folder": parts[3] if len(parts) > 4 else None,
            "firstObjectives": first,
            "requiredActivateTasks": [ref(x, t["file"])["d"]["id"] if ref(x, t["file"]) else None for x in
                                      [(y.get("task") if isinstance(y, dict) and "task" in y else y) for y in d.get("requiredActivateTasks", [])]],
            "finishWhenNoActiveTasks": bool(d.get("finishTaskWhenTheresNoActiveTasks")),
            "steps": steps,
        })
    # objectives with no resolvable task
    stray = [objective_rec(o, 0, None) for k, (o, t) in obj_info.items() if t is None]

    # achievements
    scan = json.load(open(os.path.join(X, "scan_levels.json"), encoding="utf-8"))["out"]
    ach = [o for o in scan if o["cls"] == "Achievements"][0]["data"]["achievements"]
    ach_out = []
    for a in ach:
        rw = []
        for r in a.get("rewards", []):
            it = r.get("item") or {}
            rw.append({"rewardName": r.get("rewardName"), "type": r.get("type"), "sendAsParcel": bool(r.get("sendAsParcel")),
                       "item": it.get("name") or None, "itemId": it.get("ID") or None,
                       "furniturePathId": (r.get("furniture") or {}).get("m_PathID") or None})
        aid = a["API_ID"]
        ach_out.append({"API_ID": aid, "derivedName": aid.replace("_", " ").capitalize(), "nameSource": "derived",
                        "maxprogress": a.get("maxprogress", 0), "statApiId": a.get("STAT_API_ID") or None,
                        "enabled": bool(a.get("enabled")), "rewards": rw})

    # npcs
    chars = {c["ID"]: c for c in concat_objects(os.path.join(HERE, "..", "gamedata", "Characters.json"))}
    beh = jload(os.path.join(DATA, "StreamingAssets", "NPCBehavior.json"))
    bmap = {b["ID"]: b for b in beh}
    npcs = []
    for cid in sorted(set(chars) | set(bmap)):
        c = chars.get(cid, {}); b = bmap.get(cid)
        n = {"id": cid, "name": c.get("Name"), "gender": c.get("GenderString"), "age": c.get("Age"),
             "job": c.get("Job"), "relationship": c.get("Relationship")}
        if b:
            pp = b.get("prefabPath") or ""
            p = pp.split("/")
            n["prefabPath"] = pp
            n["area"] = p[2] if len(p) > 3 else None
            n["prefabName"] = p[-1] if p else None
            if not n["name"]: n["name"] = p[-1]
            if b.get("startScene"):
                n["startScene"] = b["startScene"]; n["startPosition"] = b.get("startPosition")
            sch = b.get("scheduler") or {}
            tt = [e for e in (sch.get("Timetable") or []) if e.get("activityName") and str(e.get("activityName")).strip().lower() != "test"]
            if tt: n["timetable"] = tt
            if b.get("schedulerDisabledAtStart"): n["schedulerDisabledAtStart"] = True
        npcs.append(n)

    out = {"_note": "area = prefabPath folder; titles carry Tasks string-table id/key; fi only where strings_fi has the key (it has no Tasks table), uk from uk-mod exact map by English text. Givers/rewards for quests are not in TaskInfo data and are omitted.",
           "pathIdCollisionsAcrossFiles": len(coll),
           "counts": {"quests": len(quests), "objectives": len(objs), "strayObjectives": len(stray), "achievements": len(ach_out), "npcs": len(npcs)},
           "quests": quests, "strayObjectives": stray, "achievements": ach_out, "npcs": npcs}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(out["counts"], "collisions", len(coll))


if __name__ == "__main__":
    main()
