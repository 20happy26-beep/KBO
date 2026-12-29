#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.4.2 검증 — 다중 겹침 스탯 게이지 바 (100 단위 레이어).
- 0~100 1층 기본 / 101~200 1층 100% + 2층 골드 (val-100)% / 201~300 2층 100% + 3층 마젠타 (val-200)% / 301+ 3층 100% + 4층 에메랄드 (val-300)%(400+ 100%)
- test values 0, 50, 100, 101, 150, 200, 201, 250, 320, 400 → 정확한 레이어 스택/퍼센트
- 카드 상세 모달 · 성장 화면 미리보기 · 도감 상세 3개 렌더러 모두 공용 statBarHtml 사용
- 고티어 숫자 색(.sv-t2/3/4) + ×2/×3/×4 배지 · 100 이하 ×0 자리 유지
- v1.4.1 저장 호환
"""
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
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:500]) if detail != '' else ''))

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
function __addCard(uid, dataUid){
  var s = KBOLegend.save();
  var d = KBOLegend.data().cardByUid[dataUid];
  s.roster.push({ uid: uid, card: dataUid, star: d.star, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0, trainCapBonus: 0, spTrainLv: 0, pot: [0,0,0,0,0], failStreak: 0 });
  return s.roster[s.roster.length - 1];
}
function __rows(html){
  var out = [];
  var re = /<div class="stat-row">(.*?)<\/div>/g, m;
  while ((m = re.exec(html))) {
    var p = m[1];
    var sl = /<span class="sl">([^<]*)<\/span>/.exec(p);
    var sv = /<span class="sv([^"]*)">([^<]*)<\/span>/.exec(p);
    var bar = /<span class="sbar sb-t(\d+)"[^>]*data-val="([^"]*)" data-tier="(\d+)">(.*?)<\/span>/.exec(p);
    var layers = [];
    if (bar) {
      var lre = /<i class="sb-l sb-l(\d+)" style="width:([0-9.]+)%"><\/i>/g, lm;
      while ((lm = lre.exec(bar[4]))) layers.push({ layer: Number(lm[1]), width: Number(lm[2]) });
    }
    var tag = /<span class="sb-x sb-x(\d+)"[^>]*>([^<]*)<\/span>/.exec(p);
    out.push({
      sl: sl ? sl[1] : null, svCls: sv ? sv[1] : null, sv: sv ? sv[2] : null,
      tier: bar ? Number(bar[3]) : null, val: bar ? Number(bar[2]) : null,
      layers: layers, tagCls: tag ? Number(tag[1]) : null, tag: tag ? tag[2] : null
    });
  }
  return out;
}
function __barLayers(html){
  var m = /<span class="sbar sb-t(\d+)"[^>]*data-val="([^"]*)" data-tier="(\d+)">(.*?)<\/span>/.exec(html);
  var layers = [];
  if (!m) return { tier: null, val: null, layers: layers };
  var lre = /<i class="sb-l sb-l(\d+)" style="width:([0-9.]+)%"><\/i>/g, lm;
  while ((lm = lre.exec(m[4]))) layers.push({ layer: Number(lm[1]), width: Number(lm[2]) });
  return { tier: Number(m[3]), val: Number(m[2]), layers: layers };
}
'''

def fresh():
    ctx = boot()
    ctx.eval(CLICK)
    ctx.eval('__onboard();')
    return ctx

# ---------- 0. 정적 검사 ----------
try:
    esprima.parseScript(app)
    check('esprima 문법 검사 통과', True)
except Exception as e:
    check('esprima 문법 검사 통과', False, e)

check("VERSION = 'v1.4.2'", "var VERSION = 'v1.4.2';" in app)
check('app.js 헤더 주석 v1.4.2', 'KBO경영 - 더 레전드 — v1.4.2' in app[:200])
check('index.html v1.4.2 / 캐시버스터 142',
      'verTag">v1.4.2<' in index_html and 'styles.css?v=142' in index_html and 'app.js?v=142' in index_html,
      (re.search(r'verTag">[^<]*<', index_html).group(0) if re.search(r'verTag">[^<]*<', index_html) else ''))
check('PATCH_NOTES 최상단 v1.4.2 → v1.4.1', 0 <= app.find("version: 'v1.4.2'") < app.find("version: 'v1.4.1'"))
check('README v1.4.2 반영 (제목 · 패치 항목 · 검증 안내)',
      '# ⚾ KBO경영 - 더 레전드 — v1.4.2' in readme and '**v1.4.2**' in readme and 'verify_v142.py' in readme)

# 공용 헬퍼 존재 · 기존 clamp(0,100) 스탯 바 제거 · 3개 렌더러 모두 사용
check('공용 헬퍼 statBarHtml / statTierOf / statTierTag / statTierCls 정의',
      all(x in app for x in ['function statBarHtml(val, extraClass)', 'function statTierOf(val)', 'function statTierTag(val)', 'function statTierCls(val)']))
check('기존 스탯 바(<span class="sbar"><i style="width:clamp…%">) 완전 제거',
      '<span class="sbar"><i style="width:' not in app and not re.search(r'sbar"><i style="width:\' \+ clamp', app))
call_sites = app.count('+ statBarHtml(')
check('카드 상세 모달 · 성장 미리보기 · 도감 상세 3개 렌더러 모두 statBarHtml 사용',
      call_sites == 3 and 'statBarHtml(aft)' in app and 'statBarHtml(v)' in app and 'statBarHtml(sv)' in app,
      call_sites)

# CSS 레이어 규칙
css_need = ['.sb-l1', '.sb-l2', '.sb-l3', '.sb-l4', '@keyframes sbShimmer', '.sb-x2', '.sb-x3', '.sb-x4', '.sb-x0',
            '.sv.sv-t2', '.sv.sv-t3', '.sv.sv-t4']
missing = [c for c in css_need if c not in styles]
check('styles.css v1.4.2 겹침 레이어 · 배지 · 고티어 숫자 색 규칙', len(missing) == 0, missing)
def rule(sel):
    m = re.search(re.escape(sel) + r'\s*\{([^}]*)\}', styles)
    return m.group(1) if m else ''
r1 = rule('.stat-row .sbar .sb-l1'); r2 = rule('.stat-row .sbar .sb-l2'); r3 = rule('.stat-row .sbar .sb-l3'); r4 = rule('.stat-row .sbar .sb-l4')
check('CSS 1층 기본(파랑→골드) · 2층 골드(#f59e0b→#fbbf24) · 3층 마젠타(#a855f7→#ec4899) · 4층 에메랄드/시머',
      'linear-gradient' in r1 and '#4c9dff' in r1 and '#ffb83d' in r1
      and '#f59e0b' in r2 and '#fbbf24' in r2 and 'box-shadow' in r2
      and '#a855f7' in r3 and '#ec4899' in r3 and 'box-shadow' in r3
      and '#06b6d4' in r4 and '#10b981' in r4 and 'animation' in r4 and 'box-shadow' in r4,
      (r1, r2, r3, r4))
check('CSS 레이어 z-index 순서 1 < 2 < 3 < 4 · 절대 겹침(position:absolute)',
      'z-index: 1' in r1 and 'z-index: 2' in r2 and 'z-index: 3' in r3 and 'z-index: 4' in r4
      and 'position: absolute' in rule('.stat-row .sbar .sb-l'))

# ---------- 1. statBarHtml 정확한 레이어 스택 (0, 50, 100, 101, 150, 200, 201, 250, 320, 400) ----------
ctx = fresh()
r = j(ctx, """(function(){
  var vals = [0, 50, 100, 101, 150, 200, 201, 250, 320, 400];
  var out = {};
  vals.forEach(function(v){ out[v] = __barLayers(KBOLegend.statBarHtml(v)); });
  out.tiers = [100, 100.1, 200, 200.1, 300, 300.1, 301, 400].map(function(v){ return [v, KBOLegend.statTierOf(v)]; });
  out.tags = [50, 100, 101, 150, 200, 201, 250, 301, 320].map(function(v){ return [v, KBOLegend.statTierTag(v)]; });
  out.cls = [99, 100, 101, 200, 201, 300, 301].map(function(v){ return [v, KBOLegend.statTierCls(v)]; });
  return out;
})()""")

EXPECT = {
    0:   (1, [0]),
    50:  (1, [50]),
    100: (1, [100]),
    101: (2, [100, 1]),
    150: (2, [100, 50]),
    200: (2, [100, 100]),
    201: (3, [100, 100, 1]),
    250: (3, [100, 100, 50]),
    320: (4, [100, 100, 100, 20]),
    400: (4, [100, 100, 100, 100]),
}
stack_ok = True
det = []
for v, (tier, widths) in EXPECT.items():
    got = r[str(v)]
    got_widths = [x['width'] for x in got['layers']]
    got_layers = [x['layer'] for x in got['layers']]
    cond = got['tier'] == tier and got_widths == widths and got_layers == list(range(1, tier + 1)) and got['val'] == v
    if not cond:
        stack_ok = False
        det.append((v, got, tier, widths))
check('statBarHtml: 0·50·100·101·150·200·201·250·320·400 정확한 레이어 스택과 퍼센트', stack_ok, det if det else '')
check('150 = 1층 100% + 2층 50% (기본 바 꽉 참 + 골드 50%)', [x['width'] for x in r['150']['layers']] == [100, 50], r['150'])
check('250 = 1·2층 100% + 3층 50% (골드 꽉 참 + 마젠타 50%)', [x['width'] for x in r['250']['layers']] == [100, 100, 50], r['250'])
check('320 = 1·2·3층 100% + 4층 20% (에메랄드 20%)', [x['width'] for x in r['320']['layers']] == [100, 100, 100, 20], r['320'])
check('tier 경계: 100→1 · 100.1→2 · 200→2 · 200.1→3 · 300→3 · 300.1→4 · 301→4 · 400→4',
      r['tiers'] == [[100, 1], [100.1, 2], [200, 2], [200.1, 3], [300, 3], [300.1, 4], [301, 4], [400, 4]], r['tiers'])
tag_ok = True
tag_det = []
for v, html in r['tags']:
    if v <= 100:
        cond = 'sb-x0' in html and '×' not in html
    elif v <= 200:
        cond = 'sb-x2' in html and '>×2<' in html
    elif v <= 300:
        cond = 'sb-x3' in html and '>×3<' in html
    else:
        cond = 'sb-x4' in html and '>×4<' in html
    if not cond:
        tag_ok = False
        tag_det.append((v, html))
check('tier 배지: 100 이하 ×0(숨김 자리 유지) · 101~200 ×2 · 201~300 ×3 · 301+ ×4', tag_ok, tag_det if tag_det else '')
check('숫자 색 클래스: 99/100 → 없음 · 101/200 → sv-t2 · 201/300 → sv-t3 · 301 → sv-t4',
      r['cls'] == [[99, ''], [100, ''], [101, ' sv-t2'], [200, ' sv-t2'], [201, ' sv-t3'], [300, ' sv-t3'], [301, ' sv-t4']], r['cls'])

# ---------- 2. 카드 상세 모달 (renderCardModal / openCardModal) ----------
SIG = 'signature-samsung-2026-62404'   # 구자욱 · con 99 × 1.08 = 106.9 (>100)
r = j(ctx, """(function(){
  var out = {};
  var c = __addCard('SIG1', '"""+SIG+"""');
  var k = KBOLegend.calc(c);
  out.final = k.final;
  KBOLegend.openCardModal('SIG1');
  var body = document.getElementById('modalBody').innerHTML;
  out.rows = __rows(body);
  out.hasQuick = body.indexOf('cd-quick-grow') >= 0;
  out.hasStat = body.indexOf('stat-grid') >= 0;
  out.oldSbar = body.indexOf('<span class="sbar"><i') >= 0;
  return out;
})()""")
rows = r['rows']
by_sl = {x['sl']: x for x in rows}
con = by_sl.get('컨택')
check('카드 상세 모달: 구자욱 시그니처 con 106.9 → 기본 100% + 2층 골드 6.9% (tier 2) · 숫자 106.9 그대로 표시 · ×2 배지',
      con is not None and con['tier'] == 2 and [x['width'] for x in con['layers']] == [100, 6.9]
      and con['sv'] == '106.9' and con['svCls'] == ' sv-t2' and con['tag'] == '×2' and con['tagCls'] == 2,
      con)
check('카드 상세 모달: 100 이하 능력치(pwr 88.6 등)는 1층 단일 바 + ×0 자리(빈 배지) · 기본 색',
      all(x['tier'] == 1 and len(x['layers']) == 1 and x['layers'][0]['width'] == float(x['sv']) and x['tagCls'] == 0 and x['svCls'] == ''
          for x in rows if float(x['sv']) <= 100) and len([x for x in rows if float(x['sv']) <= 100]) >= 1,
      [x for x in rows if float(x['sv']) <= 100][:2])
check('카드 상세 모달: 모든 스탯 행이 겹침 바(statBarHtml) 사용 — 옛 단일 바 없음 · 6개 행 모두 파싱',
      len(rows) == 6 and all(x['tier'] in (1, 2, 3, 4) and len(x['layers']) == x['tier'] for x in rows) and (not r['oldSbar']) and r['hasQuick'],
      [(x['sl'], x['sv'], x['tier'], [l['width'] for l in x['layers']]) for x in rows])
# 모달 값과 cardCalc().final 정확히 일치
final = r['final']
exp_ok = True
for sl, key in [('컨택', 'con'), ('파워', 'pwr'), ('선구', 'eye'), ('주루', 'spd'), ('수비', 'fld'), ('클러치', 'clu')]:
    v = final[key]
    row = by_sl.get(sl)
    if row is None or float(row['sv']) != v:
        exp_ok = False
check('카드 상세 모달: 표시 숫자 = cardCalc().final 정확값 (잘림·반올림 오류 없음)', exp_ok, (final, [(x['sl'], x['sv']) for x in rows]))

# ---------- 3. 201+ / 301+ 를 실제 카드 모달에서 (성장 주입) ----------
r = j(ctx, """(function(){
  var out = {};
  var s = KBOLegend.save();
  var c = s.roster.filter(function(x){ return x.uid === 'SIG1'; })[0];
  // 잠재력·특훈·훈련·강화를 넣어 con 을 150.9 / 250.9 / 320.9 로 올린다
  c.trainAlloc = [{con: 44}];    // +44 → 150.9
  var k150 = KBOLegend.calc(c);
  KBOLegend.openCardModal('SIG1');
  out.row150 = __rows(document.getElementById('modalBody').innerHTML).filter(function(x){ return x.sl === '컨택'; })[0];
  out.val150 = k150.final.con;
  c.trainAlloc = [{con: 144}];   // +144 → 250.9
  var k250 = KBOLegend.calc(c);
  KBOLegend.openCardModal('SIG1');
  out.row250 = __rows(document.getElementById('modalBody').innerHTML).filter(function(x){ return x.sl === '컨택'; })[0];
  out.val250 = k250.final.con;
  c.trainAlloc = [{con: 214}];   // +214 → 320.9
  var k320 = KBOLegend.calc(c);
  KBOLegend.openCardModal('SIG1');
  out.row320 = __rows(document.getElementById('modalBody').innerHTML).filter(function(x){ return x.sl === '컨택'; })[0];
  out.val320 = k320.final.con;
  return out;
})()""")
check('실제 모달 150.9: 1층 100% + 2층 골드 50.9% · ×2',
      r['val150'] == 150.9 and [x['width'] for x in r['row150']['layers']] == [100, 50.9] and r['row150']['tag'] == '×2', (r['val150'], r['row150']))
check('실제 모달 250.9: 1·2층 100% + 3층 마젠타 50.9% · ×3',
      r['val250'] == 250.9 and [x['width'] for x in r['row250']['layers']] == [100, 100, 50.9] and r['row250']['tag'] == '×3', (r['val250'], r['row250']))
check('실제 모달 320.9: 1·2·3층 100% + 4층 에메랄드 20.9% · ×4',
      r['val320'] == 320.9 and [x['width'] for x in r['row320']['layers']] == [100, 100, 100, 20.9] and r['row320']['tag'] == '×4', (r['val320'], r['row320']))

# ---------- 4. 성장 화면 미리보기 (훈련 · 강화 · 특훈) ----------
ctx2 = fresh()
r = j(ctx2, """(function(){
  var out = {};
  __addCard('SIG1', '"""+SIG+"""');
  var c = KBOLegend.save().roster.filter(function(x){ return x.uid === 'SIG1'; })[0];
  var ui = KBOLegend.ui();
  ui.tab = 'roster'; ui.roster.view = 'grow'; ui.roster.mode = 'train'; ui.roster.uid = 'SIG1';
  KBOLegend.render();
  var body = document.getElementById('view').innerHTML;
  out.trainHasPreview = body.indexOf('grow-preview') >= 0;
  out.trainRows = __rows(body);
  // 강화 화면
  ui.roster.mode = 'enh'; KBOLegend.render();
  out.enhRows = __rows(document.getElementById('view').innerHTML);
  // 특훈 화면
  ui.roster.mode = 'special'; KBOLegend.render();
  out.spRows = __rows(document.getElementById('view').innerHTML);
  out.modeNames = ['train','enh','special'].map(function(m){ return typeof KBOLegend.growthModes()[m]; });
  // 직접 헬퍼: after 150 / 250
  var k = KBOLegend.calc(c);
  var after = {}; Object.keys(k.final).forEach(function(key){ after[key] = k.final[key]; });
  after.con = 150;
  out.direct150 = __rows(KBOLegend.growStatPreview('테스트', k, after, k.ovr, ''));
  after.con = 250;
  out.direct250 = __rows(KBOLegend.growStatPreview('테스트', k, after, k.ovr, ''));
  // 잠재력 화면(능력치 바는 없지만 화면은 정상 렌더)
  ui.roster.mode = 'pot'; KBOLegend.render();
  out.potBody = document.getElementById('view').innerHTML.length;
  return out;
})()""")
def con_row(rows):
    xs = [x for x in rows if x['sl'] == '컨택']
    return xs[0] if xs else None
tr = con_row(r['trainRows'])
check('성장 화면(훈련) 미리보기: 106.9 → 레벨업 후 값이 tier 2 바(1층 100% + 2층 (aft-100)%) · ×2 배지 · 6행 모두 파싱',
      r['trainHasPreview'] and len(r['trainRows']) == 6 and tr is not None and tr['tier'] == 2
      and [x['width'] for x in tr['layers']] == [100, round(float(tr['val']) - 100, 1)]
      and tr['tag'] == '×2' and len(r['trainRows']) == 6,
      tr)
er = con_row(r['enhRows']); sr = con_row(r['spRows'])
check('성장 화면(강화 · 특훈) 미리보기도 같은 겹침 바 사용 (tier 2 · ×2)',
      er is not None and sr is not None and er['tier'] == 2 and sr['tier'] == 2
      and [x['width'] for x in er['layers']] == [100, round(float(er['val']) - 100, 1)]
      and [x['width'] for x in sr['layers']] == [100, round(float(sr['val']) - 100, 1)]
      and er['tag'] == '×2' and sr['tag'] == '×2', (er, sr))
d150 = con_row(r['direct150']); d250 = con_row(r['direct250'])
check('growStatPreview 직접 호출: aft 150 → [100, 50] ×2 · aft 250 → [100, 100, 50] ×3',
      d150 is not None and d250 is not None
      and [x['width'] for x in d150['layers']] == [100, 50] and d150['tag'] == '×2'
      and [x['width'] for x in d250['layers']] == [100, 100, 50] and d250['tag'] == '×3',
      (d150, d250))
check('성장 화면(잠재력) 정상 렌더 (회귀 없음)', r['potBody'] > 200, r['potBody'])

# ---------- 5. 도감 상세 (showDexCard) ----------
r = j(ctx2, """(function(){
  var out = {};
  KBOLegend.showDexCard('"""+SIG+"""');
  var body = document.getElementById('modalBody').innerHTML;
  out.rows = __rows(body);
  out.oldSbar = body.indexOf('<span class="sbar"><i') >= 0;
  var d = KBOLegend.data().cardByUid['"""+SIG+"""'];
  out.stats = d.stats;
  return out;
})()""")
drows = r['rows']
dcon = [x for x in drows if x['sl'] == '컨택'][0]
check('도감 카드 상세: 능력치 행이 겹침 바(statBarHtml) 사용 · 99 → 1층 100% 아니고 99% 바 · 옛 단일 바 없음',
      len(drows) == 6 and (not r['oldSbar']) and dcon['tier'] == 1 and [x['width'] for x in dcon['layers']] == [99.0]
      and dcon['sv'] == '99' and dcon['tagCls'] == 0,
      dcon)

# ---------- 6. 회귀: 카드 모달 탭 · 기존 저장 호환 (v1.4.1 → v1.4.2) ----------
ctx3 = fresh()
raw = ctx3.eval("localStorage.getItem('kbo_legend_save_v1')")
old = json.loads(raw)
old['version'] = 'v1.4.1'
roster_len = len(old['roster'])
games0 = old['stat'].get('games', 0)
ctx4 = boot({'kbo_legend_save_v1': json.dumps(old, ensure_ascii=False)})
ctx4.eval(CLICK)
r = j(ctx4, """(function(){
  var out = {};
  var s = KBOLegend.save();
  out.version = s.version;
  out.appVersion = KBOLegend.version;
  out.rosterLen = s.roster.length;
  out.games = s.stat.games;
  var uid = s.roster[0].uid;
  KBOLegend.openCardModal(uid);
  out.rows = __rows(document.getElementById('modalBody').innerHTML).length;
  out.hasBar = document.getElementById('modalBody').innerHTML.indexOf('class="sbar sb-t') >= 0;
  return out;
})()""")
check('v1.4.1 저장 호환: 로드 후 version v1.4.2 · 선수단/경기 수 유지 · 카드 모달 겹침 바 정상 렌더',
      r['version'] == 'v1.4.2' and r['appVersion'] == 'v1.4.2' and r['rosterLen'] == roster_len
      and r['games'] == games0 and r['rows'] in (6,) and r['hasBar'],
      (r, roster_len, games0))

# ---------- 결과 ----------
passed = sum(1 for _, ok in results if ok)
total = len(results)
print(f'\n== v1.4.2 검증: {passed}/{total} 통과 ==')
sys.exit(0 if passed == total else 1)
