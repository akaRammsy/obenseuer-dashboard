"""Survival feature extraction for the Obenseuer dashboard (needs, consumables, fungal disease, shelf life,
difficulty presets and start choices).

Reads only (game folder is READ-ONLY):
  GAME/Obenseuer_Data/StreamingAssets/{Items,StoragePrefabs}.json
  GAME/Obenseuer_Data/{resources,sharedassets0}.assets  (UnityPy typetrees)
  GAME/Obenseuer_Data/Managed/Assembly-CSharp.dll       (IL via ildump.exe)
Writes: tools/extracted/feat_survival.json

Run:  <project>\\venv_unity\\Scripts\\python.exe -I feat_survival.py
"""
import json, os, re, struct, subprocess, sys

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer"          # read-only
DATA = os.path.join(GAME, "Obenseuer_Data")
SA = os.path.join(DATA, "StreamingAssets")
DLL = os.path.join(DATA, "Managed", "Assembly-CSharp.dll")
ILDUMP = r"<project>\obenseuer\uk-mod\tools\ildump.exe"
OUT = r"<project>\obenseuer\tools\extracted\feat_survival.json"
UNITY_VER = "6000.0.77f1"

# ----------------------------------------------------------------------------------- helpers
def rd_json(path):
    b = open(path, "rb").read()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        t = b.decode("utf-16")
    else:
        t = b.decode("utf-8-sig")
    return json.loads(t)


def r4(x, n=4):
    return round(float(x), n)


# ----------------------------------------------------------------------------------- IL parser
class IL:
    """Parses `ildump.exe dll "" ""` (whole assembly) into types -> fields / methods -> [(label, op)]"""

    def __init__(self):
        out = subprocess.run([ILDUMP, DLL, "", ""], capture_output=True, text=True,
                             encoding="utf8", errors="replace").stdout
        self.types = {}
        t = m = None
        for l in out.splitlines():
            if l.startswith("TYPE "):
                t = l.split()[1]
                self.types[t] = {"fields": [], "methods": {}}
                m = None
            elif t is None:
                continue
            elif l.startswith("  F "):
                self.types[t]["fields"].append(l[4:])
            elif l.startswith("  M "):
                m = l[4:]
                self.types[t]["methods"][m] = []
            elif m is not None:
                mm = re.match(r"\s*(IL_[0-9a-f]+): (.*)", l)
                if mm:
                    self.types[t]["methods"][m].append((mm.group(1), mm.group(2)))

    def method(self, typ, name):
        for sig, ops in self.types.get(typ, {}).get("methods", {}).items():
            if "::" + name + "(" in sig:
                return ops
        return []

    def enum(self, typ):
        return [f.split()[1] for f in self.types.get(typ, {}).get("fields", []) if not f.startswith("Int32 value__")]


def op_text(ops):
    return " | ".join(o for _, o in ops)


# ----------------------------------------------------------------------------------- UnityPy
def load_unity():
    import UnityPy
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
    gen = TypeTreeGenerator(UNITY_VER)
    gen.load_local_dll_folder(os.path.join(DATA, "Managed"))
    return UnityPy, gen


def mono_objects(UnityPy, gen, fname, classes):
    env = UnityPy.load(os.path.join(DATA, fname))
    res = []
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            cls = obj.read(check_read=False).m_Script.read().m_ClassName
        except Exception:
            continue
        if cls not in classes:
            continue
        env.typetree_generator = gen
        try:
            tree = obj.read_typetree()
        except Exception as e:
            tree = {"_error": str(e)}
        env.typetree_generator = None
        res.append((obj.path_id, cls, tree))
    return env, res


def raw_name_relationship(obj):
    """Relationship typetree is unreadable (strings): parse the first strings and floats from raw bytes."""
    b = bytes(obj.get_raw_data())
    off = 28
    out = []
    for _ in range(4):
        n = struct.unpack_from("<I", b, off)[0]
        out.append(b[off + 4:off + 4 + n].decode("utf8", "replace"))
        off = (off + 4 + n + 3) & ~3
    fl = struct.unpack_from("<4f", b, off)
    return {"asset": out[0], "id": out[2], "name": out[3],
            "startDisposition": r4(fl[0]), "startDispositionTarget": r4(fl[1]),
            "dispositionChangeSpeed": r4(fl[2]), "eventProbabilityPerDay": r4(fl[3])}


# ----------------------------------------------------------------------------------- 1. NEEDS
def build_needs(il, ps):
    # --- time-unit derivation from IL -------------------------------------------------------
    ds = il.method("PlayerStats", "DeltaSeconds")
    labels = {lab: i for i, (lab, _) in enumerate(ds)}
    thr = target = None
    for i, (_, op) in enumerate(ds):
        if op.startswith("ldc.i4.s 59"):
            thr = i
            m = re.search(r"ble IL_[0-9a-f]+", ds[i + 1][1])
            target = labels[m.group(0).split()[1]] if m else None
            break
    minute_tick, second_tick = [], []
    for i, (_, op) in enumerate(ds):
        m = re.search(r"callvirt .*?(PlayerStats\w*)::UpdateStats", op)
        if m:
            (minute_tick if (target is not None and i < target) else second_tick).append(m.group(1))
    # PlayerStats subscribes DeltaSeconds to TimeOfDayAzure.SecondsPassed (1 event per game second)
    subs = [op for t in ("PlayerStats",) for ms in il.types[t]["methods"].values() for _, op in ms
            if "ldftn" in op and "PlayerStats::DeltaSeconds" in op]
    sec_evt = any("add_SecondsPassed" in op for ms in il.types["PlayerStats"]["methods"].values() for _, op in ms)

    def scaled_by_seconds(cls):
        t = op_text(il.method(cls, "UpdateStats"))
        return "ldarg.1 | conv.r4 | mul" in t

    stats_cls = {"hunger_thirst": "PlayerStatsHungerAndThirst", "tiredness": "PlayerStatsTiredness",
                 "hygiene": "PlayerStatsHygiene", "addictions": "PlayerStatsAddictions",
                 "mental_health": "PlayerStatsMentalHealth", "health": "PlayerStatsHealth",
                 "mushrooms_high": "PlayerStatsMushrooms", "alcohol": "PlayerStatsAlcohol",
                 "radiation": "PlayerStatsRadiation"}
    unit_evidence = {}
    for k, cls in list(stats_cls.items()) + [("smv_progression", "PlayerStatsMushrooms")]:
        tick = "minute" if cls in minute_tick else ("second" if cls in second_tick else "?")
        meth_ops = il.method(cls, "UpdateStats")
        if k == "mushrooms_high":      # absorb/decrease live in UpdateMushroomsHighValue(seconds, ...)
            meth_ops = il.method(cls, "UpdateMushroomsHighValue")
        div60 = "ldc.r4 60 | div" in op_text(meth_ops)
        sc = "ldarg.1 | conv.r4 | mul" in op_text(meth_ops)
        if k == "health":              # no /60: HealthRegenerationRate is added once per minute tick
            div60 = False
            unit = "per game minute (value added once per minute tick, no division by 60)"
        elif tick == "minute" and div60 and not sc:
            unit = "per game hour (rate/60 added once per game-minute tick)"
        elif tick == "minute" and div60 and sc:
            unit = "per game minute (rate/60 x elapsed seconds, tick passes ~60 s)"
        elif tick == "second" and div60 and sc:
            unit = "per game minute (rate/60 x elapsed seconds, event fires every game second)"
        else:
            unit = "unclear"
        if k == "mushrooms_high" and sc:
            unit = "per game minute (rate/60 x seconds passed to the minute tick, ~60)"
        unit_evidence[k] = {"class": cls, "tick": tick + " tick", "rate_div_60": div60,
                            "multiplied_by_elapsed_seconds": sc, "unit": unit}
    uni = {
        "time_unit_summary": "Rates are per GAME HOUR for hunger, thirst, bowel, bladder, tiredness, sleep recovery, "
                             "hygiene, addictions, mental health, health pool, bleeding, SMV and radiation. "
                             "Alcohol absorb/burn and mushroom absorb/decrease are per GAME MINUTE.",
        "derivation": "PlayerStats.DeltaSeconds(int) is subscribed to TimeOfDayAzure.SecondsPassed (fires once per game "
                      "second). It accumulates LocalSeconds; when LocalSeconds > 59 it calls UpdateStats(LocalSeconds) "
                      "on Health, Mushrooms, MentalHealth, HungerAndThirst, Tiredness, Addictions, Hygiene, Radiation, "
                      "Conditions once per game minute, then resets. Those methods do 'stat += rate / 60' per call, so "
                      "a rate R means R per 60 minute-ticks = R per game hour. Alcohol, Sauna and Duck are called every "
                      "second with 'rate / 60 * seconds' = R per game minute.",
        "minute_tick_classes": minute_tick, "second_tick_classes": second_tick,
        "subscribed_to_SecondsPassed": bool(sec_evt and subs),
        "per_stat_evidence": unit_evidence,
        "game_time_vs_real_time": "Game time; the real-time length of a game hour is not derived here.",
        "confidence": "high for the per-call division by 60 and tick frequency; the 'game hour' label rests on "
                      "TimeOfDay's 'seconds' being game seconds (not checked in game)."
    }

    # --- prefab values --------------------------------------------------------------------------
    hn = ps["hungerAndThirst"]; ti = ps["tiredness"]; hy = ps["hygiene"]; ad = ps["addictions"]
    mh = ps["mentalHealth"]; al = ps["alcohol"]; he = ps["health"]; mu = ps["mushrooms"]
    ra = ps["radiation"]; ga = ps["gambling"]; sa = ps["sauna"]; du = ps["duck"]
    sleep_f = r4(hn["SleepHungerThristRateFactor"], 2)

    def hrs(rate):
        return r4(100.0 / rate, 2) if rate else None

    values = {
        "hunger": {"rate_per_hour": r4(hn["HungerRate"]), "hours_to_100_awake": hrs(hn["HungerRate"]),
                   "sleep_rate_factor": sleep_f, "hours_to_100_asleep": hrs(hn["HungerRate"] * sleep_f),
                   "at_100": "starvation damage %.0f HP per hour (ThristStarvationDamage/60 per minute)" % hn["ThristStarvationDamage"],
                   "modifiers": "gain x (1 - MushroomsHigh/100) x (1 - AlcoholAddiction/200); eating subtracts food points directly (0..100 scale)"},
        "thirst": {"rate_per_hour": r4(hn["ThirstRate"]), "hours_to_100_awake": hrs(hn["ThirstRate"]),
                   "sleep_rate_factor": sleep_f, "hours_to_100_asleep": hrs(hn["ThirstRate"] * sleep_f),
                   "at_100": "dehydration damage %.0f HP per hour" % hn["ThristStarvationDamage"]},
        "bowel": {"rate_per_hour": r4(hn["HungerRate"] * hn["HungeRateBowelFactor"]),
                  "factor_of_hunger_rate": r4(hn["HungeRateBowelFactor"], 2),
                  "hours_to_100_awake": hrs(hn["HungerRate"] * hn["HungeRateBowelFactor"]),
                  "at_100": "involuntary defecation (soils pants, public-defecation event); food eaten while hunger<25 and fully satiated adds the surplus to bowel"},
        "bladder": {"rate_per_hour": r4(hn["ThirstRate"] * hn["ThirstRateBladderFactor"]),
                    "factor_of_thirst_rate": r4(hn["ThirstRateBladderFactor"], 2),
                    "hours_to_100_awake": hrs(hn["ThirstRate"] * hn["ThirstRateBladderFactor"]),
                    "at_100": "wets pants: hygiene -50 (or -20 if urine item can be placed), mental-health target +10/33"},
        "tiredness": {"awake_rate_per_hour": r4(ti["Exhaustionrate"]), "hours_to_100_awake": hrs(ti["Exhaustionrate"]),
                      "sleep_recovery_per_hour": r4(ti["RestRate"]), "hours_to_rest_from_100": hrs(ti["RestRate"]),
                      "at_100": "player passes out (WaitingController.PassOut)",
                      "SleepTimeSpeed": r4(ti["SleepTimeSpeed"]),
                      "SleepTimeSpeed_note": "name suggests time-acceleration while sleeping; not decoded from IL",
                      "tirednessToAddRate": r4(ti["tirednessToAddRate"]),
                      "modifiers": "awake gain x (1 - MushroomsHigh/100); sleep debt accumulates when status < 0"},
        "hygiene": {"start": r4(hy["Hygiene"]), "rate_per_hour": r4(hy["HygieneRate"]),
                    "hours_75_to_0": hrs(abs(hy["HygieneRate"])) and r4(75.0 / abs(hy["HygieneRate"]), 1),
                    "mental_health_effect_param": r4(hy["HygieneMentalhealthEffect"]),
                    "SMVChanceLowHygiene": r4(hy["SMVChanceLowHygiene"], 3),
                    "thresholds": "below 50: chance of SMV progression each minute; below 10: flies and low-hygiene conditions; no decay while sleeping"},
        "mental_health": {"change_rate_per_hour": r4(mh["mentalHealthChangeRate"]),
                          "start_target": r4(mh["mentalHealthTarget"]), "expectationLevel": r4(mh["expectationLevel"]),
                          "scale": "0..100, higher = worse; item 'Depression' >0 raises the target (worse), <0 lowers it",
                          "at_100": "effective>=100 triggers a breakdown roll (suicide >99, self-harm >60, else drinks/shrooms/self-harm)",
                          "withdrawal_loss_param": r4(ad["WithdrawalsymptomMentalhealthLoss"])},
        "addictions": {
            "unit": "per game hour",
            "need_baserate_per_hour": {"alcohol": r4(ad["AlcoholNeedBaserate"]), "mushroom": r4(ad["MushroomNeedBaserate"]),
                                       "smoking": r4(ad["SmokingNeedBaserate"]), "gambling": r4(ad["GamblingNeedBaserate"])},
            "addiction_change_per_hour": {"alcohol": r4(ad["AlcoholAddictionChange"]), "mushroom": r4(ad["MushroomAddictionChange"]),
                                          "smoking": r4(ad["SmokingAddictionChange"]), "gambling": r4(ad["GamblingAddictionChange"])},
            "withdrawal_mental_health_loss": r4(ad["WithdrawalsymptomMentalhealthLoss"]),
            "formula": "while addiction > 0: addiction += change/60 per minute (it decays 0.7/h, gambling 1.0/h, scaled by difficulty 'addictionRecoverySpeed'); "
                       "need += addiction*0.01*baserate/60 per minute (baserate scaled by difficulty 'addictionNeedsSpeed'); at need = 100 the mental-health status rises by "
                       "WithdrawalLoss*addiction*0.01/60 per minute. Using the substance lowers need by gain*5/(0.01*addiction+0.01) and raises addiction "
                       "(smoking: nicotine*0.125, alcohol: intoxication*0.125, mushrooms: high*0.15, plus the item's own *Addiction fields).",
            "no_progress_while_sleeping": True,
            "confidence": "formula read from IL; the sign/branch layout of the 'else' branches is interpreted"},
        "alcohol": {"unit": "per game minute", "absorb_per_minute": r4(al["AlcoholAbsorbionRate"]),
                    "burn_per_minute": r4(al["AlcoholBurnRate"]),
                    "formula": "a drink adds Intoxication*0.01-ish units to the 'drunk' stomach pool (reduced by clamp(1 - skill*0.08*addiction/100, 0.2, 1)); "
                               "the pool moves into blood at absorb rate; blood burns at burn rate only when the pool is empty. "
                               "Blood alcohol raises effective mental health by x(1+0.1*blood) divisor and blocks waking up while >= 1.",
                    "minutes_to_burn_100": hrs(al["AlcoholBurnRate"]) and r4(100.0 / al["AlcoholBurnRate"], 1)},
        "mushrooms_high": {"unit": "per game minute", "absorb_per_minute": r4(mu["MushroomAbsorbionRate"]),
                           "decrease_per_minute": r4(mu["MushroomDecreaseRate"]),
                           "effects": "High reduces hunger and tiredness gain by x(1 - High/100)"},
        "health": {"regen_per_minute_from_pool": r4(he["HealthRegenerationRate"]),
                   "regen_per_hour": r4(he["HealthRegenerationRate"] * 60),
                   "formula": "items add to a 'HealthToRegenerate' pool; each minute the pool pays out HealthRegenerationRate HP into health (a +20 pill heals over 20 game minutes); "
                              "a negative pool drains health 1/min",
                   "bleeding": "bleeding < 50 decays by 2*(1 - bleeding/100) per minute; >= 50 does not decay (needs a bandage); health loss = bleeding*0.1 HP per minute",
                   "unit": "per game minute (health pool)"},
        "radiation": {"DoseDamageThreshold": r4(ra["DoseDamageThreshold"]), "DoseDamageFull": r4(ra["DoseDamageFull"]),
                      "DoseFadeout_per_hour": r4(ra["DoseFadeout"]), "RadiationDamage_per_hour_at_full": r4(ra["RadiationDamage"]),
                      "SMVProgressRateReduction_per_hour_at_full": r4(ra["SMVProgressRateReduction"], 3)},
        "gambling": {k: r4(v, 4) for k, v in ga.items() if isinstance(v, (int, float))},
        "sauna": {k: r4(v, 3) for k, v in sa.items() if isinstance(v, (int, float))},
        "duck": {"negativeEffects": r4(du["negativeEffects"])},
    }
    return {"unit": uni, "values": values,
            "raw_prefab": {"hungerAndThirst": {k: v for k, v in hn.items() if isinstance(v, (int, float))},
                           "tiredness": {k: v for k, v in ti.items() if isinstance(v, (int, float))},
                           "hygiene": {k: v for k, v in hy.items() if isinstance(v, (int, float))},
                           "addictions": ad, "alcohol": al, "mushrooms": {k: v for k, v in mu.items() if isinstance(v, (int, float))},
                           "mentalHealth": {k: v for k, v in mh.items() if isinstance(v, (int, float))},
                           "health": {k: v for k, v in he.items() if isinstance(v, (int, float))},
                           "radiation": {k: v for k, v in ra.items() if isinstance(v, (int, float))},
                           "gambling": ga, "sauna": sa}}


# ----------------------------------------------------------------------------------- 2. ITEMS
CONSUMABLE_TYPES = {"Food", "Drink", "Medicine", "Smoke", "Bandage", "Hygiene", "Caffeine"}
EFFECT_FIELDS = ["Amount", "Food", "Drink", "Nicotine", "Intoxication", "SMV", "SMVProgressionRate", "Depression",
                 "Health", "Bleeding", "High", "HighOrange", "HighOrangeBad", "Tiredness", "Hygiene",
                 "AlcoholAddiction", "MushroomAddiction", "SmokingAddiction", "SpecialEffectName", "SpecialEffectAmount"]


def index_ids(obj, m):
    if isinstance(obj, dict):
        if "$id" in obj:
            m[obj["$id"]] = obj
        for v in obj.values():
            index_ids(v, m)
    elif isinstance(obj, list):
        for v in obj:
            index_ids(v, m)


def build_items(items, idmap):
    def ref_name(r):
        if isinstance(r, dict) and "$ref" in r:
            r = idmap.get(r["$ref"], r)
        if isinstance(r, list):
            return None
        return r.get("name") if isinstance(r, dict) else None

    res = []
    for it in items:
        for a in it.get("Actions", []):
            t = a.get("Type")
            if t not in CONSUMABLE_TYPES:
                continue
            eff = {k: a[k] for k in EFFECT_FIELDS if k in a and a[k] not in (0, 0.0, "None", None)}
            food_t = t
            effective = {}
            if t == "Food":
                effective["hunger_reduction"] = r4(a.get("Food", 0) + a.get("Amount", 0), 3)
            if t == "Drink":
                effective["thirst_reduction"] = r4(a.get("Drink", 0) + a.get("Amount", 0), 3)
            if t == "Smoke":
                effective["nicotine"] = r4(a.get("Nicotine", 0) + a.get("Amount", 0), 3)
            if t == "Hygiene":
                effective["hygiene_gain"] = r4(a.get("Hygiene", 0) + a.get("Amount", 0), 3)
            # Food/Drink fields are added to Amount only for the matching type; other types use the explicit fields
            if t != "Food" and a.get("Food"):
                effective["hunger_reduction"] = r4(a["Food"], 3)
            if t != "Drink" and a.get("Drink"):
                effective["thirst_reduction"] = r4(a["Drink"], 3)
            per = None
            qual = None
            uses = None
            for m in it.get("Meta", []):
                if m.get("$type", "").endswith("ItemAmmodata") and m.get("maxAmmo"):
                    uses = {"ammo": m.get("ammo"), "maxAmmo": m.get("maxAmmo"), "destroyWhenEmpty": m.get("destroyWhenEmpty")}
                if m.get("$type", "").endswith("ItemPerishabledata"):
                    per = {"integrityLossPerHour": m.get("integrityLossPerHour"),
                           "refigerationFactor": m.get("refigerationFactor"),
                           "spoiledItem": ref_name(m.get("spoiledItem"))}
                if m.get("$type", "").endswith("ItemQualityData"):
                    qual = {"modifies": m.get("modifies"), "default_quality": m.get("quality"),
                            "fixed": m.get("fixedQuality")}
            spawn = [ref_name(x) or str(x) for x in a.get("ItemsToSpawn", []) or []]
            req = [ref_name(x) or str(x) for x in a.get("RequiredItems", []) or []]
            rec = {"id": it["ID"], "name": it["Title"], "category": it.get("Categories", []), "base_value": it.get("BaseValue"),
                   "stackable": it.get("Stackable"), "action_type": t, "action_name": a.get("Name"),
                   "destroy_after_use": a.get("DestroyAfterUse"), "effects": eff, "effective": effective}
            if spawn:
                rec["leaves_items"] = spawn
            if req:
                rec["requires_items"] = req
            if uses:
                rec["uses"] = uses
            if per:
                rec["perishable"] = per
            if qual:
                rec["quality"] = qual
            if a.get("Mode"):
                rec["mode"] = a["Mode"]
            res.append(rec)
    return res


# ----------------------------------------------------------------------------------- 3. SMV
def build_smv(il, ps, items_out, treatments, items):
    mu = ps["mushrooms"]; hy = ps["hygiene"]; ra = ps["radiation"]
    prog = op_text(il.method("PlayerStatsMushrooms", "UpdateStats"))
    death = "ldc.i4.5 | callvirt System.Void PlayerStats::death" in prog.replace("PS::", "PlayerStats::") or "death(DamageTypeNames)" in prog
    dmg_enum = il.enum("DamageTypeNames")
    cure = [r for r in items_out if (r["effects"].get("SMV", 0) < 0 or r["effects"].get("SMVProgressionRate", 0) < 0)]
    cause = [r for r in items_out if (r["effects"].get("SMV", 0) > 0 or r["effects"].get("SMVProgressionRate", 0) > 0)]
    by_id = {i["ID"]: i for i in items}

    def slim(r):
        return {"id": r["id"], "name": r["name"], "type": r["action_type"], "smv": r["effects"].get("SMV", 0),
                "rate": r["effects"].get("SMVProgressionRate", 0), "value": r["base_value"]}

    def titem(i):
        x = by_id.get(i)
        return {"id": i, "name": x["Title"] if x else None, "base_value": x["BaseValue"] if x else None}

    prot = {}
    for iid in (15420, 17110, 17120, 17130, 15430):
        x = by_id.get(iid)
        if not x:
            continue
        d = {"id": iid, "name": x["Title"], "base_value": x["BaseValue"], "description": x.get("Description")}
        for m in x.get("Meta", []):
            if m.get("$type", "").endswith("ItemAmmodata"):
                d["ammo"] = m.get("ammo"); d["maxAmmo"] = m.get("maxAmmo")
                d["characterSlotDrain"] = m.get("characterSlotDrain"); d["drainPerMinute"] = m.get("characterSlotDrainPerMin")
                if m.get("characterSlotDrainPerMin"):
                    d["hours_of_wear_per_full_charge"] = r4(m["maxAmmo"] / m["characterSlotDrainPerMin"] / 60.0, 1)
            if m.get("$type", "").endswith("ItemPerishabledata"):
                d["integrityLossPerHour"] = m.get("integrityLossPerHour"); d["perishingDisabled"] = m.get("perishingDisabled")
        prot[str(iid)] = d

    return {
        "progression": {
            "scale": "SMVProgression 0..100 (percent of infection); SMVProgressionRate = growth per game hour",
            "per_hour_formula": "every game minute: progression += rate/60 x difficulty.smvProgressionRateSpeed multiplier",
            "death_at": 100 if death else None,
            "death_note": "progression > 100 -> PlayerStats.death(SMV) and achievement SMV_DEATH" if death else "not confirmed",
            "cured_at": "progression < 0 -> progression and rate reset to 0, achievement SMV_CURED; rate cannot go below 0",
            "hours_to_death_at_rate": {str(r): r4(100.0 / r, 1) for r in (0.1, 0.5, 1, 2, 5)},
            "thresholds": {"10": "above 10: achievement trigger SMV_CURED is armed (enabled)",
                           "40": "above 40 (when eating/drinking non-glowing food): food and drink health is reduced by (progression-40)/60 of its nutrition value; glowing food heals extra by the same factor",
                           "50": "above 50 mental health is multiplied by (1 - (progression-50)/50) and SMV status is unlocked in mental-health logic",
                           "60": "above 60: particle effect on the player, emission = progression-60"},
            "item_application": "SMV item value v>0 (<100): progression += v*(1-progression/100)^2; if the item has no rate, rate += |v*(10-rate)/100|. "
                                "Otherwise rate += itemRate (x(1-progression/100)^2 if itemRate<100). Negative values (fungicide) go straight to progression and are NOT damped.",
            "difficulty_scaled_by": "difficulty.smvProgressionRateSpeed (DefaultMultiplier)",
        },
        "radiation_reduction": {"SMVProgressRateReduction_per_hour": r4(ra["SMVProgressRateReduction"], 3),
                                "formula": "per minute: rate -= fraction*4.25/60 where fraction=(dose-1000)/(100000-1000) clamped, dose above DoseDamageThreshold=%g; rate never below 0" % ra["DoseDamageThreshold"],
                                "side_effect": "same radiation also deals RadiationDamage %.0f HP/h x fraction" % ra["RadiationDamage"]},
        "low_hygiene": {"chance_param": r4(hy["SMVChanceLowHygiene"], 3), "hygiene_below": 50,
                        "formula": "each minute with hygiene h<50: x=(0.5-h*0.01)*2 (0 at 50, 1 at 0); if random(0..1) < SMVChanceLowHygiene*x then progression += 0.01*x",
                        "max_chance_per_minute_at_h0": r4(hy["SMVChanceLowHygiene"], 3),
                        "expected_progression_per_hour_at_h0": r4(60 * hy["SMVChanceLowHygiene"] * 0.01, 3)},
        "infection_source": {
            "mushroom_damage": "PlayerStatsHealth.Damage with DamageType 'Mushrooms' (index 14 of %s): skipped when SMVEffects wasteland is active or a mask protects; "
                               "otherwise 30%% chance per hit: progression += 0.01*damage, rate += 0.001*damage" % "DamageTypeNames",
            "protection": "FaceSlotController.HasMushroomProtection = worn Facemask (id 15420) with integrity > 0, or worn Gas Mask (id 17110) with ammo (filter) > 0; "
                          "gas damage (type 'Gass') is blocked by HasGasProtection",
            "items": prot,
            "gas_mask_note": "Gas Mask (460) drains its 100-unit filter charge at 0.012 per game minute only while worn (about 139 game hours); when empty it becomes a Filterless Gas Mask (id 17130, no protection). Refill with Gas Mask Filter (id 17120). The Facemask loses 0.1 integrity per hour in its data (perishingDisabled flag is true in the item file, so wear is uncertain).",
        },
        "cure_items": [slim(r) for r in cure],
        "glowing_items": [slim(r) for r in cause],
        "prescription_item": titem(15040),
        "doctor": treatments,
        "currency_enum": il.enum("Money/Currency"),
    }


# ----------------------------------------------------------------------------------- 4. SHELF
def build_shelf(il, items, storage, idmap):
    def ref_name(r):
        if isinstance(r, dict) and "$ref" in r:
            r = idmap.get(r["$ref"], r)
        return r.get("name") if isinstance(r, dict) else None

    stor = [{"id": s["id"], "name": s["Name"], "refrigeration": s["Refigerated"]} for s in storage]
    levels = {"room": 0.0}
    fr = [s["refrigeration"] for s in stor if s["name"] in ("Fridge", "Refrigerator")]
    fz = [s["refrigeration"] for s in stor if s["name"] in ("Freezer", "Chest freezer")]
    levels["fridge"] = fr[0] if fr else 0.5
    levels["freezer"] = fz[0] if fz else 1.0

    def hours(loss, rf, rv, mult=1.0):
        if not loss:
            return None
        if rf == 0:
            f = 1.0
        else:
            f = min(1.0, max(0.0, 1.0 - rv / rf))
        if f == 0:
            return "never"
        return r4(1.0 / (loss * mult * f), 2)

    per = []
    for it in items:
        for m in it.get("Meta", []):
            if m.get("$type", "").endswith("ItemPerishabledata"):
                loss = m.get("integrityLossPerHour") or 0
                rf = m.get("refigerationFactor") or 0
                rec = {"id": it["ID"], "name": it["Title"], "categories": it.get("Categories", []), "base_value": it.get("BaseValue"),
                       "integrityLossPerHour": loss, "refrigerationFactor": rf,
                       "spoiledItem": ref_name(m.get("spoiledItem")), "perishingDisabled": m.get("perishingDisabled"),
                       "dontDestroyAtZero": m.get("dontDestroyAtZero")}
                if loss and not m.get("perishingDisabled"):
                    rec["hours_to_spoil"] = {k: hours(loss, rf, v) for k, v in levels.items()}
                    rec["days_to_spoil_room"] = r4(rec["hours_to_spoil"]["room"] / 24.0, 2)
                per.append(rec)
    cont = []
    for it in items:
        for m in it.get("Meta", []):
            if m.get("$type", "").endswith("ItemPackageData") and "perishableRateFactor" in m:
                cont.append({"id": it["ID"], "name": it["Title"], "perishableRateFactor": m["perishableRateFactor"],
                             "valueFactor": m.get("valueFactor")})
    rm = il.method("OS.Items.ItemPerishabledata", "RemoveMinutesFromIntegrity")
    q = il.method("OS.Items.ItemQualityData", "ApplyQuality")
    return {
        "levels_used": levels,
        "spoil_formula": {
            "text": "every update: integrity -= (minutes/60) x integrityLossPerHour x containerRateFactor x clamp(1 - storageRefrigeration/refrigerationFactor, 0, 1). "
                    "Integrity runs 1 -> 0; at 0 the item turns into spoiledItem. If refrigerationFactor is 0 the item ignores cold (full rate). "
                    "If the clamp gives 0 (storage refrigeration >= refrigerationFactor) the item does not spoil at all.",
            "hours_to_spoil": "1 / (integrityLossPerHour x containerRateFactor x clamp(1 - storageRefrigeration/refrigerationFactor, 0, 1))",
            "il_confirmed": "ldc.r4 60 | div" in op_text(rm) and "Mathf::Clamp" in op_text(rm),
            "storage_value_source": "Storage.RefigerationFactor returns the storage's Refigerated value only while the storage is powered and switched on; otherwise 0 (a dead fridge does not cool). Tooltip text in code: 'Frozen >= 1, Refrigerated > 0'.",
            "worn_or_carried": "items in character slots count with refrigeration 0 and rate factor 1",
        },
        "storage": stor,
        "storage_refrigerated_only": [s for s in stor if s["refrigeration"] > 0],
        "containers": cont,
        "container_note": "ItemPackageData.perishableRateFactor multiplies the loss rate of packed contents (0.5 = half speed); valueFactor multiplies the package value",
        "perishables": per,
        "price_vs_integrity": {
            "found": True,
            "formula": "sale price = BaseValue x integrity (linear, Item.GetItemSalePriceUnrounded multiplies by ItemPerishabledata.integrity) "
                       "+ contents/liquid/package extras, then the item quality curve is applied: quality q<=1: x(0.5q^2+0.25q+0.25), q>1: x(q^2). "
                       "Ammo items with ammoAffectsPrice scale by ammo/maxAmmo.",
            "rounding": "GetItemSalePrice rounds the unrounded value",
            "il_confirmed": "ItemPerishabledata::integrity" in op_text(il.method("Item", "GetItemSalePriceUnrounded")),
        },
        "food_mood_vs_integrity": "mood (Depression) benefit of food: when integrity < 0.7 a negative (good) Depression value is multiplied by (integrity-0.3)/0.7 - full effect at 0.7+, zero at 0.3, negative (harmful) below 0.3. Interpreted from PlayerStatsMentalHealth.GetItemMentalHealt.",
        "mood_repeat_penalty": "eating the same item again soon dilutes its mood benefit: each use adds |nutrition/5|*3600 (medicine: 36000) to a per-item counter that decays by 0.1 per second; benefit is reduced by factor counter/36000.",
    }


# ----------------------------------------------------------------------------------- 5. DIFFICULTY + START
MULT_NAMES = None


def build_difficulty(il, UnityPy, gen):
    mult_names = il.enum("DefaultMultiplier")
    gm = il.method("DifficultyInfo", "GetMultiplierValue")
    # decode switch table from IL: ldc.r4 values appear in order of the enum after 'Disabled' in the same order as labels
    vals = [re.search(r"ldc\.r4 (\S+)", op).group(1) for _, op in gm if op.startswith("ldc.r4")]
    sw = next(op for _, op in gm if op.startswith("switch"))
    sw_labels = sw.replace("switch ", "").split(",")
    lab2val = {}
    it = iter(vals)
    ops_by_label = {lab: i for i, (lab, _) in enumerate(gm)}
    for lab in sw_labels:
        i = ops_by_label[lab]
        lab2val[lab] = gm[i][1]
    mult_value = {}
    for idx, lab in enumerate(sw_labels):
        s = lab2val[lab].split()[-1]
        mult_value[idx] = float("inf") if s == "?" else float(s)
    default_out = 1.0  # out-of-range default (IL br -> ldc.r4 1)

    _, res = mono_objects(UnityPy, gen, "resources.assets", {"DifficultyController"})
    dc = res[0][2]
    enum_diff = il.enum("Difficulty")
    rent_enum = il.enum("RentPayments")
    auto_enum = il.enum("AutosaveMode")
    rent_info = {"Default": {"unit": "W", "payments_per_month": 4, "collateral_factor": 0.25 * 0 + 1.0},
                 "Daily": {"unit": "D", "payments_per_month": 30, "collateral_factor": 0.25},
                 "Weekly": {"unit": "W", "payments_per_month": 4, "collateral_factor": 1.0},
                 "Biweekly": {"unit": "bw", "payments_per_month": 2, "collateral_factor": 2.0},
                 "Monthly": {"unit": "M", "payments_per_month": 1, "collateral_factor": 3.0}}
    mult_fields = ["generalNeedsSpeed", "addictionNeedsSpeed", "addictionRecoverySpeed", "renovationCost", "renovationResourceCosts",
                   "renovationSpeed", "rentIncome", "furnitureCraftingSpeed", "itemCraftingSpeed", "prices", "respawningTime",
                   "smvProgressionRateSpeed", "traderWealth", "stackSize", "electricityPrice", "electricityAmount"]
    presets = []
    for d in dc["difficulties"]:
        p = {"name": d["difficultyName"], "difficulty_enum": enum_diff[d["difficulty"]] if d["difficulty"] < len(enum_diff) else d["difficulty"],
             "description": d["description"], "userSavesDisabled": bool(d["userSavesDisabled"]),
             "autosaveMode": auto_enum[d["autosaveMode"]], "mandatoryStartingAddictionsDisabled": bool(d["mandatoryStartingAddictionsDisabled"]),
             "mentalHealthDisabled": bool(d["mentalHealthDisabled"]),
             "rentPayments": rent_enum[d["rentPayments"]]}
        p["rentPayments_detail"] = rent_info.get(p["rentPayments"])
        m = {}
        for f in mult_fields:
            code = d[f]
            m[f] = {"enum": mult_names[code], "code": code,
                    "value": ("Infinite" if mult_value.get(code) == float("inf") else mult_value.get(code, default_out))}
        p["multipliers"] = m
        presets.append(p)
    notes = {
        "multiplier_enum": {mult_names[i]: ("Infinite" if v == float("inf") else v) for i, v in mult_value.items()},
        "multiplier_rules": "Value = DefaultMultiplier -> float table in DifficultyInfo.GetMultiplierValue (Default=1, Disabled=0, Quarter..Fourfold in 0.25 steps, Infinite). "
                            "GetItemPrices maps Disabled to Default (prices cannot be zero). GetStackSize only works in Custom difficulty and for stacks >1. "
                            "GetElectricityAmount: Infinite = no limit; trader wealth Infinite = unlimited trader money. Renovation resource costs never drop below 1.",
        "difficulty_enum_all": enum_diff,
        "only_presets_in_prefab": [p["name"] for p in presets],
        "note": "Easy/Hard/Brutal/Creative exist in the enum but have no preset in the DifficultyController prefab (only Default, Casual, Custom).",
    }

    # ---- start choices
    env, ss = mono_objects(UnityPy, gen, "sharedassets0.assets", {"StartSelection"})
    objs = {o.path_id: o for o in env.objects}
    names = {pid: t["m_Name"] for pid, _, t in ss}
    cache = {}

    def asset_info(pid):
        if pid in cache:
            return cache[pid]
        o = objs.get(pid)
        info = None
        if o is not None:
            cls = None
            try:
                cls = o.read(check_read=False).m_Script.read().m_ClassName
            except Exception:
                pass
            if cls == "Relationship":
                try:
                    info = raw_name_relationship(o)
                except Exception as e:
                    info = {"error": str(e)}
            else:
                env.typetree_generator = gen
                try:
                    t = o.read_typetree()
                except Exception:
                    t = {}
                env.typetree_generator = None
                info = {"class": cls, "asset": t.get("m_Name"), "title": t.get("title") or t.get("itemName"),
                        "details": t.get("details") or t.get("itemDetails"), "priceOC": t.get("priceOC"), "priceRM": t.get("priceRM")}
                info = {k: v for k, v in info.items() if v not in (None, "")}
        cache[pid] = info
        return info

    groups = []
    for pid, _, t in ss:
        opts = []
        for s in t["selections"]:
            eff = {}
            for k, label in (("alcoholAddiction", "alcohol_addiction"), ("mushroomAddiction", "mushroom_addiction"),
                             ("smokingAddiction", "smoking_addiction"), ("gamblingAddiction", "gambling_addiction"),
                             ("smvProgression", "smv_progression"), ("randomAddiction", "random_addiction_one_of_4"),
                             ("oc", "oc"), ("rm", "rm")):
                if s.get(k):
                    eff[label] = s[k]
            o = {"id": s["id"], "title": s["title"], "description": s["description"],
                 "next": names.get(s["nextSelection"]["m_PathID"]), "effects": eff,
                 "effects_can_be_disabled_by_difficulty": bool(s["effectsCanBeDisabled"])}
            if s["items"]:
                o["items"] = [{"id": i["itemReference"]["ID"], "name": i["itemReference"]["name"], "amount": i["itemAmount"]} for i in s["items"]]
            if s["relationships"]:
                o["relationships"] = [asset_info(r["m_PathID"]) for r in s["relationships"]]
            if s["taskItems"]:
                o["task_items"] = [dict(asset_info(x["taskItem"]["m_PathID"]) or {}, amount=x["amount"]) for x in s["taskItems"]]
            if s["furnitures"]:
                o["furniture"] = [dict(asset_info(x["furniture"]["m_PathID"]) or {}, amount=x["amount"]) for x in s["furnitures"]]
            opts.append(o)
        groups.append({"asset": t["m_Name"], "key": t["m_Name"].replace("Selections_", ""), "question": t["question"], "options": opts})
    order_next = {g["key"]: sorted({o["next"] for o in g["options"] if o["next"]}) for g in groups}
    start = [g["key"] for g in groups if not any(g["asset"] in v for v in (n for k, n in order_next.items()))]
    return {"presets": presets, "notes": notes,
            "start_choices": {"groups": groups, "chain": order_next, "first_group_guess": start,
                              "random_addiction_note": "randomAddiction: +N to ONE of alcohol/mushroom/smoking/gambling chosen at random",
                              "disable_note": "options with effects_can_be_disabled are ignored (shown 'No effects') when difficulty.mandatoryStartingAddictionsDisabled is on"}}


# ----------------------------------------------------------------------------------- 6. DOCTOR
def build_doctor(il, UnityPy, gen):
    cls = {"TreatmentFungalDisease", "TreatmentMentalHealth", "TreatmentPhysicalHealth", "TreatmentRadiation", "TreatmentAddictions"}
    _, res = mono_objects(UnityPy, gen, "resources.assets", cls)
    cur = il.enum("Money/Currency")
    out = {}
    for _, c, t in res:
        d = {"title": t["title"], "consultation_price": t["price"], "consultation_currency": cur[t["currency"]], "treatments": []}
        for k, v in t.items():
            if isinstance(v, dict) and "price" in v and "available" in v:
                d["treatments"].append({"key": k, "title": v["title"], "available": bool(v["available"]), "price": v["price"],
                                        "currency": cur[v["currency"]]})
        if "HealWoundsPrice" in t:
            d["HealWoundsPrice"] = t["HealWoundsPrice"]
        out[c] = d
    out["notes"] = {
        "fungal_effects": {
            "Fungicide": "sells item 15020 (over-the-counter fungicide); shown when status Active or Stopped",
            "PrescriptionFungicide": "sells item 15040 (prescription paper)",
            "GrowthsRemovalBasic": "available when Stopped or Active: damages health by random(10%..75% of min(health,30)) and removes 5..15 SMV progression, rate -0.01",
            "DangerousExperimentalTreatment": "only when Active: damages health by random(10%..150% of min(health,50)) and removes 20..50 progression, rate -1.0"},
        "TreatmentAddictions_missing": "TreatmentAddictions asset not found in resources.assets",
        "doctor_requires": "no test while drunk or high (status Drunk/High)"}
    return out


# ----------------------------------------------------------------------------------- main
def main():
    il = IL()
    UnityPy, gen = load_unity()
    items = rd_json(os.path.join(SA, "Items.json"))
    storage = rd_json(os.path.join(SA, "StoragePrefabs.json"))
    idmap = {}
    index_ids(items, idmap)

    _, ps_objs = mono_objects(UnityPy, gen, "resources.assets", {"PlayerStats"})
    ps = ps_objs[0][2]
    same = all(json.dumps({k: v for k, v in o[2].items() if k not in ("m_GameObject", "particles", "showFlies", "hideFlies")}, sort_keys=True, default=str) ==
               json.dumps({k: v for k, v in ps.items() if k not in ("m_GameObject", "particles", "showFlies", "hideFlies")}, sort_keys=True, default=str)
               for o in ps_objs[:2]) if len(ps_objs) > 1 else True

    needs = build_needs(il, ps)
    needs["prefab_count"] = len(ps_objs)
    needs["prefab_copies_identical_besides_pptr"] = same
    items_out = build_items(items, idmap)
    doctor = build_doctor(il, UnityPy, gen)
    smv = build_smv(il, ps, items_out, doctor, items)
    shelf = build_shelf(il, items, storage, idmap)
    diff = build_difficulty(il, UnityPy, gen)

    out = {"meta": {"game_folder": GAME, "script": "tools/feat_survival.py", "units": "see needs.unit",
                    "consumable_types_included": sorted(CONSUMABLE_TYPES),
                    "item_effect_interpretation": {
                        "Food": "hunger reduction = Food + Amount (Food-type actions); stat scale 0..100",
                        "Drink": "thirst reduction = Drink + Amount; surplus beyond 0 goes to bladder",
                        "Smoke": "nicotine = Nicotine + Amount",
                        "Hygiene": "hygiene gain = Hygiene + Amount (clamped 0..100)",
                        "Health": "added to a regen pool, paid out 1 HP per game minute (negative = damage over time)",
                        "Bleeding": "added to bleeding (negative = stops it; between -10 and 0 does nothing while bleeding > 40)",
                        "Depression": "mental-health target shift; negative = better",
                        "Tiredness": "30% applied at once, 70% queued (tirednessToAdd), negative also reduces sleep debt by 20%",
                        "Intoxication": "alcohol units (skill and addiction reduce the effective amount)",
                        "SMV/SMVProgressionRate": "see smv.progression.item_application",
                        "High/HighOrange*": "mushroom high",
                        "quality": "ItemQualityData scales the fields named in 'modifies' (Value, BaseStats, Strength, Depression, SMV, Health)"}},
           "needs": needs, "items": items_out, "smv": smv, "shelf": shelf, "difficulty": diff}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    # short summary
    v = needs["values"]
    print("units:", needs["unit"]["time_unit_summary"])
    print("minute-tick:", needs["unit"]["minute_tick_classes"], "second-tick:", needs["unit"]["second_tick_classes"])
    print("hunger/h", v["hunger"]["rate_per_hour"], "thirst/h", v["thirst"]["rate_per_hour"], "tired/h", v["tiredness"]["awake_rate_per_hour"])
    from collections import Counter
    print("items:", len(items_out), dict(Counter(r["action_type"] for r in items_out)))
    print("smv cures:", len(smv["cure_items"]), "glowing:", len(smv["glowing_items"]))
    print("shelf: perishables", len(shelf["perishables"]), "storages", len(shelf["storage"]), "containers", len(shelf["containers"]))
    print("difficulty presets:", [p["name"] for p in diff["presets"]], "start groups:", [g["key"] for g in diff["start_choices"]["groups"]])
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
