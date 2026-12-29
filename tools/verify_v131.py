#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.3.1 검증 — 홈 🎟 쿠폰 버튼 · 쿠폰 코드 입력 모달 · 2026Legend 보상 · 1회 사용 · 대소문자/공백 · v1.3.0 저장 마이그레이션."""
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
function __res(){ var r = KBOLegend.save().res; return JSON.parse(JSON.stringify(r)); }
function __setCoupon(v){ document.getElementById('couponCode').value = v; }
'''

def fresh():
    ctx = boot()
    ctx.eval(CLICK)
    ctx.eval('__onboard();')
    return ctx

EXPECT_REWARD = {'pt': 20260, 'cash': 20260000, 'tk': 2, 'lb': 1, 'tc': 3, 'hc': 3}

def delta(before, after):
    out = {}
    for k in after:
        d = after[k] - (before.get(k, 0) if isinstance(before.get(k, 0), (int, float)) else 0)
        if d != 0:
            out[k] = d
    return out

# ---------- 0. 정적 검사 ----------
try:
    esprima.parseScript(app)
    check('esprima 문법 검사 통과', True)
except Exception as e:
    check('esprima 문법 검사 통과', False, e)

check('VERSION v1.3.1', "var VERSION = 'v1.3.1';" in app)
check('app.js 헤더 주석 v1.3.1', 'KBO경영 - 더 레전드 — v1.3.1' in app[:200])
check('index.html v1.3.1 / 캐시버스터 131', 'verTag">v1.3.1<' in index_html and 'styles.css?v=131' in index_html and 'app.js?v=131' in index_html)
check('PATCH_NOTES 최상단 v1.3.1 → v1.3.0', 0 <= app.find("version: 'v1.3.1'") < app.find("version: 'v1.3.0'"))
check('README v1.3.1 반영', '# ⚾ KBO경영 - 더 레전드 — v1.3.1' in open(f'{ROOT}/README.md', encoding='utf-8').read())

# COUPONS 정의 확인 (정적)
m = re.search(r"var COUPONS = \{(.*?)\n  \};", app, re.S)
coupon_block = m.group(1) if m else ''
check("COUPONS 첫 쿠폰 정의: '2026legend' → code '2026Legend'", "'2026legend'" in coupon_block and "code: '2026Legend'" in coupon_block, coupon_block[:200])
check('2026Legend 보상 상수: pt 20260 · cash 20260000 · tk 2 · lb 1 · tc 3 · hc 3',
      all(x in coupon_block for x in ['pt: 20260', 'cash: 20260000', 'tk: 2', 'lb: 1', 'tc: 3', 'hc: 3']), coupon_block)

css_need = ['.h2-btm-row', '.h2-couponbtn', '.coupon-box', '.coupon-row', '.coupon-input', '.coupon-submit', '.coupon-feedback',
            '.coupon-feedback.err', '.coupon-feedback.warn', '.coupon-used', '.coupon-used-item', '.coupon-win', '.coupon-reward', '.cr-item']
missing = [c for c in css_need if c not in styles]
check('styles.css v1.3.1 신규 클래스 규칙', len(missing) == 0, missing)

# 하단 같은 줄 배치: h2-bottom > h2-btm-row (스카우트 + 쿠폰) > 플레이
row_m = re.search(r"<div class=\"h2-bottom\">'\s*\+\s*'<div class=\"h2-btm-row\">'(.*?)'<button type=\"button\" class=\"h2-playbtn\"", app, re.S)
check('홈 하단: 스카우트 + 쿠폰 버튼이 한 .h2-btm-row 안, 그 아래 플레이 버튼',
      bool(row_m) and 'h2-scoutbtn' in row_m.group(1) and 'h2-couponbtn' in row_m.group(1) and 'data-act="open-coupon"' in row_m.group(1) and 'data-act="open-scout"' in row_m.group(1),
      row_m.group(0)[:260] if row_m else 'no match')
check('newSave 에 coupons: {} 초기화', 'coupons: {},' in app)
check('loadSave 에 coupons 기본값 마이그레이션', "if (!s.coupons || typeof s.coupons !== 'object'" in app)

# ---------- 1. 홈 화면 🎟 쿠폰 버튼 렌더 ----------
ctx = fresh()
r = j(ctx, """(function(){
  var out = {};
  KBOLegend.setTab('home');
  var html = document.getElementById('view').innerHTML;
  out.hasRow = html.indexOf('class="h2-btm-row"') >= 0;
  out.scout = html.indexOf('class="h2-scoutbtn" data-act="open-scout"') >= 0;
  out.coupon = html.indexOf('class="h2-couponbtn" data-act="open-coupon"') >= 0;
  out.couponLabel = html.indexOf('h2-coupon-ico') >= 0 && html.indexOf('<span>쿠폰</span>') >= 0;
  out.couponIco = html.indexOf('🎟') >= 0;
  out.order = { scout: html.indexOf('data-act="open-scout"'), coupon: html.indexOf('data-act="open-coupon"'), play: html.indexOf('data-act="open-league"') };
  var rm = /<div class="h2-btm-row">([\\s\\S]*?)<\\/div>/.exec(html);
  out.rowHasBoth = !!rm && rm[1].indexOf('open-scout') >= 0 && rm[1].indexOf('open-coupon') >= 0 && rm[1].indexOf('open-league') < 0;
  return out;
})()""")
check('홈 화면에 스카우트와 같은 줄(.h2-btm-row) 🎟 쿠폰 버튼 렌더',
      r['hasRow'] and r['scout'] and r['coupon'] and r['couponLabel'] and r['couponIco'], r)
check('홈 버튼 순서: 스카우트 → 쿠폰 → (다음 줄) 플레이 · 한 줄에 스카우트+쿠폰만', r['order']['scout'] < r['order']['coupon'] < r['order']['play'] and r['rowHasBoth'], r['order'])

# ---------- 2. 🎟 쿠폰 클릭 → 모달 (입력창 · 등록 버튼) ----------
r = j(ctx, """(function(){
  var out = {};
  __click('open-coupon');
  var body = document.getElementById('modalBody').innerHTML;
  var title = document.getElementById('modalTitle').innerHTML;
  out.title = title;
  out.input = body.indexOf('id="couponCode"') >= 0 && body.indexOf('placeholder="예: 2026Legend"') >= 0;
  out.btn = body.indexOf('data-act="coupon-redeem"') >= 0 && body.indexOf('>등록<') >= 0;
  out.modalRoot = document.getElementById('modalRoot').firstChild !== null || document.body.classList.contains('modal-open');
  out.empty = body.indexOf('아직 사용한 쿠폰이 없습니다.') >= 0;
  out.usedCount = body.indexOf('사용한 쿠폰 0 / 1') >= 0;
  out.fb = body.indexOf('id="couponFeedback"') >= 0;
  return out;
})()""")
check('🎟 쿠폰 클릭 → 모달 열림 · 입력창(placeholder 예: 2026Legend) · [등록] 버튼 · 피드백 영역',
      '쿠폰' in r['title'] and r['input'] and r['btn'] and r['modalRoot'] and r['fb'], r)
check('사용 전 모달: 사용한 쿠폰 0 / 1 · 빈 목록 안내', r['empty'] and r['usedCount'], r)

# ---------- 3. 2026Legend 등록 → 정확한 보상 지급 + 저장 + 보상 팝업 ----------
r = j(ctx, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var before = __res();
  __click('open-coupon');
  __setCoupon('2026Legend');
  __click('coupon-redeem');
  var after = __res();
  out.before = before; out.after = after;
  out.coupons = s.coupons;
  out.title = document.getElementById('modalTitle').innerHTML;
  out.body = document.getElementById('modalBody').innerHTML;
  out.hdPt = document.getElementById('hdPt').textContent;
  out.hdTk = document.getElementById('hdTk').textContent;
  out.raw = localStorage.getItem('kbo_legend_save_v1');
  return out;
})()""")
d = delta(r['before'], r['after'])
check('2026Legend 등록 시 정확히 보상 지급: P 20,260 · ₩2,026만 · 스카우트권 2 · 돌파권 1 · 훈련카드 3 · 강화카드 3',
      d == EXPECT_REWARD, d)
check('save.coupons 에 2026legend 사용 기록 저장 (code · at)', '2026legend' in r['coupons'] and r['coupons']['2026legend'].get('code') == '2026Legend' and isinstance(r['coupons']['2026legend'].get('at'), (int, float)), r['coupons'])
saved = json.loads(r['raw'])
check('localStorage 저장에도 coupons.2026legend 남음', saved.get('coupons', {}).get('2026legend', {}).get('code') == '2026Legend', saved.get('coupons'))
check('성공 보상 팝업: 제목 "🎉 쿠폰 등록 완료!" + 6개 보상 타일(P 20,260 / ₩2,026만 / 스카우트권 2장 / 돌파권 1장 / 훈련카드 3장 / 강화카드 3장)',
      '쿠폰 등록 완료' in r['title'] and 'P 20,260' in r['body'] and '₩2,026만' in r['body']
      and r['body'].count('coupon-reward') >= 1 and r['body'].count('class="cr-item"') == 6
      and all(x in r['body'] for x in ['스카우트권', '>2장<', '돌파권', '>1장<', '훈련카드', '>3장<', '강화카드', '다시 사용할 수 없습니다']), r['body'][:400])
check('보상 후 헤더 포인트/스카우트권 갱신', r['hdPt'] == '40,260' and r['hdTk'] == '3', (r['hdPt'], r['hdTk']))

# ---------- 4. 재사용 차단 + 사용한 쿠폰 목록 ----------
r = j(ctx, """(function(){
  var out = {};
  var before = __res();
  __click('open-coupon');
  var body1 = document.getElementById('modalBody').innerHTML;
  out.list = body1.indexOf('사용한 쿠폰 1 / 1') >= 0 && body1.indexOf('coupon-used-item') >= 0 && body1.indexOf('>2026Legend<') >= 0 && body1.indexOf('사용 완료') >= 0;
  __setCoupon('2026legend');
  __click('coupon-redeem');
  var after = __res();
  out.delta = {};
  Object.keys(after).forEach(function(k){ if(after[k] !== before[k]) out.delta[k] = after[k] - before[k]; });
  out.body = document.getElementById('modalBody').innerHTML;
  out.title = document.getElementById('modalTitle').innerHTML;
  out.direct = KBOLegend.redeemCoupon('2026Legend');
  return out;
})()""")
check('재등록 모달: 사용한 쿠폰 1 / 1 · 2026Legend 사용 완료 목록 표시', r['list'])
check('이미 사용한 쿠폰(소문자 2026legend) 재등록 차단 — 보상 0 · "이미 사용한 쿠폰" 경고 표시',
      r['delta'] == {} and '이미 사용한 쿠폰' in r['body'] and 'coupon-feedback show warn' in r['body'] and r['direct']['ok'] is False and r['direct']['reason'] == 'used', (r['delta'], r['direct'], r['body'][:260]))

# ---------- 5. 잘못된 코드 · 빈 코드 거부 (새 저장) ----------
ctx2 = fresh()
r = j(ctx2, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var before = __res();
  __click('open-coupon');
  __setCoupon('2026Legnd');
  __click('coupon-redeem');
  out.wrongBody = document.getElementById('modalBody').innerHTML;
  out.wrongDelta = (function(){ var a = __res(), d = {}; Object.keys(a).forEach(function(k){ if(a[k] !== before[k]) d[k] = a[k] - before[k]; }); return d; })();
  out.couponsAfterWrong = JSON.parse(JSON.stringify(s.coupons));
  out.inputKept = out.wrongBody.indexOf('value="2026Legnd"') >= 0;
  __setCoupon('   ');
  __click('coupon-redeem');
  out.emptyBody = document.getElementById('modalBody').innerHTML;
  out.directEmpty = KBOLegend.redeemCoupon('');
  out.directWrong = KBOLegend.redeemCoupon('NOPE-CODE');
  out.directNull = KBOLegend.redeemCoupon(null);
  return out;
})()""")
check('없는 코드 2026Legnd 거부 — 보상 0 · coupons 비어 있음 · 오류 문구 · 입력값 유지',
      r['wrongDelta'] == {} and r['couponsAfterWrong'] == {} and '존재하지 않는 쿠폰 코드' in r['wrongBody']
      and 'coupon-feedback show err' in r['wrongBody'] and r['inputKept'] and r['directWrong']['reason'] == 'invalid', (r['wrongDelta'], r['couponsAfterWrong'], r['wrongBody'][:260]))
check('빈 코드/공백 거부 — "쿠폰 코드를 입력하세요."', '쿠폰 코드를 입력하세요.' in r['emptyBody'] and r['directEmpty']['reason'] == 'empty' and r['directNull']['reason'] == 'empty', (r['directEmpty'], r['directNull']))

# ---------- 6. 대소문자 · 앞뒤 공백 무시 (소문자 2026legend) ----------
ctx3 = fresh()
r = j(ctx3, """(function(){
  var out = {};
  var before = __res();
  __click('open-coupon');
  __setCoupon('  2026legend  ');
  __click('coupon-redeem');
  var after = __res();
  out.delta = {}; Object.keys(after).forEach(function(k){ if(after[k] !== before[k]) out.delta[k] = after[k] - before[k]; });
  out.coupons = KBOLegend.save().coupons;
  out.title = document.getElementById('modalTitle').innerHTML;
  return out;
})()""")
check('소문자+앞뒤 공백 "  2026legend  " 등록 성공 — 같은 보상 · save.coupons 키 2026legend',
      r['delta'] == EXPECT_REWARD and r['coupons'].get('2026legend', {}).get('code') == '2026Legend' and '쿠폰 등록 완료' in r['title'], r)

# ---------- 7. Enter 키로 등록 (대문자 2026LEGEND) ----------
ctx4 = fresh()
r = j(ctx4, """(function(){
  var out = {};
  var before = __res();
  __click('open-coupon');
  __setCoupon('2026LEGEND');
  __keydown('Enter', 'couponCode');
  var after = __res();
  out.delta = {}; Object.keys(after).forEach(function(k){ if(after[k] !== before[k]) out.delta[k] = after[k] - before[k]; });
  out.title = document.getElementById('modalTitle').innerHTML;
  // 다른 키/다른 입력란은 무시
  __keydown('a', 'couponCode');
  out.delta2 = {}; var b2 = __res(); __keydown('Enter', 'obName'); var a2 = __res();
  Object.keys(a2).forEach(function(k){ if(a2[k] !== b2[k]) out.delta2[k] = a2[k] - b2[k]; });
  return out;
})()""")
check('Enter 키로 등록 (대문자 2026LEGEND) 성공 · 다른 키/다른 입력란은 무시',
      r['delta'] == EXPECT_REWARD and '쿠폰 등록 완료' in r['title'] and r['delta2'] == {}, r)

# ---------- 8. 재로드 유지 · v1.3.0 저장 마이그레이션 ----------
raw = ctx.eval("localStorage.getItem('kbo_legend_save_v1')")
ctx5 = boot({'kbo_legend_save_v1': raw})
r = j(ctx5, """(function(){
  var out = {};
  var s = KBOLegend.save();
  out.version = s.version;
  out.coupons = s.coupons;
  out.again = KBOLegend.redeemCoupon('2026legend');
  out.res = JSON.parse(JSON.stringify(s.res));
  return out;
})()""")
check('저장 후 재로드: coupons 유지 · version v1.3.1 · 재사용 차단', r['version'] == 'v1.3.1' and '2026legend' in r['coupons'] and r['again']['ok'] is False and r['again']['reason'] == 'used', r)

# v1.3.0 저장 마이그레이션: coupons 필드 없음 + version v1.3.0
old_save = json.loads(raw)
old_save.pop('coupons', None)
old_save['version'] = 'v1.3.0'
old_res = dict(old_save['res'])
old_roster_len = len(old_save.get('roster', []))
ctx6 = boot({'kbo_legend_save_v1': json.dumps(old_save, ensure_ascii=False)})
ctx6.eval(CLICK)
r = j(ctx6, """(function(){
  var out = {};
  var s = KBOLegend.save();
  out.ok = !!s;
  out.version = s.version;
  out.coupons = JSON.parse(JSON.stringify(s.coupons));
  out.rosterLen = s.roster.length;
  out.resBefore = JSON.parse(JSON.stringify(s.res));
  KBOLegend.setTab('home');
  out.couponBtn = document.getElementById('view').innerHTML.indexOf('data-act="open-coupon"') >= 0;
  var before = __res();
  var rr = KBOLegend.redeemCoupon('2026Legend');
  out.redeem = rr.ok;
  out.gain = s.res.pt - before.pt;
  out.couponsAfter = JSON.parse(JSON.stringify(s.coupons));
  return out;
})()""")
res_same = r['resBefore'] == old_res
check('v1.3.0 저장 마이그레이션: coupons = {} 자동 추가 · 카드/자원 그대로 · version v1.3.1',
      r['ok'] and r['version'] == 'v1.3.1' and r['coupons'] == {} and r['rosterLen'] == old_roster_len and res_same, (r['coupons'], r['resBefore'], old_res))
check('마이그레이션된 기존 저장에서도 홈 🎟 쿠폰 버튼 + 2026Legend 등록 가능', r['couponBtn'] and r['redeem'] and r['gain'] == 20260 and '2026legend' in r['couponsAfter'], r)

# coupons 필드가 이상한 값(null/배열)이어도 {} 로 복구
bad_save = json.loads(raw)
bad_save['coupons'] = ['broken']
ctx7 = boot({'kbo_legend_save_v1': json.dumps(bad_save, ensure_ascii=False)})
r = j(ctx7, "KBOLegend.save().coupons")
check('coupons 필드가 배열 등 손상돼도 {} 로 복구', r == {}, r)

# ---------- 9. 페이지/모달 외 화면 영향 없음 (모달 닫기) ----------
ctx8 = fresh()
r = j(ctx8, """(function(){
  var out = {};
  __click('open-coupon');
  out.open = document.body.classList.contains('modal-open');
  __click('modal-close');
  out.closed = !document.body.classList.contains('modal-open');
  out.homeStill = document.getElementById('view').innerHTML.indexOf('data-act="open-coupon"') >= 0;
  return out;
})()""")
check('모달 닫기 동작 · 홈 화면 유지', r['open'] and r['closed'] and r['homeStill'], r)

# ---------- 결과 ----------
passed = sum(1 for _, ok in results if ok)
total = len(results)
print(f'\n== v1.3.1 검증: {passed}/{total} 통과 ==')
sys.exit(0 if passed == total else 1)
