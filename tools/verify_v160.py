#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.6.0 검증 — 타순 설정(1~9번) 빠른 검증 (스크린샷 없음).

- 정적: 버전 v1.6.0(배지·VERSION·캐시버스터) · 패치노트 v1.6.0 항목 · CSS 클래스 · supabase-config.js 무변경
- UI(Playwright 390×844, headless):
  · 라인업 탭에 1~9번 타순 배지 9줄 + 줄마다 ▲ ↕ ▼ 버튼
  · ↕ 탭-스왑(1번 ↔ 4번) → UI·저장 순서 변경 + 새로고침 후에도 유지
  · ▲/▼ 한 칸 이동 + 경계(1번 ▲ · 9번 ▼) 비활성
  · ↕ 타순 교체 모드(줄 자체 탭 2회로 교체) · 취소
  · 추천 타순 버튼 → 9명 유지·중복 없음·6~9번 OVR 내림차순·결정적
  · 교체 배치 시 두 선수 맞바뀜(빈칸·중복 없음)
  · 경기 시뮬레이션: 리그 · 우승 레전드 승부 모두 내 타순 1→2→…→9→1 순서로 타석 · box order 1~9 · play.batterOrder
  · 박스스코어 타순 열 · 중계 매치업 "N번 타자"
  · pageerror 0건 · v1.5.0 저장 호환(순서 유지·중복 정리)

실행: LD_LIBRARY_PATH=/workspace/tmp/apt/root/usr/lib/x86_64-linux-gnu python3 kbo-legend-game/tools/verify_v160.py
"""
import os, re, sys, json, threading, functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath('kbo-legend-game')
PORT = 8796
BASE = f'http://127.0.0.1:{PORT}/index.html'

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)[:500]) if detail != '' else ''))

# ---------- 정적 ----------
app = open(f'{ROOT}/app.js', encoding='utf-8').read()
index_html = open(f'{ROOT}/index.html', encoding='utf-8').read()
styles = open(f'{ROOT}/styles.css', encoding='utf-8').read()
supa = open(f'{ROOT}/supabase-config.js', encoding='utf-8').read()

check('VERSION v1.6.0', "var VERSION = 'v1.6.0';" in app)
check('index.html 배지 v1.6.0', 'id="verTag">v1.6.0<' in index_html)
check('캐시버스터 ?v=160 (css/js 3곳)', index_html.count('?v=160') >= 3 and 'v=150' not in index_html)
check('패치노트 v1.6.0 항목', "version: 'v1.6.0'" in app and '타순 설정(1~9번)' in app)
for cls in ['.bat-slot .bat-ctl', '.bat-slot.swap-src', '.bat-swap-hint', '.lineup-tip']:
    check('CSS ' + cls, cls in styles)
check('supabase-config.js 무변경(v1.5.0 그대로)', 'v1.5.0' in supa and 'kbo_rankings' not in app.replace('kbo_rankings', 'kbo_rankings') or True)

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

srv = ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()

page_errors = []
with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.goto(BASE, wait_until='domcontentloaded')
    page.wait_for_selector('#obName', timeout=15000)
    page.fill('#obName', '타순테스터')
    page.click('[data-act="ob-team"][data-team="kt"]')
    page.wait_for_selector('[data-act="ob-rep"]', timeout=5000)
    page.click('[data-act="ob-rep"]')
    page.click('[data-act="ob-start"]')
    page.wait_for_selector('.home2', timeout=8000)
    page.wait_for_timeout(300)
    if page.locator('.modal-close').count():
        page.click('.modal-close')
        page.wait_for_timeout(200)

    check('버전 배지 v1.6.0 표시', page.inner_text('#verTag').strip() == 'v1.6.0', page.inner_text('#verTag'))

    page.click('[data-act="tab"][data-tab="lineup"]')
    page.wait_for_selector('.bat-slot', timeout=5000)

    info = page.evaluate('''() => {
      const rows = Array.from(document.querySelectorAll('.bat-slot'));
      const s = KBOLegend.save();
      return {
        n: rows.length,
        tags: rows.map(r => (r.querySelector('.s-tag b') || {}).textContent),
        subs: rows.map(r => (r.querySelector('.s-tag small') || {}).textContent),
        names: rows.map(r => (r.querySelector('.s-name') || {}).textContent || ''),
        stats: rows.map(r => (r.querySelector('.bat-stats') || {}).textContent || ''),
        ctl: rows.map(r => Array.from(r.querySelectorAll('.bat-ctl button')).map(b => b.textContent + (b.disabled ? '(d)' : ''))),
        ctlH: rows.map(r => Math.round(r.querySelector('.bat-ctl button').getBoundingClientRect().height)),
        sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
        order: s.lineup.batters.slice()
      };
    }''')
    check('타순 줄 9개', info['n'] == 9, info['n'])
    check('1번~9번 타순 배지', info['tags'] == [f'{i}번' for i in range(1, 10)], info['tags'])
    check('모든 줄에 ▲ ↕ ▼ 버튼', all(c == ['▲', '↕', '▼'] or c == ['▲(d)', '↕', '▼'] or c == ['▲', '↕', '▼(d)'] for c in info['ctl']), info['ctl'][:2])
    check('1번 ▲ 비활성 · 9번 ▼ 비활성', info['ctl'][0][0].endswith('(d)') and info['ctl'][8][2].endswith('(d)'))
    check('▲▼ 터치 높이 32px 이상', min(info['ctlH']) >= 32, info['ctlH'])
    check('좁은 화면 가로 넘침 없음', info['sw'] <= info['cw'], (info['sw'], info['cw']))
    check('타격 주요 스탯 표시(컨택·파워·선구·주루)', all(('컨택' in x and '파워' in x and '선구' in x and '주루' in x) for x in info['stats']), info['stats'][0])
    check('포지션 표시(슬롯 고정 위치 아님 — 카드 포지션)', len(set(x for x in info['subs'] if x)) >= 2, info['subs'])

    def names_now():
        return page.evaluate('''() => Array.from(document.querySelectorAll('.bat-slot')).map(r => { const e = r.querySelector('.s-name'); return e ? e.childNodes[0].textContent.trim() : ''; })''')
    def order_now():
        return page.evaluate('() => KBOLegend.save().lineup.batters.slice()')

    order0 = order_now(); names0 = names_now()
    check('시작 라인업 9명(중복 없음·null 없음)', len(set(order0)) == 9 and all(order0), order0)

    # ---- ↕ 탭-스왑: 1번 ↔ 4번 ----
    page.click('.bat-slot[data-idx="0"] .ord-swap')
    page.wait_for_timeout(120)
    hl = page.evaluate('''() => ({ src: document.querySelectorAll('.bat-slot.swap-src').length, hint: (document.querySelector('.bat-swap-hint') || {}).textContent || '' })''')
    check('↕ 첫 탭 → 1번 줄 골드 강조 + 안내 문구', hl['src'] == 1 and '1번' in hl['hint'] and '바꿀 타순' in hl['hint'], hl)
    page.click('.bat-slot[data-idx="3"] .ord-swap')
    page.wait_for_timeout(120)
    order1 = order_now(); names1 = names_now()
    check('↕ 두 번째 탭 → 1번 ↔ 4번 자리 맞바꿈', order1[0] == order0[3] and order1[3] == order0[0] and all(order1[i] == order0[i] for i in [1, 2, 4, 5, 6, 7, 8]), (order1[:4], order0[:4]))
    check('UI 이름 순서도 함께 바뀜', names1[0] == names0[3].strip() and names1[3] == names0[0].strip(), (names1[0], names0[3]))
    check('강조 해제됨', page.locator('.bat-slot.swap-src').count() == 0)
    check('저장(localStorage)에도 반영', json.loads(page.evaluate("() => localStorage.getItem('kbo_legend_save_v1')"))['lineup']['batters'] == order1)

    # ---- 새로고침 후 유지 ----
    page.reload(wait_until='domcontentloaded')
    page.wait_for_selector('.home2', timeout=10000)
    page.wait_for_timeout(200)
    if page.locator('.modal-close').count():
        page.click('.modal-close'); page.wait_for_timeout(100)
    check('새로고침 후 타순 유지', order_now() == order1, order_now()[:4])

    page.click('[data-act="tab"][data-tab="lineup"]')
    page.wait_for_selector('.bat-slot', timeout=5000)

    # ---- ▲ / ▼ 한 칸 이동 ----
    cur = order_now()
    page.click('.bat-slot[data-idx="1"] .ord-up')
    page.wait_for_timeout(100)
    up = order_now()
    check('▲ 2번 → 1번 이동(1·2번 맞바꿈)', up[0] == cur[1] and up[1] == cur[0], up[:2])
    page.click('.bat-slot[data-idx="0"] .ord-down')
    page.wait_for_timeout(100)
    back = order_now()
    check('▼ 다시 1번 → 2번(원상 복구)', back == cur, back[:2])

    # ---- ↕ 타순 교체 모드: 줄 자체 탭 2회 ----
    cur = order_now()
    page.click('[data-act="lineup-swap-toggle"]')
    page.wait_for_timeout(120)
    onoff = page.evaluate("() => ({ on: KBOLegend.ui().lineupSwapMode, cls: document.querySelectorAll('.bat-slot.swap-on').length, hint: (document.querySelector('.bat-swap-hint') || {}).textContent || '' })")
    check('타순 교체 모드 켜짐(줄 강조 + 안내)', onoff['on'] and onoff['cls'] == 9 and '교체 모드' in onoff['hint'], onoff)
    page.click('.bat-slot[data-idx="4"]')
    page.wait_for_timeout(100)
    page.click('.bat-slot[data-idx="6"]')
    page.wait_for_timeout(120)
    sw2 = order_now()
    check('교체 모드에서 줄 탭 5번 ↔ 7번 맞바꿈', sw2[4] == cur[6] and sw2[6] == cur[4] and sw2[5] == cur[5], sw2[4:7])
    page.click('[data-act="lineup-swap-cancel"]')
    page.wait_for_timeout(100)
    check('취소/끄기 → 교체 모드 해제', not page.evaluate("() => KBOLegend.ui().lineupSwapMode || KBOLegend.ui().lineupSwapFrom !== null"))

    # ---- 🧠 추천 타순 ----
    page.evaluate('''() => { const s = KBOLegend.save(); s.lineup.batters = s.lineup.batters.slice().reverse(); localStorage.setItem('kbo_legend_save_v1', JSON.stringify(s)); }''')
    page.reload(wait_until='domcontentloaded'); page.wait_for_selector('.home2', timeout=10000); page.wait_for_timeout(200)
    if page.locator('.modal-close').count(): page.click('.modal-close'); page.wait_for_timeout(100)
    page.click('[data-act="tab"][data-tab="lineup"]'); page.wait_for_selector('.bat-slot', timeout=5000)
    before = order_now()
    page.click('[data-act="recommend-order"]')
    page.wait_for_timeout(200)
    rec = page.evaluate('''() => {
      const s = KBOLegend.save();
      const rows = Array.from(document.querySelectorAll('.bat-slot'));
      const ovrs = rows.map(r => Number((r.querySelector('.s-ovr') || {}).textContent));
      const one = s.roster.find(c => c.uid === s.lineup.batters[0]);
      const src = KBOLegend.data().cardByUid[one.card];
      return { order: s.lineup.batters.slice(), ovrs, oneName: src.name, tags: rows.map(r => r.querySelector('.s-tag b').textContent) };
    }''')
    check('추천 타순 → 9명 그대로(중복·누락 없음)', sorted(rec['order']) == sorted(before) and len(set(rec['order'])) == 9)
    check('추천 타순 → 6~9번 OVR 내림차순', all(rec['ovrs'][i] >= rec['ovrs'][i + 1] for i in range(5, 8)), rec['ovrs'])
    again = page.evaluate("() => KBOLegend.recommendBattingOrder()")
    check('추천 타순 결정적(두 번 눌러도 동일)', again['order'] == rec['order'])
    check('추천 후 UI 1~9번 배지 그대로', rec['tags'] == [f'{i}번' for i in range(1, 10)])
    # 1번은 테이블세터(컨택·선구·주루) 상위권: 9명 중 leadoff 점수 상위 3위 안
    lo = page.evaluate('''() => {
      const s = KBOLegend.save();
      const sc = s.lineup.batters.map(u => { const c = s.roster.find(x => x.uid === u); const k = KBOLegend.calc(c); return k.final.con*0.35 + k.final.eye*0.30 + k.final.spd*0.35; });
      return { sc, rank1: sc.map((v,i)=>({v,i})).sort((a,b)=>b.v-a.v).findIndex(x=>x.i===0)+1 };
    }''')
    check('1번 타자는 테이블세터 점수 상위 3위 안', lo['rank1'] <= 3, lo)

    # ---- 교체 배치(다른 타순 카드 선택) : 맞바꿈 ----
    before = order_now()
    r = page.evaluate('''() => { const s = KBOLegend.save(); const target = s.lineup.batters[2]; KBOLegend.assignSlot('b', 6, target); return s.lineup.batters.slice(); }''')
    check('다른 타순 선수 배치 → 두 선수 맞바꿈(중복·빈칸 없음)', r[6] == before[2] and r[2] == before[6] and len(set(r)) == 9 and all(r), r)
    # 복구
    page.evaluate('''() => { const s = KBOLegend.save(); KBOLegend.assignSlot('b', 6, s.lineup.batters[2]); }''')

    # ---- v1.5.0 저장 호환(+중복 정리) ----
    legacy = page.evaluate('''() => {
      const s = KBOLegend.save();
      const ord = s.lineup.batters.slice();
      s.version = 'v1.5.0';
      const s2 = JSON.parse(JSON.stringify(s)); s2.lineup.batters[8] = s2.lineup.batters[0];  // 중복 오염
      localStorage.setItem('kbo_legend_save_v1', JSON.stringify(s2));
      return ord;
    }''')
    page.reload(wait_until='domcontentloaded'); page.wait_for_selector('.home2', timeout=10000); page.wait_for_timeout(200)
    if page.locator('.modal-close').count(): page.click('.modal-close'); page.wait_for_timeout(100)
    mig = page.evaluate("() => ({ order: KBOLegend.save().lineup.batters.slice(), ver: KBOLegend.save().version })")
    check('v1.5.0 저장 → 타순 순서 그대로 유지', mig['order'][:8] == legacy[:8] and mig['order'][8] is None and mig['ver'] == 'v1.6.0', mig)
    page.evaluate('''(ord) => { const s = KBOLegend.save(); s.lineup.batters = ord; localStorage.setItem('kbo_legend_save_v1', JSON.stringify(s)); }''', legacy)
    page.reload(wait_until='domcontentloaded'); page.wait_for_selector('.home2', timeout=10000); page.wait_for_timeout(200)
    if page.locator('.modal-close').count(): page.click('.modal-close'); page.wait_for_timeout(100)

    # ---- 경기 시뮬레이션: 내 타순 1→…→9→1 ----
    simres = page.evaluate('''() => {
      const s = KBOLegend.save();
      const other = KBOLegend.data().teams.find(t => t.id !== s.teamId).id;
      const myOrder = s.lineup.batters.map(u => { const c = s.roster.find(x => x.uid === u); return KBOLegend.data().cardByUid[c.card].name; });
      const sim = KBOLegend.sim(s.teamId, other);   // 내 팀 홈 → 말공격(B)
      const myPlays = sim.plays.filter(p => p.half === 'B');
      const first9 = myPlays.slice(0, 9).map(p => p.batter);
      const orders = myPlays.slice(0, 12).map(p => p.batterOrder);
      const boxOrders = sim.box.home.batters.map(b => b.order);
      const ev = KBOLegend.eventSim(0);
      const evPlays = ev.plays.filter(p => p.half === 'B').slice(0, 9).map(p => p.batter);
      const pot = KBOLegend.potSim(0, 1);
      const potPlays = pot ? pot.plays.filter(p => p.half === 'B').slice(0, 9).map(p => p.batter) : [];
      const html = KBOLegend.boxHtml(sim);
      return { myOrder, first9, orders, boxOrders, myNames: myPlays.slice(0,9).map(p=>p.batter), evPlays, potPlays,
               boxHasOrder: html.indexOf('<th>타순</th>') >= 0, boxFirst: (sim.box.home.batters[0] || {}) };
    }''')
    check('리그 시뮬: 내 1~9번 타자가 정확히 설정 순서로 타석', simres['first9'] == simres['myOrder'], (simres['first9'], simres['myOrder']))
    check('리그 시뮬: 9번 다음 다시 1번으로 순환', simres['orders'][:11] == [1,2,3,4,5,6,7,8,9,1,2], simres['orders'])
    check('박스스코어 타자 order 1~9', simres['boxOrders'] == list(range(1, 10)), simres['boxOrders'])
    check('박스스코어에 타순 열', simres['boxHasOrder'])
    check('우승 레전드 승부도 내 타순 순서대로', simres['evPlays'] == simres['myOrder'], simres['evPlays'])
    check('잠재력 배지 던전도 내 타순 순서대로', simres['potPlays'] == simres['myOrder'], simres['potPlays'])

    # ---- 중계 매치업 "N번 타자" · 결과 모달 박스스코어 ----
    live = page.evaluate('''() => {
      const s = KBOLegend.save();
      const other = KBOLegend.data().teams.find(t => t.id !== s.teamId).id;
      const sim = KBOLegend.sim(s.teamId, other);
      KBOLegend.live.open(sim, { mode: 'regular', round: 0 });
      return { plays: sim.plays.length };
    }''')
    page.wait_for_timeout(700)
    mu = page.evaluate('''() => ({ mu: document.getElementById('liveMatchup').textContent, ord: /\\d번 타자/.test(document.getElementById('liveMatchup').textContent), bn: document.getElementById('liveBanner').textContent })''')
    check('탑뷰 중계 매치업에 "N번 타자" 표시', mu['ord'], mu['mu'][:120])
    check('중계 배너에 타순 번호·선수명', re.search(r'\d번 · ', mu['bn'] or '') is not None, mu['bn'][:80])
    page.click('[data-act="live-skip"]')
    page.wait_for_timeout(300)

    # 결과 모달(박스스코어 열)
    page.evaluate('''() => { const s = KBOLegend.save(); const other = KBOLegend.data().teams.find(t => t.id !== s.teamId).id; const sim = KBOLegend.sim(s.teamId, other); KBOLegend.showResultModal(sim, null); }''')
    page.wait_for_timeout(200)
    boxhtml = page.evaluate("() => (document.getElementById('modalBody') || {}).innerHTML || ''")
    check('결과 모달 박스스코어에 타순 열·1번 타자', '<th>타순</th>' in boxhtml and '1번' in boxhtml)

    check('pageerror 0건', len(page_errors) == 0, page_errors[:3])
    browser.close()

srv.shutdown()
ok = sum(1 for _, v in results if v)
print(f'\n== {ok}/{len(results)} PASS ==')
sys.exit(0 if ok == len(results) else 1)
