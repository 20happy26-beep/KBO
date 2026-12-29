#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KBO경영 - 더 레전드 v1.0.0 data builder -> kbo-legend-game/data/{teams,players}.json"""
import json, re, os, sys, math, hashlib, urllib.parse, urllib.request
from collections import defaultdict, OrderedDict
from concurrent.futures import ThreadPoolExecutor

KBO_DIR = '/workspace/tmp/kbo'
OUT_DIR = '/workspace/kbo-legend-game/data'
os.makedirs(OUT_DIR, exist_ok=True)
PHOTO_BASE = 'https://6ptotvmi5753.edge.naverncp.com/KBO_IMAGE/person/middle'
LEGEND_BASE = 'https://6ptotvmi5753.edge.naverncp.com/KBO_FILE/'

def to_num(s):
    s = (s or '').strip().replace(',', '')
    if s in ('', '-', '--'): return 0.0
    try: return float(s)
    except: return 0.0

def parse_ip(s):
    s = (s or '').strip()
    if not s: return 0.0
    if ' ' in s:
        parts = s.split(' ')
        try:
            whole = float(parts[0]); frac = parts[1] if len(parts) > 1 else '0'
            if '/' in frac:
                a, b = frac.split('/'); return whole + float(a) / float(b)
            return whole
        except: return 0.0
    try: return float(s)
    except: return 0.0

def clamp(v, lo, hi): return max(lo, min(hi, v))

# ---------- teams ----------
TEAMS = [
 dict(id='hanwha', name='한화 이글스', short='한화', en='HANWHA', kboCode='HH', color='#ff6a00', color2='#181c24', stadium='대전 한화생명볼파크', founded=1986,
      aliases=['한화','한화 이글스','빙그레','빙그레 이글스']),
 dict(id='kia', name='KIA 타이거즈', short='KIA', en='KIA', kboCode='HT', color='#e5122e', color2='#131419', stadium='광주-기아 챔피언스 필드', founded=1982,
      aliases=['KIA','KIA 타이거즈','해태','해태 타이거즈']),
 dict(id='samsung', name='삼성 라이온즈', short='삼성', en='SAMSUNG', kboCode='SS', color='#0b57c9', color2='#bfcbe4', stadium='대구 삼성라이온즈파크', founded=1982,
      aliases=['삼성','삼성 라이온즈']),
 dict(id='lg', name='LG 트윈스', short='LG', en='LG', kboCode='LG', color='#c8102e', color2='#1a1a1e', stadium='서울 잠실야구장', founded=1982,
      aliases=['LG','LG 트윈스','MBC','MBC 청룡']),
 dict(id='doosan', name='두산 베어스', short='두산', en='DOOSAN', kboCode='OB', color='#1a2150', color2='#e2231a', stadium='서울 잠실야구장', founded=1982,
      aliases=['두산','두산 베어스','OB','OB 베어스']),
 dict(id='ssg', name='SSG 랜더스', short='SSG', en='SSG', kboCode='SK', color='#cf0a2c', color2='#f3c14b', stadium='인천 SSG랜더스필드', founded=2000,
      aliases=['SK','SK 와이번스','SSG','SSG 랜더스']),
 dict(id='lotte', name='롯데 자이언츠', short='롯데', en='LOTTE', kboCode='LT', color='#0b2d5b', color2='#d5142f', stadium='부산 사직야구장', founded=1982,
      aliases=['롯데','롯데 자이언츠']),
 dict(id='nc', name='NC 다이노스', short='NC', en='NC', kboCode='NC', color='#315288', color2='#c9a86a', stadium='창원 NC파크', founded=2011,
      aliases=['NC','NC 다이노스']),
 dict(id='kt', name='KT 위즈', short='KT', en='KT', kboCode='KT', color='#111111', color2='#eb1c24', stadium='수원 KT위즈파크', founded=2013,
      aliases=['KT','KT 위즈']),
 dict(id='kiwoom', name='키움 히어로즈', short='키움', en='KIWOOM', kboCode='WO', color='#6b0f1a', color2='#c9a86a', stadium='서울 고척스카이돔', founded=2008,
      aliases=['키움','키움 히어로즈','넥센','넥센 히어로즈','히어로즈','우리','우리 히어로즈','현대','현대 유니콘스','쌍방울','태평양','삼미','청보']),
]
TEAM_BY_ID = {t['id']: t for t in TEAMS}
KBO_TEAM_TO_ID = {'HH':'hanwha','HT':'kia','SS':'samsung','LG':'lg','OB':'doosan','SK':'ssg','LT':'lotte','NC':'nc','KT':'kt','WO':'kiwoom'}
NAME_TO_ID = {
 '한화':'hanwha','빙그레':'hanwha','KIA':'kia','해태':'kia','삼성':'samsung','LG':'lg','MBC':'lg','두산':'doosan','OB':'doosan',
 'SK':'ssg','SSG':'ssg','롯데':'lotte','NC':'nc','KT':'kt','키움':'kiwoom','넥센':'kiwoom','히어로즈':'kiwoom','우리':'kiwoom',
 '현대':'kiwoom','쌍방울':'ssg','태평양':'kiwoom','삼미':'kiwoom','청보':'kiwoom',
}
def team_id_of(name):
    return NAME_TO_ID.get((name or '').strip(), None)

# ---------- sources ----------
db = json.load(open(f'{KBO_DIR}/db_2024_2026.json', encoding='utf-8'))
for _y in db:
    for _tc in db[_y]:
        for _r in db[_y][_tc]:
            if _r.get('kind') == 'P' and 'IP' not in _r: _r['IP'] = parse_ip(_r.get('IPs', ''))

runner = {}
for y in ['2024','2025','2026']:
    runner[y] = {}
    for tcode in ['SS','KT','HT','LG','OB','SK','LT','NC','HH','WO']:
        fn = f'{KBO_DIR}/cache/Runner_Basic_{y}_{tcode}_all_def.json'
        if os.path.exists(fn):
            for r in json.load(open(fn, encoding='utf-8')).get('rows', []):
                if len(r) > 6 and r[1]['pid']:
                    runner[y][r[1]['pid']] = {'SB': to_num(r[5]['t']), 'CS': to_num(r[6]['t'])}

LEG_RETIRE = json.load(open(f'{KBO_DIR}/legends_retire_parsed.json', encoding='utf-8'))
LEG_SEARCH = json.load(open(f'{KBO_DIR}/legend_search.json', encoding='utf-8'))
GG_WIN = json.load(open(f'{KBO_DIR}/gg_winners.json', encoding='utf-8'))
EXTRA_SEARCH = json.load(open(f'{KBO_DIR}/extra_search.json', encoding='utf-8'))

def parse_retire(fn):
    t = open(fn, encoding='utf-8').read()
    tabs = re.findall(r'<table[^>]*class="tData01[^"]*"[^>]*>.*?</table>', t, re.S)
    if not tabs: return None
    tb = tabs[0]
    ths = [re.sub(r'<[^>]+>', '', x).strip() for x in re.findall(r'<th[^>]*>(.*?)</th>', tb, re.S)]
    rows = []
    for tr in re.findall(r'<tr>(.*?)</tr>', tb, re.S)[1:]:
        cells = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', x)).strip() for x in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
        if cells: rows.append(cells)
    return {'ths': ths, 'seasons': [r for r in rows if r and r[0].isdigit()]}

EX_RETIRE = {}
for n in EXTRA_SEARCH:
    fn = f'{KBO_DIR}/retire2/{n}.html'
    if os.path.exists(fn):
        p = parse_retire(fn)
        if p and p['seasons']: EX_RETIRE[n] = p

# KBO player ids for retired pool
ALL_PID = {}
for n, lst in LEG_SEARCH.items():
    if n in LEG_RETIRE: ALL_PID[n] = str(lst[0]['P_ID']) if n not in ('김태균','이병규','이승엽','송진우','김동주','김기태','이상훈','정민태','박정태','전준호','김성한','심정수','박재홍','박경완','김시진','조계현','한대화','정근우','박진만','우즈','임창용','이강철') else None
# fix explicit ids
EXPLICIT_PID = {'선동열':'85672','최동원':'83540','이종범':'93607','이승엽':'95436','송진우':'89770','장효조':'83460','양준혁':'93410','구대성':'93715','이강철':'89620','장종훈':'87760','박철순':'82234','이만수':'82420','정민철':'92704','김태균':'71752','박용택':'72133','김용수':'85110','박재홍':'96362','정민태':'92301','이병규':'97109','김시진':'83412','임창용':'95657','김기태':'91803','박경완':'92809','백인천':'96480','김성한':'82612','조계현':'89670','이상훈':'93147','한대화':'83270','김동주':'98218','심정수':'94204','김재박':'82116','박정태':'91514','니퍼트':'61240','전준호':'91511','배영수':'70425','홍성흔':'99222','이순철':'85620','정근우':'75808','박진만':'96307','우즈':'98233'}
for n, pid in EXPLICIT_PID.items(): ALL_PID[n] = pid
for n, info in EXTRA_SEARCH.items():
    if info: ALL_PID.setdefault(n, info['pid'])

# ---------- Golden Glove parsed list ----------
GG_POS_LABELS = ['투수','포수','1루수','2루수','3루수','유격수','외야수','지명타자']
GG_LIST = []   # dict(year, name, teamName, posLabel)
for y, cells in GG_WIN.items():
    for label, cell in zip(GG_POS_LABELS, cells):
        toks = [t for t in cell.replace('(2026시즌 삼성)',' ').split() if t]
        # pair tokens: name team
        i = 0
        # some cells may hold multiple pairs (외야수)
        buf = []
        while i + 1 < len(toks):
            nm = toks[i]; tm = toks[i+1]
            buf.append((nm, tm)); i += 2
        for nm, tm in buf:
            GG_LIST.append({'year': int(y), 'name': nm, 'teamName': tm, 'posLabel': label})
GG_SET = set((g['year'], g['name'], g['posLabel']) for g in GG_LIST)
def is_gg(year, name, posLabel=None):
    if posLabel:
        return (int(year), name, posLabel) in GG_SET
    return any(g['year'] == int(year) and g['name'] == name for g in GG_LIST)

# ---------- ability formulas ----------
B_WEIGHT = {'con': 0.24, 'pwr': 0.22, 'eye': 0.14, 'spd': 0.10, 'fld': 0.10, 'clu': 0.20}
P_WEIGHT = {'vel': 0.18, 'ctl': 0.20, 'brk': 0.20, 'sta': 0.12, 'mov': 0.18, 'mnt': 0.12}
POS_ADJ_FLD = {'C': 6, 'SS': 5, 'CF': 4, '2B': 2, '3B': 2, 'RF': 0, 'LF': 0, '1B': -3, 'DH': -8, 'SP': 0, 'RP': 0}

def batter_stats(r):
    avg = r.get('AVG', 0) or 0; slg = r.get('SLG', 0) or 0
    obp = r.get('OBP', 0) or 0; pa = r.get('PA', 0) or 0; bb = r.get('BB', 0) or 0; so = r.get('SO', 0) or 0
    hr = r.get('HR', 0) or 0; rbi = r.get('RBI', 0) or 0; sb = r.get('SB', 0) or 0
    run = r.get('R', 0) or 0; g = max(1.0, r.get('G', 0) or 1)
    risp = to_num(r.get('RISP')) if isinstance(r.get('RISP'), str) else (r.get('RISP') or 0)
    if not slg and r.get('AB'): slg = (r.get('TB', 0) or 0) / max(1, r['AB'])
    if not obp: obp = r.get('OBP', 0) or (avg + 0.05 if avg else 0)
    if avg <= 0: avg = 0.220
    if slg <= 0: slg = avg * 1.3
    if obp <= 0: obp = avg + 0.05
    if pa <= 0: pa = max(1.0, (r.get('AB', 0) or 0) + bb)
    if not slg: slg = avg * 1.3
    con = clamp(round(35 + (avg - 0.200) / 0.150 * 60), 25, 99)
    pwr = clamp(round(32 + (slg - 0.300) / 0.350 * 55 + min(hr, 55) * 0.42), 25, 99)
    bb_pct = bb / pa * 100.0; so_pct = so / pa * 100.0
    eye = clamp(round(38 + bb_pct * 3.4 - so_pct * 0.85 + (obp - avg) * 130), 25, 99)
    sb96 = sb / g * 96.0
    if sb96 <= 1.5 and (r.get('3B', 0) or 0) == 0:
        spd = clamp(round(42 + (run / g * 96) * 0.20), 30, 62)
    else:
        spd = clamp(round(38 + min(sb96, 60) * 0.95 + (r.get('3B', 0) or 0) * 1.5 + (run / g * 96) * 0.12), 25, 99)
    clu_risp = risp if risp > 0.05 else avg
    clu = clamp(round(38 + (rbi / pa * 100) * 2.4 + (clu_risp - avg) * 70 + (hr / pa * 100) * 0.6), 25, 99)
    return {'con': con, 'pwr': pwr, 'eye': eye, 'spd': spd, 'fld': 55, 'clu': clu}

def pitcher_stats(r):
    era = r.get('ERA', 0) or 0; g = max(1.0, r.get('G', 0) or 1); ip = r.get('IP', 0) or 0
    if ip <= 0: ip = parse_ip(r.get('IPs', '')) or max(1.0, g * 2.0)
    h = r.get('H', 0) or 0; bb = r.get('BB', 0) or 0; hr = r.get('HR', 0) or 0; so = r.get('SO', 0) or 0
    whip = r.get('WHIP', 0) or ((h + bb) / ip if ip else 1.4)
    if whip <= 0: whip = 1.40
    if era <= 0: era = 4.5
    k9 = so / ip * 9.0; bb9 = bb / ip * 9.0; hr9 = hr / ip * 9.0
    ipg = ip / g
    sv = r.get('SV', 0) or 0; hld = r.get('HLD', 0) or 0; wpct = r.get('WPCT', 0) or 0
    w = r.get('W', 0) or 0
    is_relief = (ipg < 3.2) or (sv + hld >= 5 and ipg < 4.0)
    vel = clamp(round(30 + k9 * 4.0 + (10 if is_relief else 0) - bb9 * 1.5), 25, 99)
    ctl = clamp(round(95 - bb9 * 9.0 - (whip - 1.0) * 15), 25, 99)
    brk = clamp(round(105 - era * 11.0 - hr9 * 1.5), 25, 99)
    sta = clamp(round(28 + (ipg - 1.0) * 9.0 + min(ip, 190) / 190.0 * 26), 25, 99)
    mov = clamp(round(70 - (whip - 1.20) * 50 + (k9 - 8.0) * 3.0), 25, 99)
    mnt = clamp(round(48 + (sv + hld) * 0.85 + wpct * 20 + (8 if sv >= 20 else 0) + (8 if ip >= 150 else 0) + (8 if w >= 15 else 0)), 25, 99)
    return {'vel': vel, 'ctl': ctl, 'brk': brk, 'sta': sta, 'mov': mov, 'mnt': mnt}

def ovr_of(stats, role):
    w = B_WEIGHT if role == 'B' else P_WEIGHT
    return int(round(sum(stats[k] * w[k] for k in w)))

def apply_fld(stats, pos, g):
    stats['fld'] = clamp(round(56 + POS_ADJ_FLD.get(pos, 0) + min(g, 130) / 130.0 * 9 + (stats.get('spd', 50) - 50) * 0.12), 25, 99)

def tier_of(ovr):
    if ovr >= 90: return 5
    if ovr >= 85: return 4
    if ovr >= 80: return 3
    if ovr >= 72: return 2
    return 1

# ---------- photo check (cached, threaded) ----------
PHOTO_CACHE_FILE = f'{KBO_DIR}/photo_check.json'
PHOTO_CACHE = json.load(open(PHOTO_CACHE_FILE, encoding='utf-8')) if os.path.exists(PHOTO_CACHE_FILE) else {}
def photo_url(year, pid): return f'{PHOTO_BASE}/{year}/{pid}.jpg'
def head_ok(url):
    if url in PHOTO_CACHE: return PHOTO_CACHE[url]
    try:
        req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'Mozilla/5.0'})
        r = urllib.request.urlopen(req, timeout=12)
        ok = (getattr(r, 'status', 200) == 200)
    except Exception:
        ok = False
    return ok
def batch_check(urls):
    todo = [u for u in set(urls) if u and u not in PHOTO_CACHE]
    if not todo: return
    with ThreadPoolExecutor(max_workers=8) as ex:
        for u, ok in zip(todo, ex.map(head_ok, todo)):
            PHOTO_CACHE[u] = ok
    json.dump(PHOTO_CACHE, open(PHOTO_CACHE_FILE, 'w', encoding='utf-8'))

# ---------- cards ----------
CARDS = []
SEEN = set()
def add_card(c):
    if c['uid'] in SEEN: return False
    SEEN.add(c['uid']); CARDS.append(c); return True

def md5(s): return hashlib.md5(s.encode('utf-8')).hexdigest()[:6]

# =====================================================================
# A. Retired greats (1982~2026) — gg(★5) if GG winner that season else signature(★5)
# =====================================================================
GG_PAIRS = defaultdict(list)   # (year, name) -> list of posLabel
for g in GG_LIST: GG_PAIRS[(g['year'], g['name'])].append(g['posLabel'])

RETIRED = {}
# name -> {'ths':[...], 'seasons':[[...],...]}
for n, d in LEG_RETIRE.items(): RETIRED[n] = {'ths': d['ths'], 'seasons': d['seasons']}
for n, d in EX_RETIRE.items():
    if n not in RETIRED: RETIRED[n] = d

POS_HINT = {
 '김도영':'3B','소크라테스':'LF','서건창':'2B','로하스':'LF','강백호':'1B','장성우':'C','김민혁':'RF','오스틴':'1B','문보경':'3B',
 '홍창기':'RF','문성주':'LF','박동원':'C','데이비슨':'1B','박건우':'RF','권희동':'LF','박민우':'2B','에레디아':'RF','최정':'3B',
 '박성한':'SS','제러드':'RF','양의지':'C','김재환':'LF','허경민':'3B','라모스':'1B','양석환':'1B','레이예스':'LF','손호영':'3B',
 '나승엽':'1B','고승민':'2B','전준우':'LF','윤동희':'RF','구자욱':'RF','강민호':'C','송성문':'3B','도슨':'LF','김혜성':'2B',
 '페라자':'RF','채은성':'1B','노시환':'3B','안치홍':'2B','위즈덤':'1B','안현민':'LF','김현수':'LF','신민재':'2B','김주원':'SS',
 '류효승':'LF','안재석':'2B','케이브':'RF','박찬형':'1B','디아즈':'1B','김성윤':'LF','리베라토':'LF','문현빈':'2B','최형우':'DH',
 '김선빈':'2B','나성범':'LF','한준수':'C','하주석':'SS','아데를린':'1B','박재현':'LF','김호령':'CF','카스트로':'DH','김태군':'C',
 '김규성':'SS','류지혁':'2B','이재현':'SS','전병우':'3B','박승규':'LF','김도환':'C','김상수':'SS','오윤석':'2B','권동진':'1B',
 '한승택':'C','힐리어드':'1B','최원준':'CF','문정빈':'DH','이주헌':'C','강승호':'2B','박준순':'3B','박찬호':'SS','김민석':'LF',
 '정수빈':'CF','카메론':'RF','세베리노':'DH','윤준호':'C','조수행':'CF','조형우':'C','고명준':'1B','정준재':'2B','전의산':'DH',
 '이지영':'C','한유섬':'LF','손성빈':'C','한동희':'3B','전민재':'SS','황성빈':'CF','유강남':'C','장두성':'CF','김형준':'C',
 '블레인':'1B','김휘집':'3B','천재환':'CF','이우성':'RF','안중열':'C','최정원':'2B','허인서':'C','이도윤':'2B','심우준':'SS',
 '최인호':'CF','김태연':'DH','최재훈':'C','이원석':'LF','김건희':'C','히우라':'3B','권혁빈':'SS','박찬혁':'LF','추재현':'CF',
 '임병욱':'RF','김동헌':'C','김웅빈':'3B','박경수':'2B','유한준':'RF','박석민':'3B','테임즈':'1B','박병호':'1B','강정호':'SS',
 '이대호':'1B','김동수':'C','김성래':'1B','강기웅':'2B','이광은':'3B','류중일':'SS','홍현우':'3B','김응국':'LF','김재현':'LF',
 '박종호':'2B','안경현':'2B','김한수':'3B','장성호':'1B','나지완':'LF','박한이':'RF','이택근':'CF','이종욱':'CF','김강민':'CF',
 '손시헌':'SS','박기혁':'SS','홍세완':'SS','정수근':'CF','이범호':'3B','민병헌':'CF','브룸바':'DH',
 '이종범':'SS','이승엽':'1B','장효조':'RF','양준혁':'DH','장종훈':'SS','이만수':'C','김태균':'DH','박용택':'LF','박재홍':'CF',
 '이병규':'CF','김기태':'DH','박경완':'C','백인천':'1B','김성한':'3B','한대화':'3B','김동주':'3B','심정수':'RF','김재박':'SS',
 '박정태':'2B','전준호':'LF','홍성흔':'DH','이순철':'LF','정근우':'2B','박진만':'SS','우즈':'1B',
 '이대호':'1B','김동수':'C','김성래':'1B','강기웅':'2B','이광은':'3B','류중일':'SS','홍현우':'3B','김응국':'LF','김재현':'LF',
 '박종호':'2B','안경현':'2B','김한수':'3B','장성호':'1B','나지완':'LF','박한이':'RF','이택근':'CF','이종욱':'CF','김강민':'CF',
 '손시헌':'SS','박기혁':'SS','홍세완':'SS','정수근':'CF','이범호':'3B','강정호':'SS','민병헌':'CF','테임즈':'1B','로하스':'LF',
 '브룸바':'DH','유한준':'RF','박경수':'2B','박석민':'3B','김현수':'LF','박병호':'1B','최형우':'DH','양의지':'C','나성범':'LF',
 '손아섭':'RF','황재균':'3B','전준우':'LF',
}
POS_P_HINT = {'선동열':'SP','최동원':'SP','송진우':'SP','구대성':'RP','이강철':'SP','박철순':'SP','정민철':'SP','김용수':'RP',
 '정민태':'SP','김시진':'SP','임창용':'RP','조계현':'SP','이상훈':'SP','니퍼트':'SP','배영수':'SP','오승환':'RP','윤석민':'SP',
 '장원삼':'SP','손민한':'SP','이대진':'SP','정우람':'RP','조웅천':'RP','진필중':'RP','손승락':'RP','차우찬':'SP','송승준':'SP',
 '박명환':'SP','리오스':'SP'}

CARD_INDEX_BY_PLAYER = defaultdict(list)   # name -> list of card uids (retired pool)

def retired_season_rows(name):
    d = RETIRED[name]
    ths = d['ths']; kind = 'P' if 'ERA' in ths else 'H'
    out = []
    for r in d['seasons']:
        row = dict(zip(ths, r)); yr = int(row['연도']); tm = (row.get('팀명') or '').strip()
        fid = team_id_of(tm)
        if kind == 'H':
            rec = {'AVG': to_num(row.get('AVG')), 'G': to_num(row.get('G')), 'PA': to_num(row.get('PA')), 'AB': to_num(row.get('AB')),
                   'R': to_num(row.get('R')), 'H': to_num(row.get('H')), '2B': to_num(row.get('2B')), '3B': to_num(row.get('3B')),
                   'HR': to_num(row.get('HR')), 'TB': to_num(row.get('TB')), 'RBI': to_num(row.get('RBI')), 'SB': to_num(row.get('SB')),
                   'CS': to_num(row.get('CS')), 'BB': to_num(row.get('BB')), 'HBP': to_num(row.get('HBP')), 'SO': to_num(row.get('SO')),
                   'SLG': to_num(row.get('SLG')), 'OBP': to_num(row.get('OBP'))}
            if rec['PA'] < 50 and rec['G'] < 20: continue
            slg = rec['SLG'] or (rec['TB'] / rec['AB'] if rec['AB'] else rec['AVG'] * 1.3)
            rec['SLG'] = slg
            rec['OPS'] = slg + rec['OBP']
            score = slg * 100 + rec['OBP'] * 100 + rec['HR'] * 0.8 + rec['AVG'] * 60 + rec['SB'] * 0.15
            out.append(dict(year=yr, teamName=tm, fid=fid, kind='H', rec=rec, score=score, ip=0))
        else:
            rec = {'ERA': to_num(row.get('ERA')), 'G': to_num(row.get('G')), 'W': to_num(row.get('W')), 'L': to_num(row.get('L')),
                   'SV': to_num(row.get('SV')), 'HLD': to_num(row.get('HLD')), 'WPCT': to_num(row.get('WPCT')), 'IPs': row.get('IP', '0'),
                   'IP': parse_ip(row.get('IP', '0')), 'H': to_num(row.get('H')), 'HR': to_num(row.get('HR')), 'BB': to_num(row.get('BB')),
                   'HBP': to_num(row.get('HBP')), 'SO': to_num(row.get('SO')), 'R': to_num(row.get('R')), 'ER': to_num(row.get('ER')),
                   'WHIP': to_num(row.get('WHIP'))}
            if rec['IP'] < 25 and rec['SV'] < 12: continue
            score = 200 - rec['ERA'] * 28 + rec['W'] * 2.0 + rec['SV'] * 0.9 + rec['IP'] * 0.08
            out.append(dict(year=yr, teamName=tm, fid=fid, kind='P', rec=rec, score=score, ip=rec['IP']))
    return out

def make_retired_card(name, it):
    yr = it['year']; fid = it['fid']; kind = it['kind']; rec = it['rec']
    if not fid: return None
    if kind == 'H':
        st = batter_stats(rec); pos = POS_HINT.get(name, 'DH'); role = 'B'
        apply_fld(st, pos, rec.get('G', 100)); ovr = ovr_of(st, role)
        note = f"{yr}시즌 타율 {rec['AVG']:.3f} · {int(rec['HR'])}홈런 · {int(rec['RBI'])}타점"
    else:
        st = pitcher_stats(rec); pos = POS_P_HINT.get(name, 'SP'); role = 'P'
        if (rec.get('SV', 0) or 0) >= 15 and (rec.get('IP', 0) or 0) < 120: pos = 'RP'
        ovr = ovr_of(st, role)
        note = f"{yr}시즌 ERA {rec['ERA']:.2f} · {int(rec['W'])}승 {int(rec['SV'])}세이브 · {rec['IPs']}이닝"
    ggpos = GG_PAIRS.get((yr, name))
    ctype = 'gg' if ggpos else 'signature'
    desc = ('골든글러브 수상 시즌 · ' if ggpos else '커리어 하이라이트 시즌 · ') + note
    pid = ALL_PID.get(name, '')
    uid = f"{ctype}-{fid}-{yr}-{md5(name)}"
    card = dict(uid=uid, name=name, teamId=fid, teamName=TEAM_BY_ID[fid]['name'], year=yr, pos=pos, role=role,
                cardType=ctype, star=5, ovr=ovr, stats=st, kboId=str(pid if ctype == 'gg' else ''), photo='', photoType='fallback',
                desc=desc, note=note)
    return card

RETIRED_COUNT = 0
for name in RETIRED:
    rows = retired_season_rows(name)
    if not rows: continue
    # 1) all GG-winning seasons (max 4 by score)
    ggs = [it for it in rows if (it['year'], name) in GG_PAIRS]
    ggs.sort(key=lambda x: -x['score'])
    picked = ggs[:4]
    picked_keys = set((it['year'], it['teamName']) for it in picked)
    # 2) best season per franchise (for team representative needs) — include if room
    per_franchise = {}
    for it in rows:
        k = it['fid']
        if k and (k not in per_franchise or it['score'] > per_franchise[k]['score']):
            per_franchise[k] = it
    for k, it in per_franchise.items():
        if (it['year'], it['teamName']) not in picked_keys:
            picked.append(it); picked_keys.add((it['year'], it['teamName']))
    # 3) overall peak if not included
    top = max(rows, key=lambda x: x['score'])
    if (top['year'], top['teamName']) not in picked_keys:
        picked.append(top); picked_keys.add((top['year'], top['teamName']))
    picked = picked[:8]
    for it in picked:
        c = make_retired_card(name, it)
        if c and add_card(c):
            CARD_INDEX_BY_PLAYER[name].append(c['uid']); RETIRED_COUNT += 1

print('retired pool cards', RETIRED_COUNT, 'players', len(RETIRED))

# =====================================================================
# B. Stat rows for 2024-2026 (db) + classic lists (2002-2023)
# =====================================================================
def db_year_rows(year):
    """list of (tcode, rec, fid)"""
    out = []
    for tcode, recs in db[str(year)].items():
        fid = KBO_TEAM_TO_ID[tcode]
        for r in recs:
            rr = dict(r)
            if rr['kind'] == 'P' and 'IP' not in rr:
                rr['IP'] = parse_ip(rr.get('IPs', ''))
            if rr['kind'] == 'H':
                rd = runner.get(str(year), {}).get(rr['pid'])
                if rd: rr['SB'] = rd['SB']; rr['CS'] = rd['CS']
            out.append((tcode, rr, fid, year))
    return out

def classic_rows(year):
    fn = f'{KBO_DIR}/classic_merged_{year}.json'
    if os.path.exists(fn):
        return json.load(open(fn, encoding='utf-8'))
    return []

def build_classic_merged(year):
    out = []
    cache = f'{KBO_DIR}/cache'
    def rows(kind, pg, sort):
        s = sort or 'def'
        p = f'{cache}/{kind}_{pg}_{year}_all_all_{s}.json'
        return json.load(open(p, encoding='utf-8')).get('rows', []) if os.path.exists(p) else []
    h2 = {}
    for sort in [None, 'HR_CN']:
        for r in rows('HitterBasic', 'Basic2', sort):
            if len(r) >= 15 and r[1]['pid']:
                h2[r[1]['pid']] = r
    seenH = {}
    for sort in [None, 'HR_CN']:
        for r in rows('HitterBasic', 'Basic1', sort):
            if len(r) < 16 or not r[1]['pid']: continue
            pid = r[1]['pid']
            if pid in seenH: continue
            rr = {'pid': pid, 'kind': 'H', 'name': r[1]['t'], 'teamName': r[2]['t'], 'fid': team_id_of(r[2]['t']),
                  'AVG': to_num(r[3]['t']), 'G': to_num(r[4]['t']), 'PA': to_num(r[5]['t']), 'AB': to_num(r[6]['t']),
                  'R': to_num(r[7]['t']), 'H': to_num(r[8]['t']), '2B': to_num(r[9]['t']), '3B': to_num(r[10]['t']),
                  'HR': to_num(r[11]['t']), 'TB': to_num(r[12]['t']), 'RBI': to_num(r[13]['t']), 'SAC': to_num(r[14]['t']), 'SF': to_num(r[15]['t'])}
            b2 = h2.get(pid)
            if b2:
                rr.update({'BB': to_num(b2[4]['t']), 'IBB': to_num(b2[5]['t']), 'HBP': to_num(b2[6]['t']), 'SO': to_num(b2[7]['t']),
                           'GDP': to_num(b2[8]['t']), 'SLG': to_num(b2[9]['t']), 'OBP': to_num(b2[10]['t']), 'OPS': to_num(b2[11]['t']),
                           'RISP': b2[13]['t'] if len(b2) > 13 else ''})
            seenH[pid] = rr; out.append(rr)
    seenP = {}
    for sort in [None, 'SV_CN']:
        for r in rows('PitcherBasic', 'Basic1', sort):
            if len(r) < 19 or not r[1]['pid']: continue
            pid = r[1]['pid']
            if pid in seenP: continue
            rr = {'pid': pid, 'kind': 'P', 'name': r[1]['t'], 'teamName': r[2]['t'], 'fid': team_id_of(r[2]['t']),
                  'ERA': to_num(r[3]['t']), 'G': to_num(r[4]['t']), 'W': to_num(r[5]['t']), 'L': to_num(r[6]['t']),
                  'SV': to_num(r[7]['t']), 'HLD': to_num(r[8]['t']), 'WPCT': to_num(r[9]['t']), 'IPs': r[10]['t'], 'IP': parse_ip(r[10]['t']),
                  'H': to_num(r[11]['t']), 'HR': to_num(r[12]['t']), 'BB': to_num(r[13]['t']), 'HBP': to_num(r[14]['t']),
                  'SO': to_num(r[15]['t']), 'R': to_num(r[16]['t']), 'ER': to_num(r[17]['t']), 'WHIP': to_num(r[18]['t'])}
            seenP[pid] = rr; out.append(rr)
    json.dump(out, open(fn, 'w', encoding='utf-8'), ensure_ascii=False)
    return out

CL_ROWS = {}
for y in range(2002, 2024):
    CL_ROWS[y] = build_classic_merged(y)

# lookup: (year, name) -> row  (db for 2024-2026)
LOOK = {}
for y in [2024, 2025, 2026]:
    for tcode, rr, fid, yr in db_year_rows(y):
        rr = dict(rr); rr['fid'] = fid; rr['teamName'] = TEAM_BY_ID[fid]['short'] if False else None
        LOOK[(y, rr['name'])] = rr
for y, rows in CL_ROWS.items():
    for rr in rows:
        LOOK[(y, rr['name'])] = rr

# =====================================================================
# C. 2026 live roster (19 per team: 9 batters + 2 bench + 5 SP + 3 RP)
# =====================================================================
POS_2026 = {
 '삼성': {
   'C':'강민호','1B':'디아즈','2B':'류지혁','3B':'전병우','SS':'이재현','LF':'김성윤','CF':'김지찬','RF':'구자욱','DH':'최형우',
   'bench':[('박승규','LF'),('김도환','C')]},
 'KT': {
   'C':'장성우','1B':'힐리어드','2B':'오윤석','3B':'허경민','SS':'김상수','LF':'안현민','CF':'최원준','RF':'김민혁','DH':'김현수',
   'bench':[('한승택','C'),('권동진','1B')]},
 'KIA': {
   'C':'한준수','1B':'아데를린','2B':'김선빈','3B':'김도영','SS':'하주석','LF':'박재현','CF':'김호령','RF':'나성범','DH':'카스트로',
   'bench':[('김태군','C'),('김규성','SS')]},
 'LG': {
   'C':'박동원','1B':'오스틴','2B':'신민재','3B':'문보경','SS':'오지환','LF':'송찬의','CF':'박해민','RF':'홍창기','DH':'문정빈',
   'bench':[('이주헌','C'),('문성주','LF')]},
 '두산': {
   'C':'양의지','1B':'양석환','2B':'강승호','3B':'박준순','SS':'박찬호','LF':'김민석','CF':'정수빈','RF':'카메론','DH':'세베리노',
   'bench':[('윤준호','C'),('조수행','CF')]},
 'SSG': {
   'C':'조형우','1B':'고명준','2B':'정준재','3B':'최정','SS':'박성한','LF':'김재환','CF':'최지훈','RF':'에레디아','DH':'전의산',
   'bench':[('이지영','C'),('한유섬','LF')]},
 '롯데': {
   'C':'손성빈','1B':'나승엽','2B':'고승민','3B':'한동희','SS':'전민재','LF':'레이예스','CF':'황성빈','RF':'윤동희','DH':'전준우',
   'bench':[('유강남','C'),('장두성','CF')]},
 'NC': {
   'C':'김형준','1B':'블레인','2B':'박민우','3B':'김휘집','SS':'김주원','LF':'박건우','CF':'천재환','RF':'이우성','DH':'권희동',
   'bench':[('안중열','C'),('최정원','2B')]},
 '한화': {
   'C':'허인서','1B':'강백호','2B':'이도윤','3B':'노시환','SS':'심우준','LF':'문현빈','CF':'최인호','RF':'페라자','DH':'김태연',
   'bench':[('최재훈','C'),('이원석','LF')]},
 '키움': {
   'C':'김건희','1B':'데이비슨','2B':'서건창','3B':'히우라','SS':'권혁빈','LF':'박찬혁','CF':'추재현','RF':'임병욱','DH':'안치홍',
   'bench':[('김동헌','C'),('김웅빈','3B')]},
}
TCODE_BY_ID = {v: k for k, v in KBO_TEAM_TO_ID.items()}
SHORT_BY_TCODE = {'SS':'삼성','KT':'KT','HT':'KIA','LG':'LG','OB':'두산','SK':'SSG','LT':'롯데','NC':'NC','HH':'한화','WO':'키움'}

Y2026 = {}
for tcode, recs in db['2026'].items():
    for _r in recs:
        if _r['kind'] == 'P' and 'IP' not in _r: _r['IP'] = parse_ip(_r.get('IPs', ''))
    for r in recs: Y2026[(tcode, r['name'])] = r
    Y2026[(tcode, '__listH__')] = [r for r in recs if r['kind'] == 'H']
    Y2026[(tcode, '__listP__')] = [r for r in recs if r['kind'] == 'P']

def select_pitchers_2026(tcode):
    ps = sorted(Y2026[(tcode, '__listP__')], key=lambda x: -x.get('IP', 0))
    cand = [p for p in ps if p.get('IP', 0) >= 25 or p.get('SV', 0) >= 10][:12]
    # top 5 by IP as SP; closers/HLD as RP
    by_ip = sorted(cand, key=lambda x: -x.get('IP', 0))
    sel = []
    for p in by_ip[:5]:
        sel.append((p, 'SP'))
    rest = [p for p in cand if p not in [x[0] for x in sel]]
    rest.sort(key=lambda x: -(x.get('SV', 0) * 2 + x.get('HLD', 0) + x.get('G', 0) * 0.05))
    for p in rest[:3]:
        sel.append((p, 'RP'))
    return sel

LIVE_2026_ADDED = 0
for tcode in ['SS','KT','HT','LG','OB','SK','LT','NC','HH','WO']:
    fid = KBO_TEAM_TO_ID[tcode]; t = TEAM_BY_ID[fid]; short = SHORT_BY_TCODE[tcode]
    cfg = POS_2026[short]
    picks = []
    for pos in ['C','1B','2B','3B','SS','LF','CF','RF','DH']:
        picks.append((cfg[pos], pos, 'B'))
    for nm, pos in cfg['bench']:
        picks.append((nm, pos, 'B'))
    for p, pos in select_pitchers_2026(tcode):
        picks.append((p['name'], pos, 'P'))
    for nm, pos, role in picks:
        r = Y2026.get((tcode, nm))
        if not r:
            print('MISSING 2026', short, nm); continue
        if role == 'B':
            st = batter_stats(r); posn = pos; apply_fld(st, posn, r.get('G', 100)); ovr = ovr_of(st, 'B')
        else:
            st = pitcher_stats(r); posn = pos; ovr = ovr_of(st, 'P')
        c = dict(uid=f"live-{fid}-2026-{r['pid']}", name=nm, teamId=fid, teamName=t['name'], year=2026, pos=posn, role=role,
                 cardType='live', star=tier_of(ovr), ovr=ovr, stats=st, kboId=str(r['pid']), photo='', photoType='season',
                 desc=f"2026시즌", note='')
        if add_card(c): LIVE_2026_ADDED += 1
print('live 2026 cards', LIVE_2026_ADDED)

# =====================================================================
# D. 2024 / 2025 season live cards (top 6 batters + 3 pitchers per team)
# =====================================================================
POS_FALLBACK = {'C': 'C', 'IF': '2B', 'OF': 'LF'}
LIVE_PAST_ADDED = 0
for yr in [2024, 2025]:
    for tcode in ['SS','KT','HT','LG','OB','SK','LT','NC','HH','WO']:
        fid = KBO_TEAM_TO_ID[tcode]; t = TEAM_BY_ID[fid]
        recs = db[str(yr)][tcode]
        hs = [r for r in recs if r['kind'] == 'H' and r.get('PA', 0) >= 100]
        hs.sort(key=lambda x: -(x.get('OPS', 0) or (x.get('AVG', 0) + (x.get('SLG', 0) or 0))))
        ps = [r for r in recs if r['kind'] == 'P']
        ps_ip = sorted([p for p in ps if p.get('IP', 0) >= 80], key=lambda x: -x.get('IP', 0))[:2]
        ps_sv = sorted([p for p in ps if (p.get('SV', 0) >= 15 or p.get('HLD', 0) >= 15) and p not in ps_ip], key=lambda x: -(x.get('SV', 0) * 2 + x.get('HLD', 0)))[:2]
        pp = []
        for p in ps_ip + ps_sv:
            if p not in pp: pp.append(p)
        pp = pp[:3]
        picked_n = 0; used = set()
        for r in hs:
            if r['name'] in used: continue
            pos = POS_HINT.get(r['name']) or POS_FALLBACK.get(r.get('posGroup'), 'LF')
            st = batter_stats(r); apply_fld(st, pos, r.get('G', 100)); ovr = ovr_of(st, 'B')
            if ovr < 66: continue
            c = dict(uid=f"live-{fid}-{yr}-{r['pid']}", name=r['name'], teamId=fid, teamName=t['name'], year=yr, pos=pos, role='B',
                     cardType='live', star=tier_of(ovr), ovr=ovr, stats=st, kboId=str(r['pid']), photo='', photoType='season',
                     desc=f"{yr}시즌", note=f"타율 {r['AVG']:.3f} · {int(r['HR'])}홈런 · {int(r['RBI'])}타점")
            if add_card(c): LIVE_PAST_ADDED += 1; picked_n += 1; used.add(r['name'])
            if picked_n >= 6: break
        for p in pp:
            if p['name'] in used: continue
            pos = 'SP' if p in ps_ip else 'RP'
            st = pitcher_stats(p); ovr = ovr_of(st, 'P')
            c = dict(uid=f"live-{fid}-{yr}-{p['pid']}", name=p['name'], teamId=fid, teamName=t['name'], year=yr, pos=pos, role='P',
                     cardType='live', star=tier_of(ovr), ovr=ovr, stats=st, kboId=str(p['pid']), photo='', photoType='season',
                     desc=f"{yr}시즌", note=f"ERA {p['ERA']:.2f} · {int(p['W'])}승 {int(p['SV'])}세이브 · {p['IPs']}이닝")
            if add_card(c): LIVE_PAST_ADDED += 1; used.add(p['name'])
print('live 2024/2025 cards', LIVE_PAST_ADDED)

# =====================================================================
# E. impact ★4 / signature ★5 (2026)
# =====================================================================
IMPACT_2026 = [
 ('삼성','디아즈','1B','2026시즌 .305 26홈런 129타점 — 삼성의 중심 타선 외국인 거포'),
 ('KT','힐리어드','1B','2026시즌 44홈런 139타점 — KT 외국인 타자의 압도적 장타력'),
 ('KIA','카스트로','LF','2026시즌 .327 21홈런 — KIA 외야수 외국인 타자'),
 ('LG','오스틴','1B','2026시즌 .331 41홈런 127타점 — LG의 해결사'),
 ('두산','카메론','RF','2026시즌 .287 9홈런 43타점 — 두산 외야수 외국인 타자'),
 ('SSG','에레디아','RF','2026시즌 .283 18홈런 98타점 — SSG 외야수 외국인 타자'),
 ('롯데','레이예스','LF','2026시즌 .363 18홈런 109타점 — 롯데 타격기계'),
 ('한화','페라자','RF','2026시즌 .289 20홈런 68타점 — 한화 외야수 외국인 타자'),
 ('키움','데이비슨','1B','2026시즌 .297 28홈런 89타점 — 키움의 장거리 포격수'),
 ('삼성','페덱','SP','2026시즌 ERA 2.95 7승 — 삼성 외국인 에이스'),
 ('NC','라일리','SP','2026시즌 ERA 2.69 8승 133⅔이닝 — NC 외국인 선발'),
 ('KIA','올러','SP','2026시즌 ERA 3.13 11승 178이닝 — KIA 선발진의 기둥'),
]
IMPACT_ADDED = 0
for short, nm, pos, desc in IMPACT_2026:
    tcode = [k for k, v in SHORT_BY_TCODE.items() if v == short][0]
    r = Y2026.get((tcode, nm))
    if not r: print('MISSING impact', short, nm); continue
    fid = KBO_TEAM_TO_ID[tcode]; t = TEAM_BY_ID[fid]
    role = 'P' if r['kind'] == 'P' else 'B'
    if role == 'B':
        st = batter_stats(r); apply_fld(st, pos, r.get('G', 100))
    else:
        st = pitcher_stats(r)
    ovr = ovr_of(st, role)
    c = dict(uid=f"impact-{fid}-2026-{r['pid']}", name=nm, teamId=fid, teamName=t['name'], year=2026, pos=pos, role=role,
             cardType='impact', star=4, ovr=ovr, stats=st, kboId=str(r['pid']), photo='', photoType='season', desc=desc, note='')
    if add_card(c): IMPACT_ADDED += 1

SIGNATURE_2026 = [
 ('삼성','구자욱','RF','2026시즌 타율 .371 15홈런 102타점 — 삼성 라이온즈의 얼굴'),
 ('KT','소형준','SP','2026시즌 10승 131⅓이닝 ERA 3.15 — KT 토종 에이스'),
 ('KIA','김도영','3B','2026시즌 .308 45홈런 118타점 — 호랑이 군단의 슈퍼스타'),
 ('LG','오지환','SS','LG 트윈스 주장 — 서울 라이온스의 수호신'),
 ('두산','양의지','C','두산 최고의 안방마님 — 2026시즌 23홈런'),
 ('SSG','최정','3B','KBO 통산 홈런 1위 — 랜더스의 살아있는 전설'),
 ('롯데','한동희','3B','2026시즌 .306 25홈런 81타점 — 롯데의 미래'),
 ('NC','박민우','2B','2026시즌 .320 7홈런 72타점 — NC 공격의 물꼬'),
 ('한화','노시환','3B','2026시즌 29홈런 96타점 — 독수리 거포'),
 ('한화','강백호','1B','2026시즌 34홈런 118타점 — 한화의 해결사'),
 ('키움','안우진','SP','2026시즌 112이닝 ERA 3.54 — 키움의 토종 에이스'),
 ('두산','곽빈','SP','2026시즌 ERA 2.24 11승 161이닝 — 골든글러브 투수'),
]
SIG_ADDED = 0
for short, nm, pos, desc in SIGNATURE_2026:
    tcode = [k for k, v in SHORT_BY_TCODE.items() if v == short][0]
    r = Y2026.get((tcode, nm))
    if not r: print('MISSING signature', short, nm); continue
    fid = KBO_TEAM_TO_ID[tcode]; t = TEAM_BY_ID[fid]
    role = 'P' if r['kind'] == 'P' else 'B'
    if role == 'B':
        st = batter_stats(r); apply_fld(st, pos, r.get('G', 100))
    else:
        st = pitcher_stats(r)
    ovr = ovr_of(st, role)
    c = dict(uid=f"signature-{fid}-2026-{r['pid']}", name=nm, teamId=fid, teamName=t['name'], year=2026, pos=pos, role=role,
             cardType='signature', star=5, ovr=ovr, stats=st, kboId=str(r['pid']), photo='', photoType='season', desc=desc, note='')
    if add_card(c): SIG_ADDED += 1

# =====================================================================
# F. GG ★5 for 2024~2026 winners + classic (2002~2023) GG winners from data
# =====================================================================
GG_POS_TO_POS = {'투수': None, '포수': 'C', '1루수': '1B', '2루수': '2B', '3루수': '3B', '유격수': 'SS', '외야수': None, '지명타자': 'DH'}
GG_ADDED = 0
for g in GG_LIST:
    yr = g['year']; nm = g['name']
    if yr < 2002: continue
    if yr >= 2024 and yr <= 2026:
        tcode = [k for k, v in SHORT_BY_TCODE.items() if v == g['teamName'] or TEAM_BY_ID.get(KBO_TEAM_TO_ID.get(k, ''), {}).get('short') == g['teamName']]
    # find row in LOOK (year, name) from db or classic lists
    r = LOOK.get((yr, nm))
    if not r:
        # try retired data
        continue
    role = r.get('kind')
    fid = r.get('fid') or team_id_of(r.get('teamName'))
    if not fid: continue
    if role == 'P':
        pos = 'SP'
        if g['posLabel'] == '투수':
            if (r.get('SV', 0) or 0) >= 20: pos = 'RP'
        st = pitcher_stats(r); ovr = ovr_of(st, 'P')
    else:
        pos = POS_HINT.get(nm) or GG_POS_TO_POS.get(g['posLabel']) or POS_FALLBACK.get(r.get('posGroup'), 'CF')
        if g['posLabel'] == '외야수' and pos not in ('LF','CF','RF'): pos = 'CF'
        st = batter_stats(r); apply_fld(st, pos, r.get('G', 100)); ovr = ovr_of(st, 'B')
    team = TEAM_BY_ID[fid]
    pid = str(r.get('pid', ''))
    uid = f"gg-{fid}-{yr}-{pid or md5(nm)}"
    desc = f"{yr} KBO 골든글러브 {g['posLabel']} 부문 수상"
    c = dict(uid=uid, name=nm, teamId=fid, teamName=team['name'], year=yr, pos=pos, role=role,
             cardType='gg', star=5, ovr=ovr, stats=st, kboId=pid, photo='', photoType='season', desc=desc, note='')
    if add_card(c): GG_ADDED += 1
print('gg cards (2024-2026 + classic from lists)', GG_ADDED)

# =====================================================================
# G. All-Star ★5 (All-Star Game MVP seasons)
# =====================================================================
AS_MVP = {  # year -> (name, teamName from KBO page)
 2026: ('허인서','한화'), 2025: ('박동원','LG'), 2024: ('최형우','KIA'), 2023: ('채은성','한화'), 2022: ('정은원','한화'),
 2019: ('한유섬','SK'), 2018: ('김하성','넥센'), 2017: ('최정','SK'), 2016: ('민병헌','두산'), 2015: ('강민호','롯데'),
 2014: ('박병호','넥센'), 2013: ('전준우','롯데'), 2012: ('황재균','롯데'), 2011: ('이병규','LG'), 2010: ('홍성흔','롯데'),
 2009: ('안치홍','KIA'), 2008: ('이대호','롯데'), 2006: ('홍성흔','두산'), 2003: ('이종범','KIA'), 2002: ('박재홍','현대'),
}
AS_ADDED = 0
AS_TOPICS = {2026:'올스타전 MVP · 5타수 4안타', 2025:'올스타전 MVP · 4타수 3안타(1홈런)', 2024:'올스타전 MVP · 4타수 3안타(1홈런)',
 2023:'올스타전 MVP · 3타수 2안타(1홈런)', 2022:'올스타전 MVP · 2타수 2안타(1홈런)', 2019:'올스타전 MVP · 5타수 4안타',
 2018:'올스타전 MVP · 3타수 2안타(2홈런)', 2017:'올스타전 MVP · 3타수 2안타(2홈런)', 2016:'올스타전 MVP · 3타수 3안타(2홈런)',
 2015:'올스타전 MVP · 3타수 2안타(1홈런)', 2014:'올스타전 MVP · 4타수 3안타(2홈런)', 2013:'올스타전 MVP · 4타수 3안타(1홈런)',
 2012:'올스타전 MVP · 3타수 2안타', 2011:'올스타전 MVP · 4타수 2안타', 2010:'올스타전 MVP · 5타수 4안타(2홈런)',
 2009:'올스타전 MVP · 3타수 1안타(1홈런)', 2008:'올스타전 MVP · 5타수 4안타(1홈런)', 2006:'올스타전 MVP · 3타수 3안타(1홈런)',
 2003:'올스타전 MVP · 4타수 2안타', 2002:'올스타전 MVP · 2타수 1안타'}
for yr, (nm, tm) in AS_MVP.items():
    r = LOOK.get((yr, nm))
    if not r:
        print('MISSING allstar', yr, nm); continue
    role = r.get('kind'); fid = r.get('fid') or team_id_of(tm) or team_id_of(r.get('teamName'))
    if not fid: continue
    if role == 'P':
        pos = 'SP'; st = pitcher_stats(r); ovr = ovr_of(st, 'P')
    else:
        pos = POS_HINT.get(nm) or POS_FALLBACK.get(r.get('posGroup'), 'LF')
        st = batter_stats(r); apply_fld(st, pos, r.get('G', 100)); ovr = ovr_of(st, 'B')
    team = TEAM_BY_ID[fid]; pid = str(r.get('pid', ''))
    c = dict(uid=f"allstar-{fid}-{yr}-{pid or md5(nm)}", name=nm, teamId=fid, teamName=team['name'], year=yr, pos=pos, role=role,
             cardType='allstar', star=5, ovr=ovr, stats=st, kboId=pid, photo='', photoType='season',
             desc=f"{yr} KBO 올스타전 — {AS_TOPICS.get(yr, '올스타전 MVP')}", note='')
    if add_card(c): AS_ADDED += 1
print('allstar cards', AS_ADDED)

# =====================================================================
# H. National team ★5 (verified tournament rosters)
# =====================================================================
NATIONAL = []
# (year, tournament note, [names...])
R2000 = ['구대성','이승엽','박재홍','김동주','송진우','정민태','홍성흔','이병규','박진만','박경완','임창용']
R2008 = ['류현진','김광현','이승엽','이대호','김현수','강민호','정근우','박진만','진갑용','봉중근','윤석민','오승환','한기주','장원삼','정대현','송승준','권혁','임태훈','김동주','고영민','김민재','이용규','이택근','이진영','이종욱']
R2009 = ['김태균','이대호','박경완','강민호','최정','이범호','정근우','고영민','박기혁','이용규','이택근','이진영','이종욱','김현수','손민한','이재우','임창용','장원삼','오승환','정현욱','이승호','정대현','윤석민','김광현','임태훈','봉중근','류현진']
R2015 = ['이대호','김현수','박병호','손아섭','정근우','김상수','허경민','황재균','오재원','김재호','이용규','나성범','민병헌','양의지','강민호','이대은','이태양','우규민','차우찬','장원준','김광현','정대현','조상우','임창민','이현승','심창민','정우람','조무근']
R2022 = ['고우석','정우영','박영현','원태인','나균안','박세웅','곽빈','문동주','이의리','최지민','구창모','김동헌','김형준','박성한','김혜성','문보경','강백호','김주원','김지찬','노시환','최지훈','이정후','최원준']
R2024 = ['정해영','유영찬','임찬규','곽빈','김택연','이영하','고영표','박영현','소형준','조병현','김서현','최지민','곽도규','최승용','박동원','김형준','김도영','문보경','신민재','박성한','나승엽','김휘집','김주원','송성문','최원준','홍창기','이주형','윤동희']
NAT_SET = set()
NAT_ADDED = 0
def add_national(year, note, names, priority_names):
    global NAT_ADDED
    for nm in names:
        if nm not in priority_names: continue
        if (year, nm) in NAT_SET: continue
        # find stats: that year via LOOK else retired data
        r = LOOK.get((year, nm))
        fid = None; pid = ''
        if r:
            fid = r.get('fid') or team_id_of(r.get('teamName')); pid = str(r.get('pid', ''))
            role = r.get('kind'); posGroup = r.get('posGroup')
            rec = r
        else:
            # retired data for that year
            rows = retired_season_rows(nm) if nm in RETIRED else []
            hit = [it for it in rows if it['year'] == year]
            if hit:
                it = hit[0]; fid = it['fid']; role = it['kind']; rec = it['rec']; posGroup = None; pid = ALL_PID.get(nm, '')
            else:
                continue
        if not fid: continue
        if role == 'P':
            pos = 'RP' if (rec.get('SV', 0) or 0) >= 15 and (rec.get('IP', 0) or 0) < 100 else 'SP'
            st = pitcher_stats(rec); ovr = ovr_of(st, 'P')
        else:
            pos = POS_HINT.get(nm) or POS_FALLBACK.get(posGroup, 'LF')
            st = batter_stats(rec); apply_fld(st, pos, rec.get('G', 100)); ovr = ovr_of(st, 'B')
        team = TEAM_BY_ID[fid]
        c = dict(uid=f"national-{fid}-{year}-{pid or md5(nm)}", name=nm, teamId=fid, teamName=team['name'], year=year, pos=pos, role=role,
                 cardType='national', star=5, ovr=ovr, stats=st, kboId=pid, photo='', photoType='season',
                 desc=note, note=note)
        if add_card(c): NAT_ADDED += 1; NAT_SET.add((year, nm))

PRIO = {'구대성','이승엽','박재홍','정민태','홍성흔','이병규','박경완','류현진','김광현','이대호','김현수','강민호','정근우',
 '봉중근','윤석민','오승환','이택근','김태균','최정','이범호','박병호','나성범','손아섭','양의지','김상수','차우찬','조상우',
 '정우람','문동주','노시환','김혜성','이정후','강백호','박영현','원태인','박성한','최지훈','곽빈','김형준','김주원','구창모',
 '이의리','최지민','문보경','고우석','김도영','박동원','신민재','김택연','이영하','고영표','소형준','조병현','김서현','송성문',
 '홍창기','윤동희','김휘집','나승엽'}
add_national(2000, '2000 시드니 올림픽 동메달', R2000, PRIO)
add_national(2008, '2008 베이징 올림픽 금메달', R2008, PRIO)
add_national(2009, '2009 WBC 준우승', R2009, PRIO)
add_national(2015, '2015 WBSC 프리미어12 우승', R2015, PRIO)
add_national(2022, '2022 항저우 아시안게임 금메달', R2022, PRIO)
add_national(2024, '2024 WBSC 프리미어12 대표팀', R2024, PRIO)
print('national cards', NAT_ADDED)

# =====================================================================
# I. photos: season photo for year; else action photo from another year; else fallback
# =====================================================================
for c in CARDS:
    if c['cardType'] == 'gg' or c['cardType'] == 'signature' or c['cardType'] == 'national':
        c['photoType'] = 'fallback'
CAND_URLS = []
for c in CARDS:
    pid = c.get('kboId')
    if not pid: continue
    CAND_URLS.append(photo_url(c['year'], pid))
# action fallbacks (recent years) for cards without matching-year photo
for c in CARDS:
    pid = c.get('kboId')
    if not pid: continue
    if not PHOTO_CACHE.get(photo_url(c['year'], pid)):
        for y in [2020, 2021, 2022, 2023, 2024, 2025, 2026]:
            CAND_URLS.append(photo_url(y, pid))
batch_check(CAND_URLS)
print('photo checks', len(PHOTO_CACHE))

LEGEND_IMG = {}
try:
    _ld = json.load(open(f'{KBO_DIR}/legend.json', encoding='utf-8-sig'))
    for _g in _ld['row']:
        for _p in _g[1:]:
            LEGEND_IMG[_p['player_tt'].strip()] = LEGEND_BASE + urllib.parse.quote(_p['player_img'].replace(' ', ''))
except Exception as _e:
    print('legend img load fail', _e)

for c in CARDS:
    pid = c.get('kboId')
    c['photo'] = ''; c['photoType'] = 'fallback'
    if pid:
        u = photo_url(c['year'], pid)
        if PHOTO_CACHE.get(u):
            c['photo'] = u; c['photoType'] = 'season'; continue
        # try action photos from other years for retired/old season cards
        for y in [2020, 2021, 2022, 2023, 2024, 2025, 2026]:
            u2 = photo_url(y, pid)
            if PHOTO_CACHE.get(u2):
                c['photo'] = u2; c['photoType'] = 'action'; break
    if not c['photo'] and c['name'] in LEGEND_IMG:
        c['photo'] = LEGEND_IMG[c['name']]; c['photoType'] = 'legend'

# dedupe by (cardType, year, name) keeping first (prefer higher ovr)
_best = {}
for c in CARDS:
    k = (c['cardType'], c['year'], c['name'])
    if k not in _best or c['ovr'] > _best[k]['ovr']:
        _best[k] = c
CARDS = [c for c in CARDS if _best.get((c['cardType'], c['year'], c['name'])) is c]

# =====================================================================
# J. teams.json with retired-star picks for onboarding
# =====================================================================
REP_LISTS = {
 'hanwha': ['송진우','구대성','장종훈','정민철','김태균'],
 'kia': ['선동열','이종범','김성한','이강철','이순철'],
 'samsung': ['이승엽','장효조','양준혁','이만수','배영수'],
 'lg': ['김용수','이병규','박용택','이상훈','김재박'],
 'doosan': ['박철순','김동주','니퍼트','우즈','홍성흔'],
 'ssg': ['박경완','박재홍','정근우','김기태'],
 'lotte': ['최동원','박정태','전준호'],
 'kt': ['유한준','박경수','니퍼트'],
 'nc': ['나성범','테임즈','박석민'],
 'kiwoom': ['정민태','심정수','박병호','전준호'],
}
BY_UID = {c['uid']: c for c in CARDS}
def pick_rep(fid, name):
    """best retired card for (fid, name): gg preferred, highest ovr"""
    if name == '니퍼트' and fid == 'kt': return pick_by(name, fid, prefer_year=2018)
    if name == '전준호' and fid == 'kiwoom': return pick_by(name, fid, prefer_hint='현대')
    cards = [c for c in CARDS if c['name'] == name and c['teamId'] == fid and c['cardType'] in ('gg','signature')]
    if not cards: return None
    cards.sort(key=lambda c: (0 if c['cardType'] == 'gg' else 1, -c['ovr'], -c['year']))
    return cards[0]
def pick_by(name, fid, prefer_year=None, prefer_hint=None):
    cards = [c for c in CARDS if c['name'] == name and c['teamId'] == fid and c['cardType'] in ('gg','signature')]
    if prefer_year:
        for c in cards:
            if c['year'] == prefer_year: return c
    if prefer_hint:
        # find via retired rows teamName containing hint
        rows = retired_season_rows(name) if name in RETIRED else []
        yrs = [it['year'] for it in rows if prefer_hint in it['teamName'] and it['fid'] == fid]
        for c in cards:
            if c['year'] in yrs: return c
    cards.sort(key=lambda c: (0 if c['cardType'] == 'gg' else 1, -c['ovr']))
    return cards[0] if cards else None

teams_out = []
for t in TEAMS:
    pick_uids = []
    for nm in REP_LISTS[t['id']]:
        c = pick_rep(t['id'], nm)
        if c: pick_uids.append(c['uid'])
        else: print('NO REP CARD', t['id'], nm)
    teams_out.append(dict(id=t['id'], name=t['name'], short=t['short'], en=t['en'], kboCode=t['kboCode'], color=t['color'], color2=t['color2'],
                          stadium=t['stadium'], founded=t['founded'], aliases=t['aliases'], repRetired=pick_uids))

# finalize cards: sort by cardType, year, ovr
TYPE_ORDER = {'live': 0, 'impact': 1, 'signature': 2, 'gg': 3, 'allstar': 4, 'national': 5}
CARDS.sort(key=lambda c: (TYPE_ORDER.get(c['cardType'], 9), -c['year'], -c['ovr'], c['name']))

counts = dict(total=len(CARDS))
for c in CARDS: counts[c['cardType']] = counts.get(c['cardType'], 0) + 1
pt = {}
for c in CARDS: pt[c['photoType']] = pt.get(c['photoType'], 0) + 1
years = {}
for c in CARDS: years[str(c['year'])] = years.get(str(c['year']), 0) + 1

out = dict(updated='2026-12-29', source='KBO 공식 기록(koreabaseball.com) · KBO 레전드 40 · 골든글러브 · 국가대표 명단', counts=counts, photoTypes=pt, yearCounts=years, cards=CARDS)
json.dump(out, open(f'{OUT_DIR}/players.json', 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(dict(updated='2026-12-29', teams=teams_out), open(f'{OUT_DIR}/teams.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('TOTAL', len(CARDS), counts)
print('photoTypes', pt)
print('years', dict(sorted(years.items())))
print('sizes', os.path.getsize(f'{OUT_DIR}/players.json'), os.path.getsize(f'{OUT_DIR}/teams.json'))
