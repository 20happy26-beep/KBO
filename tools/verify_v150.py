#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.5.0 검증 — 전체 플레이어 랭킹 (팀 OVR · 통산 승률 · 1~3위 일일 보너스 · Supabase REST).

- 정적: 버전/배지/캐시버스터 · supabase-config.js 격리 설정(공개 키만) · schema.sql · CSS · 홈 🏆 랭킹 버튼 · 패치노트
- 로직(quickjs + fetch 목):
  · 익명 player_id(UUID v4) 생성/유지 · rankRecord 계산(팀 OVR · 승률 · 경기 수)
  · 테이블 미생성(PGRST205/404) 시 안내 문구 + 내 기록 카드 정상 표시
  · 팀 OVR / 통산 승률 탭 정렬 쿼리(order, limit 50, games>=10) · 탭 전환
  · 1~3위 일일 보너스: 서버 재확인 후 지급 · 종목별 1일 1회 · 보상 정확 · 4위 이하 차단 · 10경기 미만 안내
  · 리그 경기 후 자동 동기화(15초 스로틀) · 수동 갱신 · 네트워크 오류 처리
  · v1.4.2 저장 호환 · 설정 없음 처리
"""
import json, re, sys, esprima, quickjs

ROOT = 'kbo-legend-game'
teams = open(f'{ROOT}/data/teams.json', encoding='utf-8').read()
players = open(f'{ROOT}/data/players.json', encoding='utf-8').read()
app = open(f'{ROOT}/app.js', encoding='utf-8').read()
index_html = open(f'{ROOT}/index.html', encoding='utf-8').read()
styles = open(f'{ROOT}/styles.css', encoding='utf-8').read()
readme = open(f'{ROOT}/README.md', encoding='utf-8').read()
sup_cfg = open(f'{ROOT}/supabase-config.js', encoding='utf-8').read()
schema = open('kbo-legend-notes/schema.sql', encoding='utf-8').read()

SUPA_URL = 'https://frhsukyolibmrhpwfqph.supabase.co'
SUPA_KEY = 'sb_publishable_RWc22i3RWykSUfsuPa8dqw_KYEoA6m8'

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:600]) if detail != '' else ''))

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
var __NET = [];
var __NET_Q = [];
function fetch(url, opts){
  if (String(url).indexOf('/rest/v1/') >= 0) {
    __NET.push({ url: String(url), method: (opts && opts.method) || 'GET', headers: (opts && opts.headers) || {}, body: (opts && opts.body != null) ? String(opts.body) : null });
    var q = __NET_Q.shift() || { status: 200, body: '' };
    if (q.netError) return Promise.reject(new Error('network down'));
    return Promise.resolve({ ok: q.status >= 200 && q.status < 300, status: q.status, text: function(){ return Promise.resolve(q.body || ''); } });
  }
  var data = url.indexOf('teams.json') >= 0 ? __TEAMS : __PLAYERS;
  return Promise.resolve({ ok: true, status: 200, json: function(){ return Promise.resolve(data); } });
}
'''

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
'''

def boot(preload=None, with_cfg=True):
    ctx = quickjs.Context()
    ctx.eval(f'var __TEAMS_JSON = {json.dumps(teams)}; var __PLAYERS_JSON = {json.dumps(players)};')
    if preload is not None:
        ctx.eval('var __PRELOAD = ' + json.dumps(preload) + ';')
    ctx.eval(STUB)
    ctx.eval(sup_cfg)
    if not with_cfg:
        ctx.eval('window.KBO_SUPABASE_CONFIG = null;')
        ctx.eval('window.KBO_SUPABASE_CONFIG = undefined;')
    ctx.eval(app)
    flush(ctx)
    return ctx

def flush(ctx):
    for _ in range(500):
        if not ctx.execute_pending_job():
            break

def j(ctx, expr):
    return json.loads(ctx.eval('JSON.stringify(' + expr + ')'))

def net_push(ctx, items):
    ctx.eval('__NET_Q = __NET_Q.concat(' + json.dumps(items) + ');')

def net_reset(ctx):
    ctx.eval('__NET = []; __NET_Q = [];')

def net_log(ctx):
    return j(ctx, '__NET')

def call_async(ctx, expr):
    ctx.eval('var __RES = null;')
    ctx.eval('(function(){ var p = ' + expr + '; if (p && p.then) { p.then(function(r){ __RES = r; }); } else { __RES = p; } })()')
    flush(ctx)
    return j(ctx, '__RES')

def fresh():
    ctx = boot()
    ctx.eval(CLICK)
    ctx.eval('__onboard();')
    flush(ctx)
    net_reset(ctx)
    return ctx

PGRST205 = {'status': 404, 'body': json.dumps({'code': 'PGRST205', 'message': "Could not find the table 'public.kbo_rankings' in the schema cache"})}
OK_POST = {'status': 201, 'body': ''}

def my_id(ctx):
    return ctx.eval('KBOLegend.rankPlayerId()')

def rows_payload(me_id, cat='ovr', me_rank=2, n=4):
    names = ['KT 위즈', 'LG 트윈스', '두산 베어스', '삼성 라이온즈', '한화 이글스', 'KIA 타이거즈']
    out = []
    for i in range(n):
        rk = i + 1
        if rk == me_rank:
            pid = me_id
        else:
            pid = f'00000000-0000-4000-8000-0000000000{rk:02d}'
        if cat == 'ovr':
            out.append({'player_id': pid, 'team_name': names[i % len(names)], 'club_code': 'x',
                        'team_ovr': round(90.0 - rk * 3.5, 1), 'wins': rk * 3, 'losses': rk * 2, 'draws': 0,
                        'games': rk * 5, 'win_rate': round((rk * 3) / (rk * 5), 4), 'updated_at': '2026-12-31T00:00:00Z'})
        else:
            out.append({'player_id': pid, 'team_name': names[i % len(names)], 'club_code': 'x',
                        'team_ovr': 70.0, 'wins': 30 - rk * 3, 'losses': 10 + rk, 'draws': 1,
                        'games': 41, 'win_rate': round((30 - rk * 3) / (41 - 1), 4), 'updated_at': '2026-12-31T00:00:00Z'})
    return json.dumps(out)

print('=' * 70)
print('0. 정적 검사')
print('=' * 70)

try:
    esprima.parseScript(app)
    check('app.js esprima 문법 검사 통과', True)
except Exception as e:
    check('app.js esprima 문법 검사 통과', False, e)
try:
    esprima.parseScript(sup_cfg)
    check('supabase-config.js esprima 문법 검사 통과', True)
except Exception as e:
    check('supabase-config.js esprima 문법 검사 통과', False, e)

check("VERSION = 'v1.5.0'", "var VERSION = 'v1.5.0';" in app)
check('app.js 헤더 주석 v1.5.0', 'KBO경영 - 더 레전드 — v1.5.0' in app[:260])
check('index.html v1.5.0 배지 · 캐시버스터 150 · supabase-config.js 로드',
      'verTag">v1.5.0<' in index_html and 'styles.css?v=150' in index_html and 'app.js?v=150' in index_html
      and '<script src="supabase-config.js?v=150"></script>' in index_html
      and index_html.find('supabase-config.js') < index_html.find('app.js?v=150'),
      re.search(r'verTag">[^<]*<', index_html).group(0))
check('하단 탭 5개 그대로 (선수관리 · 라인업 · 홈 · 상점 · 관리)',
      all(x in index_html for x in ['data-tab="roster"', 'data-tab="lineup"', 'data-tab="home"', 'data-tab="shop"', 'data-tab="mgmt"'])
      and index_html.count('data-act="tab"') == 5)
check('PATCH_NOTES 최상단 v1.5.0 → v1.4.2', 0 <= app.find("version: 'v1.5.0'") < app.find("version: 'v1.4.2'"))
check('PATCH_NOTES v1.5.0 항목에 랭킹 · 1~3위 보너스 · schema.sql 안내 포함',
      all(x in app for x in ['전체 플레이어 랭킹 — 팀 OVR · 통산 승률 · 1~3위 일일 보너스', 'P 3,000 + ₩300만 + 스카우트권 1 + 강화카드 2',
                             'P 2,000 + ₩200만 + 훈련카드 2 + 강화카드 1', 'P 1,000 + ₩100만 + 훈련카드 1 + 강화카드 1',
                             'kbo-legend-notes/schema.sql', '랭킹 서버 테이블 적용 대기 중']))

# 설정 격리 — supabase-config.js 에만 주소/키가 있어야 함
check('supabase-config.js 에 Supabase URL · publishable 키 저장',
      SUPA_URL in sup_cfg and SUPA_KEY in sup_cfg and 'window.KBO_SUPABASE_CONFIG' in sup_cfg)
check('app.js 안에 서버 주소/키 하드코딩 없음 (supabase-config.js 한 곳에서만 읽음)',
      SUPA_URL not in app and SUPA_KEY not in app and 'window.KBO_SUPABASE_CONFIG' in app)
check('secret / service_role 키 없음', 'service_role' not in sup_cfg.replace('service_role 키는 절대', '') and 'sb_secret' not in sup_cfg and 'service_role' not in app)

# schema.sql
schema_ok = all(x in schema for x in [
    'create table if not exists public.kbo_rankings',
    'player_id   text          primary key',
    'team_name   text          not null',
    'club_code   text          not null    default',
    'team_ovr    numeric(5,1)  not null    default 0',
    'wins        integer       not null    default 0',
    'losses      integer       not null    default 0',
    'draws       integer       not null    default 0',
    'games       integer       not null    default 0',
    'win_rate    numeric(6,4)  not null    default 0',
    'updated_at  timestamptz   not null    default now()',
    'on public.kbo_rankings (team_ovr desc, updated_at asc)',
    'on public.kbo_rankings (win_rate desc, games desc, updated_at asc)',
    'alter table public.kbo_rankings enable row level security',
    'for select', 'for insert', 'for update',
    'char_length(player_id) between 8 and 64', 'char_length(team_name) between 1 and 24',
    'team_ovr >= 0 and team_ovr <= 300', 'win_rate >= 0 and win_rate <= 1',
    'grant usage on schema public to anon, authenticated',
    'grant select, insert, update on public.kbo_rankings to anon, authenticated',
    "notify pgrst, 'reload schema'",
])
check('kbo-legend-notes/schema.sql: 테이블·컬럼·인덱스 2종·RLS 3정책·범위 검사·GRANT·캐시 리로드', schema_ok)

# CSS
css_need = ['.h2-rankbtn', '.rank-modal', '.rank-bonus', '.rank-bonus-row', '.rank-bonus-medal', '.rank-claim-row',
            '.rank-claim-btn[disabled]', '.rank-notice', '.rank-my', '.rank-my-grid', '.rank-min-bar', '.rank-list',
            '.rank-row.top1', '.rank-row.top2', '.rank-row.top3', '.rank-row.me', '.rank-no', '.rank-team', '.rank-val',
            '.rank-empty', '.rank-foot-note', '.rank-tabs']
missing_css = [c for c in css_need if c not in styles]
check('styles.css v1.5.0 랭킹 스타일 규칙', len(missing_css) == 0, missing_css)
check('홈 랭킹 버튼 CSS (h2-rankbtn)', '.h2-rankbtn {' in styles and '.h2-rankbtn:active' in styles)

check('README v1.5.0 반영', '# ⚾ KBO경영 - 더 레전드 — v1.5.0' in readme and '전체 플레이어 랭킹 (v1.5.0' in readme and 'verify_v150.py' in readme and 'supabase-config.js' in readme)

print('=' * 70)
print('1. 홈 화면 · 랭킹 모달 진입')
print('=' * 70)

ctx = fresh()
home = ctx.eval('KBOLegend.viewHome()')
check('홈 btm-row 에 스카우트 · 🏆 랭킹 · 🎟 쿠폰 버튼 순서', home.find('open-scout') < home.find('open-ranking') < home.find('open-coupon'))
check('홈에 🏆 랭킹 버튼 (h2-rankbtn, data-act="open-ranking", aria-label)',
      'class="h2-rankbtn" data-act="open-ranking" aria-label="전체 플레이어 랭킹"' in home and '🏆</span><span>랭킹</span>' in home)
check('viewHome 에서 open-ranking 클릭 → openRankingModal 호출 경로 존재', "if (act === 'open-ranking') { openRankingModal(); return; }" in app)
check('rank-tab / rank-sync / rank-claim 위임 존재',
      all(x in app for x in ["if (act === 'rank-tab') { setRankTab(t.getAttribute('data-v')); return; }",
                             "if (act === 'rank-sync') { manualRankSync(); return; }",
                             "if (act === 'rank-claim') { claimRankBonus(); return; }"]))

print('=' * 70)
print('2. 익명 player_id · rankRecord')
print('=' * 70)

pid = my_id(ctx)
check('player_id UUID v4 형식', bool(re.match(r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$', pid)), pid)
check('player_id 가 localStorage kbo_legend_player_id 에 저장', ctx.eval("localStorage.getItem('kbo_legend_player_id')") == pid)
check('다시 불러도 같은 player_id', my_id(ctx) == pid)
ctx2 = boot(preload={'kbo_legend_player_id': 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee'})
check('기존 저장된 player_id 유지', j(ctx2, 'KBOLegend.rankPlayerId()') == 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee')

rec0 = j(ctx, 'KBOLegend.rankRecord()')
check('rankRecord 기본(0경기): win_rate 0 · games 0 · team_name "KT 위즈" · club_code "kt"',
      rec0['win_rate'] == 0 and rec0['games'] == 0 and rec0['team_name'] == 'KT 위즈' and rec0['club_code'] == 'kt' and rec0['player_id'] == pid, rec0)
tp_avg = j(ctx, 'KBOLegend.teamPower().avg')
check('team_ovr = 홈 평균 OVR 반올림(소수 1자리)', abs(rec0['team_ovr'] - round(tp_avg, 1)) < 0.051, (rec0['team_ovr'], tp_avg))
ctx.eval('(function(){ var s = KBOLegend.save(); s.stat.wins = 25; s.stat.losses = 13; s.stat.draws = 2; })()')
rec1 = j(ctx, 'KBOLegend.rankRecord()')
check('rankRecord 25승 13패 2무 → games 40 · win_rate 25/38 = 0.6579', rec1['games'] == 40 and rec1['wins'] == 25 and rec1['losses'] == 13 and rec1['draws'] == 2 and rec1['win_rate'] == 0.6579, rec1)
check('rankRecord 에 감독 이름 등 개인정보 없음 ("테스터" 미포함)', '테스터' not in json.dumps(rec1, ensure_ascii=False))
check('rankWinRateText: 0.6579 → .658 · 1 → 1.000 · 0 → .000',
      j(ctx, '[KBOLegend.rankWinRateText(0.6579), KBOLegend.rankWinRateText(1), KBOLegend.rankWinRateText(0)]') == ['.658', '1.000', '.000'])
check('seoulDateStr: 2026-12-31T14:59Z → 2026-12-31 · 15:00Z → 2027-01-01',
      j(ctx, "[KBOLegend.seoulDateStr(Date.UTC(2026,11,31,14,59,0)), KBOLegend.seoulDateStr(Date.UTC(2026,11,31,15,0,0))]") == ['2026-12-31', '2027-01-01'])

print('=' * 70)
print('3. 테이블 미생성(PGRST205) — 안내 문구 + 내 기록 카드 정상')
print('=' * 70)

net_reset(ctx)
net_push(ctx, [PGRST205])
ctx.eval('KBOLegend.openRankingModal();')
flush(ctx)
st = j(ctx, 'KBOLegend.rankState()')
body = ctx.eval("document.getElementById('modalBody').innerHTML")
check('missing=true · 요청 1회(POST upsert)', st['missing'] is True and len(net_log(ctx)) == 1 and net_log(ctx)[0]['method'] == 'POST', net_log(ctx))
check('안내 문구 "랭킹 서버 테이블 적용 대기 중 — schema.sql 실행 후 바로 연동돼요"', '랭킹 서버 테이블 적용 대기 중' in body and 'schema.sql' in body and '실행 후 바로 연동돼요' in body)
check('안내 문구와 함께 내 기록 카드(.rank-my) 정상 렌더', 'rank-my' in body and '익명 #' in body and 'KT' in body)
check('테이블 미생성 시 보너스 받기 버튼 disabled', 'data-act="rank-claim" disabled' in body and '보너스 받기' in body)
check('상단 랭킹 모달 제목', ctx.eval("document.getElementById('modalTitle').innerHTML") == '🏆 전체 플레이어 랭킹')
_p0 = ctx.eval('KBOLegend.save().res.pt')
_r0 = call_async(ctx, 'KBOLegend.claimRankBonus()')
check('missing 상태에서 claim 시도 → 지급 없음 · reason=missing', _r0.get('reason') == 'missing' and ctx.eval('KBOLegend.save().res.pt') == _p0 and j(ctx, 'KBOLegend.rankState().missing') is True, _r0)

print('=' * 70)
print('4. Supabase REST 성공 — 팀 OVR 탭 · 요청 형식 · 순위표')
print('=' * 70)

ctx = fresh()
pid = my_id(ctx)
ctx.eval('(function(){ var s = KBOLegend.save(); s.stat.wins = 25; s.stat.losses = 13; s.stat.draws = 2; })()')
net_reset(ctx)
net_push(ctx, [OK_POST, {'status': 200, 'body': rows_payload(pid, 'ovr', me_rank=2, n=4)}])
ctx.eval('KBOLegend.openRankingModal();')
flush(ctx)
log = net_log(ctx)
st = j(ctx, 'KBOLegend.rankState()')
body = ctx.eval("document.getElementById('modalBody').innerHTML")
post = log[0]; get = log[1]
check('모달 열면 자동 upsert(POST) → 상위 50 조회(GET) 2회 요청', len(log) == 2 and post['method'] == 'POST' and get['method'] == 'GET')
check('POST URL: /rest/v1/kbo_rankings?on_conflict=player_id', post['url'] == SUPA_URL + '/rest/v1/kbo_rankings?on_conflict=player_id', post['url'])
check('POST 헤더: apikey=publishable · Authorization Bearer · Prefer resolution=merge-duplicates',
      post['headers'].get('apikey') == SUPA_KEY and post['headers'].get('Authorization') == 'Bearer ' + SUPA_KEY
      and 'resolution=merge-duplicates' in post['headers'].get('Prefer', ''), post['headers'])
pbody = json.loads(post['body'])
check('POST 본문: player_id · team_name · team_ovr · wins/losses/draws/games · win_rate · updated_at',
      pbody['player_id'] == pid and pbody['team_name'] == 'KT 위즈' and pbody['games'] == 40 and pbody['win_rate'] == 0.6579
      and set(pbody.keys()) == {'player_id', 'team_name', 'club_code', 'team_ovr', 'wins', 'losses', 'draws', 'games', 'win_rate', 'updated_at'}, pbody)
check('GET 팀 OVR 정렬: order=team_ovr.desc,updated_at.asc · limit=50 · select 컬럼',
      'order=team_ovr.desc,updated_at.asc' in get['url'] and 'limit=50' in get['url']
      and 'select=player_id,team_name,club_code,team_ovr,wins,losses,draws,games,win_rate,updated_at' in get['url']
      and 'games=gte' not in get['url'], get['url'])
check('rows.ovr 4행 · missing=false · loading 해제', len(st['rows']['ovr']) == 4 and st['missing'] is False and st['loading']['ovr'] is False)
check('내 순위 2위 (rankMyRank)', j(ctx, "KBOLegend.rankMyRank('ovr')") == 2)
check('순위표: 🥇·🥈·🥉 메달 + 1~3위 행 클래스 top1/top2/top3', all(x in body for x in ['🥇', '🥈', '🥉', 'rank-row me top top2']) and 'rank-row top top1' in body and 'rank-row top top3' in body)
check('내 행 강조(.me) + 익명 # + "나" 표시', '· 나' in body and ('익명 #' + pid.replace('-', '')[-4:]) in body)
check('팀 OVR 값 소수 1자리 표시 (86.5 · 83.0 등)', '86.5' in body and '83.0' in body and '<small>팀 OVR</small>' in body)
check('보너스 배너: 1~3위 보상 문구 3줄 + 보너스 받기 버튼 활성화',
      'P 3,000 · ₩300만 · 스카우트권 1 · 강화카드 2' in body and 'P 2,000 · ₩200만 · 훈련카드 2 · 강화카드 1' in body
      and 'P 1,000 · ₩100만 · 훈련카드 1 · 강화카드 1' in body and 'data-act="rank-claim">보너스 받기' in body
      and 'data-act="rank-claim" disabled' not in body)
check('현재 2위 안내 문구', '현재 2위 — 오늘 보너스를 받을 수 있어요!' in body)

print('=' * 70)
print('5. 1~3위 일일 보너스 — 서버 재확인 후 지급 · 종목별 1일 1회')
print('=' * 70)

before = j(ctx, '({pt: KBOLegend.save().res.pt, cash: KBOLegend.save().res.cash, tc: KBOLegend.save().res.tc, hc: KBOLegend.save().res.hc, tk: KBOLegend.save().res.tk})')
net_reset(ctx)
net_push(ctx, [{'status': 200, 'body': rows_payload(pid, 'ovr', me_rank=2, n=4)}])
r = call_async(ctx, 'KBOLegend.claimRankBonus()')
after = j(ctx, '({pt: KBOLegend.save().res.pt, cash: KBOLegend.save().res.cash, tc: KBOLegend.save().res.tc, hc: KBOLegend.save().res.hc, tk: KBOLegend.save().res.tk})')
check('claim 시 서버에서 순위를 한 번 더 조회(GET 1회)', len(net_log(ctx)) == 1 and net_log(ctx)[0]['method'] == 'GET')
check('🥈 2위 보상 정확: P +2,000 · ₩ +200만 · 훈련카드 +2 · 강화카드 +1',
      r['ok'] is True and r['rank'] == 2 and after['pt'] - before['pt'] == 2000 and after['cash'] - before['cash'] == 2000000
      and after['tc'] - before['tc'] == 2 and after['hc'] - before['hc'] == 1 and after['tk'] == before['tk'], (r, before, after))
bonus_ls = json.loads(ctx.eval("localStorage.getItem('kbo_legend_rank_bonus_v1')"))
today = j(ctx, 'KBOLegend.seoulDateStr()')
check('보너스 수령 기록: kbo_legend_rank_bonus_v1 = {ovr: {date: 서울 오늘, rank: 2}}', bonus_ls['ovr']['date'] == today and bonus_ls['ovr']['rank'] == 2, bonus_ls)
check('모달이 수령 완료 상태로 갱신됨', '오늘 보너스를 이미 받았어요 ✓ (2위)' in ctx.eval("document.getElementById('modalBody').innerHTML") and 'data-act="rank-claim" disabled' in ctx.eval("document.getElementById('modalBody').innerHTML"))

net_reset(ctx)
before2 = ctx.eval('KBOLegend.save().res.pt')
r2 = call_async(ctx, 'KBOLegend.claimRankBonus()')
check('같은 날 같은 종목 재수령 차단 (요청 0 · 자원 변화 0)', r2['ok'] is False and r2['reason'] == 'claimed' and len(net_log(ctx)) == 0 and ctx.eval('KBOLegend.save().res.pt') == before2, r2)
check('어제 날짜로는 미수령 판정 (서울 날짜 기준 일일 초기화)', j(ctx, "KBOLegend.rankBonusClaimed('ovr', '2026-12-30')") is False and j(ctx, 'KBOLegend.rankBonusClaimed(\'ovr\')') is True)

print('=' * 70)
print('6. 통산 승률 탭 — games>=10 필터 · 정렬 · 10경기 미만 안내 · 별도 보너스')
print('=' * 70)

net_reset(ctx)
net_push(ctx, [{'status': 200, 'body': rows_payload(pid, 'win', me_rank=1, n=4)}])
ctx.eval("KBOLegend.setRankTab('win');")
flush(ctx)
log = net_log(ctx)
st = j(ctx, 'KBOLegend.rankState()')
body = ctx.eval("document.getElementById('modalBody').innerHTML")
get = log[0]
check('통산 승률 탭 전환 시 GET: order=win_rate.desc,games.desc,updated_at.asc · games=gte.10 · limit=50',
      get['method'] == 'GET' and 'order=win_rate.desc,games.desc,updated_at.asc' in get['url'] and 'games=gte.10' in get['url'] and 'limit=50' in get['url'], get['url'])
check('탭 활성 표시: 통산 승률 subtab on · 팀 OVR off', 'class="subtab on" data-act="rank-tab" data-v="win"' in body and 'class="subtab" data-act="rank-tab" data-v="ovr"' in body)
check('통산 승률 탭에 10경기 이상 안내 + 진행 막대 표시', '통산 10경기 이상' in body and 'rank-min-bar' in body and '✅' in body)
check('통산 승률 값 .형식 + 전적 표시', '.7' in body or '.8' in body or '.9' in body or '.6' in body)
check('통산 승률 탭: 내 순위 1위 → 보너스 버튼 활성 (종목별 별도 카운트)', j(ctx, "KBOLegend.rankClaimState('win')")['can'] is True and j(ctx, "KBOLegend.rankClaimState('win')")['text'] == '현재 1위 — 오늘 보너스를 받을 수 있어요!')

before = j(ctx, '({pt: KBOLegend.save().res.pt, cash: KBOLegend.save().res.cash, tc: KBOLegend.save().res.tc, hc: KBOLegend.save().res.hc, tk: KBOLegend.save().res.tk})')
net_reset(ctx)
net_push(ctx, [{'status': 200, 'body': rows_payload(pid, 'win', me_rank=1, n=4)}])
r = call_async(ctx, 'KBOLegend.claimRankBonus()')
after = j(ctx, '({pt: KBOLegend.save().res.pt, cash: KBOLegend.save().res.cash, tc: KBOLegend.save().res.tc, hc: KBOLegend.save().res.hc, tk: KBOLegend.save().res.tk})')
check('🥇 1위 보상 정확: P +3,000 · ₩ +300만 · 스카우트권 +1 · 강화카드 +2',
      r['ok'] is True and r['rank'] == 1 and after['pt'] - before['pt'] == 3000 and after['cash'] - before['cash'] == 3000000
      and after['tk'] - before['tk'] == 1 and after['hc'] - before['hc'] == 2 and after['tc'] == before['tc'], (r, before, after))
bonus_ls = json.loads(ctx.eval("localStorage.getItem('kbo_legend_rank_bonus_v1')"))
check('팀 OVR · 통산 승률 각각 오늘 수령 기록 (종목별 1일 1회)', bonus_ls['ovr']['date'] == today and bonus_ls['win']['date'] == today and bonus_ls['win']['rank'] == 1, bonus_ls)

# 3위 보상
ctx3 = fresh()
pid3 = my_id(ctx3)
ctx3.eval('(function(){ var s = KBOLegend.save(); s.stat.wins = 12; s.stat.losses = 10; s.stat.draws = 0; })()')
net_reset(ctx3)
net_push(ctx3, [OK_POST, {'status': 200, 'body': rows_payload(pid3, 'ovr', me_rank=3, n=4)}])
ctx3.eval('KBOLegend.openRankingModal();'); flush(ctx3)
before3 = j(ctx3, '({pt: KBOLegend.save().res.pt, cash: KBOLegend.save().res.cash, tc: KBOLegend.save().res.tc, hc: KBOLegend.save().res.hc, tk: KBOLegend.save().res.tk})')
net_reset(ctx3)
net_push(ctx3, [{'status': 200, 'body': rows_payload(pid3, 'ovr', me_rank=3, n=4)}])
r3 = call_async(ctx3, 'KBOLegend.claimRankBonus()')
after3 = j(ctx3, '({pt: KBOLegend.save().res.pt, cash: KBOLegend.save().res.cash, tc: KBOLegend.save().res.tc, hc: KBOLegend.save().res.hc, tk: KBOLegend.save().res.tk})')
check('🥉 3위 보상 정확: P +1,000 · ₩ +100만 · 훈련카드 +1 · 강화카드 +1',
      r3['ok'] is True and r3['rank'] == 3 and after3['pt'] - before3['pt'] == 1000 and after3['cash'] - before3['cash'] == 1000000
      and after3['tc'] - before3['tc'] == 1 and after3['hc'] - before3['hc'] == 1 and after3['tk'] == before3['tk'], (r3, before3, after3))

# 4위 이하 차단
ctx4 = fresh()
pid4 = my_id(ctx4)
ctx4.eval('(function(){ var s = KBOLegend.save(); s.stat.wins = 10; s.stat.losses = 10; s.stat.draws = 0; })()')
net_reset(ctx4)
net_push(ctx4, [OK_POST, {'status': 200, 'body': rows_payload(pid4, 'ovr', me_rank=4, n=4)}])
ctx4.eval('KBOLegend.openRankingModal();'); flush(ctx4)
body4 = ctx4.eval("document.getElementById('modalBody').innerHTML")
cs4 = j(ctx4, "KBOLegend.rankClaimState('ovr')")
before4 = ctx4.eval('KBOLegend.save().res.pt')
net_reset(ctx4)
net_push(ctx4, [{'status': 200, 'body': rows_payload(pid4, 'ovr', me_rank=4, n=4)}])
r4 = call_async(ctx4, 'KBOLegend.claimRankBonus()')
check('4위: 보너스 버튼 비활성 + "현재 4위 — 1~3위 진입 시 받을 수 있어요"',
      cs4['can'] is False and cs4['reason'] == 'notop3' and '현재 4위 — 1~3위 진입 시 받을 수 있어요' in body4 and 'data-act="rank-claim" disabled' in body4, cs4)
check('4위: claim 호출해도 지급 없음', r4['ok'] is False and ctx4.eval('KBOLegend.save().res.pt') == before4, r4)

# 클라이언트 순위가 1위여도 서버 재확인에서 4위로 바뀌면 차단
ctx4.eval("KBOLegend.rankState().rows.ovr = JSON.parse(" + json.dumps(rows_payload(pid4, 'ovr', me_rank=1, n=4)) + ");")
net_reset(ctx4)
net_push(ctx4, [{'status': 200, 'body': rows_payload(pid4, 'ovr', me_rank=4, n=4)}])
r4b = call_async(ctx4, 'KBOLegend.claimRankBonus()')
check('화면상 1위여도 서버 재확인 결과가 4위면 차단 (실시간 데이터 기준)', r4b['ok'] is False and r4b['reason'] == 'notop3' and r4b.get('rank') == 4, r4b)

print('=' * 70)
print('7. 통산 10경기 미만 — 등록 조건 안내 + 진행도')
print('=' * 70)

ctx5 = fresh()
pid5 = my_id(ctx5)
ctx5.eval('(function(){ var s = KBOLegend.save(); s.stat.wins = 3; s.stat.losses = 2; s.stat.draws = 0; })()')
net_reset(ctx5)
net_push(ctx5, [OK_POST, {'status': 200, 'body': rows_payload(pid5, 'ovr', me_rank=2, n=4)}])
ctx5.eval('KBOLegend.openRankingModal();'); flush(ctx5)
net_reset(ctx5)
net_push(ctx5, [{'status': 200, 'body': rows_payload(pid5, 'win', me_rank=0, n=4)}])
ctx5.eval("KBOLegend.setRankTab('win');"); flush(ctx5)
body5 = ctx5.eval("document.getElementById('modalBody').innerHTML")
cs5 = j(ctx5, "KBOLegend.rankClaimState('win')")
check('5경기: 통산 승률 탭에 "통산 10경기 이상 완료 시 등록 (5 / 10경기)" + 50% 막대',
      '통산 10경기 이상</b> 완료 시 등록 (5 / 10경기)' in body5 and 'width:50%' in body5, cs5)
check('5경기: 승률탭 보너스 상태 reason=mingames · text 에 10경기 안내', cs5['can'] is False and cs5['reason'] == 'mingames' and '통산 10경기 이상 완료 시 등록 (현재 5경기)' == cs5['text'], cs5)
check('5경기: 승률탭 버튼 disabled', 'data-act="rank-claim" disabled' in body5)
check('팀 OVR 탭 보너스는 별개로 아직 가능 (ovr 미수령)', j(ctx5, "KBOLegend.rankClaimState('ovr')")['can'] is True)

print('=' * 70)
print('8. 리그 경기 후 자동 동기화 · 스로틀 · 수동 갱신 · 오류 처리')
print('=' * 70)

ctx6 = fresh()
pid6 = my_id(ctx6)
ctx6.eval('(function(){ var s = KBOLegend.save(); s.stat.wins = 4; s.stat.losses = 3; s.stat.draws = 1; })()')
net_reset(ctx6)
net_push(ctx6, [OK_POST])
r = j(ctx6, "(function(){ var ng = KBOLegend.nextMyGame(); var sim = KBOLegend.sim(ng.homeId, ng.awayId); KBOLegend.commitRegularGame(sim); return true; })()")
flush(ctx6)
log = net_log(ctx6)
check('리그 경기 완료(commitRegularGame) 후 랭킹 POST 자동 전송 1회', len(log) == 1 and log[0]['method'] == 'POST', log)
b6 = json.loads(log[0]['body']) if log else {}
save_stat = j(ctx6, 'KBOLegend.save().stat')
check('자동 전송 본문이 갱신된 통산 전적과 일치 (games = 승+패+무)',
      b6.get('wins') == save_stat['wins'] and b6.get('losses') == save_stat['losses'] and b6.get('draws') == save_stat['draws']
      and b6.get('games') == save_stat['wins'] + save_stat['losses'] + save_stat['draws'], (b6, save_stat))
net_reset(ctx6)
ctx6.eval("(function(){ var ng = KBOLegend.nextMyGame(); var sim = KBOLegend.sim(ng.homeId, ng.awayId); KBOLegend.commitRegularGame(sim); })()")
flush(ctx6)
check('15초 안 연속 경기 완료 → 스로틀로 추가 요청 없음', len(net_log(ctx6)) == 0, net_log(ctx6))
net_reset(ctx6)
net_push(ctx6, [OK_POST])
sk = call_async(ctx6, 'KBOLegend.rankSync()')
check('스로틀 중 rankSync() → skipped=throttle · 요청 0', sk.get('skipped') is True and sk.get('kind') == 'throttle' and len(net_log(ctx6)) == 0, sk)
net_reset(ctx6)
net_push(ctx6, [OK_POST])
sk2 = call_async(ctx6, 'KBOLegend.rankSync({force:true})')
check('force 동기화 → 실제 POST 1회', sk2.get('ok') is True and len(net_log(ctx6)) == 1)

# 포스트시즌/라운드 일괄 진행도 rankSync 호출
check('commitRegularGame · commitPostseasonGame · playRoundInstant 모두 rankSync() 호출',
      app.count('rankSync();') == 3)

# 수동 갱신
net_reset(ctx6)
net_push(ctx6, [OK_POST, {'status': 200, 'body': rows_payload(pid6, 'ovr', me_rank=2, n=4)}])
ctx6.eval('KBOLegend.openRankingModal();'); flush(ctx6)
net_reset(ctx6)
net_push(ctx6, [OK_POST, {'status': 200, 'body': rows_payload(pid6, 'ovr', me_rank=1, n=4)}])
mr = call_async(ctx6, 'KBOLegend.manualRankSync()')
log = net_log(ctx6)
check('🔄 내 기록 갱신 → force upsert + 상위 50 재조회 (2회 요청) · 순위 1위로 갱신',
      len(log) == 2 and log[0]['method'] == 'POST' and log[1]['method'] == 'GET' and j(ctx6, "KBOLegend.rankMyRank('ovr')") == 1, log)
check('수동 갱신 후 모달에 현재 1위 + 활성 버튼', '현재 1위 — 오늘 보너스를 받을 수 있어요!' in ctx6.eval("document.getElementById('modalBody').innerHTML"))

# 네트워크 오류
net_reset(ctx6)
net_push(ctx6, [{'netError': True}])
ctx6.eval('KBOLegend.openRankingModal();'); flush(ctx6)
st6 = j(ctx6, 'KBOLegend.rankState()')
body6 = ctx6.eval("document.getElementById('modalBody').innerHTML")
check('네트워크 오류 시 크래시 없이 안내 문구 + 내 기록 카드 표시',
      st6['missing'] is False and '연결하지 못했어요' in body6 and 'rank-my' in body6 and st6['loading']['ovr'] is False, st6.get('err'))
# 오류 후 재시도 성공
net_reset(ctx6)
net_push(ctx6, [OK_POST, {'status': 200, 'body': rows_payload(pid6, 'ovr', me_rank=2, n=4)}])
ctx6.eval('KBOLegend.manualRankSync();'); flush(ctx6)
check('오류 뒤 수동 갱신 재시도 성공', j(ctx6, 'KBOLegend.rankState()')['rows']['ovr'] is not None and len(j(ctx6, 'KBOLegend.rankState()')['rows']['ovr']) == 4)

print('=' * 70)
print('9. 설정 없음 · v1.4.2 저장 호환')
print('=' * 70)

ctx7 = boot(with_cfg=False)
ctx7.eval(CLICK)
ctx7.eval('__onboard();'); flush(ctx7)
net_reset(ctx7)
ctx7.eval('KBOLegend.openRankingModal();'); flush(ctx7)
body7 = ctx7.eval("document.getElementById('modalBody').innerHTML")
check('supabase-config.js 없음 → 온라인 랭킹 불가 안내 + 내 기록 카드 정상 · 요청 0',
      'supabase-config.js' in body7 and 'rank-my' in body7 and len(net_log(ctx7)) == 0)

# v1.4.2 저장 호환 (실제 저장 JSON을 버전만 바꿔 재주입)
ctx8 = fresh()
saved_json = ctx8.eval("localStorage.getItem('kbo_legend_save_v1')")
saved = json.loads(saved_json)
saved['version'] = 'v1.4.2'
ctx9 = boot(preload={'kbo_legend_save_v1': json.dumps(saved, ensure_ascii=False)})
n0 = len(saved['roster'])
n1 = ctx9.eval('KBOLegend.save().roster.length')
check('v1.4.2 저장 → v1.5.0 로드: 선수단 그대로 · 버전 갱신 · 랭킹 상태 초기값',
      n1 == n0 and ctx9.eval('KBOLegend.save().version') == 'v1.5.0' and n0 > 0, (n0, n1))

print('=' * 70)
print('10. 관리 → 패치노트 · 화면 렌더')
print('=' * 70)

ctx.eval("KBOLegend.ui().tab = 'mgmt'; KBOLegend.ui().mgmt.sub = 'patch'; KBOLegend.render();")
patch_html = ctx.eval("document.getElementById('view').innerHTML")
check('관리 → 패치노트 최상단에 v1.5.0 카드', patch_html.find('v1.5.0') >= 0 and patch_html.find('v1.5.0') < patch_html.find('v1.4.2') and '전체 플레이어 랭킹' in patch_html)
check('헤더 버전 배지 v1.5.0 표시', ctx.eval("document.getElementById('verTag').textContent") == 'v1.5.0')

print('=' * 70)
ok_n = sum(1 for _, c in results if c)
print(f'RESULT: {ok_n}/{len(results)} PASS')
if ok_n != len(results):
    print('FAILED:', [n for n, c in results if not c])
    sys.exit(1)
