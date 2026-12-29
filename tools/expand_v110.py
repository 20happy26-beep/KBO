#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KBO경영 - 더 레전드 v1.1.0 카드 데이터 확장 스크립트
------------------------------------------------------------------
v1.0.0 players.json(886장) → v1.1.0 players.json

v1.1.0 규칙
  · 모든 (시즌, 선수) 조합(798명)마다 라이브 카드 1장(★1~5) + 임팩트 카드 1장(★4)을 기본 제공
  · 시그니처·골든글러브·올스타·국가대표는 기존 자격 선수만 유지 (기존 UID 그대로)
  · 기존 라이브(318장)·임팩트(12장)는 UID·능력치·문구 그대로 보존
  · players.json 에는 798개의 compact seed(base 배열) + 특수 카드/기존 임팩트 override(cards)만 저장
    → 앱의 initData() 가 부팅 시 라이브 798 + 임팩트 798 + 특수 556 = 2,152장으로 전개

사용법: python3 tools/expand_v110.py <v100 players.json> data/players.json
"""
import json, sys, re, collections

IN_PATH = sys.argv[1] if len(sys.argv) > 1 else 'data/players.json'
OUT_PATH = sys.argv[2] if len(sys.argv) > 2 else 'data/players_v110.json'

src = json.load(open(IN_PATH, encoding='utf-8'))
cards = src['cards']

B_KEYS = ['con', 'pwr', 'eye', 'spd', 'fld', 'clu']
P_KEYS = ['vel', 'ctl', 'brk', 'sta', 'mov', 'mnt']
PRIORITY = {'live': 0, 'impact': 1, 'signature': 2, 'gg': 3, 'allstar': 4, 'national': 5}

def base_star(ovr):
    return 4 if ovr >= 85 else 3 if ovr >= 80 else 2 if ovr >= 72 else 1

def uid_tail(uid):
    m = re.match(r'^[a-z]+-[a-z0-9]+-\d{4}-(.+)$', uid)
    return m.group(1) if m else uid

# (year, name) 그룹 — 같은 시즌·선수는 팀이 겹치지 않음(확인 완료)
groups = collections.OrderedDict()
for c in cards:
    groups.setdefault((c['year'], c['name']), []).append(c)

base_rows = []
existing_live = {}
existing_impact = {}
for c in cards:
    if c['cardType'] == 'live':
        existing_live[c['uid']] = c
    elif c['cardType'] == 'impact':
        existing_impact[c['uid']] = c

seen_uid = set()
for (year, name), group in groups.items():
    # 대표 시드: 라이브 > 임팩트 > 시그니처 > 골든글러브 > 올스타 > 국가대표
    group_sorted = sorted(group, key=lambda c: PRIORITY.get(c['cardType'], 9))
    seed = group_sorted[0]
    # kboId 는 그룹 내 존재하는 값을 우선 사용
    kbo_ids = sorted({c['kboId'] for c in group if c.get('kboId')})
    assert len(kbo_ids) <= 1, (year, name, kbo_ids)
    kbo_id = kbo_ids[0] if kbo_ids else ''
    pid = kbo_id or uid_tail(seed['uid'])
    role = 'P' if seed['role'] == 'P' or seed['pos'] in ('SP', 'RP') else 'B'
    keys = P_KEYS if role == 'P' else B_KEYS
    stats_arr = [seed['stats'].get(k, 40) for k in keys]
    desc = seed.get('desc', '') if seed['cardType'] == 'live' else (str(year) + '시즌')
    note = seed.get('note', '') or ''
    row = [
        year, seed['teamId'], name, seed['pos'], role, pid, kbo_id,
        seed.get('photo', ''), seed.get('photoType', 'fallback'),
        seed['ovr'], base_star(seed['ovr']), desc, note, stats_arr
    ]
    base_rows.append(row)
    live_uid = 'live-%s-%d-%s' % (seed['teamId'], year, pid)
    impact_uid = 'impact-%s-%d-%s' % (seed['teamId'], year, pid)
    # 기존 UID 와 일치 검증
    if live_uid in existing_live:
        o = existing_live[live_uid]
        assert o['name'] == name and o['pos'] == seed['pos'] and o['ovr'] == seed['ovr'], (live_uid, o['name'], name)
    if impact_uid in existing_impact:
        o = existing_impact[impact_uid]
        assert o['name'] == name, (impact_uid, o['name'], name)
    for u in (live_uid, impact_uid):
        assert u not in seen_uid, u
        seen_uid.add(u)

# 특수 카드(556) + 기존 임팩트 override(12) — role 'H' 데이터 오류는 'B' 로 정규화
extras = []
for c in cards:
    if c['cardType'] in ('live',):
        continue
    c = dict(c)
    if c.get('role') == 'H':
        c['role'] = 'B'
    extras.append(c)

# 기존 UID 중복/충돌 검증 (임팩트 override 는 전개 UID 와 동일해야 함)
all_uids = set(seen_uid)
special_uids = set()
for c in extras:
    if c['cardType'] == 'impact':
        assert c['uid'] in all_uids, 'impact override uid mismatch ' + c['uid']
        continue
    assert c['uid'] not in all_uids, 'dup uid ' + c['uid']
    assert c['uid'] not in special_uids, 'dup special uid ' + c['uid']
    special_uids.add(c['uid'])
    all_uids.add(c['uid'])

# 전개 결과(2,152장) 기준 카운트 재계산
def expand_counts():
    cnt = {t: 0 for t in ('live', 'impact', 'signature', 'gg', 'allstar', 'national')}
    years = collections.Counter()
    pt = collections.Counter()
    teams = collections.Counter()
    for r in base_rows:
        cnt['live'] += 1; cnt['impact'] += 1
        years[r[0]] += 2
        pt[r[8]] += 2
        teams[r[1]] += 2
    for c in extras:
        if c['cardType'] == 'impact':
            continue  # override — already counted
        cnt[c['cardType']] += 1
        years[c['year']] += 1
        pt[c.get('photoType', 'fallback')] += 1
        teams[c['teamId']] += 1
    return cnt, years, pt, teams

cnt, years, pt, teams = expand_counts()
counts = {'total': sum(cnt.values()), 'players': len(base_rows)}
counts.update(cnt)
out = collections.OrderedDict()
out['updated'] = '2026-12-29'
out['source'] = src.get('source', '')
out['model'] = 'v110'
out['fields'] = 'base[i]=[year,teamId,name,pos,role,pid,kboId,photo,photoType,ovr,baseStar,desc,note,stats]; stats = 타자 [con,pwr,eye,spd,fld,clu] / 투수 [vel,ctl,brk,sta,mov,mnt]'
out['counts'] = counts
out['photoTypes'] = dict(pt)
out['yearCounts'] = {str(k): v for k, v in sorted(years.items(), key=lambda x: -x[0])}
out['teamCounts'] = dict(teams)
out['base'] = base_rows
out['cards'] = extras
json.dump(out, open(OUT_PATH, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

print('base seeds:', len(base_rows))
print('extras:', len(extras), collections.Counter(c['cardType'] for c in extras))
print('counts:', counts)
print('years:', len(years), 'min', min(years), 'max', max(years))
print('wrote', OUT_PATH)
