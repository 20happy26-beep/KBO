#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.4.0 검증 — 쿠폰 모달 스포일러 제거 · 선수관리 잠재력 타일 · 잠재력 25단계×5종×4등급 ·
홈 플레이 모드 선택 모달 · 잠재력 배지 던전(요일 오픈·12단계 등급) · 강화 배지 차감/저장 · v1.3.1 마이그레이션."""
import json, re, sys, esprima, quickjs

ROOT = 'kbo-legend-game'
teams = open(f'{ROOT}/data/teams.json', encoding='utf-8').read()
players = open(f'{ROOT}/data/players.json', encoding='utf-8').read()
app = open(f'{ROOT}/app.js', encoding='utf-8').read()
index_html = open(f'{ROOT}/index.html', encoding='utf-8').read()
styles = open(f'{ROOT}/styles.css', encoding='utf-8').read()
readme = open(f'{ROOT}/README.md', encoding='utf-8').read()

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
function __keydown(key, id){
  var hs = document._handlers.keydown || [];
  for (var i = 0; i < hs.length; i++) hs[i]({ key: key, target: { id: id }, preventDefault: function(){} });
}
function __onboard(){
  document.getElementById('obName').value = '테스터';
  __click('ob-team', {'data-team': 'kt'});
  var rep = KBOLegend.data().teams.filter(function(t){ return t.id === 'kt'; })[0].repRetired[0];
  __click('ob-rep', {'data-uid': rep});
  __click('ob-start');
}
function __resNum(){ var r = KBOLegend.save().res, o = {}; Object.keys(r).forEach(function(k){ if (typeof r[k] === 'number') o[k] = r[k]; }); return o; }
function __res(){ return JSON.parse(JSON.stringify(KBOLegend.save().res)); }
function __setCoupon(v){ document.getElementById('couponCode').value = v; }
function __numDelta(a, b){ var d = {}; Object.keys(b).forEach(function(k){ if (b[k] !== (a[k] || 0)) d[k] = b[k] - (a[k] || 0); }); return d; }
'''

def fresh():
    ctx = boot()
    ctx.eval(CLICK)
    ctx.eval('__onboard();')
    return ctx

EXPECT_REWARD = {'pt': 20260, 'cash': 20260000, 'tk': 2, 'lb': 1, 'tc': 3, 'hc': 3}
EXPECT_TIERS = ['E','D-','D','D+','C-','C','C+','B-','B','B+','A-','A','A+','R-','R','R+','S-','S','S+','SS-','SS','SS+','SR-','SR','SR+']
EXPECT_GRADES = ['하급','중급','상급','최상급']

# ---------- 0. 정적 검사 ----------
try:
    esprima.parseScript(app)
    check('esprima 문법 검사 통과', True)
except Exception as e:
    check('esprima 문법 검사 통과', False, e)

check("VERSION = 'v1.4.0'", "var VERSION = 'v1.4.0';" in app)
check('app.js 헤더 주석 v1.4.0', 'KBO경영 - 더 레전드 — v1.4.0' in app[:200])
check('index.html v1.4.0 / 캐시버스터 140', 'verTag">v1.4.0<' in index_html and 'styles.css?v=140' in index_html and 'app.js?v=140' in index_html)
check('PATCH_NOTES 최상단 v1.4.0 → v1.3.1', 0 <= app.find("version: 'v1.4.0'") < app.find("version: 'v1.3.1'"))
check('README v1.4.0 반영', '# ⚾ KBO경영 - 더 레전드 — v1.4.0' in readme)

m = re.search(r'var POT_TIERS = \[(.*?)\];', app)
src_tiers = [x.strip().strip("'") for x in m.group(1).split(',')] if m else []
check('POT_TIERS 소스 = 25단계 정확한 순서', src_tiers == EXPECT_TIERS, src_tiers)

css_need = ['.gh-pot', '.pot-card', '.pot-tab', '.pd-stages', '.pd-stage', '.playmode-card', '.pot-badge', '.gh-special { grid-row: 1 / span 3; }']
missing = [c for c in css_need if c not in styles]
check('styles.css v1.4.0 신규 클래스 규칙', len(missing) == 0, missing)
m_pot_css = re.search(r'\.gh-pot \{ ([^}]*) \}', styles)
m_sp_css = re.search(r'\.gh-special \{ grid-row: 1 / span 3; \}', styles)
check('CSS: 잠재력 타일 왼쪽 아래(1열 시작 · 3번째 행, 왼쪽+가운데 2칸) · 특훈 3행 전체',
      bool(m_pot_css) and 'grid-column: 1 / span 2' in m_pot_css.group(1) and 'grid-row: 3' in m_pot_css.group(1) and bool(m_sp_css),
      m_pot_css.group(1) if m_pot_css else 'no .gh-pot')

# ---------- 1. 쿠폰 모달 — 스포일러 제거 ----------
ctx = fresh()
r = j(ctx, """(function(){
  var out = {};
  KBOLegend.setTab('home');
  var home = document.getElementById('view').innerHTML;
  out.playAct = /class="h2-playbtn" data-act="([^"]+)"/.exec(home);
  out.playActVal = out.playAct ? out.playAct[1] : null;
  __click('open-coupon');
  var body = document.getElementById('modalBody').innerHTML;
  out.title = document.getElementById('modalTitle').innerHTML;
  out.hasInput = body.indexOf('id="couponCode"') >= 0;
  out.placeholder = /placeholder="([^"]*)"/.exec(body);
  out.placeholderVal = out.placeholder ? out.placeholder[1] : null;
  out.has2026 = body.indexOf('2026Legend') >= 0;
  out.hasCounter = /\\d+\\s*\\/\\s*\\d+/.test(body);
  out.hasUsedHead = body.indexOf('사용한 쿠폰') >= 0;
  out.hasEmpty = body.indexOf('아직 사용한 쿠폰이 없습니다') >= 0;
  out.btn = body.indexOf('data-act="coupon-redeem"') >= 0 && body.indexOf('>등록<') >= 0;
  out.fb = body.indexOf('id="couponFeedback"') >= 0;
  return out;
})()""")
check('플레이 버튼: data-act="open-play" (플레이 모드 선택 모달)', r['playActVal'] == 'open-play', r['playAct'])
check('쿠폰 모달: placeholder = "쿠폰 코드 입력" · 2026Legend 없음',
      r['hasInput'] and r['placeholderVal'] == '쿠폰 코드 입력' and not r['has2026'], (r['placeholderVal'], r['has2026']))
check('쿠폰 모달: "사용한 쿠폰 0 / 1" 카운터·개수 표시 완전 제거 · 빈 목록 문구도 없음',
      (not r['hasCounter']) and (not r['hasUsedHead']) and (not r['hasEmpty']) and r['btn'] and r['fb'], r)

# 쿠폰 코드 2026Legend 는 그대로 동작 + 정확한 보상
r = j(ctx, """(function(){
  var out = {};
  var before = __resNum();
  __click('open-coupon');
  __setCoupon('2026Legend');
  __click('coupon-redeem');
  out.delta = __numDelta(before, __resNum());
  out.coupons = KBOLegend.save().coupons;
  out.title = document.getElementById('modalTitle').innerHTML;
  out.body = document.getElementById('modalBody').innerHTML;
  // 사용 후 다시 열어도 개수(/ 1 등) 미표시
  __click('open-coupon');
  out.reBody = document.getElementById('modalBody').innerHTML;
  return out;
})()""")
check('2026Legend 등록: 정확한 보상 지급 (P 20,260 · ₩2,026만 · 스카우트권 2 · 돌파권 1 · 훈련카드 3 · 강화카드 3)',
      r['delta'] == EXPECT_REWARD, r['delta'])
check('2026Legend 사용 기록 저장 + 보상 팝업', r['coupons'].get('2026legend', {}).get('code') == '2026Legend'
      and '쿠폰 등록 완료' in r['title'] and r['body'].count('class="cr-item"') == 6, (r['title'], r['body'][:200]))
check('사용 후 재오픈 모달에도 개수 표시 없음 · 사용한 쿠폰 목록(이름만)은 표시',
      (not re.search(r'\d+\s*/\s*\d+', re.sub(r'2026Legend|2026 레전드 쿠폰', '', r['reBody'])))
      and '<h3>사용한 쿠폰</h3>' in r['reBody'] and 'coupon-used-item' in r['reBody'],
      re.search(r'<h3>[^<]*</h3>', r['reBody']))
r2 = j(ctx, "KBOLegend.redeemCoupon('2026Legend')")
check('같은 쿠폰 재사용 차단 (저장당 1회)', r2['ok'] is False and r2['reason'] == 'used', r2)

# ---------- 2. 선수관리 허브 — 잠재력 타일 (왼쪽 아래) ----------
r = j(ctx, """(function(){
  var out = {};
  KBOLegend.setTab('roster');
  var html = document.getElementById('view').innerHTML;
  out.view = KBOLegend.ui().roster.view;
  out.tiles = (html.match(/data-act="growth-tile"/g) || []).length;
  var modes = [];
  html.replace(/data-act="growth-tile" data-mode="([a-zA-Z]+)"/g, function(m, p1){ modes.push(p1); return m; });
  out.modes = modes;
  out.hasPotLabel = html.indexOf('data-mode="pot"') >= 0 && html.indexOf('<span class="gh-title">잠재력</span>') >= 0;
  out.potClass = html.indexOf('gh-tile gh-pot') >= 0;
  out.potLast = modes.lastIndexOf('pot') === modes.length - 1;
  out.potAfterLimit = modes.indexOf('pot') === modes.indexOf('limit') + 1;
  out.specialIdx = modes.indexOf('special');
  // 잠재력 타일 클릭 → 보유 선수 선택 화면
  __click('growth-tile', {'data-mode': 'pot'});
  var pick = document.getElementById('view').innerHTML;
  out.mode = KBOLegend.ui().roster.mode;
  out.pickView = KBOLegend.ui().roster.view;
  out.pickHead = pick.indexOf('💎 잠재력') >= 0 && pick.indexOf('data-act="pick-card"') >= 0;
  out.pickBack = pick.indexOf('data-act="roster-back"') >= 0 && pick.indexOf('← 선수관리') >= 0;
  return out;
})()""")
check('선수관리 허브: 6칸 · 잠재력 타일이 맨 아래 왼쪽(한계 돌파 다음 · 2칸 폭)',
      r['view'] == 'hub' and r['tiles'] == 6 and r['modes'] == ['train', 'trainBreak', 'special', 'enh', 'limit', 'pot']
      and r['hasPotLabel'] and r['potClass'] and r['potLast'] and r['potAfterLimit'], (r['tiles'], r['modes'], r['hasPotLabel']))
check('잠재력 타일 클릭 → 보유 선수 선택 화면 (기존 5칸과 같은 패턴)',
      r['mode'] == 'pot' and r['pickView'] == 'pick' and r['pickHead'] and r['pickBack'], r)

# ---------- 3. 잠재력 강화 화면 (타자 / 투수 라벨 · 25단계 · 배지 재고 · 비용 · [잠재력 강화]) ----------
r = j(ctx, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var bUid = null, pUid = null;
  s.roster.forEach(function(c){
    var src = KBOLegend.data().cardByUid[c.card];
    if (!bUid && src.role === 'B') bUid = c.uid;
    if (!pUid && src.role === 'P') pUid = c.uid;
  });
  out.bUid = bUid; out.pUid = pUid;
  __click('pick-card', {'data-uid': bUid});
  var view = document.getElementById('view').innerHTML;
  out.growView = KBOLegend.ui().roster.view;
  out.growMode = KBOLegend.ui().roster.mode;
  out.hasPotWrap = view.indexOf('pot-wrap') >= 0;
  out.potCards = (view.match(/class="pot-card(?: maxed)?"/g) || []).length;
  out.keys = (view.match(/class="pot-key">([A-E])</g) || []).length;
  out.batLabels = ['풀스윙','번트','클러치','체크 스윙','컨택'].filter(function(x){ return view.indexOf('>' + x + ' <small>') >= 0; }).length;
  out.pitLabelsShown = ['장타 억제','땅볼 유도','삼진 유도','위기 탈출','제구'].filter(function(x){ return view.indexOf('>' + x + ' <small>') >= 0; }).length;
  out.tierE = view.indexOf('>E</span>') >= 0;
  out.grades = ['하급','중급','상급','최상급'].filter(function(x){ return view.indexOf(x + ' <b>') >= 0; }).length;
  out.costLine = view.indexOf('하급 잠재력 배지 ×1') >= 0 && view.indexOf('P 1,000') >= 0;
  out.btns = (view.match(/data-act="cd-pot"/g) || []).length;
  out.btnLabel = view.indexOf('>💎 잠재력 강화 (E → D-)</button>') >= 0;
  out.disabled = (view.match(/data-act="cd-pot" data-v="0" disabled/g) || []).length === 1;
  // 투수 카드 화면: 투수 라벨이 메인으로
  var ui = KBOLegend.ui(); ui.roster.uid = pUid; KBOLegend.render();
  var pv = document.getElementById('view').innerHTML;
  out.pitLabels = ['장타 억제','땅볼 유도','삼진 유도','위기 탈출','제구'].filter(function(x){ return pv.indexOf('>' + x + ' <small>') >= 0; }).length;
  out.pitRoleTxt = pv.indexOf('투수 · ') >= 0;
  out.potCardsP = (pv.match(/class="pot-card(?: maxed)?"/g) || []).length;
  return out;
})()""")
check('잠재력 강화 화면 렌더: 5종(A~E) 카드 · 현재 등급 E · 배지 4등급 재고 · 다음 비용 · [잠재력 강화] 버튼',
      r['growView'] == 'grow' and r['growMode'] == 'pot' and r['hasPotWrap'] and r['potCards'] == 5 and r['keys'] == 5
      and r['tierE'] and r['grades'] == 4 and r['costLine'] and r['btns'] == 5 and r['btnLabel'] and r['disabled'], r)
check('타자 잠재력 라벨: 풀스윙·번트·클러치·체크 스윙·컨택 (메인 라벨)',
      r['batLabels'] == 5 and r['pitLabelsShown'] == 0, (r['batLabels'], r['pitLabelsShown']))
check('투수 잠재력 라벨: 장타 억제·땅볼 유도·삼진 유도·위기 탈출·제구 (메인 라벨)',
      r['pitLabels'] == 5 and r['pitRoleTxt'] and r['potCardsP'] == 5, (r['pitLabels'], r['pitRoleTxt']))

# ---------- 4. 잠재력 시스템: 25단계 · 기본 E · 카드 pot 초기값 ----------
r = j(ctx, """(function(){
  var out = {};
  out.tiers = KBOLegend.potTiers();
  out.len = out.tiers.length;
  out.defs = KBOLegend.potDefs().map(function(d){ return { key: d.key, bat: d.bat, pit: d.pit, days: d.days, dow: d.dow, batStat: d.batStat, pitStat: d.pitStat }; });
  out.badges = KBOLegend.save().res.potBadges;
  var s = KBOLegend.save();
  out.allDefault = s.roster.every(function(c){ return JSON.stringify(c.pot) === '[0,0,0,0,0]'; });
  out.potCount = s.roster.filter(function(c){ return Array.isArray(c.pot) && c.pot.length === 5; }).length;
  return out;
})()""")
check('25단계 정확한 순서 (E → SR+)', r['len'] == 25 and r['tiers'] == EXPECT_TIERS, r['tiers'])
defs_expect = [
    ('A', '풀스윙', '장타 억제', [1, 6, 0]), ('B', '번트', '땅볼 유도', [2, 6, 0]),
    ('C', '클러치', '삼진 유도', [3, 6, 0]), ('D', '체크 스윙', '위기 탈출', [4, 6, 0]),
    ('E', '컨택', '제구', [5, 6, 0])]
d_ok = len(r['defs']) == 5 and all(
    r['defs'][i]['key'] == e[0] and r['defs'][i]['bat'] == e[1] and r['defs'][i]['pit'] == e[2] and r['defs'][i]['dow'] == e[3]
    for i, e in enumerate(defs_expect))
check('5종 잠재력: A~E 라벨(타자/투수)·요일 dow [1,6,0]~[5,6,0] 정확',
      d_ok, [(d['key'], d['bat'], d['pit'], d['dow']) for d in r['defs']])
check('신규 저장: 카드 pot = [0,0,0,0,0] (기본 E) · 전 카드에 pot 배열 존재',
      r['allDefault'] and r['potCount'] > 0, (r['allDefault'], r['potCount']))
check('res.potBadges 구조: A~E 각각 [0,0,0,0]',
      list(r['badges'].keys()) == ['A', 'B', 'C', 'D', 'E'] and all(r['badges'][k] == [0, 0, 0, 0] for k in r['badges']), r['badges'])

# ---------- 5. cardCalc 잠재력 능력치/OVR 반영 ----------
r = j(ctx, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var b = null, p = null;
  s.roster.forEach(function(c){
    var src = KBOLegend.data().cardByUid[c.card];
    if (!b && src.role === 'B') b = c;
    if (!p && src.role === 'P') p = c;
  });
  // 타자
  b.pot = [0,0,0,0,0];
  var k0 = KBOLegend.calc(b);
  out.baseOvr = k0.ovr; out.baseFinal = JSON.parse(JSON.stringify(k0.final));
  b.pot = [17,17,17,17,17];
  var k1 = KBOLegend.calc(b);
  out.upOvr = k1.ovr; out.upFinal = JSON.parse(JSON.stringify(k1.final));
  out.bonus17 = KBOLegend.potTierBonus(17);
  b.pot = [1,0,0,0,0]; var kB = KBOLegend.calc(b); out.bA1 = kB.final.pwr - out.baseFinal.pwr;
  b.pot = [0,1,0,0,0]; kB = KBOLegend.calc(b); out.bB1 = kB.final.spd - out.baseFinal.spd;
  b.pot = [0,0,1,0,0]; kB = KBOLegend.calc(b); out.bC1 = kB.final.clu - out.baseFinal.clu;
  b.pot = [0,0,0,1,0]; kB = KBOLegend.calc(b); out.bD1 = kB.final.eye - out.baseFinal.eye;
  b.pot = [0,0,0,0,1]; kB = KBOLegend.calc(b); out.bE1 = kB.final.con - out.baseFinal.con;
  out.bFld0 = (function(){ b.pot=[0,0,0,0,0]; var a=KBOLegend.calc(b).final.fld; b.pot=[17,17,17,17,17]; var z=KBOLegend.calc(b).final.fld; return z-a; })();
  b.pot = [0,0,0,0,0];
  // 투수
  p.pot = [0,0,0,0,0];
  var p0 = KBOLegend.calc(p);
  out.pBase = JSON.parse(JSON.stringify(p0.final)); out.pOvr0 = p0.ovr;
  p.pot = [17,17,17,17,17];
  var p1 = KBOLegend.calc(p);
  out.pUp = JSON.parse(JSON.stringify(p1.final)); out.pOvr1 = p1.ovr;
  out.pMap = {};
  var pkeys = ['A','B','C','D','E'], pstats = ['mov','brk','vel','mnt','ctl'];
  for (var i = 0; i < 5; i++) {
    p.pot = [0,0,0,0,0]; p.pot[i] = 17;
    out.pMap[pkeys[i]] = Math.round((KBOLegend.calc(p).final[pstats[i]] - out.pBase[pstats[i]]) * 10) / 10;
  }
  out.pSta0 = (function(){ p.pot=[0,0,0,0,0]; var a=KBOLegend.calc(p).final.sta; p.pot=[17,17,17,17,17]; var z=KBOLegend.calc(p).final.sta; return z-a; })();
  p.pot = [0,0,0,0,0];
  out.tiers24 = KBOLegend.potTierBonus(24);
  out.tiers0 = KBOLegend.potTierBonus(0);
  return out;
})()""")
ok_b = all(r['upFinal'][k] - r['baseFinal'][k] == r['bonus17'] for k in ['pwr', 'spd', 'clu', 'eye', 'con']) and r['bFld0'] == 0
check('타자 잠재력 tier17: A pwr·B spd·C clu·D eye·E con 각 +9 (수비 fld 변화 없음)',
      ok_b and r['bonus17'] == 9 and r['upOvr'] > r['baseOvr'], (r['bonus17'], r['baseOvr'], r['upOvr'], r['bFld0']))
ok_p = all(r['pMap'][k] == 9 for k in ['A','B','C','D','E']) and r['pSta0'] == 0
check('투수 잠재력 tier17: A mov·B brk·C vel·D mnt·E ctl 각 +9 (체력 sta 변화 없음) · OVR 상승',
      ok_p and r['pOvr1'] > r['pOvr0'], (r['pMap'], r['pOvr0'], r['pOvr1'], r['pSta0']))
check('잠재력 보너스: tier 0 → +0 · tier 24 → +12',
      r['tiers0'] == 0 and r['tiers24'] == 12, (r['tiers0'], r['tiers24']))

# ---------- 6. 비용표: 단계별 등급·배지 수 ----------
costs = j(ctx, """(function(){
  var out = [];
  for (var t = 0; t < 24; t++) {
    var c = KBOLegend.potUpgradeCost(t);
    out.push([t, c.target, c.grade, c.gradeName, c.badges, c.pt]);
  }
  return out;
})()""")
exp_grades = ([0]*5 + [1]*6 + [2]*6 + [3]*7)
exp_badges = [1,2,3,4,5, 1,2,3,4,5,6, 1,2,3,4,5,6, 2,3,4,5,6,8,8]
ok_cost = len(costs) == 24 and all(c[1] == c[0] + 1 and c[2] == exp_grades[c[0]] and c[4] == exp_badges[c[0]] for c in costs)
check('강화 비용표: E→C 하급(1~5) · C+→A 중급(1~6) · A+→S 상급(1~6) · S+→SR+ 최상급(2,3,4,5,6,8,8)',
      ok_cost, [(c[0], c[3], c[4]) for c in costs])
check('강화 비용 등급 이름 매핑 하급/중급/상급/최상급',
      all(c[3] == EXPECT_GRADES[c[2]] for c in costs), [c[3] for c in costs])
check('포인트 비용도 단계 오를수록 증가 (target+1 × 500)', all(c[5] == 500 * (c[1] + 1) for c in costs), [c[5] for c in costs])

# ---------- 7. 잠재력 강화: 배지 정확 차감 + 저장 + 재로드 유지 ----------
r = j(ctx, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var c = null;
  s.roster.forEach(function(x){ var src = KBOLegend.data().cardByUid[x.card]; if (!c && src.role === 'B') c = x; });
  c.pot = [4, 0, 0, 0, 0];   // C-
  s.res.pt = 100000;
  s.res.potBadges = { A: [10, 10, 10, 10], B: [0,0,0,0], C: [0,0,0,0], D: [0,0,0,0], E: [0,0,0,0] };
  var before = KBOLegend.calc(c);
  var rr = KBOLegend.potUpgrade(c.uid, 0);   // C- (4) → C (5)
  var after = KBOLegend.calc(c);
  out.rr = rr;
  out.pot = JSON.parse(JSON.stringify(c.pot));
  out.badges = JSON.parse(JSON.stringify(s.res.potBadges));
  out.pt = s.res.pt;
  out.ovr0 = before.ovr; out.ovr1 = after.ovr;
  out.uid = c.uid;
  out.raw = localStorage.getItem('kbo_legend_save_v1');
  // 부족 실패 (하급 0개)
  s.res.potBadges.A[1] = 0;
  var fail1 = KBOLegend.potUpgrade(c.uid, 0);   // C(5) → C+ needs 중급 1
  out.fail1 = fail1;
  out.potAfterFail = JSON.parse(JSON.stringify(c.pot));
  // 포인트 부족 실패
  s.res.potBadges.A[1] = 5; s.res.pt = 100;
  var fail2 = KBOLegend.potUpgrade(c.uid, 0);
  out.fail2 = fail2;
  out.badgesAfterFail2 = JSON.parse(JSON.stringify(s.res.potBadges));
  // 최고 등급 초과 불가
  s.res.pt = 999999; s.res.potBadges = { A: [999,999,999,999], B:[0,0,0,0], C:[0,0,0,0], D:[0,0,0,0], E:[0,0,0,0] };
  c.pot = [24,0,0,0,0];
  out.failMax = KBOLegend.potUpgrade(c.uid, 0);
  out.potMax = JSON.parse(JSON.stringify(c.pot));
  return out;
})()""")
check('C- → C 강화: 하급 배지 5개 차감(10→5) · P 3,000 차감 · pot[0] 4→5 · 등급/등급명 정확',
      r['rr']['ok'] and r['rr']['tier'] == 'C-' and r['rr']['nextTier'] == 'C' and r['rr']['gradeName'] == '하급'
      and r['rr']['badges'] == 5 and r['rr']['pt'] == 3000
      and r['pot'][0] == 5 and r['badges']['A'] == [5, 10, 10, 10] and r['pt'] == 97000, r['rr'])
check('강화로 OVR 상승 (C-→C: pwr 보너스 +2→+3)', r['ovr1'] > r['ovr0'] or r['rr']['bonusAfter'] >= r['rr']['bonusBefore'], (r['ovr0'], r['ovr1']))
check('배지 부족 시 강화 거부 · 변화 없음', r['fail1']['ok'] is False and r['potAfterFail'][0] == 5 and '배지가 부족' in r['fail1']['msg'], r['fail1'])
check('포인트 부족 시 강화 거부 · 배지/포인트 변화 없음', r['fail2']['ok'] is False and '포인트가 부족' in r['fail2']['msg'] and r['badgesAfterFail2']['A'] == [5, 5, 10, 10], r['fail2'])
check('SR+ 최고 등급에서는 강화 불가', r['failMax']['ok'] is False and r['potMax'][0] == 24, r['failMax'])

raw_after_upgrade = r['raw']
# 재로드: 강화 결과 유지 (테스트 중 실패 시도는 저장 전이므로 저장된 것은 C 승급 상태)
ctx_up = boot({'kbo_legend_save_v1': raw_after_upgrade})
ctx_up.eval(CLICK)
r = j(ctx_up, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var up = s.roster.filter(function(x){ return x.pot && x.pot[0] === 5; })[0];
  out.found = !!up;
  out.pot = up ? up.pot : null;
  out.a0 = s.res.potBadges.A[0];
  out.pt = s.res.pt;
  out.ovr = up ? KBOLegend.calc(up).ovr : null;
  return out;
})()""")
check('localStorage 재로드 후 잠재력 [5,0,0,0,0] · 배지 A 하급 5 · P 97,000 유지',
      r['found'] and r['pot'][0] == 5 and r['a0'] == 5 and r['pt'] == 97000 and r['ovr'] is not None, r)

# ---------- 8. 요일 오픈 규칙 (월~일) ----------
r = j(ctx, """(function(){
  var out = {};
  // 2026-12-28 월 … 2027-01-03 일
  var dates = [[2026,11,28],[2026,11,29],[2026,11,30],[2026,11,31],[2027,0,1],[2027,0,2],[2027,0,3]];
  out.days = [];
  dates.forEach(function(d){
    var dt = new Date(d[0], d[1], d[2]);
    var row = [];
    for (var i = 0; i < 5; i++) row.push(KBOLegend.potDayOpen(i, dt));
    out.days.push({ dow: dt.getDay(), open: row });
  });
  var names = ['일','월','화','수','목','금','토'];
  out.nameOf = {};
  for (var dow = 0; dow < 7; dow++) {
    out.nameOf[dow] = {};
    var ref = null;
    for (var dd = 0; dd < 7; dd++) { var x = new Date(2026, 11, 28 + dd); if (x.getDay() === dow) ref = x; }
    out.nameOf[dow].di = KBOLegend.potDayInfo(ref);
  }
  return out;
})()""")
days = r['days']
exp_open = [
    (1, [True, False, False, False, False]),   # 월 A
    (2, [False, True, False, False, False]),   # 화 B
    (3, [False, False, True, False, False]),   # 수 C
    (4, [False, False, False, True, False]),   # 목 D
    (5, [False, False, False, False, True]),   # 금 E
    (6, [True, True, True, True, True]),       # 토 전체
    (0, [True, True, True, True, True])]       # 일 전체
ok_days = len(days) == 7 and all(days[i]['dow'] == exp_open[i][0] and days[i]['open'] == exp_open[i][1] for i in range(7))
check('요일 오픈: 월 A · 화 B · 수 C · 목 D · 금 E · 토·일 5종 전체', ok_days, days)
check('potDayInfo: 토·일 openAll=true · 평일 openAll=false',
      r['nameOf']['6']['di']['openAll'] and r['nameOf']['0']['di']['openAll'] and not r['nameOf']['1']['di']['openAll'] and not r['nameOf']['5']['di']['openAll'], r['nameOf']['1'])

# ---------- 9. 던전 12단계 등급 매핑 · OVR 45→115 · 드롭 수 ----------
r = j(ctx, """(function(){
  var out = [];
  for (var s = 1; s <= 12; s++) out.push(KBOLegend.potStageInfo(s));
  out.push({ count: KBOLegend.potStages() });
  return out;
})()""")
stages = r[:-1]
exp_stage_grades = [0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2, 3]
check('12단계 등급 매핑: 1/5/9 하급 · 2/6/10 중급 · 3/7/11 상급 · 4/8/12 최상급',
      len(stages) == 12 and all(stages[i]['grade'] == exp_stage_grades[i] and stages[i]['gradeName'] == EXPECT_GRADES[exp_stage_grades[i]] for i in range(12)),
      [(x['stage'], x['gradeName']) for x in stages])
check('던전 단계 OVR: 1단계 45 → 12단계 115 (단조 증가)',
      stages[0]['ovr'] == 45 and stages[11]['ovr'] == 115 and all(stages[i]['ovr'] < stages[i+1]['ovr'] for i in range(11)),
      [x['ovr'] for x in stages])
check('던전 드롭 수: 승리 시 2~4개 (단계 오를수록 증가) · 12단계 모두 1~4 범위',
      all(1 <= x['drop'] <= 4 for x in stages) and stages[0]['drop'] == 2 and stages[11]['drop'] == 4 and all(stages[i]['drop'] <= stages[i+1]['drop'] for i in range(11)),
      [x['drop'] for x in stages])

# ---------- 10. 홈 플레이 → 플레이 모드 선택 모달 → 리그 경기 (기존 흐름) ----------
ctx2 = fresh()
r = j(ctx2, """(function(){
  var out = {};
  KBOLegend.setTab('home');
  var home = document.getElementById('view').innerHTML;
  out.playBtn = home.indexOf('class="h2-playbtn" data-act="open-play"') >= 0;
  __click('open-play');
  out.title = document.getElementById('modalTitle').innerHTML;
  var body = document.getElementById('modalBody').innerHTML;
  out.leagueCard = body.indexOf('data-act="play-league"') >= 0 && body.indexOf('<b>리그 경기</b>') >= 0 && body.indexOf('⚾') >= 0;
  out.potCard = body.indexOf('data-act="play-pot-dungeon"') >= 0 && body.indexOf('<b>잠재력 배지</b>') >= 0 && body.indexOf('💎') >= 0;
  out.twoCards = (body.match(/class="playmode-card/g) || []).length === 2;
  out.modalOpen = document.body.classList.contains('modal-open');
  // 리그 경기 → 기존 리그 경기 진행 페이지 그대로
  __click('play-league');
  out.leagueSub = KBOLegend.ui().league.sub;
  out.page = KBOLegend.ui().page;
  out.pageBody = document.getElementById('pageBody').innerHTML;
  out.modalClosed = !document.body.classList.contains('modal-open');
  return out;
})()""")
check('홈 빨간 플레이 버튼(data-act="open-play") → 플레이 모드 선택 모달 (2개 카드: ⚾ 리그 경기 / 💎 잠재력 배지)',
      r['playBtn'] and r['modalOpen'] and r['twoCards'] and r['leagueCard'] and r['potCard'] and '플레이 모드' in r['title'],
      (r['playBtn'], r['twoCards'], r['leagueCard'], r['potCard'], r['title']))
check('⚾ 리그 경기 → 기존 리그 경기 진행 화면 그대로 (ui.page league · league.sub play · 경기 진행 버튼)',
      r['modalClosed'] and r['leagueSub'] == 'play' and r['page'] == 'league'
      and 'data-act="play-next"' in r['pageBody'] and '경기 진행' in r['pageBody'], (r['leagueSub'], r['page']))

# ---------- 11. 💎 잠재력 배지 → 잠재력 배지 던전 페이지 ----------
r = j(ctx2, """(function(){
  var out = {};
  // 리그 페이지에서 홈으로 돌아간 뒤 다시 플레이 모달 → 잠재력 배지
  __click('page-back');
  KBOLegend.setTab('home');
  __click('open-play');
  __click('play-pot-dungeon');
  out.page = KBOLegend.ui().page;
  out.title = document.getElementById('modalTitle').innerHTML;
  var ph = document.getElementById('pageRoot').innerHTML;
  var body = document.getElementById('pageBody').innerHTML;
  out.pageBody = body;
  out.backHome = ph.indexOf('← 홈') >= 0;
  out.potTabs = (body.match(/<button type="button" class="pot-tab /g) || []).length;
  out.stageCards = (body.match(/class="pd-stage g/g) || []).length;
  out.challengeBtns = (body.match(/data-act="pot-challenge"/g) || []).length;
  out.quickBtns = (body.match(/data-act="pot-quick"/g) || []).length;
  out.hasDayBadges = ['월 · 토 · 일','화 · 토 · 일','수 · 토 · 일','목 · 토 · 일','금 · 토 · 일'].every(function(x){ return body.indexOf(x) >= 0; });
  var di = KBOLegend.potDayInfo();
  out.di = di;
  out.dayline = body.indexOf(di.dayName + '요일') >= 0;
  out.schedAll = body.indexOf('토·일 전체 오픈') >= 0;
  var openTabCount = 0, lockedTabCount = 0;
  body.replace(/<button type="button" class="(pot-tab [^"]*)"/g, function(m, cls){ if (cls.indexOf(' open') >= 0) openTabCount++; if (cls.indexOf(' locked') >= 0) lockedTabCount++; return m; });
  out.openTabCount = openTabCount; out.lockedTabCount = lockedTabCount;
  out.tabOpenState = KBOLegend.ui().potDungeon.type;
  out.gradeNames = ['하급','중급','상급','최상급'].every(function(x){ return body.indexOf(x + ' <b>') >= 0; });
  out.rewardLines = body.indexOf('승리 시') >= 0 && body.indexOf('잠재력 배지 ×') >= 0;
  // 잠재력 탭 전환
  __click('pot-tab', {'data-v': 4});
  out.switched = KBOLegend.ui().potDungeon.type === 4;
  var body2 = document.getElementById('pageBody').innerHTML;
  out.switchedHasE = body2.indexOf('E 잠재력 · 타자 컨택 / 투수 제구') >= 0;
  // 잠재력 탭으로 돌아가기
  KBOLegend.ui().potDungeon.type = 0; KBOLegend.renderPage();
  return out;
})()""")
check('💎 잠재력 배지 → pagePotDungeon (ui.page potdungeon · ← 홈 · 오늘 요일 안내 · 토·일 전체 오픈 배지)',
      r['page'] == 'potdungeon' and r['backHome'] and r['dayline'] and r['schedAll'], (r['page'], r['dayline'], r['schedAll']))
check('던전 화면: 잠재력 5종 탭(요일 배지 월·토·일 ~ 금·토·일) · 오늘 오픈/잠김 상태 표시',
      r['potTabs'] == 5 and r['hasDayBadges'] and r['openTabCount'] == (5 if r['di']['openAll'] else 1)
      and r['lockedTabCount'] == (0 if r['di']['openAll'] else 4), (r['potTabs'], r['openTabCount'], r['lockedTabCount'], r['di']))
check('던전 화면: 선택 잠재력 12단계 카드 · 관전 도전 12 · 빠른 시뮬 12 · 등급 배지 · 승리 배지 안내 · 배지 재고',
      r['stageCards'] == 12 and r['challengeBtns'] == 12 and r['quickBtns'] == 12 and r['gradeNames'] and r['rewardLines'],
      (r['stageCards'], r['challengeBtns'], r['quickBtns']))
check('잠재력 탭 전환: E 탭 → "E 잠재력 · 타자 컨택 / 투수 제구"', r['switched'] and r['switchedHasE'], r['switchedHasE'])

# 잠김 상태 오늘(화요일 등 평일)에는 잠긴 탭의 도전 버튼이 disabled
if not r['di']['openAll']:
    locked_idx = [i for i, o in enumerate(r['di']['open']) if not o][0]
    r = j(ctx2, """(function(){
      var out = {};
      KBOLegend.ui().potDungeon.type = """ + str(locked_idx) + """; KBOLegend.renderPage();
      var body = document.getElementById('pageBody').innerHTML;
      out.lockNotice = body.indexOf('잠재력이 열리지 않습니다') >= 0;
      out.disabledChallenge = (body.match(/data-act="pot-challenge"[^>]*disabled/g) || []).length;
      out.disabledQuick = (body.match(/data-act="pot-quick"[^>]*disabled/g) || []).length;
      var before = KBOLegend.save().stat.games;
      __click('pot-quick', {'data-type': """ + str(locked_idx) + """, 'data-stage': '1'});
      out.gamesDelta = KBOLegend.save().stat.games - before;
      var directBefore = KBOLegend.save().stat.games;
      KBOLegend.potStart(""" + str(locked_idx) + """, 1, true);
      out.directDelta = KBOLegend.save().stat.games - directBefore;
      return out;
    })()""")
    check('평일 잠긴 잠재력: 잠금 안내 · 도전/빠른 시뮬 버튼 12개 모두 disabled · 클릭해도 경기 시작 안 됨',
          r['lockNotice'] and r['disabledChallenge'] == 12 and r['disabledQuick'] == 12 and r['gamesDelta'] == 0 and r['directDelta'] == 0, r)

# ---------- 12. 던전 결과: 승리 시 배지 지급 · 패배 0 ----------
r = j(ctx2, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var di = KBOLegend.potDayInfo();
  var openIdx = 0; for (var i = 0; i < 5; i++) if (di.open[i]) { openIdx = i; break; }
  var key = KBOLegend.potDefs()[openIdx].key;
  out.openIdx = openIdx; out.key = key;
  s.res.potBadges = { A:[0,0,0,0], B:[0,0,0,0], C:[0,0,0,0], D:[0,0,0,0], E:[0,0,0,0] };
  s.stat.games = 0; s.stat.wins = 0; s.stat.losses = 0; s.stat.draws = 0;
  // 3단계: 상급 배지 ×2(드롭). 승리 가정
  var info = KBOLegend.potStageInfo(3);
  out.info = info;
  var winSim = { winnerId: s.teamId, draw: false, hs: 5, as: 2 };
  var pr = KBOLegend.potRecord(winSim, { mode: 'pot', type: openIdx, stage: 3 });
  out.win = pr;
  out.afterWin = JSON.parse(JSON.stringify(s.res.potBadges[key]));
  // 9단계: 하급 배지 ×4. 패배 가정 → 0
  var loseSim = { winnerId: 'other', draw: false };
  var pr2 = KBOLegend.potRecord(loseSim, { mode: 'pot', type: openIdx, stage: 9 });
  out.lose = pr2;
  out.afterLose = JSON.parse(JSON.stringify(s.res.potBadges[key]));
  // 무승부 → 0
  var pr3 = KBOLegend.potRecord({ winnerId: null, draw: true }, { mode: 'pot', type: openIdx, stage: 4 });
  out.draw = pr3;
  out.afterDraw = JSON.parse(JSON.stringify(s.res.potBadges[key]));
  out.stat = JSON.parse(JSON.stringify(s.stat));
  return out;
})()""")
check('던전 승리: 3단계 상급 배지 ×2 지급 · 해당 잠재력에만 적립',
      r['info']['gradeName'] == '상급' and r['info']['drop'] == 2 and r['win']['win'] and r['win']['earned'] == 2
      and r['afterWin'][2] == 2 and r['afterWin'][0] == 0 and r['afterWin'][1] == 0 and r['afterWin'][3] == 0, r)
check('던전 패배·무승부: 배지 0개 (변화 없음)', r['lose']['earned'] == 0 and r['draw']['earned'] == 0
      and r['afterLose'] == r['afterWin'] and r['afterDraw'] == r['afterWin'], (r['lose'], r['draw']))
check('던전 경기도 games/승패 통계에 반영 (승 1 · 패 1 · 무 1)', r['stat']['games'] == 3 and r['stat']['wins'] == 1 and r['stat']['losses'] == 1 and r['stat']['draws'] == 1, r['stat'])

# ---------- 13. 빠른 시뮬 실제 흐름(오늘 오픈 잠재력) → 결과 모달 mode:'pot' ----------
r = j(ctx2, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var di = KBOLegend.potDayInfo();
  var openIdx = 0; for (var i = 0; i < 5; i++) if (di.open[i]) { openIdx = i; break; }
  var key = KBOLegend.potDefs()[openIdx].key;
  s.res.potBadges = { A:[0,0,0,0], B:[0,0,0,0], C:[0,0,0,0], D:[0,0,0,0], E:[0,0,0,0] };
  s.stat.games = 0;
  KBOLegend.ui().potDungeon.type = openIdx; KBOLegend.renderPage();
  __click('pot-quick', {'data-type': openIdx, 'data-stage': '1'});
  out.title = document.getElementById('modalTitle').innerHTML;
  out.body = document.getElementById('modalBody').innerHTML;
  out.badges = JSON.parse(JSON.stringify(s.res.potBadges[key]));
  out.key = key;
  out.info = KBOLegend.potStageInfo(1);
  out.games = s.stat.games;
  out.pageStill = KBOLegend.ui().page;
  return out;
})()""")
won = '승리' in r['title']
badge_ok = (r['badges'][0] == r['info']['drop']) if won else (r['badges'][0] == 0)
modal_ok = ('획득:' in r['body'] and '하급 잠재력 배지' in r['body']) if won else ('획득한 배지가 없습니다' in r['body'])
check('⏩ 빠른 시뮬 → mode pot 결과 모달 (제목에 잠재력 배지 던전 · 1단계) · 승리 시 하급 배지 드롭 / 패배 0개',
      '잠재력 배지 던전' in r['title'] and '1단계' in r['title'] and r['games'] == 1 and badge_ok and modal_ok,
      (r['title'], r['badges'], r['info'], r['body'][:200]))
check('빠른 시뮬 후 던전 페이지 유지 · 결과 모달에 보유 배지 안내', r['pageStill'] == 'potdungeon' and '보유 배지 (' in r['body'] and '박스스코어' in r['body'], r['pageStill'])

# ---------- 14. matchLoading → Live.open 관전 · Live.skip → mode pot 결과 ----------
r = j(ctx2, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var di = KBOLegend.potDayInfo();
  var openIdx = 0; for (var i = 0; i < 5; i++) if (di.open[i]) { openIdx = i; break; }
  s.stat.games = 0;
  KBOLegend.ui().potDungeon.type = openIdx; KBOLegend.renderPage();
  __click('pot-challenge', {'data-type': openIdx, 'data-stage': '2'});
  out.liveHidden = document.getElementById('liveView').hidden;
  out.mlTitle = document.getElementById('mlTitle').textContent;
  out.mlMatch = document.getElementById('mlMatch').textContent;
  out.gamesBeforeSkip = s.stat.games;
  // 관전 스킵 → finishMatchFlow mode pot
  KBOLegend.live.skip();
  out.title = document.getElementById('modalTitle').innerHTML;
  out.gamesAfterSkip = s.stat.games;
  out.liveClosed = document.getElementById('liveView').hidden;
  return out;
})()""")
check('▶ 관전 도전: matchLoading 제목/매치 안내 → Live.open 탑다운 관전 → 스킵 시 mode pot 결과 모달',
      r['liveHidden'] is False and '잠재력 배지 던전' in r['mlTitle'] and '중급 배지 ×2' in r['mlMatch']
      and r['gamesBeforeSkip'] == 0 and r['gamesAfterSkip'] == 1 and '잠재력 배지 던전' in r['title'] and '2단계' in r['title'] and r['liveClosed'] is True,
      (r['liveHidden'], r['mlTitle'], r['mlMatch'], r['gamesAfterSkip'], r['title']))

# ---------- 15. 카드 상세 모달 잠재력 바로가기 ----------
r = j(ctx2, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var c = s.roster[0];
  out.uid = c.uid;
  KBOLegend.setTab('roster');
  KBOLegend.openCardModal(c.uid);
  var body = document.getElementById('modalBody').innerHTML;
  out.hasJump = body.indexOf('data-act="cd-grow-jump" data-uid="' + c.uid + '" data-mode="pot"') >= 0 && body.indexOf('💎 잠재력</button>') >= 0;
  out.jumps = (body.match(/data-act="cd-grow-jump"/g) || []).length;
  __click('cd-grow-jump', {'data-mode': 'pot', 'data-uid': c.uid});
  out.tab = KBOLegend.ui().tab; out.view = KBOLegend.ui().roster.view; out.mode = KBOLegend.ui().roster.mode;
  out.modalClosed = !document.body.classList.contains('modal-open');
  out.growHasPot = document.getElementById('view').innerHTML.indexOf('pot-wrap') >= 0;
  return out;
})()""")
check('카드 상세 모달: 빠른 성장에 💎 잠재력 바로가기 추가 (기존 5개 + 잠재력 = 6개)',
      r['hasJump'] and r['jumps'] == 6, (r['hasJump'], r['jumps']))
check('카드 모달 잠재력 바로가기 클릭 → 선수관리 잠재력 화면으로 이동', r['tab'] == 'roster' and r['view'] == 'grow' and r['mode'] == 'pot' and r['modalClosed'] and r['growHasPot'], r)

# ---------- 16. v1.3.1 저장 마이그레이션 (기존 카드/재화/쿠폰 보존) ----------
ctx3 = fresh()
raw = ctx3.eval("localStorage.getItem('kbo_legend_save_v1')")
old = json.loads(raw)
old['version'] = 'v1.3.1'
old['coupons'] = {'2026legend': {'code': '2026Legend', 'at': 1700000000000}}
# 기존 성장 상태 부여
for i, c in enumerate(old['roster'][:3]):
    c['lv'] = 2 + i
    c['enh'] = 1 + i
    c['limitLv'] = i
    c['trainCapBonus'] = i
    c['spTrainLv'] = i
    c.pop('pot', None)
for c in old['roster'][3:]:
    c.pop('pot', None)
old_res = dict(old['res'])
old_res.pop('potBadges', None)
old['res'] = old_res
old['stat']['games'] = 7
ctx4 = boot({'kbo_legend_save_v1': json.dumps(old, ensure_ascii=False)})
ctx4.eval(CLICK)
r = j(ctx4, """(function(){
  var out = {};
  var s = KBOLegend.save();
  out.version = s.version;
  out.rosterLen = s.roster.length;
  out.oldRosterLen = """ + str(len(old['roster'])) + """;
  out.allPotDefault = s.roster.every(function(c){ return JSON.stringify(c.pot) === '[0,0,0,0,0]'; });
  out.kept = s.roster.slice(0, 3).map(function(c){ return [c.lv, c.enh, c.limitLv, c.trainCapBonus, c.spTrainLv]; });
  out.potBadges = s.res.potBadges;
  out.resNum = __resNum();
  out.oldResNum = """ + json.dumps({k: v for k, v in old_res.items() if isinstance(v, (int, float))}) + """;
  out.coupons = s.coupons;
  out.statGames = s.stat.games;
  out.dexCount = Object.keys(s.dex).length;
  out.oldDexCount = """ + str(len(old['dex'])) + """;
  // 새 카드 추가 · 잠재력 기능 동작
  out.saveAfterNewBoot = !!s;
  return out;
})()""")
check('v1.3.1 저장 마이그레이션: version v1.4.0 · 로스터/도감/통계 수 보존',
      r['version'] == 'v1.4.0' and r['rosterLen'] == r['oldRosterLen'] and r['dexCount'] == r['oldDexCount'] and r['statGames'] == 7, r['version'])
check('모든 기존 카드에 pot [0,0,0,0,0] 자동 추가 · 기존 성장(lv/enh/limitLv/trainCapBonus/spTrainLv) 보존',
      r['allPotDefault'] and r['kept'] == [[2, 1, 0, 0, 0], [3, 2, 1, 1, 1], [4, 3, 2, 2, 2]], r['kept'])
check('기존 재화 숫자 값 전부 보존 · coupons 보존',
      r['resNum'] == r['oldResNum'] and r['coupons'].get('2026legend', {}).get('code') == '2026Legend', (r['resNum'], r['oldResNum']))
check('res.potBadges 기본값 A~E × [0,0,0,0] 자동 추가',
      list(r['potBadges'].keys()) == ['A', 'B', 'C', 'D', 'E'] and all(r['potBadges'][k] == [0, 0, 0, 0] for k in r['potBadges']), r['potBadges'])

# potBadges 손상 값 정규화
bad = json.loads(raw)
bad['res']['potBadges'] = {'A': [3, -2, 'x', 1], 'C': [5]}
bad['roster'][0]['pot'] = [99, -1, 'bad', None, 7]
ctx5 = boot({'kbo_legend_save_v1': json.dumps(bad, ensure_ascii=False)})
r = j(ctx5, """(function(){
  var s = KBOLegend.save();
  return { pb: s.res.potBadges, pot: s.roster[0].pot };
})()""")
check('손상된 potBadges/pot 정규화: 음수·문자 → 0, 범위 초과 → 24, 누락 키 → [0,0,0,0]',
      r['pb']['A'] == [3, 0, 0, 1] and r['pb']['C'] == [5, 0, 0, 0] and r['pb']['B'] == [0, 0, 0, 0]
      and r['pot'] == [24, 0, 0, 0, 7], r)

# ---------- 17. v1.3.1 쿠폰 보존 저장에서 쿠폰 재사용 차단 + 모달 스포일러 없음 ----------
r = j(ctx4, """(function(){
  var out = {};
  __click('open-coupon');
  var body = document.getElementById('modalBody').innerHTML;
  out.noHint = body.indexOf('예:') < 0 && body.indexOf('placeholder="쿠폰 코드 입력"') >= 0 && !/\\d+\\s*\\/\\s*\\d+/.test(body) && body.indexOf('2026Legend') === body.indexOf('>2026Legend<') + 1;
  out.usedList = body.indexOf('사용한 쿠폰') >= 0 && body.indexOf('>2026Legend<') >= 0;
  out.redeem = KBOLegend.redeemCoupon('2026Legend');
  return out;
})()""")
check('v1.3.1 저장(쿠폰 사용 기록 있음): 모달에 힌트/개수 없음 · 사용 목록만 표시 · 재사용 차단',
      r['noHint'] and r['usedList'] and r['redeem']['ok'] is False and r['redeem']['reason'] == 'used', r)

# ---------- 결과 ----------
passed = sum(1 for _, ok in results if ok)
total = len(results)
print(f'\n== v1.4.0 검증: {passed}/{total} 통과 ==')
sys.exit(0 if passed == total else 1)
