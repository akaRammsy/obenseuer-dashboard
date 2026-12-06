"""Game version + snapshot/diff tool for the Obenseuer dashboard (C18).
  feat_version.py                  -> writes extracted/feat_version.json (version, build guid)
  feat_version.py --snapshot       -> copies gamedata JSON + key extracted files into snapshots/<version>/
  feat_version.py --diff OLD NEW   -> writes extracted/feat_diff.json (items/recipes by ID)
Run with the venv_unity python (-I). Game folder is read-only.
"""
import os, sys, re, json, shutil, datetime
import UnityPy

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer"
DATA = os.path.join(GAME, "Obenseuer_Data")
HERE = os.path.dirname(os.path.abspath(__file__))
GD = os.path.join(HERE, "..", "gamedata")
X = os.path.join(HERE, "extracted")
SNAP = os.path.join(HERE, "snapshots")
SNAP_GAMEDATA = ["Items.json", "Recipes.json", "Characters.json", "CharactersRent.json", "Wearables.json", "StorageSpawnCategory.json"]
SNAP_EXTRACTED = ["strings_en.json", "res.json", "grow.json", "machines.json", "markets.json", "traders.json",
                  "feat_quests.json", "feat_skills.json"]
SNAP_STREAMING = ["NPCBehavior.json", "StoragePrefabs.json"]


def jload(p):
    b = open(p, "rb").read()
    for e in ("utf-16", "utf-8-sig", "utf-8"):
        try:
            return json.loads(b.decode(e))
        except Exception:
            pass
    raise SystemExit("cannot read " + p)


def read_version():
    env = UnityPy.load(os.path.join(DATA, "globalgamemanagers"))
    ver = None
    for o in env.objects:
        if o.type.name == "PlayerSettings":
            # typetree read fails on this Unity build (4 bytes short), so scan the raw object instead:
            # strings sit in the first ~1 KB (companyName, productName, ..., bundleVersion).
            raw = bytes(o.get_raw_data())[:1000]
            strs = [m.group().decode() for m in re.finditer(rb"[ -~]{3,}", raw)]
            ver = next((x for x in strs if re.fullmatch(r"\d+\.\d+\.\d+(\.\d+)?", x)), None)
            break
    guid = None
    for line in open(os.path.join(DATA, "boot.config"), encoding="utf-8"):
        if line.startswith("build-guid="):
            guid = line.strip().split("=", 1)[1]
    return {"version": ver,  "buildGuid": guid}


def write_version():
    v = read_version()
    v["source"] = "globalgamemanagers PlayerSettings.bundleVersion; boot.config build-guid"
    v["read"] = datetime.date.today().isoformat()
    json.dump(v, open(os.path.join(X, "feat_version.json"), "w", encoding="utf-8"), indent=1)
    print(v)
    return v


def snapshot():
    v = write_version()
    d = os.path.join(SNAP, v["version"]); os.makedirs(d, exist_ok=True)
    n = 0
    for base, names in ((GD, SNAP_GAMEDATA), (X, SNAP_EXTRACTED), (os.path.join(DATA, "StreamingAssets"), SNAP_STREAMING)):
        for f in names:
            s = os.path.join(base, f)
            if os.path.exists(s):
                shutil.copy2(s, os.path.join(d, f)); n += 1
    json.dump(v, open(os.path.join(d, "version.json"), "w", encoding="utf-8"), indent=1)
    print("snapshot", d, n, "files")


def items_map(ver):
    return {str(i["ID"]): i for i in jload(os.path.join(SNAP, ver, "Items.json"))}


def recipes_map(ver):
    return {str(r["ID"]): r for r in jload(os.path.join(SNAP, ver, "Recipes.json"))["Recipes"]}


def io(lst):
    return sorted((str((x.get("Key") or {}).get("ID")), (x.get("Key") or {}).get("name"), x.get("Value")) for x in (lst or []))


def diff(old, new):
    out = {"old": old, "new": new}
    a, b = items_map(old), items_map(new)
    out["items"] = {
        "added": [{"id": k, "title": b[k].get("Title"), "baseValue": b[k].get("BaseValue")} for k in b if k not in a],
        "removed": [{"id": k, "title": a[k].get("Title"), "baseValue": a[k].get("BaseValue")} for k in a if k not in b],
        "priceChanged": [{"id": k, "title": b[k].get("Title"), "old": a[k].get("BaseValue"), "new": b[k].get("BaseValue")}
                         for k in b if k in a and a[k].get("BaseValue") != b[k].get("BaseValue")],
    }
    ra, rb = recipes_map(old), recipes_map(new)
    ch = []
    for k in rb:
        if k in ra:
            x, y = ra[k], rb[k]
            c = {}
            if io(x.get("input")) != io(y.get("input")): c["input"] = {"old": io(x.get("input")), "new": io(y.get("input"))}
            if io(x.get("output")) != io(y.get("output")): c["output"] = {"old": io(x.get("output")), "new": io(y.get("output"))}
            if c: ch.append({"id": k, "name": y.get("Name"), **c})
    out["recipes"] = {
        "added": [{"id": k, "name": rb[k].get("Name"), "type": rb[k].get("Type")} for k in rb if k not in ra],
        "removed": [{"id": k, "name": ra[k].get("Name"), "type": ra[k].get("Type")} for k in ra if k not in rb],
        "changed": ch,
    }
    json.dump(out, open(os.path.join(X, "feat_diff.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print({k: {kk: len(vv) for kk, vv in v.items()} for k, v in out.items() if isinstance(v, dict)})


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--snapshot"]: snapshot()
    elif a[:1] == ["--diff"] and len(a) == 3: diff(a[1], a[2])
    else: write_version()
