#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.1.0 UI/스카우트/도감/마이그레이션 quickjs 검증."""
import json, re, sys, quickjs

ROOT = 'kbo-legend-game'
teams = open(f'{ROOT}/data/teams.json', encoding='utf-8').read()
players = open(f'{ROOT}/data/players.json', encoding='utf-8').read()
app = open(f'{ROOT}/app.js', encoding='utf-8').read()
old_players = json.loads(__import__('subprocess').check_output(['git', '-C', ROOT, 'show', 'HEAD:data/players.json']).decode())

STUB = r'''
var window = globalThis;
var __ls = (typeof __PRELOAD !== 'undefined') ? __PRELOAD : {};
var localStorage = {
  getItem: function(k){ return Object.prototype.hasOwnProperty.call(__ls,k) ? __ls[k] : null; },
  setItem: function(k,v){ __ls[k] = String(v); },
  removeItem: function(k){ delete __ls[k]; }
};
function mkEl(id){
  var el = { id: id || '', innerHTML: '', textContent: '', hidden: false, value: '',
    style: { setProperty: function(){}, background:'', display:'' },
    classList: { _s:{}, add:function(c){this._s[c]=1;}, remove:function(c){delete this._s[c];}, toggle:function(c,v){ if(v)this._s[c]=1; else delete this._s[c]; }, contains:function(c){return !!this._s[c];} },
    children: [], firstChild: null, scrollTop: 0,
    appendChild: function(c){ this.children.push(c); c.parentNode = this; return c; },
    removeChild: function(c){ this.children = this.children.filter(function(x){return x!==c;}); },
    querySelectorAll: function(){ return []; },
    setAttribute: function(){}, getAttribute: function(){ return ''; },
    addEventListener: function(){}, closest: function(){ return null; }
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
    for _ in range(500):
        if not ctx.execute_pending_job():
            break
    return ctx

def j(ctx, expr):
    return json.loads(ctx.eval('JSON.stringify(' + expr + ')'))

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:300]) if detail != '' else ''))

# ---------- A. 신규(저장 없음) 온보딩 ----------
ctx = boot()
r = j(ctx, '''({ver: KBOLegend.version, view: document.getElementById('view').innerHTML})''')
check('버전 v1.1.0', r['ver'] == 'v1.1.0', r['ver'])
check('온보딩 렌더', '감독 이름' in r['view'] and 'ob-start' in r['view'])
check('온보딩 안내 — 2026 라이브 ★1 선수단', '2026 라이브 ★1 선수단' in r['view'])

# ---------- B. 저장 상태 부트 + 스카우트/도감/선수단 ----------
save0 = {
    'v': 1, 'version': 'v1.0.0', 'manager': '테스터', 'teamId': 'kt', 'createdAt': 1,
    'res': {'pt': 100000000, 'cash': 1000000000, 'tc': 100, 'hc': 100, 'lb': 10, 'tk': 5},
    'roster': [], 'nextUid': 1,
    'lineup': {'batters': [None]*9, 'sp': [None]*5, 'rp': [None]*2},
    'dex': {}, 'league': None, 'attend': {'last': '', 'streak': 0, 'day': 0},
    'missions': {'claimed': {}}, 'stat': {'games': 0, 'wins': 0, 'losses': 0, 'draws': 0, 'trains': 0, 'enhances': 0, 'autoLineup': 0, 'scouts': 0, 'national': 0, 'champs': 0}, 'seasonNo': 1
}
pre = {'kbo_legend_save_v1': json.dumps(save0, ensure_ascii=False)}
ctx = boot(pre)
r = j(ctx, '''(function(){
  var D = KBOLegend.data(), s = KBOLegend.save();
  var out = { version: s.version, home: document.getElementById('view').innerHTML.length };
  // 스카우트 테스트
  var live = KBOLegend.scout('live', 10, false);
  var imp = KBOLegend.scout('impact', 1, false);
  var season = KBOLegend.scout('season', 1, false);
  out.liveOk = live.ok; out.liveN = live.results ? live.results.length : 0;
  out.liveStars = live.results ? live.results.map(function(x){return x.star;}) : [];
  out.liveTypes = live.results ? live.results.map(function(x){return x.src.cardType;}) : [];
  out.impOk = imp.ok; out.impType = imp.ok ? imp.results[0].src.cardType : ''; out.impStar = imp.ok ? imp.results[0].star : 0;
  out.impDesc = imp.ok ? imp.results[0].src.desc : '';
  out.seasonOk = season.ok; out.seasonYear = season.ok ? season.results[0].src.year : 0;
  out.seasonStar = season.ok ? season.results[0].star : 0;
  out.rosterN = s.roster.length;
  out.dexN = Object.keys(s.dex).length;
  // 임팩트 vs 라이브 ★4 OVR 비교
  if (imp.ok) {
    var impRes = imp.results[0];
    var liveSame = D.byType.live.filter(function(c){ return c.year===impRes.src.year && c.name===impRes.src.name; })[0];
    var calcL = KBOLegend.calc({uid:'_',card:liveSame.uid,star:4,lv:0,exp:0,enh:0,enhAlloc:[],trainAlloc:[],limitLv:0});
    out.impOvr = impRes.ovr; out.live4Ovr = calcL.ovr;
  }
  return out;
})()''')
check('구버전 저장 로드 및 version 갱신', r['version'] == 'v1.1.0', r['version'])
check('라이브 스카우트 10회 — 전부 live', r['liveOk'] and r['liveN'] == 10 and set(r['liveTypes']) == {'live'}, r['liveTypes'])
check('라이브 스카우트 ★1~5 범위', all(1 <= x <= 5 for x in r['liveStars']), r['liveStars'])
check('임팩트 스카우트 — impact ★4 확정', r['impOk'] and r['impType'] == 'impact' and r['impStar'] == 4, (r['impType'], r['impStar'], r['impDesc']))
check('임팩트 OVR ≥ 라이브 ★4 OVR (×1.04)', r['impOvr'] >= r['live4Ovr'], (r['impOvr'], r['live4Ovr']))
check('시즌 무작위 — 2026 제외 live, ★1~5', r['seasonOk'] and r['seasonYear'] != 2026 and 1 <= r['seasonStar'] <= 5, (r['seasonYear'], r['seasonStar']))
check('선수단 12장 / 도감 수집', r['rosterN'] == 12 and 1 <= r['dexN'] <= 12, (r['rosterN'], r['dexN']))

# 스카우트 화면
r = j(ctx, '''(function(){ KBOLegend.setTab('scout'); return {html: document.getElementById('view').innerHTML}; })()''')
sc = r['html']
check('스카우트 화면 — 임팩트 스카우트 카드', '임팩트 스카우트' in sc and '임팩트 ★4' in sc)
check('스카우트 풀 카운트 — 라이브 798 / 시즌 607 / 임팩트 798', '풀 798종' in sc and '풀 607종' in sc, re.findall(r'풀 (\d+)종', sc))

# 도감 화면
r = j(ctx, '''(function(){
  KBOLegend.setTab('dex');
  var u = KBOLegend.ui(); u.dex.type = 'all'; u.dex.team = 'all'; u.dex.year = 'all'; u.dex.limit = 120;
  KBOLegend.render();
  var h = document.getElementById('view').innerHTML;
  var n120 = (h.match(/data-act="dexcard"/g) || []).length;
  var more = h.indexOf('data-act="dex-more"') >= 0;
  var chips = {};
  ['live','impact','signature','gg','allstar','national'].forEach(function(t){
    var m = h.match(new RegExp('data-act="dex-type" data-v="' + t + '"[^>]*>([^<]+)<'));
    chips[t] = m ? m[1].trim() : null;
  });
  u.dex.limit = 240; KBOLegend.render();
  var n240 = (document.getElementById('view').innerHTML.match(/data-act="dexcard"/g) || []).length;
  u.dex.type = 'impact'; u.dex.limit = 120; KBOLegend.render();
  var hi = document.getElementById('view').innerHTML;
  var nImp = (hi.match(/data-act="dexcard"/g) || []).length;
  u.dex.type = 'all'; u.dex.year = '1989'; u.dex.limit = 120; KBOLegend.render();
  var hy = document.getElementById('view').innerHTML;
  var nYear = (hy.match(/data-act="dexcard"/g) || []).length;
  var meta = (hy.match(/class="list-meta"><span>([^<]+)</) || [])[1] || '';
  return {n120:n120, more:more, chips:chips, n240:n240, nImp:nImp, nYear:nYear, meta:meta, total: KBOLegend.data().cards.length};
})()''')
check('도감 120종 페이징 렌더 + 더 보기 버튼', r['n120'] == 120 and r['more'], (r['n120'], r['more']))
check('도감 더 보기 → 240종', r['n240'] == 240, r['n240'])
check('도감 종류별 칩 카운트 정확', r['chips']['live'].endswith('/798') and r['chips']['impact'].endswith('/798') and r['chips']['signature'].endswith('/106') and r['chips']['gg'].endswith('/353') and r['chips']['allstar'].endswith('/20') and r['chips']['national'].endswith('/77'), r['chips'])
check('도감 impact 필터 120종 표시', r['nImp'] == 120, r['nImp'])
check('도감 연도 필터(1989) 렌더', r['nYear'] > 0 and r['nYear'] <= 120, (r['nYear'], r['meta']))
check('도감 전체 2152종', r['total'] == 2152, r['total'])

# 선수단 화면
r = j(ctx, '''(function(){
  var u = KBOLegend.ui(); u.roster.role='all'; u.roster.type='all'; u.roster.team='all';
  KBOLegend.setTab('roster');
  var h = document.getElementById('view').innerHTML;
  var chips = {};
  ['live','impact','signature','gg','allstar','national'].forEach(function(t){
    var m = h.match(new RegExp('data-act="roster-type" data-v="' + t + '"[^>]*>([^<]+)<'));
    chips[t] = m ? m[1].trim() : null;
  });
  return {chips:chips, sub: document.getElementById('hdVer') ? '' : '', htmlHead: h.slice(0, 120)};
})()''')
check('선수단 종류 칩 보유 수 표시', r['chips']['live'] == '라이브 11' and r['chips']['impact'] == '임팩트 1', r['chips'])

# ---------- C. v1.0.0 저장 마이그레이션 (기존 카드 UID 그대로) ----------
old_uids = [c['uid'] for c in old_players['cards']]
old_live = next(c for c in old_players['cards'] if c['cardType']=='live' and c['year']==2026 and c['teamId']=='kt')
old_impact = next(c for c in old_players['cards'] if c['cardType']=='impact')
old_gg_H = next(c for c in old_players['cards'] if c['cardType']=='gg' and c['role']=='H' and c['year']==2026 and c['teamId']=='kt')
old_sig = next(c for c in old_players['cards'] if c['cardType']=='signature')
roster = []
for i, u in enumerate([old_live['uid'], old_impact['uid'], old_gg_H['uid'], old_sig['uid']]):
    roster.append({'uid': 'c' + str(i+1), 'card': u, 'star': 1, 'lv':0,'exp':0,'enh':0,'enhAlloc':[],'trainAlloc':[],'limitLv':0,'failStreak':0})
save_mig = dict(save0); save_mig = json.loads(json.dumps(save0))
save_mig['roster'] = roster; save_mig['nextUid'] = 5; save_mig['dex'] = {x['card']: True for x in roster}
ctx2 = boot({'kbo_legend_save_v1': json.dumps(save_mig, ensure_ascii=False)})
r = j(ctx2, '''(function(){
  var s = KBOLegend.save(), D = KBOLegend.data();
  var roles = s.roster.map(function(c){ return D.cardByUid[c.card].role; });
  KBOLegend.autoLineup();
  var filled = s.lineup.batters.filter(Boolean).length + s.lineup.sp.filter(Boolean).length + s.lineup.rp.filter(Boolean).length;
  KBOLegend.setTab('roster');
  var h = document.getElementById('view').innerHTML;
  return {n:s.roster.length, roles:roles, filled:filled, hasCards: (h.match(/data-act="card"/g)||[]).length};
})()''')
check('v1.0.0 저장 — 기존 카드 4장 그대로 유지', r['n'] == 4, r['n'])
check('구형 골든글러브(H) → 타자(B) 정규화', set(r['roles']) <= {'B','P'} and 'B' in r['roles'], r['roles'])
check('마이그레이션 후 자동 라인업/선수단 렌더', r['filled'] > 0 and r['hasCards'] >= 4, (r['filled'], r['hasCards']))

print('--- UI checks done ---')
sys.exit(0 if all(x[1] for x in results) else 1)
