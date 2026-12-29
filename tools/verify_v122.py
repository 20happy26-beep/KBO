#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.2.2 검증 — 승리팀만 골드(홈 승·원정 승·무) · 공격 팀 은은한 표시 · 이름 전체 표시(len-2~len-6) · 액션 사진 HTTP 200 · 2단계 onerror 폴백."""
import json, re, sys, subprocess, esprima, quickjs

ROOT = 'kbo-legend-game'
teams = open(f'{ROOT}/data/teams.json', encoding='utf-8').read()
players = open(f'{ROOT}/data/players.json', encoding='utf-8').read()
app = open(f'{ROOT}/app.js', encoding='utf-8').read()
index_html = open(f'{ROOT}/index.html', encoding='utf-8').read()
styles = open(f'{ROOT}/styles.css', encoding='utf-8').read()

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

check('VERSION v1.2.2', "var VERSION = 'v1.2.2';" in app)
check('index.html v1.2.2 / 캐시버스터 122', 'verTag">v1.2.2<' in index_html and 'styles.css?v=122' in index_html and 'app.js?v=122' in index_html)

# 이름 2글자 자르기 완전 제거
check("'shortName' 제거", 'shortName' not in app)
check("'name.slice(0, 2)' / 'name.slice(0, 1)' 없음", 'name.slice(0, 2)' not in app and 'name.slice(0, 1)' not in app)
slices = re.findall(r'([A-Za-z_][\w.\[\]]*)\.slice\(0, ?2\)', app)
check('slice(0,2) 는 이름이 아닌 rp/slot 에만 남음', set(slices) <= {'rp', 'slot'}, slices)
check('다이아몬드 이름표는 전체 이름 + nameLenCls 사용', "ld-nm n2 ' + nameLenCls(nmB[1])" in app and "esc(nmB[1])" in app)
check('캔버스 drawNameTag 존재 + 타자/주자 이름표 호출', 'function drawNameTag' in app and 'drawNameTag(c, batPos[0], batPos[1] + 13, p.batter)' in app and 'drawNameTag(c, r.x, r.y + 12, r.name)' in app)
check('경기 종료 승패 = 점수 기반 winLoseCls (내 팀 승리 여부 아님)', 'function winLoseCls(score, oppScore)' in app and 'var homeWL = winLoseCls(sim.hs, sim.as), awayWL = winLoseCls(sim.as, sim.hs);' in app and "(win ? 'rh-win' : 'rh-lose')" not in app)
check('스코어보드 sideStateCls (진행=batting · 종료=win/lose/draw)', 'function sideStateCls' in app and "if (finished) return ' ' + sideWL(side, awayScore, homeScore);" in app)
check('패치노트 최상단 v1.2.2 → v1.2.1', 0 <= app.find("version: 'v1.2.2'") < app.find("version: 'v1.2.1'"))
check('PATCH_NOTES v1.2.2 항목: 승패 색 버그·전체 이름·액션 사진', all(x in app for x in ['하이라이트 관전 승패 색 버그 수정', '선수 이름 전체 표시', '실제 타격·투구 활동 사진']))

# CSS 헬퍼
css_need = ['.rh-draw', '.bs-side.batting', '.bs-side.win', '.bs-side.lose', '.bs-side.draw',
            '.ls-tbl tr.win', '.ls-tbl tr.lose', '.ls-tbl tr.draw',
            '.ld-nm.len-2', '.ld-nm.len-3', '.ld-nm.len-4', '.ld-nm.len-5', '.ld-nm.len-6',
            '.c-fb-initial.len-4', '.c-fb-initial.len-5', '.c-name.len-4', '.c-name.len-5', '.mu-name.len-4', '.mu-name.len-5',
            '.slot .s-mini .s-fb.len-3', '.slot .s-mini .s-fb.len-4', '.slot .s-mini .s-fb.len-5']
missing = [c for c in css_need if c not in styles]
check('styles.css: 승패/공격팀 상태 + 이름 길이 헬퍼(len-2~len-6) 규칙', len(missing) == 0, missing)

# ---------- 1. 액션 사진 URL HTTP 200 + image MIME ----------
ap_block = app[app.find('var ACTION_PHOTOS = {'):app.find('var DATA = {')]
ap_urls = re.findall(r"url: '([^']+)'", ap_block)
ap_keys = re.findall(r"'([^']+\|[BP])': \{ url:", ap_block)
def curl_head(url):
    UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0 Safari/537.36'
    for _ in range(3):
        p = subprocess.run(['curl', '-s', '-m', '25', '-o', '/dev/null', '-w', '%{http_code} %{content_type} %{size_download}',
                            '-A', UA, '-H', 'Referer: https://commons.wikimedia.org/', url], capture_output=True, text=True)
        out = p.stdout.strip().split(' ')
        code = out[0] if out else '000'
        if code == '200':
            return code, (out[1] if len(out) > 1 else ''), (int(out[2]) if len(out) > 2 else 0)
    return code, (out[1] if len(out) > 1 else ''), 0
check('ACTION_PHOTOS 7명 등록', len(ap_urls) == 7 and len(ap_keys) == 7, (len(ap_urls), ap_keys))
bad_http = []
for u in ap_urls:
    code, ct, size = curl_head(u)
    if code != '200' or not ct.startswith('image/') or size < 5000:
        bad_http.append((u[-60:], code, ct, size))
check('액션 사진 URL 전부 HTTP 200 + image/* + 5KB 이상', len(bad_http) == 0, bad_http)

# ---------- 2. quickjs 동적 검증 ----------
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

# --- A. 온보딩(kt) + 이름/승패 헬퍼 + 사진 매핑 ---
ctx = boot()
ctx.eval(CLICK)
r = j(ctx, """(function(){
  document.getElementById('obName').value = '테스터';
  __click('ob-team', {'data-team': 'kt'});
  var D = KBOLegend.data();
  var rep = D.teams.filter(function(t){ return t.id === 'kt'; })[0].repRetired[0];
  __click('ob-rep', {'data-uid': rep});
  __click('ob-start');
  var out = {};
  out.len = { '해커': KBOLegend.nameLenCls('해커'), '구자욱': KBOLegend.nameLenCls('구자욱'), '카스트로': KBOLegend.nameLenCls('카스트로'), '에르난데스': KBOLegend.nameLenCls('에르난데스'), '가나다라마바': KBOLegend.nameLenCls('가나다라마바') };
  out.wl = { homeWin: KBOLegend.winLoseCls(5, 3), awayWin: KBOLegend.winLoseCls(3, 5), draw: KBOLegend.winLoseCls(4, 4) };
  var ap = KBOLegend.actionPhotos();
  var keys = Object.keys(ap);
  var ar = D.cards.filter(function(c){ return c.photoType === 'action-real'; });
  var byName = {}, badLink = 0, noUrl = 0, fbCount = 0;
  ar.forEach(function(c){
    byName[c.name] = 1;
    var a = ap[c.name + '|' + c.role];
    if (!a || c.photo !== a.url) badLink++;
    if (c.photoFallback) { fbCount++; if (!/KBO_IMAGE|KBO_FILE/.test(c.photoFallback)) noUrl++; }
  });
  out.arCount = ar.length; out.arNames = Object.keys(byName).sort(); out.badLink = badLink; out.noUrl = noUrl; out.fbCount = fbCount;
  // 원래 KBO 사진만 있던 카드가 액션 사진으로 바뀌었고, 오리지널이 폴백으로 보존됐는지 (류현진)
  var ryu = D.cards.filter(function(c){ return c.name === '류현진' && c.role === 'P'; })[0];
  out.ryu = { photo: ryu.photo, fb: ryu.photoFallback, pt: ryu.photoType };
  // 다른 동명이인(김광현 1994 두산 DH, role B)은 바뀌지 않아야 함
  var fakeKim = D.cards.filter(function(c){ return c.name === '김광현' && c.role === 'B'; })[0];
  out.kimB = fakeKim ? fakeKim.photoType : 'none';
  // 카드 HTML: data-fb + __kboPhotoErr
  var h = KBOLegend.photoImgHtml(ryu.photo, ryu.photoFallback, ryu.name, true);
  out.imgHtml = h;
  // 2단계 폴백 동작
  var calls = [];
  var fakeImg = { attrs: { 'data-fb': ryu.photoFallback }, getAttribute: function(k){ return this.attrs[k] != null ? this.attrs[k] : null; },
    removeAttribute: function(k){ delete this.attrs[k]; }, setAttribute: function(k, v){ this.attrs[k] = v; },
    parentNode: { parentNode: { classList: { add: function(c){ calls.push(c); } } }, removeChild: function(){} } };
  __kboPhotoErr(fakeImg); var firstSrc = fakeImg.attrs.src; var fbLeft = fakeImg.getAttribute('data-fb');
  __kboPhotoErr(fakeImg); var secondClass = calls[0];
  out.fbTest = { firstSrc: firstSrc, fbLeft: fbLeft, secondClass: secondClass };
  // 카드 모달(도감 상세)에 액션 사진 크레딧/폴백 표기
  KBOLegend.showDexCard(ryu.uid);
  out.dexModal = document.getElementById('modalBody').innerHTML;
  __click('modal-close');
  return out;
})()""")
check('nameLenCls: 2→len-2 · 3→len-3 · 4→len-4 · 5→len-5 · 6+→len-6', r['len'] == {'해커': 'len-2', '구자욱': 'len-3', '카스트로': 'len-4', '에르난데스': 'len-5', '가나다라마바': 'len-6'}, r['len'])
check('winLoseCls: 5:3 win · 3:5 lose · 4:4 draw', r['wl'] == {'homeWin': 'win', 'awayWin': 'lose', 'draw': 'draw'}, r['wl'])
check('액션 사진 적용 카드: 7명 · photo==URL · KBO 폴백 보존', r['arCount'] > 0 and len(r['arNames']) == 7 and r['badLink'] == 0 and r['noUrl'] == 0 and r['fbCount'] > 0, (r['arCount'], r['arNames'], r['badLink'], r['noUrl'], r['fbCount']))
check('류현진 카드: Wikimedia 액션 사진 + photoFallback=KBO 공식 사진', 'upload.wikimedia.org' in r['ryu']['photo'] and 'KBO_IMAGE' in (r['ryu']['fb'] or '') and r['ryu']['pt'] == 'action-real', r['ryu'])
check('동명이인(김광현 1994 두산 타자 role B)은 액션 사진 미적용', r['kimB'] != 'action-real', r['kimB'])
check('사진 <img>: data-fb + onerror="__kboPhotoErr(this)"', 'data-fb="http' in r['imgHtml'] and 'onerror="__kboPhotoErr(this)"' in r['imgHtml'], r['imgHtml'][:120])
check('__kboPhotoErr: 1차 실패 → KBO 공식 사진으로 교체, 2차 실패 → noimg', r['fbTest']['firstSrc'] == r['ryu']['fb'] and r['fbTest']['fbLeft'] is None and r['fbTest']['secondClass'] == 'noimg', r['fbTest'])
check('도감 상세: 실제 활동 사진 표기 + Commons 크레딧', '실제 활동 사진' in r['dexModal'] and 'Wikimedia Commons' in r['dexModal'] and 'LICENSE' not in r['dexModal'])

# --- B. 결과 모달 승패 색: 홈 승 / 원정 승(버그 케이스) / 무승부 ---
r = j(ctx, """(function(){
  var D = KBOLegend.data();
  var base = KBOLegend.sim('kt', 'lg');
  var out = {};
  function run(hs, as, winnerId, draw){
    var s = {}; for (var k in base) s[k] = base[k];
    s.hs = hs; s.as = as; s.winnerId = winnerId; s.draw = draw;
    KBOLegend.showResultModal(s, null);
    var h = document.getElementById('modalBody').innerHTML;
    var m = h.match(/<div class="rh-score">(.*?)<\\/div>/);
    return m ? m[1] : h.slice(0, 200);
  }
  out.homeWin = run(6, 2, base.homeId, false);
  out.awayWin = run(2, 6, base.awayId, false);   // 내 팀(kt, 홈) 패배 = 원정 승리 → 예전엔 홈이 골드가 되던 케이스
  out.draw = run(3, 3, null, true);
  __click('modal-close');
  out.homeShort = D.teamById[base.homeId].short; out.awayShort = D.teamById[base.awayId].short;
  return out;
})()""")
hs, as_, aw = r['homeWin'], r['awayWin'], r['awayWin']
ok_home = ('rh-win">' + r['homeShort'] + ' 6<') in hs and ('rh-lose">2 ' + r['awayShort'] + '<') in hs
ok_away = ('rh-lose">' + r['homeShort'] + ' 2<') in aw and ('rh-win">6 ' + r['awayShort'] + '<') in aw
ok_draw = ('rh-draw">' + r['homeShort'] + ' 3<') in r['draw'] and ('rh-draw">3 ' + r['awayShort'] + '<') in r['draw']
check('결과 모달 · 홈 승: 홈 rh-win / 원정 rh-lose', ok_home, hs)
check('결과 모달 · 원정 승: 홈 rh-lose / 원정 rh-win (진 팀 골드 버그 수정)', ok_away, aw)
check('결과 모달 · 무승부: 양 팀 rh-draw', ok_draw, r['draw'])

# --- C. 라이브 스코어보드: 진행 중 공격팀 batting, 종료 후 승리팀만 win ---
r = j(ctx, """(function(){
  function mkSim(awayScore, homeScore, awayWin){
    return {
      homeId: 'kt', awayId: 'lg', homeName: KBOLegend.data().teamById.kt.short, awayName: KBOLegend.data().teamById.lg.short,
      homeFull: 'KT 위즈', awayFull: 'LG 트윈스', homeColor: '#000000', awayColor: '#c30452',
      hs: homeScore, as: awayScore, winnerId: awayWin ? 'lg' : (awayScore === homeScore ? null : 'kt'), draw: awayScore === homeScore,
      lines: { away: [0, awayScore], home: [0, homeScore] },
      box: { home: { name: 'KT', batters: [{ name: '알칸타라', pos: 'SP', ab: 0, bb: 0 }], pitchers: [{ name: '알칸타라', ip: 0 }] },
             away: { name: 'LG', batters: [{ name: '에르난데스', pos: 'RF', ab: 0, bb: 0 }], pitchers: [{ name: '알칸타라', ip: 0 }] } },
      plays: [
        { n: 1, inn: 1, half: 'T', outs: 0, bases: [true, false, false], b: 0, s: 0, away: 0, home: 0, ah: 1, hh: 0, ae: 0, he: 0, type: 'H1', text: '카스트로 안타', batter: '카스트로', pitcher: '알칸타라', moves: [{ from: 'B', to: '1' }] },
        { n: 2, inn: 1, half: 'T', outs: 0, bases: [true, true, false], b: 0, s: 0, away: awayScore, home: homeScore, ah: 2, hh: 0, ae: 0, he: 0, type: 'H1', text: '데이비슨 안타', batter: '데이비슨', pitcher: '알칸타라', moves: [{ from: 'B', to: '1' }, { from: '1', to: '2' }] }
      ],
      mvp: null, totalInn: 2
    };
  }
  var out = {};
  // 1) 원정 승 5:2
  var s1 = mkSim(5, 2, true);
  KBOLegend.live.open(s1, { mode: 'regular', round: 0 });
  out.sb0 = document.getElementById('liveScoreboard').innerHTML;
  out.dia1 = document.getElementById('liveDiamond').innerHTML;
  out.mu1 = document.getElementById('liveMatchup').innerHTML;
  KBOLegend.live.tick(100000); KBOLegend.live.tick(100500); KBOLegend.live.tick(100600);
  out.dia2 = document.getElementById('liveDiamond').innerHTML;
  out.mu2 = document.getElementById('liveMatchup').innerHTML;
  KBOLegend.live.tick(200000);
  out.sbEndAway = document.getElementById('liveScoreboard').innerHTML;
  out.stripEndAway = document.getElementById('liveStrip').innerHTML;
  // 2) 홈 승 2:5
  var s2 = mkSim(2, 5, false);
  KBOLegend.live.open(s2, { mode: 'regular', round: 0 });
  KBOLegend.live.tick(300000); KBOLegend.live.tick(300500); KBOLegend.live.tick(300600); KBOLegend.live.tick(400000);
  out.sbEndHome = document.getElementById('liveScoreboard').innerHTML;
  out.stripEndHome = document.getElementById('liveStrip').innerHTML;
  // 3) 무승부 4:4
  var s3 = mkSim(4, 4, false);
  KBOLegend.live.open(s3, { mode: 'regular', round: 0 });
  KBOLegend.live.tick(500000); KBOLegend.live.tick(500500); KBOLegend.live.tick(500600); KBOLegend.live.tick(600000);
  out.sbEndDraw = document.getElementById('liveScoreboard').innerHTML;
  out.stripEndDraw = document.getElementById('liveStrip').innerHTML;
  __click('modal-close');
  return out;
})()""")

sb0 = r['sb0']
check('진행 중: 공격 팀(1회 초=원정)에 batting 클래스 · 승패 클래스 없음', 'bs-side away batting' in sb0 and 'bs-side home"' in sb0 and ' win' not in sb0.split('bs-bar')[1][:600] and 'batside home batting' not in sb0 and 'bs-side home batting' not in sb0, sb0[:260])
check('주자 이름표 1루: "카스트로" 전체 이름 + len-4 (2글자 "카스" 없음)', 'ld-nm n1 len-4">카스트로<' in r['dia1'] and '>카스<' not in r['dia1'], r['dia1'])
check('2루 주자 "카스트로" · 1루 "데이비슨" 전체 이름 + len-4', 'ld-nm n2 len-4">카스트로<' in r['dia2'] and 'ld-nm n1 len-4">데이비슨<' in r['dia2'], r['dia2'])
check('매치업 스트립 투수/타자 전체 이름 + len-4 (알칸타라·데이비슨)', 'mu-name len-4">알칸타라<' in r['mu2'] and 'mu-name len-4">데이비슨<' in r['mu2'], r['mu2'][:240])
ae = r['sbEndAway']
check('종료(원정 승): away win · home lose · bs-final · home win 없음', 'bs-side away win' in ae and 'bs-side home lose' in ae and 'bs-final' in ae and 'bs-side home win' not in ae and 'batting' not in ae, ae[:300])
sa = r['stripEndAway']
check('종료 라인스코어(원정 승): ls-away win · ls-home lose', 'ls-away win' in sa and 'ls-home lose' in sa and 'ls-home win' not in sa, sa[:300])
he = r['sbEndHome']
check('종료(홈 승): home win · away lose', 'bs-side home win' in he and 'bs-side away lose' in he and 'bs-side away win' not in he, he[:300])
check('종료 라인스코어(홈 승): ls-home win · ls-away lose', 'ls-home win' in r['stripEndHome'] and 'ls-away lose' in r['stripEndHome'], r['stripEndHome'][:300])
de = r['sbEndDraw']
check('종료(무승부): 양 팀 draw · win/lose 없음', 'bs-side away draw' in de and 'bs-side home draw' in de and ' win' not in de and ' lose' not in de, de[:300])
check('종료 라인스코어(무승부): 양 행 draw', 'ls-away draw' in r['stripEndDraw'] and 'ls-home draw' in r['stripEndDraw'], r['stripEndDraw'][:300])

print('--- v1.2.2 checks: %d/%d passed ---' % (sum(1 for x in results if x[1]), len(results)))
sys.exit(0 if all(x[1] for x in results) else 1)
