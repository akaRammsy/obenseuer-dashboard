"""Money tab data: banks, jobs, gambling, crime constants -> extracted/feat_money.json
Inputs (game folder is only read):
  - extracted/scan_levels.json  (CACHED scan of all level files: MonoBehaviour fields + world positions; rerun scan after a game update)
  - GAME/Obenseuer_Data/StreamingAssets/Items.json, LevelNames/LevelNames.bytes
  - IL of Assembly-CSharp.dll via ..\\uk-mod\\tools\\ildump.exe (constants) and Mono.Cecil via powershell (enum names)
Run: python -I feat_money.py [GAME_DATA_DIR]
Everything under "derived" / "interpretation" was worked out from IL by hand-written formulas, not read as a ready number.
"""
import os, sys, re, json, struct, subprocess, tempfile, collections, math
HERE = os.path.dirname(os.path.abspath(__file__))
GAME = sys.argv[1] if len(sys.argv) > 1 else r"C:\Program Files (x86)\Steam\steamapps\common\Obenseuer\Obenseuer_Data"
DLL = os.path.join(GAME, 'Managed', 'Assembly-CSharp.dll')
ILDUMP = os.path.normpath(os.path.join(HERE, '..', 'uk-mod', 'tools', 'ildump.exe'))
CECIL = os.path.normpath(os.path.join(HERE, '..', 'uk-mod', 'tools', 'Mono.Cecil.dll'))
OUT = os.path.join(HERE, 'extracted', 'feat_money.json')

# ---------- helpers
def il(type_sub, meth=None):
    a = [ILDUMP, DLL, type_sub] + ([meth] if meth else [])
    return subprocess.run(a, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout.split('\n')

def method_body(lines, header_sub):
    out, on = [], False
    for l in lines:
        if l.startswith('  M '): on = header_sub in l
        elif l.startswith('TYPE '): on = False
        elif on: out.append(l)
    return out

def ctor_float_fields(lines, cls):
    """field -> constant for 'ldc.r4 X ; stfld ... cls::name' style initialisers"""
    res, cur = {}, None
    for l in lines:
        m = re.search(r'ldc\.r4 (\S+)', l)
        if m: cur = float(m.group(1)); continue
        m = re.search(r'ldc\.i4(?:\.s)? (-?\d+)|ldc\.i4\.(\d)', l)
        if m: cur = int(m.group(1) or m.group(2)); continue
        m = re.search(r'stfld \S+ ' + cls + r'::(\w+)', l)
        if m and cur is not None: res[m.group(1)] = cur; cur = None
    return res

def enums(names):
    ps = ("param($dll,$names);[void][Reflection.Assembly]::LoadFrom('%s');"
          "$r=New-Object Mono.Cecil.DefaultAssemblyResolver;$r.AddSearchDirectory((Split-Path $dll));"
          "$p=New-Object Mono.Cecil.ReaderParameters;$p.AssemblyResolver=$r;"
          "$a=[Mono.Cecil.AssemblyDefinition]::ReadAssembly($dll,$p);$o=@{};"
          "foreach($t in $a.MainModule.GetTypes()){if($t.IsEnum -and ($names -split ',') -contains $t.FullName){$d=@{};"
          "foreach($f in $t.Fields){if($f.HasConstant){$d[[string]$f.Constant]=$f.Name}};$o[$t.FullName]=$d}};$o|ConvertTo-Json -Depth 4") % CECIL
    f = os.path.join(tempfile.gettempdir(), 'feat_money_enum.ps1'); open(f, 'w').write(ps)
    r = subprocess.run(['powershell', '-NoProfile', '-File', f, DLL, ','.join(names)], capture_output=True, text=True)
    return {k: {int(i): n for i, n in v.items()} for k, v in json.loads(r.stdout).items()}

b = open(os.path.join(GAME, 'StreamingAssets', 'LevelNames', 'LevelNames.bytes'), 'rb').read()
n = struct.unpack_from('<i', b, 0)[0]; p = 4; LV = []
for _ in range(n):
    L = b[p]; p += 1; LV.append(b[p:p + L].decode('utf-8', 'replace')); p += L
def level_name(scene):
    i = int(scene.replace('level', ''))
    return LV[i] if i < len(LV) else scene
SCENE_PLACE = {'Open Sewer Tenement': 'Residential market square', 'Interior Tenement A': 'Tenement A', 'Interior Tenement B': 'Tenement B (Passmore)',
               'Open Sewer Mines': 'Mines', 'Open Sewer Bazaar': 'Bazaar streets'}
def place(scene):
    s = level_name(scene)
    return SCENE_PLACE.get(s) or re.sub(r'^Interior Bazaar ', 'Bazaar: ', re.sub(r'^Interior Tenement ', '', re.sub(r'^Interior Mines ', 'Mines: ', s)))

scan = json.load(open(os.path.join(HERE, 'extracted', 'scan_levels.json'), encoding='utf-8'))['out']
def rnd(x, d=4): return round(x, d) if isinstance(x, float) else x

EN = enums(['PlayerStats/StatsType', 'PlayerStats/PlayerSkillType', 'WaitingController/Type', 'Crime/CrimeType', 'Money/Currency', 'Bank/Currencies', 'BankPanel/Mode'])
STATS, SKILL, WTYPE = EN['PlayerStats/StatsType'], EN['PlayerStats/PlayerSkillType'], EN.get('WaitingController/Type', {})
BMODE, BCUR, LCUR = EN.get('BankPanel/Mode', {}), EN.get('Bank/Currencies', {}), EN.get('Money/Currency', {})

# ---------- banks
banks = []
for x in scan:
    if x['cls'] != 'Bank': continue
    d = x['data']; acc = d['accountData']
    banks.append({
        'place': place(x['scene']), 'level': level_name(x['scene']), 'scene': x['scene'], 'object': x['go'], 'name': d['BankName'],
        'mode': d['mode'], 'mode_name': BMODE.get(d['mode']), 'currencies': BCUR.get(d['currencies']),
        'oc_to_rm_ratio': rnd(d['OS_RM_Ratio']), 'rm_to_oc_ratio': rnd(d['RM_OS_Ratio']),
        'total_oc_supply': d['TotalOCSupply'], 'total_rm_supply': d['TotalRMSupply'],
        'daily_oc_income': d['DailyAverageOcIncome'], 'daily_oc_spending': d['DailyAverageOcSpending'],
        'daily_rm_income': d['DailyAverageRmIncome'], 'daily_rm_spending': d['DailyAverageRmSpending'],
        'corruption': rnd(d['Corruption']), 'deposit_interest_per_week': rnd(d['Interest']), 'account_interest_default': rnd(acc['Interest']),
        'debt_interest_per_week': rnd(d['DebtInterest']), 'loan_currency': LCUR.get(d['LoanCurrency']), 'max_rm_loan': d['Max_RM_Loan'], 'max_oc_loan': d['Max_OC_Loan'],
        'loan_payment_months': d['PaymentTimemonths'], 'min_loan_ratio': rnd(d['MinLoanRatio']), 'tenement_financing_ratio': rnd(d['TenementFinancingRatio']),
        'take_loan_directly': bool(d['TakeLoanDirectly']),
        'required_oc_to_open': d['requiredOC'], 'required_rm_to_open': d['requiredRM'],
        'required_account_items': [{'item': i['Item']['name'], 'id': i['Item']['ID'], 'amount': i['itemAmount'], 'consumed': bool(i['removeItem'])} for i in d['requiredAccountItems']],
        'is_test_bank': d['BankName'].startswith('Test Bank'), 'pos': x['pos'],
    })
bank_rules = {
    'source': 'Bank / Money IL (Assembly-CSharp), read by hand = derived',
    'direction': 'Bank.Exchange(amount, true) takes OC and pays RM at OS_RM_Ratio (RM received per 1 OC); Exchange(amount, false) takes RM and pays OC at RM_OS_Ratio (OC received per 1 RM). Effective rate is multiplied by SupplyRateFactor.',
    'effective_rate': 'rate = ratio * clamp01(supply_of_paid_out_currency / DailyAverage_spending_of_that_currency); factor is 1 when that spending is 0. Low stock lowers the rate.',
    'max_exchange': 'amount you can hand in is limited to (paid-out currency supply) / rate; the bank pays out of its supply and the handed-in currency adds to the other supply.',
    'refill': 'Once per elapsed day (d days since last check): supply += random(0.5..1.5 x DailyAverageIncome x d); supply -= random(0.5..1.5 x DailyAverageSpending x d); floor 0. Done separately for OC and RM.',
    'deposit': 'Deposits of OC: credited amount = amount x (1 - random(0..Corruption)). Withdrawals cannot exceed the bank OC supply. Mode 3 banks (ATM) accept withdrawals only (deposit branch blocked).',
    'account_interest': 'Money.CurrentTime: balance x (1+Interest)^(days/7), i.e. Interest is a weekly rate; skipped while the account is frozen. RM balance rounded to 2 decimals.',
    'debt_interest': 'Same weekly compounding on CurrentDebt with DebtInterest.',
    'loan_limit': 'Max loan = min(TotalOCSupply x 10, Max_OC_Loan, TenementFinancingRatio x tenement raw OC income x PaymentTimemonths) (RM: TotalRMSupply x 10, Max_RM_Loan, ratio x RM income x months), minus current debt; if LoanCurrency is RM the OC part is added converted at 0.1 RM per OC (and the reverse x10 for OC).',
    'loan_effect': 'TakeLoan adds to CurrentDebt, monthly downpayment = amount / PaymentTimemonths, bank supply drops by 10 percent of the amount.',
}

# ---------- jobs
LABEL_BY_GO = {'Boxing Job': 'Boxing fights', 'WorkDishwasher': 'Dishwasher', 'WorkCook': 'Cook', 'Volunteer': 'Volunteer work (unpaid)',
               'Monitor_LOD1': 'Office monitor work', 'Computer': 'Computer use (leisure, unpaid)', 'Console': 'Console game (leisure, unpaid)'}
jobs = []
for x in scan:
    if x['cls'] != 'InteractableWaitWork': continue
    d = x['data']; go = x['go']; t = d.get('title') or ''
    lab = LABEL_BY_GO.get(go) or LABEL_BY_GO.get(t) or ('Work' if go.startswith('Work') else go)
    sal = d['SalaryPerHour']
    jobs.append({
        'place': place(x['scene']), 'level': level_name(x['scene']), 'scene': x['scene'], 'object': go, 'title': t,
        'label_suggestion': f"{lab} ({place(x['scene'])})",
        'wait_type': d['type'], 'wait_type_name': WTYPE.get(d['type']),
        'shift_minutes': d['WaitInMinutes'], 'shift_hours': rnd(d['WaitInMinutes'] / 60, 2),
        'salary_per_hour_oc': sal['OC'], 'salary_per_hour_rm': rnd(sal['RM']),
        'shift_pay_oc': rnd(sal['OC'] * d['WaitInMinutes'] / 60, 1), 'shift_pay_rm': rnd(sal['RM'] * d['WaitInMinutes'] / 60, 2),
        'skill_id': d['Skill'], 'skill': SKILL.get(d['Skill']), 'required_skill_level': d['RequiredSkill'], 'job_hardness': rnd(d['JobHardness']),
        'need_effects_per_hour': [{'stat_id': e['StatsType'], 'stat': STATS.get(e['StatsType']), 'per_hour': rnd(e['EffectPerHour'])} for e in d['NegativeEffects']],
        'gambling_addiction_per_hour': rnd(d['GamblingAddictionPerHour']),
        'satisfies_needs_while_working': [k for k in ('Hunger', 'Thirst', 'Bladder', 'Bowel', 'Tiredness', 'Hygiene') if d.get('satisfy' + k)],
        'pos': x['pos'],
    })
job_notes = ('need_effects_per_hour: raw EffectPerHour per StatsType (enum names read from the dll). The sign convention per stat is NOT verified in IL '
             '(e.g. Thirst -15 on every normal job, +22 on boxing); describe only as "changes by X per hour" until checked in game.')

# ---------- gambling: scratchcards
items = json.loads(open(os.path.join(GAME, 'StreamingAssets', 'Items.json'), 'rb').read().decode('utf-8-sig'))
def scratch_prize_fraction(rp, v2):
    return 1.0 / (v2 * rp + 1.0) - rp / (v2 + 1.0)
cards = []
for it in items:
    for a in it.get('Actions') or []:
        if a.get('Type') != 'ScratchCard': continue
        v1, v2, v3, v4, rm = a['val1'], a['val2'], a['val3'], a['val4'], bool(a['val7'])
        # r ~ U(0,1): r<=v3 -> jackpot fraction 1; r>=1-v4 -> lose; else rp=(r-v3)/(1-v4), f=1/(v2*rp+1)-rp/(v2+1); prize=floor(f*v1), min 1
        N = 2_000_000; ev = v3 * math.floor(v1); wins = v3; lo, hi = v3, 1 - v4
        for k in range(N):
            r = lo + (hi - lo) * (k + 0.5) / N
            rp = (r - v3) / (1 - v4)
            pr = max(1, math.floor(scratch_prize_fraction(rp, v2) * v1))
            ev += pr * (hi - lo) / N
        wins += (hi - lo)
        # rare check: how many prize tiers (prize >= 1 for the whole interval, so every non-lose ticket pays at least 1)
        cards.append({'id': it['ID'], 'name': it['Title'], 'price_value': it['BaseValue'], 'currency_of_prize': 'RM' if rm else 'OC',
                      'max_prize': v1, 'constants': {'val1_max_prize': v1, 'val2_curve': v2, 'val3_jackpot_chance': v3, 'val4_lose_zone': v4},
                      'win_probability_any_prize': rnd(wins, 4), 'jackpot_probability': v3,
                      'expected_prize_per_card': rnd(ev, 3),
                      'expected_prize_per_card_in_oc': rnd(ev * (9.8 if rm else 1), 2),
                      'expected_return_vs_price': rnd(ev * (9.8 if rm else 1) / it['BaseValue'], 3),
                      'derived': True,
                      'note': 'Derived from Scratchcard.Use IL: r=U(0,1). r<=val3 jackpot (prize val1). r>=1-val4 loses. Else rp=(r-val3)/(1-val4); prize=floor(val1*(1/(val2*rp+1) - rp/(val2+1))), at least 1. RM prize converted at 9.8 OC per RM (Stalburg exchange rate) for the OC column; BaseValue assumed to be OC. Win flag also on revealed receipt.'})

# ---------- gambling: slot machines
slot_lines = il('SlotMachineHelper', '.ctor')
body = method_body(slot_lines, 'SlotMachineHelper::.ctor')
pairs, cur = [], None
for l in body:
    m = re.search(r'ldc\.r4 (\S+)', l)
    if m: cur = float(m.group(1)); continue
    m = re.search(r'ldc\.i4(?:\.s)? (-?\d+)|ldc\.i4\.(\d)', l)
    if m and cur is not None: pairs.append((cur, int(m.group(1) or m.group(2)))); cur = None
# the first dictionary (CenterPositions: symbol values 2..7, 38 positions) ends where positions restart (value set changes to 0..2 doubling heads/tails)
cp = []
last = -1e9
for k, v in pairs:
    if k < last - 100 or (v <= 2 and len(cp) >= 38): break
    cp.append((k, v)); last = k
cp = cp[:38]
cnt = collections.Counter(v for _, v in cp); tot = sum(cnt.values())
mean_sym = sum(v * c for v, c in cnt.items()) / tot
slots = [{'place': place(x['scene']), 'level': level_name(x['scene']), 'scene': x['scene'], 'object': x['go'], 'stakes': x['data']['stakes'], 'pos': x['pos']}
         for x in scan if x['cls'] == 'SlotMachineGameplay']
by_place = collections.Counter(s['place'] for s in slots)
slot_rules = {
    'source': 'SlotMachineGameplay / SlotMachineHelper IL = derived',
    'machines_total': len(slots), 'machines_per_place': dict(by_place),
    'stakes': sorted({s for m in slots for s in m['stakes']}),
    'win_chance_per_spin': 0.33,
    'win_chance_note': 'DeterminePredeterminedOutcome: if no slots are locked (or all locked slots show the same symbol) a spin wins when Random.value < 0.33; otherwise the remaining slots are forced to avoid a match. The WinChance field is not serialised in scenes and is not used in the logic read.',
    'symbol_positions_on_reel': {str(v): c for v, c in sorted(cnt.items())},
    'symbol_probability_on_win': {str(v): rnd(c / tot, 4) for v, c in sorted(cnt.items())},
    'payout_formula': 'payout = stake x symbol value (SlotMachineHelper.CalculateReward(stake, 1, symbol, money)); symbol value is the number on the winning symbol (2..7).',
    'mean_symbol_value_on_win': rnd(mean_sym, 4),
    'expected_return_per_stake_unit_without_doubling': rnd(0.33 * mean_sym, 4),
    'expected_return_note': 'derived: 0.33 x mean symbol value; stake unit currency not confirmed from IL (money inserted into the machine slot). Locking and the doubling gamble change this.',
    'doubling': 'After a win the player may gamble the win on Heads/Tails: CalculateWinningsAfterDoubling returns 2x the win when the pick matches, the win unchanged when the choice is Press (value 2), otherwise 0. Heads/Tails odds are decided at run time (not read; likely 50/50).',
    'locking': 'The player can lock reels between rounds (lock buttons) and pick the winning line (center, diagonal down, diagonal up).',
}
slots_list = slots

# ---------- gambling addiction constants
g_lines = il('PlayerStatsGambling', '.ctor')
g_const = ctor_float_fields(method_body(g_lines, 'PlayerStatsGambling::.ctor'), 'PlayerStatsGambling')
addiction = {
    'constants': g_const,
    'rules_derived': {
        'on_win_of_w_oc': 'GamblingAddiction += min(MaxAddictionPerWin, WinAddictionFactor x log10(1+w)); GamblingNeed lowers by satisfaction/(0.01 x addiction); mental health drops by sqrt(w) x GamblingSatisfactionByOCWon (clamped by ChangeMentalHealth).',
        'on_loss_of_l_oc': 'GamblingAddiction -= LossAddictionFactor x log10(1+l) (min 0); mental health change = min(MaxMentalHealthPerLoss, LossMentalHealthFactor x l) x GamblingAddiction x 0.01.',
        'satisfaction_drift': 'GamblingSatisfactionByOCWon -= win x WinsToDifficulty (wins) and -= loss x LosesToDifficulty (negative value = rises on losses), clamped to Min..Max.',
    },
    'note': 'Exact meaning of the mental-health sign is not verified; treat the formulas as interpretation.',
}

# ---------- crime
crime_rows = [x for x in scan if x['cls'] == 'Crime']
c0 = crime_rows[0]['data']
crime_il = il('Crime', 'GetSentenceLengthInHours')
crime_bank = {
    'crimeFineMultiplier': c0['crimeFineMultiplier'], 'crimePerPrisonHour': c0['crimePerPrisonHour'],
    'crime_types': {str(k): v for k, v in sorted(EN['Crime/CrimeType'].items())},
    'sentence_hours_formula': 'hours = clamp(round(total_crime_amount / crimePerPrisonHour), 1, 100 + 12 x timesInJail) (Crime.GetSentenceLengthInHours IL)',
    'max_prison_hours_base': 100, 'max_prison_hours_per_previous_jail_stay': 12,
    'fine_formula': 'fine = round(total_crime_amount x crimeFineMultiplier)',
    'sentence_text_thresholds_hours': {'rot_here_at_or_above': 100, 'days_text_above': 24},
    'maxPrisonTimeInHours_field': 'declared but not used by the sentence code read',
    'bank_scene_facts': {'safe_door_banks_in_scene': sorted({(place(x['scene']), x['go']) for x in scan if x['cls'] == 'TriggerSafe'}) if False else None},
    'derived': True,
}
crime_bank['bank_scene_facts'] = {'trigger_safes': [{'place': place(x['scene']), 'object': x['go'], 'pos': x['pos']} for x in scan if x['cls'] == 'TriggerSafe']}

res = {'_meta': {'script': 'feat_money.py', 'game_dir': GAME,
                 'cache': 'extracted/scan_levels.json (scan of all level files; rerun scan after a game update)',
                 'derived_marker': 'sections/fields marked derived=true or named *_derived come from hand-read IL formulas'},
       'banks': {'list': banks, 'rules': bank_rules},
       'jobs': {'list': jobs, 'note': job_notes},
       'gambling': {'scratchcards': cards, 'slot_machines': {'list': slots_list, 'rules': slot_rules}, 'addiction': addiction},
       'crime_bank': crime_bank}
json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('banks', len(banks), '| jobs', len(jobs), '| slot machines', len(slots), dict(by_place), '| scratchcards', len(cards))
for c in cards: print(' ', c['name'], 'EV per card', c['expected_prize_per_card'], c['currency_of_prize'], 'return vs price', c['expected_return_vs_price'], 'win p', c['win_probability_any_prize'])
print('slot symbols', dict(cnt), 'positions', len(cp), 'EV/stake', rnd(0.33 * mean_sym, 3))
print('gambling const', g_const)
print('crime', crime_bank['crimeFineMultiplier'], crime_bank['crimePerPrisonHour'])
print('wrote', OUT)
