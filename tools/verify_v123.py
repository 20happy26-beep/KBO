#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.2.3 검증 — 스카우트 3종(gg 삭제) · 특별 소집 3탭 · 업적 3탭 · 우승 레전드 승부 10단계/라이브 보상 · 특별 상점(팩 없음) · 저장 마이그레이션."""
import json, re, sys, esprima, quickjs

ROOT = 'kbo-legend-game'
teams = open(f'{ROOT}/data/teams.json', encoding='utf-8').read()
players = open(f'{ROOT}/data/players.json', encoding='utf-8').read()
app = open(f'{ROOT}/app.js', encoding='utf-8').read()
index_html = open(f'{ROOT}/index.html', encoding='utf-8').read()
styles = open(f'{ROOT}/styles.css', encoding='utf-8').read()

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:400]) if detail != '' else ''))

# ---------- 0. 정적 검사 ----------
try:
    esprima.parseScript(app)
    check('esprima 문법 검사 통과', True)
except Exception as e:
    check('esprima 문법 검사 통과', False, e)

check('VERSION v1.2.3', "var VERSION = 'v1.2.3';" in app)
check('index.html v1.2.3 / 캐시버스터 123 / 레전드코인 칩', 'verTag">v1.2.3<' in index_html and 'styles.css?v=123' in index_html and 'app.js?v=123' in index_html and 'id="hdLc"' in index_html)
check('PATCH_NOTES 최상단 v1.2.3 → v1.2.2', 0 <= app.find("version: 'v1.2.3'") < app.find("version: 'v1.2.2'"))
check('가이드 미션(MISSIONS) 제거', 'var MISSIONS' not in app and 'missionDone' not in app and 'claimMission' not in app and 'function nextMission' not in app)

scout_block = app[app.find('var SCOUT_CARDS = ['):app.find('function viewScout()')]
check('SCOUT_CARDS 정확히 3종 (live · season · impact) — gg 없음', "kind: 'live'" in scout_block and "kind: 'season'" in scout_block and "kind: 'impact'" in scout_block and "kind: 'gg'" not in scout_block and scout_block.count('kind: ') == 3)
check('SCOUT_KINDS = live/season/impact · SCOUT_COST 에 gg 없음', "var SCOUT_KINDS = ['live', 'season', 'impact'];" in app and "var SCOUT_COST = { live: 8000000, season: 8000000, impact: 12000000 };" in app)
check('초이스 스타일: scout-grid-3 · CSS 존재', 'scout-grid-3' in app and '.scout-grid.scout-grid-3' in styles)

css_need = ['.ev-hero-top', '.ev-dday', '.ev-period', '.ev-tier', '.ev-tier-ovr', '.ev-lineup', '.ach-prog-row', '.ach-gauge', '.ach-dot', '.ach-tabs', '.call-tabs', '.sp-coin-bar', '.shop-item.special', '.lbox-flash', '.res-ico.ico-lc']
missing = [c for c in css_need if c not in styles]
check('styles.css v1.2.3 신규 클래스 규칙', len(missing) == 0, missing)

check('특별 상점 정의: 팩 없음 · 배지 포함', 'SP_SHOP_ITEMS' in app and '골든 배지' in app and '올스타 배지' in app and 'var SP_SHOP_ITEMS' in app)
sp_block = app[app.find('var SP_SHOP_ITEMS = ['):app.find('// v1.2.3 — 랜덤박스 확률표')]
check('특별 상점 항목에 골든글러브/올스타 "팩" 없음', ('팩' not in sp_block) and ('카드 팩' not in sp_block))

# ---------- 1. quickjs 동적 검증 ----------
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

CLICK = r'''
function __click(act, attrs){
  var fake = { getAttribute: function(k){ if(k === 'data-act') return act; return (attrs && attrs[k] != null) ? String(attrs[k]) : null; }, stopPropagation: function(){} };
  var hs = document._handlers.click || [];
  for (var i = 0; i < hs.length; i++) hs[i]({ target: { closest: function(){ return fake; } } });
}
function __onboard(){
  document.getElementById('obName').value = '테스터';
  __click('ob-team', {'data-team': 'kt'});
  var rep = KBOLegend.data().teams.filter(function(t){ return t.id === 'kt'; })[0].repRetired[0];
  __click('ob-rep', {'data-uid': rep});
  __click('ob-start');
}
function __injectCard(dataUid, tag){
  var D = KBOLegend.data();
  var s = KBOLegend.save();
  var c = { uid: 'test_' + (tag || dataUid), card: dataUid, star: D.cardByUid[dataUid].star, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0, failStreak: 0 };
  s.roster.push(c); s.dex[dataUid] = true;
  return c.uid;
}
'''

ctx = boot()
ctx.eval(CLICK)
ctx.eval('__onboard();')

# --- A. 스카우트 3종 + gg/allstar/national 차단 ---
r = j(ctx, """(function(){
  var out = {};
  out.kinds = KBOLegend.scoutKinds();
  out.spKeys = Object.keys(KBOLegend.scoutCost());
  var save = KBOLegend.save();
  save.res.cash = 999999999; save.res.pt = 999999999;
  out.gg = KBOLegend.scout('gg', 1, false);
  out.as = KBOLegend.scout('allstar', 1, false);
  out.nat = KBOLegend.scout('national', 1, false);
  out.ggPool = KBOLegend.scoutPool('gg').length;
  out.asPool = KBOLegend.scoutPool('allstar').length;
  out.natPool = KBOLegend.scoutPool('national').length;
  KBOLegend.openPage('scout');
  out.html = document.getElementById('pageBody').innerHTML;
  // 10회 할인 라이브 스카우트는 성공해야 함
  var before = save.roster.length;
  var live = KBOLegend.scout('live', 1, false);
  out.liveOk = live.ok; out.liveCount = save.roster.length - before;
  var imp = KBOLegend.scout('impact', 1, false);
  out.impOk = imp.ok; out.impType = imp.ok ? imp.results[0].src.cardType : null;
  out.impactStat = save.stat.impact;
  out.kindBtns = (out.html.match(/data-act=\\"scout\\" data-kind=\\"/g) || []).length;
  return out;
})()""")
check("scoutKinds === ['live','season','impact'] · scoutCost 키 3개", r['kinds'] == ['live', 'season', 'impact'] and sorted(r['spKeys']) == ['impact', 'live', 'season'], (r['kinds'], r['spKeys']))
check('doScout(gg/allstar/national) → ok:false', (not r['gg']['ok']) and (not r['as']['ok']) and (not r['nat']['ok']), (r['gg'], r['as'], r['nat']))
check('scoutPool(gg/allstar/national) 비어 있음', r['ggPool'] == 0 and r['asPool'] == 0 and r['natPool'] == 0, r)
check('스카우트 페이지: 3종 카드만 (gg 카드 없음)', r['kindBtns'] == 6 and 'data-kind="gg"' not in r['html'] and '골든글러브 스카우트' not in r['html'] and r['html'].count('class="scout-card"') == 3, (r['kindBtns'], r['html'].count('class="scout-card"')))
check('라이브/임팩트 스카우트 정상 동작 + impact 통계', r['liveOk'] and r['liveCount'] == 1 and r['impOk'] and r['impType'] == 'impact' and r['impactStat'] >= 1, r)

# --- B. 업적 3탭 렌더 · 받기 ---
r = j(ctx, """(function(){
  var out = {};
  var defs = KBOLegend.achDefs();
  out.tabs = {};
  defs.forEach(function(a){ out.tabs[a.tab] = (out.tabs[a.tab] || 0) + 1; });
  out.total = defs.length;
  out.tabIds = KBOLegend.achTabs().map(function(t){ return t.name; });
  var ui = KBOLegend.ui();
  ui.ach.tab = 'exp';
  KBOLegend.openPage('missions');
  out.expHtml = document.getElementById('pageBody').innerHTML;
  ui.ach.tab = 'play'; KBOLegend.renderPage();
  out.playHtml = document.getElementById('pageBody').innerHTML;
  ui.ach.tab = 'ach'; KBOLegend.renderPage();
  out.achHtml = document.getElementById('pageBody').innerHTML;
  out.ready = [];
  defs.forEach(function(a){ if (KBOLegend.achDone(a) && !KBOLegend.achIsClaimed(a)) out.ready.push(a.id); });
  out.claimable = KBOLegend.achClaimable();
  // 첫 취임 업적 받기
  var save = KBOLegend.save();
  var first = defs.filter(function(a){ return a.tab === 'exp' && KBOLegend.achDone(a); })[0];
  out.first = { id: first.id, name: first.name, reward: first.reward };
  var pt0 = save.res.pt, tc0 = save.res.tc;
  var rc = KBOLegend.achClaim(first.id);
  out.claim = rc.ok;
  out.ptDiff = save.res.pt - pt0; out.tcDiff = save.res.tc - tc0;
  out.claimedFlag = KBOLegend.achIsClaimed(first);
  var again = KBOLegend.achClaim(first.id);
  out.again = again.ok;
  // 홈 알림 점
  KBOLegend.setTab('home');
  out.homeHtml = document.getElementById('view').innerHTML;
  out.claimableAfter = KBOLegend.achClaimable();
  return out;
})()""")
check('업적 3탭: 경험/플레이/달성 · 각각 정의 존재', r['tabIds'] == ['경험', '플레이', '달성'] and r['tabs'].get('exp', 0) >= 8 and r['tabs'].get('play', 0) >= 15 and r['tabs'].get('ach', 0) >= 12, r['tabs'])
check('업적 페이지 3탭 버튼 렌더 (ach-tab national 3개)', r['expHtml'].count('data-act="ach-tab"') == 3 and '경험' in r['expHtml'] and '플레이' in r['expHtml'] and '달성' in r['expHtml'])
check('경험 탭: 진행도 바(cur / target) + [받기] 버튼', 'ach-prog' in r['expHtml'] and ' / 1' in r['expHtml'] and 'data-act="ach-claim"' in r['expHtml'] and '받기' in r['expHtml'])
check('플레이 탭 렌더: 누적 경기/승리/훈련/강화/스카우트/이벤트 승리 항목', all(x in r['playHtml'] for x in ['누적 경기 5경기', '누적 경기 100경기', '누적 승리 70승', '누적 훈련 50회', '누적 강화 30회', '누적 스카우트 100회', '우승 레전드 승부 30승']))
check('달성 탭 렌더: 도감/승격/우승/평균 OVR 항목', all(x in r['achHtml'] for x in ['도감 50장 수집', '도감 1,000장 수집', '아마추어 리그 승격', '월드챔피언십 리그 승격', '리그 우승 5회', '평균 OVR 90 달성']))
check('업적 [받기] 동작: 보상 지급 + 중복 수령 차단', r['claim'] and r['ptDiff'] == r['first']['reward'].get('pt', 0) and r['tcDiff'] == r['first']['reward'].get('tc', 0) and r['claimedFlag'] and not r['again'], r['first'])
check('홈 업적 알림 점: 받을 수 있는 업적 남아 있으면 h2-dot 표시', r['claimableAfter'] > 0 and 'data-act="open-ach"' in r['homeHtml'] and 'h2-dot' in r['homeHtml'].split('data-act="open-ach"')[1][:200], (r['claimableAfter'], r['homeHtml'].count('h2-dot')))

# --- C. 특별 소집 3탭 + 3종 소집 실제 동작 ---
r = j(ctx, """(function(){
  var out = {};
  var D = KBOLegend.data(), save = KBOLegend.save();
  save.res.pt = 500000; save.res.cash = 300000000; save.res.gbadge = 1; save.res.abadge = 1;
  KBOLegend.ui().call.tab = 'national';
  KBOLegend.openPage('special');
  out.html = document.getElementById('pageBody').innerHTML;
  out.tabBtns = (out.html.match(/data-act=\\"call-tab\\"/g) || []).length;
  // 후보가 될 카드 주입: gg/allstar/national 각각 한 명씩 (기본 카드 + 대상 카드)
  function setup(kind){
    var map = kind === 'gg' ? D.ggByName : kind === 'allstar' ? D.allstarByName : D.nationalByName;
    var name = Object.keys(map).sort()[0];
    var target = map[name][map[name].length - 1];
    var baseSrc = D.byType.live.filter(function(c){ return c.name === name && c.star === 1; })[0] || D.byType.live.filter(function(c){ return c.name === name; })[0];
    if (!baseSrc) return null;
    var baseUid = __injectCard(baseSrc.uid, kind + '_base');
    var m1 = __injectCard(baseSrc.uid, kind + '_m1');
    var m2 = __injectCard(baseSrc.uid, kind + '_m2');
    return { name: name, target: target.uid, baseUid: baseUid, m1: m1, m2: m2 };
  }
  var gg = setup('gg'), as = setup('allstar'), nat = setup('national');
  out.setup = { gg: !!gg, as: !!as, nat: !!nat };
  out.ggName = gg && gg.name; out.asName = as && as.name; out.natName = nat && nat.name;
  // 후보 목록 재렌더
  KBOLegend.renderPage();
  out.ggHtml = null;
  // 1) 골든글러브 소집: P 15000 + ₩800만 + 재료 2장
  var pt0 = save.res.pt, cash0 = save.res.cash, n0 = save.roster.length;
  var rgg = KBOLegend.specialCall('gg', gg.baseUid, gg.target, [gg.m1, gg.m2], {});
  out.ggCall = { ok: rgg.ok, msg: rgg.msg || '', pt: pt0 - save.res.pt, cash: cash0 - save.res.cash, nDiff: n0 - save.roster.length, stat: save.stat.ggcall, kind: rgg.kind,
    cardType: rgg.ok ? D.cardByUid[rgg.card.card].cardType : null, star: rgg.ok ? rgg.card.star : null };
  // 2) 올스타 소집: 배지 사용 → 재료 카드 0장 + P 12000 + ₩600만 + 올스타 배지 1
  var pt1 = save.res.pt, cash1 = save.res.cash, ab0 = save.res.abadge;
  var ras = KBOLegend.specialCall('allstar', as.baseUid, as.target, [], { useBadge: true });
  out.asCall = { ok: ras.ok, msg: ras.msg || '', pt: pt1 - save.res.pt, cash: cash1 - save.res.cash, badge: ab0 - save.res.abadge, stat: save.stat.ascall, cardType: ras.ok ? D.cardByUid[ras.card.card].cardType : null };
  // 3) 국가대표 소집: P 20000 + ₩1000만 + 재료 2장
  var pt2 = save.res.pt, cash2 = save.res.cash;
  var rnat = KBOLegend.specialCall('national', nat.baseUid, nat.target, [nat.m1, nat.m2], {});
  out.natCall = { ok: rnat.ok, msg: rnat.msg || '', pt: pt2 - save.res.pt, cash: cash2 - save.res.cash, stat: save.stat.national, cardType: rnat.ok ? D.cardByUid[rnat.card.card].cardType : null };
  // 4) 골든글러브: 배지 사용(재료 1장) + 실패 케이스(재료 부족)
  var g2 = setup('gg');
  var beforeBadge = save.res.gbadge;
  var rggBadge = KBOLegend.specialCall('gg', g2.baseUid, g2.target, [g2.m1], { useBadge: true });
  out.ggBadge = { ok: rggBadge.ok, badgeUsed: beforeBadge - save.res.gbadge, msg: rggBadge.msg || '' };
  var g3 = setup('gg');
  var rggFail = KBOLegend.specialCall('gg', g3.baseUid, g3.target, [], {});
  out.ggFail = { ok: rggFail.ok, msg: rggFail.msg || '' };
  // 5) 모달 렌더 (kind 변경 시 3섹션)
  var g4 = setup('gg');
  KBOLegend.openSpecialModal('gg', g4.name);
  out.modal = document.getElementById('modalBody').innerHTML;
  out.modalTitle = document.getElementById('modalTitle').innerHTML;
  __click('modal-close');
  // 6) 탭별 페이지 렌더 확인
  ['national', 'gg', 'allstar'].forEach(function(k){
    KBOLegend.ui().call.tab = k; KBOLegend.openPage('special');
    out['tab_' + k] = document.getElementById('pageBody').innerHTML;
  });
  return out;
})()""")
check('특별 소집 페이지: 3탭 버튼(data-act=call-tab ×3)', r['tabBtns'] == 3 and all(x in r['html'] for x in ['국가대표 소집', '골든글러브 소집', '올스타 소집']), r['tabBtns'])
check('골든글러브 소집 성공: P 15,000 · ₩800만 · 재료 2장 · ★5 gg', r['ggCall']['ok'] and r['ggCall']['pt'] == 15000 and r['ggCall']['cash'] == 8000000 and r['ggCall']['nDiff'] == 2 and r['ggCall']['stat'] == 1 and r['ggCall']['cardType'] == 'gg' and r['ggCall']['star'] == 5, r['ggCall'])
check('올스타 소집 성공: 배지 사용 → 재료 0장 · P 12,000 · ₩600만 · 배지 1 소모 · ★5 allstar', r['asCall']['ok'] and r['asCall']['pt'] == 12000 and r['asCall']['cash'] == 6000000 and r['asCall']['badge'] == 1 and r['asCall']['stat'] == 1 and r['asCall']['cardType'] == 'allstar', r['asCall'])
check('국가대표 소집 성공: P 20,000 · ₩1,000만 · 재료 2장 · ★5 national', r['natCall']['ok'] and r['natCall']['pt'] == 20000 and r['natCall']['cash'] == 10000000 and r['natCall']['stat'] == 1 and r['natCall']['cardType'] == 'national', r['natCall'])
check('골든 배지 사용 시 재료 카드 1장 면제', r['ggBadge']['ok'] and r['ggBadge']['badgeUsed'] == 1, r['ggBadge'])
check('재료 카드 부족 시 소집 거부 (ok:false)', not r['ggFail']['ok'], r['ggFail'])
check('소집 모달: 기본 카드 · 대상 카드 · 재료 선택 · 배지 버튼 렌더', all(x in r['modal'] for x in ['① 기본 카드', '② 골든글러브 카드 선택', 'call-badge', '③ 재료 카드 선택', 'call-confirm']) and '골든글러브 소집 — ' in r['modalTitle'], r['modalTitle'])
check('3탭 각각 페이지 렌더 (골든 배지/올스타 배지 보유 표시 · 후보)', all(('call-tab' in r['tab_' + k]) for k in ['national', 'gg', 'allstar']) and '골든 배지 보유' in r['tab_gg'] and '올스타 배지 보유' in r['tab_allstar'])

# --- D. 우승 레전드 승부 이벤트 ---
r = j(ctx, """(function(){
  var out = {};
  var tiers = KBOLegend.eventTiers();
  out.n = tiers.length;
  out.names = tiers.map(function(t){ return t.name; });
  out.ovrs = tiers.map(function(t){ return t.ovr; });
  out.coinWin = tiers.map(function(t){ return t.coinWin; });
  out.coinLose = tiers.map(function(t){ return t.coinLose; });
  out.champs = tiers.map(function(t){ return t.champ; });
  out.lineups = tiers.map(function(t, i){
    var lu = KBOLegend.eventLineup(i);
    var bAvg = lu.batters.reduce(function(a,b){return a+b.ovr;},0)/lu.batters.length;
    var spAvg = lu.sp.reduce(function(a,b){return a+b.ovr;},0)/lu.sp.length;
    var rpAvg = lu.rp.reduce(function(a,b){return a+b.ovr;},0)/lu.rp.length;
    return { b: lu.batters.length, sp: lu.sp.length, rp: lu.rp.length, bAvg: bAvg, spAvg: spAvg, rpAvg: rpAvg, first: lu.batters[0].name, pitcher: lu.sp[0].name, p0: lu.sp[0].ovr };
  });
  out.dday = KBOLegend.eventDday();
  KBOLegend.openPage('event');
  out.html = document.getElementById('pageBody').innerHTML;
  out.tierBlocks = (out.html.match(/class=\\"ev-tier\\"/g) || []).length;
  out.sim0 = KBOLegend.eventSim(0);
  out.sim9 = KBOLegend.eventSim(9);
  // 이벤트 기록(승/패) 직접 검증 — 10단계 모두
  var save = KBOLegend.save();
  out.winRec = []; out.loseRec = [];
  tiers.forEach(function(t, i){
    var lc0 = save.res.lc, lb0 = save.res.lbox, ew0 = save.eventWins, ep0 = save.stat.eventPlays;
    var wsim = KBOLegend.eventSim(i); wsim.hs = 9; wsim.as = 1; wsim.winnerId = save.teamId; wsim.draw = false;
    var w = KBOLegend.eventRecord(wsim, { mode: 'event', tier: i });
    out.winRec.push({ lc: save.res.lc - lc0, box: save.res.lbox - lb0, win: w.win, ew: save.eventWins - ew0, ep: save.stat.eventPlays - ep0 });
    var lc1 = save.res.lc, lb1 = save.res.lbox;
    var lsim = KBOLegend.eventSim(i); lsim.hs = 1; lsim.as = 9; lsim.winnerId = null; lsim.draw = false;
    var l = KBOLegend.eventRecord(lsim, { mode: 'event', tier: i });
    out.loseRec.push({ lc: save.res.lc - lc1, box: save.res.lbox - lb1, win: l.win });
  });
  return out;
})()""")
EXPECT_NAMES = ['매우쉬움', '쉬움', '보통', '약간어려움', '어려움', '매우어려움', '마스터3', '마스터2', '마스터1', '월드마스터']
EXPECT_OVR = [40, 50, 60, 70, 80, 90, 100, 110, 120, 130]
EXPECT_WIN = [10, 20, 35, 55, 80, 110, 150, 200, 260, 350]
check('이벤트 10단계 이름 정확', r['n'] == 10 and r['names'] == EXPECT_NAMES, r['names'])
check('이벤트 OVR 40..130 (+10씩) 정확', r['ovrs'] == EXPECT_OVR, r['ovrs'])
check('이벤트 승리 코인 10/20/35/55/80/110/150/200/260/350 · 패배 약 30%', r['coinWin'] == EXPECT_WIN and all(abs(l - round(w * 0.3)) <= 1 for l, w in zip(r['coinLose'], EXPECT_WIN)), r['coinLose'])
check('상대: 실제 한국시리즈 우승팀 10개 (2016~2025)', len(set(r['champs'])) == 10 and all(any(y in c for c in r['champs']) for y in ['2016', '2017', '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025']), r['champs'])
lu_ok = all(x['b'] == 9 and x['sp'] == 5 and x['rp'] == 2 and x['bAvg'] == v and x['spAvg'] == v and x['rpAvg'] == v for x, v in zip(r['lineups'], EXPECT_OVR))
check('10단계 라인업 9타자/선발5/불펜2 · 평균 OVR = 목표 OVR 정확', lu_ok, [(x['bAvg'], x['spAvg'], x['rpAvg']) for x in r['lineups']])
check('이벤트 페이지: 우승 레전드 승부 · 기간 ~ 2027.01.17 · D-day · 10단계 · 특별 상점 링크', ('우승 레전드 승부' in r['html']) and ('~ 2027.01.17' in r['html']) and ('D-' in r['html'] or 'D-DAY' in r['html']) and r['tierBlocks'] == 10 and 'open-spshop' in r['html'] and ('D-' in r['dday']['text']), r['dday'])
check('eventSim(0/9): 상대 라인업 OVR 40/130 · 라이브 시뮬 데이터 반환', r['sim0']['awayName'] == '2018 SK' and r['sim9']['awayName'] == '2017 KIA' and len(r['sim0']['plays']) > 50 and len(r['sim9']['plays']) > 50 and r['sim0']['box']['away']['batters'][0]['name'] == r['lineups'][0]['first'] and r['sim9']['box']['away']['pitchers'][0]['ovr'] == r['lineups'][9]['p0'] and r['sim9']['box']['away']['pitchers'][0]['name'] == r['lineups'][9]['pitcher'], (r['sim0']['awayName'], r['sim9']['awayName'], r['lineups'][9]['p0']))
win_ok = all(w['lc'] == wv and w['box'] == 1 and w['win'] and w['ew'] == 1 and w['ep'] == 1 for w, wv in zip(r['winRec'], EXPECT_WIN))
lose_ok = all(l['lc'] == lv and l['box'] == 0 and not l['win'] for l, lv in zip(r['loseRec'], r['coinLose']))
check('10단계 승리 보상: 레전드 코인 + 랜덤박스 1 + eventWins/eventPlays 증가', win_ok, r['winRec'])
check('10단계 패배 보상: 위로 레전드 코인(약 30%) · 박스 없음', lose_ok, r['loseRec'])

# --- D2. 라이브(matchLoading→Live) 흐름으로 이벤트 1회 + 빠른 시뮬 1회 ---
r = j(ctx, """(function(){
  var out = {};
  var save = KBOLegend.save();
  var tiers = KBOLegend.eventTiers();
  var lc0 = save.res.lc, box0 = save.res.lbox, ep0 = save.stat.eventPlays;
  var liveOpen0 = KBOLegend.live.isOpen();
  KBOLegend.eventStart(9, false);   // setTimeout 스텁 즉시 실행 → matchLoading → Live.open
  out.mlTitle = document.getElementById('mlTitle').textContent;
  out.mlMatch = document.getElementById('mlMatch').textContent;
  out.liveOpened = KBOLegend.live.isOpen();
  // 관전 스킵 → 결과 모달
  KBOLegend.live.skip();
  out.lcDiffLive = save.res.lc - lc0;
  out.boxDiffLive = save.res.lbox - box0;
  out.epDiffLive = save.stat.eventPlays - ep0;
  out.modalTitle = document.getElementById('modalTitle').innerHTML;
  out.modalBody = document.getElementById('modalBody').innerHTML;
  out.liveClosed = !KBOLegend.live.isOpen();
  // 빠른 시뮬: 모든 10단계 순회
  var okAll = true, quickTiers = [], lcSum = 0;
  for (var i = 0; i < 10; i++) {
    var b0 = save.res.lc;
    KBOLegend.eventStart(i, true);
    var d = save.res.lc - b0;
    lcSum += d;
    quickTiers.push(d);
    if (d !== tiers[i].coinWin && d !== tiers[i].coinLose) okAll = false;
  }
  out.quickOk = okAll; out.quickTiers = quickTiers;
  out.quickEp = save.stat.eventPlays - ep0;
  return out;
})()""")
check('관전 도전: matchLoading 제목/매치업 → Live.open → 스킵 시 결과·보상 지급', ('월드마스터' in r['mlTitle']) and ('OVR 130' in r['mlTitle']) and ('2017 KIA' in r['mlMatch']) and r['liveOpened'] and r['liveClosed'] and r['epDiffLive'] == 1 and r['lcDiffLive'] in (350, 105) and r['boxDiffLive'] in (0, 1) and ('우승 레전드 승부' in r['modalBody']) and ('2017 KIA' in r['modalTitle']), (r['mlTitle'], r['lcDiffLive'], r['boxDiffLive'], r['modalTitle']))
check('빠른 시뮬: 10단계 모두 정상 보상 지급', r['quickOk'] and len(r['quickTiers']) == 10 and sum(r['quickTiers']) > 0 and r['quickEp'] == 11, r['quickTiers'])

# --- E. 랜덤박스 ---
r = j(ctx, """(function(){
  var out = {};
  var save = KBOLegend.save();
  save.res.lbox = 60;
  var keys = {}, allOk = true, before = JSON.stringify(save.res);
  for (var i = 0; i < 60; i++) {
    var r = KBOLegend.randomBox();
    if (!r.ok) allOk = false; else keys[r.prize.key] = (keys[r.prize.key] || 0) + 1;
  }
  out.allOk = allOk; out.keys = Object.keys(keys).sort(); out.left = save.res.lbox;
  var none = KBOLegend.randomBox();
  out.none = none.ok;
  return out;
})()""")
check('랜덤박스 60회: 전부 성공 · lbox 0 · 모든 보상 종류(P/₩/훈련/강화/돌파/스카우트/골든배지/올스타배지/보너스코인) 등장', r['allOk'] and r['left'] == 0 and not r['none'] and set(r['keys']) == {'pt', 'cash', 'tc', 'hc', 'lb', 'tk', 'gbadge', 'abadge', 'lc'}, r['keys'])

# --- F. 특별 상점 ---
r = j(ctx, """(function(){
  var out = {};
  var save = KBOLegend.save();
  var items = KBOLegend.spShopItems();
  out.n = items.length;
  out.names = items.map(function(it){ return it.name; });
  out.prices = items.map(function(it){ return it.price.lc; });
  out.hasPack = items.some(function(it){ return it.name.indexOf('팩') >= 0 || it.desc.indexOf('팩') >= 0 || it.name.indexOf('카드') >= 0 && it.give.gg != null; });
  save.res.lc = 1000;
  var lc0 = save.res.lc, tc0 = save.res.tc, lbox0 = save.res.lbox, gb0 = save.res.gbadge, ab0 = save.res.abadge;
  out.buyTc = KBOLegend.specialShop('sp_tc');
  out.buyLbox = KBOLegend.specialShop('sp_lbox');
  out.buyGb = KBOLegend.specialShop('sp_gbadge');
  out.buyAb = KBOLegend.specialShop('sp_abadge');
  out.tcDiff = save.res.tc - tc0; out.lboxDiff = save.res.lbox - lbox0; out.gbDiff = save.res.gbadge - gb0; out.abDiff = save.res.abadge - ab0;
  out.lcSpent = lc0 - save.res.lc;
  save.res.lc = 0;
  out.poor = KBOLegend.specialShop('sp_lb');
  // 상점 탭: 일반/특별 서브탭
  var ui = KBOLegend.ui(); ui.shop.sub = 'normal'; KBOLegend.setTab('shop');
  out.normalHtml = document.getElementById('view').innerHTML;
  ui.shop.sub = 'special'; KBOLegend.render();
  out.specialHtml = document.getElementById('view').innerHTML;
  out.specialText = out.specialHtml.replace(/<[^>]+>/g, ' ');
  KBOLegend.openPage('spshop');
  out.spshopPage = document.getElementById('pageBody').innerHTML;
  return out;
})()""")
check('특별 상점 9종: 훈련/강화 카드 묶음 · 돌파권 · 스카우트권 · 포인트 주머니 · 자금 가방 · 랜덤박스 · 골든 배지 · 올스타 배지',
      r['n'] == 9 and all(x in r['names'] for x in ['훈련 카드 묶음', '강화 카드 묶음', '돌파권', '스카우트권', '포인트 주머니', '자금 가방', '랜덤박스', '골든 배지', '올스타 배지']) and not r['hasPack'], r['names'])
check('특별 상점 구매: 레전드 코인 차감 + 아이템 지급', r['buyTc']['ok'] and r['buyLbox']['ok'] and r['buyGb']['ok'] and r['buyAb']['ok'] and r['tcDiff'] == 5 and r['lboxDiff'] == 1 and r['gbDiff'] == 1 and r['abDiff'] == 1 and r['lcSpent'] == 20 + 40 + 80 + 60, (r['tcDiff'], r['lboxDiff'], r['gbDiff'], r['abDiff'], r['lcSpent']))
check('레전드 코인 부족 시 구매 거부', not r['poor']['ok'], r['poor'])
check('상점: 일반 상점 / 특별 상점 서브탭 + 특별 상점 내용', ('data-v="normal"' in r['normalHtml']) and ('data-v="special"' in r['normalHtml']) and ('특별 상점' in r['specialHtml']) and ('레전드 코인' in r['specialHtml']) and ('sp_gbadge' in r['specialHtml']) and ('sp_abadge' in r['specialHtml']) and ('sp_lbox' in r['specialHtml']) and ('특별 상점' in r['spshopPage']))
check('특별 상점 HTML에 골든글러브/올스타 카드 팩 판매 없음 (안내 문구만)', r['specialText'].count('팩') == 2 and '카드 팩 없음' in r['specialText'] and '골든글러브 · 올스타 카드 팩은 판매하지 않습니다' in r['specialText'] and '골든글러브 팩' not in r['specialText'] and '올스타 팩' not in r['specialText'], r['specialText'].count('팩'))

# --- G. 저장 마이그레이션 (v1.2.2 저장 → v1.2.3) ---
legacy = json.loads(ctx.eval("JSON.stringify(__ls)"))
save_obj = json.loads(legacy['kbo_legend_save_v1'])
# v1.2.2 형태로 되돌림: 새 필드 제거
for k in ['lc', 'lbox', 'gbadge', 'abadge']:
    save_obj['res'].pop(k, None)
save_obj.pop('ach', None)
save_obj.pop('eventWins', None)
save_obj['version'] = 'v1.2.2'
for k in ['ggcall', 'ascall', 'impact', 'attends', 'eventPlays', 'maxRank']:
    save_obj['stat'].pop(k, None)
save_obj['res']['pt'] = 12345
roster_n = len(save_obj['roster'])
legacy['kbo_legend_save_v1'] = json.dumps(save_obj)

ctx2 = boot(legacy)
ctx2.eval(CLICK)
r = j(ctx2, """(function(){
  var save = KBOLegend.save();
  return { version: KBOLegend.version, v: save.version, res: save.res, ach: save.ach, eventWins: save.eventWins,
    stat: save.stat, roster: save.roster.length, pt: save.res.pt,
    claimable: KBOLegend.achClaimable() };
})()""")
check('v1.2.2 저장 호환: 새 재화(lc/lbox/gbadge/abadge) 0 으로 초기화 · 기존 자원/선수단 유지', r['res']['lc'] == 0 and r['res']['lbox'] == 0 and r['res']['gbadge'] == 0 and r['res']['abadge'] == 0 and r['res']['pt'] == 12345 and r['roster'] == roster_n and r['v'] == 'v1.2.3', (r['res'], r['roster'], roster_n))
check('v1.2.2 저장 호환: ach.claimed · eventWins · 새 stat 필드 초기화', isinstance(r['ach'], dict) and isinstance(r['ach'].get('claimed'), dict) and r['eventWins'] == 0 and all(k in r['stat'] for k in ['ggcall', 'ascall', 'impact', 'attends', 'eventPlays', 'maxRank']), (r['ach'], r['stat']))

print('--- v1.2.3 checks: %d/%d passed ---' % (sum(1 for x in results if x[1]), len(results)))
sys.exit(0 if all(x[1] for x in results) else 1)
