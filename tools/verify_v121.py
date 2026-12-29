#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.2.1 검증 — 라이브 성급별 분리(총 5,344장 · 고정 성급 · 승급 없음) + 저장 마이그레이션 + 스카우트 + 도감 성급 필터."""
import json, re, sys, esprima, quickjs

ROOT = 'kbo-legend-game'
teams = open(f'{ROOT}/data/teams.json', encoding='utf-8').read()
players = open(f'{ROOT}/data/players.json', encoding='utf-8').read()
app = open(f'{ROOT}/app.js', encoding='utf-8').read()
index_html = open(f'{ROOT}/index.html', encoding='utf-8').read()
styles = open(f'{ROOT}/styles.css', encoding='utf-8').read()
players_obj = json.loads(players)
teams_obj = json.loads(teams)

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:300]) if detail != '' else ''))

# ---------- 0. 정적 검사 ----------
try:
    esprima.parseScript(app)
    check('esprima 문법 검사 통과', True)
except Exception as e:
    check('esprima 문법 검사 통과', False, e)

check('VERSION v1.2.1', "var VERSION = 'v1.2.1';" in app)
check('index.html v1.2.1 / 캐시버스터 121', 'verTag">v1.2.1<' in index_html and 'styles.css?v=121' in index_html and 'app.js?v=121' in index_html)
check('starRange 완전 제거', 'starRange' not in app)
check('promote/승급 실행 코드 없음', ('promote' not in app.lower()) and ('starUp' not in app) and ('승급하기' not in app))
bad_seung = [ln.strip()[:120] for ln in app.splitlines() if '승급' in ln and not any(x in ln for x in ['승급 없', '승급하지', '승급은 없', '승급 없음'])]
check("'승급' 은 '승급 없음' 부정 문구로만 등장", len(bad_seung) == 0, bad_seung[:3])
check('players.json 컴팩트 유지(<= 460KB)', len(players.encode('utf-8')) <= 460 * 1024, len(players.encode('utf-8')))
check('players.json counts.live = 3990 / total 5344', players_obj['counts'].get('live') == 3990 and players_obj['counts'].get('total') == 5344, players_obj['counts'])
check('styles.css 폴백 이름 nowrap', '.c-fb-initial' in styles and 'white-space: nowrap' in styles.split('.c-fb-initial')[1][:220])

STUB = r'''
var window = globalThis;
var __ls = (typeof __PRELOAD !== 'undefined') ? __PRELOAD : {};
var localStorage = {
  getItem: function(k){ return Object.prototype.hasOwnProperty.call(__ls,k) ? __ls[k] : null; },
  setItem: function(k,v){ __ls[k] = String(v); },
  removeItem: function(k){ delete __ls[k]; }
};
var __ctxProxy = new Proxy({}, {
  get: function(t, p) {
    if (p === 'createLinearGradient' || p === 'createRadialGradient') return function(){ return { addColorStop: function(){} }; };
    if (p === 'measureText') return function(){ return { width: 0 }; };
    return function(){};
  },
  set: function(){ return true; }
});
function mkEl(id){
  var el = { id: id || '', innerHTML: '', textContent: '', hidden: false, value: '', className: '', offsetWidth: 0, width: 760, height: 620, scrollTop: 0,
    style: { setProperty: function(){}, background:'', display:'' },
    classList: { _s:{}, add:function(c){this._s[c]=1;}, remove:function(c){delete this._s[c];}, toggle:function(c,v){ if(v)this._s[c]=1; else delete this._s[c]; }, contains:function(c){return !!this._s[c];} },
    children: [], firstChild: null,
    appendChild: function(c){ this.children.push(c); c.parentNode = this; return c; },
    removeChild: function(c){ this.children = this.children.filter(function(x){return x!==c;}); },
    querySelectorAll: function(){ return []; },
    setAttribute: function(){}, getAttribute: function(){ return ''; },
    addEventListener: function(){}, closest: function(){ return null; },
    getContext: function(){ return __ctxProxy; }
  };
  return el;
}
var __els = {};
var document = {
  readyState: 'complete',
  documentElement: mkEl('html'), body: mkEl('body'), _handlers: {},
  addEventListener: function(t, fn){ (this._handlers[t] = this._handlers[t] || []).push(fn); },
  getElementById: function(id){ return __els[id] || (__els[id] = mkEl(id)); },
  querySelector: function(){ return null; }, querySelectorAll: function(){ return []; },
  createElement: function(tag){ return mkEl(tag); }
};
document.documentElement.style.setProperty = function(){};
function setTimeout(fn, ms){ try { fn(); } catch(e){} return 1; }
function clearTimeout(){}
function requestAnimationFrame(fn){ return 1; }
function cancelAnimationFrame(){}
var performance = { now: function(){ return 0; } };
var navigator = { userAgent: 'verify' };
var location = { reload: function(){} };
window.scrollTo = function(){};
window.addEventListener = function(){};
var __TEAMS = JSON.parse(__TEAMS_JSON);
var __PLAYERS = JSON.parse(__PLAYERS_JSON);
function fetch(url){
  var data = url.indexOf('teams.json') >= 0 ? __TEAMS : __PLAYERS;
  return Promise.resolve({ ok: true, status: 200, json: function(){ return Promise.resolve(data); } });
}
'''


def boot(preload=None):
    ctx = quickjs.Context()
    ctx.eval(f'var __TEAMS_JSON = {json.dumps(teams)}; var __PLAYERS_JSON = {json.dumps(players)};')
    if preload is not None:
        ctx.eval('var __PRELOAD = ' + json.dumps(preload) + ';')
    ctx.eval(STUB)
    ctx.eval(app)
    for _ in range(800):
        if not ctx.execute_pending_job():
            break
    return ctx

def j(ctx, expr):
    return json.loads(ctx.eval('JSON.stringify(' + expr + ')'))

CLICK = """
function __click(act, attrs){
  var fake = { getAttribute: function(k){ if(k === 'data-act') return act; return (attrs && attrs[k] != null) ? String(attrs[k]) : null; }, stopPropagation: function(){} };
  var hs = document._handlers.click || [];
  for (var i = 0; i < hs.length; i++) hs[i]({ target: { closest: function(){ return fake; } } });
}
"""

# ================= A. 데이터 전개 =================
ctx = boot()
ctx.eval(CLICK)
r = j(ctx, """(function(){
  var D = KBOLegend.data();
  var counts = {}; D.cards.forEach(function(c){ counts[c.cardType] = (counts[c.cardType] || 0) + 1; });
  var uids = {}, dup = 0; D.cards.forEach(function(c){ if (uids[c.uid]) dup++; uids[c.uid] = 1; });
  var liveBy = {}; D.byType.live.forEach(function(c){ liveBy[c.star] = (liveBy[c.star] || 0) + 1; });
  var grp = {}; D.byType.live.forEach(function(c){ var k = c.year + '|' + c.teamId + '|' + c.name; (grp[k] = grp[k] || []).push(c); });
  var keys = Object.keys(grp), badGrp = 0, badUid = 0, badOvr = 0, notInc = 0, badRaw = 0, badStarOfCalc = 0;
  keys.forEach(function(k){
    var g = grp[k].slice().sort(function(a,b){ return a.star - b.star; });
    if (g.length !== 5) { badGrp++; return; }
    if (g.map(function(x){ return x.star; }).join(',') !== '1,2,3,4,5') badGrp++;
    var prev = -1;
    g.forEach(function(x){
      if (!new RegExp('-s' + x.star + '$').test(x.uid)) badUid++;
      // 카드 계산은 src 의 고정 성급을 사용 (일부러 star:5 를 넘겨도 s1 카드는 낮은 OVR)
      var kk = KBOLegend.calc({ uid: '_', card: x.uid, star: 5, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0 });
      if (kk.ovr !== x.ovr) badOvr++;
      if (kk.star !== x.star) badStarOfCalc++;
      if (kk.ovr <= prev) notInc++;
      prev = kk.ovr;
      // 스탯: cardCalc final == r1(raw * STAR_COEF[star-1])
      var coef = [0.70, 0.78, 0.86, 0.93, 1.00][x.star - 1];
      var ks = x.role === 'P' ? ['vel','ctl','brk','sta','mov','mnt'] : ['con','pwr','eye','spd','fld','clu'];
      ks.forEach(function(kk2){ if (kk.final[kk2] !== Math.round(x.stats[kk2] * coef * 10) / 10) badRaw++; });
    });
  });
  // 영향: 2026 ★1 스타터 카운트 / ★5 AI 카운트
  var s1 = 0, a5 = 0; Object.keys(D.live2026ByTeam).forEach(function(t){ s1 += D.live2026ByTeam[t].length; if (D.live2026ByTeam[t].some(function(c){ return c.star !== 1; })) badGrp++; });
  Object.keys(D.ai2026ByTeam).forEach(function(t){ a5 += D.ai2026ByTeam[t].length; if (D.ai2026ByTeam[t].some(function(c){ return c.star !== 5; })) badGrp++; });
  return { total: D.cards.length, counts: counts, dup: dup, liveBy: liveBy, seeds: keys.length, badGrp: badGrp, badUid: badUid, badOvr: badOvr, badStarOfCalc: badStarOfCalc,
    notInc: notInc, badRaw: badRaw, past: D.livePast.length, s1: s1, a5: a5,
    aiBase: D.aiBase, byStarLen: Object.keys(D.liveByStar).map(function(s){ return D.liveByStar[s].length; }),
    pastByStarLen: Object.keys(D.livePastByStar).map(function(s){ return D.livePastByStar[s].length; }) };
})()""")
check('전체 카드 5,344장', r['total'] == 5344, r['total'])
check('종류별 카운트: 라이브 3990 · 임팩트 798 · 시그니처 106 · 골든글러브 353 · 올스타 20 · 국가대표 77',
      r['counts'] == {'live': 3990, 'impact': 798, 'signature': 106, 'gg': 353, 'allstar': 20, 'national': 77}, r['counts'])
check('UID 중복 0', r['dup'] == 0, r['dup'])
check('(시즌, 선수) seed 798개 × 5성급 = 별마다 정확히 798', r['seeds'] == 798 and r['liveBy'] == {'1': 798, '2': 798, '3': 798, '4': 798, '5': 798}, (r['seeds'], r['liveBy']))
check('각 seed 가 ★1~★5 5장 보유(고정 성급)', r['badGrp'] == 0, r['badGrp'])
check('UID 형식 live-{team}-{year}-{pid}-s{star}', r['badUid'] == 0, r['badUid'])
check('src.ovr == cardCalc.ovr (성급별 고정 OVR 일치)', r['badOvr'] == 0, r['badOvr'])
check('cardCalc 는 src 고정 성급 사용(넘긴 star 무시)', r['badStarOfCalc'] == 0, r['badStarOfCalc'])
check('같은 선수의 ★1→★5 OVR 단조 증가', r['notInc'] == 0, r['notInc'])
check('★별 능력치 = raw × STAR_COEF[star-1]', r['badRaw'] == 0, r['badRaw'])
check('과거 시즌 라이브 3,035장 (607×5)', r['past'] == 3035, r['past'])
check('byStar 풀 = 798씩 / pastByStar 풀 = 607씩', r['byStarLen'] == [798]*5 and r['pastByStarLen'] == [607]*5, (r['byStarLen'], r['pastByStarLen']))
check('온보딩용 2026 ★1 = 191장 / AI용 2026 ★5 = 191장', r['s1'] == 191 and r['a5'] == 191, (r['s1'], r['a5']))
ai_vals = list(r['aiBase'].values())
check('AI 기준 전력(구단별 2026 ★5 평균 OVR) 전체 평균 ≈ 61.1 유지', abs(sum(ai_vals)/len(ai_vals) - 61.109) < 0.05 and min(ai_vals) > 55 and max(ai_vals) < 68, round(sum(ai_vals)/len(ai_vals), 2))

# ================= B. 스카우트 =================
base_save = {
    'v': 1, 'version': 'v1.2.1', 'manager': '테스터', 'teamId': 'kt', 'createdAt': 1,
    'res': {'pt': 100000, 'cash': 1000000, 'tc': 3, 'hc': 2, 'lb': 1, 'tk': 5},
    'roster': [], 'nextUid': 1,
    'lineup': {'batters': [None]*9, 'sp': [None]*5, 'rp': [None]*2},
    'dex': {}, 'league': None, 'attend': {'last': '', 'streak': 0, 'day': 0}, 'missions': {'claimed': {}},
    'stat': {'games': 0, 'wins': 0, 'losses': 0, 'draws': 0, 'trains': 0, 'enhances': 0, 'autoLineup': 0, 'scouts': 0, 'national': 0, 'champs': 0}, 'seasonNo': 1
}
ctxb = boot({'kbo_legend_save_v1': json.dumps(base_save, ensure_ascii=False)})
ctxb.eval(CLICK)
r = j(ctxb, """(function(){
  var D = KBOLegend.data(), s = KBOLegend.save();
  var out = {};
  // 스카우트 페이지 문구/풀
  KBOLegend.openPage('scout');
  out.scoutHtml = document.getElementById('pageBody').innerHTML;
  __click('page-back');
  // 자금 무한대
  s.res.cash = 99999999999; s.res.tk = 5;
  var starCnt = {}, bad = 0, badYear = 0, seenUid = {};
  for (var t = 0; t < 300; t++) {
    var res = KBOLegend.scout('live', 10, false);
    if (!res.ok) { bad++; continue; }
    res.results.forEach(function(x){
      starCnt[x.star] = (starCnt[x.star] || 0) + 1;
      if (x.src.cardType !== 'live' || x.src.star !== x.star || x.card.star !== x.star) bad++;
      if (!new RegExp('-s' + x.star + '$').test(x.src.uid)) bad++;
      seenUid[x.star + '|' + x.src.name + '|' + x.src.year] = 1;
    });
  }
  out.starCnt = starCnt; out.bad = bad; out.liveN = 3000;
  out.distinctLive = Object.keys(seenUid).length;
  var sStar = {}, sBad = 0;
  for (t = 0; t < 60; t++) {
    var rs = KBOLegend.scout('season', 10, false);
    rs.results.forEach(function(x){ sStar[x.star] = (sStar[x.star] || 0) + 1; if (x.src.year >= 2026 || x.src.cardType !== 'live' || x.src.star !== x.star) sBad++; });
  }
  out.seasonStar = sStar; out.seasonBad = sBad; out.seasonN = 600;
  var impStars = {}, impBad = 0;
  for (t = 0; t < 20; t++) { KBOLegend.scout('impact', 10, false).results.forEach(function(x){ impStars[x.star] = (impStars[x.star] || 0) + 1; if (x.src.cardType !== 'impact' || x.star !== 4) impBad++; }); }
  out.impStars = impStars; out.impBad = impBad;
  var ggStars = {}, ggBad = 0;
  for (t = 0; t < 10; t++) { KBOLegend.scout('gg', 10, false).results.forEach(function(x){ ggStars[x.star] = (ggStars[x.star] || 0) + 1; if (x.src.cardType !== 'gg' || x.star !== 5) ggBad++; }); }
  out.ggStars = ggStars; out.ggBad = ggBad;
  out.allstarBlocked = KBOLegend.scout('allstar', 1, false).ok === false;
  out.nationalBlocked = KBOLegend.scout('national', 1, false).ok === false;
  return out;
})()""")
sc = r['scoutHtml']
check('스카우트 페이지 풀: 라이브 3,990종 · 시즌 3,035종 · 임팩트 798종 · 골든글러브 353종',
      all(x in sc for x in ['풀 3,990종', '풀 3,035종', '풀 798종', '풀 353종']), re.findall(r'풀 [0-9,]+종', sc))
check('스카우트 안내에 성급 확률(40/25/18/11/6%) 명시', '★1 40%' in sc and '★2 25%' in sc and '★3 18%' in sc and '★4 11%' in sc and '★5 6%' in sc)
check('스카우트 결과: 모든 라이브 카드 성급 일치 · 카드타입 live', r['bad'] == 0, r['bad'])
tot = r['liveN']; c = {int(k): val for k, val in r['starCnt'].items()}
exp = {1: 40, 2: 25, 3: 18, 4: 11, 5: 6}
pct = {k: round(c.get(k, 0) / tot * 100, 1) for k in exp}
okdist = all(abs(c.get(k, 0) / tot * 100 - v) <= tol for k, v, tol in [(1,40,4.0),(2,25,3.5),(3,18,3.2),(4,11,2.8),(5,6,2.2)])
check('라이브 성급 분포 ≈ 40/25/18/11/6% (3,000회)', okdist, pct)
check('시즌 무작위: 과거 시즌(<2026)만 · 성급 일치', r['seasonBad'] == 0 and sum(r['seasonStar'].values()) == r['seasonN'], r['seasonStar'])
check('시즌 무작위 성급 분포 ★1 우세·★5 희귀', r['seasonStar'].get('1',0) > r['seasonStar'].get('5',0) * 3, r['seasonStar'])
check('임팩트 스카우트 ★4 확정 · 골든글러브 ★5 확정', r['impBad'] == 0 and r['impStars'] == {'4': 200} and r['ggBad'] == 0 and r['ggStars'] == {'5': 100}, (r['impStars'], r['ggStars']))
check('올스타·국가대표 스카우트 차단 유지', r['allstarBlocked'] and r['nationalBlocked'])

# ================= C. 저장 마이그레이션 =================
# 옛 v1.2.0 저장 구성: kt 2026 라이브 2장(★1, ★5), 과거 라이브 1장(★3), 임팩트 1장, 시그니처 1장, 도감에 소모된 옛 라이브 1개(로스터 없음)
kt_seeds = [s for s in players_obj['base'] if s[1] == 'kt']
kt2026 = [s for s in kt_seeds if s[0] == 2026]
ktpast = [s for s in kt_seeds if s[0] < 2026]
oldA = f"live-{kt2026[0][1]}-{kt2026[0][0]}-{kt2026[0][5]}"
oldB = f"live-{kt2026[1][1]}-{kt2026[1][0]}-{kt2026[1][5]}"
oldC = f"live-{ktpast[0][1]}-{ktpast[0][0]}-{ktpast[0][5]}"
oldO = f"live-{ktpast[1][1]}-{ktpast[1][0]}-{ktpast[1][5]}"
orphanBaseStar = ktpast[1][10] or 1
sig = [c for c in players_obj['cards'] if c['cardType'] == 'signature' and c['uid'].startswith('signature-kt')][0]['uid']
ggc = [c for c in players_obj['cards'] if c['cardType'] == 'gg' and c['uid'].startswith('gg-kt')][0]['uid']
imp = f"impact-{kt2026[2][1]}-{kt2026[2][0]}-{kt2026[2][5]}"
old_save = {
    'v': 1, 'version': 'v1.2.0', 'manager': '테스터', 'teamId': 'kt', 'createdAt': 1,
    'res': {'pt': 50000, 'cash': 5000000, 'tc': 3, 'hc': 2, 'lb': 1, 'tk': 1},
    'roster': [
        {'uid': 'c1', 'card': oldA, 'star': 1, 'lv': 2, 'exp': 30, 'enh': 1, 'enhAlloc': [{'con': 2}], 'trainAlloc': [], 'limitLv': 0, 'failStreak': 0},
        {'uid': 'c2', 'card': oldB, 'star': 5, 'lv': 0, 'exp': 0, 'enh': 0, 'enhAlloc': [], 'trainAlloc': [], 'limitLv': 0, 'failStreak': 0},
        {'uid': 'c3', 'card': oldC, 'star': 3, 'lv': 1, 'exp': 0, 'enh': 0, 'enhAlloc': [], 'trainAlloc': [], 'limitLv': 0, 'failStreak': 0},
        {'uid': 'c4', 'card': imp, 'star': 4, 'lv': 0, 'exp': 0, 'enh': 0, 'enhAlloc': [], 'trainAlloc': [], 'limitLv': 0, 'failStreak': 0},
        {'uid': 'c5', 'card': sig, 'star': 5, 'lv': 0, 'exp': 0, 'enh': 0, 'enhAlloc': [], 'trainAlloc': [], 'limitLv': 0, 'failStreak': 0},
        {'uid': 'c6', 'card': ggc, 'star': 5, 'lv': 0, 'exp': 0, 'enh': 0, 'enhAlloc': [], 'trainAlloc': [], 'limitLv': 0, 'failStreak': 0}
    ], 'nextUid': 7,
    'lineup': {'batters': ['c4', None, None, None, None, None, None, None, None], 'sp': [None]*5, 'rp': [None]*2},
    'dex': {oldA: True, oldB: True, oldC: True, oldO: True, imp: True, sig: True, ggc: True},
    'league': None, 'attend': {'last': '', 'streak': 0, 'day': 0}, 'missions': {'claimed': {}},
    'stat': {'games': 0, 'wins': 0, 'losses': 0, 'draws': 0, 'trains': 0, 'enhances': 0, 'autoLineup': 0, 'scouts': 0, 'national': 0, 'champs': 0}, 'seasonNo': 1
}
ctx3 = boot({'kbo_legend_save_v1': json.dumps(old_save, ensure_ascii=False)})
ctx3.eval(CLICK)
r = j(ctx3, """(function(){
  var s = KBOLegend.save(), D = KBOLegend.data();
  var cards = s.roster.map(function(c){ return c.card; });
  var dexKeys = Object.keys(s.dex);
  var ovrs = s.roster.map(function(c){ return KBOLegend.calc(c).ovr; });
  var staleDex = dexKeys.filter(function(k){ return !D.cardByUid[k]; });
  var liveInst = s.roster.filter(function(c){ var d = D.cardByUid[c.card]; return d && d.cardType === 'live'; }).map(function(c){ return [c.card, c.star, c.lv, c.enh]; });
  return { ver: s.version, n: s.roster.length, cards: cards, stars: s.roster.map(function(c){ return c.star; }), dexKeys: dexKeys, staleDex: staleDex,
    liveInst: liveInst, lineup0: s.lineup.batters[0], o1: ovrs[0], o2: ovrs[1], o3: ovrs[2], ovrAll: ovrs };
})()""")
check('옛 저장 → v1.2.1 갱신 · 카드 6장 모두 유지(잃는 카드 0)', r['ver'] == 'v1.2.1' and r['n'] == 6, (r['ver'], r['n']))
check('옛 라이브 UID → 해당 성급 카드로 이동 (★1→-s1, ★5→-s5, ★3→-s3)',
      r['cards'][0] == oldA + '-s1' and r['cards'][1] == oldB + '-s5' and r['cards'][2] == oldC + '-s3' and r['stars'][:3] == [1, 5, 3], (r['cards'][:3], r['stars'][:3]))
check('임팩트/시그니처/골든글러브 카드 그대로', r['cards'][3] == imp and r['cards'][4] == sig and r['cards'][5] == ggc and r['stars'][3:] == [4, 5, 5], r['cards'][3:])
check('성장 정보 보존(lv/enh)', r['liveInst'][0][2] == 2 and r['liveInst'][0][3] == 1, r['liveInst'][0])
check('라인업 참조 유지', r['lineup0'] == 'c4', r['lineup0'])
check('도감 키 이동: 로스터 성급 + 소모된 카드(예전 기본 성급) · 옛 키/미존재 키 없음',
      (oldA + '-s1') in r['dexKeys'] and (oldB + '-s5') in r['dexKeys'] and (oldC + '-s3') in r['dexKeys'] and (oldO + f'-s{orphanBaseStar}') in r['dexKeys'] and oldA not in r['dexKeys'] and oldO not in r['dexKeys'] and len(r['staleDex']) == 0,
      (r['dexKeys'], orphanBaseStar))
o1, o2, o3 = r['o1'], r['o2'], r['o3']
check('이전 저장 카드 OVR = 새 ◎성급 카드 OVR 로 자연스럽게 연결', o1 < o3 < o2, (o1, o3, o2))

# ================= D. 도감 =================
r = j(ctx3, """(function(){
  var D = KBOLegend.data();
  var u = KBOLegend.ui();
  u.tab = 'mgmt'; u.mgmt.sub = 'dex'; u.dex = { type: 'all', team: 'all', year: 'all', star: 'all', limit: 120 };
  KBOLegend.render();
  var out = {};
  var html = document.getElementById('view').innerHTML;
  out.html = html;
  out.nCards = (html.match(/data-act="dexcard"/g) || []).length;
  out.starChips = (html.match(/data-act="dex-star"/g) || []).length;
  out.hasN15 = html.indexOf('★1~5') >= 0;
  // 더 보기
  __click('dex-more');
  out.nAfterMore = (document.getElementById('view').innerHTML.match(/data-act="dexcard"/g) || []).length;
  // ★3 필터
  __click('dex-star', {'data-v': '3'});
  var h3 = document.getElementById('view').innerHTML;
  out.star3Meta = (h3.match(/list-meta[^>]*>.*?<\\/div>/) || [''])[0].replace(/<[^>]+>/g, ' ');
  out.star3N = (h3.match(/data-act="dexcard"/g) || []).length;
  out.star3Classes = Array.from(new Set((h3.match(/class="card [^"]*"/g) || []).map(function(x){ var m = x.match(/ s(\d) /); return m ? m[1] : '?'; })));
  out.star3Active = h3.indexOf('class="chip on" data-act="dex-star" data-v="3"') >= 0;
  // 종류 live + ★ 전체 + 2026
  __click('dex-star', {'data-v': 'all'});
  __click('dex-type', {'data-v': 'live'});
  u.dex.year = '2026'; KBOLegend.render();
  var h4 = document.getElementById('view').innerHTML;
  out.live2026Meta = (h4.match(/list-meta[^>]*>.*?<\\/div>/) || [''])[0].replace(/<[^>]+>/g, ' ');
  out.live2026Opt = (h4.match(/<option value="2026"[^>]*>[^<]*/) || [''])[0];
  // ★4 전체
  u.dex = { type: 'all', team: 'all', year: 'all', star: '4', limit: 120 }; KBOLegend.render();
  out.star4Meta = (document.getElementById('view').innerHTML.match(/list-meta[^>]*>.*?<\\/div>/) || [''])[0].replace(/<[^>]+>/g, ' ');
  // ★5 전체
  u.dex = { type: 'all', team: 'all', year: 'all', star: '5', limit: 120 }; KBOLegend.render();
  out.star5Meta = (document.getElementById('view').innerHTML.match(/list-meta[^>]*>.*?<\\/div>/) || [''])[0].replace(/<[^>]+>/g, ' ');
  // 라이브 카드 별 표시 (첫 라이브 카드의 c-stars)
  u.dex = { type: 'live', team: 'all', year: '2018', star: 2, limit: 120 }; KBOLegend.render();
  var h5 = document.getElementById('view').innerHTML;
  out.liveStarsText = (h5.match(/c-stars">([^<]*)</g) || []).slice(0, 3);
  out.kt2018Html = h5;
  return out;
})()""")
h = r['html']
check('도감: 전체 카드 5,344 표시', '전체 카드</small><b>5,344</b>' in h, re.findall(r'전체 카드</small><b>[^<]+', h))
check('도감 종류 칩: 라이브 x/3,990 · 임팩트 x/798 · 시그니처 x/106 · 골든글러브 x/353 · 올스타 x/20 · 국가대표 x/77',
      all(x in h for x in ['/3,990', '임팩트 1/798', '시그니처 1/106', '골든글러브 1/353', '올스타 0/20', '국가대표 0/77']) and re.search(r'라이브 \d+/3,990', h) is not None,
      re.findall(r'(라이브|임팩트|시그니처|골든글러브|올스타|국가대표) [0-9,]+/[0-9,]+', h))
check('도감 성급 필터 칩 6개(전체·★1~★5)', r['starChips'] == 6 and all(f'data-act="dex-star" data-v="{i}">★{i}</button>' in h for i in range(1, 6)) and 'data-act="dex-star" data-v="all">전체</button>' in h)
check('도감 기본 120장 페이징 유지', r['nCards'] == 120, r['nCards'])
check('더 보기 → 240장', r['nAfterMore'] == 240, r['nAfterMore'])
check('★3 필터: 총 798종 · 표시 카드 전부 s3', '/ 798' in r['star3Meta'] and r['star3Classes'] == ['3'] and r['star3Active'], (r['star3Meta'][:80], r['star3Classes']))
check('라이브+2026 필터: 955종 (191×5) · 연도 옵션도 955종', '/ 955' in r['live2026Meta'] and '955종' in r['live2026Opt'], (r['live2026Meta'][:80], r['live2026Opt']))
check('★4 전체 필터: 1,596종 (라이브 798 + 임팩트 798)', '/ 1,596' in r['star4Meta'], r['star4Meta'][:80])
check('★5 전체 필터: 1,354종 (라이브 798 + 특수 556)', '/ 1,354' in r['star5Meta'], r['star5Meta'][:80])
check('도감 라이브 카드 별 표시: 단일 성급(★★) · ★1~5 없음', r['hasN15'] is False and all(x.endswith('c-stars">★★<') for x in r['liveStarsText']), r['liveStarsText'][:3])

# 도감 카드 상세 (★3 라이브)
r = j(ctx3, """(function(){
  var D = KBOLegend.data();
  var uid = 'live-kt-2018-b6b6be-s3';
  var d = D.cardByUid[uid];
  KBOLegend.showDexCard(uid);
  var body = document.getElementById('modalBody').innerHTML;
  var keys = d.role === 'P' ? ['vel','ctl','brk','sta','mov','mnt'] : ['con','pwr','eye','spd','fld','clu'];
  var expect = Math.round((d.stats[keys[0]]) * 0.86 * 10) / 10;
  return { body: body, uid: uid, name: d.name, star: d.star, ovr: d.ovr, expect: expect, exists: !!d };
})()""")
b = r['body']
check('도감 상세: 유한준 2018 라이브 ★3 카드 존재', r['exists'] and r['name'] == '유한준' and r['star'] == 3)
check('도감 상세: "라이브 ★★★" 정확 표시 · ★1~5 문구 없음', '라이브 ★★★' in b and '★1~5' not in b and '기본 ★' not in b, b[b.find('cd-meta'):b.find('cd-meta')+220])
check('도감 상세: 고정 성급 안내 + 성급 보정 능력치(×0.86)', '고정' in b and str(r['expect']) in b and '×0.86' in b)
j(ctx3, "(__click('modal-close'), 1)")

# ================= E. 폴백 포트레이트(전체 이름) =================
r = j(ctx3, """(function(){
  var u = KBOLegend.ui();
  function renderDex(type, team, year, star){ u.tab = 'mgmt'; u.mgmt.sub = 'dex'; u.dex = { type: type, team: team, year: String(year), star: star, limit: 120 }; KBOLegend.render(); return document.getElementById('view').innerHTML; }
  var h3 = renderDex('live', 'kt', 2018, 2);   // 유한준 2018 kt (사진 없음, 3글자)
  var h4 = renderDex('live', 'lotte', 2008, 1); // 가르시아 (사진 없음, 4글자)
  var h2 = renderDex('live', 'nc', 2015, 1);    // 해커 (사진 없음, 2글자)
  return { h3: h3, h4: h4, h2: h2 };
})()""")
check('폴백: 3글자 유한준 전체 이름(24px) · 두 글자 잘림 없음', 'font-size:24px">유한준</div>' in r['h3'] and '>유한<' not in r['h3'])
check('폴백: 4글자 가르시아 전체 이름(19px)', 'font-size:19px">가르시아</div>' in r['h4'] and '>가르<' not in r['h4'])
check('폴백: 2글자 해커 전체 이름(30px)', 'font-size:30px">해커</div>' in r['h2'])
check('앱 전체에서 이름 slice(0,2) 폴백 제거', 'name.slice(0, 2)' not in app)

# ================= F. 온보딩(라이브 ★1 지급) =================
ctx4 = boot()
ctx4.eval(CLICK)
r = j(ctx4, """(function(){
  document.getElementById('obName').value = '테스터';
  __click('ob-team', {'data-team': 'kt'});
  var D = KBOLegend.data();
  var rep = D.teams.filter(function(t){ return t.id === 'kt'; })[0].repRetired[0];
  __click('ob-rep', {'data-uid': rep});
  var pre = document.getElementById('view').innerHTML;
  __click('ob-start');
  var s = KBOLegend.save();
  var live = s.roster.filter(function(c){ var d = D.cardByUid[c.card]; return d && d.cardType === 'live'; });
  var names = {}; live.forEach(function(c){ names[D.cardByUid[c.card].name] = (names[D.cardByUid[c.card].name] || 0) + 1; });
  var bad = live.filter(function(c){ return c.star !== 1 || !/-s1$/.test(c.card); }).length;
  var modal = (document.getElementById('modalBody').innerHTML || '');
  var ng = KBOLegend.nextMyGame();
  var sim = KBOLegend.sim(ng.homeId, ng.awayId);
  return { liveN: live.length, repN: s.roster.length - live.length, bad: bad, uniq: Object.keys(names).length, expected: D.live2026ByTeam.kt.length,
    pre: pre, modal: modal, plays: sim.plays.length, hs: sim.hs, as: sim.as, teamP: KBOLegend.teamPower().power };
})()""")
check('온보딩: 2026 라이브 ★1 19장 + 대표 은퇴 ★5 1장', r['liveN'] == r['expected'] == 19 and r['repN'] == 1, (r['liveN'], r['repN'], r['expected']))
check('온보딩 지급 라이브는 전부 ★1 · -s1 UID · 선수 중복 없음', r['bad'] == 0 and r['uniq'] == 19, (r['bad'], r['uniq']))
check('온보딩 안내 문구: 2026 라이브 ★1 선수단 19장', '2026 라이브 ★1 선수단 19장' in r['modal'])
check('온보딩 후 경기 시뮬 정상 동작', r['plays'] > 10 and r['teamP'] > 20, (r['plays'], r['teamP']))

# ================= G. UI 버전/패치노트/기타 문구 =================
r = j(ctx4, """(function(){
  var out = {};
  out.ver = KBOLegend.version;
  out.verTag = document.getElementById('verTag').textContent;
  var u = KBOLegend.ui();
  u.tab = 'mgmt'; u.mgmt.sub = 'patch'; KBOLegend.render();
  out.patch = document.getElementById('view').innerHTML;
  u.mgmt.sub = 'settings'; KBOLegend.render();
  out.settings = document.getElementById('view').innerHTML;
  KBOLegend.setTab('roster'); out.roster = document.getElementById('view').innerHTML;
  KBOLegend.setTab('lineup'); out.lineup = document.getElementById('view').innerHTML;
  KBOLegend.openPage('scout'); out.scout = document.getElementById('pageBody').innerHTML; KBOLegend.setTab('home');
  var c = KBOLegend.save().roster.filter(function(x){ return x.card.indexOf('live-') === 0; })[0];
  KBOLegend.openCardModal(c.uid);
  out.cd = document.getElementById('modalBody').innerHTML;
  __click('modal-close');
  return out;
})()""")
check('버전 표시 v1.2.1 (KBOLegend.version · #verTag)', r['ver'] == 'v1.2.1' and r['verTag'] == 'v1.2.1', (r['ver'], r['verTag']))
p = r['patch']
check('패치노트 최신 v1.2.1 → v1.2.0 → v1.1.0 → v1.0.0 순', 0 <= p.find('v1.2.1') < p.find('v1.2.0') < p.find('v1.1.0') < p.find('v1.0.0'))
check('패치노트 v1.2.1: 성급 분리·5,344장·성급 필터·저장 호환·폴백 이름 항목', all(x in p for x in ['성급별 분리', '5,344장', '3,990', '성급 필터', '자동 호환', '전체 이름']))
check('UI 어디에도 ★1~5 (기본) / 승급 버튼 없음', all('★1~5' not in x and '승급하기' not in x for x in [r['roster'], r['lineup'], r['scout'], r['cd'], r['settings']]))
check('도움말 카드 6종 문구: 라이브 각각 별도 카드 · 총 5,344장', '각각 별도 카드' in r['settings'] and '총 5,344장' in r['settings'])
check('선수관리 헤더 도감 카운트 4자리 콤마 표기', ' / 5,344</b>' in r['roster'], re.findall(r'도감 <b>[^<]+', r['roster']))
check('카드 모달: 라이브 ★1 고정 카드 표시(★1 · 기본 능력치 ×0.70)', '라이브 ★' in r['cd'] and '×0.70' in r['cd'])

print('--- v1.2.1 checks: %d/%d passed ---' % (sum(1 for x in results if x[1]), len(results)))
sys.exit(0 if all(x[1] for x in results) else 1)
