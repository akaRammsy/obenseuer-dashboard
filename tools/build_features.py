"""Adds a compact "feat" object to data2.json from tools/extracted/feat_*.json (only what the page shows).
Run after build_data2.py / build_learn.py / build_skill.py, and again after every build_data2.py:
    python -I build_features.py
Sections: skills, survival, money, home, quests (with achievements and NPCs), maplayers, version; plus changelog.json -> D.changelog.
Item and recipe ids are kept, so the page looks names up in D.items / D.recipes like the other tabs.
Names are stored only for ids the page does not know (key "nn")."""
import os, json

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, 'data2.json')
EX = os.path.join(HERE, 'extracted')
D = json.load(open(P, encoding='utf-8'))
ITEM_IDS = {int(k) for k in D['items']}
RECIPE_IDS = {r['id'] for r in D['recipes']}


def load(name):
    p = os.path.join(EX, 'feat_%s.json' % name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


def rnd(x, n):
    if x is None: return None
    v = round(x, n)
    return int(v) if v == int(v) else v


def sig(x, n=3):
    """n significant digits"""
    if x is None or x == 0: return x
    from math import floor, log10
    return rnd(x, max(0, n - 1 - int(floor(log10(abs(x))))))


# ---------------------------------------------------------------- skills
def build_skills(S):
    f = S['formula']; ss = f['skillSuccess']; lp = S['lockpicking']
    out = {
        'note': S.get('gameVersionNote'),
        'k': {'max': f['maxLevel'], 'succ': ss['successFactor'], 'fail': ss['failFactor'], 'zero': ss['zeroFailFactor'],
              'tdiv': ss['tDivisor'], 'tmin': ss['tMin'], 'tmax': ss['tMax'], 'perLvl': 0.03, 'qual': 0.2, 'qmin': 0.05,
              'qmax': 2, 'noise': 0.2, 'lock': 0.1,
              'lg': {'k': 35, 'min': 0.01, 'max': 1, 'fail': 0.2}, 'lcrime': 200},
        # recipe rows: [id, skill, base fail, minimum skill, skill factor, process time (game seconds), gain factor]
        'r': [], 'books': [], 'lock': {}}
    for r in S['recipes']:
        if r['id'] not in RECIPE_IDS or r['skill'] in (None, 'None'): continue
        if all(b['gain'] == 0 for b in r['byLevel']): continue
        out['r'].append([r['id'], r['skill'], rnd(r['FailChance'], 4), r['MinimumSkill'], rnd(r['SkillFactor'], 3),
                         int(r['ProcessTime']), rnd(r['SkillGainFactor'], 3)])
    nn = {}
    for b in S['skillBooks']:
        out['books'].append({'id': b['id'], 'sk': b['skills'], 'amt': b['amount'], 'cap': b['cap'], 'rand': bool(b['randomSkill']),
                             'v': b['baseValue']})
        if b['id'] not in ITEM_IDS: nn[b['id']] = b['name']
    out['nn'] = nn
    dl = lp['lockDifficultyInLevels']
    out['lock'] = {'th': [t['above'] for t in lp['labelThresholds'] if t['above'] >= 0],
                   'diff': {k: sig(dl[k], 3) for k in ('min', 'p25', 'median', 'p75', 'max')}, 'n': dl['count'],
                   'cols': [0.25, 0.5, 1, 1.5, 2, 3, 5]}
    return out


# ---------------------------------------------------------------- survival
def build_survival(V):
    nv = V['needs']['values']
    out = {'ver': D.get('ver')}
    out['needs'] = {
        'hunger': {'r': nv['hunger']['rate_per_hour'], 'a': nv['hunger']['hours_to_100_awake'], 's': nv['hunger']['hours_to_100_asleep']},
        'thirst': {'r': nv['thirst']['rate_per_hour'], 'a': nv['thirst']['hours_to_100_awake'], 's': nv['thirst']['hours_to_100_asleep']},
        'bowel': {'r': nv['bowel']['rate_per_hour'], 'a': nv['bowel']['hours_to_100_awake']},
        'bladder': {'r': nv['bladder']['rate_per_hour'], 'a': nv['bladder']['hours_to_100_awake']},
        'tired': {'r': nv['tiredness']['awake_rate_per_hour'], 'a': nv['tiredness']['hours_to_100_awake'],
                  'rec': nv['tiredness']['sleep_recovery_per_hour'], 'rh': nv['tiredness']['hours_to_rest_from_100']},
        'hyg': {'start': nv['hygiene']['start'], 'r': nv['hygiene']['rate_per_hour'], 'h': nv['hygiene']['hours_75_to_0'],
                'below': 50, 'flies': 10},
        'sleepF': nv['hunger']['sleep_rate_factor'],
        'starve': 25, 'mh': {'rate': nv['mental_health']['change_rate_per_hour'], 'start': nv['mental_health']['start_target']},
        'add': {'need': nv['addictions']['need_baserate_per_hour'], 'decay': nv['addictions']['addiction_change_per_hour'],
                'wd': nv['addictions']['withdrawal_mental_health_loss']},
        'alc': {'abs': nv['alcohol']['absorb_per_minute'], 'burn': nv['alcohol']['burn_per_minute'], 'min': nv['alcohol']['minutes_to_burn_100']},
        'high': {'abs': nv['mushrooms_high']['absorb_per_minute'], 'dec': nv['mushrooms_high']['decrease_per_minute']},
        'hp': {'regen': nv['health']['regen_per_minute_from_pool']},
        'rad': {'fade': nv['radiation']['DoseFadeout_per_hour']},
    }
    # consumables
    rows, nn = [], {}
    for i in V['items']:
        e, ef = i['effects'], i.get('effective', {})
        row = {'i': i['id'], 'y': i['action_type']}
        for key, v in (('fo', ef.get('hunger_reduction')), ('dr', ef.get('thirst_reduction')), ('ni', ef.get('nicotine')),
                       ('hp', e.get('Health')), ('dp', e.get('Depression')), ('in', e.get('Intoxication')),
                       ('hi', (e.get('High') or 0) + (e.get('HighOrange') or 0) + (e.get('HighOrangeBad') or 0) or None),
                       ('sm', e.get('SMV')), ('sr', e.get('SMVProgressionRate')),
                       ('hy', ef.get('hygiene_gain') if ef.get('hygiene_gain') is not None else e.get('Hygiene')),
                       ('ti', e.get('Tiredness')), ('bl', e.get('Bleeding')),
                       ('aa', e.get('AlcoholAddiction')), ('am', e.get('MushroomAddiction')), ('as', e.get('SmokingAddiction'))):
            if v not in (None, 0): row[key] = rnd(v, 3)
        sp = e.get('SpecialEffectName')
        if sp and e.get('SpecialEffectAmount'): row['sp'] = [sp, rnd(e['SpecialEffectAmount'], 2)]
        if len(row) <= 2: continue   # no effect at all: not a consumable
        if i['id'] not in ITEM_IDS: nn[i['id']] = i['name']
        if i['base_value']: row['v'] = i['base_value']
        u = (i.get('uses') or {}).get('maxAmmo')
        if u and u > 1: row['u'] = rnd(u, 1)
        rows.append(row)
    # an id can appear twice in the extraction: keep the first
    seen, items = set(), []
    for r in rows:
        if r['i'] in seen: continue
        seen.add(r['i']); items.append(r)
    out['items'] = items
    # fungal disease
    sm = V['smv']; pg = sm['progression']; doc = sm['doctor']['TreatmentFungalDisease']
    tr = {t['key']: t['price'] for t in doc['treatments']}
    glow = {}
    for g in sm['glowing_items']:
        if 0 < g['smv'] < 100: glow.setdefault(g['smv'], []).append(g['id'])
    for g in sm['glowing_items']:
        if g['id'] not in ITEM_IDS: nn[g['id']] = g['name']
    out['smv'] = {
        'death': pg['death_at'], 'hrs': {k: v for k, v in pg['hours_to_death_at_rate'].items()}, 'th': [10, 40, 50, 60],
        'hyg': {'below': sm['low_hygiene']['hygiene_below'], 'chance': sm['low_hygiene']['chance_param'],
                'perH': sm['low_hygiene']['expected_progression_per_hour_at_h0']},
        'rad': sm['radiation_reduction']['SMVProgressRateReduction_per_hour'],
        'hit': {'chance': 0.3, 'p': 0.01, 'r': 0.001},
        'cure': [{'i': c['id'], 'sm': c['smv'], 'sr': c['rate'], 'v': c['value'], 'y': c['type']} for c in sm['cure_items']],
        'glow': [{'sm': k, 'n': len(v), 'ex': v[:4]} for k, v in sorted(glow.items())],
        'doc': {'consult': doc['consultation_price'], 'fung': tr.get('Fungicide'), 'presc': tr.get('PrescriptionFungicide'),
                'remove': tr.get('GrowthsRemovalBasic'), 'exp': tr.get('DangerousExperimentalTreatment')},
        'mask': {'face': 15420, 'faceV': sm['infection_source']['items']['15420']['base_value'],
                 'gas': 17110, 'gasV': sm['infection_source']['items']['17110']['base_value'],
                 'gasH': sm['infection_source']['items']['17110']['hours_of_wear_per_full_charge'],
                 'filt': 17120, 'filtV': sm['infection_source']['items']['17120']['base_value']},
        'presc': sm['prescription_item']['base_value'],
        # all doctors: [consultation OC, [[title, price, currency], ...]]
        'docs': {k: [v['consultation_price'], [[t['title'], t['price'], t['currency']] for t in v['treatments']]]
                 for k, v in sm['doctor'].items() if k.startswith('Treatment')},
    }
    # shelf life: [id, integrityLossPerHour, refrigerationFactor]; hours are computed on the page
    sh = V['shelf']
    per = []
    for p in sh['perishables']:
        if p.get('perishingDisabled') or not p['integrityLossPerHour']: continue
        if p['id'] not in ITEM_IDS: nn[p['id']] = p['name']
        per.append([p['id'], sig(p['integrityLossPerHour'], 3), sig(p['refrigerationFactor'], 3)])
    seen, per2 = set(), []
    for p in per:
        if p[0] in seen: continue
        seen.add(p[0]); per2.append(p)
    refr = sorted({(s['refrigeration']) for s in sh['storage_refrigerated_only']})
    out['shelf'] = {'p': per2, 'lv': sh['levels_used'], 'styro': 0.33,
                    'cont': [[c['id'], c['perishableRateFactor'], c['valueFactor']] for c in sh['containers']
                             if not c['name'].startswith('Sales Package')]}
    for c in sh['containers']:
        if c['id'] not in ITEM_IDS: nn[c['id']] = c['name']
    # difficulty
    dfc = V['difficulty']; pre = {p['name']: p for p in dfc['presets']}
    keys = list(pre['Default']['multipliers'].keys())
    out['diff'] = {
        'mult': {k: [pre['Default']['multipliers'][k]['value'], pre['Casual']['multipliers'][k]['value']] for k in keys},
        'rent': {n: {'unit': pre[n]['rentPayments_detail']['unit'], 'pm': pre[n]['rentPayments_detail']['payments_per_month'],
                     'col': pre[n]['rentPayments_detail']['collateral_factor']} for n in ('Default', 'Casual')},
        'steps': [0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 3, 4],
    }
    sc = {}
    for g in dfc['start_choices']['groups']:
        for o in g['options']:
            e = o.get('effects') or {}
            sc[o['id']] = {'g': g['key'], 'rm': e.get('rm'), 'oc': e.get('oc'), 'aa': e.get('alcohol_addiction'),
                           'am': e.get('mushroom_addiction'), 'as': e.get('smoking_addiction'), 'smv': e.get('smv_progression'),
                           'ra': e.get('random_addiction_one_of_4'), 'off': bool(o.get('effects_can_be_disabled_by_difficulty')),
                           'it': [[x['id'], x['amount']] for x in o.get('items', [])]}
            sc[o['id']] = {k: v for k, v in sc[o['id']].items() if v not in (None, False, [])}
            for x in o.get('items', []):
                if x['id'] not in ITEM_IDS: nn[x['id']] = x['name']
    out['start'] = sc
    out['nn'] = {str(k): v for k, v in nn.items()}
    return out



# ---------------------------------------------------------------- shared helpers for money / home
NAME2ID = {}
for _k, _v in D['items'].items():
    NAME2ID.setdefault(_v['n'].strip().lower(), int(_k))


def ref(name, item_id=None):
    """item id when the page knows the item, else the plain name"""
    if item_id is not None and int(item_id) in ITEM_IDS: return int(item_id)
    return NAME2ID.get(str(name).strip().lower(), name)


def scratch_stats(v1, v2, v3, v4, n=200000):
    """Scratchcard.Use (Assembly-CSharp IL): r=U(0,1); r<=v3 jackpot (prize v1); r>=1-v4 loses; else rp=(r-v3)/(1-v4),
    prize=trunc(v1*(1/(v2*rp+1)-rp/(v2+1))), at least 1. Mean and tail shares are integrated numerically here."""
    w = 1 - v4
    tot = 0.0; ge = {10: 0.0, 100: 0.0, 1000: 0.0, 10000: 0.0}; vals = []
    for k in range(n):
        rp = (k + 0.5) / n * (w - v3) / w
        f = 1 / (v2 * rp + 1) - rp / (v2 + 1)
        pz = max(int(f * v1), 1) if v1 > 0 else 0
        tot += pz; vals.append(pz)
        for t in ge:
            if pz >= t: ge[t] += 1
    sc = (w - v3) / n
    ev = v3 * v1 + tot * sc
    # median prize among winning cards (jackpot included as a tiny share)
    vals.sort(); med = vals[len(vals) // 2]
    big = v3 * v1 + sum(x for x in vals if x >= 1000) * sc
    return {'ev': ev, 'ge': {t: ge[t] * sc + (v3 if v1 >= t else 0) for t in ge}, 'med': med, 'bigShare': big / ev if ev else 0}


# ---------------------------------------------------------------- money
def build_money(M):
    out = {}
    # exchange offices and banks: developer test banks hidden; identical entries merged (places listed)
    groups = {}
    for b in M['banks']['list']:
        if b['is_test_bank'] or b['name'].lower().startswith('test bank'): continue
        row = {'n': b['name'], 'mo': b['mode_name'], 'cu': b['currencies'], 'o2r': b['oc_to_rm_ratio'], 'r2o': b['rm_to_oc_ratio'],
               'os': rnd(b['total_oc_supply'], 0), 'rs': rnd(b['total_rm_supply'], 0),
               'io': b['daily_oc_income'], 'so': b['daily_oc_spending'], 'ir': b['daily_rm_income'], 'sr': b['daily_rm_spending'],
               'cor': b['corruption'], 'di': b['deposit_interest_per_week'], 'db': b['debt_interest_per_week'],
               'lc': b['loan_currency'], 'lr': b['max_rm_loan'], 'lo': b['max_oc_loan'], 'lm': b['loan_payment_months'],
               'tf': b['tenement_financing_ratio'], 'ml': b['min_loan_ratio'], 'ro': b['required_rm_to_open'], 'oo': b['required_oc_to_open'],
               'rq': [[ref(x['item'], x['id']), x['amount'], bool(x['consumed'])] for x in b['required_account_items']]}
        key = json.dumps(row, sort_keys=True)
        g = groups.setdefault(key, {'row': row, 'p': []})
        if b['place'] not in g['p']: g['p'].append(b['place'])
    out['banks'] = [dict(g['row'], p=g['p']) for g in groups.values()]
    r = M['banks']['rules']
    out['bk'] = {'loanSupply': 10, 'loanConv': 0.1, 'loanDrop': 0.1, 'refMin': 0.5, 'refMax': 1.5}
    # jobs: identical work places merged
    jg = {}
    for j in M['jobs']['list']:
        nf = []
        for x in j['need_effects_per_hour']:
            e = [x['stat'], x['per_hour']]
            if e not in nf: nf.append(e)
        row = {'l': j['label_suggestion'], 'p': j['place'], 't': j['wait_type_name'], 'h': j['shift_hours'], 'oc': j['salary_per_hour_oc'],
               'rm': j['salary_per_hour_rm'], 'sk': j['skill'] if j['skill'] != 'None' else None, 'rl': j['required_skill_level'],
               'nf': nf, 'ga': j['gambling_addiction_per_hour'], 'sat': j['satisfies_needs_while_working']}
        key = json.dumps(row, sort_keys=True)
        g = jg.setdefault(key, {'row': row, 'n': 0}); g['n'] += 1
    out['jobs'] = [dict(g['row'], n=g['n']) for g in jg.values()]
    # gambling
    G = M['gambling']; cards = []
    for c in G['scratchcards']:
        k = c['constants']
        st_ = scratch_stats(k['val1_max_prize'], k['val2_curve'], k['val3_jackpot_chance'], k['val4_lose_zone'])
        cards.append({'i': c['id'], 'cu': c['currency_of_prize'], 'mx': c['max_prize'], 'c2': k['val2_curve'], 'jp': k['val3_jackpot_chance'],
                      'lz': k['val4_lose_zone'], 'pw': 1 - k['val4_lose_zone'], 'v': c['price_value'], 'ev': sig(st_['ev'], 4), 'ge': {str(a): sig(b, 3) for a, b in st_['ge'].items()},
                      'med': st_['med'], 'big': sig(st_['bigShare'], 2)})
        if c['id'] not in ITEM_IDS: out.setdefault('nn', {})[str(c['id'])] = c['name']
    sl = G['slot_machines']; sr = sl['rules']
    out['gamble'] = {'cards': cards,
        'slots': {'n': sr['machines_total'], 'pl': sr['machines_per_place'], 'stakes': sr['stakes'], 'win': sr['win_chance_per_spin'],
                  'sym': [[int(k), sr['symbol_probability_on_win'][k]] for k in sorted(sr['symbol_probability_on_win'], key=int)],
                  'mean': sr['mean_symbol_value_on_win'], 'ev': sr['expected_return_per_stake_unit_without_doubling']},
        'add': G['addiction']['constants']}
    c = M['crime_bank']
    out['crime'] = {'fine': c['crimeFineMultiplier'], 'perH': c['crimePerPrisonHour'], 'base': c['max_prison_hours_base'], 'stay': c['max_prison_hours_per_previous_jail_stay'],
                    'rot': c['sentence_text_thresholds_hours']['rot_here_at_or_above'], 'days': c['sentence_text_thresholds_hours']['days_text_above']}
    return out


# ---------------------------------------------------------------- home (tenants, electricity, resources)
def build_home(H):
    out = {}
    # tenants
    DEF = {'bathroom': 'None', 'walls': 'Bare', 'heating': 'None', 'water': 'Off', 'kitchen': 'None', 'balcony': 'Bare', 'electricity': False,
           'elevator': 'None', 'stairs': 'Bare', 'basement': 'Bare', 'basementSauna': 'Bare', 'outerWalls': 'Bare', 'courtyard': 'Bare', 'mine': 'None'}
    ten = []
    for t in H['tenants']:
        rr = t.get('rentRecord') or {}
        req = {k: v for k, v in (t.get('minRequirements') or {}).items() if v != DEF.get(k) and v not in (None, '')}
        if not t.get('minRequirements') and rr:
            if rr.get('minBathroom') not in (None, 'None'): req['bathroom'] = rr['minBathroom']
            if rr.get('electricity'): req['electricity'] = True
            if rr.get('minHeating') not in (None, 'None'): req['heating'] = rr['minHeating']
            if rr.get('kitchen'): req['kitchen'] = True
            if rr.get('water'): req['water'] = True
        sizes = t.get('apartmentSizes') or ([rr['smallestApartment'], rr['biggestApartment']] if rr else [])
        fam = list(dict.fromkeys((t.get('otherResidents') or []) + (rr.get('family') or [])))
        row = {'n': t['name'], 'sz': sizes, 'rq': req, 'fa': fam}
        if t.get('incomeOC') is not None: row['oc'] = t['incomeOC']; row['rm'] = t['incomeRM']
        if rr and rr.get('floorMax'): row['fl'] = [rr['floorMin'], rr['floorMax']]
        ten.append(row)
    out['ten'] = sorted(ten, key=lambda x: x['n'])
    # electricity
    P = H['power']; ap = {}
    for c in P['consumersWatts']:
        if not c['furniture'] or not c['watts']: continue
        ap.setdefault(c['furniture'][0], ['f', c['watts'], 0])
    for m in P['machines']:
        if m['powerType'] != 'Electricity' or not m['powerInput'] or m['powerConsumptionW'] <= 0: continue
        nm_ = m['rootPrefab'] if not m['rootPrefab'].startswith('Upgrade_') and not m['rootPrefab'].endswith('Preview') else m['machine']
        ap.setdefault(nm_, ['m', m['powerConsumptionW'], 1 if m['powerConsumptionW'] == 30 else 0])
    ap.setdefault('Compressor', ['m', 750, 0])
    out['ap'] = sorted([[k] + v for k, v in ap.items()], key=lambda x: x[0].lower())
    gens, seen = [], set()
    for g in P['generators']:
        if g['rootPrefab'].startswith('Upgrade_') or g['powergenerationW'] <= 0: continue
        if g['rootPrefab'] in seen: continue
        seen.add(g['rootPrefab'])
        gens.append({'n': g['rootPrefab'], 'w': g['powergenerationW'], 'g': bool(g['linkToGrid']), 'f': g['fuelCategories'], 'c': g['powerType']})
    out['gen'] = gens
    out['bat'] = [{'n': b['furniture'][0] if b['furniture'] else b['prefab'], 'd': b['fuelDrainPerHour'], 'w': b['powerBalancePerStackW'], 'bi': b['bidirectional']} for b in P['batteries']]
    out['sub'] = [{'n': s['name'], 'c': s['costOC'], 'd': s['paymentTimeDays'], 'i': s['invoicingIntervalDays']} for s in P['subscriptions']]
    out['tier'] = [{'n': u['name'], 'oc': u['priceStartOC'], 'rm': u['priceFinalRM'], 'h': u['requiredTimeHours']} for u in P['tenementElectricityUpgrades']
                   if u['priceStartOC'] or u['priceFinalRM']]
    out['elp'] = {d['difficulty']: d['electricityPriceMultiplier'] for d in P['difficultyElectricity']}
    # dismantle yields: identical rows merged
    seen, dis = set(), []
    for f in H['dismantle']['furniture']:
        parts = []
        for x in f['dismantleItems']:
            if 'item' in x: parts.append([ref(x['item'], x.get('itemId')), x['amount']])
            else: parts.append(['F:' + x['furniture'], x['amount']])
        row = [f['furniture'], f['priceOC'], f['priceRM'], parts]
        k = json.dumps(row)
        if k in seen: continue
        seen.add(k); dis.append(row)
    out['dis'] = sorted(dis, key=lambda x: x[0].lower())
    # trees and wood recipes
    T = H['trees']
    out['tree'] = [{'n': n, 'gs': v['growSeconds'], 'day': v['dayOnly'], 'y': [[ref(y['item']), y['min'], y['max']] for y in v['grownYield']],
                    'fr': ([v['fruit']['nodes'], ref(v['fruit']['item']), v['fruit']['min'], v['fruit']['max'], v['fruit']['regrowSeconds']] if v['fruit'] else None)}
                   for n, v in T['trees'].items()]
    wood = []
    for r in T['woodRecipes']:
        wood.append({'id': r['id'] if r['id'] in RECIPE_IDS else None, 'n': r['name'], 'ty': r['type'], 'ma': r['machines'], 't': r['timeSeconds'], 'f': rnd(r['failChance'], 3),
                     'i': [[ref(x['item']), x['amount']] for x in r['input']], 'o': [[ref(x['item']), x['amount']] for x in r['output']]})
    out['wood'] = wood
    # farming and fuel
    F = H['farming']; seeds = {g['item']: g for g in F['growItems']}
    farm = []
    for p in F['plants']:
        fr = p['fruit']; row = {'n': p['plant'], 'h': p['growHours'], 'day': p['dayOnly'], 'y': [[ref(y['item']), y['min'], y['max']] for y in p['grown'] if y['max'] > 0]}
        if fr:
            row['fr'] = [fr['nodes'], ref(fr['item']), fr['min'], fr['max'], rnd(fr['regrowSeconds'] / 3600, 1), rnd(fr['fullGrownSeconds'] / 3600, 1)]
            g = seeds.get(fr['item'])
            if g and g.get('seed') and g['seed'] != 'Open Sewer Coin': row['sd'] = ref(g['seed'])
        farm.append(row)
    out['farm'] = farm
    out['fuel'] = [[ref(f['item'], f['id']), f['burntime'], ref(f['burntItem']) if f['burntItem'] else None, f['burntItemAmount']] for f in F['furnaceFuel']]
    # hidden mechanics
    Hd = H['hidden']; dw = Hd['dishwasher']['machines']
    out['dw'] = [{'n': m['rootPrefab'], 'w': m['powerConsumptionW'], 'bl': m['dishwasher']['blacklistCategories'], 'pt': m['dishwasher']['processTimePerOC'],
                  'fc': m['dishwasher']['failChancePerOC'], 'mn': m['dishwasher']['minProcessTime'], 'mx': m['dishwasher']['maxProcessTime'],
                  'pw': ref(m['dishwasher']['washingPowder'], m['dishwasher']['washingPowderId'])} for m in dw]
    out['bot'] = [{'id': r['id'] if r['id'] in RECIPE_IDS else None, 'n': r['name'], 'i': [[ref(x['item']), x['amount']] for x in r['input']],
                   'o': [ref(x['item']) for x in r['output']], 't': r['timeSeconds'], 'f': rnd(r['failChance'], 3)} for r in Hd['bottler']['recipes']]
    out['alt'] = [[a['furniture'], a['alternativePrefabs'], [x for x in a['skins'] if x], len(a['skins'])] for a in Hd['furnitureAlternativesAndSkins']
                  if a['alternativePrefabs'] or a['skins']]
    return out


# ---------------------------------------------------------------- maplayers
LOCK_T = {'lockpick': 0, 'key': 1, 'no key, not pickable': 2}


def clean_cat(c):
    import re
    if c.startswith('custom: '): return c[8:]
    if c.startswith('RecipeSpawner - '): return 'Recipe spawner: ' + c[16:].replace('_', ' ')
    return c.strip()   # raw game name: the page shows readable names via LOOTN (lootName) and splits CamelCase for the rest


def build_maplayers(M):
    """Compact marker lists per map: x,y rounded to 0.1; loot grouped by (category, respawn rule, chance); lock rows [x,y,type,difficulty,key,leads,count]."""
    out = {'src': M['summary']['by_layer']}
    mk = M['markers']; lc = M['loot_categories']
    places, pidx = [], {}
    def pl(name):
        if name not in pidx: pidx[name] = len(places); places.append(name)
        return pidx[name]
    # ---- loot
    cats, cidx, groups, gidx = [], {}, [], {}
    loot = {'town': {}, 'mines': {}}; off = {}
    for m in mk:
        d = m['details']
        if m['layer'] == 'loot':
            cat = d['category']
            if cat not in cidx:
                it = d.get('items') or {}
                c = [clean_cat(cat)]
                if 'common' in it:
                    seen = lambda l: list(dict.fromkeys(l))
                    c += [seen(it['common']), seen(it['rare'])]
                elif 'custom_items' in it: c += [list(dict.fromkeys(it['custom_items'])), []]
                elif 'list' in it: c += [it['list'], []]
                else: c += [[], []]
                if it.get('note'): c.append('Spawns a prefab (recipe book, graffiti or trash) at one of its spawn points.')
                cidx[cat] = len(cats); cats.append(c)
            sp = [[x['name'], x['hours_min'], x['hours_max'], x['n']] for x in d.get('spawn_time', [])]
            key = json.dumps([cat, d['kind'], d['respawn'], sp, d['chance'], d.get('rare_chance'), d['count']], sort_keys=True)
            if key not in gidx:
                gidx[key] = len(groups)
                groups.append([cidx[cat], {'item spawner': 0, 'prefab spawner': 1, 'container': 3, 'locked container': 4}.get(d['kind'], 2),
                               d['respawn'], sp, d['chance'], d.get('rare_chance'), d['count']])
            g = gidx[key]
            if m['map'] not in loot: off['loot'] = off.get('loot', 0) + 1; continue
            k2 = (round(m['x'], 1), round(m['y'], 1), g, pl(m['place']))
            loot[m['map']][k2] = loot[m['map']].get(k2, 0) + 1
    out['cats'] = cats; out['groups'] = groups
    out['loot'] = {mp: [[k[0], k[1], k[2], n, k[3]] for k, n in v.items()] for mp, v in loot.items()}
    # ---- locks
    keys, kidx, leads, lidx = [], {}, [], {}
    locks = {'town': [], 'mines': []}
    for m in mk:
        if m['layer'] != 'locks': continue
        d = m['details']; kd = d['kind']
        if m['map'] not in locks: off['locks'] = off.get('locks', 0) + 1; continue
        if kd == 'door lock':
            t = LOCK_T.get(d['lock'], 2)
            if d.get('lockpickable') and t == 2: t = 0
        elif kd == 'Keypad': t = 3
        elif kd == 'RotaryLock': t = 4
        else: t = 5
        ki = li = -1
        if d.get('key_item'):
            if d['key_item'] not in kidx: kidx[d['key_item']] = len(keys); keys.append(d['key_item'])
            ki = kidx[d['key_item']]
        if d.get('leads_to'):
            if d['leads_to'] not in lidx: lidx[d['leads_to']] = len(leads); leads.append(d['leads_to'])
            li = lidx[d['leads_to']]
        strength = d.get('strength')
        locks[m['map']].append([round(m['x'], 1), round(m['y'], 1), t, d.get('difficulty'), ki, li, d.get('count', 1), pl(m['place'])] + ([strength] if strength else []))
    out['locks'] = locks; out['keys'] = keys; out['leads'] = leads
    # ---- banks and mail (few; rates are on the Money tab)
    out['banks'] = [[round(m['x'], 1), round(m['y'], 1), m['details']['name'], m['details']['mode'], m['details']['currencies'], m['details']['kind'], pl(m['place'])]
                    for m in mk if m['layer'] == 'banks' and m['map'] == 'town' and not m['details'].get('test_object')]
    out['mail'] = [[round(m['x'], 1), round(m['y'], 1), m['label'], pl(m['place'])] for m in mk if m['layer'] == 'mail' and m['map'] == 'town']
    osr = {}   # Osrat per map: [x, y, kind 0 signal zone / 1 encounter / 2 red glowing body / 3 red thing, place, object name, radius m]
    for m in mk:
        if m['layer'] != 'osrat': continue
        if not m.get('map'): off['osrat'] = off.get('osrat', 0) + 1; continue
        d = m['details']; osr.setdefault(m['map'], []).append([round(m['x'], 1), round(m['y'], 1), {'glow': 0, 'encounter': 1, 'body': 2, 'redthing': 3}.get(d['kind'], 0), pl(m['place']), d['object'], d.get('radius')])
    out['osrat'] = osr
    out['places'] = places
    for m in mk:
        if m['layer'] in ('banks', 'mail') and m['map'] != 'town': off[m['layer']] = off.get(m['layer'], 0) + 1
    out['off'] = off
    return out


# ---------------------------------------------------------------- quests, achievements, NPCs
def build_quests(Q):
    out = {'q': []}
    def step_row(s, order_by_id=None):
        r = {'t': s['title']['text']}
        if s['title'].get('uk'): r['u'] = s['title']['uk']
        if s.get('counterAmount'): r['c'] = s['counterAmount']
        if s.get('unreachedFromStart'): r['r'] = 1
        if s.get('cannotBeCompleted'): r['f'] = 1
        d = s.get('description')
        if d and d.get('text'): r['d'] = d['text']; 
        if d and d.get('uk'): r['du'] = d['uk']
        return r
    for q in Q['quests']:
        steps = sorted(q['steps'], key=lambda s: s['step'])
        pos = {s['id']: i for i, s in enumerate(steps)}
        rows = []
        for s in steps:
            r = step_row(s)
            nx = [pos[n['id']] for n in s['next'] if n['id'] in pos]
            if nx: r['x'] = nx
            rows.append(r)
        row = {'n': q['title']['text'], 's': rows}
        if q['title'].get('uk'): row['u'] = q['title']['uk']
        if q['description'].get('text'): row['d'] = q['description']['text']
        if q['description'].get('uk'): row['du'] = q['description']['uk']
        if q.get('firstObjectives'): row['b'] = 1   # has a start step the game activates by itself
        out['q'].append(row)
    st = Q.get('strayObjectives') or []
    if st:
        out['q'].append({'n': 'Objectives outside a quest', 'stray': 1, 's': [step_row(s) for s in st]})
    # achievements: names are derived from the game ids
    ach = []
    for a in Q['achievements']:
        rw = []
        for r in a['rewards']:
            rw.append([r['rewardName'], ref(r['item'], r.get('itemId')) if r.get('item') else None, 1 if r['furniturePathId'] else 0, 1 if r.get('sendAsParcel') else 0])
        ach.append([a['API_ID'], a['derivedName'], a['maxprogress'] or 0, (a.get('statApiId') or '').replace('stat_', ''), 1 if a['enabled'] else 0, rw])
    out['ach'] = ach
    # NPCs: only characters with a profile or a start position (the rest are unnamed extras)
    npc = []
    for n in Q['npcs']:
        if n['id'] < 0 or n['name'] in ('Name', 'NPC base', 'Tenant'): continue
        if n['age'] is None and not n.get('startScene'): continue
        row = [n['name'], n['age'], n['job'] or '', n['gender'] or '', n['relationship'] or '', n.get('area') or '']
        if n.get('startScene'): row.append(n['startScene'])
        npc.append(row)
    out['npc'] = npc
    return out


# ---------------------------------------------------------------- version + changelog
def build_version(V):
    out = {'v': V['version'], 'read': V.get('read'), 'diff': None}
    p = os.path.join(EX, 'feat_diff.json')
    if os.path.exists(p):
        df = json.load(open(p, encoding='utf-8'))
        has = any(df['items'][k] for k in df['items']) or any(df['recipes'][k] for k in df['recipes'])
        if not has:
            out['diff'] = {'old': df['old'], 'new': df['new'], 'empty': 1}
        else:   # compact rows, capped; [id, name, ...]
            cap = lambda l: l[:300]
            it, rc = df['items'], df['recipes']
            out['diff'] = {'old': df['old'], 'new': df['new'],
                           'ia': cap([[x['id'], x['title'], x['baseValue']] for x in it['added']]),
                           'ir': cap([[x['id'], x['title'], x['baseValue']] for x in it['removed']]),
                           'ip': cap([[x['id'], x['title'], x['old'], x['new']] for x in it['priceChanged']]),
                           'ra': cap([[x['id'], x['name']] for x in rc['added']]), 'rr': cap([[x['id'], x['name']] for x in rc['removed']]),
                           'rc': cap([[x['id'], x['name'], ('inputs' if 'input' in x else '') + (' and ' if 'input' in x and 'output' in x else '') + ('outputs' if 'output' in x else '')] for x in rc['changed']]),
                           'n': [len(it['added']), len(it['removed']), len(it['priceChanged']), len(rc['added']), len(rc['removed']), len(rc['changed'])]}
    return out



# ---------------------------------------------------------------- small features (radiation, storage, animals)
def build_small(S):
    import re
    def lvn(n):
        if n == 'Open Sewer Mines': return 'Mines (outdoors)'
        n = re.sub(r'^Interior ', '', n)
        n = re.sub(r'^(Tenement|Bazaar) ', lambda m: m.group(1) + ': ', n)
        return n
    r = S['rad']
    src = [[lvn(s['lv']), 1 if s['k'] == 'zone' else 0, s['r'], s.get('range'), 1 if s.get('walls') else 0, s.get('wf'), s['n']]
           for s in r['src'] if s['lv'] != 'Test Map Empty' and s['on']]
    items = [[i['id'], i['amt']] for i in r['items'] if abs(i['amt']) >= 8 or i['amt'] > 0]
    alc = [i['amt'] for i in r['items'] if -8 < i['amt'] < 0]
    nn = {str(i['id']): i['name'] for i in r['items'] if i['id'] not in ITEM_IDS}
    out = {'rad': {'thr': r['thr'], 'full': r['full'], 'fade': r['fade'], 'dmg': r['dmg'], 'smv': r['smv'], 'bg': r['bg'], 'bgw': r['bgw'],
                   'src': src, 'items': items, 'alc': [len(alc), min(alc), max(alc)] if alc else None, 'pills': 15360, 'bad': 1.5},
           'storage': [[t['n'], t['s'], t['c'], t.get('f', [])] for t in S['storage']],
           'breed': S['breed'][0] if S.get('breed') else None, 'nn': nn}
    return out


# ---------------------------------------------------------------- economy "ask" features (sources, ore chain, traders, planters, containers, distilling, laundering, money)
def build_ask(A):
    TRs = D['traders']; rows = A['traders']['rows']
    def trmap(r):
        for j, t in enumerate(TRs):
            if t['n'] == r['title'] and r['scene'] in t.get('scenes', []): return j
        if not (r['title'] or '').strip():   # untitled trade objects (Pentti, metal shop, ...): match by scene alone when only one dashboard trader lives there
            m = [j for j, t in enumerate(TRs) if r['scene'] in t.get('scenes', [])]
            if len(m) == 1: return m[0]
        return None
    ai2tr = [trmap(r) for r in rows]
    S = A['sources']; T = S['tables']
    cats, cidx = [], {}
    spc = S['spawnersPerCategory']
    def ci(name):
        if name not in cidx: cidx[name] = len(cats); cats.append([name.strip(), spc.get(name, 0)])
        return cidx[name]
    items = {}
    SUF = ' (in a container)'   # liquids inside bottles/canisters: build_data2 finds them, the scanned sources table does not
    for k in sorted(set(S['items']) | {k for k, it in D['items'].items() if any(l.endswith(SUF) for l in it.get('loot', []))}, key=int):
        v = S['items'].get(k, {})
        if int(k) not in ITEM_IDS: continue
        sh = [[ai2tr[i], r] for i, r in v.get('shops', []) if i < len(ai2tr) and ai2tr[i] is not None]
        lo = [[ci(c), r] for c, r in v.get('loot', [])]
        have = {c.strip() for c, r in v.get('loot', [])}
        lo += [[ci(l[:-len(SUF)]), 0] for l in D['items'][k].get('loot', []) if l.endswith(SUF) and l[:-len(SUF)].strip() not in have]
        row = [sh, v.get('markets', []), lo, v.get('dismantle', []), [[p, mn, mx] for p, mn, mx in v.get('farm', [])]]
        if any(row): items[k] = row
    mk = {}
    for m in A['traders']['marketCheckouts']: mk.setdefault(m['file'], []).append([m['market'], m['priceFactor']])
    # traders: restock per TR index
    rr = A['traders']['restockRules_derived']; hb = rr['hoursByEnum_derived']
    tr = {}
    for i, r in enumerate(rows):
        j = ai2tr[i]
        if j is None or str(j) in tr: continue
        st = r['restock']['spawnTime']; h = hb.get(st)
        if r['restock'].get('useCustomSpawnTime'): h = [22.2, 25]
        tr[str(j)] = [st, h[0] if isinstance(h, list) else None, h[1] if isinstance(h, list) else None, 1 if r['restock'].get('respawnEnabled') else 0]
    W = A['traders']['difficultyTraderWealth']
    pl = A['planters']
    types = [[t['name'], t['quality'], t['slotsInPrefab'][0] if t['slotsInPrefab'] else None, t['recipeTypes'], len(t['prefabs'])] for t in pl['types']]
    plants = []
    for p in pl['plants']:
        sp = p.get('spoilAfterRipe')
        plants.append([p['plant'].replace('(untitled) ', ''), p['growHours'], 1 if p['dayOnly'] else 0, [[g[1], g[2], g[3]] for g in p['grown'] if g[0] in D['items'] or True][:4], sp['hours'] if sp else None, p['seed']])
    # grown entries carry the item id (g[1]) and min/max
    prec = [[r['name'], r['fail'], r['minSkill'], r['skillFactor'], r['seconds']] for r in pl['plantingRecipes']]
    C = A['containers']
    pk = [[p['name'], p['valueFactor'], p['perishableRateFactor'], p['capacity'], p['baseValue'], [c.replace('_item_', '') for c in p['allowedCategories']]] for p in C['packages']]
    lc = [[c['id'], c['name'], c['baseValue'], c['liquidValueFactor'], c['liquidMaxAmount']] for c in C['liquidContainers']]
    dist = []
    for r in A['distill']['recipes']:
        mo = r.get('mainOut'); lt = r.get('litres') or {}
        if r['id'] in RECIPE_IDS and mo and lt.get('out'): dist.append([r['id'], lt['out'], lt.get('inWaterGroup', 0)])
    L = A['laundering']
    wash = [[m['name'], m['q'], m['tail']['difficultyPerOC'], m['tail']['processTimePerOC'], m['tail']['minProcesstime'], m['tail']['maxProcesstime'],
             A['laundering']['thresholds_derived'].get(m['go'], {}).get('valueAtFail99'), A['laundering']['thresholds_derived'].get(m['go'], {}).get('valueAtMaxTime')] for m in L['machines']]
    oi = {str(i['id']): i['stack'] for i in A['ore']['items']}
    return {'src': {'cats': cats, 'mk': mk, 'furn': T['furniture'], 'plants': T['plants'], 'items': items},
            'tr': {'rows': tr, 'wealth': {k: v['value'] for k, v in W.items()}, 'ppm': 96.0 / 24 if True else 4},
            'pl': {'types': types, 'plants': plants, 'rec': prec, 'fy': pl['il_notes']['plantingFailYieldFactor']},
            'ct': {'pk': pk, 'lc': lc}, 'di': dist, 'wash': {'m': wash, 'pw': L['washingPowder']['id']}, 'stack': oi}


# ---------------------------------------------------------------- world "ask" features (mood, people, recipe rules, timed events, sauna, codes, jail, tenement gates, ore)
def build_world(W):
    """Compact object feat.world. Positions are [x, y] on the town or mines map (m: 0 town, 1 mines); interiors sit at their building door.
    Every block keeps the file's own marking: 'derived' text comes from the game's code and is shown as est."""
    import re
    out = {}; places, pidx = [], {}
    def pl(n):
        if n not in pidx: pidx[n] = len(places); places.append(n)
        return pidx[n]
    mp = lambda m: 0 if m == 'town' else 1 if m == 'mines' else -1
    nn = {}
    def nid(i, name):
        if i not in ITEM_IDS: nn[i] = name
        return i
    # ---- mood (N04)
    M = W['mood']; cp = M['constants_prefab']; il = M['il_rules']
    acts = ['Food', 'Drink', 'Smoke', 'Medicine', 'Bandage', 'Hygiene']
    items = sorted([[nid(r['id'], r['name']), rnd(r['depression'], 3), acts.index(r['action']) if r['action'] in acts else 0]
                    for r in M['items_with_depression']['rows']], key=lambda r: (r[1], r[0]))
    rd = [[nid(r['id'], r['name']), r['kind'], r['mental_health'], r['time']] for r in M['readables_and_electronics']['rows']]
    ag = {}
    for r in M['activities_with_mood_effects']['rows']:
        if not r['effects']: continue
        eff = []
        for e in r['effects']:
            if e['stat'].startswith('type '): continue
            if e not in [x for x in r['effects'] if False]: eff.append([e['stat'], rnd(e['per_hour'], 3)])
        key = json.dumps([r['place'], r['name'], r['minutes'], eff])
        if key in ag: ag[key][3] += 1
        else: ag[key] = [pl(r['place']), r['name'], r['minutes'], 1, eff]
    out['mood'] = {
        'k': {'rate': cp['mentalHealth']['mentalHealthChangeRate'], 'target': cp['mentalHealth']['mentalHealthTarget'], 'exp': cp['mentalHealth']['expectationLevel'],
              'hyg': cp['hygiene']['HygieneMentalhealthEffect'], 'hygStart': cp['hygiene']['Hygiene'], 'hygRate': cp['hygiene']['HygieneRate'],
              'wd': cp['addictions']['WithdrawalsymptomMentalhealthLoss'], 'duck': cp['duck']['negativeEffects'],
              'base': {'alcohol': cp['addictions']['AlcoholNeedBaserate'], 'mushroom': cp['addictions']['MushroomNeedBaserate'],
                       'smoking': cp['addictions']['SmokingNeedBaserate'], 'gambling': cp['addictions']['GamblingNeedBaserate']}},
        'rules': {k: v for k, v in il.items() if k != 'source'},
        'items': items, 'acts': ['Food', 'Drink', 'Smoke', 'Medicine', 'Bandage', 'Hygiene'], 'read': rd,
        'act': list(ag.values()), 'bed': M['beds_quality_histogram']['counts'], 'bars': M['status_bar_names']['bars']}
    # ---- people and tenants (N06, N23)
    N = W['npcs']; off = {'pl': 0, 'bd': 0, 'wk': 0}
    plc = []
    for p in N['placements']:
        m = mp(p['map'])
        if m < 0: off['pl'] += 1; continue
        plc.append([p['name'], rnd(p['x'], 1), rnd(p['y'], 1), m, pl(p['place']), 1 if p['interior'] else 0, p['count']])
    beds = []
    for b in N['beds_with_named_owner']:
        if b['owner'].startswith('Default'): continue
        m = mp(b['map'])
        if m < 0: off['bd'] += 1; continue
        beds.append([b['owner'], rnd(b['x'], 1), rnd(b['y'], 1), m, pl(b['place']), b['title'], rnd(b['quality'], 2), 1 if b['safe'] else 0])
    wk = {}
    for w in N['work_points']:
        m = mp(w['map'])
        if m < 0: off['wk'] += 1; continue
        k = (w['name'], w['place'], w['minutes'], w['pay_per_hour']['OC'], w['pay_per_hour']['RM'], w['skill'])
        if k in wk: wk[k][9] += 1
        else: wk[k] = [w['name'], pl(w['place']), rnd(w['x'], 1), rnd(w['y'], 1), m, w['pay_per_hour']['OC'], w['pay_per_hour']['RM'], w['skill'], w['minutes'], 1]
    ev = [[e['resident'], e['apartment_number'], pl(e['place']), rnd(e['x'], 1), rnd(e['y'], 1), mp(e['map']), e['object']]
          for e in N['tenant_rent_events'] if mp(e['map']) >= 0 and (e['x'] or e['y'])]
    out['npc'] = {'pl': plc, 'bd': beds, 'wk': list(wk.values()), 'ev': ev, 'ten': [t['name'] for t in N['tenants']], 'off': off,
                  'note': N['placements_note']}
    # ---- recipe rules (N08)
    R_ = W['recipe_rules']; rd_ = R_['data']
    out['rr'] = {'n': rd_['recipes'], 'hist': rd_['minimum_skill_histogram'], 'hard': [[r['id'], r['name'], r['skill'], r['minimum']] for r in rd_['hard_minimum_recipes']],
                 'learn': rd_['learned_required_total'], 'lst': rd_['learned_required_by_station'], 'req': rd_['required_conditions'],
                 'exc': rd_['excluding_conditions'], 'tags': rd_['recipe_tags'], 'stolen': rd_['stolen_flags']['note'], 'none': rd_['none_tagged_recipes'],
                 'rules': {k: v for k, v in R_['rules'].items() if k != 'source'}}
    # ---- timed (N11, N12)
    T = W['timed']
    ops = []
    for o in T['opening_times']:
        ops.append([o['object'], o['parent'] or '', pl(o['place']), o['kind'], o['hours_mon_to_sun'], 1 if o.get('starts_open') else 0])
    gates = {}
    for g in T['bazaar_gates_and_exits']:
        k = json.dumps([g['object'], g['hours_mon_to_sun']])
        gates.setdefault(k, [g['object'], g['hours_mon_to_sun'], []])[2].append(pl(g['place']))
    tm = [[x['object'], x['parent'] or '', pl(x['place']), rnd(x['delay_game_hours'], 3), 1 if x['once_only'] else 0, 1 if x['starts_active'] else 0] for x in T['timers']]
    dr = [[x['object'], pl(x['place']), x['on_weekday'], x['on_hour'], x['every_days'], x['fires'] and len(x['fires']) or 0] for x in T['date_relays']]
    out['timed'] = {'op': ops, 'gates': list(gates.values()), 'tm': tm, 'dr': dr,
                    'door': [[x['object'], x['closed_text'], x['open_text'], x['open_times_day_from_to'], pl(x['place'])] for x in T['door_schedules']],
                    'qt': [x['text'] for x in T['quest_task_text_with_times']], 'notes': [T['opening_note'], T['date_relay_note'], T['timers_note'], T['bazaar_note']],
                    'auction': T['auction']['note']}
    # ---- sauna (N14)
    S = W['sauna']; sg = {}
    keys = ['target_temp', 'min_working_temp', 'warmup', 'cooldown', 'reduce_drunk', 'increase_thirst', 'reduce_smv', 'reduce_alcoholism', 'reduce_smoking',
            'reduce_depression', 'improve_hygiene', 'overheat_temp', 'overheat_rate', 'passive', 'loyly_per_throw', 'loyly_max']
    for o in S['objects']['list']:
        v = [rnd(o[k], 3) if isinstance(o[k], float) else (1 if o[k] is True else 0 if o[k] is False else o[k]) for k in keys]
        sg.setdefault(json.dumps(v), [v, []])[1].append(o['place'])
    out['sauna'] = {'keys': keys, 'g': [[v, sorted(set(p))] for v, p in sg.values()], 'ps': S['player_stats'], 'skill': S['skill']['text'],
                    'up': [[r['a'], r['lvl'], r['rk'], r['who'], r['oc'], r['rm'], r['h'], r['pre']] for r in S['upgrades']['rows']]}
    # ---- safe and door codes (N18, spoiler)
    C = W['safe_codes']; kp = []; offc = 0
    for k in C['keypads']:
        m = mp(k['map'])
        if m < 0: offc += 1; continue
        code = ''.join(str(x) for x in k['code']) if k['type'] == 'keypad' else '-'.join(str(x) for x in k['code'])
        op = k['opens']
        what = 'a safe' if any('safe_storage' in x for x in op) else 'a door' if any('Door' in x or 'door' in x for x in op) else 'an alarm' if any('Alarm' in x for x in op) else 'lights and a lever' if any('lever' in x for x in op) else 'something (not named in the files)'
        kp.append([rnd(k['x'], 1), rnd(k['y'], 1), m, pl(k['place']), k['type'], code, what, k['parent'], k['same_code_used_n_times'], [x[:60] for x in op[:4]]])
    out['codes'] = {'kp': kp, 'off': offc, 'notes': [[n['title'], n['content'], n['numbers']] for n in C['notes_mentioning_codes']], 'note': C['note']}
    # ---- prison (N20)
    P = W['prison']; cs = P['crime_sources']
    ta = {}
    for a in cs['trespassing_areas']:
        k = (a['place'], a['victim'], a['severity'], a['crime'])
        ta[k] = ta.get(k, 0) + 1
    out['jail'] = {'k': P['constants']['crimeFineMultiplier'], 'perH': P['constants']['crimePerPrisonHour'], 'cool': P['constants']['onPassTimeCooldown'],
                   'cells': [[pl(s['place']), s['cells']] for s in P['constants']['prison_scenes']],
                   'f': {k: v for k, v in P['formula'].items() if k != 'source'}, 'types': P['crime_types'],
                   'obj': [[o['place'], o['parent'] or o['object'], o['crime'], o['victim'], o['severity_multiplier'], o['severity_multiplier_prison']] for o in cs['logic_crime_objects']],
                   'tre': [[k[0], k[1], k[2], k[3], n] for k, n in ta.items()],
                   'strict': [[a['place'], a['victim'], a['severity'], a['crime_flags']] for a in cs['strict_areas']], 'note': cs['note'],
                   'act': [[a['place'], a['name'], a['minutes'], [[e['stat'], rnd(e['per_hour'], 3)] for e in a['effects']]] for a in P['jail_activities']]}
    # ---- tenement gates (N22)
    G = W['tenement_gates']
    out['gates'] = {'who': [[c['name'], c['max_levels']] for c in G['contractors']['list']], 'enums': G['contractors']['enums'], 'note': G['contractors']['note'],
                    'rules': {k: v for k, v in G['rules'].items() if k != 'source'}, 'roof': G['scene_flags']['general']['minStairsToUnlockRoof'],
                    'up': [[r['area'], r['level'], r['level_name'], r['price_oc'], r['price_rm'], r['hours'], r['needs_upgrades'], r['needs_item_kinds'], r['contractors_who_can']]
                           for r in G['upgrades']['rows'] if r['level'] > 0]}
    # ---- ore (N30)
    O = W['golden_ore']; ore = {'gold': [], 'oth': {}, 'note': O['note']}
    for n in O['nodes']:
        if n['node_type'] == 'Gold Ore Rock':
            ore['gold'] = [[rnd(x['x'], 1), rnd(x['y'], 1), mp(x['map']), pl(x['place']), 1 if x['interior'] else 0] for x in n['nodes']]
            ore['goldInfo'] = {'tool': n['tool'], 'skill': n['skill'], 'out': n['outputs'], 'respawn': {k: rnd(v, 3) for k, v in n['respawn'].items() if k in ('respawnEnabled', 'spawnTime', 'spawnChance', 'playerDistance', 'minRespawnTime', 'maxRespawnTime')}}
        elif n.get('positions_xy_mines_map'):
            cl = {}
            for x, y in n['positions_xy_mines_map']: cl[(x, y)] = cl.get((x, y), 0) + 1
            ore['oth'][n['node_type']] = {'n': n['count'], 'out': n['outputs'][:2], 'at': [[rnd(x, 1), rnd(y, 1), c] for (x, y), c in cl.items()], 'scenes': n['scenes']}
    out['ore'] = ore
    out['places'] = places; out['nn'] = nn
    return out


SECTIONS = {
    'small': build_small,
    'skills': build_skills,
    'survival': build_survival,
    # next agents: add a function above and register it here; the file extracted/feat_<name>.json is read when it exists
    'money': build_money, 'ask_econ': build_ask, 'ask_world': build_world, 'home': build_home, 'quests': build_quests, 'maplayers': build_maplayers, 'version': build_version,
}

feat = {}
for name, fn in SECTIONS.items():
    src = load(name)
    if fn is None or src is None: continue
    feat[name] = fn(src)
# live mode: build index -> scene name (the Obenseuer Live plugin reports the active scene's index)
_ln = os.path.join(HERE, '..', 'gamedata', 'LevelNames.bytes')
if os.path.exists(_ln):
    _b = open(_ln, 'rb').read(); _i, _n = 4, []
    while _i < len(_b): _l = _b[_i]; _n.append(_b[_i + 1:_i + 1 + _l].decode('utf8')); _i += 1 + _l
    feat['live'] = {'names': _n}
    _ml = load('maplayers')   # door of every interior from the scene graph, so Live can place you indoors (SCENELOC only has 29)
    if _ml: feat['live']['doors'] = {k: [v[0], round(v[1], 1), round(v[2], 1)] for k, v in (_ml['meta'].get('interior_pos') or {}).items()}
feat['stations'] = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'station_access.json'), encoding='utf-8'))   # find_stations.py summary: scene -> [access kind, note]
feat['machnames'] = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mach_names.json'), encoding='utf-8'))   # station names per language (uk, fi)
D['feat'] = feat
cl = os.path.join(HERE, 'changelog.json')   # dashboard versions, newest first; add an entry on every rebuild
if os.path.exists(cl): D['changelog'] = json.load(open(cl, encoding='utf-8'))
json.dump(D, open(P, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('feat sections:', ', '.join(feat) or 'none', '| bytes:', len(json.dumps(feat, ensure_ascii=False, separators=(',', ':'))))
