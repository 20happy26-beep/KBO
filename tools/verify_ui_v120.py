#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.2.0 UI/내비게이션/스카우트/관리/라이브 스코어보드 quickjs 검증."""
import json, re, sys, quickjs

ROOT = 'kbo-legend-game'
teams = open(f'{ROOT}/data/teams.json', encoding='utf-8').read()
players = open(f'{ROOT}/data/players.json', encoding='utf-8').read()
app = open(f'{ROOT}/app.js', encoding='utf-8').read()
index_html = open(f'{ROOT}/index.html', encoding='utf-8').read()
styles = open(f'{ROOT}/styles.css', encoding='utf-8').read()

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
    for _ in range(500):
        if not ctx.execute_pending_job():
            break
    return ctx

def j(ctx, expr):
    return json.loads(ctx.eval('JSON.stringify(' + expr + ')'))

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:400]) if detail != '' else ''))

# ---------- 0. 정적 HTML/CSS 검사 ----------
m = re.search(r'<nav id="tabbar"[^>]*>(.*?)</nav>', index_html, re.S)
tab_html = m.group(1) if m else ''
tabs = re.findall(r'data-tab="([^"]+)"[^>]*>.*?<span class="tab-lab">([^<]+)</span>', tab_html, re.S)
check('index.html 탭바 정확히 5개', len(tabs) == 5, tabs)
check('탭 순서: 선수관리·라인업·홈·상점·관리',
      [x[1] for x in tabs] == ['선수관리', '라인업', '홈', '상점', '관리'] and [x[0] for x in tabs] == ['roster', 'lineup', 'home', 'shop', 'mgmt'], tabs)
check('탭바에 스카우트/리그/도감 없음', not any(x[0] in ('scout', 'league', 'dex') for x in tabs))
check('index.html v1.2.0 / 캐시버스터 120',
      'v1.2.0' in index_html and 'styles.css?v=120' in index_html and 'app.js?v=120' in index_html)
check('index.html 라이브 중계 요소(id)',
      all(x in index_html for x in ['id="liveScoreboard"', 'id="liveStrip"', 'id="liveMatchup"', 'id="liveBanner"', 'id="livePitch"', 'id="liveInningEnd"', 'id="liveFlash"']))
check('styles.css v1.2.0 홈/관리/중계 스타일', all(x in styles for x in ['.home2', '.h2-teambox', '.h2-side', '.mgmt-nat', '.bs-bar', '.ls-tbl', '.ld-nm', '.live-banner', '.bn-hr']))

# ---------- A. 신규 온보딩 ----------
ctx = boot()
r = j(ctx, '''({ver: KBOLegend.version, view: document.getElementById('view').innerHTML})''')
check('버전 v1.2.0', r['ver'] == 'v1.2.0', r['ver'])
check('온보딩 렌더(저장 없음)', '감독 이름' in r['view'] and 'ob-start' in r['view'])

# ---------- B. 저장 상태 부트 ----------
save0 = {
    'v': 1, 'version': 'v1.1.0', 'manager': '테스터', 'teamId': 'kt', 'createdAt': 1,
    'res': {'pt': 100000000, 'cash': 1000000000, 'tc': 100, 'hc': 100, 'lb': 10, 'tk': 5},
    'roster': [], 'nextUid': 1,
    'lineup': {'batters': [None]*9, 'sp': [None]*5, 'rp': [None]*2},
    'dex': {}, 'league': None, 'attend': {'last': '', 'streak': 0, 'day': 0},
    'missions': {'claimed': {}}, 'stat': {'games': 0, 'wins': 0, 'losses': 0, 'draws': 0, 'trains': 0, 'enhances': 0, 'autoLineup': 0, 'scouts': 0, 'national': 0, 'champs': 0}, 'seasonNo': 1
}
pre = {'kbo_legend_save_v1': json.dumps(save0, ensure_ascii=False)}
ctx = boot(pre)

# 공통 클릭 헬퍼
ctx.eval('''
function __click(act, attrs){
  var fake = { getAttribute: function(k){ if(k === 'data-act') return act; return (attrs && attrs[k] != null) ? String(attrs[k]) : null; }, stopPropagation: function(){} };
  var hs = document._handlers.click || [];
  for (var i = 0; i < hs.length; i++) hs[i]({ target: { closest: function(){ return fake; } } });
}
''')

r = j(ctx, '''(function(){
  var out = {};
  var s = KBOLegend.save(), D = KBOLegend.data();
  out.saveVer = s.version;
  // 초기 홈
  var h = document.getElementById('view').innerHTML;
  out.home = h;
  // 카드/라인업 준비 (스카우트로 채움)
  out.live = KBOLegend.scout('live', 10, false).ok;
  out.gg = KBOLegend.scout('gg', 3, false).ok;
  out.imp = KBOLegend.scout('impact', 3, false).ok;
  out.season = KBOLegend.scout('season', 1, false).ok;
  out.allstarScout = KBOLegend.scout('allstar', 1, false);
  out.nationalScout = KBOLegend.scout('national', 1, false);
  out.cashAfter = s.res.cash;
  KBOLegend.autoLineup();
  KBOLegend.render();
  out.home2 = document.getElementById('view').innerHTML;
  out.counts = { allstar: D.byType.allstar.length, national: D.byType.national.length, live: D.byType.live.length, gg: D.byType.gg.length };
  out.dexTotal = D.cards.length;
  return out;
})()''')
check('구버전 저장 → version v1.2.0 갱신', r['saveVer'] == 'v1.2.0', r['saveVer'])
h = r['home']
check('홈: 좌상단 팀박스(팀명·평균 OVR)', 'class="h2-teambox"' in h and '평균 OVR' in h and 'h2-ovr-val' in h)
check('홈: 팀 컬러 도트·순위 pill', 'h2-tdot' in h and 'h2-rankpill' in h and '위' in h)
check('홈: 우상단 3버튼(이벤트·업적·출석체크)', all(x in h for x in ['data-act="open-event"', 'data-act="open-ach"', 'data-act="open-attend"']) and h.count('class="h2-sbtn"') == 3, h.count('class="h2-sbtn"'))
check('홈: 출석체크 알림 점(claimable)', 'h2-dot' in h)
check('홈: 좌하단 스카우트 버튼', 'data-act="open-scout"' in h and '스카우트' in h)
check('홈: 하단 빨간 플레이 버튼 + 다음 매치업 부제', 'class="h2-playbtn"' in h and 'data-act="open-league"' in h and '플레이' in h and 'vs ' in h and '· 1R' in h)
check('홈: 패치노트 없음', '패치노트' not in h and 'PATCH' not in h and 'v1.1.0' not in h)
h2 = r['home2']
check('홈: 히어로 캔버스 + 에이스 카드(스카우트 후)', 'id="homeCanvas"' in h2 and 'class="h2-ace"' in h2 and 'class="card ' in h2)
check('홈 재렌더: 평균 OVR 숫자 + 세트덱/에이스', re.search(r'h2-ovr-val">\d+\.\d', h2) is not None and 'h2-ace' in h2, re.findall(r'h2-ovr-val">[^<]+', h2))
check('홈: 플레이 부제 실제 상대 표시', re.search(r'h2-play-sub">vs [^<]+ · \d+R', h2) is not None, re.findall(r'h2-play-sub">[^<]+', h2))
check('스카우트: 올스타/국가대표 차단', r['allstarScout']['ok'] is False and r['nationalScout']['ok'] is False, (r['allstarScout'].get('msg'), r['nationalScout'].get('msg')))
check('스카우트 4종 정상 동작(live/gg/impact/season)', r['live'] and r['gg'] and r['imp'] and r['season'])
check('스카우트 DB: 올스타 20 / 국가대표 77 유지', r['counts']['allstar'] == 20 and r['counts']['national'] == 77 and r['dexTotal'] == 2152, r['counts'])

# 스카우트 페이지
r = j(ctx, '''(function(){
  __click('open-scout');
  var pr = document.getElementById('pageRoot');
  return { html: pr.innerHTML, body: document.getElementById('pageBody').innerHTML, page: KBOLegend.ui().page, hidden: pr.hidden };
})()''')
sc = r['body']
kinds = re.findall(r'data-act="scout" data-kind="([^"]+)"', sc)
check('스카우트 페이지: ← 홈 back + 제목', '← 홈' in r['html'] and '스카우트' in r['html'] and r['page'] == 'scout' and r['hidden'] is False)
check('스카우트 페이지: 정확히 4종 탭(라이브·시즌·임팩트·골든글러브)', sorted(set(kinds)) == ['gg', 'impact', 'live', 'season'] and len(set(kinds)) == 4, kinds)
check('스카우트 페이지: 국가대표/올스타 스카우트 옵션 없음', 'data-kind="national"' not in sc and 'data-kind="allstar"' not in sc and '올스타' not in sc and '국가대표</div>' not in sc)
check('스카우트 페이지: 풀 카운트 798/607/798/353', all(x in sc for x in ['풀 798종', '풀 607종', '풀 353종']), re.findall(r'풀 (\d+)종', sc))
j(ctx, "(__click('page-back'), 1)")
r = j(ctx, "({page: KBOLegend.ui().page, hidden: document.getElementById('pageRoot').hidden})")
check('스카우트 ← 홈: 페이지 닫힘', r['page'] is None and r['hidden'] is True)

# 리그 페이지
r = j(ctx, '''(function(){
  __click('open-league');
  var pr = document.getElementById('pageRoot');
  var body = document.getElementById('pageBody').innerHTML;
  var hasBack = pr.innerHTML.indexOf('← 홈') >= 0;
  __click('league-sub', {'data-v': 'stand'});
  var body2 = document.getElementById('pageBody').innerHTML;
  var out = { back: hasBack, body: body, sub: KBOLegend.ui().league.sub, body2: body2, page: KBOLegend.ui().page };
  __click('page-back');
  out.after = KBOLegend.ui().page;
  return out;
})()''')
check('리그 페이지: ← 홈 back + 경기 진행 서브탭', r['back'] is True and r['page'] == 'league' and '경기 진행' in r['body'])
check('리그 서브탭 전환 시 페이지 본문 갱신', r['sub'] == 'stand' and '팀 순위' in r['body2'])
check('리그 ← 홈: 페이지 닫힘', r['after'] is None)

# 홈 우상단 버튼 3종
r = j(ctx, '''(function(){
  var out = {};
  __click('open-event'); out.evPage = KBOLegend.ui().page; out.ev = document.getElementById('pageBody').innerHTML; __click('page-back');
  __click('open-ach'); out.achPage = KBOLegend.ui().page; out.ach = document.getElementById('pageBody').innerHTML; __click('page-back');
  __click('open-attend'); out.attPage = KBOLegend.ui().page; out.att = document.getElementById('pageBody').innerHTML; __click('page-back');
  return out;
})()''')
check('이벤트 버튼 → 이벤트 페이지', r['evPage'] == 'event' and '진행 중 이벤트' in r['ev'] and '출석체크' in r['ev'] and '국가대표 소집' in r['ev'])
check('업적 버튼 → 업적/미션 페이지', r['achPage'] == 'missions' and '가이드 미션 · 업적' in r['ach'] and '감독 업적' in r['ach'])
check('출석체크 버튼 → 출석 페이지', r['attPage'] == 'attend' and '7일 출석체크' in r['att'])

# 5탭 화면
r = j(ctx, '''(function(){
  var out = {};
  KBOLegend.setTab('roster'); out.roster = document.getElementById('view').innerHTML;
  KBOLegend.setTab('lineup'); out.lineup = document.getElementById('view').innerHTML;
  KBOLegend.setTab('shop'); out.shop = document.getElementById('view').innerHTML;
  KBOLegend.setTab('mgmt'); out.mgmt = document.getElementById('view').innerHTML;
  var u = KBOLegend.ui();
  __click('mgmt-sub', {'data-v': 'patch'}); out.patch = document.getElementById('view').innerHTML;
  __click('mgmt-sub', {'data-v': 'settings'}); out.settings = document.getElementById('view').innerHTML;
  __click('mgmt-sub', {'data-v': 'dex'}); out.dex = document.getElementById('view').innerHTML;
  out.tab = u.tab;
  return out;
})()''')
check('선수관리 탭 렌더', '선수관리' in r['roster'] and 'data-act="card"' in r['roster'])
check('라인업 탭 렌더', '타순 (1~9번)' in r['lineup'] and '선발 로테이션' in r['lineup'])
check('상점 탭 렌더', '상점' in r['shop'] and '국가대표 소집' in r['shop'])
check('관리 탭: 3개 서브탭(도감·패치노트·설정/도움말) + 국가대표 소집 바로가기',
      all(x in r['mgmt'] for x in ['data-v="dex"', 'data-v="patch"', 'data-v="settings"', '국가대표 소집', 'data-page="national"']))
check('관리 → 패치노트: 최신 v1.2.0 → v1.1.0 → v1.0.0 순', r['patch'].find('v1.2.0') >= 0 and r['patch'].find('v1.2.0') < r['patch'].find('v1.1.0') < r['patch'].find('v1.0.0'), [r['patch'].find('v1.2.0'), r['patch'].find('v1.1.0'), r['patch'].find('v1.0.0')])
check('패치노트 내용: v1.2.0 홈/5탭/스카우트/중계 항목', all(x in r['patch'] for x in ['v1.2.0', '홈 화면 개편', '하단 탭 5개', '스카우트 정리', '하이라이트 중계 대개편']))
check('관리 → 설정/도움말', '설정' in r['settings'] and '게임 데이터 초기화' in r['settings'] and '도움말' in r['settings'])
check('관리 → 도감: 올스타 20 / 국가대표 77 칩 유지', '/20' in r['dex'] and '/77' in r['dex'] and '수집 카드' in r['dex'], re.findall(r'(올스타|국가대표) \d+/\d+', r['dex']))

# 국가대표 소집 페이지 접근 (관리 바로가기 / 상점 / 이벤트)
r = j(ctx, '''(function(){
  KBOLegend.openPage('national');
  var b = document.getElementById('pageBody').innerHTML;
  var out = { title: document.getElementById('pageRoot').innerHTML.indexOf('국가대표 소집') >= 0, hasContent: b.indexOf('국가대표 소집') >= 0 };
  KBOLegend.openPage('shop');
  __click('page-back');
  return out;
})()''')
check('국가대표 소집 페이지 정상', r['title'] and r['hasContent'])

# 홈 캔버스 그리기 호출(스텁 ctx) 예외 없음 확인
r = j(ctx, "({tab: KBOLegend.ui().tab})")

# ---------- C. 라이브 방송 스코어보드 스모크 ----------
ctx2 = boot(pre)
r = j(ctx2, '''(function(){
  var out = {};
  var s = KBOLegend.save();
  KBOLegend.scout('live', 14, false);
  KBOLegend.scout('gg', 4, false);
  KBOLegend.autoLineup();
  KBOLegend.render();
  // 다음 경기 시뮬
  var lg = s.league;
  var ng = KBOLegend.nextMyGame();
  out.hasNg = !!ng;
  var sim = KBOLegend.sim(ng.homeId, ng.awayId);
  out.playsN = sim.plays.length;
  out.hasOvr = sim.box.home.batters[0].ovr > 0 || sim.box.away.batters[0].ovr > 0;
  out.types = {};
  sim.plays.forEach(function(p){ out.types[p.type] = (out.types[p.type] || 0) + 1; });
  var ctx = { mode: ng.mode, round: ng.round, stage: ng.stage, series: ng.series, seriesIndex: ng.seriesIndex, gameNo: ng.gameNo };
  KBOLegend.live.open(sim, ctx);
  out.openScoreboard = document.getElementById('liveScoreboard').innerHTML;
  out.openStrip = document.getElementById('liveStrip').innerHTML;
  out.openMatchup = document.getElementById('liveMatchup').innerHTML;
  out.openBso = document.getElementById('liveBso').innerHTML;
  out.openDiamond = document.getElementById('liveDiamond').innerHTML;
  out.openTicker = document.getElementById('liveTicker').innerHTML;
  // 틱 진행
  var seenBanners = {}, seenBannerKinds = {}, maxLines = 0, seenRunnerName = false, seenInningEnd = false, seenPitch = false, seenPitchRange = true;
  var seenInnArrow = false, seenCurInn = false, seenRHE = false, seenMatchStats = false, seenLdOn = false, seenDiamondNames = false;
  var prevScore = '', scoreChanges = 0, prevTicker = '';
  var ts = 0, guard = 0;
  while (KBOLegend.live.isOpen() && guard < 4000) {
    ts += 100; guard++;
    KBOLegend.live.tick(ts);
    var bn = document.getElementById('liveBanner').innerHTML;
    if (bn) {
      var m = bn.match(/bn-text">([^<]+)/);
      if (m) { seenBanners[m[1]] = 1; seenBannerKinds[m[1]] = document.getElementById('liveBanner').className; }
    }
    var dr = document.getElementById('liveDiamond').innerHTML;
    if (dr.indexOf('ld-nm') >= 0) { seenDiamondNames = true; }
    if (dr.indexOf(' on"') >= 0) seenLdOn = true;
    var ie = document.getElementById('liveInningEnd').innerHTML;
    if (ie.indexOf('이닝 종료') >= 0) seenInningEnd = true;
    var pv = document.getElementById('livePitch').innerHTML;
    var pm = pv.match(/>([0-9]+)</);
    if (pm) { seenPitch = true; var spd = Number(pm[1]); if (spd < 138 || spd > 157) seenPitchRange = false; }
    var sb = document.getElementById('liveScoreboard').innerHTML;
    if (sb.indexOf('bs-bar') >= 0 && (sb.indexOf('▲') >= 0 || sb.indexOf('▼') >= 0)) seenInnArrow = true;
    if (sb.indexOf('R ') >= 0 && sb.indexOf(' · H ') >= 0 && sb.indexOf(' · E ') >= 0) seenRHE = true;
    if (sb !== prevScore) { scoreChanges++; prevScore = sb; }
    var st = document.getElementById('liveStrip').innerHTML;
    if (st.indexOf('class="cur"') >= 0) seenCurInn = true;
    var mu = document.getElementById('liveMatchup').innerHTML;
    if (mu.indexOf('타수') >= 0 && mu.indexOf('OVR') >= 0 && mu.indexOf('구 ·') >= 0) seenMatchStats = true;
    var tk = document.getElementById('liveTicker').innerHTML;
    var ln = (tk.match(/tk-line[" ]/g) || []).length;
    if (ln > maxLines) maxLines = ln;
  }
  out.guard = guard;
  out.seenBanners = Object.keys(seenBanners);
  out.seenBannerKinds = seenBannerKinds;
  out.maxLines = maxLines;
  out.seenRunnerName = seenDiamondNames; out.seenLdOn = seenLdOn; out.seenInningEnd = seenInningEnd;
  out.seenPitch = seenPitch; out.seenPitchRange = seenPitchRange;
  out.seenInnArrow = seenInnArrow; out.seenCurInn = seenCurInn; out.seenRHE = seenRHE; out.seenMatchStats = seenMatchStats;
  out.scoreChanges = scoreChanges;
  out.closed = !KBOLegend.live.isOpen();
  out.liveHidden = document.getElementById('liveView').hidden;
  out.modal = (document.getElementById('modalTitle').innerHTML || '') + ' || ' + (document.getElementById('modalBody').innerHTML || '');
  out.gamesAfter = s.stat.games;
  out.roundAfter = s.league.round;
  return out;
})()''')
check('라이브 오픈: 방송 스코어보드 바(KBO 중계)', 'bs-bar' in r['openScoreboard'] and 'KBO 중계' in r['openScoreboard'] and 'bs-score' in r['openScoreboard'])
check('라이브 오픈: 1~9회 이닝 라인스코어 스트립', 'ls-tbl' in r['openStrip'] and all(f'>{i}</th>' in r['openStrip'] for i in range(1, 10)))
check('라이브 오픈: 매치업 스트립(투수·타자·OVR)', '투수' in r['openMatchup'] and '타자' in r['openMatchup'] and 'OVR' in r['openMatchup'])
check('라이브 오픈: BSO LED 7개(3/2/2)', r['openBso'].count('led-dot') == 7 and 'led-dot' in r['openBso'], r['openBso'].count('led-dot'))
check('라이브 오픈: 다이아몬드 주자 표시', 'ld-box' in r['openDiamond'] and r['openDiamond'].count('ld-base') == 3)
check('라이브 오픈: 첫 중계 로그', 'tk-line' in r['openTicker'] and '플레이볼' in r['openTicker'])

check('박스 OVR 데이터 포함', r['hasOvr'] is True)
check('라이브 틱 진행 완료', r['closed'] is True and r['liveHidden'] is True and r['gamesAfter'] == 1 and r['roundAfter'] == 1, (r['guard'], r['gamesAfter'], r['roundAfter']))
check('라이브: ▲/▼ 이닝 배지 갱신', r['seenInnArrow'] is True)
check('라이브: R/H/E 누적 표시', r['seenRHE'] is True)
check('라이브: 이닝 라인스코어 현재 이닝 하이라이트', r['seenCurInn'] is True)
check('라이브: 점수/스코어보드 틱마다 갱신', r['scoreChanges'] >= 2, r['scoreChanges'])
check('라이브: 최근 중계 로그 3줄', r['maxLines'] == 3, r['maxLines'])
check('라이브: 매치업 스트립 투구수·타수·OVR 실시간', r['seenMatchStats'] is True)
check('라이브: 구속 배지(138~157 km/h)', r['seenPitch'] is True and r['seenPitchRange'] is True, r['seenPitch'])
check('라이브: 주자 다이아몬드 lit + 주자 이름 표시', r['seenLdOn'] is True and r['seenRunnerName'] is True, (r['seenLdOn'], r['seenRunnerName']))
check('라이브: 이닝 종료 배너', r['seenInningEnd'] is True)
banners = r['seenBanners']
impact_ok = any(x in banners for x in ['홈런!', '3루타!', '2루타!', '적시타!', '삼진!', '병살타!'])
check('라이브: 임팩트 배너(홈런/3루타/2루타/적시타/삼진/병살타 중)', impact_ok, banners)
print('   관측 배너:', banners)
check('라이브 종료 → 경기 결과·박스스코어 모달 유지', '전체 박스스코어' in r['modal'] and ('경기 MVP' in r['modal'] or '박스스코어' in r['modal']), r['modal'][:120])

# HR 배너/화면 흐름을 확률적으로 놓쳤다면 별도 시드 게임으로 최소 1회 확인
r2 = j(ctx2, '''(function(){
  var s = KBOLegend.save();
  var tries = 0, foundHR = false, foundTypes = {};
  while (tries < 12 && !foundHR) {
    tries++;
    var ng = KBOLegend.nextMyGame();
    if (!ng) { KBOLegend.startNewSeason(); continue; }
    var sim = KBOLegend.sim(ng.homeId, ng.awayId);
    var hasHR = sim.plays.some(function(p){ return p.type === 'HR'; });
    if (!hasHR) {
      sim.plays.forEach(function(p){ foundTypes[p.type] = 1; });
      continue;
    }
    KBOLegend.live.open(sim, { mode: ng.mode, round: ng.round, stage: ng.stage, series: ng.series, seriesIndex: ng.seriesIndex, gameNo: ng.gameNo });
    var ts = 0, g = 0, sawHR = false;
    while (KBOLegend.live.isOpen() && g < 4000) {
      ts += 100; g++;
      KBOLegend.live.tick(ts);
      if (document.getElementById('liveBanner').innerHTML.indexOf('홈런!') >= 0) sawHR = true;
    }
    if (sawHR) foundHR = true;
  }
  return { tries: tries, foundHR: foundHR };
})()''')
check('라이브: 홈런! 배너 확인(최대 12경기 탐색)', r2['foundHR'] is True, r2)

print('--- v1.2.0 UI checks done ---')
sys.exit(0 if all(x[1] for x in results) else 1)
