#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.4.1 검증 — 잠재력 배지 던전 OVR 해금.
- 던전 맨 위 '내 팀 OVR' 표시 (홈 '평균 OVR' = teamPower().avg 와 같은 값, 소수 1자리)
- 단계 해금 = 요일 오픈 AND 내 팀 평균 OVR > 단계 OVR (엄격히 초과 · 같으면 잠김)
- OVR 잠긴 단계: 흐림 + '🔒 OVR ○○ 초과 필요 (현재 ○○)' + 관전 도전/빠른 시뮬 disabled
- startPotMatch 에서도 OVR 재검증 후 차단 토스트 · 경기 수 증가 0
- 경계값(45.0 vs OVR 45, 51.0 vs OVR 51) 잠김 / 45.5 · 51.5 해금 / 잠재력 강화로 OVR 상승 시 해금 전환
- 요일 잠김은 그대로 유지 · 기존 던전 기능(빠른 시뮬 · 관전 도전 · 탭 전환) 회귀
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
// 토스트 기록 (toast 는 toastRoot.appendChild(el) 후 el.innerHTML 에 메시지를 넣는다)
var __toastLog = [];
(function(){
  var tr = document.getElementById('toastRoot');
  tr.appendChild = function(c){ __toastLog.push(String(c.innerHTML)); c.parentNode = tr; return c; };
})();
function __lastToast(){ return __toastLog.length ? __toastLog[__toastLog.length - 1] : ''; }
function __clearToasts(){ __toastLog.length = 0; }

// 테스트용 라인업 OVR 고정: 카드 dataUid 목록 → 로스터/라인업 교체 (앞 9 타자, 다음 5 선발, 다음 2 불펜)
function __setTeam(cards){
  var s = KBOLegend.save();
  var d = KBOLegend.data().cardByUid;
  s.roster = [];
  s.lineup = { batters: [null,null,null,null,null,null,null,null,null], sp: [null,null,null,null,null], rp: [null,null] };
  cards.forEach(function(uid, i){
    var u = 'T' + i;
    s.roster.push({ uid: u, card: uid, star: d[uid].star, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0, trainCapBonus: 0, spTrainLv: 0, pot: [0,0,0,0,0], failStreak: 0 });
    if (i < 9) s.lineup.batters[i] = u; else if (i < 14) s.lineup.sp[i - 9] = u; else s.lineup.rp[i - 14] = u;
  });
}

// 페이지의 단계 카드 파싱: [{no, ovr, cls, locked, ovrLock, lockText, chalDisabled, quickDisabled}]
function __stages(body){
  var main = body.split('<div class="pd-stages">')[1] || '';
  var parts = main.split('<div class="pd-stage g');
  var out = [];
  for (var i = 1; i < parts.length; i++) {
    var p = parts[i];
    var cls = p.slice(0, p.indexOf('"'));
    var ds = /data-stage="(\d+)"/.exec(p); var dovr = /data-ovr="(\d+)"/.exec(p);
    var lt = /<div class="pd-stage-lock">([^<]*)<\/div>/.exec(p);
    out.push({
      no: ds ? Number(ds[1]) : null, ovr: dovr ? Number(dovr[1]) : null,
      cls: cls,
      locked: /(?:^|\s)locked(?:\s|$)/.test(cls),
      ovrLock: /(?:^|\s)ovr-lock(?:\s|$)/.test(cls),
      lockText: lt ? lt[1] : null,
      chalDisabled: /data-act="pot-challenge"[^>]*disabled/.test(p),
      quickDisabled: /data-act="pot-quick"[^>]*disabled/.test(p)
    });
  }
  return out;
}
function __openIdx(){
  var di = KBOLegend.potDayInfo();
  for (var i = 0; i < 5; i++) if (di.open[i]) return i;
  return 0;
}
function __closedIdx(){
  var di = KBOLegend.potDayInfo();
  for (var i = 0; i < 5; i++) if (!di.open[i]) return i;
  return -1;
}
function __renderDungeon(typeIdx){
  KBOLegend.ui().potDungeon.type = typeIdx;
  KBOLegend.openPage('potdungeon');
  return document.getElementById('pageBody').innerHTML;
}
'''

def fresh():
    ctx = boot()
    ctx.eval(CLICK)
    ctx.eval('__onboard();')
    return ctx

CARD45 = 'live-samsung-2026-74540-s1'   # OVR 45 (강민호)
CARD46 = 'live-lotte-2026-69517-s1'     # OVR 46 (고승민)
CARD51 = 'live-kt-2026-66606-s1'        # OVR 51 (최원준)
CARD52 = 'live-kia-2026-66609-s1'       # OVR 52 (전상현)
STAGE_OVRS = [45, 51, 58, 64, 70, 77, 83, 90, 96, 102, 109, 115]

# ---------- 0. 정적 검사 ----------
try:
    esprima.parseScript(app)
    check('esprima 문법 검사 통과', True)
except Exception as e:
    check('esprima 문법 검사 통과', False, e)

check("VERSION = 'v1.4.1'", "var VERSION = 'v1.4.1';" in app)
check('app.js 헤더 주석 v1.4.1', 'KBO경영 - 더 레전드 — v1.4.1' in app[:200])
check('index.html v1.4.1 / 캐시버스터 141', 'verTag">v1.4.1<' in index_html and 'styles.css?v=141' in index_html and 'app.js?v=141' in index_html,
      (re.search(r'verTag">[^<]*<', index_html).group(0) if re.search(r'verTag">[^<]*<', index_html) else ''))
check('PATCH_NOTES 최상단 v1.4.1 → v1.4.0', 0 <= app.find("version: 'v1.4.1'") < app.find("version: 'v1.4.0'"))
check('README v1.4.1 반영 (제목 · 패치 항목 · 검증 안내)', '# ⚾ KBO경영 - 더 레전드 — v1.4.1' in readme and '**v1.4.1**' in readme and 'verify_v141.py' in readme)

css_need = ['.pd-myovr', '.pd-myovr-val', '.pd-unlock', '.pd-stage-lock', '.pd-stage.locked', '.pd-detail.locked .pd-stage.locked']
missing = [c for c in css_need if c not in styles]
check('styles.css v1.4.1 신규 규칙(내 팀 OVR 배지 · 잠긴 단계 흐림/안내)', len(missing) == 0, missing)
m_lock = re.search(r'\.pd-stage\.locked \{ ([^}]*) \}', styles)
m_override = re.search(r'\.pd-detail\.locked \.pd-stage\.locked \{ ([^}]*) \}', styles)
check('CSS: OVR 잠긴 단계 카드는 흐리게(opacity < 1) · 요일 잠김 안에서 이중 흐림 방지', bool(m_lock) and 'opacity' in m_lock.group(1) and bool(m_override) and 'opacity: 1' in m_override.group(1),
      (m_lock.group(1) if m_lock else None, m_override.group(1) if m_override else None))

# ---------- 1. 내 팀 OVR = 홈 '평균 OVR' 표시값과 일치 ----------
ctx = fresh()
r = j(ctx, """(function(){
  var out = {};
  out.version = KBOLegend.version;
  out.fns = ['potTeamOvr','potStageOvrOk','potStageOpen','potOvrLockMsg'].map(function(k){ return typeof KBOLegend[k]; });
  KBOLegend.setTab('home');
  var home = document.getElementById('view').innerHTML;
  var m = /class="h2-ovr-val">([0-9.]+)</.exec(home);
  out.homeOvr = m ? m[1] : null;
  out.tpAvg = KBOLegend.teamPower().avg;
  out.potOvr = KBOLegend.potTeamOvr();
  out.potOvrTxt = KBOLegend.potTeamOvr().toFixed(1);
  return out;
})()""")
check('버전 v1.4.1 · OVR 헬퍼 4개 노출 (potTeamOvr · potStageOvrOk · potStageOpen · potOvrLockMsg)',
      r['version'] == 'v1.4.1' and all(x == 'function' for x in r['fns']), (r['version'], r['fns']))
check('potTeamOvr() === teamPower().avg === 홈 화면 표시 평균 OVR (소수 1자리)',
      r['potOvr'] == r['tpAvg'] and r['homeOvr'] == r['potOvrTxt'], (r['potOvr'], r['tpAvg'], r['homeOvr']))
fresh_ovr = r['potOvr']
fresh_ovr_txt = r['potOvrTxt']

# ---------- 2. 던전 페이지 맨 위 '내 팀 OVR' 표시 ----------
r = j(ctx, """(function(){
  var out = {};
  KBOLegend.setTab('home');
  __click('open-play');
  __click('play-pot-dungeon');
  out.page = KBOLegend.ui().page;
  var body = document.getElementById('pageBody').innerHTML;
  out.body = body;
  out.posMy = body.indexOf('pd-myovr');
  out.posVal = body.indexOf('pd-myovr-val');
  out.posDay = body.indexOf('pd-dayline');
  out.posTabs = body.indexOf('pot-tabs');
  out.posStages = body.indexOf('pd-stages');
  var m = /<b class="pd-myovr-val">([0-9.]+)<\\/b>/.exec(body);
  out.myVal = m ? m[1] : null;
  out.hasLabel = body.indexOf('⚡ 내 팀 OVR') >= 0;
  var u = /<div class="pd-unlock">(.*?)<\\/div>/.exec(body);
  out.unlockLine = u ? u[1] : null;
  return out;
})()""")
di = j(ctx, "KBOLegend.potDayInfo()")
my_ovr_ok_stages = [i + 1 for i, ov in enumerate(STAGE_OVRS) if fresh_ovr > ov]
ovr_locked_stages = [i + 1 for i, ov in enumerate(STAGE_OVRS) if not (fresh_ovr > ov)]
check('플레이 모드 → 💎 잠재력 배지 → 던전 페이지 (ui.page potdungeon)',
      r['page'] == 'potdungeon', r['page'])
check('던전 맨 위: ⚡ 내 팀 OVR 배지가 헤더(요일 안내)보다 먼저 · 탭/단계보다 먼저 표시',
      r['posMy'] >= 0 and r['posDay'] > r['posMy'] and r['posTabs'] > r['posMy'] and r['posStages'] > r['posMy'] and r['hasLabel'] and r['posVal'] > r['posMy'],
      (r['posMy'], r['posDay'], r['posTabs'], r['posStages']))
check('상단 내 팀 OVR 값 = 홈 평균 OVR 과 같은 문자열 (48.4)',
      r['myVal'] == fresh_ovr_txt, (r['myVal'], fresh_ovr_txt))
check('헤더에 OVR 기준 해금 단계 수 표시 (내 팀 OVR 48.4 → 도전 가능 1 / 12단계)',
      r['unlockLine'] is not None and ('도전 가능 <b>%d / 12단계</b>' % len(my_ovr_ok_stages)) in r['unlockLine']
      and ('내 팀 OVR <b>%s</b>' % fresh_ovr_txt) in r['unlockLine'],
      r['unlockLine'])
check('안내 문구: 내 팀 평균 OVR이 단계 OVR보다 높아야(초과) 해금',
      '내 팀 평균 OVR이 단계 OVR보다 높아야(초과)' in r['body'] and 'pd-myovr-sub' in r['body'])

# ---------- 3. 오늘 오픈 잠재력 탭: 단계별 잠금/해금 상태 ----------
r = j(ctx, """(function(){
  var out = {};
  var di = KBOLegend.potDayInfo();
  var idx = __openIdx();
  out.openIdx = idx;
  out.isOpen = di.open[idx];
  var body = __renderDungeon(idx);
  out.stages = __stages(body);
  out.pageOvr = KBOLegend.potTeamOvr();
  out.flags = [];
  for (var s = 1; s <= 12; s++) out.flags.push([KBOLegend.potStageOvrOk(s), KBOLegend.potStageOpen(idx, s)]);
  return out;
})()""")
st = r['stages']
check('오늘 오픈 잠재력 탭: 단계 카드 12개 · data-stage 1~12 · OVR 45→115',
      len(st) == 12 and [x['no'] for x in st] == list(range(1, 13)) and [x['ovr'] for x in st] == STAGE_OVRS,
      [(x['no'], x['ovr']) for x in st])

exp_lock = []
for i, x in enumerate(st):
    ovr_ok = r['pageOvr'] > x['ovr']
    open_ok = r['isOpen'] and ovr_ok
    exp_lock.append((x['no'], ovr_ok, open_ok))
state_ok = len(st) == 12
details = []
for i, x in enumerate(st):
    no, ovr_ok, open_ok = exp_lock[i]
    cond = (x['ovrLock'] == (not ovr_ok)) and (x['locked'] == (not open_ok)) \
        and (x['chalDisabled'] == (not open_ok)) and (x['quickDisabled'] == (not open_ok))
    if ovr_ok:
        cond = cond and (x['lockText'] is None)
    else:
        cond = cond and (x['lockText'] == '🔒 OVR %d 초과 필요 (현재 %s)' % (x['ovr'], fresh_ovr_txt))
    if not cond:
        details.append(x)
    state_ok = state_ok and cond
check('내 팀 OVR 48.4(오늘 요일 오픈): OVR 45 1단계만 해금 · 2~12단계(OVR 51~115)는 OVR 잠김',
      state_ok and [x['no'] for x in st if x['ovrLock']] == ovr_locked_stages and [x['no'] for x in st if not x['locked']] == my_ovr_ok_stages,
      details if details else [(x['no'], x['cls'], x['lockText']) for x in st])
check('OVR 잠긴 단계: 🔒 OVR ○○ 초과 필요 (현재 ○○) 안내 · 관전 도전/빠른 시뮬 모두 disabled',
      all(x['lockText'] == '🔒 OVR %d 초과 필요 (현재 %s)' % (x['ovr'], fresh_ovr_txt) and x['chalDisabled'] and x['quickDisabled']
          for x in st if x['ovrLock']) and len([x for x in st if x['ovrLock']]) == len(ovr_locked_stages),
      [(x['no'], x['lockText'], x['chalDisabled'], x['quickDisabled']) for x in st if x['ovrLock']][:3])
check('해금 단계(1단계): lock 안내 없음 · 두 버튼 모두 활성 (disabled 없음)',
      (not st[0]['locked']) and (not st[0]['ovrLock']) and st[0]['lockText'] is None and (not st[0]['chalDisabled']) and (not st[0]['quickDisabled'])
      if r['isOpen'] else True,
      st[0])
check('potStageOvrOk/potStageOpen 플래그: 1단계만 true (오늘 요일 오픈 시)',
      [i + 1 for i, f in enumerate(r['flags']) if f[0]] == my_ovr_ok_stages
      and [i + 1 for i, f in enumerate(r['flags']) if f[1]] == (my_ovr_ok_stages if r['isOpen'] else []),
      r['flags'])

# ---------- 4. startPotMatch: OVR 잠긴 단계는 차단 + 안내 토스트 ----------
r = j(ctx, """(function(){
  var out = {};
  var idx = __openIdx();
  __renderDungeon(idx);
  var s = KBOLegend.save();
  out.ovr = KBOLegend.potTeamOvr();
  out.games0 = s.stat.games || 0;
  __clearToasts();
  KBOLegend.potStart(idx, 2, true);          // OVR 51 > 48.4 → 잠김
  out.gamesAfterQuick = s.stat.games || 0;
  out.toastQuick = __lastToast();
  __clearToasts();
  KBOLegend.potStart(idx, 2, false);          // 관전 도전도 잠김
  out.gamesAfterChal = s.stat.games || 0;
  out.toastChal = __lastToast();
  __clearToasts();
  __click('pot-quick', {'data-type': idx, 'data-stage': '12'});
  out.gamesAfterClick = s.stat.games || 0;
  out.toastClick = __lastToast();
  // 1단계(OVR 45 < 48.4)는 정상 시작 가능
  __clearToasts();
  KBOLegend.potStart(idx, 1, true);
  out.gamesAfterOk = s.stat.games || 0;
  out.titleOk = document.getElementById('modalTitle').innerHTML;
  return out;
})()""")
check('startPotMatch 직접 호출: OVR 잠긴 2단계(OVR 51) 차단 · 경기 수 증가 0 · 토스트에 초과 조건 안내',
      r['gamesAfterQuick'] == r['games0'] and r['gamesAfterChal'] == r['games0'] and r['gamesAfterClick'] == r['games0']
      and ('초과' in r['toastQuick']) and ('OVR 51' in r['toastQuick']) and ('현재 %s' % fresh_ovr_txt) in r['toastQuick']
      and ('초과' in r['toastChal']) and ('초과' in r['toastClick']),
      (r['games0'], r['gamesAfterQuick'], r['gamesAfterChal'], r['gamesAfterClick'], r['toastQuick'], r['toastChal']))
check('해금된 1단계(OVR 45)는 정상 시작 → 빠른 시뮬 결과 모달 (경기 수 +1)',
      r['gamesAfterOk'] == r['games0'] + 1 and '잠재력 배지 던전' in r['titleOk'] and '1단계' in r['titleOk'],
      (r['gamesAfterOk'], r['titleOk']))

# ---------- 5. 경계값 · 제어된 팀 OVR ----------
ctx.eval('var A45=' + json.dumps(CARD45) + ', A46=' + json.dumps(CARD46) + ', A51=' + json.dumps(CARD51) + ', A52=' + json.dumps(CARD52) + ';')
ctx.eval("var MAXCARD = (function(){ var d = KBOLegend.data(); var best = null, bo = -1; Object.keys(d.cardByUid).forEach(function(uid){ var c = {uid:'x',card:uid,star:d.cardByUid[uid].star,lv:0,exp:0,enh:0,enhAlloc:[],trainAlloc:[],limitLv:0,trainCapBonus:0,spTrainLv:0,pot:[0,0,0,0,0],failStreak:0}; var o = KBOLegend.calc(c).ovr; if (o > bo) { bo = o; best = uid; } }); return best; })();")
r = j(ctx, """(function(){
  var out = {};
  var idx = __openIdx();
  // 45.0 — 정확히 1단계 OVR 45 와 같음 → 잠김
  __setTeam([A45]);
  out.ovr45 = KBOLegend.potTeamOvr();
  out.ok45_1 = KBOLegend.potStageOvrOk(1);
  out.open45_1 = KBOLegend.potStageOpen(idx, 1);
  var b = __renderDungeon(idx); out.st45 = __stages(b);
  out.toast45 = '';
  __clearToasts();
  var s = KBOLegend.save(); var g0 = s.stat.games || 0;
  KBOLegend.potStart(idx, 1, true);
  out.games45 = (s.stat.games || 0) - g0; out.toast45 = __lastToast();
  // 45,45 → 45.0
  __setTeam([A45, A45]);
  out.ovr45x2 = KBOLegend.potTeamOvr(); out.ok45x2 = KBOLegend.potStageOvrOk(1);
  // 45,46 → 45.5 → 1단계 해금 · 2단계(51) 잠김
  __setTeam([A45, A46]);
  out.ovr455 = KBOLegend.potTeamOvr();
  out.ok455_1 = KBOLegend.potStageOvrOk(1); out.ok455_2 = KBOLegend.potStageOvrOk(2);
  b = __renderDungeon(idx); out.st455 = __stages(b);
  // 51.0 — 정확히 2단계 OVR 51 과 같음 → 잠김
  __setTeam([A51]);
  out.ovr51 = KBOLegend.potTeamOvr(); out.ok51_1 = KBOLegend.potStageOvrOk(1); out.ok51_2 = KBOLegend.potStageOvrOk(2);
  b = __renderDungeon(idx); out.st51 = __stages(b);
  __clearToasts(); var s2 = KBOLegend.save(); var g1 = s2.stat.games || 0;
  KBOLegend.potStart(idx, 2, true);
  out.games51 = (s2.stat.games || 0) - g1; out.toast51 = __lastToast();
  // 51,52 → 51.5 → 2단계 해금 · 3단계(58) 잠김
  __setTeam([A51, A52]);
  out.ovr515 = KBOLegend.potTeamOvr();
  out.ok515_1 = KBOLegend.potStageOvrOk(1); out.ok515_2 = KBOLegend.potStageOvrOk(2); out.ok515_3 = KBOLegend.potStageOvrOk(3);
  b = __renderDungeon(idx); out.st515 = __stages(b);
  // 잠재력 강화로 OVR 상승: 45 카드 pot [24,24,24,24,24] → 45.0 잠김 → 56 해금
  __setTeam([A45]);
  var lockBefore = KBOLegend.potStageOvrOk(1);
  KBOLegend.save().roster[0].pot = [24,24,24,24,24];
  out.ovrBoost = KBOLegend.potTeamOvr(); out.lockBefore = lockBefore; out.okBoost = KBOLegend.potStageOvrOk(1);
  b = __renderDungeon(idx); out.stBoost = __stages(b);
  // 최고 OVR 카드 9장 → 99.0
  __setTeam([MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD]);
  out.ovrMax = KBOLegend.potTeamOvr();
  out.okMax = []; for (var q = 1; q <= 12; q++) out.okMax.push(KBOLegend.potStageOvrOk(q));
  b = __renderDungeon(idx); out.stMax = __stages(b);
  return out;
})()""")
check('경계값: 팀 OVR 45.0 === 1단계 OVR 45 → 잠김 (45.0 > 45 거짓) · 잠금 안내 "현재 45.0" · 두 버튼 disabled · 시작 차단',
      r['ovr45'] == 45 and r['ok45_1'] is False and r['open45_1'] is False
      and r['st45'][0]['locked'] and r['st45'][0]['ovrLock'] and r['st45'][0]['chalDisabled'] and r['st45'][0]['quickDisabled']
      and r['st45'][0]['lockText'] == '🔒 OVR 45 초과 필요 (현재 45.0)'
      and r['games45'] == 0 and '초과' in r['toast45'],
      (r['ovr45'], r['ok45_1'], r['st45'][0], r['games45'], r['toast45']))
check('45+45 평균 45.0 도 동일하게 잠김', r['ovr45x2'] == 45 and r['ok45x2'] is False, (r['ovr45x2'], r['ok45x2']))
check('경계 통과: 팀 OVR 45.5 > 45 → 1단계 해금 (흐림/안내 없음 · 버튼 활성) · 2단계(OVR 51)는 잠김',
      r['ovr455'] == 45.5 and r['ok455_1'] is True and r['ok455_2'] is False
      and (not r['st455'][0]['locked']) and (not r['st455'][0]['ovrLock']) and r['st455'][0]['lockText'] is None
      and (not r['st455'][0]['chalDisabled']) and (not r['st455'][0]['quickDisabled'])
      and r['st455'][1]['ovrLock'] and r['st455'][1]['lockText'] == '🔒 OVR 51 초과 필요 (현재 45.5)' and r['st455'][1]['chalDisabled'],
      (r['ovr455'], r['ok455_1'], r['ok455_2'], r['st455'][0], r['st455'][1]))
check('경계값: 팀 OVR 51.0 === 2단계 OVR 51 → 잠김 (1단계는 해금) · 잠금 안내 "현재 51.0" · 시작 차단',
      r['ovr51'] == 51 and r['ok51_1'] is True and r['ok51_2'] is False
      and (not r['st51'][0]['ovrLock']) and r['st51'][1]['locked'] and r['st51'][1]['ovrLock']
      and r['st51'][1]['lockText'] == '🔒 OVR 51 초과 필요 (현재 51.0)' and r['st51'][1]['chalDisabled'] and r['st51'][1]['quickDisabled']
      and r['games51'] == 0 and '초과' in r['toast51'],
      (r['ovr51'], r['ok51_2'], r['st51'][1], r['games51'], r['toast51']))
check('경계 통과: 팀 OVR 51.5 > 51 → 2단계 해금 · 3단계(OVR 58) 잠김',
      r['ovr515'] == 51.5 and r['ok515_1'] is True and r['ok515_2'] is True and r['ok515_3'] is False
      and (not r['st515'][1]['locked']) and r['st515'][1]['lockText'] is None and (not r['st515'][1]['chalDisabled'])
      and r['st515'][2]['ovrLock'],
      (r['ovr515'], r['ok515_2'], r['ok515_3'], r['st515'][1], r['st515'][2]))
check('실제 성장 반영: 45 카드에 잠재력 [24×5] → 팀 OVR 56 → 1단계 잠김→해금 전환',
      r['lockBefore'] is False and r['ovrBoost'] > 45 and r['okBoost'] is True
      and (not r['stBoost'][0]['locked']) and r['stBoost'][0]['lockText'] is None and (not r['stBoost'][0]['chalDisabled']),
      (r['lockBefore'], r['ovrBoost'], r['okBoost'], r['stBoost'][0]))
check('최고 OVR 카드 9장(팀 OVR 99.0): OVR 45~96 9단계 해금 · 102·109·115 3단계 잠김',
      r['ovrMax'] == 99 and r['okMax'] == [True] * 9 + [False] * 3
      and [x['no'] for x in r['stMax'] if not x['ovrLock']] == [1, 2, 3, 4, 5, 6, 7, 8, 9]
      and all(x['lockText'] == '🔒 OVR %d 초과 필요 (현재 99.0)' % x['ovr'] for x in r['stMax'][9:]),
      (r['ovrMax'], r['okMax'], [(x['no'], x['lockText']) for x in r['stMax']]))

# ---------- 6. 요일 오픈 조건은 그대로 (요일 잠김 AND OVR 초과) ----------
if not di['openAll']:
    closed = [i for i, o in enumerate(di['open']) if not o][0]
    r = j(ctx, """(function(){
      var out = {};
      var ci = """ + str(closed) + """;
      __setTeam([A45]);   // OVR 45.0 — OVR 조건도 미달
      var b1 = __renderDungeon(ci);
      out.st_ovrfail = __stages(b1);
      // OVR 충분(48.4 기본값)하게 되돌린다: 온보딩 때 팀을 다시 만들 수 없으니 99 카드 9장
      __setTeam([MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD, MAXCARD]);
      var b2 = __renderDungeon(ci);
      out.detailLocked = /class="panel pd-detail locked"/.test(b2);
      out.lockNotice = b2.indexOf('잠재력이 열리지 않습니다') >= 0;
      out.st = __stages(b2);
      out.openFlag = KBOLegend.potStageOpen(ci, 1);
      out.ovrFlag = KBOLegend.potStageOvrOk(1);
      out.dayFlag = KBOLegend.potDayOpen(ci);
      out.ovr = KBOLegend.potTeamOvr();
      var s = KBOLegend.save(); var g0 = s.stat.games || 0;
      __clearToasts();
      KBOLegend.potStart(ci, 1, true);
      out.games = (s.stat.games || 0) - g0;
      out.toast = __lastToast();
      return out;
    })()""")
    check('요일 잠김: OVR 99여도 오늘 열리지 않은 잠재력은 잠김 — potDayOpen=false · potStageOpen=false · 12단계 두 버튼 모두 disabled · 시작 차단',
          r['dayFlag'] is False and r['ovrFlag'] is True and r['openFlag'] is False and r['detailLocked'] and r['lockNotice']
          and all(x['locked'] and x['chalDisabled'] and x['quickDisabled'] for x in r['st'])
          and all(x['ovrLock'] == (not (r['ovr'] > x['ovr'])) for x in r['st'])
          and all((x['lockText'] is None) == (r['ovr'] > x['ovr']) for x in r['st'])
          and r['games'] == 0 and '열리지 않습니다' in r['toast'],
          (r['ovr'], r['dayFlag'], r['openFlag'], r['detailLocked'], r['games'], r['toast'], r['st'][0]))
    check('요일 잠김 + OVR 미달 동시: 두 조건 모두 표시 (요일 안내 + 단계별 OVR 잠금 안내/disabled)',
          all(x['ovrLock'] and x['lockText'] is not None and x['chalDisabled'] for x in r['st_ovrfail']),
          r['st_ovrfail'][:2])

# ---------- 7. 회귀: 탭 전환 · 관전 도전(스킵) · 배지 지급 ----------
ctx2 = fresh()
r = j(ctx2, """(function(){
  var out = {};
  var di = KBOLegend.potDayInfo();
  var idx = __openIdx();
  var b = __renderDungeon(idx);
  out.tabs = (b.match(/<button type="button" class="pot-tab /g) || []).length;
  out.stageCards = (b.match(/class="pd-stage g/g) || []).length;
  out.ovr = KBOLegend.potTeamOvr();
  // 다른 잠재력 탭 클릭 → type 변경
  var other = (idx + 1) % 5;
  __click('pot-tab', {'data-v': other});
  out.switched = KBOLegend.ui().potDungeon.type === other;
  __clearToasts();
  __click('pot-tab', {'data-v': idx});
  // 1단계 관전 도전 → matchLoading → Live → skip → 결과 모달
  var s = KBOLegend.save();
  out.badgesBefore = JSON.parse(JSON.stringify(s.res.potBadges));
  out.games0 = s.stat.games || 0;
  __click('pot-challenge', {'data-type': idx, 'data-stage': '1'});
  out.mlTitle = document.getElementById('mlTitle').textContent;
  out.mlMatch = document.getElementById('mlMatch').textContent;
  KBOLegend.live.skip();
  out.title = document.getElementById('modalTitle').innerHTML;
  out.body = document.getElementById('modalBody').innerHTML;
  out.games1 = s.stat.games || 0;
  return out;
})()""")
check('회귀: 던전 화면 잠재력 5종 탭 · 12단계 카드 그대로 렌더', r['tabs'] == 5 and r['stageCards'] == 12, (r['tabs'], r['stageCards']))
check('회귀: 잠재력 탭 전환 동작 (ui.potDungeon.type 변경)', r['switched'] is True, r['switched'])
won = '승리' in r['title']
badge_ok = True
if won:
    info = j(ctx2, "KBOLegend.potStageInfo(1)")
    key = j(ctx2, "KBOLegend.potDefs()[%d].key" % j(ctx2, "__openIdx()"))
    badges = j(ctx2, "KBOLegend.save().res.potBadges")
    badge_ok = badges[key][info['grade']] == info['drop']
check('회귀: 해금된 1단계 관전 도전 → matchLoading → Live 관전 → 스킵 시 결과 모달 · 경기 수 +1 · 승리 시 배지 지급',
      r['games1'] == r['games0'] + 1 and '잠재력 배지 던전' in r['title'] and '1단계' in r['title']
      and '잠재력 배지 던전' in r['mlTitle'] and '1단계' in r['mlTitle'] and badge_ok,
      (r['games1'], r['games0'], r['title'], r['mlTitle'], badge_ok))

# ---------- 8. 저장 재로드 호환 (v1.4.0 저장 → v1.4.1) ----------
ctx3 = fresh()
raw = ctx3.eval("localStorage.getItem('kbo_legend_save_v1')")
old_ovr = j(ctx3, 'KBOLegend.potTeamOvr()')
old = json.loads(raw)
old['version'] = 'v1.4.0'
ctx4 = boot({'kbo_legend_save_v1': json.dumps(old, ensure_ascii=False)})
ctx4.eval(CLICK)
r = j(ctx4, """(function(){
  var out = {};
  var s = KBOLegend.save();
  out.version = s.version;
  out.ovr = KBOLegend.potTeamOvr();
  out.rosterLen = s.roster.length;
  out.games = s.stat.games;
  out.potBadgesKeys = Object.keys(s.res.potBadges);
  return out;
})()""")
check('v1.4.0 저장 호환: 로드 후 version v1.4.1 · 잠재력/배지/선수단 그대로 · 내 팀 OVR 동일',
      r['version'] == 'v1.4.1' and r['rosterLen'] == len(old['roster']) and r['potBadgesKeys'] == ['A', 'B', 'C', 'D', 'E']
      and r['games'] == old['stat'].get('games', 0) and r['ovr'] == old_ovr,
      (r, old_ovr))

# ---------- 결과 ----------
passed = sum(1 for _, ok in results if ok)
total = len(results)
print(f'\n== v1.4.1 검증: {passed}/{total} 통과 ==')
sys.exit(0 if passed == total else 1)
