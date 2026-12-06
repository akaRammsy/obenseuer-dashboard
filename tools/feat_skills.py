"""Extract skill gain / quality / lockpick data for the Obenseuer dashboard (C01, C02).
Writes extracted/feat_skills.json. Read-only on the game folder.
Formulas below were read from Assembly-CSharp IL (ildump): PlayerStats.SkillSuccess, IncreaseSkill,
SkillQuality, Recipe.CurrentFailChance, Recipe.GetProcessTime, PlayerLockpicking.LockpickChance and
LockpickingProcess, ItemReadable.GiveSkills, CraftingBase.CreateItems.
"""
import json, os, statistics, collections

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer"
HERE = os.path.dirname(os.path.abspath(__file__))
GD = os.path.join(HERE, "..", "gamedata")
OUT = os.path.join(HERE, "extracted", "feat_skills.json")
SCAN = os.path.join(HERE, "extracted", "scan_levels.json")

MAX_LEVEL = 10
HOUR = 3600.0  # ProcessTime assumed in game seconds (t = ProcessTime/1800 => 0.5 game hour = 1.0)


def load(p):
    b = open(p, "rb").read()
    for e in ("utf-16", "utf-8-sig", "utf-8"):
        try:
            return json.loads(b.decode(e))
        except Exception:
            pass
    raise SystemExit("cannot read " + p)


def clamp(x, a, b):
    return a if x < a else b if x > b else x


def current_fail(base, skill, minimum, skill_factor, equip=1.0, alc=0.0):
    """Recipe.CurrentFailChance (static overload), alcohol as % in blood."""
    if base >= 1:
        return 1.0
    if base == 0:
        return 0.0
    a = 1 - alc / 100.0
    over = max(skill - minimum, 0.0)
    if minimum > 0 and minimum > skill:
        equip = equip / (0.5 * (minimum - skill) + 1)
    f = 1 - ((1 - base / max(equip, 1.0)) * min(equip, 1.0) * a + 0.03 * over * skill_factor)
    if minimum > 0 and minimum > skill:
        f = f * (1 + f) ** (minimum - skill)
    return clamp(f, 0.0, 1.0)


def gains(fail, process_time, gain_factor):
    """PlayerStats.SkillSuccess: returns (gain on success, gain on fail, expected per craft)."""
    t = clamp(process_time / 1800.0, 0.05, 5.0)
    mult = fail if fail != 0 else 0.01
    succ = t * gain_factor * 0.1 * mult
    fl = t * gain_factor * 0.05 * mult
    exp = (1 - fail) * succ + fail * fl
    return succ, fl, exp


def main():
    rec = list(load(os.path.join(GD, "Recipes.json"))["Recipes"])
    items = load(os.path.join(GD, "Items.json"))

    recipes = []
    for r in rec:
        skill = r["RelevantSkill"]
        F, mn, sf = r["FailChance"], r["MinimumSkill"], r["SkillFactor"]
        gf, pt = r["SkillGainFactor"], r["ProcessTime"]
        s0, f0, e0 = gains(F, pt, gf)
        row = dict(id=r["ID"], name=r["Name"], type=r["Type"], skill=skill, FailChance=F, MinimumSkill=mn,
                   HardMinimumSkill=r["HardMinimumSkill"], SkillFactor=sf, SkillGainFactor=gf, ProcessTime=pt,
                   gainSuccess=round(s0, 5), gainFail=round(f0, 5), expectedGainPerCraft=round(e0, 5),
                   expectedGainPerGameHour=round(e0 * HOUR / pt, 4) if pt > 0 else None)
        # per skill level 0..10 (when the player's skill equals L): fail chance, expected gain, per hour
        lv = []
        for L in range(0, MAX_LEVEL + 1):
            f = current_fail(F, L, mn, sf)
            s, fl, e = gains(f, pt, gf)
            tm = pt * ((mn - L + 1) if (mn and L < mn) else 1)  # Recipe.GetProcessTime below-minimum slowdown
            lv.append(dict(level=L, fail=round(f, 4), gain=round(e, 5),
                           perHour=round(e * HOUR / tm, 4) if tm > 0 else None))
        row["byLevel"] = lv
        recipes.append(row)

    # best grind per skill: for each level L (recipes with MinimumSkill <= L, ProcessTime >= 10 s)
    best = {}
    for sk in sorted({r["skill"] for r in recipes}):
        best[sk] = {}
        for L in range(0, MAX_LEVEL):
            cand = [(r["byLevel"][L]["perHour"], r) for r in recipes
                    if r["skill"] == sk and r["MinimumSkill"] <= L and r["ProcessTime"] >= 10
                    and r["byLevel"][L]["perHour"] is not None]
            cand.sort(key=lambda x: -x[0])
            best[sk][str(L)] = [dict(id=r["id"], name=r["name"], perHour=v, perCraft=r["byLevel"][L]["gain"],
                                     fail=r["byLevel"][L]["fail"], ProcessTime=r["ProcessTime"],
                                     MinimumSkill=r["MinimumSkill"]) for v, r in cand[:5]]

    # skill books
    books = []
    for it in items:
        for a in it.get("Actions", []):
            if a.get("SkillAmountToGive") and a.get("Skills"):
                books.append(dict(id=it["ID"], name=it["Title"], skills=a["Skills"], amount=a["SkillAmountToGive"],
                                  cap=a["SkillCap"], readingTime=a["ReadingTime"], randomSkill=a["RandomSkill"],
                                  consumed=a["DestroyAfterUse"], baseValue=it["BaseValue"],
                                  note=("one random skill from the list per read" if a["RandomSkill"]
                                        else "all listed skills per read") + "; only skills below the cap gain"))

    # lockpicking: formulas + lock difficulty distribution from level scan
    def lp_chance(skill, d, alc=0, mush=0):
        d = 0.001 if d == 0 else d
        return (1 - 1 / (0.1 * skill + 1)) * (1 - alc / 100) * (1 - mush / 100) / d

    def lp_gain(c):
        return 1.0 if c <= 0 else clamp(1 / (c * c + 35 * c), 0.01, 1.0)

    locks = []
    if os.path.exists(SCAN):
        for x in json.load(open(SCAN, encoding="utf8"))["out"]:
            if x["cls"] in ("Door", "BreakableLock"):
                l = x["data"].get("_Lock")
                if isinstance(l, dict) and l.get("Locked") and l.get("Lockpickable"):
                    locks.append(l["Difficulty"])
    locks.sort()
    dist = None
    if locks:
        dist = dict(count=len(locks), min=min(locks), median=statistics.median(locks), max=max(locks),
                    p25=locks[len(locks) // 4], p75=locks[3 * len(locks) // 4])
    labels = [(0.75, "Effortless"), (0.33, "Easy"), (0.125, "Moderate"), (0.05, "Challenging"),
              (0.015, "Difficult"), (-1, "Impossible")]
    table = {}
    for d in (0.1, 0.25, 0.5, 1.0, 1.5, 2.0, 5.0):
        table[str(d)] = [dict(skill=s, chance=round(lp_chance(s, d), 4), gainOnSuccess=round(lp_gain(lp_chance(s, d)), 4))
                         for s in range(0, MAX_LEVEL + 1)]
    lockpicking = dict(
        found=True,
        chanceFormula="chance = (1 - 1/(1 + 0.1*Lockpicking)) * (1 - alcoholInBlood/100) * (1 - MushroomsHigh/100) / Difficulty  (Difficulty 0 treated as 0.001)",
        meaning="Skill raises the chance only through 1 - 1/(1+0.1*skill) (skill 5 = 0.333, skill 10 = 0.5); a lock's Difficulty divides it. Chance is read by the lockpicking minigame (LockpickUI) as its sweet-spot size; it is not a flat roll.",
        labels="shown in the prompt: chance > 0.75 Effortless, > 0.33 Easy, > 0.125 Moderate, > 0.05 Challenging, > 0.015 Difficult, else Impossible",
        labelThresholds=[dict(above=a, label=b) for a, b in labels],
        skillGain="success: gain = clamp(1/(c*c + 35*c), 0.01, 1) with c = chance (c<=0 -> 1); failed attempt (pick breaks): 0.2 * that. Not scaled by SkillGainFactor.",
        crime="if witnessed while picking: Crime.CommitCrime(severity 200*Difficulty) once per attempt",
        lockDifficultyInLevels=dist,
        lockDifficultyNote="from scan_levels.json: doors and breakable locks with Locked=1 and Lockpickable=1; unlockable-by-pick only. increaseLockDifficulty/difficultIncreaseAmount (0.33) exist on Lock but their use was not traced.",
        exampleChances=table)

    formula = dict(
        maxLevel=MAX_LEVEL,
        levelNote="Skill is a float 0..maxLevel (10); the displayed level is floor(skill). IncreaseSkill stops at 10 and does nothing if skill is already >= 10.",
        skillSuccess=dict(
            source="PlayerStats.SkillSuccess(skill, failChance, skipGain, skillGainFactor, craftTime)",
            t="t = clamp(ProcessTime / 1800, 0.05, 5)   (craftTime -1 gives t = 1)",
            roll="craft fails when Random(0..1) <= failChance; failChance 0 never fails",
            successGain="t * skillGainFactor * 0.1 * (failChance, or 0.01 if failChance == 0)",
            failGain="t * skillGainFactor * 0.05 * (failChance, or 0.01 if failChance == 0)",
            successFactor=0.1, failFactor=0.05, zeroFailFactor=0.01, tMin=0.05, tMax=5, tDivisor=1800,
            expected="(1-f)*successGain + f*failGain",
            skillGainFactor="machine (CraftingBase.SkillGainFactor, set in prefab, assumed 1 here) * recipe SkillGainFactor",
            insight="gain is proportional to the fail chance; as skill rises the fail chance drops, so gain per craft falls. ProcessTime >= 9000 (t=5) gives no extra."),
        failChance=dict(
            source="Recipe.CurrentFailChance(base, skill, equipmentQuality, SkillFactor, MinimumSkill)",
            formula="f = 1 - [ (1 - base/max(Q,1)) * min(Q,1) * (1 - alcohol/100) + 0.03 * max(skill - MinimumSkill, 0) * SkillFactor ]; Q = equipment quality",
            belowMinimum="if skill < MinimumSkill: Q = Q/(0.5*(Min-skill)+1) first, and f = f * (1+f)^(Min-skill)",
            clamp="result clamped to 0..1; base >= 1 -> 1; base == 0 -> 0",
            simplified="with Q=1, no alcohol: f = base - 0.03 * SkillFactor * (skill - MinimumSkill), min 0"),
        processTime=dict(
            source="Recipe.GetProcessTime(speed, divisor)",
            formula="time = ProcessTime * arg1 / arg2; if MinimumSkill > 0 and skill < MinimumSkill: time *= (MinimumSkill - skill + 1); then divided by difficulty itemCraftingSpeed multiplier",
            note="SkillSuccess uses the raw recipe ProcessTime (not the slowed time) for t"),
        skillQuality=dict(
            source="PlayerStats.SkillQuality(skill, a1, a2, a3, recipeSkillFactor, middleValue)",
            formula="q = skill*0.2*recipeSkillFactor * (1 - alcoholInBlood/100) * (1 - a1) * a2 * a3 ; a1 is the fail chance passed by callers, a2/a3 further multipliers",
            noise="unless middleValue: q += 0.2 * gaussian(0,1) (Box-Muller)",
            clamp="result clamped 0.05..2",
            skillWithEffects="skill is GetSkillWithEffects (base skill plus buffs)",
            uncertain="what a1,a2,a3 are at each call site was not traced; a1 is probably the recipe fail chance"),
        books=dict(
            source="ItemReadable.GiveSkills",
            rule="RandomSkill: pick one skill of the list at random; else all. Each chosen skill gains SkillAmountToGive only if current skill < SkillCap (IncreaseSkill, with notification)."))

    # hand verification on "Turnip mash"
    tm = next(r for r in recipes if r["name"] == "Turnip mash")
    t = clamp(tm["ProcessTime"] / 1800, 0.05, 5)
    hand = t * tm["SkillGainFactor"] * 0.1 * tm["FailChance"]
    assert abs(hand - tm["gainSuccess"]) < 1e-4, (hand, tm["gainSuccess"])

    out = dict(gameVersionNote="Obenseuer 0.5.19 data", assumptions=[
        "ProcessTime treated as game seconds (3600 = 1 game hour); machine SkillGainFactor assumed 1, equipment quality 1, no alcohol",
        "grind ranking excludes recipes with ProcessTime < 10 (instant) and requires MinimumSkill <= level",
        "per-hour figures use the below-minimum slowdown only for byLevel entries (best grind lists only recipes already unlocked)"],
        formula=formula, recipes=recipes, bestGrindBySkillAndLevel=best, skillBooks=books, lockpicking=lockpicking)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf8"), ensure_ascii=False, indent=1)

    print("recipes", len(recipes), "skills", len(best), "books", len(books), "locks", len(locks))
    print("Turnip mash: t=%.3f success gain=%.4f (hand) expected/craft=%.4f per hour=%s" %
          (t, hand, tm["expectedGainPerCraft"], tm["expectedGainPerGameHour"]))
    for sk in ("Cooking", "Mashing", "Brewing"):
        print(sk, "best at lvl 0:", [(x["name"], x["perHour"]) for x in best[sk]["0"][:3]])


if __name__ == "__main__":
    main()
