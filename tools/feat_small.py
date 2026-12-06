"""Small dashboard features (2.1): radiation sources per level, storage types, animal breeding constant, respawn-time direction.
Reads only (game folder is READ-ONLY): StreamingAssets/StoragePrefabs.json, ../gamedata/LevelNames.bytes, level files via dump.py (UnityPy),
and tools/extracted/{res.json,feat_survival.json}. Writes tools/extracted/feat_small.json.

Run:  <project>\\venv_unity\\Scripts\\python.exe -I feat_small.py
IL facts used (confirmed with ildump.exe on Assembly-CSharp.dll, 0.5.19):
  PlayerStatsRadiation.UpdateStats (once per game minute): Dose += measured/60; Dose -= DoseFadeout/60; above DoseDamageThreshold
      frac=(Dose-thr)/(Full-thr); health damage frac*RadiationDamage/60 per minute; SMV rate -= frac*SMVProgressRateReduction/60.
  point_radiation.CalculateRadiation: strength / distance^2 (distance at least 0.1), zero beyond maxRange; wallsBlock sources are damped by walls.
  RadiationController.MeasureRadiation: background (0.0004 indoors, backgroundRadiationWasteland 25 outdoors in the wasteland) + sources + triggers.
  PlayerStats.ProcessItemSpecialEffects: a 'Radiation' item effect is queued and applied to Dose in steps (0.25% of the amount, at least 0.25 per tick).
  TreatmentRadiation.GetCurrentRadiationStatus: dose >0 Okay, > threshold/1.5 Bad, > threshold Severe, > DoseDamageFull Fatal.
  DifficultyInfo.GetRespawningTime(t) = t * multiplier (ApplyMultiplier = value * GetMultiplierValue).
"""
import os, sys, json, struct, subprocess
sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer\Obenseuer_Data"
PY = r"<project>\venv_unity\Scripts\python.exe"
EX = os.path.join(HERE, 'extracted')
TMP = os.path.join(EX, '_small_tmp.json')
OUT = os.path.join(EX, 'feat_small.json')

b = open(os.path.join(HERE, '..', 'gamedata', 'LevelNames.bytes'), 'rb').read(); i, NAMES = 4, []
while i < len(b):
    l = b[i]; NAMES.append(b[i + 1:i + 1 + l].decode('utf8')); i += 1 + l

# ---- radiation: components in the levels the scan found
scan = json.load(open(os.path.join(EX, 'scan_levels.json'), encoding='utf-8'))['counts']
lv = sorted({int(k[5:]) for c in ('point_radiation', 'TriggerRadiation') for k in scan.get(c, {})})
subprocess.run([PY, '-I', os.path.join(HERE, 'dump.py'), GAME, ','.join('level%d' % n for n in lv), 'point_radiation,TriggerRadiation,info_game_logic,AnimalBreeder', TMP], check=True)
raw = json.load(open(TMP, encoding='utf-8')); os.remove(TMP)
src, bg, breed = [], {}, set()
for r in raw:
    n = int(r['file'][5:]); d = r['data']
    if r['cls'] == 'point_radiation':
        src.append({'lv': NAMES[n], 'k': 'point', 'r': round(d['radiation'], 3), 'range': round(d['maxRange'], 1), 'walls': bool(d['wallsBlock']), 'wf': round(d['wallBlockFactor'], 3), 'on': bool(d['active'])})
    elif r['cls'] == 'TriggerRadiation':
        src.append({'lv': NAMES[n], 'k': 'zone', 'r': round(d['radiation'], 3), 'on': bool(d['Enabled']), 'safe': bool(d['dontDamagePlayer'])})
    elif r['cls'] == 'info_game_logic':
        bg[NAMES[n]] = [round(d['backgroundRadiation'], 6), round(d['backgroundRadiationWasteland'], 3)]
    elif r['cls'] == 'AnimalBreeder':
        breed.add(round(d['breedChancePerHour'], 4))
# merge identical rows
agg = {}
for s in src:
    key = json.dumps(s, sort_keys=True); agg.setdefault(key, [s, 0]); agg[key][1] += 1
src = [dict(v[0], n=v[1]) for v in sorted(agg.values(), key=lambda x: -x[0]['r'])]
vs = json.load(open(os.path.join(EX, 'feat_survival.json'), encoding='utf-8'))
ra = vs['needs']['values']['radiation']
items = [{'id': i['id'], 'name': i['name'], 'amt': i['effects']['SpecialEffectAmount'], 'v': i['base_value'], 'uses': (i.get('uses') or {}).get('maxAmmo')}
         for i in vs['items'] if i['effects'].get('SpecialEffectName') == 'Radiation']
rad = {'thr': ra['DoseDamageThreshold'], 'full': ra['DoseDamageFull'], 'fade': ra['DoseFadeout_per_hour'], 'dmg': ra['RadiationDamage_per_hour_at_full'],
       'smv': ra['SMVProgressRateReduction_per_hour_at_full'], 'bg': 0.0004, 'bgw': 25.0, 'bglv': bg, 'src': src, 'items': items,
       'doc': vs['smv']['doctor']['TreatmentRadiation']}

# ---- storage types (StoragePrefabs.json) and the furniture whose title equals a storage name
rb = open(os.path.join(GAME, 'StreamingAssets', 'StoragePrefabs.json'), 'rb').read()
sp = json.loads(rb.decode('utf-16') if rb[:2] in (b'\xff\xfe', b'\xfe\xff') else rb.decode('utf-8-sig'))
res = json.load(open(os.path.join(EX, 'res.json'), encoding='utf-8'))
fur = {}
for x in res:
    if x.get('cls') == 'Furniture':
        d = x['data']; fur.setdefault(d['title'].strip().lower(), []).append((d['title'].strip(), d['priceOC'], d['priceRM']))
ALIAS = {'refrigerator': 'refrigerator'}   # the file spells the storage "Refigerator"-like in code but the type is named Refrigerator
types = []
for s in sp:
    k = s['Name'].strip().lower()
    row = {'n': s['Name'], 's': s['Panels'], 'c': s['Refigerated']}
    if k in fur:
        p = sorted(set(fur[k])); row['f'] = [[a, oc, rm] for a, oc, rm in p]
    types.append(row)
# the same name can appear twice in the file (Hatch, id 17 and 23): keep both, they differ in slots

out = {'rad': rad, 'storage': types, 'breed': sorted(breed), 'respawn': 'GetRespawningTime(t) = t x multiplier: a bigger multiplier means a longer wait'}
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print('radiation sources', len(src), 'storage types', len(types), 'breed', out['breed'], 'items', [x['name'] for x in items])
