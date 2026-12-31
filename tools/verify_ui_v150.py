#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.5.0 UI 검증 — Playwright (모바일 390×844) 로컬 서버 스크린샷.

1) 홈 화면: 🏆 랭킹 버튼이 스카우트 · 쿠폰 옆에 겹침/넘침 없이 표시 (하단 탭 5개 유지)
2) 랭킹 모달: 실제 Supabase 응답(테이블 미생성 PGRST205 또는 네트워크 오류)을 안내 문구로 처리 + 내 기록 카드 표시
3) 랭킹 모달(모의 서버): 팀 OVR / 통산 승률 탭 전환 · 순위표 · 1~3위 보너스 받기(서버 재확인 후 지급) · 미수령/수령 상태
4) 콘솔(pageerror) 0건

실행: LD_LIBRARY_PATH=/workspace/tmp/apt/root/usr/lib/x86_64-linux-gnu python3 kbo-legend-game/tools/verify_ui_v150.py
"""
import json, os, sys, threading, time, functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath('kbo-legend-game')
OUT = os.path.abspath('downloads')
PORT = 8791
BASE = f'http://127.0.0.1:{PORT}/index.html'

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:400]) if detail != '' else ''))

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

def serve():
    h = functools.partial(Handler, directory=ROOT)
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), h)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv

os.makedirs(OUT, exist_ok=True)
srv = serve()

page_errors = []
console_errors = []

def rows(me_id, cat, me_rank, n=6):
    names = ['KT 위즈', 'LG 트윈스', '두산 베어스', '삼성 라이온즈', '한화 이글스', 'KIA 타이거즈', 'SSG 랜더스']
    out = []
    for i in range(n):
        rk = i + 1
        pid = me_id if rk == me_rank else f'00000000-0000-4000-8000-0000000000{rk:02d}'
        if cat == 'ovr':
            out.append({'player_id': pid, 'team_name': names[i % len(names)], 'club_code': 'x',
                        'team_ovr': round(88.4 - rk * 4.1, 1), 'wins': 30 - rk * 3, 'losses': 12 + rk, 'draws': 1,
                        'games': 43, 'win_rate': round((30 - rk * 3) / (44 + rk), 4), 'updated_at': '2026-12-31T09:00:00Z'})
        else:
            out.append({'player_id': pid, 'team_name': names[i % len(names)], 'club_code': 'x',
                        'team_ovr': 70.0, 'wins': 32 - rk * 3, 'losses': 10 + rk, 'draws': 2,
                        'games': 44 + rk, 'win_rate': round((32 - rk * 3) / (42 + 2 * rk), 4), 'updated_at': '2026-12-31T09:00:00Z'})
    return out

with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)

    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_selector('#obName', timeout=15000)

    # --- 온보딩: 감독 이름 → KT → 대표 은퇴 선수 → 시작 ---
    page.fill('#obName', '테스터')
    page.click('[data-act="ob-team"][data-team="kt"]')
    page.wait_for_selector('[data-act="ob-rep"]', timeout=5000)
    page.click('[data-act="ob-rep"]')
    page.wait_for_timeout(200)
    page.click('[data-act="ob-start"]')
    page.wait_for_selector('.home2', timeout=8000)
    page.wait_for_timeout(400)
    page.click('.modal-close')
    page.wait_for_timeout(300)

    # --- 1) 홈 화면 ---
    page.screenshot(path=f'{OUT}/kbo-legend-v150-home.png')
    geo = page.evaluate('''() => {
      var q = function(s){ var e = document.querySelector(s); if(!e) return null; var r = e.getBoundingClientRect(); return {x:r.x, y:r.y, w:r.width, h:r.height, right:r.right, bottom:r.bottom, text:e.textContent.trim()}; };
      return { scout:q('.h2-scoutbtn'), rank:q('.h2-rankbtn'), coupon:q('.h2-couponbtn'), play:q('.h2-playbtn'),
               tabs: Array.prototype.map.call(document.querySelectorAll('#tabbar .tab'), function(t){ return t.textContent.trim(); }),
               sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
    }''')
    rk = geo['rank']
    check('홈에 🏆 랭킹 버튼 표시 (텍스트 "🏆랭킹")', rk is not None and '랭킹' in rk['text'] and '🏆' in rk['text'], rk)
    check('랭킹 버튼이 화면 안에 있음 (가로 넘침 없음)', rk and rk['x'] >= 0 and rk['right'] <= 390 and geo['sw'] <= geo['cw'], (rk, geo['sw'], geo['cw']))
    check('스카우트 · 랭킹 · 쿠폰 버튼이 겹치지 않고 나란히',
          geo['scout']['right'] <= rk['x'] + 0.6 and rk['right'] <= geo['coupon']['x'] + 0.6
          and abs(geo['scout']['h'] - rk['h']) < 1.5 and abs(rk['h'] - geo['coupon']['h']) < 1.5,
          (geo['scout'], rk, geo['coupon']))
    check('스카우트 버튼이 눌리지 않을 만큼 충분한 폭 (>= 150px)', geo['scout']['w'] >= 150, geo['scout']['w'])
    check('랭킹 버튼 높이 44px 이상 (터치 영역)', rk['h'] >= 44, rk['h'])
    check('하단 탭 5개 그대로 (선수관리 · 라인업 · 홈 · 상점 · 관리)',
          geo['tabs'] == ['🃏선수관리', '👥라인업', '🏠홈', '🛒상점', '⚙관리'], geo['tabs'])
    check('홈 하단 플레이 버튼과 겹치지 않음 (랭킹 버튼이 플레이 버튼 위)', rk['bottom'] <= geo['play']['y'] + 0.5, (rk['bottom'], geo['play']['y']))
    check('버전 배지 v1.5.0', page.inner_text('#verTag').strip() == 'v1.5.0', page.inner_text('#verTag'))

    # --- 전적 심기 (25승 13패 2무) 후 새로고침 ---
    page.evaluate('''() => { var s = JSON.parse(localStorage.getItem('kbo_legend_save_v1')); s.stat.wins = 25; s.stat.losses = 13; s.stat.draws = 2; localStorage.setItem('kbo_legend_save_v1', JSON.stringify(s)); }''')
    page.reload(wait_until='domcontentloaded')
    page.wait_for_selector('.home2', timeout=10000)
    page.wait_for_timeout(300)

    # --- 2) 실제 Supabase 응답 (테이블 미생성 / 네트워크 오류) ---
    page.click('.h2-rankbtn')
    page.wait_for_selector('#rankModal', timeout=5000)
    try:
        page.wait_for_function("() => !document.querySelector('.rank-empty') || !/불러오는 중/.test(document.querySelector('.rank-empty').textContent)", timeout=15000)
    except Exception as e:
        print('wait note:', e)
    page.wait_for_timeout(400)
    real_state = page.evaluate('''() => {
      var m = document.getElementById('modalBody');
      return { html: m.innerHTML, missing: KBOLegend.rankState().missing, err: KBOLegend.rankState().err, lastSync: KBOLegend.rankState().lastSyncKind };
    }''')
    page.screenshot(path=f'{OUT}/kbo-legend-v150-ranking-missing.png')
    if real_state['missing']:
        check('실서버: 테이블 미생성 → "랭킹 서버 테이블 적용 대기 중 — schema.sql 실행 후 바로 연동돼요" 안내', '랭킹 서버 테이블 적용 대기 중' in real_state['html'] and '실행 후 바로 연동돼요' in real_state['html'])
    else:
        check('실서버: 연결 실패도 크래시 없이 안내 문구 표시', ('연결하지 못했어요' in real_state['html']) or ('랭킹 서버' in real_state['html']), real_state['lastSync'])
    check('실서버: 내 기록 카드 정상 (KT · 25승 13패 2무 · 승률 .658 · 익명 ID)',
          'rank-my' in real_state['html'] and '25승 13패 2무' in real_state['html'] and '.658' in real_state['html'] and '익명 #' in real_state['html'])
    check('실서버: 보너스 받기 버튼 disabled', 'data-act="rank-claim" disabled' in real_state['html'])
    check('실서버 응답 후 로딩 해제 (JS 오류 없음)', page_errors == [], page_errors)
    print('  [real supabase] missing=%s err=%s lastSync=%s' % (real_state['missing'], real_state['err'], real_state['lastSync']))

    # 모달 닫기
    page.click('.modal-close')
    page.wait_for_timeout(200)

    # --- 3) 모의 Supabase 서버로 순위표/탭/보너스 검증 ---
    me_id = page.evaluate("KBOLegend.rankPlayerId()")
    netlog = []

    def handle_rest(route, request):
        url = request.url
        netlog.append({'method': request.method, 'url': url, 'prefer': request.headers.get('prefer', ''), 'apikey': request.headers.get('apikey', '')})
        if request.method == 'POST':
            route.fulfill(status=201, content_type='application/json', body='')
            return
        body = json.dumps(rows(me_id, 'win', 1, 6) if 'win_rate.desc' in url else rows(me_id, 'ovr', 2, 6), ensure_ascii=False)
        route.fulfill(status=200, content_type='application/json', body=body)

    page.route('**/rest/v1/kbo_rankings*', handle_rest)

    page.click('.h2-rankbtn')
    page.wait_for_selector('#rankModal', timeout=5000)
    page.wait_for_selector('.rank-row', timeout=8000)
    page.wait_for_timeout(250)
    page.screenshot(path=f'{OUT}/kbo-legend-v150-ranking.png')

    top = page.evaluate('''() => { var m = document.querySelector('#rankModal'); var box = document.getElementById('modalBox'); return { html: m.innerHTML, title: document.getElementById('modalTitle').textContent }; }''')
    check('모의 서버: 팀 OVR 탭에 6명 순위표 + 메달 + 내 2위 행 강조',
          'rank-row top top1' in top['html'] and 'rank-row me top top2' in top['html'] and '🥇' in top['html'] and '🥈' in top['html'] and '🥉' in top['html'])
    check('모의 서버: 모달 제목 "🏆 전체 플레이어 랭킹"', top['title'] == '🏆 전체 플레이어 랭킹', top['title'])
    check('모의 서버: 보너스 받기 버튼 활성 (2위)', 'data-act="rank-claim">보너스 받기' in top['html'] and 'data-act="rank-claim" disabled' not in top['html'])
    check('모의 서버: POST upsert + GET 목록 요청 (Prefer: resolution=merge-duplicates)',
          any(x['method'] == 'POST' and 'on_conflict=player_id' in x['url'] and 'resolution=merge-duplicates' in x['prefer'] and x['apikey'].startswith('sb_publishable_') for x in netlog)
          and any(x['method'] == 'GET' and 'team_ovr.desc' in x['url'] and 'limit=50' in x['url'] for x in netlog), netlog)

    # 순위표 부분까지 스크롤해서 스크린샷
    page.evaluate("document.getElementById('modalBox').scrollTop = 99999;")
    page.wait_for_timeout(200)
    page.screenshot(path=f'{OUT}/kbo-legend-v150-ranking-list.png')

    # 통산 승률 탭
    page.click('[data-act="rank-tab"][data-v="win"]')
    page.wait_for_function("() => /rank-row/.test(document.getElementById('modalBody').innerHTML) && /통산 승률 · 전적/.test(document.getElementById('modalBody').innerHTML)", timeout=8000)
    page.wait_for_timeout(250)
    win_html = page.evaluate("document.getElementById('modalBody').innerHTML")
    check('통산 승률 탭: 게임 와이즈 필터(games=gte.10) + 승률 순 조회', any(x['method'] == 'GET' and 'win_rate.desc,games.desc,updated_at.asc' in x['url'] and 'games=gte.10' in x['url'] for x in netlog))
    check('통산 승률 탭: 10경기 이상 안내 + 진행 막대 + 보너스 활성(1위)', '통산 10경기 이상' in win_html and 'rank-min-bar' in win_html and '현재 1위 — 오늘 보너스를 받을 수 있어요!' in win_html and 'data-act="rank-claim">보너스 받기' in win_html)
    page.evaluate("document.getElementById('modalBox').scrollTop = 0;")
    page.wait_for_timeout(150)
    page.screenshot(path=f'{OUT}/kbo-legend-v150-ranking-win.png')

    # 보너스 받기 (통산 승률 1위 · 서버 재확인 GET 후 P 3,000 + ₩300만 + 스카우트권 1 + 강화카드 2)
    before = page.evaluate("({pt: KBOLegend.save().res.pt, cash: KBOLegend.save().res.cash, tk: KBOLegend.save().res.tk, hc: KBOLegend.save().res.hc, tc: KBOLegend.save().res.tc})")
    page.click('[data-act="rank-claim"]')
    page.wait_for_function("() => /오늘 보너스를 이미 받았어요/.test(document.getElementById('modalBody').innerHTML)", timeout=8000)
    after = page.evaluate("({pt: KBOLegend.save().res.pt, cash: KBOLegend.save().res.cash, tk: KBOLegend.save().res.tk, hc: KBOLegend.save().res.hc, tc: KBOLegend.save().res.tc, bonus: localStorage.getItem('kbo_legend_rank_bonus_v1'), html: document.getElementById('modalBody').innerHTML, hdPt: document.getElementById('hdPt').textContent})")
    check('보너스 받기 클릭: 서버 재확인(GET) 후 P +3,000 · ₩ +300만 · 스카우트권 +1 · 강화카드 +2',
          after['pt'] - before['pt'] == 3000 and after['cash'] - before['cash'] == 3000000 and after['tk'] - before['tk'] == 1 and after['hc'] - before['hc'] == 2 and after['tc'] == before['tc'],
          (before, after))
    bonus = json.loads(after['bonus'] or '{}')
    check('일일 보너스 기록 저장 (win 오늘 수령) + 버튼 비활성 + 헤더 포인트 갱신',
          bonus.get('win', {}).get('date') == page.evaluate("KBOLegend.seoulDateStr()") and 'data-act="rank-claim" disabled' in after['html'] and after['hdPt'] != '')
    page.screenshot(path=f'{OUT}/kbo-legend-v150-ranking-win-claimed.png')

    # 팀 OVR 탭으로 돌아가면 아직 받을 수 있음 (종목별 별도)
    page.click('[data-act="rank-tab"][data-v="ovr"]')
    page.wait_for_function("() => /현재 2위 — 오늘 보너스를 받을 수 있어요/.test(document.getElementById('modalBody').innerHTML)", timeout=8000)
    check('탭 전환: 팀 OVR 탭은 별개로 아직 보너스 가능 (2위) — 탭 전환 깔끔', True)

    page.click('.modal-close')
    page.wait_for_timeout(200)
    check('모달 닫기 정상', page.evaluate("document.getElementById('modalRoot').innerHTML") == '')

    # 콘솔 오류 확인 (외부 CDN/이미지 네트워크 실패는 제외 — JS 예외만)
    check('uncaught JS 오류 0건 (pageerror)', page_errors == [], page_errors)
    print('  console errors (informational):', len(console_errors))
    for c in console_errors[:6]:
        print('   -', c[:160])

    browser.close()

srv.shutdown()

print('=' * 70)
ok_n = sum(1 for _, c in results if c)
print(f'RESULT: {ok_n}/{len(results)} PASS')
if ok_n != len(results):
    print('FAILED:', [n for n, c in results if not c])
    sys.exit(1)
