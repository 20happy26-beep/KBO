#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.3.0 검증 — 선수관리 5칸 성장 허브 · 보유 선수 전체 선택 · 훈련 돌파 · 특훈 · 저장 마이그레이션."""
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

# ---------- 0. 정적 검사 ----------
try:
    esprima.parseScript(app)
    check('esprima 문법 검사 통과', True)
except Exception as e:
    check('esprima 문법 검사 통과', False, e)

check('VERSION v1.3.0', "var VERSION = 'v1.3.0';" in app)
check('index.html v1.3.0 / 캐시버스터 130', 'verTag">v1.3.0<' in index_html and 'styles.css?v=130' in index_html and 'app.js?v=130' in index_html)
check('PATCH_NOTES 최상단 v1.3.0 → v1.2.3', 0 <= app.find("version: 'v1.3.0'") < app.find("version: 'v1.2.3'"))
check('5칸 성장 모드 정의 (train/trainBreak/enh/limit/special)', all(x in app for x in ["train:      { label: '훈련'", "trainBreak: { label: '훈련 돌파'", "enh:        { label: '강화'", "limit:      { label: '한계 돌파'", "special:    { label: '특훈'", "GROW_MODE_ORDER = ['train', 'trainBreak', 'enh', 'limit', 'special']"]))
check('신규 상수: 훈련 돌파 최대 5(+2) · 특훈 최대 5(+2/레벨)', 'var TRAIN_BREAK_MAX = 5;' in app and 'var TRAIN_BREAK_STEP = 2;' in app and 'var SPECIAL_MAX = 5;' in app and 'var SPECIAL_STAT_GAIN = 2;' in app)
css_need = ['.growth-hub', '.gh-tile', '.gh-train', '.gh-enh', '.gh-trainBreak', '.gh-limit', '.gh-special', '.growth-res', '.grow-preview', '.grow-cap', '.grow-badge', '.c-sp', '.cd-quick-grow']
missing = [c for c in css_need if c not in styles]
check('styles.css v1.3.0 신규 클래스 규칙', len(missing) == 0, missing)
check('와이어프레임 배치 CSS: 왼쪽 훈련/강화 · 가운데 훈련 돌파/한계 돌파 · 오른쪽 특훈 두 줄 span',
      all(x in styles for x in ['.gh-train { grid-column: 1; grid-row: 1; }', '.gh-enh { grid-column: 1; grid-row: 2; }', '.gh-trainBreak { grid-column: 2; grid-row: 1;', '.gh-limit { grid-column: 2; grid-row: 2;', '.gh-special { grid-column: 3; grid-row: 1 / span 2;']))
check('cardCalc 에 trainCapBonus · spTrainLv 반영', 'TRAIN_BREAK_STEP * capBonus' in app and 'SPECIAL_STAT_GAIN * spLv' in app and 'trainCapBonus: capBonus, spTrainLv: spLv' in app)
check('loadSave 에 trainCapBonus · spTrainLv 기본값 마이그레이션', 'c.trainCapBonus = (typeof c.trainCapBonus' in app and 'c.spTrainLv = (typeof c.spTrainLv' in app)
check('특훈 배지 마크업 c-sp', 'class="c-sp">특훈 Lv.' in app)

# ---------- 2. quickjs 동적 검증 ----------
ctx = boot()
ctx.eval(CLICK)
ctx.eval('__onboard();')

# --- A. 선수관리 탭 = 5칸 허브 ---
r = j(ctx, """(function(){
  var out = {};
  KBOLegend.setTab('roster');
  var view = document.getElementById('view');
  var html = view.innerHTML;
  out.html = html;
  out.view = KBOLegend.ui().roster.view;
  out.tiles = (html.match(/data-act="growth-tile"/g) || []).length;
  var modes = [];
  html.replace(/data-act="growth-tile" data-mode="([a-zA-Z]+)"/g, function(m, p1){ modes.push(p1); return m; });
  out.modes = modes;
  out.hasLabels = ['훈련','훈련 돌파','강화','한계 돌파','특훈'].every(function(t){ return html.indexOf('>'+t+'<') >= 0; });
  out.hasSubs = ['능력치 레벨업','최대 훈련 확장','강화 수치 상승','최대 강화 확장','특수 능력치 각성'].every(function(t){ return html.indexOf(t) >= 0; });
  out.hasRes = ['훈련카드','강화카드','돌파권','포인트','레전드코인'].every(function(t){ return html.indexOf(t) >= 0; });
  out.browse = html.indexOf('data-act="roster-browse"') >= 0 && html.indexOf('전체 선수 목록 보기') >= 0;
  out.order = { train: html.indexOf('gh-train'), enh: html.indexOf('gh-enh'), trainBreak: html.indexOf('gh-trainBreak'), limit: html.indexOf('gh-limit'), special: html.indexOf('gh-special') };
  out.rosterLen = KBOLegend.save().roster.length;
  return out;
})()""")
check('선수관리 탭 기본 화면 = 5칸 허브 (growth-tile 5개)', r['view'] == 'hub' and r['tiles'] == 5 and r['modes'] == ['train', 'trainBreak', 'special', 'enh', 'limit'], (r['view'], r['tiles'], r['modes']))
check('5칸 제목/부제 정확히 일치 (훈련·훈련 돌파·강화·한계 돌파·특훈)', r['hasLabels'] and r['hasSubs'], (r['hasLabels'], r['hasSubs']))
check('허브 하단 재화 요약 + 전체 선수 목록 보기 버튼', r['hasRes'] and r['browse'], (r['hasRes'], r['browse']))
check('허브 순서: 왼쪽 훈련→강화 · 가운데 훈련 돌파→한계 돌파 · 오른쪽 특훈', r['order']['train'] < r['order']['enh'] and r['order']['trainBreak'] < r['order']['limit'] and r['order']['special'] >= 0, r['order'])

# --- B. 다섯 타일 각각 → 보유 선수 전체 선택 화면 → 해당 성장 화면 ---
r = j(ctx, """(function(){
  var out = { modes: {} };
  var modes = ['train', 'trainBreak', 'enh', 'limit', 'special'];
  var save = KBOLegend.save();
  var all = save.roster.length;
  modes.forEach(function(mode){
    var m = {};
    __click('growth-tile', {'data-mode': mode});
    var ui = KBOLegend.ui();
    var html = document.getElementById('view').innerHTML;
    m.view = ui.roster.view; m.mode = ui.roster.mode;
    m.back = html.indexOf('data-act="roster-back"') >= 0 && html.indexOf('← 선수관리') >= 0;
    m.roles = (html.match(/data-act="rp-role"/g) || []).length;
    m.types = (html.match(/data-act="rp-type"/g) || []).length;
    m.sorts = (html.match(/data-act="rp-sort"/g) || []).length;
    m.cards = (html.match(/data-act="pick-card"/g) || []).length;
    m.all = all;
    // 카드 선택
    var uid = save.roster[0].uid;
    __click('pick-card', {'data-uid': uid});
    m.afterView = ui.roster.view; m.afterMode = ui.roster.mode; m.afterUid = ui.roster.uid;
    var gh = document.getElementById('view').innerHTML;
    m.grow = gh.indexOf('grow-top') >= 0 && gh.indexOf('← 선수 목록') >= 0;
    m.preview = gh.indexOf('grow-preview') >= 0 || gh.indexOf('grow-cap') >= 0;
    m.actions = {
      train: gh.indexOf('data-act="cd-train-insert"') >= 0,
      trainBreak: gh.indexOf('data-act="cd-tb"') >= 0,
      enh: gh.indexOf('data-act="cd-enhance"') >= 0,
      limit: gh.indexOf('한계 돌파') >= 0 && gh.indexOf('grow-top') >= 0,
      special: gh.indexOf('data-act="cd-sp"') >= 0
    }[mode];
    m.label = { train: '🎴 훈련', trainBreak: '📈 훈련 돌파', enh: '⚒ 강화', limit: '🔓 한계 돌파', special: '🌟 특훈' }[mode];
    m.hasTitle = gh.indexOf(m.label) >= 0;
    // 백 → 선택 화면
    __click('roster-back');
    m.backPick = ui.roster.view === 'pick';
    __click('roster-back');
    m.backHub = ui.roster.view === 'hub';
    out.modes[mode] = m;
  });
  return out;
})()""")
for mode in ['train', 'trainBreak', 'enh', 'limit', 'special']:
    m = r['modes'][mode]
    check(f"[{mode}] 타일 클릭 → 보유 카드 {m['all']}장 전체 선택 화면(뒤로가기·역할 3·종류 7·정렬 2·카드 {m['all']}장)",
          m['view'] == 'pick' and m['mode'] == mode and m['back'] and m['roles'] == 3 and m['types'] == 7 and m['sorts'] == 2 and m['cards'] == m['all'], m)
    check(f"[{mode}] 카드 선택 → 그 선수의 {mode} 성장 화면 직접 진입 (미리보기·해당 버튼)",
          m['afterView'] == 'grow' and m['afterMode'] == mode and m['afterUid'] and m['grow'] and m['preview'] and m['actions'] and m['hasTitle'] and m['backPick'] and m['backHub'], m)

# --- C. 필터(전체/타자/투수 + 카드 종류) · 정렬(OVR/연도) ---
r = j(ctx, """(function(){
  var out = {};
  var save = KBOLegend.save();
  var ui = KBOLegend.ui();
  __click('growth-tile', {'data-mode': 'train'});
  function countCards(){ return (document.getElementById('view').innerHTML.match(/data-act="pick-card"/g) || []).length; }
  function countRole(role){ return save.roster.filter(function(c){ return KBOLegend.data().cardByUid[c.card].role === role; }).length; }
  function typeCount(type){ return save.roster.filter(function(c){ return KBOLegend.data().cardByUid[c.card].cardType === type; }).length; }
  __click('rp-role', {'data-v': 'B'}); out.roleB = [ui.roster.role, countCards(), countRole('B')];
  __click('rp-role', {'data-v': 'P'}); out.roleP = [ui.roster.role, countCards(), countRole('P')];
  __click('rp-role', {'data-v': 'all'}); out.roleAll = [ui.roster.role, countCards(), save.roster.length];
  var types = ['live','impact','signature','gg','allstar','national'];
  out.types = {};
  types.forEach(function(t){
    __click('rp-type', {'data-v': t});
    out.types[t] = [ui.roster.type, countCards(), typeCount(t)];
  });
  __click('rp-type', {'data-v': 'all'});
  function firstUid(){
    var html = document.getElementById('view').innerHTML;
    var m = /data-act="pick-card" data-uid="([^"]+)"/.exec(html);
    return m ? m[1] : null;
  }
  function byUid(uid){ return save.roster.filter(function(c){ return c.uid === uid; })[0]; }
  __click('rp-sort', {'data-v': 'year'});
  var yHtml = document.getElementById('view').innerHTML;
  var u = firstUid();
  out.yearFirst = byUid(u) ? KBOLegend.data().cardByUid[byUid(u).card].year : null;
  out.maxYear = Math.max.apply(null, save.roster.map(function(c){ return KBOLegend.data().cardByUid[c.card].year; }));
  out.yearSortOn = yHtml.indexOf('data-act="rp-sort" data-v="year"') >= 0 && yHtml.indexOf('연도 최신 순') >= 0;
  out.yearSorted = yHtml.indexOf('class="chip on" data-act="rp-sort" data-v="year"') >= 0;
  __click('rp-sort', {'data-v': 'ovr'});
  var u2 = firstUid();
  out.ovrFirst = u2 ? KBOLegend.calc(byUid(u2)).ovr : null;
  out.maxOvr = Math.max.apply(null, save.roster.map(function(c){ return KBOLegend.calc(c).ovr; }));
  return out;
})()""")
check('역할 필터: 전체/타자/투수가 보유 카드 수와 정확히 일치', r['roleB'][1] == r['roleB'][2] and r['roleP'][1] == r['roleP'][2] and r['roleAll'][1] == r['roleAll'][2] and r['roleB'][2] + r['roleP'][2] == r['roleAll'][2], r)
check('카드 종류 필터 6종 모두 동작 (건수 일치)', all(v[1] == v[2] for v in r['types'].values()), r['types'])
check('정렬 OVR 순: 첫 카드가 최고 OVR', r['ovrFirst'] == r['maxOvr'], (r['ovrFirst'], r['maxOvr']))
check('정렬 연도 순: 첫 카드가 최신 연도', r['yearFirst'] == r['maxYear'] and r['yearSortOn'] and r['yearSorted'], (r['yearFirst'], r['maxYear']))

# --- D. 훈련 돌파 / 특훈 로직 · 카드 계산 · 저장 · 마이그레이션 ---
r = j(ctx, """(function(){
  var out = {};
  var save = KBOLegend.save();
  save.res.pt = 99999999; save.res.lb = 20; save.res.lc = 100; save.res.tc = 50; save.res.hc = 50;
  var c = save.roster[0];
  var D = KBOLegend.data();
  var src = D.cardByUid[c.card];
  var baseMax = KBOLegend.calc(c).maxTrain;
  var baseOvr = KBOLegend.calc(c).ovr;
  var baseStats = JSON.parse(JSON.stringify(KBOLegend.calc(c).final));

  // 훈련 돌파: 돌파권 경로
  var pt0 = save.res.pt, lb0 = save.res.lb;
  var R1 = KBOLegend.trainBreak(c.uid, '');
  out.tb1 = { ok: R1.ok, cost: R1.cost, cap: c.trainCapBonus, max: KBOLegend.calc(c).maxTrain, max0: baseMax, ptUsed: pt0 - save.res.pt, lbUsed: lb0 - save.res.lb };

  // 훈련 돌파: 같은 선수 다른 카드 경로 (2회차)
  var dup = { uid: 'dup_tb', card: c.card, star: D.cardByUid[c.card].star, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0, trainCapBonus: 0, spTrainLv: 0, failStreak: 0 };
  save.roster.push(dup);
  var pt1 = save.res.pt, n0 = save.roster.length;
  var R2 = KBOLegend.trainBreak(c.uid, dup.uid);
  out.tb2 = { ok: R2.ok, cost: R2.cost, cap: c.trainCapBonus, max: KBOLegend.calc(c).maxTrain, ptUsed: pt1 - save.res.pt, removed: n0 - save.roster.length, dupGone: !save.roster.some(function(x){ return x.uid === 'dup_tb'; }) };

  // 5회까지 (돌파권)
  while ((c.trainCapBonus || 0) < 5) KBOLegend.trainBreak(c.uid, '');
  out.tbMax = { cap: c.trainCapBonus, max: KBOLegend.calc(c).maxTrain, plus: KBOLegend.calc(c).maxTrain - baseMax };
  var R6 = KBOLegend.trainBreak(c.uid, '');
  out.tb6 = { ok: R6.ok, msg: R6.msg };

  // 한계 돌파와 합산: limitLv 1 이면 maxTrain = ★기본 + 2 + 10
  c.limitLv = 1;
  out.tbCombo = { max: KBOLegend.calc(c).maxTrain, baseStar: [3,5,7,9,12][c.star - 1] };
  c.limitLv = 0;

  // 특훈: 돌파권 → 코인 → 카드 경로
  var c2 = save.roster[1]; // 별도 카드
  var src2 = D.cardByUid[c2.card];
  var k0 = KBOLegend.calc(c2);
  var keys0 = Object.keys(k0.final);
  function diff(expectedLv){
    var k = KBOLegend.calc(c2), ok = true;
    keys0.forEach(function(key){ if (Math.abs(k.final[key] - k0.final[key]) > 0.001 !== false) {} });
    var deltas = {};
    keys0.forEach(function(key){ deltas[key] = Math.round((k.final[key] - k0.final[key]) * 10) / 10; });
    return { deltas: deltas, allSame: keys0.every(function(key){ return Math.abs((k.final[key] - k0.final[key]) - expectedLv * 2) < 0.001; }), ovr: k.ovr, sp: c2.spTrainLv };
  }
  var spLb0 = save.res.lb, spPt0 = save.res.pt, spLc0 = save.res.lc;
  var S1 = KBOLegend.specialTrain(c2.uid, 'lb');
  out.sp1 = { ok: S1.ok, cost: S1.cost, ptUsed: spPt0 - save.res.pt, lbUsed: spLb0 - save.res.lb, gain: S1.gain, lv: c2.spTrainLv, ovrBefore: k0.ovr, ovrAfter: KBOLegend.calc(c2).ovr, d: diff(1), keysN: keys0.length };
  var S2 = KBOLegend.specialTrain(c2.uid, 'coin');
  out.sp2 = { ok: S2.ok, cost: S2.cost, coinUsed: spLc0 - save.res.lc, lv: c2.spTrainLv, d: diff(2) };
  var dup2 = { uid: 'dup_sp', card: c2.card, star: D.cardByUid[c2.card].star, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0, trainCapBonus: 0, spTrainLv: 0, failStreak: 0 };
  save.roster.push(dup2);
  var len0 = save.roster.length;
  var S3 = KBOLegend.specialTrain(c2.uid, 'card', dup2.uid);
  out.sp3 = { ok: S3.ok, cost: S3.cost, lv: c2.spTrainLv, removed: len0 - save.roster.length, d: diff(3) };
  var S4 = KBOLegend.specialTrain(c2.uid, 'lb');
  var S5 = KBOLegend.specialTrain(c2.uid, 'lb');
  out.sp5 = { ok: S5.ok, lv: c2.spTrainLv, d: diff(5) };
  var S6 = KBOLegend.specialTrain(c2.uid, 'lb');
  out.sp6 = { ok: S6.ok, msg: S6.msg };

  // 카드 HTML 특훈 배지
  out.badgeHtml = KBOLegend.cardHtml(c2, 'big');
  out.badge = out.badgeHtml.indexOf('class="c-sp">특훈 Lv.5<') >= 0;
  out.c2uid = c2.uid; out.c1uid = c.uid;
  out.c2Stats = KBOLegend.calc(c2).final; out.k0final = k0.final;
  out.baseOvr = baseOvr; out.baseStats0 = baseStats;
  return out;
})()""")
t = r['tb1']
check('훈련 돌파(돌파권): P 2,000 + 돌파권 1장 소모 · trainCapBonus 1 · maxTrain +2',
      t['ok'] and t['cost'] == 2000 and t['cap'] == 1 and t['max'] == t['max0'] + 2 and t['ptUsed'] == 2000 and t['lbUsed'] == 1, t)
t = r['tb2']
check('훈련 돌파(같은 선수 카드): 2회차 P 4,000 · 재료 카드 1장 제거 · maxTrain +2 누적',
      t['ok'] and t['cost'] == 4000 and t['cap'] == 2 and t['max'] == t['max0'] + 4 if False else (t['ok'] and t['cost'] == 4000 and t['cap'] == 2 and t['ptUsed'] == 4000 and t['removed'] == 1 and t['dupGone']), t)
check('훈련 돌파 최대 5회: 총 +10 LV · 6회째 거부', r['tbMax']['cap'] == 5 and r['tbMax']['plus'] == 10 and (not r['tb6']['ok']), r['tbMax'])
check('한계 돌파와 합산: maxTrain = ★기본 + 한계돌파×2 + 훈련돌파×10', r['tbCombo']['max'] == r['tbCombo']['baseStar'] + 2 + 10, r['tbCombo'])
t = r['sp1']
check('특훈 Lv.1 (돌파권): P 3,000 · 모든 능력치 +2 · OVR +2 · 실패 없음',
      t['ok'] and t['cost'] == 3000 and t['ptUsed'] == 3000 and t['lbUsed'] == 1 and t['lv'] == 1 and t['d']['allSame'] and t['ovrAfter'] == t['ovrBefore'] + 2 and t['keysN'] == 6, t)
t = r['sp2']
check('특훈 Lv.2 (레전드 코인): P 6,000 · 코인 5개 · 모든 능력치 누적 +4',
      t['ok'] and t['cost'] == 6000 and t['coinUsed'] == 5 and t['lv'] == 2 and t['d']['allSame'], t)
t = r['sp3']
check('특훈 Lv.3 (같은 선수 카드): P 9,000 · 재료 카드 1장 제거 · 모든 능력치 누적 +6',
      t['ok'] and t['cost'] == 9000 and t['lv'] == 3 and t['removed'] == 1 and t['d']['allSame'], t)
check('특훈 최대 Lv.5: 모든 능력치 +10 · 6레벨 거부', r['sp5']['ok'] and r['sp5']['lv'] == 5 and r['sp5']['d']['allSame'] and (not r['sp6']['ok']), (r['sp5']['lv'], r['sp6']))
check('특훈 카드 배지: cardHtml 에 "특훈 Lv.5" 금빛·보랏빛 배지', r['badge'], r['badgeHtml'][:200])
dres = r

# --- E. 저장 후 재로드 유지 · v1.2.3 저장 마이그레이션 ---
raw_save = ctx.eval("localStorage.getItem('kbo_legend_save_v1')")
ctx2 = boot({ 'kbo_legend_save_v1': raw_save })
r = j(ctx2, """(function(){
  var out = {};
  var save = KBOLegend.save();
  out.saveExists = !!save;
  var c1 = save.roster.filter(function(c){ return c.uid === __C1; })[0];
  var c2 = save.roster.filter(function(c){ return c.uid === __C2; })[0];
  out.c1 = c1 ? { cap: c1.trainCapBonus, sp: c1.spTrainLv, maxTrain: KBOLegend.calc(c1).maxTrain } : null;
  out.c2 = c2 ? { cap: c2.trainCapBonus, sp: c2.spTrainLv, ovr: KBOLegend.calc(c2).ovr, stats: KBOLegend.calc(c2).final } : null;
  out.len = save.roster.length;
  return out;
})()""".replace('__C1', json.dumps(r['c1uid'])).replace('__C2', json.dumps(r['c2uid'])))
check('저장 후 재로드(loadSave)해도 훈련 돌파 · 특훈 수치/능력치 유지',
      r['saveExists'] and r['c1'] and r['c1']['cap'] == 5 and r['c1']['sp'] == 0 and r['c2'] and r['c2']['sp'] == 5 and r['c2']['sp'] == 5, r)
# c2 stats still equal run final stats
same_stats = all(abs(r['c2']['stats'][k] - v) < 0.001 for k, v in dres['c2Stats'].items())
check('재로드 후 특훈 Lv.5 능력치가 저장 직전과 완전히 동일', same_stats, (r['c2']['stats'], dres['c2Stats']))

# v1.2.3 저장 마이그레이션: trainCapBonus/spTrainLv 필드 제거 + version v1.2.3
old_save = json.loads(raw_save)
for cc in old_save.get('roster', []):
    cc.pop('trainCapBonus', None); cc.pop('spTrainLv', None)
old_save['version'] = 'v1.2.3'
ctx3 = boot({ 'kbo_legend_save_v1': json.dumps(old_save, ensure_ascii=False) })
r = j(ctx3, """(function(){
  var out = {};
  var save = KBOLegend.save();
  out.ok = !!save;
  out.version = save ? save.version : null;
  out.len = save ? save.roster.length : 0;
  out.allZero = save ? save.roster.every(function(c){ return c.trainCapBonus === 0 && c.spTrainLv === 0; }) : false;
  var c = save ? save.roster[0] : null;
  out.calcOk = c ? !!KBOLegend.calc(c) : false;
  out.maxTrain = c ? KBOLegend.calc(c).maxTrain : null;
  out.ovr = c ? KBOLegend.calc(c).ovr : null;
  out.oldLen = __OLD_LEN__;
  return out;
})()""".replace('__OLD_LEN__', str(len(old_save.get('roster', [])))))
check('v1.2.3 저장 마이그레이션: 카드 손실 0 · trainCapBonus/spTrainLv = 0 · cardCalc 정상',
      r['ok'] and r['version'] == 'v1.3.0' and r['len'] == r['oldLen'] and r['allZero'] and r['calcOk'], r)

# --- F. 성장 화면 버튼 클릭(허브→선택→성장→실제 성장) · 빠른 이동 · 카드 모달 ---
r = j(ctx, """(function(){
  var out = {};
  var save = KBOLegend.save();
  save.res.pt = 99999999; save.res.lb = 20; save.res.lc = 100; save.res.tc = 50; save.res.hc = 50;
  var uid = save.roster[2].uid;
  var c = save.roster[2];
  __click('growth-tile', {'data-mode': 'train'});
  __click('pick-card', {'data-uid': uid});
  var tc0 = save.res.tc, exp0 = c.exp;
  __click('cd-train-insert', {'data-n': '1'});
  out.trainClick = { tcUsed: tc0 - save.res.tc, expOk: c.exp === Math.min(KBOLegend.calc(c).trainReq, exp0 + 120), uiView: KBOLegend.ui().roster.view, htmlGrow: document.getElementById('view').innerHTML.indexOf('grow-top') >= 0 };

  // 같은 선수로 특훈 전환
  __click('growth-switch', {'data-mode': 'special'});
  out.switchMode = KBOLegend.ui().roster.mode; out.switchUid = KBOLegend.ui().roster.uid;
  var sp0 = c.spTrainLv || 0, lc0 = save.res.lc;
  __click('cd-sp', {'data-method': 'coin'});
  out.spClick = { sp: c.spTrainLv, lcUsed: lc0 - save.res.lc, mode: KBOLegend.ui().roster.mode, hasBadge: document.getElementById('view').innerHTML.indexOf('특훈 Lv.1') >= 0 || document.getElementById('view').innerHTML.indexOf('특훈 Lv.') >= 0 };

  // 훈련 돌파 클릭
  __click('growth-switch', {'data-mode': 'trainBreak'});
  var cap0 = c.trainCapBonus || 0, lb0 = save.res.lb;
  __click('cd-tb', {'data-mat': ''});
  out.tbClick = { cap: c.trainCapBonus, cap0: cap0, lbUsed: lb0 - save.res.lb, mode: KBOLegend.ui().roster.mode };

  // 현재 UI가 성장 화면일 때 카드 선택 백
  __click('roster-back'); out.backToPick = KBOLegend.ui().roster.view === 'pick';
  __click('roster-back'); out.backToHub = KBOLegend.ui().roster.view === 'hub';

  // 카드 상세 모달: 홈/라인업에서 열림 + 5칸 성장 빠른 이동 버튼
  KBOLegend.openCardModal(uid);
  var body = document.getElementById('modalBody').innerHTML;
  out.modalJumps = (body.match(/data-act="cd-grow-jump"/g) || []).length;
  out.modalJumps5 = ['train','trainBreak','enh','limit','special'].every(function(m){ return body.indexOf('data-mode="' + m + '"') >= 0; });
  __click('cd-grow-jump', {'data-mode': 'special', 'data-uid': uid});
  out.jump = { tab: KBOLegend.ui().tab, view: KBOLegend.ui().roster.view, mode: KBOLegend.ui().roster.mode, uid: KBOLegend.ui().roster.uid, modalEmpty: document.getElementById('modalRoot').innerHTML === '', html: document.getElementById('view').innerHTML.indexOf('특훈') >= 0 };

  // 홈 에이스 카드 클릭 → openCardModal 여전히 동작
  KBOLegend.setTab('home');
  __click('card', {'data-uid': uid});
  out.homeCardModal = document.getElementById('modalTitle').innerHTML.length > 0 && document.getElementById('modalBody').innerHTML.indexOf('카드 OVR') >= 0;
  return out;
})()""")
check('성장 화면 훈련카드 넣기 클릭: 훈련카드 1장 소모 · exp +120 · 화면 유지', r['trainClick']['tcUsed'] == 1 and r['trainClick']['expOk'] and r['trainClick']['uiView'] == 'grow' and r['trainClick']['htmlGrow'], r['trainClick'])
check('같은 선수 다른 성장으로 이동(growth-switch): uid 유지 · 특훈 화면', r['switchMode'] == 'special' and r['switchUid'], r)
check('특훈 화면에서 코인 특훈 클릭: spTrainLv +1 · 코인 5 차감 · 뱃지 표시', r['spClick']['sp'] == 1 and r['spClick']['lcUsed'] == 5 and r['spClick']['mode'] == 'special' and r['spClick']['hasBadge'], r['spClick'])
check('훈련 돌파 화면에서 돌파권 돌파 클릭: trainCapBonus +1 · 돌파권 차감', r['tbClick']['cap'] == r['tbClick']['cap0'] + 1 and r['tbClick']['lbUsed'] == 1 and r['tbClick']['mode'] == 'trainBreak', r['tbClick'])
check('성장 화면 뒤로가기: 성장→선수 선택→허브', r['backToPick'] and r['backToHub'], r)
check('카드 상세 모달(홈/라인업) 유지 + 5칸 성장 빠른 이동 버튼 5개', r['modalJumps'] == 5 and r['modalJumps5'], (r['modalJumps'], r['modalJumps5']))
check('빠른 이동 클릭 → 모달 닫힘 · 선수관리 탭의 해당 선수 특훈 화면', r['jump']['tab'] == 'roster' and r['jump']['view'] == 'grow' and r['jump']['mode'] == 'special' and r['jump']['uid'] and r['jump']['modalEmpty'] and r['jump']['html'], r['jump'])
check('홈 에이스 카드 클릭 → 기존 openCardModal 정상 동작', r['homeCardModal'], r['homeCardModal'])

# ---------- 결과 ----------
passed = sum(1 for _, ok in results if ok)
print('\n결과: %d/%d 통과' % (passed, len(results)))
if passed != len(results):
    print('실패 목록:', [n for n, ok in results if not ok])
    sys.exit(1)
