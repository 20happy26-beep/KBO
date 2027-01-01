/* =====================================================================
   KBO경영 - 더 레전드 — v1.6.0
   1982~2026 시즌별 카드 감독 시뮬레이션 (vanilla JS, no build step)
   데이터: data/teams.json, data/players.json
   저장: localStorage 'kbo_legend_save_v1'
   랭킹: Supabase REST (설정은 supabase-config.js 한 곳)
   ===================================================================== */
(function (global) {
  'use strict';

  /* ------------------------------------------------------------------
     1. 상수 / 확률표 / 비용표
     ------------------------------------------------------------------ */
  var VERSION = 'v1.6.0';
  var SAVE_KEY = 'kbo_legend_save_v1';

  var STAR_COEF = [0.70, 0.78, 0.86, 0.93, 1.00];        // ★1~★5 능력치 계수

  // 카드 종류 — 정확히 6종 (레전드 등급 없음)
  // v1.2.1: 모든 카드는 성급 고정(fixed star) — 라이브도 (시즌, 선수)마다 ★1~★5가 각각 별도 카드! (승급 없음)
  var CARD_TYPES = {
    live:      { name: '라이브',    tag: 'LIVE',         coef: 1.00, cls: 't-live',      protect: 3,  desc: '★1~★5 각각 별도 카드 · 성급 고정 · 훈련·강화 가능' },
    impact:    { name: '임팩트',    tag: 'IMPACT',       coef: 1.04, cls: 't-impact',    protect: 3,  desc: '★4 · 시즌별 임팩트 카드' },
    signature: { name: '시그니처',  tag: 'SIGNATURE',    coef: 1.08, cls: 't-signature', protect: 3,  desc: '★5 · 프랜차이즈 스타 / 커리어 하이라이트' },
    gg:        { name: '골든글러브', tag: 'GOLDEN GLOVE', coef: 1.05, cls: 't-gg',        protect: 3,  desc: '★5 · 골든글러브 수상 시즌 · 골든글러브 소집으로 획득' },
    allstar:   { name: '올스타',    tag: 'ALL-STAR',     coef: 1.05, cls: 't-allstar',   protect: 99, desc: '★5 · 올스타전 MVP · 강화 완전 보호 · 올스타 소집으로 획득' },
    national:  { name: '국가대표',  tag: 'NATIONAL',     coef: 1.07, cls: 't-national',  protect: 3,  desc: '★5 · 태극마크 · 국가대표 소집으로 획득' }
  };
  var TYPE_ORDER = ['live', 'impact', 'signature', 'gg', 'allstar', 'national'];
  var POS_ORDER = ['C', '1B', '2B', '3B', 'SS', 'LF', 'CF', 'RF', 'DH'];
  var POS_NAME = { C: '포수', '1B': '1루수', '2B': '2루수', '3B': '3루수', SS: '유격수', LF: '좌익수', CF: '중견수', RF: '우익수', DH: '지명타자', SP: '선발', RP: '불펜' };
  var B_KEYS = ['con', 'pwr', 'eye', 'spd', 'fld', 'clu'];
  var P_KEYS = ['vel', 'ctl', 'brk', 'sta', 'mov', 'mnt'];
  var STAT_NAME = { con: '컨택', pwr: '파워', eye: '선구', spd: '주루', fld: '수비', clu: '클러치', vel: '구속', ctl: '제구', brk: '변화', sta: '체력', mov: '구위', mnt: '멘탈' };
  var B_WEIGHT = { con: 0.24, pwr: 0.22, eye: 0.14, spd: 0.10, fld: 0.10, clu: 0.20 };
  var P_WEIGHT = { vel: 0.18, ctl: 0.20, brk: 0.20, sta: 0.12, mov: 0.18, mnt: 0.12 };

  // 리그 랭크 24단계
  var RANK_WORDS = ['루키', '아마추어', '세미프로', '익스트림', '프로', '마스터', '그랜드마스터', '월드챔피언십'];
  var RANK_GAMES = [9, 18, 27, 36, 45, 54, 63, 72];
  var RANKS = (function () {
    var out = [];
    for (var g = 0; g < RANK_WORDS.length; g++) {
      for (var t = 3; t >= 1; t--) {
        var idx = g * 3 + (3 - t);
        out.push({ idx: idx, group: g, word: RANK_WORDS[g], tier: t, name: RANK_WORDS[g] + ' ' + t + '리그', short: RANK_WORDS[g] + ' ' + t, games: RANK_GAMES[g] });
      }
    }
    return out;
  })();
  var HAS_POSTSEASON_FROM_GROUP = 1;   // 아마추어 3리그(idx 3) 이상은 포스트시즌(4강·결승) 진행

  var SET_POINT = [0, 1, 2, 4, 6, 8];      // 카드 ★별 세트덱 포인트
  var DECK_BONUS_PER_PT = 0.10;

  // 성장
  var STAR_MAX_TRAIN = [3, 5, 7, 9, 12];    // ★별 기본 최대 훈련 레벨
  var TRAIN_REQ_BASE = 180;                 // 훈련 레벨업 필요 경험치 = 180 + 90*lv
  var TRAIN_CARD_EXP = 120;                 // 훈련카드 1장 = 120 경험치
  var TRAIN_STAT_GAIN = 3;                  // 훈련 1레벨당 총 능력치 +3
  var ENH_RATE_BASE = [95, 90, 85, 80, 70, 60, 50, 40, 30, 25];
  var ENH_CARD_BONUS = 5;                   // 강화카드 1장당 +5%p (최대 5장)
  var ENH_MAX_CARDS = 5;
  var ENH_FAIL_BONUS = 3, ENH_FAIL_CAP = 15, ENH_FAIL_MAX_STREAK = 5;
  var ENH_CRIT_BASE = 5;                    // 크리티컬(2단계 상승) 확률
  var ENH_STAT_GAIN = 2;                    // 강화 1단계당 총 능력치 +2
  var ENH_MAX_BASE = 5;                     // 기본 최대 강화 +5
  var LB_MAX = 5;                           // 한계 돌파 최대 5회 (+5 → +10)
  // v1.3.0 — 선수관리 5칸 허브: 훈련 돌파(최대 훈련 확장) · 특훈(전 능력치 각성)
  var TRAIN_BREAK_MAX = 5;                  // 훈련 돌파 최대 5회 (+2 최대 훈련 LV 씩 → 최대 +10)
  var TRAIN_BREAK_STEP = 2;                 // 1회당 최대 훈련 LV 상승
  var TRAIN_BREAK_PT = 2000;                // 훈련 돌파 포인트 = 2000 × (n+1) · 돌파권 1장 또는 같은 선수 카드 1장
  var SPECIAL_MAX = 5;                      // 특훈 최대 Lv.5
  var SPECIAL_STAT_GAIN = 2;                // 특훈 1레벨당 모든 능력치 +2
  var SPECIAL_PT = 3000;                    // 특훈 포인트 = 3000 × (다음 레벨)
  var SPECIAL_COIN = 5;                     // 특훈 재료 대체: 레전드 코인 5개 (또는 돌파권 1장 / 같은 선수 카드 1장)
  var GROW_MODES = {
    train:      { label: '훈련',    ico: '🎴', sub: '능력치 레벨업',   desc: '훈련카드로 경험치를 채우고 포인트로 레벨업 — 레벨당 총 능력치 +' + TRAIN_STAT_GAIN },
    enh:        { label: '강화',    ico: '⚒',  sub: '강화 수치 상승',   desc: '강화카드로 성공률을 높이고 +1 → +' + (ENH_MAX_BASE + LB_MAX) + ' 까지 강화' },
    trainBreak: { label: '훈련 돌파', ico: '📈', sub: '최대 훈련 확장',   desc: '최대 훈련 레벨 +' + TRAIN_BREAK_STEP + ' — 최대 ' + TRAIN_BREAK_MAX + '회 (' + (TRAIN_BREAK_STEP * TRAIN_BREAK_MAX) + ' LV 확장)' },
    limit:      { label: '한계 돌파', ico: '🔓', sub: '최대 강화 확장',   desc: '최대 강화 +1 · 최대 훈련 +2 — 최대 ' + LB_MAX + '회 (+' + (ENH_MAX_BASE + LB_MAX) + ' 강화)' },
    pot:        { label: '잠재력',  ico: '💎', sub: '5종 · 25단계',     desc: 'A~E 5종 잠재력 — 각각 E → SR+ 25단계! 단계마다 능력치 보너스가 오르고, 높은 단계일수록 높은 등급의 잠재력 배지가 필요합니다' },
    special:    { label: '특훈',    ico: '🌟', sub: '특수 능력치 각성', desc: '특훈 Lv.0 → 5 — 레벨당 모든 능력치 +' + SPECIAL_STAT_GAIN + ' (최대 +' + (SPECIAL_STAT_GAIN * SPECIAL_MAX) + ')' }
  };
  var GROW_MODE_ORDER = ['train', 'trainBreak', 'enh', 'limit', 'pot', 'special'];

  // v1.4.0 — 잠재력 25단계 × 5종(A~E) × 배지 4등급(하급/중급/상급/최상급)
  var POT_TIERS = ['E', 'D-', 'D', 'D+', 'C-', 'C', 'C+', 'B-', 'B', 'B+', 'A-', 'A', 'A+', 'R-', 'R', 'R+', 'S-', 'S', 'S+', 'SS-', 'SS', 'SS+', 'SR-', 'SR', 'SR+'];
  var POT_MAX = POT_TIERS.length - 1;       // 24 — 기본 0(E) → 최고 24(SR+)
  var POT_GRADE_NAMES = ['하급', '중급', '상급', '최상급'];
  var POT_GRADE_ICO = ['🔹', '🔶', '💠', '💎'];
  // 5종 잠재력 — 요일(월=1 … 일=0, 토·일 전체 오픈), 타자/투수 라벨, 능력치 매핑
  var POT_DEFS = [
    { key: 'A', bat: '풀스윙',    pit: '장타 억제', dow: [1, 6, 0], days: '월 · 토 · 일', batStat: 'pwr', pitStat: 'mov' },
    { key: 'B', bat: '번트',      pit: '땅볼 유도', dow: [2, 6, 0], days: '화 · 토 · 일', batStat: 'spd', pitStat: 'brk' },
    { key: 'C', bat: '클러치',    pit: '삼진 유도', dow: [3, 6, 0], days: '수 · 토 · 일', batStat: 'clu', pitStat: 'vel' },
    { key: 'D', bat: '체크 스윙', pit: '위기 탈출', dow: [4, 6, 0], days: '목 · 토 · 일', batStat: 'eye', pitStat: 'mnt' },
    { key: 'E', bat: '컨택',      pit: '제구',      dow: [5, 6, 0], days: '금 · 토 · 일', batStat: 'con', pitStat: 'ctl' }
  ];
  var POT_KEYS = ['A', 'B', 'C', 'D', 'E'];
  // 잠재력 배지 던전 — 12단계: 1/5/9 하급 · 2/6/10 중급 · 3/7/11 상급 · 4/8/12 최상급
  var POT_DUNGEON_STAGES = 12;
  var POT_PT_STEP = 500;                    // 잠재력 강화 포인트 = 500 × (다음 단계 + 1) — 작은 P 비용

  // 스카우트 가격 (원) — v1.2.3: 스카우트는 라이브 · 시즌 무작위 · 임팩트 3종만 (골든글러브 삭제!)
  var SCOUT_COST = { live: 8000000, season: 8000000, impact: 12000000 };
  var SCOUT_KINDS = ['live', 'season', 'impact'];
  var LIVE_STAR_ODDS = [0, 40, 25, 18, 11, 6];   // ★1..★5 (%) — index 1~5

  // 국가대표 소집 비용 (기존 호환) + v1.2.3 특별 소집 3종 통합 비용표
  var NAT_COST = { pt: 20000, cash: 10000000, mats: 2 };
  var CALL_COST = {
    national: { label: '국가대표', ico: '🇰🇷', pt: 20000, cash: 10000000, mats: 2, badge: null,     badgeName: '' },
    gg:       { label: '골든글러브', ico: '🥇', pt: 15000, cash: 8000000,  mats: 2, badge: 'gbadge', badgeName: '골든 배지' },
    allstar:  { label: '올스타',   ico: '⭐', pt: 12000, cash: 6000000,  mats: 1, badge: 'abadge', badgeName: '올스타 배지' }
  };
  var CALL_KINDS = ['national', 'gg', 'allstar'];

  // v1.3.1 — 쿠폰 코드 (대소문자·앞뒤 공백 무시 · 저장당 1회 · save.coupons 에 사용 기록)
  var COUPONS = {
    '2026legend': {
      code: '2026Legend', name: '2026 레전드 쿠폰',
      reward: { pt: 20260, cash: 20260000, tk: 2, lb: 1, tc: 3, hc: 3 }
    }
  };

  // v1.2.3 — 이벤트 `우승 레전드 승부` (~ 2027.01.17) · 10단계 난이도 (OVR 40 → 130, +10씩)
  var EVENT_END_ISO = '2027-01-17T23:59:59+09:00';
  var EVENT_PERIOD_TEXT = '~ 2027.01.17';
  // 상대: 실제 KBO 한국시리즈 우승팀·우승 시즌 라인업 (실제 엔트리/선발 라인업 이름·포지션)
  var EVENT_TIERS = [
    { name: '매우쉬움', ovr: 40, teamId: 'ssg', year: 2018, champ: '2018 SK 와이번스', label: '2018 SK', coinWin: 10, coinLose: 3,
      batters: [['김강민', 'CF'], ['한동민', 'RF'], ['최정', '3B'], ['로맥', '1B'], ['박정권', 'DH'], ['이재원', 'C'], ['김동엽', 'LF'], ['김성현', 'SS'], ['박승욱', '2B']],
      sp: ['박종훈', '김광현', '켈리', '문승원', '산체스'], rp: ['정영일', '김태훈'] },
    { name: '쉬움', ovr: 50, teamId: 'doosan', year: 2019, champ: '2019 두산 베어스', label: '2019 두산', coinWin: 20, coinLose: 6,
      batters: [['박건우', 'RF'], ['정수빈', 'CF'], ['페르난데스', 'DH'], ['김재환', 'LF'], ['오재일', '1B'], ['허경민', '3B'], ['최주환', '2B'], ['김재호', 'SS'], ['박세혁', 'C']],
      sp: ['린드블럼', '후랭코프', '이용찬', '유희관', '이영하'], rp: ['함덕주', '이현승'] },
    { name: '보통', ovr: 60, teamId: 'nc', year: 2020, champ: '2020 NC 다이노스', label: '2020 NC', coinWin: 35, coinLose: 11,
      batters: [['박민우', '2B'], ['이명기', 'DH'], ['나성범', 'RF'], ['양의지', 'C'], ['박석민', '3B'], ['노진혁', 'SS'], ['권희동', 'LF'], ['알테어', 'CF'], ['강진성', '1B']],
      sp: ['루친스키', '구창모', '라이트', '이재학', '최성영'], rp: ['원종현', '송명기'] },
    { name: '약간어려움', ovr: 70, teamId: 'kt', year: 2021, champ: '2021 KT 위즈', label: '2021 KT', coinWin: 55, coinLose: 17,
      batters: [['조용호', 'LF'], ['황재균', '3B'], ['강백호', '1B'], ['유한준', 'DH'], ['호잉', 'RF'], ['장성우', 'C'], ['배정대', 'CF'], ['박경수', '2B'], ['심우준', 'SS']],
      sp: ['쿠에바스', '고영표', '벤자민', '소형준', '배제성'], rp: ['김재윤', '주권'] },
    { name: '어려움', ovr: 80, teamId: 'ssg', year: 2022, champ: '2022 SSG 랜더스', label: '2022 SSG', coinWin: 80, coinLose: 24,
      batters: [['추신수', 'DH'], ['최지훈', 'CF'], ['최정', '3B'], ['한유섬', 'RF'], ['라가레스', 'LF'], ['박성한', 'SS'], ['최주환', '1B'], ['김성현', '2B'], ['김민식', 'C']],
      sp: ['김광현', '폰트', '오원석', '박종훈', '노경은'], rp: ['서진용', '김재웅'] },
    { name: '매우어려움', ovr: 90, teamId: 'lg', year: 2023, champ: '2023 LG 트윈스', label: '2023 LG', coinWin: 110, coinLose: 33,
      batters: [['홍창기', 'RF'], ['박해민', 'CF'], ['김현수', 'DH'], ['오스틴', '1B'], ['오지환', 'SS'], ['문보경', '3B'], ['박동원', 'C'], ['문성주', 'LF'], ['신민재', '2B']],
      sp: ['켈리', '최원태', '김윤식', '임찬규', '이정용'], rp: ['고우석', '함덕주'] },
    { name: '마스터3', ovr: 100, teamId: 'kia', year: 2024, champ: '2024 KIA 타이거즈', label: '2024 KIA', coinWin: 150, coinLose: 45,
      batters: [['박찬호', 'SS'], ['소크라테스', 'LF'], ['김도영', '3B'], ['최형우', 'DH'], ['나성범', 'RF'], ['김선빈', '2B'], ['서건창', '1B'], ['김태군', 'C'], ['최원준', 'CF']],
      sp: ['네일', '양현종', '라우어', '황동재', '윤영철'], rp: ['정해영', '장현식'] },
    { name: '마스터2', ovr: 110, teamId: 'lg', year: 2025, champ: '2025 LG 트윈스', label: '2025 LG', coinWin: 200, coinLose: 60,
      batters: [['홍창기', 'RF'], ['신민재', '2B'], ['김현수', 'LF'], ['문보경', '1B'], ['오스틴', 'DH'], ['오지환', 'SS'], ['박동원', 'C'], ['구본혁', '3B'], ['박해민', 'CF']],
      sp: ['톨허스트', '치리노스', '임찬규', '손주영', '송승기'], rp: ['유영찬', '김진성'] },
    { name: '마스터1', ovr: 120, teamId: 'doosan', year: 2016, champ: '2016 두산 베어스', label: '2016 두산', coinWin: 260, coinLose: 78,
      batters: [['민병헌', 'CF'], ['박건우', 'RF'], ['김재환', 'LF'], ['양의지', 'C'], ['오재일', '1B'], ['최주환', 'DH'], ['허경민', '3B'], ['김재호', 'SS'], ['오재원', '2B']],
      sp: ['니퍼트', '보우덴', '장원준', '유희관', '함덕주'], rp: ['이현승', '김강률'] },
    { name: '월드마스터', ovr: 130, teamId: 'kia', year: 2017, champ: '2017 KIA 타이거즈', label: '2017 KIA', coinWin: 350, coinLose: 105,
      batters: [['버나디나', 'CF'], ['김선빈', 'SS'], ['최형우', 'LF'], ['이범호', '3B'], ['나지완', 'DH'], ['안치홍', '2B'], ['김주찬', '1B'], ['이명기', 'RF'], ['김민식', 'C']],
      sp: ['양현종', '헥터', '팻딘', '임기영', '김윤동'], rp: ['김세현', '임창용'] }
  ];
  var TIER_OFF_BAT = [4, 3, 2, 0, -1, -2, -3, -4, 1];
  var TIER_OFF_SP = [2, 1, 0, -1, -2];
  var TIER_OFF_RP = [1, -1];

  // v1.2.3 — 특별 상점 (레전드 코인 상점) — 아이템·재료만! 골든글러브/올스타 팩 없음!
  var SP_SHOP_ITEMS = [
    { id: 'sp_tc',    ico: '🎴', name: '훈련 카드 묶음',     desc: '훈련 카드 ×5 — 카드 훈련 경험치 +600', price: { lc: 20 },  give: { tc: 5 } },
    { id: 'sp_hc',    ico: '⚒',  name: '강화 카드 묶음',     desc: '강화 카드 ×3 — 강화 성공률 보정 재료 3장', price: { lc: 30 },  give: { hc: 3 } },
    { id: 'sp_lb',    ico: '🔓', name: '돌파권',             desc: '한계 돌파(+5 → +10) 재료 1장', price: { lc: 120 }, give: { lb: 1 } },
    { id: 'sp_tk',    ico: '🎟', name: '스카우트권',         desc: '시즌 무작위 스카우트 1회 무료', price: { lc: 150 }, give: { tk: 1 } },
    { id: 'sp_pt',    ico: '🔵', name: '포인트 주머니',      desc: '포인트 P 10,000', price: { lc: 25 },  give: { pt: 10000 } },
    { id: 'sp_cash',  ico: '💰', name: '자금 가방',          desc: '자금 ₩500만', price: { lc: 30 },  give: { cash: 5000000 } },
    { id: 'sp_lbox',  ico: '🎁', name: '랜덤박스',           desc: '열면 P · ₩ · 훈련/강화카드 · 돌파권 · 스카우트권 · 배지 · 레전드 코인이 랜덤!', price: { lc: 40 },  give: { lbox: 1 } },
    { id: 'sp_gbadge', ico: '🥇', name: '골든 배지',         desc: '골든글러브 소집 재료 — 사용 시 재료 카드 1장 면제', price: { lc: 80 },  give: { gbadge: 1 } },
    { id: 'sp_abadge', ico: '⭐', name: '올스타 배지',       desc: '올스타 소집 재료 — 사용 시 재료 카드 1장 면제', price: { lc: 60 },  give: { abadge: 1 } }
  ];

  // v1.2.3 — 랜덤박스 확률표 (합계 100)
  var LBOX_TABLE = [
    { key: 'pt',     w: 20 }, { key: 'cash',   w: 17 }, { key: 'tc', w: 15 }, { key: 'hc', w: 13 },
    { key: 'lb',     w: 8 },  { key: 'tk',     w: 8 },  { key: 'gbadge', w: 5 }, { key: 'abadge', w: 6 }, { key: 'lc', w: 8 }
  ];

  // 출석체크 7일
  var ATTEND_REWARDS = [
    { pt: 2000 }, { tc: 2 }, { pt: 3000 }, { hc: 2 }, { pt: 5000 }, { tc: 3 }, { tk: 1 }
  ];

  // v1.2.3 — 진짜 업적 (가이드 미션 제거) · 3탭: 경험 · 플레이 · 달성
  var ACH_TABS = [
    { id: 'exp',  ico: '🌱', name: '경험',   desc: '처음 해보는 순간들' },
    { id: 'play', ico: '🎮', name: '플레이', desc: '쌓아가는 누적 기록' },
    { id: 'ach',  ico: '🏆', name: '달성',   desc: '높은 목표에 도전' }
  ];
  function achStat(key) { return (save && save.stat && save.stat[key]) || 0; }
  function achDexCount() { return save ? Object.keys(save.dex || {}).filter(function (k) { return DATA.cardByUid[k]; }).length : 0; }
  function achSpecialCount() { return save ? ((save.stat.national || 0) + (save.stat.ggcall || 0) + (save.stat.ascall || 0)) : 0; }
  function achMaxGroup() {
    if (!save) return 0;
    var r = (save.league && save.league.rank) || 0;
    if (save.stat && save.stat.maxRank != null && save.stat.maxRank > r) r = save.stat.maxRank;
    return Math.floor(r / 3);
  }
  function achEventWins() { return (save && save.eventWins) || 0; }
  function achAvgOvr() { return save ? Math.floor(teamPower().avg) : 0; }
  var ACH_DEFS = (function () {
    var out = [];
    function add(tab, ico, name, target, cur, reward) { out.push({ id: tab + '_' + (out.length + 1), tab: tab, ico: ico, name: name, target: target, cur: cur, reward: reward }); }
    // ── 경험 업적 ──
    add('exp', '🎬', '첫 취임 — 감독으로 첫 출근', 1, function () { return 1; }, { pt: 3000, tc: 2 });
    add('exp', '⚾', '첫 승리', 1, function () { return achStat('wins'); }, { pt: 3000, cash: 1000000 });
    add('exp', '🎴', '첫 훈련', 1, function () { return achStat('trains'); }, { tc: 2 });
    add('exp', '⚒', '첫 강화', 1, function () { return achStat('enhances'); }, { hc: 2 });
    add('exp', '🎯', '첫 스카우트', 1, function () { return achStat('scouts'); }, { tk: 1 });
    add('exp', '⚡', '첫 임팩트 영입', 1, function () { return achStat('impact'); }, { pt: 4000 });
    add('exp', '🎖', '첫 특별 소집 (국가대표 · 골든글러브 · 올스타)', 1, achSpecialCount, { lc: 30 });
    add('exp', '🏆', '첫 우승 레전드 승부 도전', 1, function () { return achStat('eventPlays'); }, { lc: 15 });
    add('exp', '🏅', '첫 우승 레전드 승리', 1, achEventWins, { lc: 40, lbox: 1 });
    add('exp', '👥', '첫 라인업 자동 편성', 1, function () { return achStat('autoLineup'); }, { pt: 2000 });
    add('exp', '📅', '첫 출석체크', 1, function () { return achStat('attends'); }, { tc: 2 });
    add('exp', '👑', '첫 리그 우승', 1, function () { return achStat('champs'); }, { pt: 20000, cash: 10000000, lc: 50 });
    // ── 플레이 업적 ──
    add('play', '⚾', '누적 경기 5경기', 5, function () { return achStat('games'); }, { tc: 2 });
    add('play', '⚾', '누적 경기 20경기', 20, function () { return achStat('games'); }, { pt: 5000, cash: 3000000 });
    add('play', '⚾', '누적 경기 50경기', 50, function () { return achStat('games'); }, { hc: 5 });
    add('play', '⚾', '누적 경기 100경기', 100, function () { return achStat('games'); }, { lc: 100, lb: 1 });
    add('play', '🎉', '누적 승리 3승', 3, function () { return achStat('wins'); }, { pt: 3000 });
    add('play', '🎉', '누적 승리 10승', 10, function () { return achStat('wins'); }, { cash: 5000000 });
    add('play', '🎉', '누적 승리 30승', 30, function () { return achStat('wins'); }, { lc: 80, tk: 1 });
    add('play', '🎉', '누적 승리 70승', 70, function () { return achStat('wins'); }, { lc: 200, lb: 2 });
    add('play', '🎴', '누적 훈련 5회', 5, function () { return achStat('trains'); }, { pt: 3000 });
    add('play', '🎴', '누적 훈련 20회', 20, function () { return achStat('trains'); }, { tc: 5 });
    add('play', '🎴', '누적 훈련 50회', 50, function () { return achStat('trains'); }, { lc: 60, hc: 5 });
    add('play', '⚒', '누적 강화 5회', 5, function () { return achStat('enhances'); }, { pt: 4000 });
    add('play', '⚒', '누적 강화 15회', 15, function () { return achStat('enhances'); }, { hc: 5 });
    add('play', '⚒', '누적 강화 30회', 30, function () { return achStat('enhances'); }, { lc: 80, lb: 1 });
    add('play', '🎯', '누적 스카우트 10회', 10, function () { return achStat('scouts'); }, { tk: 1 });
    add('play', '🎯', '누적 스카우트 30회', 30, function () { return achStat('scouts'); }, { pt: 10000 });
    add('play', '🎯', '누적 스카우트 100회', 100, function () { return achStat('scouts'); }, { lc: 120, gbadge: 1 });
    add('play', '🏆', '우승 레전드 승부 3승', 3, achEventWins, { lc: 30 });
    add('play', '🏆', '우승 레전드 승부 10승', 10, achEventWins, { lc: 80, lbox: 2 });
    add('play', '🏆', '우승 레전드 승부 30승', 30, achEventWins, { lc: 200, lbox: 3 });
    // ── 달성 업적 ──
    add('ach', '📚', '도감 50장 수집', 50, achDexCount, { pt: 5000 });
    add('ach', '📚', '도감 150장 수집', 150, achDexCount, { lc: 40 });
    add('ach', '📚', '도감 500장 수집', 500, achDexCount, { lc: 100, lbox: 2 });
    add('ach', '📚', '도감 1,000장 수집', 1000, achDexCount, { lc: 250, gbadge: 1, abadge: 1 });
    add('ach', '📈', '아마추어 리그 승격', 1, achMaxGroup, { pt: 8000 });
    add('ach', '📈', '세미프로 리그 승격', 2, achMaxGroup, { lc: 40 });
    add('ach', '📈', '익스트림 리그 승격', 3, achMaxGroup, { pt: 15000 });
    add('ach', '📈', '프로 리그 승격', 4, achMaxGroup, { lc: 60 });
    add('ach', '📈', '마스터 리그 승격', 5, achMaxGroup, { lc: 100, lb: 1 });
    add('ach', '📈', '그랜드마스터 리그 승격', 6, achMaxGroup, { lc: 150, tk: 2 });
    add('ach', '📈', '월드챔피언십 리그 승격', 7, achMaxGroup, { lc: 300, lbox: 3 });
    add('ach', '👑', '리그 우승 1회', 1, function () { return achStat('champs'); }, { pt: 10000, lc: 30 });
    add('ach', '👑', '리그 우승 3회', 3, function () { return achStat('champs'); }, { lc: 100, lb: 2 });
    add('ach', '👑', '리그 우승 5회', 5, function () { return achStat('champs'); }, { lc: 200, lbox: 3 });
    add('ach', '💪', '평균 OVR 60 달성', 60, achAvgOvr, { pt: 5000 });
    add('ach', '💪', '평균 OVR 70 달성', 70, achAvgOvr, { lc: 50 });
    add('ach', '💪', '평균 OVR 80 달성', 80, achAvgOvr, { lc: 120, lbox: 1 });
    add('ach', '💪', '평균 OVR 90 달성', 90, achAvgOvr, { lc: 250, lb: 2 });
    return out;
  })();
  function achDone(a) { return Math.min(a.target, a.cur() || 0) >= a.target; }
  function achIsClaimed(a) { return !!(save && save.ach && save.ach.claimed && save.ach.claimed[a.id]); }
  function achClaimableCount() {
    if (!save) return 0;
    var n = 0;
    for (var i = 0; i < ACH_DEFS.length; i++) if (!achIsClaimed(ACH_DEFS[i]) && achDone(ACH_DEFS[i])) n++;
    return n;
  }
  function claimAchievement(id) {
    if (!save || !save.ach) return { ok: false };
    var a = null;
    for (var i = 0; i < ACH_DEFS.length; i++) if (ACH_DEFS[i].id === id) a = ACH_DEFS[i];
    if (!a || achIsClaimed(a) || !achDone(a)) return { ok: false };
    save.ach.claimed[a.id] = true;
    applyReward(a.reward);
    saveGame();
    return { ok: true, ach: a };
  }

  // 패치노트
  var PATCH_NOTES = [
    {
      version: 'v1.6.0', date: '2027-01-01', title: '타순 설정(1~9번) — 내 마음대로 1~9번 타순을 짜서 경기에 그대로!',
      items: [
        '⚾ <b>타순 설정 (1~9번)</b> — 라인업 탭의 타자 줄에 <b>1번~9번 타순 배지</b>가 붙고, 이제 <b>①번 타자부터 ⑨번 타자까지 순서를 자유롭게 바꿀 수 있습니다.</b> 포지션은 선수 카드의 원래 포지션 그대로 표시됩니다(타순과 포지션 분리).',
        '▲▼ <b>한 번 누르면 바로 이동</b> — 각 타자 줄 오른쪽 <b>▲</b>·<b>▼</b> 버튼으로 위아래 타순과 <b>한 번에 1칸씩 맞바꿉니다.</b> 1번은 ▲ 비활성, 9번은 ▼ 비활성.',
        '↕ <b>탭-스왑</b> — 줄의 <b>↕</b> 버튼을 누르면 그 줄이 <b>골드로 강조</b>되고 “N번 ↔ 바꿀 타순을 누르세요” 안내가 뜹니다. 이어서 다른 타자 줄의 ↕(또는 상단 <b>↕ 타순 교체 모드</b>에서 줄 자체)를 누르면 <b>두 타순이 맞바뀝니다.</b> 다시 누르거나 취소를 누르면 해제.',
        '🧠 <b>추천 타순</b> — 버튼 한 번으로 지금 배치된 타자 9명을 <b>1~2번 테이블세터(컨택·선구·주루) → 3~5번 클린업(파워·클러치·컨택) → 6~9번 나머지 OVR 순</b>으로 자동 정렬합니다.',
        '🔄 <b>교체·자동 편성도 타순 유지</b> — 카드를 다른 타순에 넣으면 원래 그 자리 선수와 <b>맞바뀌어</b> 빈칸·중복 없이 1~9번이 유지됩니다. <b>⚡ 자동 편성</b>은 OVR 상위 타자 9명을 채운 뒤 추천 타순으로 정렬합니다.',
        '📺 <b>경기 시뮬레이션 반영</b> — 리그 경기 · 잠재력 배지 던전 · 우승 레전드 승부 모두 <b>내가 정한 1→2→3→…→9→1번 순서</b> 그대로 타석에 들어섭니다. 탑뷰 중계 <b>매치업 스트립</b>에 “N번 타자”가 표시되고, <b>박스스코어</b>에도 타순 열이 추가됩니다.',
        '🔁 <b>기존 저장 자동 호환</b> — v1.5.0 저장은 지금 순서를 그대로 1~9번 타순으로 이어서 사용합니다(카드·자원·랭킹 손실 없음).'
      ]
    },
    {
      version: 'v1.5.0', date: '2026-12-31', title: '전체 플레이어 랭킹 — 팀 OVR · 통산 승률 · 1~3위 일일 보너스!',
      items: [
        '🏆 <b>홈 화면 🏆 랭킹 버튼 (신규)</b> — 홈 아래 <b>스카우트</b>·<b>🎟 쿠폰</b> 옆에 <b>🏆 랭킹</b> 버튼을 추가했습니다. 누르면 <b>전체 플레이어 랭킹</b> 모달이 열립니다. 하단 탭(선수관리 · 라인업 · 홈 · 상점 · 관리)은 그대로입니다.',
        '🏆 <b>팀 OVR 랭킹</b> — 내 팀 <b>평균 OVR</b>(홈 화면의 평균 OVR과 같은 값 · 소수 1자리)이 높은 순서로 <b>상위 50명</b>을 보여 줍니다. 동점이면 먼저 기록한 감독이 위입니다.',
        '📈 <b>통산 승률 랭킹</b> — <b>통산 10경기 이상</b> 완료한 감독만 등록됩니다(승률 = 승 ÷ (승+패) · 동률이면 경기 수가 많은 순). 10경기 미만이면 <b>현재 진행도(N / 10경기)</b>가 막대로 표시됩니다.',
        '👤 <b>내 기록 카드 · 자동 갱신</b> — 모달 안에 내 구단 · 팀 OVR · 통산 전적 · 통산 승률과 <b>현재 순위</b>를 보여 주고, <b>🔄 내 기록 갱신</b> 버튼으로 즉시 다시 올릴 수 있습니다. 랭킹 모달을 열 때와 리그 경기를 마칠 때 내 기록이 자동으로 서버에 갱신됩니다(짧은 시간의 연속 요청은 묶어서 보냅니다).',
        '🔒 <b>익명 ID만 전송</b> — 브라우저마다 <code>kbo_legend_player_id</code> 익명 ID(UUID) 하나를 만들어 그 행만 갱신합니다. <b>감독 이름·연락처 같은 개인정보는 서버로 보내지 않습니다</b> — 구단명 · 팀 OVR · 승/패/무/경기 수 · 승률만 저장됩니다.',
        '🥇 <b>1~3위 일일 보너스</b> — <b>팀 OVR</b>과 <b>통산 승률</b> 각각 1~3위면 하루 1회 보너스를 받습니다(서울 날짜 기준 · 종목별 따로).<br>· 🥇 1위: <b>P 3,000 + ₩300만 + 스카우트권 1 + 강화카드 2</b><br>· 🥈 2위: <b>P 2,000 + ₩200만 + 훈련카드 2 + 강화카드 1</b><br>· 🥉 3위: <b>P 1,000 + ₩100만 + 훈련카드 1 + 강화카드 1</b><br>누른 순간 서버에서 순위를 한 번 더 확인한 뒤 지급하고, 1~3위가 아니거나 오늘 이미 받았으면 버튼이 잠깁니다.',
        '🛠 <b>랭킹 서버 적용 안내</b> — 랭킹은 Supabase(<code>kbo_rankings</code> 테이블)에 기록됩니다. 아직 테이블이 없으면 앱이 멈추지 않고 <b>“랭킹 서버 테이블 적용 대기 중 — schema.sql 실행 후 바로 연동돼요”</b> 안내와 함께 내 기록 카드만 정상 표시됩니다. Supabase SQL Editor에서 <code>kbo-legend-notes/schema.sql</code>을 한 번 실행하면 바로 순위표가 열립니다.'
      ]
    },
    {
      version: 'v1.4.2', date: '2026-12-29', title: '상세 스탯 100 돌파 — 다중 겹침 게이지 바 (101~200 골드 · 201~300 마젠타 · 301+ 에메랄드)!',
      items: [
        '📊 <b>상세 스탯 다중 겹침 게이지 바</b> — 능력치가 <b>100을 넘으면</b> 기본 게이지 바가 <b>100% 꽉 찬 채로</b> 남고, 그 위에 <b>처음부터 다시 다른 색 바</b>가 <b>(능력치 − 100)%</b> 만큼 겹쳐 그려집니다. 예: <b>150</b> → 기본 바 꽉 참 + <b>골드 바 50%</b>!',
        '💥 <b>200 초과 → 3층 마젠타 바</b> — 201~300 구간은 2층(골드) 바가 꽉 찬 위에 <b>보랏빛·마젠타 바</b>가 <b>(능력치 − 200)%</b> 만큼 덮어씌워집니다. 예: <b>250</b> → 골드 바 100% + 마젠타 바 50%!',
        '🌈 <b>300 초과 → 4층 에메랄드 바</b> — 301 이상은 3층 바가 꽉 찬 위에 <b>청록·에메랄드 무지개 바</b>가 <b>(능력치 − 300)%</b> 로 반짝입니다(400 이상은 100% 고정). 각 층은 밝은 테두리와 발광으로 겹침 경계가 선명하게 보입니다.',
        '🔢 <b>고티어 숫자 강조 + ×2 · ×3 · ×4 배지</b> — 101 이상 숫자는 <b>골드</b> + <b>×2</b>, 201 이상은 <b>마젠타</b> + <b>×3</b>, 301 이상은 <b>에메랄드</b> + <b>×4</b> 배지로 표시됩니다. 정확한 숫자 값은 바 옆에 그대로 보입니다.',
        '📍 <b>적용 화면</b> — <b>카드 상세 모달(능력치 탭)</b> · <b>성장 화면 능력치 미리보기</b>(훈련 · 강화 · 특훈) · <b>도감 카드 상세</b> 모두 이 겹침 게이지 바를 사용합니다. 훈련 돌파 · 한계 돌파 · 잠재력 화면은 기존대로 정상 동작하며, 기존 저장은 그대로 이어서 플레이합니다.'
      ]
    },
    {
      version: 'v1.4.1', date: '2026-12-29', title: '잠재력 배지 던전 — 내 팀 OVR이 단계 OVR보다 높아야 도전!',
      items: [
        '🔒 <b>잠재력 배지 던전 OVR 해금</b> — 이제 각 단계는 <b>오늘 요일에 열려 있으면서</b> <b>내 팀 평균 OVR이 그 단계의 OVR보다 높아야</b>(초과) 도전할 수 있습니다. 예를 들어 내 팀 OVR이 48.4라면 OVR 45 1단계는 열리고, OVR 51 2단계부터는 잠깁니다. 단계 OVR과 정확히 같은 값(예: 45.0 vs OVR 45)은 잠깁니다.',
        '📊 <b>던전 화면 맨 위에 내 팀 OVR 표시</b> — 홈 화면 <b>평균 OVR</b>과 같은 값(소수 1자리)을 잠재력 배지 던전 맨 위에 크게 보여 주고, 지금 OVR 기준으로 몇 단계까지 해금됐는지(<b>N / 12단계</b>)도 함께 안내합니다.',
        '🚫 <b>잠긴 단계 표시 · 버튼 비활성</b> — OVR이 부족한 단계 카드는 흐리게 표시되고 <b>🔒 OVR ○○ 초과 필요 (현재 ○○)</b> 안내가 붙으며, <b>▶ 관전 도전 · ⏩ 빠른 시뮬</b> 버튼이 비활성화됩니다. 경기 시작 처리에서도 OVR을 한 번 더 확인해 막고 안내 토스트를 띄웁니다.'
      ]
    },
    {
      version: 'v1.4.0', date: '2026-12-29', title: '잠재력 25단계 · 잠재력 배지 던전 · 플레이 모드 선택 · 쿠폰 힌트 제거!',
      items: [
        '🎟 <b>쿠폰 모달 스포일러 제거</b> — 입력칸 안내문을 <b>“쿠폰 코드 입력”</b>으로 바꿔 쿠폰 힌트를 없앴고, <b>사용한 쿠폰 개수(0 / 1)</b> 표시도 삭제했습니다. 쿠폰 코드 자체와 보상은 그대로 동작합니다.',
        '💎 <b>선수관리 잠재력 (신규)</b> — 선수관리 성장 허브 맨 아래 왼쪽에 <b>잠재력</b> 칸이 추가되었습니다(오른쪽 <b>특훈</b> 큰 칸 유지). 누르면 보유 선수 선택 → 그 선수의 <b>잠재력 강화 화면</b>이 열립니다.',
        '🔮 <b>잠재력 5종 · 25단계</b> — <b>A 풀스윙/장타 억제(월) · B 번트/땅볼 유도(화) · C 클러치/삼진 유도(수) · D 체크 스윙/위기 탈출(목) · E 컨택/제구(금)</b>. 각 잠재력은 <b>E → D- → D → D+ → C- → C → C+ → B- → B → B+ → A- → A → A+ → R- → R → R+ → S- → S → S+ → SS- → SS → SS+ → SR- → SR → SR+</b> 25단계!',
        '💠 <b>배지 4등급 · 단계별 비용</b> — <b>하급 · 중급 · 상급 · 최상급</b> 배지와 포인트로 강화합니다. E→C 구간은 하급(1→5개), C+→A 구간은 중급(1→6개), A+→S 구간은 상급(1→6개), S+→SR+ 구간은 최상급(2·3·4·5·6·8개). 잠재력은 카드의 해당 능력치에 <b>실제 보너스</b>를 더해 OVR까지 올려 줍니다!',
        '🏟 <b>홈 플레이 버튼 → 플레이 모드 선택</b> — 빨간 <b>플레이</b> 버튼을 누르면 <b>⚾ 리그 경기</b> 와 <b>💎 잠재력 배지</b> 중 무엇을 할지 고르는 모달이 뜹니다. 리그 경기는 기존과 똑같이 동작합니다.',
        '💎 <b>잠재력 배지 던전 (신규)</b> — 요일별로 <b>월 A · 화 B · 수 C · 목 D · 금 E</b>, <b>토·일은 5종 전체 오픈!</b> 잠재력마다 <b>12단계 난이도</b>(AI OVR 45 → 115)가 있고, <b>1·5·9단계 하급 / 2·6·10단계 중급 / 3·7·11단계 상급 / 4·8·12단계 최상급</b> 배지를 승리 시 획득합니다(패배 시 0개). 탑다운 라이브 중계 또는 <b>⏩ 빠른 시뮬</b>로 도전!',
        '⚡ <b>카드 상세 모달 잠재력 바로가기</b> — 능력치 탭의 빠른 성장 버튼에 <b>💎 잠재력</b>이 함께 추가되었습니다. 잠재력은 카드마다 <code>pot: [0,0,0,0,0]</code>(A~E)로 저장되며 OVR·팀 전력에도 반영됩니다.',
        '🔁 <b>기존 저장 자동 호환</b> — v1.3.1 저장의 모든 카드에 잠재력 <code>[0,0,0,0,0]</code>을, 재화에 잠재력 배지 인벤토리(A~E × 하급~최상급)를 자동으로 채워 잃는 카드·재화 없이 이어서 플레이합니다.'
      ]
    },
    {
      version: 'v1.3.1', date: '2026-12-29', title: '홈 쿠폰 코드 입력 · 첫 쿠폰 2026Legend!',
      items: [
        '🎟 <b>홈 화면 쿠폰 버튼 (신규)</b> — 홈 아래 <b>스카우트</b> 버튼 오른쪽에 작고 깔끔한 <b>🎟 쿠폰</b> 버튼을 추가했습니다. 누르면 쿠폰 코드 입력창이 열립니다.',
        '🎁 <b>첫 쿠폰 코드 — 2026Legend</b> (저장당 1회) — 등록하면 <b>P 20,260 · ₩2,026만 · 스카우트권 2장 · 돌파권 1장 · 훈련카드 3장 · 강화카드 3장</b>을 즉시 지급합니다!',
        '🔤 <b>대소문자·앞뒤 공백 무시</b> — <code>2026legend</code> · <code>2026Legend</code> · <code> 2026LEGEND </code> 모두 같은 쿠폰으로 인식합니다.',
        '💬 <b>명확한 안내</b> — 없는 코드는 오류, 이미 사용한 쿠폰은 사용 완료 안내를 보여 주고, 등록 성공 시 보상 팝업이 뜹니다. 사용한 쿠폰은 모달 아래 목록에 남습니다.',
        '🔁 <b>기존 저장 자동 호환</b> — v1.3.0 저장에도 쿠폰 사용 기록(<code>save.coupons</code>)이 빈 목록으로 자동 추가되어 그대로 이어서 플레이합니다.'
      ]
    },
    {
      version: 'v1.3.0', date: '2026-12-29', title: '선수관리 5칸 성장 허브 · 훈련 돌파 · 특훈 각성!',
      items: [
        '🃏 <b>선수관리 탭 전면 개편 — 5칸 성장 허브</b> — 선수관리 탭을 열면 <b>훈련 · 훈련 돌파 · 강화 · 한계 돌파 · 특훈</b> 5칸 그리드가 나옵니다. 왼쪽 세로 <b>훈련 → 강화</b>, 가운데 세로 <b>훈련 돌파 → 한계 돌파</b>, 오른쪽은 두 줄을 꽉 채우는 <b>특훈</b> 큰 칸!',
        '👉 <b>칸을 누르면 보유 선수 카드가 전부 열립니다</b> — 전체 / 타자 / 투수 · 카드 종류(라이브·임팩트·시그니처·골든글러브·올스타·국가대표) 필터와 <b>OVR 높은 순 / 연도 최신 순</b> 정렬로 모든 보유 카드 중 한 명을 고르면, 그 선수의 해당 성장 화면으로 바로 들어갑니다.',
        '📈 <b>훈련 돌파 (신규)</b> — 최대 훈련 레벨을 <b>+2씩 확장</b> (최대 5회 · +10 LV). 비용은 <b>포인트 2,000 × 회차 + 돌파권 1장 또는 같은 선수 다른 카드 1장</b>. 1회차 2,000P → 5회차 10,000P. 최대 훈련은 ★별 기본 + 한계 돌파 + 훈련 돌파로 계산됩니다.',
        '🌟 <b>특훈 (신규)</b> — <b>Lv.0 → 5</b>, 레벨당 <b>모든 능력치 +2</b> (최대 +10). 비용은 <b>포인트 3,000 × 다음 레벨 + (같은 선수 다른 카드 1장 / 돌파권 1장 / 레전드 코인 5개)</b>. 특훈한 카드에는 금빛·보랏빛 <b>특훈 Lv.X</b> 배지가 붙습니다!',
        '🔎 <b>성장 화면에서 바로 확인</b> — 각 성장 화면은 선택 선수 카드와 현재 능력치를 보여 주고, <b>능력치 미리보기(현재 → 이후, OVR 변화)</b>를 실시간 표시합니다. 화면 아래 칩으로 같은 선수의 다른 성장으로 바로 이동할 수 있습니다.',
        '⚡ <b>카드 상세 모달 유지 + 빠른 성장</b> — 홈 팀 에이스 카드·라인업에서 카드를 눌러 여는 기존 상세 모달은 그대로 동작하며, 능력치 탭에 <b>5칸 성장 화면으로 바로가기</b> 버튼이 추가되었습니다.',
        '🔁 <b>기존 저장 자동 호환</b> — v1.2.3 저장의 모든 카드에 <b>훈련 돌파(0~5) · 특훈(0~5)</b> 기본값을 자동으로 채워 잃는 카드 없이 이어서 플레이합니다.'
      ]
    },
    {
      version: 'v1.2.3', date: '2026-12-29', title: '특별 소집 통일 · 업적 3탭 · 우승 레전드 승부 이벤트 · 특별 상점!',
      items: [
        '🎯 <b>스카우트 정리</b> — <b>골든글러브 스카우트를 삭제</b>했습니다. 스카우트는 <b>라이브 · 시즌 무작위 · 임팩트</b> 3종만 남았습니다.',
        '🎖 <b>특별 소집 허브 (3탭)</b> — <b>🇰🇷 국가대표 소집</b> · <b>🥇 골든글러브 소집</b> · <b>⭐ 올스타 소집</b>이 하나의 페이지로 통일되었습니다. 골든글러브·올스타는 <b>팩이 아니라 소집 단계</b>를 거쳐 획득합니다!<br>· 국가대표: 기본 카드 + P 20,000 + ₩1,000만 + 재료 카드 2장 → 국가대표 ★5<br>· 골든글러브: 골든글러브 수상 선수의 기본 카드 + P 15,000 + ₩800만 + 재료 카드 2장 (+ 선택 <b>골든 배지</b>) → 골든글러브 ★5<br>· 올스타: 올스타 선수의 기본 카드 + P 12,000 + ₩600만 + 재료 카드 1장 (+ 선택 <b>올스타 배지</b>) → 올스타 ★5<br>배지 아이템을 함께 넣으면 재료 카드 1장을 면제합니다.',
        '🏆 <b>업적 전면 개편 — 진짜 업적 3탭</b> — 가이드 미션을 빼고 <b>경험 · 플레이 · 달성</b> 3탭으로 나눴습니다. 각 업적은 진행도 바(cur / target) · 보상(P · ₩ · 스카우트권 · 훈련/강화카드 · 돌파권 · 레전드 코인 등) · <b>[받기]</b> 버튼을 가집니다. 홈의 업적 버튼 알림 점도 3탭 전체에서 받을 수 있는 업적을 표시합니다.',
        '🏆 <b>이벤트 — 우승 레전드 승부 (기간 ~ 2027.01.17)</b> — 실제 KBO 한국시리즈 우승팀·우승 시즌 라인업과 붙는 10단계 난이도!<br>· <b>매우쉬움(OVR 40) → 쉬움(50) → 보통(60) → 약간어려움(70) → 어려움(80) → 매우어려움(90) → 마스터3(100) → 마스터2(110) → 마스터1(120) → 월드마스터(130)</b><br>· 상대: 2018 SK · 2019 두산 · 2020 NC · 2021 KT · 2022 SSG · 2023 LG · 2024 KIA · 2025 LG · 2016 두산 · 2017 KIA<br>· 기존 <b>탑다운 라이브 중계</b>로 관전하거나 빠른 시뮬로 바로 결과를 받습니다. 승리 시 <b>레전드 코인</b>(10 → 350) + <b>랜덤박스</b>, 패배 시 약 30% 위로 코인!',
        '🛒 <b>특별 상점 (레전드 코인 상점)</b> — 상점의 <b>일반 상점 / 특별 상점</b> 서브탭과 우승 레전드 승부 안에서 들어올 수 있습니다. <b>레전드 코인</b>으로 훈련 카드 묶음 · 강화 카드 묶음 · 돌파권 · 스카우트권 · 포인트 주머니 · 자금 가방 · 랜덤박스 · 골든 배지 · 올스타 배지를 구매합니다. <b>골든글러브 · 올스타 카드 팩은 없습니다!</b>',
        '🎁 <b>랜덤박스</b> — 승리로 받거나 특별 상점에서 구매한 랜덤박스를 열면 P · ₩ · 훈련/강화카드 · 돌파권 · 스카우트권 · 골든/올스타 배지 · 보너스 레전드 코인이 랜덤으로 나옵니다.',
        '🔁 <b>기존 저장 자동 호환</b> — v1.2.2 저장에 새 재화(레전드 코인 · 랜덤박스 · 골든 배지 · 올스타 배지)와 업적 기록을 자동으로 채워 그대로 이어서 플레이합니다.'
      ]
    },
    {
      version: 'v1.2.2', date: '2026-12-29', title: '경기 종료 승리팀만 골드 · 선수 이름 전체 표시 · 실제 액션 사진!',
      items: [
        '🐛 <b>하이라이트 관전 승패 색 버그 수정</b> — 경기가 끝난 뒤 결과 화면이 <b>원정 승리</b>일 때 진 팀(홈)에 골드색이 칠해지고 이긴 팀(원정)이 회색으로 보이던 문제를 고쳤습니다. 승패를 "내 팀 승리 여부"가 아니라 <b>양 팀 점수</b>로 판정하도록 바꿔, 이제 <b>이긴 팀만 골드</b> · 진 팀은 뮤트(흰/회색) · 무승부는 양 팀 중립입니다.',
        '🏁 <b>중계 스코어보드 종료 표시</b> — 경기 중에는 <b>공격 중인 팀</b>만 은은하게 표시하고, <b>경기 종료</b> 배지가 뜬 뒤에는 <b>이긴 팀만</b> 골드로 빛납니다. 라인스코어의 R 열과 팀명도 승리팀만 골드, 진 팀은 뮤트!',
        '📝 <b>선수 이름 전체 표시 (앞 2글자 자르기 제거)</b> — 주자 다이아몬드 이름표가 `카스`·`알칸`처럼 두 글자로 잘리던 문제를 없앴습니다. 이제 <b>카스트로 · 알칸타라 · 에르난데스</b>처럼 4~5글자도 전체 이름으로 표시하고, 이름 길이에 따라 글자 크기를 자동으로 줄여(<b>len-2~len-6</b>) 잘리거나 줄바꿈되지 않습니다. 3글자는 기본 크기 그대로!',
        '⚾ <b>캔버스 필드 이름표</b> — 경기장 위 타자·주자 마커 아래에도 전체 이름을 표시합니다 (3글자 기본, 4~5글자 이상은 자동 축소).',
        '🖼 <b>실제 타격·투구 활동 사진 (7명)</b> — Wikimedia Commons에서 HTTP 200 이미지로 검증한 <b>류현진 · 이승엽 · 이대호 · 김광현 · 손아섭 · 오승환 · 이범호</b>의 실제 투구·타격 활동 사진을 해당 선수 카드에 적용했습니다. 나머지 선수는 그대로 KBO 공식 시즌/레전드 사진이며, 사진이 실패하면 기존 KBO 공식 사진 → 이름 폴백 순서로 자동 대체되어 깨진 이미지는 0장입니다.'
      ]
    },
    {
      version: 'v1.2.1', date: '2026-12-29', title: '라이브 카드 성급별 분리 — ★1~★5 각각 별도 카드! (총 5,344장)',
      items: [
        '🃏 <b>라이브 카드 성급 분리</b> — 1982~2026 <b>798명</b>의 (시즌, 선수)마다 <b>★1 · ★2 · ★3 · ★4 · ★5 각각 별도 카드</b>로! (798 × 5 = <b>3,990장</b>) 성급 승급은 없고, 카드마다 성급·능력치가 그 성급에 맞게 <b>고정</b>됩니다.',
        '⚡ <b>총 카드 5,344장</b> — 라이브 3,990 · 임팩트 798 · 시그니처 106 · 골든글러브 353 · 올스타 20 · 국가대표 77.',
        '🎯 <b>스카우트</b> — 라이브는 3,990종, 시즌 무작위는 2026 제외 3,035종에서 <b>★1 40% · ★2 25% · ★3 18% · ★4 11% · ★5 6%</b> 확률로 성급을 먼저 뽑고, 그 성급의 카드를 지급합니다. 임팩트(798종 · ★4)·골든글러브(353종 · ★5)는 그대로!',
        '📚 <b>도감</b> — <b>성급 필터</b>(전체 · ★1 · ★2 · ★3 · ★4 · ★5) 추가! 라이브 카드는 정확한 단일 성급(예: ★3)으로 표시되고, 종류별 수집 수는 라이브 <b>/3,990</b>까지 정확히 집계됩니다. 120장씩 더 보기 페이징 유지.',
        '🔁 <b>기존 저장 자동 호환</b> — 이전 버전에서 저장한 라이브 카드는 같은 선수의 해당 성급 카드(예: ★3 → -s3)로 자동 이동하며, 선수단·도감 어느 쪽도 잃지 않습니다.',
        '🖼 <b>사진 없는 선수 폴백 포트레이트</b> — 두 글자(예: 유한) 대신 <b>전체 이름</b>(예: 유한준)으로 표시하고, 이름이 길면 글자 크기를 자동으로 줄입니다.'
      ]
    },
    {
      version: 'v1.2.0', date: '2026-12-29', title: '홈 화면 개편 · 5탭 내비게이션 · KBO 중계 스코어보드!',
      items: [
        '🏠 <b>홈 화면 개편</b> — 왼쪽 위 팀명·순위·<b>평균 OVR</b>, 오른쪽 위 <b>이벤트 · 업적 · 출석체크</b> 버튼, 가운데 팀 에이스 카드가 빛나는 야구장 무대, 아래 <b>스카우트</b> 버튼과 빨간 <b>플레이</b> 버튼(다음 상대 표시)!',
        '🧭 <b>하단 탭 5개</b> — <b>선수관리 · 라인업 · 홈 · 상점 · 관리</b> 순서로 재배치! 스카우트와 리그는 홈의 버튼으로 여는 <b>전용 페이지</b>(← 홈으로 돌아가기)로 이동했습니다.',
        '📝 <b>패치노트</b>는 홈 아래에서 빠지고 <b>관리 → 패치노트</b> 탭으로! 관리에는 <b>도감 · 패치노트 · 설정/도움말</b>과 국가대표 소집 바로가기가 모입니다.',
        '🎯 <b>스카우트 정리</b> — 라이브 · 시즌 무작위 · 임팩트 · 골든글러브 4종만 남겼습니다. 올스타·국가대표는 도감·선수단에 그대로 남고, 국가대표는 <b>국가대표 소집</b>으로만 획득합니다.',
        '📺 <b>하이라이트 중계 대개편</b> — KBO TV 중계 감성의 메탈 스코어보드(팀 컬러 바 · 큰 점수 · R/H/E · ▲/▼ 이닝 배지 · 1~9회 이닝 라인스코어), 발광 B/S/O 표시등, 주자 이름이 보이는 다이아몬드, 투수·타자 매치업 스트립(투구수·OVR·오늘 타격), 실시간 구속 배지, <b>홈런! · 3루타! · 2루타! · 적시타! · 삼진! · 병살타! · 이닝 종료!</b> 임팩트 배너와 홈런 화면 플래시·흔들림, 최근 중계 3줄 로그!'
      ]
    },
    {
      version: 'v1.1.0', date: '2026-12-29', title: '모든 시즌·모든 선수 라이브 1~5성 + 임팩트 1장씩!',
      items: [
        '🃏 <b>모든 시즌·모든 선수</b> — 1982~2026 <b>798명</b>의 (시즌, 선수)마다 <b>라이브(★1~5)</b> + <b>임팩트(★4)</b> 카드가 기본으로!',
        '⚡ <b>총 카드 2,152장</b> — 라이브 798 · 임팩트 798 · 시그니처 106 · 골든글러브 353 · 올스타 20 · 국가대표 77.',
        '🎯 <b>스카우트 개편</b> — 라이브 스카우트가 전 시즌 라이브(★1~5 랜덤)로 확대, <b>임팩트 스카우트</b> 신설(★4 확정 · ₩1,200만). 시즌 무작위도 ★1~5 랜덤!',
        '📚 <b>도감</b> — 종류별 정확한 수집 카운트 + 120종씩 <b>더 보기</b> 페이징으로 2,000장대도 빠르게!',
        '🐛 골든글러브·올스타·국가대표 타자 카드의 타자 판정 오류를 수정해 라인업에 정상 배치됩니다.'
      ]
    },
    {
      version: 'v1.0.0', date: '2026-12-29', title: 'KBO경영 - 더 레전드 출시',
      items: [
        '⚾ <b>KBO경영 - 더 레전드</b> — 1982~2026 시즌별 카드로 즐기는 KBO 카드 육성 감독 시뮬레이션!',
        '🃏 <b>카드 6종</b> — 라이브(★1~5) · 임팩트(★4) · 시그니처(★5) · 골든글러브(★5) · 올스타(★5 · 강화 완전 보호) · 국가대표(★5 · 태극 프레임).',
        '🎁 <b>처음 시작</b> — 감독 이름 → 구단 선택 → <b>팀 대표 은퇴 선수 1명(★5)</b> 선택 → 라이브 ★1 선수단(타자 9 + 벤치 + 선발 5 + 불펜 3) 지급!',
        '🏟 <b>탑다운 경기장 관전</b> — 경기 시작 시 스플래시로 경기장 준비 ≕ 1.2초 후, <b>탑다운 야구장 캔버스</b>에서 투구·타격·홈런 아크·주자 질주를 생중계! 1x/2x/4x 배속, 결과 바로보기.',
        '🇰🇷 <b>국가대표 소집</b> — 기본 카드 + 포인트 + 자금 + 재료 카드 2장 → 국가대표 ★5 카드로 변신!',
        '📚 <b>도감</b> — 1982~2026 전 시즌 카드 수집 현황(구단별·연도별·종류별).'
      ]
    }
  ];

  /* ------------------------------------------------------------------
     2. 유틸
     ------------------------------------------------------------------ */
  function byId(id) { return document.getElementById(id); }
  function clamp(v, lo, hi) { v = Number(v); if (isNaN(v)) v = lo; return Math.max(lo, Math.min(hi, v)); }
  function r1(v) { return Math.round(v * 10) / 10; }
  function fmtInt(n) {
    // Intl 로캘 지원과 무관하게 항상 천 단위 콤마 (예: 3,990 / 5,344)
    var v = Math.round(Number(n) || 0), neg = v < 0;
    var str = String(Math.abs(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (neg ? '-' : '') + str;
  }
  function fmtWon(n) {
    n = Number(n) || 0;
    if (n >= 100000000) { var eok = n / 100000000; return '₩' + (Math.round(eok * 10) / 10).toLocaleString('ko-KR') + '억'; }
    if (n >= 10000) return '₩' + fmtInt(n / 10000) + '만';
    return '₩' + fmtInt(n);
  }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]; }); }
  function md5(s) { var h = 0; for (var i = 0; i < s.length; i++) { h = ((h << 5) - h + s.charCodeAt(i)) | 0; } return (h >>> 0).toString(36); }
  function todayStr() { var d = new Date(); return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); }
  function shuffle(a) { for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; } return a; }
  function pick(arr) { return arr[Math.floor(Math.random() * arr.length)]; }
  function stars(n) { var s = ''; for (var i = 0; i < n; i++) s += '★'; return s; }

  // v1.2.2 — 이름 길이별 글자 크기 헬퍼 클래스 (2글자 len-2 · 3글자 len-3 · 4글자 len-4 · 5글자 len-5 · 6글자+ len-6)
  // 3글자는 기본 크기로 선명하게, 4~5+글자는 글자 크기를 줄여 잘림·줄바꿈 없이 전체 이름을 표시한다.
  function nameLenCls(name) {
    var len = String(name == null ? '' : name).length;
    if (len <= 2) return 'len-2';
    if (len === 3) return 'len-3';
    if (len === 4) return 'len-4';
    if (len === 5) return 'len-5';
    return 'len-6';
  }
  // v1.2.2 — 승패 색 클래스: 내 팀이 아니라 '양 팀 점수'로만 판정 (승 = win · 패 = lose · 무 = draw)
  function winLoseCls(score, oppScore) {
    return score > oppScore ? 'win' : (score < oppScore ? 'lose' : 'draw');
  }
  // v1.2.2 — 사진 <img>: 실패하면 1차로 기존 KBO 공식 사진(data-fb) → 그것도 실패하면 폴백 이름(noimg)으로 대체
  function photoImgHtml(photo, fallback, alt, lazy) {
    if (!photo) return '';
    return '<img src="' + esc(photo) + '"' + (fallback ? ' data-fb="' + esc(fallback) + '"' : '') + ' alt="' + esc(alt || '') + '"' + (lazy ? ' loading="lazy"' : '') + ' onerror="__kboPhotoErr(this)">';
  }

  /* ------------------------------------------------------------------
     3. 데이터
     ------------------------------------------------------------------ */
  // v1.2.2 — Wikimedia Commons에서 HTTP 200 · image/* MIME 으로 검증한 실제 타격·투구 활동 사진
  // key = '선수명|역할(B/P)'. 적용된 카드의 기존 KBO 공식 시즌/레전드 사진(photo)은 photoFallback 으로 남아
  // 이미지 로드 실패 시 1차 폴백이 된다. (깨진 이미지 0장)
  var ACTION_PHOTOS = {
    '류현진|P': { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/f/fd/Hyun_jin_Ryu_2013_NLDS.jpg/500px-Hyun_jin_Ryu_2013_NLDS.jpg', note: 'Hyun jin Ryu 2013 NLDS · CC BY-SA 2.0 · Derral Chen (Wikimedia Commons)' },
    '이승엽|B': { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/1/1f/YG-Lee-Seung-Yeop.jpg/500px-YG-Lee-Seung-Yeop.jpg', note: 'YG-Lee-Seung-Yeop · CC BY-SA 3.0 · Cake6 (Wikimedia Commons)' },
    '이대호|B': { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/4/4d/DSC08698_Dae-Ho_Lee.jpg/500px-DSC08698_Dae-Ho_Lee.jpg', note: 'DSC08698 Dae-Ho Lee · CC BY-SA 2.0 · shi_k (Wikimedia Commons)' },
    '김광현|P': { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/d/d6/SK_%ED%88%AC%EC%88%98_%EA%B9%80%EA%B4%91%ED%98%84_%EC%84%A0%EC%88%98%2C_%EC%8B%9C%EB%B2%94%EA%B2%BD%EA%B8%B0_%EB%B3%B5%EA%B7%80%EC%A0%84_%EC%82%AC%EC%A7%84_%EB%B0%A9%EC%B6%9C_%287%29.jpg/500px-SK_%ED%88%AC%EC%88%98_%EA%B9%80%EA%B4%91%ED%98%84_%EC%84%A0%EC%88%98%2C_%EC%8B%9C%EB%B2%94%EA%B2%BD%EA%B8%B0_%EB%B3%B5%EA%B7%80%EC%A0%84_%EC%82%AC%EC%A7%84_%EB%B0%A9%EC%B6%9C_%287%29.jpg', note: 'SK 김광현 시범경기 복귀전 (7) · CC BY 4.0 · MarShall (Wikimedia Commons)' },
    '손아섭|B': { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/4/49/2017_02_28_WBC_%ED%8F%89%EA%B0%80%EC%A0%84_3_%EC%86%90%EC%95%84%EC%84%AD.jpg/500px-2017_02_28_WBC_%ED%8F%89%EA%B0%80%EC%A0%84_3_%EC%86%90%EC%95%84%EC%84%AD.jpg', note: '2017 WBC 평가전 손아섭 · CC BY 4.0 · WiiWii (Wikimedia Commons)' },
    '오승환|P': { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/a0/Seung-hwan_Oh_boss.jpg/500px-Seung-hwan_Oh_boss.jpg', note: 'Seung-hwan Oh boss · CC BY-SA 4.0 · Johnmaxmena2 (Wikimedia Commons)' },
    '이범호|B': { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/f/fe/SH-Yi-Beom-ho20100605.jpg/500px-SH-Yi-Beom-ho20100605.jpg', note: 'SH-Yi-Beom-ho 20100605 · CC BY-SA 4.0 · Cake6 (Wikimedia Commons)' }
  };
  var DATA = {
    teams: [], teamById: {}, cards: [], cardByUid: {}, byType: { live: [], impact: [], signature: [], gg: [], allstar: [], national: [] },
    liveByStar: { 1: [], 2: [], 3: [], 4: [], 5: [] }, livePast: [], livePastByStar: { 1: [], 2: [], 3: [], 4: [], 5: [] },
    liveSeedStar: {}, live2026ByTeam: {}, ai2026ByTeam: {}, nationalByName: {}, ggByName: {}, allstarByName: {}, allByName: {}, years: [], aiBase: {}, counts: {}
  };

  function initData(teamsJson, playersJson) {
    DATA.teams = (teamsJson && teamsJson.teams) || [];
    DATA.counts = (playersJson && playersJson.counts) || {};
    for (var i = 0; i < DATA.teams.length; i++) DATA.teamById[DATA.teams[i].id] = DATA.teams[i];
    DATA.cards = [];
    DATA.cardByUid = {};
    DATA.byType = { live: [], impact: [], signature: [], gg: [], allstar: [], national: [] };
    DATA.liveByStar = { 1: [], 2: [], 3: [], 4: [], 5: [] };
    DATA.livePast = []; DATA.livePastByStar = { 1: [], 2: [], 3: [], 4: [], 5: [] };
    DATA.liveSeedStar = {}; DATA.live2026ByTeam = {}; DATA.ai2026ByTeam = {}; DATA.nationalByName = {}; DATA.ggByName = {}; DATA.allstarByName = {}; DATA.allByName = {};
    // v1.2.1 카드 전개 — players.json 의 compact seed(base) 798개에서
    // 모든 (시즌, 선수)마다 라이브 ★1~★5 각각 별도 카드 5장(성급 고정 · 승급 없음) + 임팩트 1장을 생성한다.
    // base[i] = [year, teamId, name, pos, role, pid, kboId, photo, photoType, ovr, baseStar, desc, note, statsArr]
    var extras = (playersJson && playersJson.cards) || [];
    var extraByUid = {};
    for (i = 0; i < extras.length; i++) extraByUid[extras[i].uid] = extras[i];
    var seeds = (playersJson && playersJson.base) || [];
    var out = [], usedExtra = {};
    function seedStats(seed) {
      var role = seed[4] === 'P' ? 'P' : 'B';
      var keys = role === 'P' ? P_KEYS : B_KEYS;
      var st = {};
      for (var s = 0; s < keys.length; s++) st[keys[s]] = seed[13][s];
      return st;
    }
    function starOvr(stats, role, star) {
      // cardCalc 와 같은 방식: 능력치에 성급 계수를 곱해 반올림한 뒤 가중 평균
      var keys = role === 'P' ? P_KEYS : B_KEYS, w = role === 'P' ? P_WEIGHT : B_WEIGHT, mult = STAR_COEF[star - 1], sum = 0;
      for (var s = 0; s < keys.length; s++) sum += r1((stats[keys[s]] || 40) * mult) * w[keys[s]];
      return Math.round(sum);
    }
    function makeLiveCard(seed, star) {
      var tid = seed[1], yr = seed[0], name = seed[2];
      var uid = 'live-' + tid + '-' + yr + '-' + seed[5] + '-s' + star;
      var role = seed[4] === 'P' ? 'P' : 'B';
      var stats = seedStats(seed);
      var tm = DATA.teamById[tid];
      return {
        uid: uid, name: name, teamId: tid, teamName: tm ? tm.name : tid, year: yr, pos: seed[3], role: role,
        cardType: 'live', star: star, fixedStar: true, ovr: starOvr(stats, role, star), baseOvr: seed[9], stats: stats,
        kboId: seed[6] || '', photo: seed[7] || '', photoType: seed[8] || 'fallback',
        desc: seed[11] || (yr + '시즌'), note: seed[12] || ''
      };
    }
    function makeSeedCard(seed, type) {
      var tid = seed[1], yr = seed[0], name = seed[2];
      var uid = type + '-' + tid + '-' + yr + '-' + seed[5];
      if (extraByUid[uid]) { usedExtra[uid] = 1; return extraByUid[uid]; }
      var role = seed[4] === 'P' ? 'P' : 'B';
      var stats = seedStats(seed);
      var tm = DATA.teamById[tid];
      var card = {
        uid: uid, name: name, teamId: tid, teamName: tm ? tm.name : tid, year: yr, pos: seed[3], role: role,
        cardType: type, star: 4, ovr: seed[9], stats: stats,
        kboId: seed[6] || '', photo: seed[7] || '', photoType: seed[8] || 'fallback',
        desc: (yr + '시즌 임팩트 카드 — ' + name), note: seed[12] || ''
      };
      return card;
    }
    for (i = 0; i < seeds.length; i++) {
      DATA.liveSeedStar['live-' + seeds[i][1] + '-' + seeds[i][0] + '-' + seeds[i][5]] = seeds[i][10] || 1;
      for (var st = 1; st <= 5; st++) out.push(makeLiveCard(seeds[i], st));
    }
    for (i = 0; i < seeds.length; i++) out.push(makeSeedCard(seeds[i], 'impact'));
    for (i = 0; i < extras.length; i++) if (!usedExtra[extras[i].uid]) out.push(extras[i]);
    DATA.cards = out;
    // v1.2.2 — 검증된 Wikimedia Commons 활동 사진 적용 (기존 KBO 공식 시즌/레전드 사진은 1차 폴백 photoFallback 으로 보존)
    for (i = 0; i < out.length; i++) {
      var apCard = ACTION_PHOTOS[out[i].name + '|' + (out[i].role === 'H' ? 'B' : out[i].role)];
      if (apCard && apCard.url) {
        if (out[i].photo && out[i].photo !== apCard.url) out[i].photoFallback = out[i].photo;
        out[i].photo = apCard.url;
        out[i].photoType = 'action-real';
        out[i].photoNote = apCard.note || '';
      }
    }
    for (i = 0; i < DATA.cards.length; i++) {
      var c = DATA.cards[i];
      if (c.role === 'H') c.role = 'B';
      DATA.cardByUid[c.uid] = c;
      if (!DATA.byType[c.cardType]) DATA.byType[c.cardType] = [];
      DATA.byType[c.cardType].push(c);
      if (!DATA.allByName[c.name]) DATA.allByName[c.name] = [];
      DATA.allByName[c.name].push(c);
      if (c.cardType === 'live') {
        DATA.liveByStar[c.star].push(c);
        if (c.year === 2026) {
          if (c.star === 1) {   // 온보딩 지급용 — 2026 라이브 ★1
            if (!DATA.live2026ByTeam[c.teamId]) DATA.live2026ByTeam[c.teamId] = [];
            DATA.live2026ByTeam[c.teamId].push(c);
          } else if (c.star === 5) {   // AI 기준 전력·AI 라인업용 — 2026 라이브 ★5
            if (!DATA.ai2026ByTeam[c.teamId]) DATA.ai2026ByTeam[c.teamId] = [];
            DATA.ai2026ByTeam[c.teamId].push(c);
          }
        } else {
          DATA.livePast.push(c);
          DATA.livePastByStar[c.star].push(c);
        }
      }
      if (c.cardType === 'national') {
        if (!DATA.nationalByName[c.name]) DATA.nationalByName[c.name] = [];
        DATA.nationalByName[c.name].push(c);
      }
      if (c.cardType === 'gg') {
        if (!DATA.ggByName[c.name]) DATA.ggByName[c.name] = [];
        DATA.ggByName[c.name].push(c);
      }
      if (c.cardType === 'allstar') {
        if (!DATA.allstarByName[c.name]) DATA.allstarByName[c.name] = [];
        DATA.allstarByName[c.name].push(c);
      }
    }
    // AI 팀 기준 전력 (2026 라이브 ★5 카드 평균 OVR — v1.1.0 의 기본 OVR 평균과 동일)
    for (i = 0; i < DATA.teams.length; i++) {
      var tid = DATA.teams[i].id;
      var list = DATA.ai2026ByTeam[tid] || [];
      var sum = 0; for (var j = 0; j < list.length; j++) sum += list[j].ovr;
      DATA.aiBase[tid] = list.length ? sum / list.length : 60;
    }
    // 연도 목록
    var ys = {}; for (i = 0; i < DATA.cards.length; i++) ys[DATA.cards[i].year] = 1;
    DATA.years = Object.keys(ys).map(Number).sort(function (a, b) { return b - a; });
  }

  function teamOf(id) { return DATA.teamById[id] || null; }
  function teamShort(id) { var t = DATA.teamById[id]; return t ? t.short : (id || '—'); }
  function teamColor(id) { var t = DATA.teamById[id]; return t ? t.color : '#64748b'; }
  function teamColor2(id) { var t = DATA.teamById[id]; return t ? t.color2 : '#1e293b'; }

  /* ------------------------------------------------------------------
     4. 저장
     ------------------------------------------------------------------ */
  var save = null;
  var ui = { tab: 'home', roster: { role: 'all', type: 'all', team: 'all', view: 'hub', mode: null, sort: 'ovr', uid: null }, league: { sub: 'stand', myOnly: false }, dex: { type: 'all', team: 'all', year: 'all', star: 'all', limit: 120 }, mgmt: { sub: 'dex' }, shop: { sub: 'normal' }, call: { tab: 'national' }, ach: { tab: 'exp' }, potDungeon: { type: null }, lineupSwapFrom: null, lineupSwapMode: false, modal: null, page: null, ob: { step: 1, manager: '', teamId: null, rep: null } };

  function defaultPotBadges() { return { A: [0, 0, 0, 0], B: [0, 0, 0, 0], C: [0, 0, 0, 0], D: [0, 0, 0, 0], E: [0, 0, 0, 0] }; }
  function normalizePotBadges(pb) {
    var out = defaultPotBadges();
    if (pb && typeof pb === 'object') {
      POT_KEYS.forEach(function (k) {
        var arr = pb[k];
        if (arr && typeof arr.length === 'number') {
          for (var i = 0; i < 4; i++) out[k][i] = Math.max(0, Math.floor(Number(arr[i]) || 0));
        }
      });
    }
    return out;
  }
  function normalizePotArr(pot) {
    var out = [0, 0, 0, 0, 0];
    if (pot && typeof pot.length === 'number') {
      for (var i = 0; i < 5; i++) out[i] = clamp(Math.floor(Number(pot[i]) || 0), 0, POT_MAX);
    }
    return out;
  }
  function defaultRes() { return { pt: 20000, cash: 40000000, tc: 6, hc: 4, lb: 2, tk: 1, lc: 0, lbox: 0, gbadge: 0, abadge: 0, potBadges: defaultPotBadges() }; }
  function defaultStat() { return { games: 0, wins: 0, losses: 0, draws: 0, trains: 0, enhances: 0, autoLineup: 0, scouts: 0, national: 0, champs: 0, ggcall: 0, ascall: 0, impact: 0, attends: 0, eventPlays: 0, maxRank: 0 }; }

  function newSave(manager, teamId, repUid) {
    var s = {
      v: 1, version: VERSION, manager: manager, teamId: teamId, createdAt: Date.now(),
      res: defaultRes(),
      roster: [], nextUid: 1,
      lineup: { batters: [null, null, null, null, null, null, null, null, null], sp: [null, null, null, null, null], rp: [null, null] },
      dex: {},
      league: null,
      attend: { last: '', streak: 0, day: 0 },
      missions: { claimed: {} },
      ach: { claimed: {} },
      coupons: {},
      eventWins: 0,
      stat: defaultStat(),
      seasonNo: 1
    };
    save = s;
    // 팀 대표 은퇴 선수 1명 (★5)
    if (repUid && DATA.cardByUid[repUid]) addCard(repUid, 5, true);
    // 기본 라이브 ★1 선수단 (타자 9 + 벤치 2 + 선발 5 + 불펜 3 = 19)
    var live = DATA.live2026ByTeam[teamId] || [];
    for (var i = 0; i < live.length; i++) addCard(live[i].uid, 1, true);
    saveGame();
    return s;
  }

  function saveGame() {
    if (!save) return;
    try { localStorage.setItem(SAVE_KEY, JSON.stringify(save)); } catch (e) {}
  }

  function loadSave() {
    try {
      var raw = localStorage.getItem(SAVE_KEY);
      if (!raw) return null;
      var s = JSON.parse(raw);
      if (!s || !s.teamId || !DATA.teamById[s.teamId]) return null;
      // v1.2.1 저장 마이그레이션 — 이전 버전의 라이브 카드(live-{team}-{year}-{pid})를
      // 같은 선수의 해당 성급 카드(live-...-s{star})로 옮긴다. (성급 고정 · 승급 없음 · 잃는 카드 0장)
      var oldLiveRe = /^live-([a-z]+)-(\d{4})-([0-9A-Za-z]+)$/;
      var oldStars = {};   // 옛 라이브 UID → { 성급: true }
      (s.roster || []).forEach(function (c) {
        if (!c || !c.card) return;
        if (!DATA.cardByUid[c.card] && oldLiveRe.test(c.card)) {
          var st0 = clamp(parseInt(c.star, 10) || 1, 1, 5);
          var nu = c.card + '-s' + st0;
          if (DATA.cardByUid[nu]) {
            if (!oldStars[c.card]) oldStars[c.card] = {};
            oldStars[c.card][st0] = true;
            c.card = nu; c.star = st0;
          }
        }
      });
      // 도감 키도 같은 규칙으로 이동 (로스터에 남은 성급이 있으면 그 성급들로, 없으면 예전 기본 성급으로)
      var dex0 = s.dex || {}, dex1 = {};
      Object.keys(dex0).forEach(function (k) {
        if (DATA.cardByUid[k]) { dex1[k] = true; return; }
        if (oldLiveRe.test(k)) {
          var stars0 = oldStars[k] ? Object.keys(oldStars[k]) : [String(DATA.liveSeedStar[k] || 1)];
          for (var z = 0; z < stars0.length; z++) { var nk = k + '-s' + stars0[z]; if (DATA.cardByUid[nk]) dex1[nk] = true; }
        }
      });
      s.dex = dex1;
      s.res = s.res || defaultRes();
      var dRes = defaultRes();
      Object.keys(dRes).forEach(function (k) { if (k === 'potBadges') return; if (typeof s.res[k] !== 'number' || isNaN(s.res[k])) s.res[k] = dRes[k]; });
      // v1.4.0 — 잠재력 배지 인벤토리(A~E × 하급~최상급) 기본값·정규화 (기존 저장은 모두 0으로 시작)
      s.res.potBadges = normalizePotBadges(s.res.potBadges);
      s.roster = (s.roster || []).filter(function (c) { return c && DATA.cardByUid[c.card]; });
      // v1.2.1 — 모든 카드 성급은 데이터 카드의 고정 성급으로 맞춘다
      // v1.3.0 — 훈련 돌파(trainCapBonus 0~5) · 특훈(spTrainLv 0~5) 기본값 마이그레이션
      // v1.4.0 — 잠재력 pot: [0,0,0,0,0] (A~E, 기본 E=0) 기본값 마이그레이션
      s.roster.forEach(function (c) {
        c.star = DATA.cardByUid[c.card].star; s.dex[c.card] = true;
        c.trainCapBonus = (typeof c.trainCapBonus === 'number' && !isNaN(c.trainCapBonus)) ? clamp(Math.floor(c.trainCapBonus), 0, TRAIN_BREAK_MAX) : 0;
        c.spTrainLv = (typeof c.spTrainLv === 'number' && !isNaN(c.spTrainLv)) ? clamp(Math.floor(c.spTrainLv), 0, SPECIAL_MAX) : 0;
        c.pot = normalizePotArr(c.pot);
      });
      s.lineup = s.lineup || { batters: [null, null, null, null, null, null, null, null, null], sp: [null, null, null, null, null], rp: [null, null] };
      if (!s.lineup.batters || s.lineup.batters.length !== 9) s.lineup.batters = [null, null, null, null, null, null, null, null, null];
      if (!s.lineup.sp || s.lineup.sp.length !== 5) s.lineup.sp = [null, null, null, null, null];
      if (!s.lineup.rp || s.lineup.rp.length !== 2) s.lineup.rp = [null, null];
      // clean lineup references
      var uids = {}; for (var i = 0; i < s.roster.length; i++) uids[s.roster[i].uid] = 1;
      s.lineup.batters = s.lineup.batters.map(function (u) { return u && uids[u] ? u : null; });
      // v1.6.0 — 타순(1~9번) = batters 배열 순서. 같은 카드가 두 타순에 중복되지 않게 정리(기존 저장 손실 없음)
      var seenBat = {};
      s.lineup.batters = s.lineup.batters.map(function (u) { if (!u) return null; if (seenBat[u]) return null; seenBat[u] = 1; return u; });
      s.lineup.sp = s.lineup.sp.map(function (u) { return u && uids[u] ? u : null; });
      s.lineup.rp = s.lineup.rp.map(function (u) { return u && uids[u] ? u : null; });
      s.attend = s.attend || { last: '', streak: 0, day: 0 };
      s.missions = s.missions || { claimed: {} };
      // v1.2.3 — 업적(3탭) · 이벤트 승리 · 새 통계 필드 마이그레이션
      if (!s.ach || typeof s.ach !== 'object') s.ach = { claimed: {} };
      if (!s.ach.claimed || typeof s.ach.claimed !== 'object') s.ach.claimed = {};
      // v1.3.1 — 쿠폰 사용 기록 기본값 (기존 저장은 빈 목록으로 시작 · 카드/자원 손실 없음)
      if (!s.coupons || typeof s.coupons !== 'object' || Object.prototype.toString.call(s.coupons) !== '[object Object]') s.coupons = {};
      if (typeof s.eventWins !== 'number' || isNaN(s.eventWins)) s.eventWins = 0;
      if (!s.stat || typeof s.stat !== 'object') s.stat = defaultStat();
      var dStat = defaultStat();
      Object.keys(dStat).forEach(function (k) { if (typeof s.stat[k] !== 'number' || isNaN(s.stat[k])) s.stat[k] = dStat[k]; });
      if (s.league && typeof s.league.rank === 'number' && s.stat.maxRank < s.league.rank) s.stat.maxRank = s.league.rank;
      if (!s.nextUid) s.nextUid = s.roster.length + 1;
      if (!s.version || s.version !== VERSION) s.version = VERSION;   // v1.0.0 저장도 UID 그대로 호환
      return s;
    } catch (e) { return null; }
  }

  /* ------------------------------------------------------------------
     5. 카드 계산 / 추가·제거
     ------------------------------------------------------------------ */
  function findCard(uid) {
    if (!save) return null;
    for (var i = 0; i < save.roster.length; i++) if (save.roster[i].uid === uid) return save.roster[i];
    return null;
  }
  function addCard(cardUid, star, silentDex) {
    var d = DATA.cardByUid[cardUid];
    if (!d || !save) return null;
    // v1.2.1 — 모든 카드 성급 고정 (라이브도 카드별 ★1~★5 별도 카드 · 승급 없음)
    var card = { uid: 'c' + (save.nextUid++), card: cardUid, star: d.star, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0, trainCapBonus: 0, spTrainLv: 0, pot: [0, 0, 0, 0, 0], failStreak: 0 };
    save.roster.push(card);
    save.dex[cardUid] = true;
    return card;
  }
  function removeCard(uid) {
    if (!save) return false;
    var idx = -1;
    for (var i = 0; i < save.roster.length; i++) if (save.roster[i].uid === uid) { idx = i; break; }
    if (idx < 0) return false;
    save.roster.splice(idx, 1);
    // lineup cleanup
    ['batters', 'sp', 'rp'].forEach(function (k) { save.lineup[k] = save.lineup[k].map(function (u) { return u === uid ? null : u; }); });
    return true;
  }

  function srcOf(c) { return DATA.cardByUid[c.card] || null; }
  function keysOf(c) { return c.role === 'P' ? P_KEYS : B_KEYS; }

  function cardCalc(c) {
    var src = srcOf(c);
    if (!src) return null;
    var type = src.cardType, spec = CARD_TYPES[type] || CARD_TYPES.live;
    var star = clamp(src.star, 1, 5);   // v1.2.1 — 카드 성급 고정
    var mult = STAR_COEF[star - 1] * spec.coef;
    var keys = src.role === 'P' ? P_KEYS : B_KEYS;
    var w = src.role === 'P' ? P_WEIGHT : B_WEIGHT;
    var base = {}, final = {}, ovrSum = 0, i, k;
    for (i = 0; i < keys.length; i++) { k = keys[i]; base[k] = r1((src.stats[k] || 40) * mult); final[k] = base[k]; }
    // 훈련 능력치
    var tAlloc = c.trainAlloc || [];
    for (i = 0; i < tAlloc.length; i++) { for (k in tAlloc[i]) if (final[k] != null) final[k] = r1(final[k] + (tAlloc[i][k] || 0)); }
    // 강화 능력치
    var eAlloc = c.enhAlloc || [];
    for (i = 0; i < eAlloc.length; i++) { for (k in eAlloc[i]) if (final[k] != null) final[k] = r1(final[k] + (eAlloc[i][k] || 0)); }
    // v1.3.0 — 특훈: 레벨당 모든 능력치 +SPECIAL_STAT_GAIN
    var spLv = clamp(Math.floor(c.spTrainLv || 0), 0, SPECIAL_MAX);
    if (spLv > 0) { for (i = 0; i < keys.length; i++) { k = keys[i]; final[k] = r1(final[k] + SPECIAL_STAT_GAIN * spLv); } }
    // v1.4.0 — 잠재력: A~E 각각의 단계가 해당 능력치에 보너스 (2단계마다 +1 — 최고 SR+에서 +12)
    var potArr = normalizePotArr(c.pot);
    for (i = 0; i < POT_DEFS.length; i++) {
      var pT = potArr[i];
      if (pT > 0) {
        var pd = POT_DEFS[i];
        var pKey = src.role === 'P' ? pd.pitStat : pd.batStat;
        if (final[pKey] != null) final[pKey] = r1(final[pKey] + potTierBonus(pT));
      }
    }
    for (i = 0; i < keys.length; i++) { k = keys[i]; ovrSum += final[k] * w[k]; }
    var capBonus = clamp(Math.floor(c.trainCapBonus || 0), 0, TRAIN_BREAK_MAX);
    var maxTrain = STAR_MAX_TRAIN[star - 1] + 2 * (c.limitLv || 0) + TRAIN_BREAK_STEP * capBonus;
    var maxEnh = ENH_MAX_BASE + (c.limitLv || 0);
    return {
      src: src, type: type, spec: spec, star: star, base: base, final: final, ovr: Math.round(ovrSum),
      maxTrain: maxTrain, maxEnh: maxEnh, trainCapBonus: capBonus, spTrainLv: spLv, pot: potArr,
      trainReq: TRAIN_REQ_BASE + 90 * c.lv,
      atMaxTrain: (c.lv || 0) >= maxTrain, atMaxEnh: (c.enh || 0) >= maxEnh,
      protect: spec.protect
    };
  }

  // v1.4.0 — 잠재력 단계 보너스: tier 1~2 → +1, 3~4 → +2 … 23~24 → +12
  function potTierBonus(tier) { return Math.floor((clamp(Math.floor(tier || 0), 0, POT_MAX) + 1) / 2); }

  // v1.4.0 — 잠재력 강화 비용. 다음 단계(target = tier+1, 1~24) 기준:
  //   target 1~5   (E→C)    : 하급   [1,2,3,4,5]
  //   target 6~11  (C+→A)   : 중급   [1,2,3,4,5,6]
  //   target 12~17 (A+→S)   : 상급   [1,2,3,4,5,6]
  //   target 18~24 (S+→SR+) : 최상급 [2,3,4,5,6,8,8]
  var POT_COST_TABLE = [[1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [2, 3, 4, 5, 6, 8, 8]];
  function potUpgradeCost(tier) {
    var cur = clamp(Math.floor(tier || 0), 0, POT_MAX);
    var target = Math.min(POT_MAX, cur + 1);
    var grade, idxInGroup;
    if (target <= 5) { grade = 0; idxInGroup = target - 1; }
    else if (target <= 11) { grade = 1; idxInGroup = target - 6; }
    else if (target <= 17) { grade = 2; idxInGroup = target - 12; }
    else { grade = 3; idxInGroup = Math.min(target - 18, 6); }
    return { target: target, grade: grade, gradeName: POT_GRADE_NAMES[grade], badges: POT_COST_TABLE[grade][idxInGroup], pt: POT_PT_STEP * (target + 1) };
  }

  function cardOvr(c) { var k = cardCalc(c); return k ? k.ovr : 0; }
  function cardAtUid(dataUid, star) {
    // 가짜 계산용 (미리보기) — v1.2.1 성급 고정
    var d = DATA.cardByUid[dataUid];
    if (!d) return null;
    return { uid: '_', card: dataUid, star: d.star, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0, trainCapBonus: 0, spTrainLv: 0, pot: [0, 0, 0, 0, 0], failStreak: 0, role: d.role };
  }

  /* ------------------------------------------------------------------
     6. 라인업 / 세트덱 / 팀 전력
     ------------------------------------------------------------------ */
  function lineupUids() {
    var out = [];
    ['batters', 'sp', 'rp'].forEach(function (k) { (save.lineup[k] || []).forEach(function (u) { if (u) out.push(u); }); });
    return out;
  }

  function teamPower() {
    if (!save) return { power: 0, avg: 0, deck: 0, deckPts: 0, deckTeams: [], batAvg: 0, spAvg: 0, rpAvg: 0, filled: 0 };
    var batSum = 0, batN = 0, spSum = 0, spN = 0, rpSum = 0, rpN = 0;
    save.lineup.batters.forEach(function (u) { var c = u && findCard(u); if (c) { batSum += cardOvr(c); batN++; } });
    save.lineup.sp.forEach(function (u) { var c = u && findCard(u); if (c) { spSum += cardOvr(c); spN++; } });
    save.lineup.rp.forEach(function (u) { var c = u && findCard(u); if (c) { rpSum += cardOvr(c); rpN++; } });
    var wSum = batN + spN + rpN * 0.5;
    var avg = wSum > 0 ? (batSum + spSum + rpSum * 0.5) / wSum : 0;
    // 세트덱: 같은 프랜차이즈 카드 2장 이상 → ★별 포인트 합산
    var byFranchise = {};
    lineupUids().forEach(function (u) {
      var c = findCard(u); if (!c) return;
      var src = srcOf(c); if (!src) return;
      if (!byFranchise[src.teamId]) byFranchise[src.teamId] = { n: 0, pts: 0 };
      byFranchise[src.teamId].n++; byFranchise[src.teamId].pts += SET_POINT[clamp(c.star, 1, 5)];
    });
    var deckPts = 0, deckTeams = [];
    for (var tid in byFranchise) if (byFranchise[tid].n >= 2) { deckPts += byFranchise[tid].pts; deckTeams.push({ id: tid, n: byFranchise[tid].n, pts: byFranchise[tid].pts }); }
    var deckBonus = r1(deckPts * DECK_BONUS_PER_PT);
    return {
      power: r1(avg + deckBonus), avg: r1(avg), deck: deckBonus, deckPts: deckPts, deckTeams: deckTeams,
      batAvg: batN ? r1(batSum / batN) : 0, spAvg: spN ? r1(spSum / spN) : 0, rpAvg: rpN ? r1(rpSum / rpN) : 0,
      filled: batN + spN + rpN
    };
  }

  function autoLineup() {
    var used = {};
    // v1.6.0 — 타순 설정 분리: 타자 9명은 OVR 상위 9명으로 채운 뒤 추천 타순으로 정렬
    var batCands = [];
    save.roster.forEach(function (c) { var s = srcOf(c); if (s && s.role === 'B') batCands.push(c); });
    batCands.sort(function (a, b) { return (cardOvr(b) - cardOvr(a)) || ((srcOf(b).year === 2026 ? 1 : 0) - (srcOf(a).year === 2026 ? 1 : 0)); });
    for (var i = 0; i < 9; i++) {
      var pickC = batCands[i] || null;
      save.lineup.batters[i] = pickC ? pickC.uid : null;
      if (pickC) used[pickC.uid] = 1;
    }
    // 선발 5
    for (i = 0; i < 5; i++) {
      var bestP = null, bs = -1;
      save.roster.forEach(function (c) { var s = srcOf(c); if (!s || s.role !== 'P' || used[c.uid]) return; var sc = cardOvr(c) + (s.pos === 'SP' ? 8 : 0); if (sc > bs) { bs = sc; bestP = c; } });
      save.lineup.sp[i] = bestP ? bestP.uid : null; if (bestP) used[bestP.uid] = 1;
    }
    // 불펜/마무리 2
    for (i = 0; i < 2; i++) {
      var bestR = null, br = -1;
      save.roster.forEach(function (c) { var s = srcOf(c); if (!s || s.role !== 'P' || used[c.uid]) return; var sc = cardOvr(c) + (s.pos === 'RP' ? 8 : 0); if (sc > br) { br = sc; bestR = c; } });
      save.lineup.rp[i] = bestR ? bestR.uid : null; if (bestR) used[bestR.uid] = 1;
    }
    recommendBattingOrder();   // v1.6.0 — 자동 편성 후 추천 타순(1~9번)으로 정렬
    save.stat.autoLineup = (save.stat.autoLineup || 0) + 1;
    saveGame();
  }

  /* ------------------------------------------------------------------
     6-B. v1.6.0 타순 설정 (1~9번) — batters 배열 순서가 곧 타순
     ------------------------------------------------------------------ */
  // 두 타순 자리(a, b)를 맞바꾼다. 빈 자리도 그대로 옮겨져 1~9번 9칸은 항상 유지.
  function swapBatSlots(a, b) {
    if (!save || !save.lineup || !save.lineup.batters) return false;
    a = Number(a); b = Number(b);
    if (a === b || a < 0 || a > 8 || b < 0 || b > 8) return false;
    var arr = save.lineup.batters;
    var t = arr[a]; arr[a] = arr[b]; arr[b] = t;
    saveGame();
    return true;
  }
  function moveBatSlot(idx, dir) {
    idx = Number(idx);
    return swapBatSlots(idx, idx + (dir < 0 ? -1 : 1));
  }
  // 탭-스왑: 첫 탭 → 강조(swapFrom), 두 번째 탭 → 맞바꾸기, 같은 줄 다시 탭 → 취소
  function batSwapTap(idx) {
    idx = Number(idx);
    if (idx < 0 || idx > 8) return { ok: false };
    if (ui.lineupSwapFrom == null) {
      ui.lineupSwapFrom = idx; render();
      return { ok: true, picked: idx };
    }
    if (ui.lineupSwapFrom === idx) {
      ui.lineupSwapFrom = null; render();
      return { ok: true, cancelled: true };
    }
    var a = ui.lineupSwapFrom; ui.lineupSwapFrom = null;
    var moved = swapBatSlots(a, idx);
    render();
    return { ok: moved, swapped: [a, idx] };
  }
  function cancelBatSwap() { ui.lineupSwapFrom = null; ui.lineupSwapMode = false; render(); }
  // 🧠 추천 타순 — 1~2번 테이블세터 · 3~5번 클린업 · 6~9번 나머지 OVR 순
  function recommendBattingOrder() {
    if (!save || !save.lineup) return { ok: false, msg: '라인업 없음' };
    var arr = save.lineup.batters;
    var items = [];
    for (var i = 0; i < 9; i++) {
      var c = arr[i] && findCard(arr[i]);
      if (!c) continue;
      var src = srcOf(c); if (!src || src.role !== 'B') continue;
      var k = cardCalc(c);
      items.push({ idx: i, c: c, ovr: k.ovr, con: k.final.con, pwr: k.final.pwr, eye: k.final.eye, spd: k.final.spd, clu: k.final.clu });
    }
    if (!items.length) return { ok: false, msg: '배치된 타자가 없습니다.' };
    var slots = [null, null, null, null, null, null, null, null, null];
    var remain = items.slice();
    function bestIx(list, fn) {
      var bi = 0, bv = -Infinity;
      for (var j = 0; j < list.length; j++) {
        var v = fn(list[j]);
        if (v > bv + 1e-9) { bv = v; bi = j; }   // 동점이면 먼저 배치된 순서 유지
      }
      return bi;
    }
    function take(slot, fn) {
      if (!remain.length) return;
      var ix = bestIx(remain, fn);
      slots[slot] = remain[ix];
      remain.splice(ix, 1);
    }
    var cleanup = function (x) { return x.pwr * 0.55 + x.clu * 0.25 + x.con * 0.20; };   // 4번
    var overall = function (x) { return x.con * 0.40 + x.pwr * 0.30 + x.clu * 0.30; };   // 3번
    var five = function (x) { return x.pwr * 0.45 + x.clu * 0.20 + x.con * 0.35; };      // 5번
    var leadoff = function (x) { return x.con * 0.35 + x.eye * 0.30 + x.spd * 0.35; };   // 1번
    var two = function (x) { return x.con * 0.45 + x.eye * 0.20 + x.spd * 0.25 + x.clu * 0.10; }; // 2번
    take(3, cleanup);   // 4번 클린업
    take(2, overall);   // 3번
    take(4, five);      // 5번
    take(0, leadoff);   // 1번 테이블세터
    take(1, two);       // 2번 테이블세터
    remain.sort(function (a, b) { return (b.ovr - a.ovr) || (a.idx - b.idx); });
    for (var sl = 5; sl < 9; sl++) { if (remain.length) slots[sl] = remain.shift(); }
    var out = [null, null, null, null, null, null, null, null, null];
    for (var q = 0; q < 9; q++) if (slots[q]) out[q] = slots[q].c.uid;
    save.lineup.batters = out;
    saveGame();
    return { ok: true, order: out.slice(), names: out.map(function (u) { var cc = u && findCard(u); return cc ? srcOf(cc).name : null; }) };
  }

  /* ------------------------------------------------------------------
     7. 리그 일정 / 경기 시뮬레이션
     ------------------------------------------------------------------ */
  function aiPowerFor(teamId, rankIdx) {
    var base = DATA.aiBase[teamId] || 60;
    return r1(44 + rankIdx * 1.8 + (base - 60) * 0.35);
  }

  function myPowerFor(teamId) {
    if (teamId === save.teamId) return teamPower().power;
    var lg = save.league;
    return aiPowerFor(teamId, lg ? lg.rank : 0);
  }

  function roundRobinPairings(teamIds) {
    // 10팀 원형 대진 — 9라운드 (5경기씩)
    var t = teamIds.slice();
    var n = t.length, rounds = [];
    for (var r = 0; r < n - 1; r++) {
      var pairs = [];
      for (var i = 0; i < n / 2; i++) {
        var a = t[i], b = t[n - 1 - i];
        if (i === 0 && r % 2 === 1) { var tmp = a; a = b; b = tmp; }
        pairs.push({ home: a, away: b });
      }
      rounds.push(pairs);
      // rotate: keep first fixed
      var last = t.pop(); t.splice(1, 0, last);
    }
    return rounds;
  }

  function newLeague(rankIdx, seasonNo) {
    var teamIds = DATA.teams.map(function (t) { return t.id; });
    var total = RANK_GAMES[Math.floor(rankIdx / 3)];
    var base = roundRobinPairings(teamIds);
    var schedule = [];
    for (var r = 0; r < total; r++) {
      var src = base[r % base.length];
      var flip = Math.floor(r / base.length) % 2 === 1;
      var round = src.map(function (p) {
        return flip ? { home: p.away, away: p.home, played: false, hs: 0, as: 0, live: false } : { home: p.home, away: p.away, played: false, hs: 0, as: 0, live: false };
      });
      schedule.push(round);
    }
    var teams = {};
    teamIds.forEach(function (id) { teams[id] = { w: 0, l: 0, d: 0, rf: 0, ra: 0 }; });
    return {
      rank: rankIdx, seasonNo: seasonNo || 1, year: 2026,
      total: total, round: 0, schedule: schedule, teams: teams,
      results: [], postseason: null, champion: null, finished: false,
      myBatters: {}, myPitchers: {}, // 누적 기록
      awards: null
    };
  }

  function ensureLeague() {
    if (!save.league) save.league = newLeague(0, 1);
    return save.league;
  }

  function standings() {
    var lg = save.league;
    var arr = DATA.teams.map(function (t) {
      var s = lg.teams[t.id] || { w: 0, l: 0, d: 0, rf: 0, ra: 0 };
      var g = s.w + s.l + s.d;
      return { id: t.id, name: t.short, full: t.name, color: t.color, w: s.w, l: s.l, d: s.d, g: g, pct: g ? (s.w + s.d * 0.5) / g : 0, rf: s.rf, ra: s.ra, diff: s.rf - s.ra };
    });
    arr.sort(function (a, b) { return (b.pct - a.pct) || (b.w - a.w) || (b.diff - a.diff) || a.name.localeCompare(b.name); });
    for (var i = 0; i < arr.length; i++) arr[i].rank = i + 1;
    return arr;
  }

  /* ---- 팀 라인업(선수 명단) 가져오기 ---- */
  function myLineupPlayers() {
    var out = { batters: [], sp: [], rp: [] };
    save.lineup.batters.forEach(function (u, i) {
      var c = u && findCard(u);
      // v1.6.0 — 배열 순서(i)가 곧 타순(1~9번). 포지션은 카드의 원래 포지션.
      if (c) { var k = cardCalc(c); out.batters.push({ name: srcOf(c).name, pos: srcOf(c).pos, order: i + 1, slot: (i + 1) + '번', ovr: k.ovr }); }
      else out.batters.push({ name: '—', pos: '—', order: i + 1, slot: (i + 1) + '번', ovr: 45 });
    });
    save.lineup.sp.forEach(function (u) { var c = u && findCard(u); out.sp.push({ name: c ? srcOf(c).name : '—', pos: 'SP', ovr: c ? cardCalc(c).ovr : 45 }); });
    save.lineup.rp.forEach(function (u) { var c = u && findCard(u); out.rp.push({ name: c ? srcOf(c).name : '—', pos: 'RP', ovr: c ? cardCalc(c).ovr : 45 }); });
    return out;
  }

  function aiLineupPlayers(teamId) {
    var list = DATA.ai2026ByTeam[teamId] || [];
    var bs = list.filter(function (c) { return c.role === 'B'; }).sort(function (a, b) { return b.ovr - a.ovr; }).slice(0, 9);
    var ps = list.filter(function (c) { return c.role === 'P'; }).sort(function (a, b) { return b.ovr - a.ovr; });
    while (bs.length < 9) bs.push({ name: '선수', pos: 'DH', ovr: 55 });
    var sp = ps.filter(function (c) { return c.pos === 'SP'; });
    var rp = ps.filter(function (c) { return c.pos === 'RP'; });
    while (sp.length < 5) sp.push({ name: '선수', pos: 'SP', ovr: 55 });
    while (rp.length < 2) rp.push({ name: '선수', pos: 'RP', ovr: 55 });
    var scale = 1; // AI power handled separately
    return {
      batters: bs.map(function (c, i) { return { name: c.name, pos: c.pos, order: i + 1, slot: (i + 1) + '번', ovr: c.ovr }; }),
      sp: sp.slice(0, 5).map(function (c) { return { name: c.name, pos: 'SP', ovr: c.ovr }; }),
      rp: rp.slice(0, 2).map(function (c) { return { name: c.name, pos: 'RP', ovr: c.ovr }; })
    };
  }

  /* ---- 경기 시뮬레이션 (이닝·타석 단위) ---- */
  function simulateGame(homeId, awayId, opts) {
    opts = opts || {};
    var homePow = opts.homePow != null ? opts.homePow : r1(myPowerFor(homeId) + 1.0);
    var awayPow = opts.awayPow != null ? opts.awayPow : myPowerFor(awayId);   // 홈 어드밴티지 +1.0
    var homePlay = opts.homePlay || (homeId === save.teamId ? myLineupPlayers() : aiLineupPlayers(homeId));
    var awayPlay = opts.awayPlay || (awayId === save.teamId ? myLineupPlayers() : aiLineupPlayers(awayId));
    var homeT = teamOf(homeId), awayT = teamOf(awayId);
    var lines = { away: [], home: [] };
    var box = { away: null, home: null };
    var plays = [];
    var st = { inn: 1, half: 'T', outs: 0, bases: [false, false, false], b: 0, s: 0 };

    function makeBox(players, teamId, pow) {
      return {
        teamId: teamId, name: teamShort(teamId),
        batters: players.batters.map(function (p, i) { return { idx: i, order: p.order || (i + 1), name: p.name, pos: p.pos, ovr: p.ovr || 0, ab: 0, r: 0, h: 0, hr: 0, rbi: 0, bb: 0, so: 0 }; }),
        pitchers: [
          { name: players.sp[0] ? players.sp[0].name : '선발', ovr: players.sp[0] ? (players.sp[0].ovr || 0) : 0, ip: 0, h: 0, r: 0, er: 0, bb: 0, so: 0, role: 'SP' },
          { name: players.rp[1] ? players.rp[1].name : (players.rp[0] ? players.rp[0].name : '마무리'), ovr: players.rp[1] ? (players.rp[1].ovr || 0) : (players.rp[0] ? (players.rp[0].ovr || 0) : 0), ip: 0, h: 0, r: 0, er: 0, bb: 0, so: 0, role: 'RP' }
        ],
        runs: 0, hits: 0, errs: 0
      };
    }
    box.home = makeBox(homePlay, homeId, homePow);
    box.away = makeBox(awayPlay, awayId, awayPow);

    var awayScore = 0, homeScore = 0;
    var batterIdx = { T: 0, B: 0 };
    var maxInn = 12;

    function curOffBox() { return st.half === 'T' ? box.away : box.home; }
    function curDefBox() { return st.half === 'T' ? box.home : box.away; }
    function offPow() { return st.half === 'T' ? awayPow : homePow; }
    function defPow() { return st.half === 'T' ? homePow : awayPow; }
    function curPitcher() {
      var bb = curDefBox();
      if (st.inn <= 6) return bb.pitchers[0];
      return bb.pitchers[1];
    }

    function newInn() {
      st.outs = 0; st.bases = [false, false, false]; st.b = 0; st.s = 0;
    }

    function pushPlay(type, text, extra) {
      var p = {
        n: plays.length + 1, inn: st.inn, half: st.half, outs: st.outs,
        bases: st.bases.slice(), b: st.b, s: st.s,
        away: awayScore, home: homeScore,
        type: type, text: text
      };
      if (extra) for (var k in extra) p[k] = extra[k];
      p.ah = box.away.hits; p.hh = box.home.hits; p.ae = box.away.errs; p.he = box.home.errs;
      plays.push(p);
      return p;
    }

    function simHalf() {
      newInn();
      var runsThisInning = 0;
      var off = curOffBox(), def = curDefBox();
      var ratio = clamp(offPow() / defPow(), 0.70, 1.35);
      var pK = clamp(0.215 / Math.pow(ratio, 0.7), 0.08, 0.40);
      var pBB = clamp(0.085 * Math.pow(ratio, 0.5), 0.035, 0.16);
      var pHBP = 0.010;
      var pHR = clamp(0.030 * Math.pow(ratio, 1.7), 0.006, 0.085);
      var pH2 = clamp(0.046 * Math.pow(ratio, 1.2), 0.015, 0.10);
      var pH3 = clamp(0.007 * Math.pow(ratio, 1.0), 0.002, 0.02);
      var pH1 = clamp(0.150 * Math.pow(ratio, 0.9), 0.07, 0.24);
      var pErr = 0.010;

      while (st.outs < 3) {
        var bi = batterIdx[st.half];
        var bat = off.batters[bi];
        var pit = curPitcher();
        var roll = Math.random();
        var type = null, moves = [], runs = 0, text = '', hitPos = null, rbi = 0, isHit = false;

        // 깔끔한 확률 분배
        var acc = 0;
        function hitProb(x) { acc += x; return roll < acc; }
        if (hitProb(pK)) type = 'K';
        else if (hitProb(pBB)) type = 'BB';
        else if (hitProb(pHBP)) type = 'HBP';
        else if (hitProb(pHR)) type = 'HR';
        else if (hitProb(pH2)) type = 'H2';
        else if (hitProb(pH3)) type = 'H3';
        else if (hitProb(pH1)) type = 'H1';
        else if (hitProb(pErr)) type = 'ERR';
        else type = 'OUT';

        // ---- 처리 ----
        var b1 = st.bases[0], b2 = st.bases[1], b3 = st.bases[2];
        if (type === 'K') {
          st.outs++; bat.ab++; bat.so++; pit.so++; st.s = 0; st.b = 0;
          text = '⚾ ' + pit.name + ', ' + bat.name + ' 삼진! (' + (st.outs) + '아웃)';
        } else if (type === 'BB' || type === 'HBP') {
          bat.bb++;
          if (!b1) { st.bases = [true, b2, b3]; }
          else if (!b2) { st.bases = [true, true, b3]; moves.push({ from: '1', to: '2' }); }
          else if (!b3) { st.bases = [true, true, true]; moves.push({ from: '1', to: '2' }); moves.push({ from: '2', to: '3' }); }
          else { st.bases = [true, true, true]; runs = 1; moves.push({ from: '1', to: '2' }); moves.push({ from: '2', to: '3' }); moves.push({ from: '3', to: 'H' }); }
          moves.push({ from: 'B', to: '1' });
          text = (type === 'BB' ? '🚶 ' : '💢 ') + bat.name + (type === 'BB' ? ' 볼넷' : ' 몸에 맞는 공') + (runs ? ' — 밀어내기 1점!' : '');
          pit.bb++;
        } else if (type === 'HR') {
          runs = 1 + (b1 ? 1 : 0) + (b2 ? 1 : 0) + (b3 ? 1 : 0);
          rbi = runs;
          if (b3) moves.push({ from: '3', to: 'H' });
          if (b2) moves.push({ from: '2', to: 'H' });
          if (b1) moves.push({ from: '1', to: 'H' });
          moves.push({ from: 'B', to: 'H' });
          st.bases = [false, false, false];
          isHit = true; bat.ab++; bat.h++; bat.hr++; bat.r++; bat.rbi += runs;
          var nsa = st.half === 'T' ? awayScore + runs : awayScore, nsh = st.half === 'B' ? homeScore + runs : homeScore;
          text = '🔥 ' + bat.name + ' ' + (runs === 1 ? '솔로 홈런!' : runs + '점 홈런!') + ' (' + nsa + '-' + nsh + ')';
          hitPos = { kind: 'HR' };
        } else if (type === 'H2') {
          isHit = true; bat.ab++; bat.h++;
          var r2 = 0;
          if (b3) { r2++; moves.push({ from: '3', to: 'H' }); }
          if (b2) { r2++; moves.push({ from: '2', to: 'H' }); }
          if (b1) { if (st.outs === 2) { r2++; moves.push({ from: '1', to: 'H' }); } else moves.push({ from: '1', to: '3' }); }
          moves.push({ from: 'B', to: '2' });
          st.bases = [false, true, !!(b1 && st.outs !== 2)];
          runs = r2; rbi = r2; bat.rbi += r2;
          text = '💥 ' + bat.name + ' 2루타!' + (r2 ? ' 주자 ' + r2 + '명 홈인!' : '');
          hitPos = { kind: 'H2' };
        } else if (type === 'H3') {
          isHit = true; bat.ab++; bat.h++;
          runs = (b1 ? 1 : 0) + (b2 ? 1 : 0) + (b3 ? 1 : 0);
          if (b3) moves.push({ from: '3', to: 'H' });
          if (b2) moves.push({ from: '2', to: 'H' });
          if (b1) moves.push({ from: '1', to: 'H' });
          moves.push({ from: 'B', to: '3' });
          st.bases = [false, false, true];
          rbi = runs; bat.rbi += runs;
          text = '⚡ ' + bat.name + ' 3루타!' + (runs ? ' 주자 ' + runs + '명 홈인!' : '');
          hitPos = { kind: 'H3' };
        } else if (type === 'H1' || type === 'ERR') {
          var r1runs = 0;
          if (type === 'H1') { isHit = true; bat.ab++; bat.h++; } else { bat.ab++; off.errs++; }
          if (b3) { r1runs++; moves.push({ from: '3', to: 'H' }); }
          if (b2) { if (st.outs === 2) { r1runs++; moves.push({ from: '2', to: 'H' }); } else moves.push({ from: '2', to: '3' }); }
          if (b1) moves.push({ from: '1', to: '2' });
          moves.push({ from: 'B', to: '1' });
          st.bases = [true, !!b1, !!(b2 && st.outs !== 2)];
          runs = r1runs; rbi = type === 'H1' ? r1runs : 0; bat.rbi += rbi;
          text = (type === 'H1' ? '🏃 ' + bat.name + ' 안타!' : '😖 ' + bat.name + ' 출루 (상대 실책)') + (r1runs ? ' 주자 ' + r1runs + '명 홈인!' : '');
          hitPos = { kind: 'H1' };
        } else { // OUT
          // 희생플라이 / 병살타 체크
          var sf = (b3 && st.outs < 2 && Math.random() < 0.30);
          var dp = (!sf && b1 && st.outs < 2 && Math.random() < 0.09);
          if (sf) {
            moves.push({ from: '3', to: 'H' });
            st.bases[2] = false;
            st.outs++; bat.ab++; runs = 1; rbi = 1; bat.rbi += 1;
            text = '🕊 ' + bat.name + ' 희생플라이! 3루 주자 홈인 (' + (st.half === 'T' ? awayScore + runs : awayScore) + '-' + (st.half === 'B' ? homeScore + runs : homeScore) + ')';
            hitPos = { kind: 'OUT' };
          } else if (dp) {
            moves.push({ from: 'B', to: '1' }); moves.push({ from: '1', to: 'X' });
            st.bases[0] = false; st.outs += 2; bat.ab++;
            text = '⚾ ' + bat.name + ' 병살타! (' + st.outs + '아웃)';
            hitPos = { kind: 'OUT' };
          } else {
            st.outs++; bat.ab++;
            text = '⚾ ' + bat.name + ' ' + (Math.random() < 0.5 ? '땅볼 아웃' : '뜬공 아웃') + ' (' + st.outs + '아웃)';
            hitPos = { kind: 'OUT' };
          }
        }

        // 점수 반영
        if (runs > 0) {
          if (st.half === 'T') awayScore += runs; else homeScore += runs;
          off.runs += runs;
          // 득점한 주자의 R는 이전 타석에서 처리하지 않으므로 생략 (간단화)
          curPitcher().r += runs; curPitcher().er += runs;
        }
        if (isHit) { if (st.half === 'T') box.away.hits++; else box.home.hits++; }
        // 투수 이닝
        curPitcher().ip += 1 / 3;
        if (type === 'H1' || type === 'H2' || type === 'H3' || type === 'HR') curPitcher().h += 1;
        if (type === 'BB') curPitcher().bb += 1;

        var p = pushPlay(type, text, { runs: runs, moves: moves, batter: bat.name, batterOrder: bat.order || (bi + 1), batterPos: bat.pos, pitcher: pit.name, hitPos: hitPos });
        batterIdx[st.half] = (bi + 1) % 9;
      }
      return runsThisInning = (st.half === 'T' ? awayScore : homeScore) - (st.half === 'T' ? (lines.away.length ? lines.away.reduce(function (a, b) { return a + b; }, 0) : 0) : (lines.home.length ? lines.home.reduce(function (a, b) { return a + b; }, 0) : 0));
    }


    // 실제 이닝 진행
    var inn, guard = 0;
    for (inn = 1; inn <= maxInn; inn++) {
      st.inn = inn; st.half = 'T';
      var beforeA = awayScore;
      simHalf();
      lines.away.push(awayScore - beforeA);
      if (inn >= 9 && homeScore > awayScore) break; // 홈 리드 → 말공격 생략
      st.inn = inn; st.half = 'B';
      var beforeH = homeScore;
      simHalf();
      lines.home.push(homeScore - beforeH);
      if (inn >= 9 && homeScore > awayScore) break; // 끝내기
      if (inn >= 9 && awayScore !== homeScore) break;
      if (guard++ > 30) break;
    }

    // 파생 정보
    var homeWin = homeScore > awayScore, awayWin = awayScore > homeScore, draw = awayScore === homeScore;
    var winnerId = draw ? null : (homeWin ? homeId : awayId);
    // MVP
    var mvp = null;
    function mvpScore(b) { return b.hr * 4 + b.rbi * 2 + b.h * 1.5 + b.r * 1.2 - b.so * 0.3; }
    var cands = [];
    [box.home, box.away].forEach(function (bx) {
      if (winnerId && bx.teamId !== winnerId && !draw) return;
      bx.batters.forEach(function (b) { cands.push({ side: bx.name, name: b.name, pos: b.pos, score: mvpScore(b), line: b.h + '안타 ' + b.hr + '홈런 ' + b.rbi + '타점', batt: b }); });
    });
    if (!cands.length) {
      [box.home, box.away].forEach(function (bx) { bx.batters.forEach(function (b) { cands.push({ side: bx.name, name: b.name, pos: b.pos, score: mvpScore(b), line: b.h + '안타 ' + b.hr + '홈런 ' + b.rbi + '타점', batt: b }); }); });
    }
    cands.sort(function (a, b) { return b.score - a.score; });
    mvp = cands[0] || null;

    return {
      homeId: homeId, awayId: awayId, homeName: opts.homeName || homeT.short, awayName: opts.awayName || awayT.short,
      homeFull: opts.homeFull || homeT.name, awayFull: opts.awayFull || awayT.name,
      homeColor: homeT.color, awayColor: awayT.color,
      hs: homeScore, as: awayScore, winnerId: winnerId, draw: draw,
      lines: lines, plays: plays, box: { home: box.home, away: box.away }, mvp: mvp,
      totalInn: lines.home.length || lines.away.length
    };
  }

  /* ------------------------------------------------------------------
     8. 리그 진행 (정규시즌 · 포스트시즌 · 시즌 종료)
     ------------------------------------------------------------------ */
  function nextMyGame() {
    var lg = save.league;
    if (lg.finished) return null;
    // 포스트시즌
    if (lg.postseason) return nextPostseasonGame();
    if (lg.round >= lg.total) return null;
    var round = lg.schedule[lg.round];
    for (var i = 0; i < round.length; i++) {
      if (!round[i].played && (round[i].home === save.teamId || round[i].away === save.teamId)) {
        return { mode: 'regular', round: lg.round, index: i, homeId: round[i].home, awayId: round[i].away, g: round[i] };
      }
    }
    return null;
  }

  function beginPostseason() {
    var lg = save.league;
    var st = standings();
    var g = RANKS[lg.rank].group;
    if (g < HAS_POSTSEASON_FROM_GROUP) {
      // 루키 리그: 정규시즌 1위 = 우승
      finishSeason(st[0].id);
      return;
    }
    var top4 = st.slice(0, 4).map(function (x) { return x.id; });
    lg.postseason = {
      stage: 'sf',
      series: [
        { a: top4[0], b: top4[3], wa: 0, wb: 0, need: 2, games: [], done: false, label: '4강' },
        { a: top4[1], b: top4[2], wa: 0, wb: 0, need: 2, games: [], done: false, label: '4강' }
      ],
      final: null, champion: null
    };
  }

  function nextPostseasonGame() {
    var ps = save.league.postseason;
    if (!ps || ps.champion) return null;
    var list = ps.stage === 'sf' ? ps.series : [ps.final];
    for (var i = 0; i < list.length; i++) {
      var s = list[i]; if (!s || s.done) continue;
      var gi = s.games.length;
      var higher = s.wa >= s.wb ? s.a : s.b;
      // 2-2-1 for best-of-5, 1-1-1 for best-of-3: 홈 경기 배정 (상위 시드 홈)
      var aHome;
      if (s.need === 2) aHome = (gi !== 1);
      else aHome = (gi !== 1 && gi !== 2);
      var homeId = aHome ? s.a : s.b, awayId = aHome ? s.b : s.a;
      if (homeId === save.teamId || awayId === save.teamId) {
        return { mode: 'post', seriesIndex: ps.stage === 'sf' ? i : 0, stage: ps.stage, homeId: homeId, awayId: awayId, series: s, gameNo: gi + 1 };
      }
      // 내 팀이 없는 시리즈는 자동 시뮬
      autoPlaySeriesGame(s, homeId, awayId);
      if (s.done) { advancePostseason(); return nextPostseasonGame(); }
      i--; // 다시 체크
    }
    advancePostseason();
    if (ps.champion) return null;
    return nextPostseasonGame();
  }

  function autoPlaySeriesGame(s, homeId, awayId) {
    var sim = simulateGame(homeId, awayId);
    recordSeriesResult(s, sim, homeId, awayId);
  }

  function recordSeriesResult(s, sim, homeId, awayId) {
    s.games.push({ home: homeId, away: awayId, hs: sim.hs, as: sim.as, winnerId: sim.winnerId });
    if (sim.winnerId === s.a) s.wa++; else if (sim.winnerId === s.b) s.wb++;
    if (s.wa >= s.need || s.wb >= s.need) s.done = true;
  }

  function advancePostseason() {
    var ps = save.league.postseason;
    if (!ps || ps.champion) return;
    if (ps.stage === 'sf') {
      if (ps.series[0].done && ps.series[1].done) {
        var w1 = ps.series[0].wa > ps.series[0].wb ? ps.series[0].a : ps.series[0].b;
        var w2 = ps.series[1].wa > ps.series[1].wb ? ps.series[1].a : ps.series[1].b;
        var st = standings();
        var order = {}; st.forEach(function (x, i) { order[x.id] = i; });
        var a = order[w1] <= order[w2] ? w1 : w2, b = order[w1] <= order[w2] ? w2 : w1;
        ps.stage = 'final';
        ps.final = { a: a, b: b, wa: 0, wb: 0, need: 3, games: [], done: false, label: '결승' };
      }
    } else if (ps.stage === 'final') {
      if (ps.final.done) {
        ps.champion = ps.final.wa > ps.final.wb ? ps.final.a : ps.final.b;
        finishSeason(ps.champion);
      }
    }
  }

  function finishSeason(championId) {
    var lg = save.league;
    lg.finished = true; lg.champion = championId; lg.postseason && (lg.postseason.champion = championId);
    var myRank = 0; standings().forEach(function (s, i) { if (s.id === save.teamId) myRank = i + 1; });
    var rankInfo = RANKS[lg.rank];
    var isChamp = championId === save.teamId;
    var reward = { pt: 8000 + lg.rank * 1500, cash: 8000000 + lg.rank * 1200000, tc: 3, hc: 2, tk: isChamp ? 2 : 1 };
    if (isChamp) { reward.pt += 15000; reward.cash += 15000000; save.stat.champs = (save.stat.champs || 0) + 1; }
    lg.awards = { champion: championId, myRank: myRank, isChamp: isChamp, reward: reward, rankedUp: false };
    applyReward(reward);
    if (isChamp && lg.rank < RANKS.length - 1) {
      lg.awards.rankedUp = true;
      lg.awards.nextRank = lg.rank + 1;
      save.stat.maxRank = Math.max(save.stat.maxRank || 0, lg.rank + 1);
    }
    saveGame();
  }

  function startNewSeason() {
    var lg = save.league;
    var nextRank = lg.awards && lg.awards.rankedUp ? lg.rank + 1 : lg.rank;
    save.seasonNo = (save.seasonNo || 1) + 1;
    save.stat.maxRank = Math.max(save.stat.maxRank || 0, nextRank);
    save.league = newLeague(nextRank, save.seasonNo);
    saveGame();
  }

  function applyReward(rw) {
    if (!rw) return;
    if (rw.pt) save.res.pt += rw.pt;
    if (rw.cash) save.res.cash += rw.cash;
    if (rw.tc) save.res.tc += rw.tc;
    if (rw.hc) save.res.hc += rw.hc;
    if (rw.lb) save.res.lb += rw.lb;
    if (rw.tk) save.res.tk += rw.tk;
    if (rw.lc) save.res.lc += rw.lc;
    if (rw.lbox) save.res.lbox += rw.lbox;
    if (rw.gbadge) save.res.gbadge += rw.gbadge;
    if (rw.abadge) save.res.abadge += rw.abadge;
  }

  function rewardText(rw) {
    var parts = [];
    if (rw.pt) parts.push('P ' + fmtInt(rw.pt));
    if (rw.cash) parts.push(fmtWon(rw.cash));
    if (rw.tc) parts.push('훈련카드 ×' + rw.tc);
    if (rw.hc) parts.push('강화카드 ×' + rw.hc);
    if (rw.lb) parts.push('돌파권 ×' + rw.lb);
    if (rw.tk) parts.push('스카우트권 ×' + rw.tk);
    if (rw.lc) parts.push('레전드 코인 ×' + fmtInt(rw.lc));
    if (rw.lbox) parts.push('랜덤박스 ×' + rw.lbox);
    if (rw.gbadge) parts.push('골든 배지 ×' + rw.gbadge);
    if (rw.abadge) parts.push('올스타 배지 ×' + rw.abadge);
    return parts.join(' · ');
  }

  /* ------------------------------------------------------------------
     7-B. 쿠폰 코드 (v1.3.1)
     ------------------------------------------------------------------ */
  function couponKey(code) { return String(code == null ? '' : code).trim().toLowerCase(); }

  function redeemCoupon(code) {
    if (!save) return { ok: false, reason: 'nosave', msg: '저장된 게임이 없습니다.' };
    var key = couponKey(code);
    if (!key) return { ok: false, reason: 'empty', msg: '쿠폰 코드를 입력하세요.' };
    var cp = COUPONS[key];
    if (!cp) return { ok: false, reason: 'invalid', msg: '존재하지 않는 쿠폰 코드입니다. 코드를 다시 확인해 주세요.' };
    if (!save.coupons || typeof save.coupons !== 'object' || Object.prototype.toString.call(save.coupons) !== '[object Object]') save.coupons = {};
    if (save.coupons[key]) return { ok: false, reason: 'used', msg: '이미 사용한 쿠폰입니다. 쿠폰은 저장당 1회만 사용할 수 있습니다.', coupon: cp };
    save.coupons[key] = { code: cp.code, at: Date.now() };
    applyReward(cp.reward);
    saveGame();
    return { ok: true, coupon: cp, reward: cp.reward };
  }

  function couponRewardItems(rw) {
    var out = [];
    if (rw.pt) out.push({ ico: 'P', name: '포인트', val: 'P ' + fmtInt(rw.pt) });
    if (rw.cash) out.push({ ico: '₩', name: '자금', val: fmtWon(rw.cash) });
    if (rw.tk) out.push({ ico: '🎟', name: '스카우트권', val: rw.tk + '장' });
    if (rw.lb) out.push({ ico: '🔓', name: '돌파권', val: rw.lb + '장' });
    if (rw.tc) out.push({ ico: '🎴', name: '훈련카드', val: rw.tc + '장' });
    if (rw.hc) out.push({ ico: '⚒', name: '강화카드', val: rw.hc + '장' });
    if (rw.lc) out.push({ ico: '🪙', name: '레전드 코인', val: fmtInt(rw.lc) + '개' });
    if (rw.lbox) out.push({ ico: '🎁', name: '랜덤박스', val: rw.lbox + '개' });
    if (rw.gbadge) out.push({ ico: '🥇', name: '골든 배지', val: rw.gbadge + '개' });
    if (rw.abadge) out.push({ ico: '⭐', name: '올스타 배지', val: rw.abadge + '개' });
    return out;
  }

  function couponModalHtml(msg, kind, value) {
    var h = '<div class="coupon-box">'
      + '<div class="coupon-lead">🎟 <b>쿠폰 코드</b>를 입력하면 보상을 바로 지급합니다. <span class="dim">영문 대소문자·앞뒤 공백은 구분하지 않습니다.</span></div>'
      + '<div class="coupon-row">'
      + '<input id="couponCode" class="text-input coupon-input" type="text" maxlength="32" placeholder="쿠폰 코드 입력" autocomplete="off" autocapitalize="off" spellcheck="false" value="' + esc(value || '') + '">'
      + '<button type="button" class="btn btn-primary coupon-submit" data-act="coupon-redeem">등록</button>'
      + '</div>'
      + (msg ? '<div class="coupon-feedback show ' + (kind || 'err') + '" id="couponFeedback">' + msg + '</div>' : '<div class="coupon-feedback" id="couponFeedback"></div>');
    // v1.4.0 — 쿠폰 개수(예: 0 / 1) 등 전체 쿠폰 수를 드러내는 표시는 넣지 않는다.
    // 사용한 쿠폰 목록만 조용히 보여 준다 (사용 전에는 아무것도 표시하지 않음).
    var keys = [];
    if (save && save.coupons && typeof save.coupons === 'object') {
      Object.keys(save.coupons).forEach(function (k) { if (COUPONS[k] && save.coupons[k]) keys.push(k); });
    }
    if (keys.length) {
      h += '<div class="coupon-used"><h3>사용한 쿠폰</h3>';
      keys.forEach(function (k) {
        var cp = COUPONS[k];
        h += '<div class="coupon-used-item"><span class="cu-ico">🎟</span><span class="cu-code">' + esc(cp.code) + '</span><span class="cu-name">' + esc(cp.name) + '</span><span class="cu-tag">사용 완료</span></div>';
      });
      h += '</div>';
    }
    h += '</div>';
    return h;
  }

  function openCouponModal(msg, kind, value) {
    openModal({ title: '🎟 쿠폰 코드 입력', body: couponModalHtml(msg, kind, value) });
    var inp = byId('couponCode'); if (inp && inp.focus) { try { inp.focus(); } catch (e) {} }
  }

  function showCouponRewardModal(cp) {
    var items = couponRewardItems(cp.reward);
    var h = '<div class="coupon-win">'
      + '<div class="coupon-win-top"><span class="coupon-win-ico">🎟</span><div><div class="coupon-win-code">' + esc(cp.code) + '</div><div class="coupon-win-name">' + esc(cp.name) + '</div></div></div>'
      + '<div class="coupon-win-msg">쿠폰이 등록되었습니다. 아래 보상이 즉시 지급되었습니다!</div>'
      + '<div class="coupon-reward">';
    items.forEach(function (it) {
      h += '<div class="cr-item"><span class="cr-ico">' + it.ico + '</span><b>' + esc(it.val) + '</b><small>' + esc(it.name) + '</small></div>';
    });
    h += '</div><div class="coupon-win-sum">' + esc(rewardText(cp.reward)) + '</div>'
      + '<div class="coupon-win-note">이 쿠폰은 다시 사용할 수 없습니다.</div>'
      + '</div><div class="modal-foot"><button type="button" class="btn btn-primary" data-act="modal-close">확인</button></div>';
    updateModal('🎉 쿠폰 등록 완료!', h);
  }

  function submitCoupon() {
    var inp = byId('couponCode');
    var raw = inp && typeof inp.value === 'string' ? inp.value : '';
    var r = redeemCoupon(raw);
    if (r.ok) {
      updateHeader(); render();
      showCouponRewardModal(r.coupon);
      toast('🎟 쿠폰 등록 완료! ' + rewardText(r.reward), 2800);
      return r;
    }
    var cls = r.reason === 'used' ? 'warn' : 'err';
    updateModal('🎟 쿠폰 코드 입력', couponModalHtml(r.msg, cls, raw));
    var inp2 = byId('couponCode'); if (inp2 && inp2.focus) { try { inp2.focus(); } catch (e) {} }
    toast(r.msg, 2200);
    return r;
  }

  function commitRegularGame(sim) {
    var lg = save.league;
    var round = lg.schedule[lg.round];
    var g = null;
    for (var i = 0; i < round.length; i++) if (!round[i].played && (round[i].home === sim.homeId && round[i].away === sim.awayId || round[i].home === sim.awayId && round[i].away === sim.homeId)) { g = round[i]; break; }
    if (g) { g.played = true; g.hs = sim.hs; g.as = sim.as; }
    applyGameToStandings(sim);
    // 나머지 4경기 자동 시뮬
    for (i = 0; i < round.length; i++) {
      if (!round[i].played) {
        var s2 = simulateGame(round[i].home, round[i].away);
        round[i].played = true; round[i].hs = s2.hs; round[i].as = s2.as;
        applyGameToStandings(s2);
        lg.results.push({ round: lg.round, home: s2.homeId, away: s2.awayId, hs: s2.hs, as: s2.as, auto: true });
      }
    }
    lg.results.push({ round: lg.round, home: sim.homeId, away: sim.awayId, hs: sim.hs, as: sim.as, mine: true });
    lg.round++;
    if (lg.results.length > 60) lg.results = lg.results.slice(-60);
    save.stat.games = (save.stat.games || 0) + 1;
    if (sim.winnerId === save.teamId) save.stat.wins = (save.stat.wins || 0) + 1;
    else if (sim.draw) save.stat.draws = (save.stat.draws || 0) + 1;
    else save.stat.losses = (save.stat.losses || 0) + 1;
    accumulateMyStats(sim);
    if (lg.round >= lg.total) beginPostseason();
    saveGame();
    rankSync();   // v1.5.0 — 리그 경기 후 내 랭킹 기록 자동 갱신 (15초 스로틀)
  }

  function applyGameToStandings(sim) {
    var lg = save.league;
    var h = lg.teams[sim.homeId], a = lg.teams[sim.awayId];
    if (!h || !a) return;
    h.rf += sim.hs; h.ra += sim.as; a.rf += sim.as; a.ra += sim.hs;
    if (sim.draw) { h.d++; a.d++; }
    else if (sim.hs > sim.as) { h.w++; a.l++; }
    else { a.w++; h.l++; }
  }

  function accumulateMyStats(sim) {
    var lg = save.league;
    var side = sim.homeId === save.teamId ? 'home' : 'away';
    var bx = sim.box[side];
    if (!bx) return;
    bx.batters.forEach(function (b) {
      if (!b.ab && !b.bb) return;
      var k = b.name;
      if (!lg.myBatters[k]) lg.myBatters[k] = { name: k, g: 0, ab: 0, r: 0, h: 0, hr: 0, rbi: 0, bb: 0, so: 0 };
      var m = lg.myBatters[k]; m.g++; m.ab += b.ab; m.r += b.r; m.h += b.h; m.hr += b.hr; m.rbi += b.rbi; m.bb += b.bb; m.so += b.so;
    });
    bx.pitchers.forEach(function (p) {
      if (!p.ip) return;
      var k = p.name;
      if (!lg.myPitchers[k]) lg.myPitchers[k] = { name: k, g: 0, ip: 0, h: 0, r: 0, er: 0, bb: 0, so: 0 };
      var m = lg.myPitchers[k]; m.g++; m.ip += p.ip; m.h += p.h; m.r += p.r; m.er += p.er; m.bb += p.bb; m.so += p.so;
    });
  }

  function commitPostseasonGame(sim, ctx) {
    var lg = save.league;
    recordSeriesResult(ctx.series, sim, sim.homeId, sim.awayId);
    save.stat.games = (save.stat.games || 0) + 1;
    if (sim.winnerId === save.teamId) save.stat.wins = (save.stat.wins || 0) + 1;
    else if (sim.draw) save.stat.draws = (save.stat.draws || 0) + 1;
    else save.stat.losses = (save.stat.losses || 0) + 1;
    accumulateMyStats(sim);
    lg.results.push({ round: 'post', home: sim.homeId, away: sim.awayId, hs: sim.hs, as: sim.as, mine: true });
    saveGame();
    rankSync();   // v1.5.0 — 포스트시즌 경기 후에도 랭킹 자동 갱신 (15초 스로틀)
  }

  /* ------------------------------------------------------------------
     9. 스카우트
     ------------------------------------------------------------------ */
  function rollLiveStar() {
    var r = Math.random() * 100, acc = 0;
    for (var s = 1; s <= 5; s++) { acc += LIVE_STAR_ODDS[s]; if (r < acc) return s; }
    return 1;
  }

  function scoutPool(kind) {
    if (kind === 'live') return DATA.byType.live;
    if (kind === 'season') return DATA.livePast;
    if (kind === 'impact') return DATA.byType.impact;
    // v1.2.3: 골든글러브 스카우트 삭제 — 골든글러브·올스타·국가대표는 스카우트 대상이 아니며 특별 소집으로만 획득!
    return [];
  }

  // v1.2.1 — 라이브·시즌 스카우트: 성급을 먼저 확률(40/25/18/11/6%)로 뽑고,
  // 그 성급의 라이브 카드(고정 성급) 중 무작위로 1장! (임팩트는 고정 성급 풀에서 뽑음)
  function rollScoutData(kind) {
    if (kind === 'live' || kind === 'season') {
      var star = rollLiveStar();
      var byStar = kind === 'live' ? DATA.liveByStar : DATA.livePastByStar;
      var arr = byStar[star];
      if (arr && arr.length) return pick(arr);
    }
    return pick(scoutPool(kind));
  }

  function doScout(kind, count, useTicket) {
    if (!SCOUT_COST[kind] || SCOUT_KINDS.indexOf(kind) < 0) return { ok: false, msg: '스카우트할 수 없는 카드 종류입니다.' };
    var pool = scoutPool(kind);
    if (!pool.length) return { ok: false, msg: '스카우트 풀이 비어 있습니다.' };
    var cost = SCOUT_COST[kind] * count;
    if (count === 10) cost = Math.round(SCOUT_COST[kind] * 9);   // 10회 10% 할인
    var ticketUsed = 0;
    if (useTicket) {
      // 스카우트권은 '시즌 무작위' 1회에만 사용
      if (kind !== 'season' || count !== 1) return { ok: false, msg: '스카우트권은 시즌 무작위 1회에만 사용할 수 있습니다.' };
      if ((save.res.tk || 0) < 1) return { ok: false, msg: '스카우트권이 없습니다.' };
      save.res.tk -= 1; ticketUsed = 1;
    } else {
      if ((save.res.cash || 0) < cost) return { ok: false, msg: '자금이 부족합니다. (필요 ' + fmtWon(cost) + ')' };
      save.res.cash -= cost;
    }
    var results = [];
    for (var i = 0; i < count; i++) {
      var d = rollScoutData(kind);
      var card = addCard(d.uid, d.star, true);   // 카드 성급은 고정 (d.star)
      var k = cardCalc(card);
      results.push({ card: card, src: d, ovr: k.ovr, star: card.star, isNew: false });
      if (d.cardType === 'impact') save.stat.impact = (save.stat.impact || 0) + 1;
    }
    save.stat.scouts = (save.stat.scouts || 0) + 1;
    saveGame();
    return { ok: true, results: results, cost: cost, ticketUsed: ticketUsed };
  }

  /* ------------------------------------------------------------------
     10. 훈련 / 강화 / 한계 돌파
     ------------------------------------------------------------------ */
  function allocWeighted(total, src) {
    var keys = src.role === 'P' ? P_KEYS : B_KEYS;
    var w = src.role === 'P' ? P_WEIGHT : B_WEIGHT;
    var out = {}, left = total;
    var ws = keys.map(function (k) { return (src.stats[k] || 40) * w[k]; });
    var sum = ws.reduce(function (a, b) { return a + b; }, 0) || 1;
    keys.forEach(function (k, i) { var v = Math.floor(total * ws[i] / sum); out[k] = v; left -= v; });
    while (left > 0) { var k2 = keys[Math.floor(Math.random() * keys.length)]; out[k2] = (out[k2] || 0) + 1; left--; }
    return out;
  }
  function allocText(al) {
    var parts = [];
    for (var k in al) if (al[k]) parts.push(STAT_NAME[k] + ' +' + al[k]);
    return parts.join(', ');
  }

  function actTrainInsert(uid, nCards) {
    var c = findCard(uid); if (!c) return { ok: false, msg: '카드를 찾을 수 없습니다.' };
    var k = cardCalc(c);
    if (k.atMaxTrain) return { ok: false, msg: '훈련 최대 레벨입니다. 먼저 한계 돌파하세요.' };
    if (c.exp >= k.trainReq) return { ok: false, msg: '경험치 게이지가 가득 찼습니다. 먼저 레벨업하세요.' };
    var have = save.res.tc || 0;
    nCards = Math.min(nCards, have); if (nCards <= 0) return { ok: false, msg: '훈련 카드가 부족합니다.' };
    save.res.tc -= nCards;
    var gain = nCards * TRAIN_CARD_EXP;
    var before = c.exp;
    c.exp = Math.min(k.trainReq, before + gain);
    save.stat.trains = (save.stat.trains || 0) + 1;
    saveGame();
    return { ok: true, cards: nCards, gain: gain, wasted: before + gain - c.exp, full: c.exp >= k.trainReq, exp: c.exp, req: k.trainReq };
  }

  function actTrainLevelUp(uid) {
    var c = findCard(uid); if (!c) return { ok: false, msg: '카드를 찾을 수 없습니다.' };
    var k = cardCalc(c);
    if (k.atMaxTrain) return { ok: false, msg: '훈련 최대 레벨 달성 — 한계 돌파가 필요합니다.' };
    if (c.exp < k.trainReq) return { ok: false, msg: '경험치 게이지가 아직 가득 차지 않았습니다.' };
    var cost = 1000 * ((c.lv || 0) + 1);
    if ((save.res.pt || 0) < cost) return { ok: false, msg: '포인트가 부족합니다. (필요 P ' + fmtInt(cost) + ')' };
    save.res.pt -= cost;
    c.lv = (c.lv || 0) + 1; c.exp = 0;
    var al = allocWeighted(TRAIN_STAT_GAIN, srcOf(c));
    c.trainAlloc = c.trainAlloc || []; c.trainAlloc.push(al);
    saveGame();
    return { ok: true, level: c.lv, alloc: al, allocText: allocText(al), cost: cost, atMax: c.lv >= k.maxTrain };
  }

  function enhPreview(c, nCards) {
    var k = cardCalc(c);
    var n = clamp(nCards || 0, 0, Math.min(ENH_MAX_CARDS, save.res.hc || 0));
    var failBonus = Math.min(ENH_FAIL_CAP, (c.failStreak || 0) * ENH_FAIL_BONUS);
    var base = c.enh < ENH_RATE_BASE.length ? ENH_RATE_BASE[c.enh] : 0;
    return {
      cards: n, bonus: n * ENH_CARD_BONUS, failBonus: failBonus, base: base,
      rate: Math.min(100, base + n * ENH_CARD_BONUS + failBonus),
      crit: ENH_CRIT_BASE, atMax: k.atMaxEnh, maxEnh: k.maxEnh, protect: k.protect
    };
  }

  function actEnhance(uid, nCards) {
    var c = findCard(uid); if (!c) return { ok: false, msg: '카드를 찾을 수 없습니다.' };
    var k = cardCalc(c);
    if (k.atMaxEnh) return { ok: false, msg: k.maxEnh < ENH_MAX_BASE + LB_MAX ? '최대 강화(+' + k.maxEnh + ') 도달 — 한계 돌파가 필요합니다.' : '최대 강화 +10 달성!' };
    var pv = enhPreview(c, nCards);
    if (pv.cards < 1) return { ok: false, msg: '강화 카드를 1장 이상 넣어 주세요.' };
    save.res.hc -= pv.cards;
    var roll = Math.random() * 100, critRoll = Math.random() * 100;
    var res = { ok: true, success: false, crit: false, from: c.enh, to: c.enh, rate: pv.rate, dropped: 0, protect: pv.protect, maxEnh: k.maxEnh };
    if (roll < pv.rate) {
      var crit = critRoll < pv.crit;
      var gain = crit ? 2 : 1;
      var allocSum = {}, src = srcOf(c);
      for (var g = 0; g < gain && c.enh < k.maxEnh; g++) {
        var al = allocWeighted(ENH_STAT_GAIN, src);
        c.enhAlloc = c.enhAlloc || []; c.enhAlloc.push(al);
        for (var kk in al) allocSum[kk] = (allocSum[kk] || 0) + al[kk];
        c.enh++;
      }
      c.failStreak = 0;
      res.success = true; res.crit = crit && c.enh - res.from > 1; res.to = c.enh; res.allocText = allocText(allocSum);
      res.reachedMax = c.enh >= k.maxEnh;
      res.needLimit = res.reachedMax && k.maxEnh < ENH_MAX_BASE + LB_MAX;
      save.stat.enhances = (save.stat.enhances || 0) + 1;
    } else {
      c.failStreak = Math.min(ENH_FAIL_MAX_STREAK, (c.failStreak || 0) + 1);
      if (c.enh > pv.protect && pv.protect < 50) {
        if (Math.random() < 0.35) {
          var drop = 1;
          var target = Math.max(pv.protect, c.enh - drop);
          res.dropped = c.enh - target;
          while (c.enhAlloc.length > target) c.enhAlloc.pop();
          c.enh = target;
        }
      }
      res.to = c.enh;
      res.failBonusAfter = Math.min(ENH_FAIL_CAP, c.failStreak * ENH_FAIL_BONUS);
      res.protected = (pv.protect >= 50);
    }
    saveGame();
    return res;
  }

  function actLimitBreak(uid, matUid) {
    var c = findCard(uid); if (!c) return { ok: false, msg: '카드를 찾을 수 없습니다.' };
    var k = cardCalc(c);
    if ((c.limitLv || 0) >= LB_MAX) return { ok: false, msg: '이미 최대 강화 +10을 달성했습니다.' };
    if (!k.atMaxEnh) return { ok: false, msg: '최대 강화(+' + k.maxEnh + ')에 도달해야 한계 돌파할 수 있습니다.' };
    // 재료: 같은 선수의 다른 카드 1장 또는 돌파권 1장
    if (matUid) {
      var m = findCard(matUid);
      if (!m || m.uid === c.uid) return { ok: false, msg: '재료 카드가 올바르지 않습니다.' };
      if (srcOf(m).name !== srcOf(c).name) return { ok: false, msg: '한계 돌파 재료는 같은 선수의 카드여야 합니다.' };
      removeCard(matUid);
      c.limitLv = (c.limitLv || 0) + 1;
      saveGame();
      return { ok: true, limitLv: c.limitLv, maxEnh: ENH_MAX_BASE + c.limitLv, usedCard: srcOf(m).name };
    }
    if ((save.res.lb || 0) < 1) return { ok: false, msg: '돌파권이 없거나 같은 선수 카드가 필요합니다.' };
    save.res.lb -= 1;
    c.limitLv = (c.limitLv || 0) + 1;
    saveGame();
    return { ok: true, limitLv: c.limitLv, maxEnh: ENH_MAX_BASE + c.limitLv, usedCard: '돌파권' };
  }

  /* ---- v1.3.0 훈련 돌파 / 특훈 ---- */
  // 미리보기용 고정 분배(나머지는 앞쪽 능력치부터 1씩) — 실제 레벨업 분배와 같은 비중
  function allocWeightedFixed(total, src) {
    var keys = src.role === 'P' ? P_KEYS : B_KEYS;
    var w = src.role === 'P' ? P_WEIGHT : B_WEIGHT;
    var out = {}, left = total;
    var ws = keys.map(function (k) { return (src.stats[k] || 40) * w[k]; });
    var sum = ws.reduce(function (a, b) { return a + b; }, 0) || 1;
    keys.forEach(function (k, i) { var v = Math.floor(total * ws[i] / sum); out[k] = v; left -= v; });
    var idx = 0;
    while (left > 0) { var k2 = keys[idx % keys.length]; out[k2] = (out[k2] || 0) + 1; left--; idx++; }
    return out;
  }
  function previewOvr(src, finalStats) {
    var keys = src.role === 'P' ? P_KEYS : B_KEYS;
    var w = src.role === 'P' ? P_WEIGHT : B_WEIGHT;
    var sum = 0;
    for (var i = 0; i < keys.length; i++) sum += (finalStats[keys[i]] || 0) * w[keys[i]];
    return Math.round(sum);
  }

  // 훈련 돌파 — 최대 훈련 LV +2 (최대 5회 → +10). 비용: 포인트 2,000×(n+1) + 돌파권 1장 또는 같은 선수 다른 카드 1장
  function trainBreakCost(n) { return TRAIN_BREAK_PT * (n + 1); }
  function actTrainBreak(uid, matUid) {
    var c = findCard(uid); if (!c) return { ok: false, msg: '카드를 찾을 수 없습니다.' };
    var n = clamp(Math.floor(c.trainCapBonus || 0), 0, TRAIN_BREAK_MAX);
    if (n >= TRAIN_BREAK_MAX) return { ok: false, msg: '훈련 돌파 최대 (' + TRAIN_BREAK_MAX + '회) 달성!' };
    var cost = trainBreakCost(n);
    if ((save.res.pt || 0) < cost) return { ok: false, msg: '포인트가 부족합니다. (필요 P ' + fmtInt(cost) + ')' };
    var usedCard = '';
    if (matUid) {
      var m = findCard(matUid);
      if (!m || m.uid === c.uid) return { ok: false, msg: '재료 카드가 올바르지 않습니다.' };
      if (srcOf(m).name !== srcOf(c).name) return { ok: false, msg: '훈련 돌파 재료는 같은 선수의 다른 카드여야 합니다.' };
      usedCard = srcOf(m).year + ' ' + srcOf(m).name;
      removeCard(matUid);
    } else {
      if ((save.res.lb || 0) < 1) return { ok: false, msg: '돌파권이 없거나 같은 선수 카드가 필요합니다.' };
      save.res.lb -= 1; usedCard = '돌파권';
    }
    save.res.pt -= cost;
    var beforeMax = cardCalc(c).maxTrain;
    c.trainCapBonus = n + 1;
    var k2 = cardCalc(c);
    saveGame();
    return { ok: true, trainCapBonus: c.trainCapBonus, cost: cost, usedCard: usedCard, maxTrainBefore: beforeMax, maxTrain: k2.maxTrain };
  }

  // 특훈 — Lv.0 → 5, 레벨당 모든 능력치 +2. 비용: 포인트 3,000×다음레벨 + (같은 선수 카드 1장 / 돌파권 1장 / 레전드 코인 5개)
  function specialTrainCost(lv) { return SPECIAL_PT * (lv + 1); }
  function actSpecialTrain(uid, method, matUid) {
    var c = findCard(uid); if (!c) return { ok: false, msg: '카드를 찾을 수 없습니다.' };
    var lv = clamp(Math.floor(c.spTrainLv || 0), 0, SPECIAL_MAX);
    if (lv >= SPECIAL_MAX) return { ok: false, msg: '특훈 최대 Lv.' + SPECIAL_MAX + ' 달성!' };
    var cost = specialTrainCost(lv);
    if ((save.res.pt || 0) < cost) return { ok: false, msg: '포인트가 부족합니다. (필요 P ' + fmtInt(cost) + ')' };
    var used = '', src = srcOf(c);
    if (method === 'card') {
      var m = findCard(matUid);
      if (!m || m.uid === c.uid) return { ok: false, msg: '재료 카드가 올바르지 않습니다.' };
      if (srcOf(m).name !== src.name) return { ok: false, msg: '특훈 재료는 같은 선수(' + src.name + ')의 다른 카드여야 합니다.' };
      used = srcOf(m).year + ' ' + srcOf(m).name;
      removeCard(matUid);
    } else if (method === 'coin') {
      if ((save.res.lc || 0) < SPECIAL_COIN) return { ok: false, msg: '레전드 코인이 부족합니다. (필요 ' + SPECIAL_COIN + '개)' };
      save.res.lc -= SPECIAL_COIN; used = '레전드 코인 ' + SPECIAL_COIN + '개';
    } else {
      if ((save.res.lb || 0) < 1) return { ok: false, msg: '돌파권이 없거나 같은 선수 카드 / 레전드 코인이 필요합니다.' };
      save.res.lb -= 1; used = '돌파권';
    }
    save.res.pt -= cost;
    var before = cardCalc(c);
    c.spTrainLv = lv + 1;
    var after = cardCalc(c);
    saveGame();
    return { ok: true, spTrainLv: c.spTrainLv, cost: cost, used: used, ovrBefore: before.ovr, ovrAfter: after.ovr, gain: SPECIAL_STAT_GAIN };
  }

  /* ------------------------------------------------------------------
     10-B. v1.4.0 — 잠재력 강화 / 잠재력 배지 던전 / 플레이 모드 선택
     ------------------------------------------------------------------ */
  function actPotUpgrade(uid, typeIdx) {
    var c = findCard(uid); if (!c) return { ok: false, msg: '카드를 찾을 수 없습니다.' };
    var ti = Math.floor(Number(typeIdx));
    if (isNaN(ti) || ti < 0 || ti >= POT_DEFS.length) return { ok: false, msg: '잠재력 종류가 올바르지 않습니다.' };
    var pot = normalizePotArr(c.pot);
    var cur = pot[ti];
    if (cur >= POT_MAX) return { ok: false, msg: '💎 ' + POT_DEFS[ti].key + ' 잠재력 최고 등급(' + POT_TIERS[POT_MAX] + ') 달성!' };
    var cost = potUpgradeCost(cur);
    var pd = POT_DEFS[ti];
    save.res.potBadges = normalizePotBadges(save.res.potBadges);
    var haveBadge = save.res.potBadges[pd.key][cost.grade] || 0;
    if (haveBadge < cost.badges) return { ok: false, msg: '❌ ' + pd.key + ' ' + cost.gradeName + ' 잠재력 배지가 부족합니다. (필요 ' + cost.badges + '개 · 보유 ' + haveBadge + '개)' };
    if ((save.res.pt || 0) < cost.pt) return { ok: false, msg: '포인트가 부족합니다. (필요 P ' + fmtInt(cost.pt) + ')' };
    var before = cardCalc(c);
    save.res.potBadges[pd.key][cost.grade] = haveBadge - cost.badges;
    save.res.pt -= cost.pt;
    pot[ti] = cur + 1;
    c.pot = pot;
    var after = cardCalc(c);
    saveGame();
    return {
      ok: true, typeIdx: ti, key: pd.key, from: cur, to: cur + 1, tier: POT_TIERS[cur], nextTier: POT_TIERS[cur + 1],
      grade: cost.grade, gradeName: cost.gradeName, badges: cost.badges, pt: cost.pt,
      ovrBefore: before.ovr, ovrAfter: after.ovr, bonusBefore: potTierBonus(cur), bonusAfter: potTierBonus(cur + 1),
      left: save.res.potBadges[pd.key][cost.grade]
    };
  }

  // 잠재력 배지 던전 단계 정보 — 1·5·9 하급 / 2·6·10 중급 / 3·7·11 상급 / 4·8·12 최상급 (grade = (단계-1) % 4)
  function potStageInfo(stage) {
    var s = clamp(Math.floor(Number(stage) || 1), 1, POT_DUNGEON_STAGES);
    var grade = (s - 1) % 4;
    var ovr = Math.round(45 + (s - 1) * (115 - 45) / (POT_DUNGEON_STAGES - 1));   // 45 → 115
    var drop = 2 + Math.floor((s - 1) / 4);                                       // 2 / 3 / 4개
    return { stage: s, grade: grade, gradeName: POT_GRADE_NAMES[grade], ovr: ovr, drop: drop };
  }

  // 요일 오픈 규칙 — 월 A · 화 B · 수 C · 목 D · 금 E · 토·일 전체 오픈 (getDay: 일 0, 월 1 … 토 6)
  function potDayOpen(typeIdx, date) {
    var pd = POT_DEFS[typeIdx]; if (!pd) return false;
    var d = (date && typeof date.getDay === 'function') ? date : new Date();
    return pd.dow.indexOf(d.getDay()) >= 0;
  }
  function potDungeonDayInfo(date) {
    var d = (date && typeof date.getDay === 'function') ? date : new Date();
    var dow = d.getDay();
    var names = ['일', '월', '화', '수', '목', '금', '토'];
    return {
      dow: dow, dayName: names[dow], openAll: (dow === 0 || dow === 6),
      open: POT_DEFS.map(function (pd) { return pd.dow.indexOf(dow) >= 0; })
    };
  }

  // v1.4.1 — 내 팀 평균 OVR: 홈 화면 '평균 OVR' 표시와 같은 teamPower().avg (소수 1자리)
  function potTeamOvr() { return save ? teamPower().avg : 0; }
  // v1.4.1 — OVR 해금: 내 팀 평균 OVR이 단계 OVR보다 '엄격히 커야'(초과) 해금. 같으면 잠김.
  function potStageOvrOk(stage) { return potTeamOvr() > potStageInfo(stage).ovr; }
  // v1.4.1 — 단계 최종 해금: 오늘 요일 오픈 AND OVR 초과
  function potStageOpen(typeIdx, stage) { return potDayOpen(typeIdx) && potStageOvrOk(stage); }
  function potOvrLockMsg(stage) {
    var info = potStageInfo(stage);
    return '🔒 OVR ' + info.ovr + ' 초과 필요 (현재 ' + potTeamOvr().toFixed(1) + ')';
  }

  function simulatePotGame(typeIdx, stage) {
    var pd = POT_DEFS[typeIdx]; if (!pd || !save) return null;
    var info = potStageInfo(stage);
    var oppList = DATA.teams.filter(function (t) { return t.id !== save.teamId; });
    if (!oppList.length) return null;
    var oppT = oppList[(info.stage - 1 + typeIdx * 2) % oppList.length];
    var myPow = r1(teamPower().power + 1.0);   // 홈 어드밴티지 +1.0 (내 팀 홈)
    return simulateGame(save.teamId, oppT.id, {
      homePow: myPow, awayPow: info.ovr, awayPlay: aiLineupPlayers(oppT.id),
      homeName: teamShort(save.teamId), awayName: oppT.short,
      homeFull: teamOf(save.teamId).name,
      awayFull: '잠재력 배지 던전 · ' + pd.key + ' ' + pd.bat + '/' + pd.pit + ' ' + info.stage + '단계 (OVR ' + info.ovr + ')'
    });
  }

  function recordPotResult(sim, ctx) {
    ctx = ctx || {};
    var typeIdx = (ctx.type != null) ? Number(ctx.type) : 0;
    if (isNaN(typeIdx) || !POT_DEFS[typeIdx]) typeIdx = 0;
    var info = potStageInfo(ctx.stage != null ? ctx.stage : 1);
    var pd = POT_DEFS[typeIdx];
    var win = sim.winnerId === save.teamId, draw = !!sim.draw;
    var earned = 0;
    save.res.potBadges = normalizePotBadges(save.res.potBadges);
    if (win) {
      save.res.potBadges[pd.key][info.grade] += info.drop;
      earned = info.drop;
    }
    save.stat.games = (save.stat.games || 0) + 1;
    if (win) save.stat.wins = (save.stat.wins || 0) + 1;
    else if (draw) save.stat.draws = (save.stat.draws || 0) + 1;
    else save.stat.losses = (save.stat.losses || 0) + 1;
    saveGame();
    return {
      win: win, draw: draw, earned: earned, typeIdx: typeIdx, key: pd.key, stage: info.stage,
      grade: info.grade, gradeName: info.gradeName, drop: info.drop, ovr: info.ovr,
      have: save.res.potBadges[pd.key][info.grade]
    };
  }

  function startPotMatch(typeIdx, stage, quick) {
    var pd = POT_DEFS[typeIdx];
    if (!pd) { toast('잠재력 정보를 찾을 수 없습니다.'); return; }
    if (!potDayOpen(typeIdx)) {
      toast('🔒 오늘은 ' + pd.key + ' 잠재력이 열리지 않습니다. (' + pd.days + ' 오픈 · 토·일 전체 오픈)');
      return;
    }
    var info = potStageInfo(stage);
    // v1.4.1 — 내 팀 평균 OVR이 단계 OVR보다 높아야(초과) 경기 시작 가능
    var myOvr = potTeamOvr();
    if (!(myOvr > info.ovr)) {
      toast('🔒 ' + info.stage + '단계는 내 팀 OVR이 OVR ' + info.ovr + '을 초과해야 도전할 수 있습니다. (현재 ' + myOvr.toFixed(1) + ')');
      return;
    }
    var sim = simulatePotGame(typeIdx, info.stage);
    if (!sim) { toast('던전 경기를 준비할 수 없습니다.'); return; }
    var ctx = { mode: 'pot', type: typeIdx, stage: info.stage, grade: info.grade, label: pd.key };
    if (quick) { finishMatchFlow(sim, ctx); return; }
    pendingGame = { sim: sim, ctx: ctx };
    var ml = byId('matchLoading');
    byId('mlTitle').textContent = '잠재력 배지 던전 · ' + pd.key + ' ' + info.stage + '단계 (OVR ' + info.ovr + ')';
    byId('mlMatch').textContent = sim.awayName + ' vs ' + sim.homeName + ' · ' + info.gradeName + ' 배지 ×' + info.drop;
    ml.hidden = false; ml.classList.remove('is-hidden'); ml.setAttribute('aria-hidden', 'false');
    setTimeout(function () {
      ml.classList.add('is-hidden');
      setTimeout(function () { ml.hidden = true; }, 460);
      Live.open(sim, ctx);
    }, 1200);
  }

  function showPotResultModal(sim, ctx, pr) {
    var pd = POT_DEFS[pr.typeIdx];
    var win = pr.win, draw = pr.draw;
    var homeWL = winLoseCls(sim.hs, sim.as), awayWL = winLoseCls(sim.as, sim.hs);
    var pb = normalizePotBadges(save.res.potBadges);
    var h = '<div class="result-hero"><div class="rh-label">💎 잠재력 배지 던전 · ' + pd.key + ' ' + esc(pd.bat) + ' / ' + esc(pd.pit) + ' · ' + pr.stage + '단계 (OVR ' + pr.ovr + ')</div>'
      + '<div class="rh-score"><span class="rh-' + homeWL + '">' + esc(teamShort(sim.homeId)) + ' ' + sim.hs + '</span><small>:</small><span class="rh-' + awayWL + '">' + sim.as + ' ' + esc(sim.awayName) + '</span></div>'
      + '<div class="rh-teams">' + esc(sim.homeFull) + ' vs ' + esc(sim.awayFull) + '</div></div>';
    if (sim.mvp) {
      h += '<div class="mvp-banner"><span class="mvp-ico">🏅</span><div>경기 MVP — <b>' + esc(sim.mvp.name) + '</b> (' + esc(sim.mvp.side) + ') · ' + esc(sim.mvp.line) + '</div></div>';
    }
    h += linescoreHtml(sim);
    if (pr.earned > 0) {
      h += '<div class="notice ok">획득: <b>' + pd.key + ' · ' + pr.gradeName + ' 잠재력 배지 ×' + pr.earned + '</b></div>';
    } else {
      h += '<div class="notice warn">' + (draw ? '무승부' : '패배') + ' — 획득한 배지가 없습니다. 승리 시 <b>' + pr.gradeName + ' 배지 ×' + pr.drop + '</b> 지급!</div>';
    }
    h += '<div class="hint">보유 배지 (' + pd.key + ') — 하급 <b>' + fmtInt(pb[pd.key][0]) + '</b> · 중급 <b>' + fmtInt(pb[pd.key][1]) + '</b> · 상급 <b>' + fmtInt(pb[pd.key][2]) + '</b> · 최상급 <b>' + fmtInt(pb[pd.key][3]) + '</b> · <b>선수관리 → 잠재력</b>에서 강화에 사용!</div>';
    h += '<details class="mt10"><summary style="cursor:pointer;font-weight:800;font-size:13px">📋 전체 박스스코어 보기</summary>' + boxHtml(sim) + '</details>';
    h += '<div class="modal-foot"><button type="button" class="btn btn-primary" data-act="modal-close">확인</button></div>';
    openModal({ title: (win ? '🎉 승리! ' : draw ? '🤝 무승부 ' : '😢 패배 ') + '— 잠재력 배지 던전 ' + pr.stage + '단계', body: h });
    render();
  }

  function playModeModalHtml() {
    var lg = save.league;
    var di = potDungeonDayInfo();
    var openKeys = [];
    POT_DEFS.forEach(function (pd, i) { if (di.open[i]) openKeys.push(pd.key); });
    var h = '<div class="playmode-box">'
      + '<div class="playmode-lead">무엇을 플레이할까요?</div>'
      + '<button type="button" class="playmode-card league" data-act="play-league">'
      + '<span class="pm-ico">⚾</span><span class="pm-main"><b>리그 경기</b><small>' + esc(nextMatchLabel(lg)) + ' · ' + esc(RANKS[lg.rank].name) + '</small></span><span class="pm-arrow">→</span>'
      + '</button>'
      + '<button type="button" class="playmode-card pot" data-act="play-pot-dungeon">'
      + '<span class="pm-ico">💎</span><span class="pm-main"><b>잠재력 배지</b><small>' + di.dayName + '요일 오픈: ' + (di.openAll ? 'A · B · C · D · E 전체 오픈!' : openKeys.join(' · ') + ' 잠재력') + ' · 12단계 던전</small></span><span class="pm-arrow">→</span>'
      + '</button>'
      + '<div class="hint">리그 경기는 기존 리그 경기 진행 화면으로 이동하고, 잠재력 배지는 요일별로 열리는 배지 던전을 엽니다. (토·일은 5종 전체 오픈)</div>'
      + '</div>';
    return h;
  }
  function openPlayModal() { openModal({ title: '▶ 플레이 모드 선택', body: playModeModalHtml() }); }

  function pagePotDungeon() {
    var di = potDungeonDayInfo();
    if (ui.potDungeon.type == null || !POT_DEFS[ui.potDungeon.type]) {
      var def = 0; for (var di0 = 0; di0 < POT_DEFS.length; di0++) if (di.open[di0]) { def = di0; break; }
      ui.potDungeon.type = def;
    }
    var sel = ui.potDungeon.type;
    var pb = normalizePotBadges(save.res.potBadges);
    var myOvr = potTeamOvr();                    // v1.4.1 — 홈 '평균 OVR'과 같은 값
    var myOvrTxt = myOvr.toFixed(1);
    var ovrUnlocked = 0;                         // v1.4.1 — OVR 기준 해금 단계 수
    for (var uo = 1; uo <= POT_DUNGEON_STAGES; uo++) if (myOvr > potStageInfo(uo).ovr) ovrUnlocked++;
    var h = '<div class="panel pd-head">'
      + '<div class="pd-myovr"><span class="pd-myovr-lab">⚡ 내 팀 OVR</span><b class="pd-myovr-val">' + myOvrTxt + '</b><span class="pd-myovr-sub">내 팀 평균 OVR이 단계 OVR보다 높아야 해금</span></div>'
      + '<div class="pd-dayline"><span class="pd-daysun">' + di.dayName + '요일</span>'
      + (di.openAll ? '토·일 전체 오픈! <b>A · B · C · D · E</b> 5종 잠재력 모두 도전할 수 있습니다.' : '오늘은 <b>' + POT_DEFS.filter(function (pd, i) { return di.open[i]; }).map(function (pd) { return pd.key + ' ' + pd.bat + '/' + pd.pit; }).join(' · ') + '</b> 잠재력만 열립니다.') + '</div>'
      + '<div class="pd-sched">'
      + [1, 2, 3, 4, 5].map(function (dw, i) { return '<span class="pd-sched-cell' + (di.dow === dw ? ' on' : '') + '">' + ['월', '화', '수', '목', '금'][i] + ' <b>' + POT_DEFS[i].key + '</b></span>'; }).join('')
      + '<span class="pd-sched-cell all' + (di.openAll ? ' on' : '') + '">토·일 전체 오픈</span></div>'
      + '<div class="hint">요일별로 해당 잠재력 던전만 열리고, <b>토요일·일요일은 5종 전체 오픈</b>입니다. 잠재력마다 12단계 난이도(AI OVR 45 → 115)가 있으며 <b>내 팀 평균 OVR이 단계 OVR보다 높아야(초과)</b> 도전할 수 있습니다. <b>1·5·9 하급 · 2·6·10 중급 · 3·7·11 상급 · 4·8·12 최상급</b> 배지를 승리 시 획득합니다.</div>'
      + '</div>';
    h += '<div class="pot-tabs">';
    POT_DEFS.forEach(function (pd, i) {
      var open = di.open[i];
      h += '<button type="button" class="pot-tab' + (i === sel ? ' on' : '') + (open ? ' open' : ' locked') + '" data-act="pot-tab" data-v="' + i + '">'
        + '<span class="pt-key">' + pd.key + '</span>'
        + '<span class="pt-main"><b>' + esc(pd.bat) + ' / ' + esc(pd.pit) + '</b><small>' + (open ? '🔓 오늘 오픈' : '🔒 ' + pd.days + ' 오픈') + '</small></span>'
        + '<span class="pt-day">' + pd.days + '</span>'
        + '</button>';
    });
    h += '</div>';
    var pdSel = POT_DEFS[sel], isOpen = di.open[sel];
    h += '<div class="panel pd-detail' + (isOpen ? '' : ' locked') + '">'
      + '<div class="sec-head"><h2>' + pdSel.key + ' 잠재력 · 타자 ' + esc(pdSel.bat) + ' / 투수 ' + esc(pdSel.pit) + '</h2><span class="sec-sub">' + pdSel.days + ' 오픈</span></div>'
      + '<div class="pd-unlock">내 팀 OVR <b>' + myOvrTxt + '</b> 기준 — 도전 가능 <b>' + ovrUnlocked + ' / ' + POT_DUNGEON_STAGES + '단계</b>' + (ovrUnlocked === 0 ? ' (OVR ' + potStageInfo(1).ovr + ' 초과 필요)' : '') + '</div>'
      + '<div class="pd-inv">';
    for (var g = 0; g < 4; g++) {
      h += '<span class="pd-inv-item g' + g + '">' + POT_GRADE_ICO[g] + ' ' + POT_GRADE_NAMES[g] + ' <b>' + fmtInt(pb[pdSel.key][g]) + '</b></span>';
    }
    h += '</div>';
    if (!isOpen) {
      h += '<div class="notice warn mt6">🔒 오늘은 <b>' + pdSel.key + ' ' + esc(pdSel.bat) + ' / ' + esc(pdSel.pit) + '</b> 잠재력이 열리지 않습니다. <b>' + pdSel.days + '</b>에 도전하세요! (토·일은 5종 전체 오픈)</div>';
    }
    h += '<div class="pd-stages">';
    for (var st = 1; st <= POT_DUNGEON_STAGES; st++) {
      var si = potStageInfo(st);
      var ovrOk = myOvr > si.ovr;               // v1.4.1 — 엄격히 초과해야 해금 (같으면 잠김)
      var stageOpen = isOpen && ovrOk;          // 요일 오픈 AND OVR 초과
      h += '<div class="pd-stage g' + si.grade + (stageOpen ? '' : ' locked') + (ovrOk ? '' : ' ovr-lock') + '" data-stage="' + si.stage + '" data-ovr="' + si.ovr + '">'
        + '<div class="pd-stage-head"><span class="pd-stage-no">' + si.stage + '</span>'
        + '<div class="pd-stage-main"><div class="pd-stage-name">' + si.stage + '단계 <span class="pd-grade g' + si.grade + '">' + POT_GRADE_ICO[si.grade] + ' ' + si.gradeName + '</span> <span class="pd-ovr">OVR ' + si.ovr + '</span></div>'
        + '<div class="pd-stage-rew">승리 시 <b>' + si.gradeName + ' 잠재력 배지 ×' + si.drop + '</b> · 패배 0개</div></div></div>'
        + (ovrOk ? '' : '<div class="pd-stage-lock">' + potOvrLockMsg(si.stage) + '</div>')
        + '<div class="pd-stage-btns"><button type="button" class="btn btn-primary btn-sm" data-act="pot-challenge" data-type="' + sel + '" data-stage="' + si.stage + '"' + (stageOpen ? '' : ' disabled') + '>▶ 관전 도전</button>'
        + '<button type="button" class="btn btn-outline btn-sm" data-act="pot-quick" data-type="' + sel + '" data-stage="' + si.stage + '"' + (stageOpen ? '' : ' disabled') + '>⏩ 빠른 시뮬</button></div>'
        + '</div>';
    }
    h += '</div>'
      + '<div class="hint">배지는 <b>선수관리 → 잠재력</b>에서 해당 잠재력(A~E)의 강화에 사용합니다. 던전에서 얻은 배지는 그 잠재력에만 쓰입니다.</div>'
      + '</div>';
    return h;
  }

  /* ---- v1.2.3 특별 소집 (국가대표 · 골든글러브 · 올스타 통일) ---- */
  function callMapOf(kind) {
    if (kind === 'national') return DATA.nationalByName;
    if (kind === 'gg') return DATA.ggByName;
    if (kind === 'allstar') return DATA.allstarByName;
    return {};
  }
  function callCandidateNames(kind) {
    var map = callMapOf(kind), names = {};
    if (!save) return [];
    save.roster.forEach(function (c) { var s = srcOf(c); if (s && map[s.name]) names[s.name] = 1; });
    return Object.keys(names).sort();
  }
  function actSpecialCall(kind, baseUid, targetDataUid, matUids, opts) {
    var cost = CALL_COST[kind];
    if (!cost) return { ok: false, msg: '알 수 없는 소집 종류입니다.' };
    var c = findCard(baseUid); if (!c) return { ok: false, msg: '기본 카드를 찾을 수 없습니다.' };
    var src = srcOf(c);
    var d = DATA.cardByUid[targetDataUid];
    if (!d || d.cardType !== kind || d.name !== src.name) return { ok: false, msg: cost.label + ' 카드 정보가 올바르지 않습니다.' };
    if ((save.res.pt || 0) < cost.pt) return { ok: false, msg: '포인트가 부족합니다. (필요 P ' + fmtInt(cost.pt) + ')' };
    if ((save.res.cash || 0) < cost.cash) return { ok: false, msg: '자금이 부족합니다. (필요 ' + fmtWon(cost.cash) + ')' };
    var useBadge = !!(opts && opts.useBadge);
    if (useBadge) {
      if (!cost.badge) return { ok: false, msg: '국가대표 소집에는 배지 아이템이 없습니다.' };
      if ((save.res[cost.badge] || 0) < 1) return { ok: false, msg: cost.badgeName + '가 없습니다.' };
    }
    var needMats = Math.max(0, cost.mats - (useBadge ? 1 : 0));
    var mats = [];
    matUids = matUids || [];
    for (var i = 0; i < matUids.length; i++) {
      var m = findCard(matUids[i]);
      if (!m || m.uid === baseUid) return { ok: false, msg: '재료 카드가 올바르지 않습니다.' };
      if (!mats.some(function (x) { return x.uid === m.uid; })) mats.push(m);
    }
    if (mats.length < needMats) return { ok: false, msg: '재료 카드 ' + needMats + '장이 필요합니다.' };
    if (mats.length > needMats) mats = mats.slice(0, needMats);
    save.res.pt -= cost.pt; save.res.cash -= cost.cash;
    if (useBadge && cost.badge) save.res[cost.badge] -= 1;
    mats.forEach(function (m) { removeCard(m.uid); });
    // 기본 카드를 대상 카드(국가대표/골든글러브/올스타 ★5)로 변환 (성장 정보 초기화)
    var idx = -1; for (i = 0; i < save.roster.length; i++) if (save.roster[i].uid === baseUid) { idx = i; break; }
    if (idx < 0) return { ok: false, msg: '기본 카드를 찾을 수 없습니다.' };
    save.roster[idx] = { uid: c.uid, card: d.uid, star: d.star || 5, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0, trainCapBonus: 0, spTrainLv: 0, pot: [0, 0, 0, 0, 0], failStreak: 0 };
    save.dex[d.uid] = true;
    if (kind === 'national') save.stat.national = (save.stat.national || 0) + 1;
    else if (kind === 'gg') save.stat.ggcall = (save.stat.ggcall || 0) + 1;
    else if (kind === 'allstar') save.stat.ascall = (save.stat.ascall || 0) + 1;
    saveGame();
    return { ok: true, card: save.roster[idx], src: d, kind: kind, badgeUsed: useBadge };
  }
  // 기존 국가대표 소집 함수 (하위 호환)
  function actNationalCall(baseUid, targetDataUid, matUids) {
    return actSpecialCall('national', baseUid, targetDataUid, matUids);
  }

  /* ------------------------------------------------------------------
     11. 출석 / 업적 / 상점 / 이벤트
     ------------------------------------------------------------------ */
  function attendStatus() {
    var a = save.attend || { last: '', streak: 0, day: 0 };
    var today = todayStr();
    return { can: a.last !== today, day: (a.day % 7) + 1, streak: a.streak || 0, claimedToday: a.last === today };
  }
  function doAttend() {
    var a = save.attend;
    var today = todayStr();
    if (a.last === today) return { ok: false, msg: '오늘은 이미 출석했습니다.' };
    var day = (a.day % 7) + 1;
    var rw = ATTEND_REWARDS[day - 1];
    applyReward(rw);
    // 연속 출석 계산
    var y = new Date(); y.setDate(y.getDate() - 1);
    var ystr = y.getFullYear() + '-' + ('0' + (y.getMonth() + 1)).slice(-2) + '-' + ('0' + y.getDate()).slice(-2);
    a.streak = (a.last === ystr) ? (a.streak || 0) + 1 : 1;
    a.last = today;
    a.day = day % 7;
    save.stat.attends = (save.stat.attends || 0) + 1;
    saveGame();
    return { ok: true, day: day, reward: rw };
  }

  var SHOP_ITEMS = [
    { id: 'tc5', ico: '🎴', name: '훈련 카드 ×5', desc: '카드 훈련 경험치 +600', price: { pt: 4000 }, give: { tc: 5 } },
    { id: 'hc3', ico: '⚒', name: '강화 카드 ×3', desc: '강화 성공률 보정 재료 3장', price: { pt: 6000 }, give: { hc: 3 } },
    { id: 'lb1', ico: '🔓', name: '돌파권 ×1', desc: '한계 돌파(+5 → +10) 재료 1장', price: { pt: 25000 }, give: { lb: 1 } },
    { id: 'tk1', ico: '🎟', name: '스카우트권 ×1', desc: '시즌 무작위 스카우트 1회 무료', price: { pt: 30000 }, give: { tk: 1 } },
    { id: 'cash', ico: '💰', name: '자금 ₩500만', desc: '포인트로 자금을 교환합니다', price: { pt: 15000 }, give: { cash: 5000000 } },
    { id: 'pt', ico: '🔵', name: '포인트 10,000', desc: '자금으로 포인트를 교환합니다', price: { cash: 3000000 }, give: { pt: 10000 } },
    { id: 'all10', ico: '🎁', name: '올인원 패키지', desc: '훈련카드 5 · 강화카드 3 · 돌파권 1 · 스카우트권 1', price: { pt: 48000 }, give: { tc: 5, hc: 3, lb: 1, tk: 1 } }
  ];
  function buyShop(id) {
    var it = null; for (var i = 0; i < SHOP_ITEMS.length; i++) if (SHOP_ITEMS[i].id === id) it = SHOP_ITEMS[i];
    if (!it) return { ok: false };
    if (it.price.pt && (save.res.pt || 0) < it.price.pt) return { ok: false, msg: '포인트가 부족합니다.' };
    if (it.price.cash && (save.res.cash || 0) < it.price.cash) return { ok: false, msg: '자금이 부족합니다.' };
    if (it.price.pt) save.res.pt -= it.price.pt;
    if (it.price.cash) save.res.cash -= it.price.cash;
    applyReward(it.give);
    saveGame();
    return { ok: true, item: it };
  }

  /* ---- v1.2.3 특별 상점 (레전드 코인 상점) — 아이템·재료만! 카드 팩 없음! ---- */
  function buySpecialShop(id) {
    var it = null; for (var i = 0; i < SP_SHOP_ITEMS.length; i++) if (SP_SHOP_ITEMS[i].id === id) it = SP_SHOP_ITEMS[i];
    if (!it) return { ok: false, msg: '상품을 찾을 수 없습니다.' };
    if ((save.res.lc || 0) < (it.price.lc || 0)) return { ok: false, msg: '레전드 코인이 부족합니다. (필요 ' + fmtInt(it.price.lc) + ')' };
    save.res.lc -= it.price.lc;
    applyReward(it.give);
    saveGame();
    return { ok: true, item: it };
  }

  /* ---- v1.2.3 이벤트: 우승 레전드 승부 (~ 2027.01.17) ---- */
  function eventDday() {
    var endDay = new Date('2027-01-17T00:00:00+09:00').getTime();
    var now = new Date();
    var todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    var diff = Math.round((endDay - todayStart) / 86400000);
    if (diff < 0) return { over: true, days: 0, text: '기간 종료' };
    return { over: false, days: diff, text: diff === 0 ? 'D-DAY' : 'D-' + diff };
  }
  function eventTierLineup(tierIdx) {
    var t = EVENT_TIERS[tierIdx];
    var batters = t.batters.map(function (b, i) { return { name: b[0], pos: b[1], order: i + 1, slot: (i + 1) + '번', ovr: t.ovr + TIER_OFF_BAT[i] }; });
    var sp = t.sp.map(function (n, i) { return { name: n, pos: 'SP', ovr: t.ovr + TIER_OFF_SP[i] }; });
    var rp = t.rp.map(function (n, i) { return { name: n, pos: 'RP', ovr: t.ovr + TIER_OFF_RP[i] }; });
    return { batters: batters, sp: sp, rp: rp };
  }
  function simulateEventGame(tierIdx) {
    var t = EVENT_TIERS[tierIdx];
    if (!t) return null;
    var myPow = r1(teamPower().power + 1.0);   // 홈 어드밴티지 +1.0 (내 팀 홈)
    return simulateGame(save.teamId, t.teamId, {
      homePow: myPow, awayPow: t.ovr,
      awayPlay: eventTierLineup(tierIdx),
      homeName: teamShort(save.teamId), awayName: t.label,
      homeFull: teamOf(save.teamId).name, awayFull: t.champ
    });
  }
  function recordEventResult(sim, ctx) {
    var tierIdx = ctx && ctx.tier != null ? ctx.tier : 0;
    var t = EVENT_TIERS[tierIdx];
    var win = sim.winnerId === save.teamId, draw = !!sim.draw;
    save.stat.games = (save.stat.games || 0) + 1;
    save.stat.eventPlays = (save.stat.eventPlays || 0) + 1;
    if (win) {
      save.stat.wins = (save.stat.wins || 0) + 1;
      save.eventWins = (save.eventWins || 0) + 1;
    } else if (draw) save.stat.draws = (save.stat.draws || 0) + 1;
    else save.stat.losses = (save.stat.losses || 0) + 1;
    var lc = win ? t.coinWin : t.coinLose;
    save.res.lc = (save.res.lc || 0) + lc;
    if (win) save.res.lbox = (save.res.lbox || 0) + 1;
    save.lastEventTier = tierIdx;
    saveGame();
    return { win: win, draw: draw, lc: lc, box: win ? 1 : 0, tier: t, tierIdx: tierIdx };
  }
  function startEventMatch(tierIdx, quick) {
    var t = EVENT_TIERS[tierIdx];
    if (!t) { toast('이벤트 정보를 찾을 수 없습니다.'); return; }
    if (eventDday().over) { toast('우승 레전드 승부 이벤트 기간이 종료되었습니다. (' + EVENT_PERIOD_TEXT + ')'); return; }
    var sim = simulateEventGame(tierIdx);
    if (!sim) return;
    var ctx = { mode: 'event', tier: tierIdx, label: t.name };
    if (quick) {
      finishMatchFlow(sim, ctx);
      return;
    }
    pendingGame = { sim: sim, ctx: ctx };
    var ml = byId('matchLoading');
    byId('mlTitle').textContent = '우승 레전드 승부 · ' + t.name + ' (OVR ' + t.ovr + ')';
    byId('mlMatch').textContent = sim.awayName + ' (' + t.champ + ') vs ' + sim.homeName;
    ml.hidden = false; ml.classList.remove('is-hidden'); ml.setAttribute('aria-hidden', 'false');
    setTimeout(function () {
      ml.classList.add('is-hidden');
      setTimeout(function () { ml.hidden = true; }, 460);
      Live.open(sim, ctx);
    }, 1200);
  }
  function showEventResultModal(sim, ctx, ev) {
    var t = ev.tier;
    var win = ev.win, draw = ev.draw;
    var homeWL = winLoseCls(sim.hs, sim.as), awayWL = winLoseCls(sim.as, sim.hs);
    var h = '<div class="result-hero"><div class="rh-label">🏆 우승 레전드 승부 · ' + esc(t.name) + ' (OVR ' + t.ovr + ')</div>'
      + '<div class="rh-score"><span class="rh-' + homeWL + '">' + esc(teamShort(sim.homeId)) + ' ' + sim.hs + '</span><small>:</small><span class="rh-' + awayWL + '">' + sim.as + ' ' + esc(sim.awayName) + '</span></div>'
      + '<div class="rh-teams">' + esc(sim.homeFull) + ' vs ' + esc(sim.awayFull) + ' · 상대 라인업 OVR ' + t.ovr + '</div></div>';
    if (sim.mvp) {
      h += '<div class="mvp-banner"><span class="mvp-ico">🏅</span><div>경기 MVP — <b>' + esc(sim.mvp.name) + '</b> (' + esc(sim.mvp.side) + ') · ' + esc(sim.mvp.line) + '</div></div>';
    }
    h += linescoreHtml(sim);
    h += '<div class="notice ok">이벤트 보상: <b>레전드 코인 +' + fmtInt(ev.lc) + '</b>' + (ev.box ? ' · <b>랜덤박스 ×' + ev.box + '</b>' : '') + (win ? '' : ' <span class="dim">(위로 보상)</span>') + '</div>';
    h += '<div class="hint">보유 레전드 코인 <b>' + fmtInt(save.res.lc) + '</b> · 보유 랜덤박스 <b>' + fmtInt(save.res.lbox) + '</b>개' + (save.res.lbox > 0 ? ' — 이벤트 페이지나 특별 상점에서 열 수 있습니다.' : '') + '</div>';
    if (save.res.lbox > 0) h += '<div class="btn-row"><button type="button" class="btn btn-gold" data-act="lbox-open">🎁 랜덤박스 열기</button></div>';
    h += '<details class="mt10"><summary style="cursor:pointer;font-weight:800;font-size:13px">📋 전체 박스스코어 보기</summary>' + boxHtml(sim) + '</details>';
    h += '<div class="modal-foot"><button type="button" class="btn btn-primary" data-act="modal-close">확인</button></div>';
    openModal({ title: (win ? '🎉 승리!' : draw ? '🤝 무승부' : '😢 패배') + ' — ' + t.champ + ' 격파 도전', body: h });
    render();
  }
  // 랜덤박스 열기 — P · ₩ · 훈련/강화카드 · 돌파권 · 스카우트권 · 골든/올스타 배지 · 보너스 레전드 코인
  function openRandomBox() {
    if (!save) return { ok: false, msg: '저장된 게임이 없습니다.' };
    if ((save.res.lbox || 0) < 1) return { ok: false, msg: '보유한 랜덤박스가 없습니다.' };
    save.res.lbox -= 1;
    var tier = 0;
    if (save.lastEventTier != null && save.lastEventTier >= 0) tier = save.lastEventTier;
    var roll = Math.random() * 100, acc = 0, key = 'pt';
    for (var i = 0; i < LBOX_TABLE.length; i++) { acc += LBOX_TABLE[i].w; if (roll < acc) { key = LBOX_TABLE[i].key; break; } }
    var prize = null;
    if (key === 'pt') prize = { key: key, ico: '🔵', name: '포인트', reward: { pt: 5000 + 2500 * tier } };
    else if (key === 'cash') prize = { key: key, ico: '💰', name: '자금', reward: { cash: 3000000 + 1000000 * tier } };
    else if (key === 'tc') prize = { key: key, ico: '🎴', name: '훈련 카드', reward: { tc: 2 + Math.floor(tier / 2) } };
    else if (key === 'hc') prize = { key: key, ico: '⚒', name: '강화 카드', reward: { hc: 2 + Math.floor(tier / 3) } };
    else if (key === 'lb') prize = { key: key, ico: '🔓', name: '돌파권', reward: { lb: 1 } };
    else if (key === 'tk') prize = { key: key, ico: '🎟', name: '스카우트권', reward: { tk: 1 } };
    else if (key === 'gbadge') prize = { key: key, ico: '🥇', name: '골든 배지', reward: { gbadge: 1 } };
    else if (key === 'abadge') prize = { key: key, ico: '⭐', name: '올스타 배지', reward: { abadge: 1 } };
    else prize = { key: 'lc', ico: '🪙', name: '보너스 레전드 코인', reward: { lc: 20 + 15 * tier } };
    applyReward(prize.reward);
    saveGame();
    return { ok: true, prize: prize, text: rewardText(prize.reward) };
  }
  function showRandomBoxModal(res) {
    if (!res.ok) { toast(res.msg); return; }
    var p = res.prize;
    var html = '<div class="draw-flash lbox-flash"><div class="lbox-ico">🎁</div><div class="lbox-prize">' + p.ico + ' <b>' + esc(p.name) + '</b></div>'
      + '<div class="notice ok" style="margin-top:10px">획득: <b>' + esc(res.text) + '</b></div>'
      + '<div class="hint">남은 랜덤박스 <b>' + fmtInt(save.res.lbox) + '</b>개</div>'
      + '<div class="modal-foot"><button type="button" class="btn btn-primary" data-act="modal-close">확인</button></div></div>';
    updateModal('🎁 랜덤박스 열기!', html);
    updateHeader(); render();
  }

  /* ------------------------------------------------------------------
     11-B. 전체 플레이어 랭킹 (v1.5.0) — Supabase REST · 1~3위 일일 보너스
     ------------------------------------------------------------------ */
  // 서버 주소와 publishable 키는 supabase-config.js 한 곳에서만 읽는다.
  // (다른 Supabase 프로젝트로 옮길 때 그 파일의 두 줄만 바꾸면 된다. secret 키는 절대 넣지 않는다.)
  var RANK_TABLE = 'kbo_rankings';
  var RANK_TOP_N = 50;
  var RANK_MIN_GAMES = 10;
  var RANK_PLAYER_KEY = 'kbo_legend_player_id';
  var RANK_BONUS_KEY = 'kbo_legend_rank_bonus_v1';
  var RANK_SYNC_THROTTLE_MS = 15000;
  var RANK_CATS = {
    ovr: { key: 'ovr', label: '팀 OVR', ico: '🏆' },
    win: { key: 'win', label: '통산 승률', ico: '📈', minGames: RANK_MIN_GAMES }
  };
  // 1~3위 일일 보너스 — 종목(팀 OVR / 통산 승률)별 하루 1회 · 서울 날짜 기준
  var RANK_BONUS = {
    1: { medal: '🥇', reward: { pt: 3000, cash: 3000000, tk: 1, hc: 2 }, text: 'P 3,000 · ₩300만 · 스카우트권 1 · 강화카드 2' },
    2: { medal: '🥈', reward: { pt: 2000, cash: 2000000, tc: 2, hc: 1 }, text: 'P 2,000 · ₩200만 · 훈련카드 2 · 강화카드 1' },
    3: { medal: '🥉', reward: { pt: 1000, cash: 1000000, tc: 1, hc: 1 }, text: 'P 1,000 · ₩100만 · 훈련카드 1 · 강화카드 1' }
  };
  var RANK_MEDALS = { 1: '🥇', 2: '🥈', 3: '🥉' };
  var memPlayerId = null;
  var rankState = {
    tab: 'ovr', rows: { ovr: null, win: null }, loading: { ovr: false, win: false },
    missing: false, err: '', syncing: false, lastSyncAt: 0, lastSyncKind: '',
    fetchedAt: 0, claimBusy: false
  };

  function rankConfig() {
    var c = (typeof window !== 'undefined' && window.KBO_SUPABASE_CONFIG) ? window.KBO_SUPABASE_CONFIG : null;
    if (!c || !c.supabaseUrl || !c.publishableKey) return null;
    return { supabaseUrl: String(c.supabaseUrl), publishableKey: String(c.publishableKey) };
  }

  // 서울(Asia/Seoul) 날짜 YYYY-MM-DD — 일일 보너스 초기화 기준
  function seoulDateStr(ts) {
    var d = new Date((ts == null ? Date.now() : ts) + 9 * 3600 * 1000);
    return d.getUTCFullYear() + '-' + ('0' + (d.getUTCMonth() + 1)).slice(-2) + '-' + ('0' + d.getUTCDate()).slice(-2);
  }

  // UUID v4 (crypto.randomUUID → getRandomValues → Math.random 폴백)
  function uuidV4() {
    try {
      var cr = (typeof crypto !== 'undefined') ? crypto : null;
      if (cr && typeof cr.randomUUID === 'function') return String(cr.randomUUID());
      if (cr && typeof cr.getRandomValues === 'function') {
        var b = new Uint8Array(16); cr.getRandomValues(b);
        b[6] = (b[6] & 0x0f) | 0x40; b[8] = (b[8] & 0x3f) | 0x80;
        var hx = '';
        for (var i = 0; i < 16; i++) hx += ('0' + b[i].toString(16)).slice(-2);
        return hx.slice(0, 8) + '-' + hx.slice(8, 12) + '-' + hx.slice(12, 16) + '-' + hx.slice(16, 20) + '-' + hx.slice(20, 32);
      }
    } catch (e) {}
    var s = '';
    for (var j = 0; j < 32; j++) s += Math.floor(Math.random() * 16).toString(16);
    var v4 = ((parseInt(s.charAt(16), 16) & 0x3) | 0x8).toString(16);
    return s.slice(0, 8) + '-' + s.slice(8, 12) + '-4' + s.slice(13, 16) + '-' + v4 + s.slice(17, 20) + '-' + s.slice(20, 32);
  }

  // 브라우저마다 하나뿐인 익명 player_id (localStorage kbo_legend_player_id)
  function getPlayerId() {
    try {
      var v = localStorage.getItem(RANK_PLAYER_KEY);
      if (v && /^[0-9a-fA-F-]{16,64}$/.test(String(v))) return String(v);
      var id = uuidV4();
      localStorage.setItem(RANK_PLAYER_KEY, id);
      return id;
    } catch (e) {}
    if (!memPlayerId) memPlayerId = uuidV4();
    return memPlayerId;
  }

  // 서버에 보낼 내 기록 — 실명·연락처 등 개인정보는 일절 보내지 않는다(익명 player_id + 구단/전적만)
  function rankRecord() {
    if (!save) return null;
    var t = teamOf(save.teamId);
    if (!t) return null;
    var tp = teamPower();
    var stt = save.stat || {};
    var w = Math.max(0, Math.floor(Number(stt.wins) || 0));
    var l = Math.max(0, Math.floor(Number(stt.losses) || 0));
    var d = Math.max(0, Math.floor(Number(stt.draws) || 0));
    var g = w + l + d;
    var dec = w + l;   // 야구 승률 = 승 / (승 + 패)
    var wr = dec > 0 ? Math.round((w / dec) * 10000) / 10000 : 0;
    wr = clamp(wr, 0, 1);
    var ovr = Math.round(clamp(tp.avg, 0, 300) * 10) / 10;
    return {
      player_id: getPlayerId(),
      team_name: String(t.name).slice(0, 24),
      club_code: String(save.teamId || ''),
      team_ovr: ovr, wins: w, losses: l, draws: d, games: g, win_rate: wr,
      updated_at: new Date().toISOString()
    };
  }

  // Supabase REST 요청 (SDK 없이 fetch + apikey/publishable 키만 사용)
  function rankRequest(method, query, body, prefer) {
    var cfg = rankConfig();
    if (!cfg) return Promise.resolve({ ok: false, kind: 'noconfig' });
    if (typeof fetch !== 'function') return Promise.resolve({ ok: false, kind: 'neterr' });
    var url = cfg.supabaseUrl.replace(/\/+$/, '') + '/rest/v1/' + RANK_TABLE + (query ? '?' + query : '');
    var headers = { 'apikey': cfg.publishableKey, 'Authorization': 'Bearer ' + cfg.publishableKey, 'Accept': 'application/json' };
    if (body != null) headers['Content-Type'] = 'application/json';
    if (prefer) headers['Prefer'] = prefer;
    var opts = { method: method, headers: headers };
    if (body != null) opts.body = JSON.stringify(body);
    return fetch(url, opts).then(function (res) {
      var st = res.status;
      return res.text().then(function (txt) {
        var data = null;
        try { data = txt ? JSON.parse(txt) : null; } catch (e) { data = null; }
        if (res.ok) return { ok: true, status: st, data: data };
        var code = data && (data.code || (data.error && data.error.code)) || '';
        var msg = (data && (data.message || data.msg)) || '';
        var kind = 'error';
        if (st === 404 || code === 'PGRST205' || code === 'PGRST202' || code === '42P01' || /Could not find the table/i.test(txt || '')) kind = 'missing';
        else if (st === 401 || st === 403 || code === '42501' || code === 'PGRST301') kind = 'denied';
        return { ok: false, status: st, kind: kind, code: code, message: msg };
      });
    }).catch(function () { return { ok: false, kind: 'neterr' }; });
  }

  function rankErrText(kind) {
    if (kind === 'missing') return '랭킹 서버 테이블 적용 대기 중 — schema.sql 실행 후 바로 연동돼요';
    if (kind === 'noconfig') return '랭킹 서버 설정(supabase-config.js)이 없어 온라인 랭킹을 불러올 수 없어요';
    if (kind === 'neterr') return '랭킹 서버에 연결하지 못했어요. 네트워크를 확인한 뒤 다시 시도해 주세요';
    if (kind === 'denied') return '랭킹 서버 접근이 거부됐어요. schema.sql의 권한(GRANT·RLS) 설정을 확인해 주세요';
    return '랭킹 서버 오류로 불러오지 못했어요. 잠시 후 다시 시도해 주세요';
  }

  // 내 기록 upsert — player_id 기준 merge-duplicates. force 없이 부르면 15초 스로틀로 요청 폭주를 막는다.
  function rankSync(opts) {
    opts = opts || {};
    if (!save) return Promise.resolve({ ok: false, kind: 'nosave' });
    if (!rankConfig()) return Promise.resolve({ ok: false, kind: 'noconfig' });
    var now = Date.now();
    if (!opts.force) {
      if (rankState.syncing) return Promise.resolve({ ok: true, skipped: true, kind: 'busy' });
      if (rankState.lastSyncAt && (now - rankState.lastSyncAt) < RANK_SYNC_THROTTLE_MS) return Promise.resolve({ ok: true, skipped: true, kind: 'throttle' });
    }
    var rec = rankRecord();
    if (!rec) return Promise.resolve({ ok: false, kind: 'nosave' });
    rankState.syncing = true;
    rankState.lastSyncAt = now;
    return rankRequest('POST', 'on_conflict=player_id', rec, 'resolution=merge-duplicates,return=minimal').then(function (r) {
      rankState.syncing = false;
      rankState.lastSyncKind = r.ok ? 'ok' : r.kind;
      if (r.ok) rankState.lastSyncAt = Date.now(); else rankState.lastSyncAt = 0;
      return r;
    });
  }

  // 랭킹 상위 50 — 팀 OVR(team_ovr desc, updated_at asc) / 통산 승률(win_rate desc, games desc, updated_at asc · 10경기 이상)
  function rankFetchTop(cat) {
    cat = (cat === 'win') ? 'win' : 'ovr';
    var order = cat === 'win' ? 'win_rate.desc,games.desc,updated_at.asc' : 'team_ovr.desc,updated_at.asc';
    var q = 'select=player_id,team_name,club_code,team_ovr,wins,losses,draws,games,win_rate,updated_at&order=' + order + '&limit=' + RANK_TOP_N;
    if (cat === 'win') q += '&games=gte.' + RANK_MIN_GAMES;
    return rankRequest('GET', q, null, null).then(function (r) {
      if (!r.ok) return r;
      return { ok: true, rows: Array.isArray(r.data) ? r.data : [] };
    });
  }

  function rankMyRank(cat) {
    var rows = rankState.rows && rankState.rows[cat];
    if (!rows || !rows.length) return 0;
    var pid = getPlayerId();
    for (var i = 0; i < rows.length; i++) if (rows[i] && rows[i].player_id === pid) return i + 1;
    return 0;
  }

  function rankBonusState() {
    try {
      var raw = localStorage.getItem(RANK_BONUS_KEY);
      var o = raw ? JSON.parse(raw) : null;
      if (o && typeof o === 'object' && Object.prototype.toString.call(o) === '[object Object]') return o;
    } catch (e) {}
    return {};
  }
  function rankBonusClaimed(cat, dateStr) {
    var st = rankBonusState(), cur = st[cat], today = dateStr || seoulDateStr();
    if (!cur) return false;
    if (typeof cur === 'string') return cur === today;
    return cur.date === today;
  }
  function markRankBonusClaimed(cat, rank) {
    var st = rankBonusState();
    st[cat] = { date: seoulDateStr(), rank: rank, at: Date.now() };
    try { localStorage.setItem(RANK_BONUS_KEY, JSON.stringify(st)); } catch (e) {}
  }

  function rankWinRateText(wr) {
    var v = Math.max(0, Math.min(1, Number(wr) || 0));
    var t = (Math.round(v * 1000) / 1000).toFixed(3);
    return t.charAt(0) === '0' ? t.slice(1) : t;
  }
  function rankShortId(pid) {
    var s = String(pid || '').replace(/-/g, '');
    return s ? s.slice(-4) : '????';
  }

  // 보너스 받기 버튼 상태 — 서버 데이터로 1~3위가 확인되고 오늘 아직 안 받았을 때만 활성화
  function rankClaimState(cat) {
    if (rankState.missing) return { can: false, reason: 'missing', text: rankErrText('missing') };
    if (rankState.loading[cat] || rankState.rows[cat] == null) {
      if (rankState.err) return { can: false, reason: 'err', text: rankErrText('error') };
      return { can: false, reason: 'loading', text: '순위 확인 중...' };
    }
    if (rankState.err) return { can: false, reason: 'err', text: rankErrText('error') };
    if (rankBonusClaimed(cat)) {
      var st = rankBonusState()[cat];
      var rk = (st && st.rank) ? st.rank : 0;
      return { can: false, reason: 'claimed', text: '오늘 보너스를 이미 받았어요 ✓' + (rk ? ' (' + rk + '위)' : '') };
    }
    var rank = rankMyRank(cat);
    if (rank >= 1 && rank <= 3) return { can: true, reason: 'ok', text: '현재 ' + rank + '위 — 오늘 보너스를 받을 수 있어요!' };
    var rec = rankRecord();
    if (cat === 'win' && rec && rec.games < RANK_MIN_GAMES) {
      return { can: false, reason: 'mingames', text: '통산 ' + RANK_MIN_GAMES + '경기 이상 완료 시 등록 (현재 ' + rec.games + '경기)' };
    }
    if (rank > 3) return { can: false, reason: 'notop3', text: '현재 ' + rank + '위 — 1~3위 진입 시 받을 수 있어요' };
    return { can: false, reason: 'out', text: '상위 ' + RANK_TOP_N + '위 밖이에요 — 기록을 갱신하면 순위가 반영돼요' };
  }

  function rankBonusBannerHtml(cat) {
    var cs = rankClaimState(cat);
    var h = '<div class="rank-bonus">'
      + '<div class="rank-bonus-head"><b>🏅 ' + esc(RANK_CATS[cat].label) + ' 1~3위 일일 보너스</b><span>하루 1회 · 종목별</span></div>';
    for (var rk = 1; rk <= 3; rk++) {
      h += '<div class="rank-bonus-row"><span class="rank-bonus-medal">' + RANK_BONUS[rk].medal + '</span><b>' + rk + '위</b><span class="rank-bonus-prize">' + esc(RANK_BONUS[rk].text) + '</span></div>';
    }
    h += '<div class="rank-claim-row"><div class="rank-claim-info' + (cs.can ? ' can' : '') + '">' + esc(cs.text) + '</div>'
      + '<button type="button" class="btn btn-primary btn-sm rank-claim-btn" data-act="rank-claim"' + (cs.can && !rankState.claimBusy ? '' : ' disabled') + '>' + (rankState.claimBusy ? '확인 중...' : '보너스 받기') + '</button></div>';
    h += '</div>';
    return h;
  }

  function rankNoticeHtml() {
    var h = '';
    if (rankState.missing) {
      h += '<div class="notice warn rank-notice">🛠 <b>랭킹 서버 테이블 적용 대기 중</b> — <code>schema.sql</code> 실행 후 바로 연동돼요.<br><span class="dim">Supabase SQL Editor에서 <code>kbo-legend-notes/schema.sql</code>을 한 번 실행하면 순위표가 바로 열립니다. 지금은 내 기록 카드만 표시돼요.</span></div>';
    } else if (rankState.err) {
      h += '<div class="notice warn rank-notice">⚠️ ' + esc(rankState.err) + '</div>';
    }
    return h;
  }

  function rankMyCardHtml(cat) {
    var rec = rankRecord();
    if (!rec) return '';
    var t = teamOf(save.teamId);
    var rank = rankMyRank(cat);
    var rankTxt = rank ? (rank + '위') : ((rankState.loading[cat] || rankState.rows[cat] == null) ? '—' : (rankState.missing ? '—' : '순위권 밖'));
    var h = '<div class="rank-my">'
      + '<div class="rank-my-head"><b>👤 내 기록</b><span class="rank-my-id">익명 #' + esc(rankShortId(rec.player_id)) + '</span></div>'
      + '<div class="rank-my-grid">'
      + '<div class="rank-my-cell"><small>구단</small><b>' + esc(t ? t.name : rec.team_name) + '</b></div>'
      + '<div class="rank-my-cell"><small>팀 OVR</small><b>' + rec.team_ovr.toFixed(1) + '</b></div>'
      + '<div class="rank-my-cell"><small>통산 전적</small><b>' + rec.wins + '승 ' + rec.losses + '패' + (rec.draws ? ' ' + rec.draws + '무' : '') + '</b></div>'
      + '<div class="rank-my-cell"><small>통산 승률</small><b>' + rankWinRateText(rec.win_rate) + '</b></div>'
      + '</div>';
    if (cat === 'win') {
      var done = Math.min(rec.games, RANK_MIN_GAMES);
      var pct = Math.round(done * 100 / RANK_MIN_GAMES);
      h += '<div class="rank-min">'
        + '<div class="rank-min-txt">' + (rec.games >= RANK_MIN_GAMES ? '✅ <b>통산 ' + RANK_MIN_GAMES + '경기 이상</b> 완료 — 랭킹에 등록돼요' : '⏳ <b>통산 ' + RANK_MIN_GAMES + '경기 이상</b> 완료 시 등록 (' + rec.games + ' / ' + RANK_MIN_GAMES + '경기)') + '</div>'
        + '<div class="rank-min-bar"><i style="width:' + pct + '%"></i></div></div>';
    }
    h += '<div class="rank-my-foot"><span class="rank-my-rank">현재 순위 <b>' + esc(rankTxt) + '</b></span>'
      + '<button type="button" class="btn btn-outline btn-sm" data-act="rank-sync"' + (rankState.loading[cat] ? ' disabled' : '') + '>🔄 내 기록 갱신</button></div>'
      + '</div>';
    return h;
  }

  function rankListHtml(cat) {
    if (rankState.missing) return '<div class="rank-empty">랭킹 서버 테이블이 아직 없어서 순위를 표시할 수 없어요.<br>schema.sql 실행 후 이 화면을 다시 열면 바로 보여요!</div>';
    var rows = rankState.rows[cat];
    if (rankState.loading[cat] || rows == null) {
      if (rankState.err) return '<div class="rank-empty">⚠️ ' + esc(rankState.err) + '</div>';
      return '<div class="rank-empty">⏳ 순위를 불러오는 중...</div>';
    }
    if (!rows.length) {
      return '<div class="rank-empty">아직 등록된 기록이 없어요.' + (cat === 'win' ? '<br>통산 ' + RANK_MIN_GAMES + '경기 이상 완료한 첫 번째 감독이 되어 보세요!' : '<br>첫 번째 감독이 되어 보세요!') + '</div>';
    }
    var pid = getPlayerId();
    var h = '<div class="rank-list-head"><span>순위</span><span>' + (cat === 'win' ? '통산 승률 · 전적' : '팀 OVR') + '</span></div><div class="rank-list">';
    rows.forEach(function (r, i) {
      if (!r) return;
      var rk = i + 1;
      var me = r.player_id === pid;
      var medal = RANK_MEDALS[rk];
      var val = cat === 'win'
        ? rankWinRateText(r.win_rate) + '<small>' + (Number(r.wins) || 0) + '승 ' + (Number(r.losses) || 0) + '패 · ' + (Number(r.games) || 0) + '경기</small>'
        : (Number(r.team_ovr) || 0).toFixed(1) + '<small>팀 OVR</small>';
      h += '<div class="rank-row' + (me ? ' me' : '') + (rk <= 3 ? ' top top' + rk : '') + '">'
        + '<span class="rank-no">' + (medal || rk) + '</span>'
        + '<div class="rank-team"><b>' + esc(r.team_name || '-') + '</b><small>익명 #' + esc(rankShortId(r.player_id)) + (me ? ' · 나' : '') + '</small></div>'
        + '<div class="rank-val">' + val + '</div>'
        + '</div>';
    });
    h += '</div><div class="rank-foot-note">상위 ' + RANK_TOP_N + '명 · ' + (cat === 'win' ? '통산 ' + RANK_MIN_GAMES + '경기 이상' : '모든 감독') + ' · 서버 실시간 기준</div>';
    return h;
  }

  function rankingModalHtml() {
    var cat = rankState.tab === 'win' ? 'win' : 'ovr';
    var h = '<div id="rankModal" class="rank-modal">';
    h += '<div class="subtabs rank-tabs">'
      + '<button type="button" class="subtab' + (cat === 'ovr' ? ' on' : '') + '" data-act="rank-tab" data-v="ovr">🏆 팀 OVR</button>'
      + '<button type="button" class="subtab' + (cat === 'win' ? ' on' : '') + '" data-act="rank-tab" data-v="win">📈 통산 승률</button>'
      + '</div>';
    h += '<div class="rank-lead">전체 감독이 함께 겨루는 실시간 랭킹! 브라우저마다 익명 ID 하나로 <b>내 팀 OVR</b>과 <b>통산 승률</b>이 자동 등록·갱신됩니다. <span class="dim">이름·연락처 같은 개인정보는 전송하지 않아요.</span></div>';
    h += rankBonusBannerHtml(cat);
    h += rankNoticeHtml();
    h += rankMyCardHtml(cat);
    h += rankListHtml(cat);
    h += '<div class="modal-foot"><button type="button" class="btn btn-outline" data-act="modal-close">닫기</button></div>';
    h += '</div>';
    return h;
  }

  function refreshRankModal() {
    var body = byId('modalBody');
    if (!body) return;
    if (String(body.innerHTML || '').indexOf('id="rankModal"') < 0) return;   // 다른 모달이 떠 있으면 건드리지 않는다
    updateModal('🏆 전체 플레이어 랭킹', rankingModalHtml());
  }

  function openRankingModal() {
    if (!save) return;
    rankState.tab = rankState.tab === 'win' ? 'win' : 'ovr';
    rankState.rows = { ovr: null, win: null };
    rankState.loading = { ovr: false, win: false };
    rankState.missing = false; rankState.err = ''; rankState.fetchedAt = 0; rankState.claimBusy = false;
    openModal({ title: '🏆 전체 플레이어 랭킹', body: rankingModalHtml() });
    rankRefresh(true);
  }

  // 현재 탭의 상위 50을 서버에서 읽어 rankState.rows[cat]에 채운다
  function rankLoadInto(cat) {
    return rankFetchTop(cat).then(function (r) {
      if (r && r.ok) {
        rankState.rows[cat] = r.rows || [];
        rankState.fetchedAt = Date.now();
        if (rankState.tab === cat) rankState.err = '';
        return { ok: true, rows: rankState.rows[cat] };
      }
      var kind = (r && r.kind) || 'error';
      if (kind === 'missing') rankState.missing = true;
      else if (rankState.tab === cat) rankState.err = rankErrText(kind);
      rankState.rows[cat] = null;
      return { ok: false, kind: kind };
    });
  }

  // 모달 열기/탭 전환/수동 갱신 — 내 기록을 먼저 upsert(force)한 뒤 상위 50을 읽는다
  function rankRefresh(forceSync) {
    if (!save) return Promise.resolve({ ok: false, kind: 'nosave' });
    var cat = rankState.tab === 'win' ? 'win' : 'ovr';
    rankState.err = ''; rankState.missing = false;
    if (!rankConfig()) {
      rankState.err = rankErrText('noconfig'); rankState.loading[cat] = false;
      refreshRankModal();
      return Promise.resolve({ ok: false, kind: 'noconfig' });
    }
    rankState.loading[cat] = true;
    refreshRankModal();
    return rankSync({ force: !!forceSync }).then(function (sr) {
      if (sr && !sr.ok && sr.kind === 'missing') {
        rankState.missing = true; rankState.rows[cat] = null; rankState.loading[cat] = false;
        refreshRankModal();
        return sr;
      }
      if (sr && !sr.ok && (sr.kind === 'neterr' || sr.kind === 'noconfig')) {
        rankState.err = rankErrText(sr.kind); rankState.rows[cat] = null; rankState.loading[cat] = false;
        refreshRankModal();
        return sr;
      }
      return rankLoadInto(cat).then(function (lr) {
        rankState.loading[cat] = false;
        refreshRankModal();
        return lr;
      });
    });
  }

  function setRankTab(cat) {
    cat = (cat === 'win') ? 'win' : 'ovr';
    if (rankState.tab === cat) return;
    rankState.tab = cat;
    rankState.err = '';
    if (!rankState.missing && rankState.rows[cat] == null && !rankState.loading[cat]) {
      if (!rankConfig()) { rankState.err = rankErrText('noconfig'); refreshRankModal(); return; }
      rankState.loading[cat] = true;
      refreshRankModal();
      rankLoadInto(cat).then(function () { rankState.loading[cat] = false; refreshRankModal(); });
    } else {
      refreshRankModal();
    }
  }

  function manualRankSync() {
    if (!save) return Promise.resolve({ ok: false, kind: 'nosave' });
    var cat = rankState.tab === 'win' ? 'win' : 'ovr';
    rankState.err = ''; rankState.missing = false;
    rankState.loading[cat] = true;
    refreshRankModal();
    return rankSync({ force: true }).then(function (sr) {
      if (sr && !sr.ok && sr.kind === 'missing') {
        rankState.missing = true; rankState.rows[cat] = null; rankState.loading[cat] = false;
        refreshRankModal();
        toast('🛠 ' + rankErrText('missing'), 2600);
        return sr;
      }
      if (sr && !sr.ok && (sr.kind === 'neterr' || sr.kind === 'noconfig')) {
        rankState.err = rankErrText(sr.kind); rankState.rows[cat] = null; rankState.loading[cat] = false;
        refreshRankModal();
        toast('⚠️ ' + rankErrText(sr.kind), 2600);
        return sr;
      }
      return rankLoadInto(cat).then(function (lr) {
        rankState.loading[cat] = false;
        refreshRankModal();
        if (lr && lr.ok) toast('🔄 내 기록을 랭킹 서버에 갱신했어요!');
        else toast('⚠️ ' + (rankState.err || rankErrText(lr && lr.kind)), 2600);
        return lr;
      });
    });
  }

  // 1~3위 일일 보너스 수령 — 누르는 순간 서버에서 순위를 다시 확인(실시간 데이터 기준)한 뒤 지급
  function claimRankBonus() {
    if (!save) return Promise.resolve({ ok: false, reason: 'nosave' });
    if (rankState.claimBusy) return Promise.resolve({ ok: false, reason: 'busy' });
    var cat = rankState.tab === 'win' ? 'win' : 'ovr';
    if (rankState.missing) { toast('🛠 ' + rankErrText('missing'), 2600); return Promise.resolve({ ok: false, reason: 'missing' }); }
    if (rankState.loading[cat]) return Promise.resolve({ ok: false, reason: 'loading' });
    if (rankBonusClaimed(cat)) { refreshRankModal(); toast('오늘의 ' + RANK_CATS[cat].label + ' 보너스는 이미 받았어요.'); return Promise.resolve({ ok: false, reason: 'claimed' }); }
    rankState.claimBusy = true;
    refreshRankModal();
    return rankFetchTop(cat).then(function (r) {
      rankState.claimBusy = false;
      if (!r || !r.ok) {
        var kind = (r && r.kind) || 'error';
        if (kind === 'missing') rankState.missing = true; else rankState.err = rankErrText(kind);
        refreshRankModal();
        toast('⚠️ ' + rankErrText(kind), 2600);
        return { ok: false, reason: kind };
      }
      rankState.missing = false; rankState.err = '';
      rankState.rows[cat] = r.rows || [];
      var rank = rankMyRank(cat);
      if (rank < 1 || rank > 3) {
        refreshRankModal();
        toast('현재 ' + RANK_CATS[cat].label + ' ' + (rank ? rank + '위' : '순위권 밖') + ' — 1~3위만 보너스를 받을 수 있어요.', 2400);
        return { ok: false, reason: 'notop3', rank: rank };
      }
      if (rankBonusClaimed(cat)) {
        refreshRankModal();
        toast('오늘의 ' + RANK_CATS[cat].label + ' 보너스는 이미 받았어요.');
        return { ok: false, reason: 'claimed', rank: rank };
      }
      var b = RANK_BONUS[rank];
      applyReward(b.reward);
      markRankBonusClaimed(cat, rank);
      saveGame();
      updateHeader();
      refreshRankModal();
      toast('🏅 ' + RANK_CATS[cat].label + ' ' + rank + '위 보너스 획득! ' + b.text, 3200);
      return { ok: true, rank: rank, reward: b.reward };
    });
  }

  /* ------------------------------------------------------------------
     12. UI 헬퍼 (toast, modal, page)
     ------------------------------------------------------------------ */
  function toast(msg, ms) {
    var root = byId('toastRoot'); if (!root) return;
    var el = document.createElement('div'); el.className = 'toast'; el.innerHTML = msg;
    root.appendChild(el);
    setTimeout(function () { el.style.transition = 'opacity .25s'; el.style.opacity = '0'; setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 260); }, ms || 1900);
  }

  var modalScrollTop = 0;
  function openModal(html, opts) {
    opts = opts || {};
    var root = byId('modalRoot');
    if (!root.firstChild) {
      root.innerHTML = '<div class="modal-root"><div class="modal-backdrop" data-act="modal-close"></div><div class="modal" id="modalBox"><div class="modal-head"><div class="modal-title" id="modalTitle"></div><button type="button" class="modal-close" data-act="modal-close">✕</button></div><div class="modal-body" id="modalBody"></div></div></div>';
    }
    if (html != null) {
      var tb = byId('modalTitle'), bd = byId('modalBody');
      if (typeof html === 'object') { tb.innerHTML = html.title || ''; bd.innerHTML = html.body || ''; }
      else { bd.innerHTML = html; }
      modalScrollTop = 0;
      var box = byId('modalBox'); if (box) box.scrollTop = 0;
    } else {
      var box2 = byId('modalBox'); if (box2) modalScrollTop = box2.scrollTop;
    }
    document.body.classList.add('modal-open');
  }
  function updateModal(title, body) {
    var box = byId('modalBox'); if (!box) { openModal({ title: title, body: body }); return; }
    var st = box.scrollTop;
    byId('modalTitle').innerHTML = title; byId('modalBody').innerHTML = body;
    box.scrollTop = st;
  }
  function closeModal() {
    var root = byId('modalRoot'); if (root) root.innerHTML = '';
    document.body.classList.remove('modal-open');
  }

  function pageTitleOf(name) {
    return ({
      attend: '📅 출석체크', missions: '🏆 업적', national: '🎖 특별 소집', special: '🎖 특별 소집', help: '❓ 도움말',
      scout: '🎯 스카우트', league: '⚔️ 리그', event: '🎪 이벤트', spshop: '🛒 특별 상점', potdungeon: '💎 잠재력 배지 던전'
    }[name] || '');
  }
  function openPage(name) {
    if (name === 'national') name = 'special';   // v1.2.3 — 국가대표 소집 페이지 → 특별 소집 허브로 통합
    ui.page = name;
    var root = byId('pageRoot');
    root.hidden = false;
    var backLabel = (name === 'scout' || name === 'league' || name === 'potdungeon') ? '← 홈' : '← 뒤로';
    root.innerHTML = '<div class="page-topbar"><button type="button" class="backbtn" data-act="page-back">' + backLabel + '</button><h2>' + pageTitleOf(name) + '</h2></div><div class="page-body" id="pageBody"></div>';
    renderPage();
    try { root.scrollTop = 0; } catch (e) {}
  }
  function closePage() {
    ui.page = null;
    var root = byId('pageRoot');
    if (root) { root.hidden = true; root.innerHTML = ''; }
    render();
  }
  function renderPage() {
    var body = byId('pageBody'); if (!body) return;
    if (ui.page === 'attend') body.innerHTML = pageAttendHtml();
    else if (ui.page === 'missions') body.innerHTML = pageMissionsHtml();
    else if (ui.page === 'national' || ui.page === 'special') body.innerHTML = pageSpecialHtml();
    else if (ui.page === 'help') body.innerHTML = pageHelpHtml();
    else if (ui.page === 'scout') body.innerHTML = viewScout();
    else if (ui.page === 'league') body.innerHTML = viewLeague();
    else if (ui.page === 'event') body.innerHTML = pageEventHtml();
    else if (ui.page === 'spshop') body.innerHTML = viewSpecialShop();
    else if (ui.page === 'potdungeon') body.innerHTML = pagePotDungeon();
  }

  /* ------------------------------------------------------------------
     13. 카드 HTML
     ------------------------------------------------------------------ */
  // v1.2.1 — 사진 없는 선수 폴백 포트레이트: 두 글자 자르기 없이 이름 전체 표시 (길면 글자 크기 자동 축소)
  function fbNameSize(len, maxPx) {
    var base = maxPx || 30;
    if (len <= 2) return base;
    if (len === 3) return Math.round(base * 0.8);
    if (len === 4) return Math.round(base * 0.64);
    return Math.max(10, Math.round(base * 0.5));
  }
  function fbNameHtml(name, maxPx) {
    var n = String(name || '');
    return '<div class="c-fb-initial" style="font-size:' + fbNameSize(n.length, maxPx) + 'px">' + esc(n) + '</div>';
  }

  function cardHtml(c, size, actOverride) {
    var src = srcOf(c); if (!src) return '';
    var k = cardCalc(c);
    var spec = CARD_TYPES[src.cardType];
    var cls = 'card ' + spec.cls + ' s' + c.star + (size === 'mini' ? ' mini' : '');
    var tc = teamColor(src.teamId), tc2 = teamColor2(src.teamId);
    var img = '';
    var noimg = !src.photo;
    if (src.photo) img = photoImgHtml(src.photo, src.photoFallback, src.name, true);
    var starsHtml = '<div class="c-stars">' + stars(c.star) + '</div>';
    var enh = c.enh > 0 ? '<span class="c-enh">+' + c.enh + '</span>' : '';
    var lv = c.lv > 0 ? '<span class="c-lv">LV ' + c.lv + '</span>' : '';
    var sp = (c.spTrainLv || 0) > 0 ? '<span class="c-sp">특훈 Lv.' + (c.spTrainLv || 0) + '</span>' : '';
    return '<div class="' + cls + (noimg ? ' noimg' : '') + '" style="--tc:' + tc + ';--tc2:' + tc2 + '" data-act="' + (actOverride || 'card') + '" data-uid="' + c.uid + '">'
      + '<div class="c-art">' + img + '</div>'
      + '<div class="c-fb">' + fbNameHtml(src.name, 30) + '<div class="c-fb-num">' + esc(src.year) + ' · ' + esc(teamShort(src.teamId)) + '</div></div>'
      + '<div class="c-shine"></div><div class="c-shade"></div>'
      + '<div class="c-top"><span class="c-type">' + spec.tag + '</span><span class="c-ovr"><small>OVR</small><b>' + k.ovr + '</b></span></div>'
      + starsHtml + '<div class="c-year">' + src.year + '</div>' + lv + enh + sp
      + '<div class="c-pos">' + src.pos + '</div>'
      + '<div class="c-bottom"><div class="c-name ' + nameLenCls(src.name) + '">' + esc(src.name) + '</div><div class="c-team">' + esc(teamShort(src.teamId)) + ' · ' + spec.name + '</div></div>'
      + '</div>';
  }

  function dataCardHtml(d, locked, size) {
    // 도감용 — 데이터 카드(미보유 가능)
    var spec = CARD_TYPES[d.cardType];
    var cls = 'card ' + spec.cls + ' s' + d.star + (size === 'mini' ? ' mini' : '') + (locked ? ' locked' : '');
    var tc = teamColor(d.teamId), tc2 = teamColor2(d.teamId);
    var img = d.photo ? photoImgHtml(d.photo, d.photoFallback, d.name, true) : '';
    var noimg = !d.photo;
    return '<div class="' + cls + (noimg ? ' noimg' : '') + '" style="--tc:' + tc + ';--tc2:' + tc2 + '" data-act="dexcard" data-uid="' + d.uid + '">'
      + '<div class="c-art">' + img + '</div>'
      + '<div class="c-fb">' + fbNameHtml(d.name, 30) + '<div class="c-fb-num">' + esc(d.year) + ' · ' + esc(teamShort(d.teamId)) + '</div></div>'
      + '<div class="c-shine"></div><div class="c-shade"></div>'
      + '<div class="c-top"><span class="c-type">' + spec.tag + '</span><span class="c-ovr"><small>OVR</small><b>' + d.ovr + '</b></span></div>'
      + '<div class="c-stars">' + stars(d.star) + '</div><div class="c-year">' + d.year + '</div>'
      + '<div class="c-pos">' + d.pos + '</div>'
      + '<div class="c-bottom"><div class="c-name ' + nameLenCls(d.name) + '">' + esc(d.name) + '</div><div class="c-team">' + esc(teamShort(d.teamId)) + ' · ' + spec.name + '</div></div>'
      + (locked ? '<div class="c-lock">🔒</div>' : '')
      + '</div>';
  }

  function miniCardHtml(c) {
    var src = srcOf(c); if (!src) return '';
    var k = cardCalc(c);
    var spec = CARD_TYPES[src.cardType];
    return '<div class="card mini ' + spec.cls + ' s' + c.star + (src.photo ? '' : ' noimg') + '" style="--tc:' + teamColor(src.teamId) + ';--tc2:' + teamColor2(src.teamId) + '">'
      + '<div class="c-art">' + photoImgHtml(src.photo, src.photoFallback, '', false) + '</div>'
      + '<div class="c-fb">' + fbNameHtml(src.name, 20) + '</div>'
      + '<div class="c-shade"></div><div class="c-top"><span class="c-type">' + spec.tag + '</span><span class="c-ovr"><small>OVR</small><b>' + k.ovr + '</b></span></div>'
      + '<div class="c-bottom"><div class="c-name ' + nameLenCls(src.name) + '">' + esc(src.name) + '</div><div class="c-team">' + esc(src.year) + ' ' + esc(teamShort(src.teamId)) + '</div></div>'
      + '</div>';
  }

  /* ------------------------------------------------------------------
     14. 헤더 / 탭 / 렌더
     ------------------------------------------------------------------ */
  function updateHeader() {
    var tb = byId('topbar'), nav = byId('tabbar');
    if (!save) { tb.hidden = true; nav.hidden = true; return; }
    tb.hidden = false; nav.hidden = false;
    byId('verTag').textContent = VERSION;
    var lg = ensureLeague();
    byId('hdRank').textContent = RANKS[lg.rank].short + '리그';
    byId('hdTeamDot').style.background = teamColor(save.teamId);
    byId('hdTeamName').textContent = teamShort(save.teamId);
    byId('hdManager').textContent = save.manager + ' 감독';
    byId('hdPt').textContent = fmtInt(save.res.pt);
    byId('hdCash').textContent = fmtWon(save.res.cash);
    byId('hdTc').textContent = fmtInt(save.res.tc);
    byId('hdHc').textContent = fmtInt(save.res.hc);
    byId('hdLt').textContent = fmtInt(save.res.lb);
    byId('hdTk').textContent = fmtInt(save.res.tk);
    var lcEl = byId('hdLc'); if (lcEl) lcEl.textContent = fmtInt(save.res.lc || 0);
    var tabs = nav.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) tabs[i].classList.toggle('on', tabs[i].getAttribute('data-tab') === ui.tab);
    document.documentElement.style.setProperty('--team-ink', teamColor(save.teamId));
  }

  function render() {
    updateHeader();
    if (!save) { renderOnboarding(); return; }
    ensureLeague();
    var view = byId('view');
    if (ui.tab === 'home') view.innerHTML = viewHome();
    else if (ui.tab === 'roster') view.innerHTML = viewRoster();
    else if (ui.tab === 'lineup') view.innerHTML = viewLineup();
    else if (ui.tab === 'shop') view.innerHTML = viewShop();
    else if (ui.tab === 'mgmt') view.innerHTML = viewMgmt();
    else if (ui.tab === 'dex') view.innerHTML = viewDex();
    else { ui.tab = 'home'; view.innerHTML = viewHome(); }
    if (ui.tab === 'home' && !ui.page) { try { drawHomeCanvas(); } catch (e) {} }
    if (ui.page) renderPage();
    view.scrollTop = 0;
    window.scrollTo(0, 0);
  }

  function setTab(t) {
    if (ui.page) {
      ui.page = null;
      var pr = byId('pageRoot'); if (pr) { pr.hidden = true; pr.innerHTML = ''; }
    }
    // v1.3.0 — 하단 선수관리 탭을 다시 누르면 항상 5칸 허브부터
    if (t === 'roster') { ui.roster.view = 'hub'; ui.roster.mode = null; ui.roster.uid = null; }
    ui.tab = t; render();
  }

  // v1.3.0 — 선수관리 허브/선수 선택/성장 화면은 탭 안에서 전환한다 (스크롤 유지)
  // 카드 상세 모달이 열려 있으면 모달 조작으로 간주해 모달을 다시 그린다.
  function isGrowthUi() {
    if (!(save && ui.tab === 'roster' && ui.roster.view === 'grow' && ui.roster.uid && findCard(ui.roster.uid))) return false;
    try { if (document.body && document.body.classList && document.body.classList.contains('modal-open')) return false; } catch (e) {}
    return true;
  }
  function refreshRosterView() {
    if (!save || ui.tab !== 'roster') { render(); return; }
    var view = byId('view'); if (view) view.innerHTML = viewRoster();
    updateHeader();
  }
  function refreshActiveGrowth() {
    if (isGrowthUi()) refreshRosterView();
    else { renderCardModal(); updateHeader(); }
  }
  function activeGrowthUid() { return isGrowthUi() ? ui.roster.uid : cdState.uid; }

  /* ------------------------------------------------------------------
     15. 온보딩
     ------------------------------------------------------------------ */
  function renderOnboarding() {
    var ob = ui.ob;
    var view = byId('view');
    var html = '<div class="onboard">';
    html += '<div class="hero"><div class="hero-ball">⚾</div><div class="hero-kicker">1982 ~ 2026 KBO 시즌 카드 감독 시뮬레이션</div>'
      + '<h1 class="hero-title">KBO경영 <span>더 레전드</span></h1>'
      + '<p class="hero-sub">감독이 되어 10개 구단 중 한 팀을 이끌고, 시즌별 카드로 선수단을 키워 월드챔피언십까지 오르세요!</p>'
      + '<div class="hero-tags"><span>🃏 카드 6종</span><span>⚾ 1982~2026 시즌</span><span>🏟 탑다운 경기장 관전</span><span>🎖 특별 소집</span><span>🏆 우승 레전드 승부</span><span>📚 도감</span></div></div>';

    // STEP 1
    html += '<div class="panel onboard-step"><div class="step-title"><span class="step-no">1</span> 감독 이름 & 구단 선택</div>'
      + '<input id="obName" class="text-input" maxlength="10" placeholder="감독 이름 (2~10자)" value="' + esc(ob.manager) + '">'
      + '<div class="hint mb8">응원하는 구단을 고르면 그 구단의 기본 선수단이 주어집니다.</div>'
      + '<div class="team-grid">';
    for (var i = 0; i < DATA.teams.length; i++) {
      var t = DATA.teams[i];
      html += '<button type="button" class="team-card' + (ob.teamId === t.id ? ' sel' : '') + '" style="--tc:' + t.color + ';--tc2:' + t.color2 + ';--tink:' + t.color + '" data-act="ob-team" data-team="' + t.id + '">'
        + '<span class="tc-bar"></span><span class="tc-main"><span class="tc-name">' + esc(t.name) + '</span><span class="tc-meta">' + esc(t.stadium) + ' · 창단 ' + t.founded + '</span></span><span class="tc-check">' + (ob.teamId === t.id ? '✓' : '') + '</span></button>';
    }
    html += '</div></div>';

    // STEP 2 — 팀 대표 은퇴 선수 선택 (★5)
    if (ob.teamId) {
      var tm = teamOf(ob.teamId);
      html += '<div class="panel onboard-step"><div class="step-title"><span class="step-no">2</span> 팀 대표 은퇴 선수 1명 선택 (★5)</div>'
        + '<div class="hint">' + esc(tm.name) + '을 빛낸 은퇴 선수 중 <b>1명</b>을 골라 <b>★5 카드</b>로 영입하세요. (골든글러브 수상 시즌은 <b>골든글러브 ★5</b>, 그 외는 <b>시그니처 ★5</b>)</div>'
        + '<div class="card-grid big" style="margin-top:10px">';
      var reps = tm.repRetired || [];
      for (i = 0; i < reps.length; i++) {
        var d = DATA.cardByUid[reps[i]]; if (!d) continue;
        var fake = { uid: 'rep-' + d.uid, card: d.uid, star: 5, lv: 0, exp: 0, enh: 0, enhAlloc: [], trainAlloc: [], limitLv: 0 };
        var k = cardCalc(fake);
        var spec = CARD_TYPES[d.cardType];
        html += '<div class="card ' + spec.cls + ' s5' + (d.photo ? '' : ' noimg') + (ob.rep === d.uid ? ' sel' : '') + '" style="--tc:' + teamColor(d.teamId) + ';--tc2:' + teamColor2(d.teamId) + '" data-act="ob-rep" data-uid="' + d.uid + '">'
          + '<div class="c-art">' + photoImgHtml(d.photo, d.photoFallback, '', true) + '</div>'
          + '<div class="c-fb">' + fbNameHtml(d.name, 30) + '<div class="c-fb-num">' + d.year + ' · ' + esc(teamShort(d.teamId)) + '</div></div>'
          + '<div class="c-shine"></div><div class="c-shade"></div>'
          + '<div class="c-top"><span class="c-type">' + spec.tag + '</span><span class="c-ovr"><small>OVR</small><b>' + k.ovr + '</b></span></div>'
          + '<div class="c-stars">★★★★★</div><div class="c-year">' + d.year + '</div>'
          + '<div class="c-pos">' + d.pos + '</div>'
          + '<div class="c-bottom"><div class="c-name ' + nameLenCls(d.name) + '">' + esc(d.name) + '</div><div class="c-team">' + esc(teamShort(d.teamId)) + ' · ' + spec.name + '</div></div></div>';
      }
      html += '</div>';
      if (ob.rep) {
        var rd = DATA.cardByUid[ob.rep];
        html += '<div class="notice ok" style="margin-top:10px">선택: <b>' + esc(rd.year) + ' ' + esc(rd.name) + '</b> — ' + esc(rd.desc) + '</div>';
      }
      html += '</div>';
    }

    // CTA
    var canGo = ob.manager.trim().length >= 2 && ob.teamId && ob.rep;
    var liveGiven = ob.teamId ? ((DATA.live2026ByTeam[ob.teamId] || []).length || 20) : 20;
    html += '<div class="onboard-cta"><button type="button" class="btn btn-primary btn-xl" data-act="ob-start"' + (canGo ? '' : ' disabled') + '>⚾ 감독 취임하기 — 선수단 받고 시작!</button>'
      + '<div class="hint center">시작하면 선택한 구단의 <b>2026 라이브 ★1 선수단</b>(' + liveGiven + '장)이 지급됩니다.</div></div>';
    html += '<div class="onboard-foot"><span class="pill">저장은 이 기기의 브라우저에 자동 저장됩니다</span></div>';
    html += '</div>';
    view.innerHTML = html;
  }

  /* ------------------------------------------------------------------
     16. 홈 화면 (v1.2.0 — 손그림 와이어프레임 반영)
     ------------------------------------------------------------------ */
  function hexA(hex, a) {
    hex = String(hex || '#ffffff').replace('#', '');
    if (hex.length === 3) hex = hex[0] + hex[0] + hex[1] + hex[1] + hex[2] + hex[2];
    var n = parseInt(hex, 16);
    if (isNaN(n)) return 'rgba(255,255,255,' + a + ')';
    return 'rgba(' + ((n >> 16) & 255) + ',' + ((n >> 8) & 255) + ',' + (n & 255) + ',' + a + ')';
  }

  function homeShowcaseCard() {
    // 팀 대표 은퇴 ★5 카드 → 없으면 최고 OVR / ★5 카드
    var best = null, bestScore = -1;
    save.roster.forEach(function (c) {
      var k = cardCalc(c), s = srcOf(c); if (!k || !s) return;
      var special = (s.cardType === 'signature' || s.cardType === 'gg' || s.cardType === 'national' || s.cardType === 'allstar') ? 14 : 0;
      var sc = k.ovr + c.star * 5 + special + (s.teamId === save.teamId ? 3 : 0) + (s.year <= 2025 ? 1 : 0);
      if (sc > bestScore) { bestScore = sc; best = c; }
    });
    return best;
  }

  function roundRect2(c, x, y, w, h, r) {
    c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
  }

  function drawHomeCanvas() {
    var cv = byId('homeCanvas'); if (!cv || typeof cv.getContext !== 'function') return;
    var c = null; try { c = cv.getContext('2d'); } catch (e) { c = null; }
    if (!c || typeof c.createLinearGradient !== 'function') return;
    var W = 760, H = 620;
    var tc = teamColor(save.teamId);
    // 하늘
    var g = c.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#050a16'); g.addColorStop(0.42, '#0b1830'); g.addColorStop(0.68, '#0d2130'); g.addColorStop(1, '#07130d');
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    // 별
    for (var i = 0; i < 70; i++) {
      var sx = (i * 197 + 31) % W, sy = (i * 83 + 17) % 240;
      c.fillStyle = 'rgba(255,255,255,' + (0.06 + (i % 5) * 0.045) + ')';
      c.fillRect(sx, sy, 1.7, 1.7);
    }
    // 구장 관중석 실루엣 (위로 솟은 곡선 밴드)
    c.beginPath();
    c.moveTo(-30, 330); c.quadraticCurveTo(W / 2, 128, W + 30, 330);
    c.lineTo(W + 30, 368); c.quadraticCurveTo(W / 2, 196, -30, 368);
    c.closePath(); c.fillStyle = '#0b162a'; c.fill();
    c.strokeStyle = 'rgba(120,160,220,.10)'; c.lineWidth = 2;
    for (i = 0; i < 5; i++) {
      c.beginPath();
      c.moveTo(-20, 338 + i * 6);
      c.quadraticCurveTo(W / 2, 158 + i * 8, W + 20, 338 + i * 6);
      c.stroke();
    }
    // 전광판
    c.fillStyle = '#0a1322'; c.strokeStyle = 'rgba(140,180,240,.35)'; c.lineWidth = 2;
    c.beginPath(); c.rect(W / 2 - 76, 110, 152, 42); c.fill(); c.stroke();
    c.fillStyle = hexA(tc, 0.9); c.fillRect(W / 2 - 68, 120, 54, 8);
    c.fillStyle = 'rgba(255,255,255,.35)'; c.fillRect(W / 2 - 8, 120, 76, 8);
    c.fillStyle = 'rgba(255,255,255,.16)'; c.fillRect(W / 2 - 68, 134, 136, 5);
    // 조명탑
    var towers = [[66, 205], [W - 66, 205], [16, 300], [W - 16, 300]];
    towers.forEach(function (t) {
      var bx = t[0], by = t[1];
      var rg = c.createRadialGradient(bx, by, 2, bx, by, 190);
      rg.addColorStop(0, 'rgba(255,244,204,.65)'); rg.addColorStop(0.28, 'rgba(255,232,160,.16)'); rg.addColorStop(1, 'rgba(255,232,160,0)');
      c.fillStyle = rg; c.beginPath(); c.arc(bx, by, 190, 0, Math.PI * 2); c.fill();
      for (var lx = -1; lx <= 1; lx++) for (var ly = -1; ly <= 1; ly++) {
        c.fillStyle = '#fff3c9'; c.beginPath(); c.arc(bx + lx * 8, by + ly * 7, 3, 0, Math.PI * 2); c.fill();
      }
      c.strokeStyle = 'rgba(190,210,240,.4)'; c.lineWidth = 3;
      c.beginPath(); c.moveTo(bx, by + 12); c.lineTo(bx, by + 90); c.stroke();
    });
    // 외야 잔디
    c.save();
    c.beginPath(); c.ellipse(W / 2, 470, 470, 250, 0, 0, Math.PI * 2); c.clip();
    c.fillStyle = '#123d26'; c.fillRect(0, 300, W, H - 300);
    c.fillStyle = '#184f32';
    for (i = 0; i < 10; i++) {
      c.beginPath(); c.ellipse(W / 2, 520, 470 - i * 44, 240 - i * 22, 0, 0, Math.PI * 2); c.fill();
      c.fillStyle = i % 2 === 0 ? '#154728' : '#195434';
    }
    c.restore();
    // 담장
    c.strokeStyle = '#27384f'; c.lineWidth = 14;
    c.beginPath(); c.ellipse(W / 2, 470, 462, 242, 0, Math.PI * 1.02, Math.PI * 1.98); c.stroke();
    c.strokeStyle = hexA(tc, 0.75); c.lineWidth = 3;
    c.beginPath(); c.ellipse(W / 2, 470, 469, 249, 0, Math.PI * 1.06, Math.PI * 1.94); c.stroke();
    // 파울 라인
    c.strokeStyle = 'rgba(255,255,255,.7)'; c.lineWidth = 2.5;
    c.beginPath(); c.moveTo(W / 2, 600); c.lineTo(112, 392); c.stroke();
    c.beginPath(); c.moveTo(W / 2, 600); c.lineTo(W - 112, 392); c.stroke();
    // 내야 흙 다이아몬드
    c.save(); c.translate(W / 2, 512); c.rotate(Math.PI / 4);
    c.fillStyle = '#84603c'; roundRect2(c, -142, -142, 284, 284, 22); c.fill();
    c.fillStyle = '#73502f'; roundRect2(c, -124, -124, 248, 248, 18); c.fill();
    c.fillStyle = '#1a5334'; roundRect2(c, -80, -80, 160, 160, 14); c.fill();
    c.restore();
    // 마운드
    c.fillStyle = '#8f6842'; c.beginPath(); c.arc(W / 2, 506, 24, 0, Math.PI * 2); c.fill();
    c.fillStyle = '#a67a4e'; c.beginPath(); c.arc(W / 2, 506, 18, 0, Math.PI * 2); c.fill();
    // 베이스
    [[W / 2 + 92, 512], [W / 2, 422], [W / 2 - 92, 512]].forEach(function (b) {
      c.save(); c.translate(b[0], b[1]); c.rotate(Math.PI / 4);
      c.fillStyle = '#fff'; c.fillRect(-6, -6, 12, 12); c.restore();
    });
    // 홈 플레이트
    c.fillStyle = '#8f6842'; c.beginPath(); c.arc(W / 2, 598, 30, 0, Math.PI * 2); c.fill();
    c.fillStyle = '#fff'; c.beginPath(); c.moveTo(W / 2 - 8, 598); c.lineTo(W / 2 + 8, 598); c.lineTo(W / 2 + 12, 606); c.lineTo(W / 2, 614); c.lineTo(W / 2 - 12, 606); c.closePath(); c.fill();
    // 가운데 팀 컬러 글로우
    var cg = c.createRadialGradient(W / 2, 330, 10, W / 2, 330, 290);
    cg.addColorStop(0, hexA(tc, 0.42)); cg.addColorStop(0.42, hexA(tc, 0.14)); cg.addColorStop(1, hexA(tc, 0));
    c.fillStyle = cg; c.fillRect(0, 0, W, H);
    // 비네트
    var vg = c.createRadialGradient(W / 2, H / 2, H * 0.34, W / 2, H / 2, H * 0.9);
    vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(2,5,12,.68)');
    c.fillStyle = vg; c.fillRect(0, 0, W, H);
  }

  function nextMatchLabel(lg) {
    if (lg.finished) return '시즌 종료 · 새 시즌 시작';
    var ng = nextMyGame();
    if (!ng) return '진행할 경기 없음';
    var oppId = ng.homeId === save.teamId ? ng.awayId : ng.homeId;
    if (ng.mode === 'post') return 'vs ' + teamShort(oppId) + ' · ' + (ng.stage === 'sf' ? '4강' : '결승') + ' ' + ng.gameNo + '차전';
    return 'vs ' + teamShort(oppId) + ' · ' + (lg.round + 1) + 'R';
  }

  function viewHome() {
    var t = teamOf(save.teamId), lg = save.league, tp = teamPower(), st = standings();
    var myRow = null; st.forEach(function (s) { if (s.id === save.teamId) myRow = s; });
    var rankInfo = RANKS[lg.rank];
    var att = attendStatus();
    var achReady = achClaimableCount() > 0;
    var ace = homeShowcaseCard();
    var h = '<div class="home2" style="--tc:' + t.color + ';--tc2:' + t.color2 + '">';
    // 좌상단: 팀명 + 평균 OVR
    h += '<div class="h2-top">'
      + '<div class="h2-teambox">'
      + '<div class="h2-tb-row1"><span class="h2-tdot"></span><span class="h2-tname">' + esc(t.name) + '</span><span class="h2-rankpill">' + esc(rankInfo.name) + ' · ' + (myRow ? myRow.rank + '위' : '-') + '</span></div>'
      + '<div class="h2-tb-row2"><span class="h2-ovr-lab">평균 OVR</span><span class="h2-ovr-colon">:</span><b class="h2-ovr-val">' + tp.avg.toFixed(1) + '</b>'
      + (tp.deck > 0 ? '<span class="h2-deck">세트덱 +' + tp.deck.toFixed(1) + '</span>' : '')
      + '</div></div>';
    // 우상단: 이벤트 / 업적 / 출석체크
    h += '<div class="h2-side">'
      + '<button type="button" class="h2-sbtn" data-act="open-event"><span>🎪</span>이벤트</button>'
      + '<button type="button" class="h2-sbtn" data-act="open-ach"><span>🏆</span>업적' + (achReady ? '<i class="h2-dot"></i>' : '') + '</button>'
      + '<button type="button" class="h2-sbtn" data-act="open-attend"><span>📅</span>출석체크' + (att.can ? '<i class="h2-dot"></i>' : '') + '</button>'
      + '</div>';
    h += '</div>';
    // 가운데 히어로: 야구장 무대 + 에이스 카드
    h += '<div class="h2-hero">'
      + '<canvas id="homeCanvas" class="h2-canvas" width="760" height="620"></canvas>'
      + '<div class="h2-hero-fade"></div>'
      + (ace ? '<div class="h2-hero-label">팀 에이스</div><div class="h2-ace">' + cardHtml(ace, 'big') + '</div>' : '')
      + '<div class="h2-hero-rec">' + (myRow ? myRow.w + '승 ' + myRow.l + '패' + (myRow.d ? ' ' + myRow.d + '무' : '') + ' · ' : '') + esc(save.manager) + ' 감독</div>'
      + '</div>';
    // 하단: 스카우트 + 쿠폰(같은 줄 · 작게) + 플레이
    h += '<div class="h2-bottom">'
      + '<div class="h2-btm-row">'
      + '<button type="button" class="h2-scoutbtn" data-act="open-scout"><span class="h2-scout-ico">🎯</span><span>스카우트</span></button>'
      + '<button type="button" class="h2-rankbtn" data-act="open-ranking" aria-label="전체 플레이어 랭킹"><span class="h2-rank-ico">🏆</span><span>랭킹</span></button>'
      + '<button type="button" class="h2-couponbtn" data-act="open-coupon" aria-label="쿠폰 코드 입력"><span class="h2-coupon-ico">🎟</span><span>쿠폰</span></button>'
      + '</div>'
      + '<button type="button" class="h2-playbtn" data-act="open-play"><span class="h2-play-main">플레이</span><span class="h2-play-sub">' + esc(nextMatchLabel(lg)) + '</span></button>'
      + '</div>';
    h += '</div>';
    return h;
  }

  /* ------------------------------------------------------------------
     16-B. 관리 탭 (도감 · 패치노트 · 설정/도움말 + 국가대표 소집)
     ------------------------------------------------------------------ */
  function viewMgmt() {
    var sub = (ui.mgmt && ui.mgmt.sub) || 'dex';
    var h = '<div class="page-head"><h1>⚙ 관리</h1><div class="page-sub">도감 · 패치노트 · 설정/도움말</div></div>';
    h += '<div class="subtabs mgmt-tabs">'
      + '<button type="button" class="subtab' + (sub === 'dex' ? ' on' : '') + '" data-act="mgmt-sub" data-v="dex">📚 도감</button>'
      + '<button type="button" class="subtab' + (sub === 'patch' ? ' on' : '') + '" data-act="mgmt-sub" data-v="patch">📝 패치노트</button>'
      + '<button type="button" class="subtab' + (sub === 'settings' ? ' on' : '') + '" data-act="mgmt-sub" data-v="settings">⚙ 설정/도움말</button>'
      + '</div>';
    h += '<button type="button" class="mgmt-nat" data-act="page" data-page="special"><span class="mn-ico">🎖</span><div><b>특별 소집</b><small>국가대표 · 골든글러브 · 올스타 소집 — 가능 ' + callCandidateNames('national').length + ' / ' + callCandidateNames('gg').length + ' / ' + callCandidateNames('allstar').length + '명</small></div><span class="mn-arrow">→</span></button>';
    if (sub === 'patch') h += pagePatchHtml();
    else if (sub === 'settings') h += pageSettingsHelpHtml();
    else h += viewDex(true);
    return h;
  }

  function pagePatchHtml() {
    var h = '';
    PATCH_NOTES.forEach(function (p) {
      h += '<div class="panel patch-card"><div class="patch-head"><span class="patch-ver">' + esc(p.version) + '</span><span class="patch-title">' + esc(p.title) + '</span><span class="patch-date">' + esc(p.date || '') + '</span></div>';
      (p.items || []).forEach(function (it) { h += '<div class="patch-item">• ' + it + '</div>'; });
      h += '</div>';
    });
    return h;
  }

  function pageSettingsHelpHtml() {
    var h = pageHelpHtml();
    h += '<div class="panel"><div class="sec-head"><h2>⚙ 설정</h2><span class="sec-sub">' + VERSION + '</span></div>'
      + '<div class="row between" style="font-size:12.5px"><span class="dim">감독</span><b>' + esc(save.manager) + '</b></div>'
      + '<div class="row between mt6" style="font-size:12.5px"><span class="dim">구단</span><b>' + esc(teamOf(save.teamId).name) + '</b></div>'
      + '<div class="row between mt6" style="font-size:12.5px"><span class="dim">시즌</span><b>' + (save.seasonNo || 1) + '번째 · ' + RANKS[save.league.rank].name + '</b></div>'
      + '<div class="row between mt6" style="font-size:12.5px"><span class="dim">저장 위치</span><b>이 기기 브라우저</b></div>'
      + '<div class="btn-row"><button type="button" class="btn btn-danger-ghost btn-block" data-act="reset-save">🗑 게임 데이터 초기화</button></div>'
      + '<div class="hint">초기화하면 선수단·리그·자원이 모두 삭제되고 처음부터 시작합니다.</div></div>';
    return h;
  }

  function pageEventHtml() {
    var att = attendStatus();
    var dd = eventDday();
    var h = '';
    // v1.2.3 — 이벤트 `우승 레전드 승부` (~ 2027.01.17)
    h += '<div class="panel event-hero">'
      + '<div class="ev-hero-top"><span class="ev-hero-ico">🏆</span><div class="ev-hero-main"><div class="ev-hero-title">우승 레전드 승부</div><div class="ev-hero-sub">실제 KBO 한국시리즈 우승팀·우승 시즌 라인업과의 10단계 승부!</div></div>'
      + '<span class="ev-dday' + (dd.over ? ' over' : '') + '">' + esc(dd.text) + '</span></div>'
      + '<div class="ev-period">이벤트 기간 <b>' + EVENT_PERIOD_TEXT + '</b>' + (dd.over ? ' · 기간 종료' : ' · ' + esc(dd.text)) + '</div>'
      + '<div class="ev-res-row"><span class="ev-res">🪙 레전드 코인 <b>' + fmtInt(save.res.lc) + '</b></span><span class="ev-res">🎁 랜덤박스 <b>' + fmtInt(save.res.lbox) + '</b></span>'
      + '<button type="button" class="btn btn-gold btn-sm" data-act="open-spshop">🛒 특별 상점</button></div>'
      + (save.res.lbox > 0 ? '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="lbox-open">🎁 랜덤박스 ' + fmtInt(save.res.lbox) + '개 열기</button></div>' : '')
      + '<div class="hint">승리 시 <b>레전드 코인</b> + <b>랜덤박스 1개</b> · 패배·무승부 시 위로 <b>레전드 코인(약 30%)</b>을 받습니다. 관전은 탑다운 라이브 중계로!</div>'
      + '</div>';
    // 10단계 난이도 — OVR 40 → 130 (+10씩)
    h += '<div class="panel"><div class="sec-head"><h2>⚔️ 난이도 10단계</h2><span class="sec-sub">OVR 40 → 130</span></div><div class="ev-tiers">';
    EVENT_TIERS.forEach(function (t, i) {
      var lineup = eventTierLineup(i);
      h += '<div class="ev-tier">'
        + '<div class="ev-tier-head"><span class="ev-tier-no">' + (i + 1) + '</span><div class="ev-tier-main"><div class="ev-tier-name">' + esc(t.name) + ' <span class="ev-tier-ovr">OVR ' + t.ovr + '</span></div>'
        + '<div class="ev-tier-opp">vs ' + esc(t.champ) + ' <span class="dim">(' + t.year + ' 한국시리즈 우승)</span></div>'
        + '<div class="ev-tier-rew">승리 🪙 ' + fmtInt(t.coinWin) + ' + 🎁 1 · 패배 🪙 ' + fmtInt(t.coinLose) + '</div></div></div>'
        + '<div class="ev-tier-btns"><button type="button" class="btn btn-primary btn-sm" data-act="event-challenge" data-tier="' + i + '"' + (dd.over ? ' disabled' : '') + '>▶ 관전 도전</button>'
        + '<button type="button" class="btn btn-outline btn-sm" data-act="event-quick" data-tier="' + i + '"' + (dd.over ? ' disabled' : '') + '>⏩ 빠른 시뮬</button></div>'
        + '<details class="ev-lineup"><summary>상대 라인업 보기</summary>'
        + '<div class="ev-lu">타자: ' + lineup.batters.map(function (b) { return esc(b.name) + '(' + b.pos + ' ' + b.ovr + ')'; }).join(' · ') + '</div>'
        + '<div class="ev-lu">선발: ' + lineup.sp.map(function (p) { return esc(p.name) + '(' + p.ovr + ')'; }).join(' · ') + ' · 불펜: ' + lineup.rp.map(function (p) { return esc(p.name) + '(' + p.ovr + ')'; }).join(' · ') + '</div>'
        + '</details></div>';
    });
    h += '</div></div>';

    // 다른 이벤트 · 바로가기
    h += '<div class="panel"><div class="sec-head"><h2>🎪 다른 이벤트 · 바로가기</h2><span class="sec-sub">' + VERSION + '</span></div>';
    h += '<div class="event-banner mb8" data-act="page" data-page="attend"><span class="eb-ico">📅</span><div class="eb-main"><div class="eb-title">7일 출석체크</div><div class="eb-sub">' + (att.can ? '오늘 출석 가능! Day ' + att.day + ' 보상 받기' : '오늘 출석 완료 · 연속 ' + att.streak + '일') + '</div></div><span>→</span></div>';
    h += '<div class="event-banner mb8" data-act="page" data-page="special"><span class="eb-ico">🎖</span><div class="eb-main"><div class="eb-title">특별 소집 — 국가대표 · 골든글러브 · 올스타</div><div class="eb-sub">소집 가능: 🇰🇷 ' + callCandidateNames('national').length + '명 · 🥇 ' + callCandidateNames('gg').length + '명 · ⭐ ' + callCandidateNames('allstar').length + '명</div></div><span>→</span></div>';
    h += '<div class="event-banner mb8" data-act="page" data-page="missions"><span class="eb-ico">🏆</span><div class="eb-main"><div class="eb-title">업적 — 경험 · 플레이 · 달성</div><div class="eb-sub">' + (achClaimableCount() > 0 ? '받을 수 있는 보상 ' + achClaimableCount() + '개!' : '진행 중 · 보상 받을 업적 없음') + '</div></div><span>→</span></div>';
    h += '<div class="event-banner mb8" data-act="open-scout"><span class="eb-ico">🎯</span><div class="eb-main"><div class="eb-title">스카우트 10회 10% 할인</div><div class="eb-sub">라이브 · 시즌 무작위 · 임팩트 3종 스카우트</div></div><span>→</span></div>';
    h += '<div class="hint">이벤트는 상시 진행되며, 보상은 각 화면에서 받을 수 있습니다.</div></div>';
    h += '<div class="panel"><div class="sec-head"><h2>🆕 ' + VERSION + ' 업데이트</h2></div>';
    PATCH_NOTES[0].items.forEach(function (it) { h += '<div class="patch-item">• ' + it + '</div>'; });
    h += '</div>';
    return h;
  }

  /* ------------------------------------------------------------------
     17. 선수단
     ------------------------------------------------------------------ */
  /* ------------------------------------------------------------------
     17. 선수관리 — v1.3.0: 5칸 성장 허브 → 보유 선수 선택 → 성장 화면
     ------------------------------------------------------------------ */
  function growthTileHtml(mode) {
    var m = GROW_MODES[mode];
    if (!m) return '';
    return '<button type="button" class="gh-tile gh-' + mode + '" data-act="growth-tile" data-mode="' + mode + '">'
      + '<span class="gh-ico" aria-hidden="true">' + m.ico + '</span>'
      + '<span class="gh-title">' + m.label + '</span>'
      + '<span class="gh-sub">' + m.sub + '</span>'
      + '</button>';
  }

  function viewRoster() {
    var r = ui.roster;
    if (!r.view) r.view = 'hub';
    if (r.view === 'grow') {
      if (!r.uid || !findCard(r.uid)) { r.view = 'pick'; r.uid = null; }
      else if (!GROW_MODES[r.mode]) { r.view = 'hub'; r.mode = null; r.uid = null; }
    }
    if (r.view === 'pick' && r.mode !== 'browse' && !GROW_MODES[r.mode]) { r.view = 'hub'; r.mode = null; }
    if (r.view === 'pick') return viewRosterPicker();
    if (r.view === 'grow') return viewRosterGrow();
    return viewGrowthHub();
  }

  function viewGrowthHub() {
    var h = '<div class="page-head"><h1>🃏 선수관리</h1><div class="page-sub">보유 카드 <b>' + save.roster.length + '장</b> · 도감 <b>' + fmtInt(Object.keys(save.dex).length) + ' / ' + fmtInt(DATA.cards.length) + '</b></div></div>';
    h += '<div class="growth-hub-wrap"><div class="hub-lead"><b>어떤 성장으로 들어갈까요?</b><span>칸을 누르면 보유 선수 카드가 모두 열립니다</span></div>';
    h += '<div class="growth-hub">'
      + growthTileHtml('train')
      + growthTileHtml('trainBreak')
      + growthTileHtml('special')
      + growthTileHtml('enh')
      + growthTileHtml('limit')
      + growthTileHtml('pot')
      + '</div></div>';
    h += '<div class="growth-res">'
      + '<div class="gr-cell"><small>훈련카드</small><b>🎴 ' + fmtInt(save.res.tc || 0) + '</b></div>'
      + '<div class="gr-cell"><small>강화카드</small><b>⚒ ' + fmtInt(save.res.hc || 0) + '</b></div>'
      + '<div class="gr-cell"><small>돌파권</small><b>🔓 ' + fmtInt(save.res.lb || 0) + '</b></div>'
      + '<div class="gr-cell"><small>포인트</small><b>P ' + fmtInt(save.res.pt || 0) + '</b></div>'
      + '<div class="gr-cell"><small>레전드코인</small><b>🪙 ' + fmtInt(save.res.lc || 0) + '</b></div>'
      + '</div>';
    h += '<button type="button" class="btn btn-outline btn-block growth-browse" data-act="roster-browse">📋 전체 선수 목록 보기</button>';
    return h;
  }

  function rosterPickerList() {
    var f = ui.roster;
    var list = save.roster.filter(function (c) {
      var s = srcOf(c); if (!s) return false;
      if (f.role !== 'all' && s.role !== f.role) return false;
      if (f.type !== 'all' && s.cardType !== f.type) return false;
      return true;
    });
    if (f.sort === 'year') {
      list.sort(function (a, b) {
        var ya = srcOf(a).year || 0, yb = srcOf(b).year || 0;
        return (yb - ya) || (cardOvr(b) - cardOvr(a)) || (b.star - a.star);
      });
    } else {
      list.sort(function (a, b) { return cardOvr(b) - cardOvr(a) || b.star - a.star; });
    }
    return list;
  }

  function viewRosterPicker() {
    var r = ui.roster;
    var browsing = r.mode === 'browse';
    var meta = browsing ? { ico: '📋', label: '전체 선수 목록', sub: '보유 카드 전체 보기' } : GROW_MODES[r.mode];
    var list = rosterPickerList();
    var h = '<div class="sub-topbar"><button type="button" class="backbtn" data-act="roster-back">← 선수관리</button></div>';
    h += '<div class="page-head"><h1>' + meta.ico + ' ' + meta.label + '</h1><div class="page-sub">' + (browsing ? '카드를 누르면 상세 정보가 열립니다' : '보유 선수 카드를 눌러 <b>' + meta.label + '</b>(으)로 들어가세요') + ' · 총 <b>' + list.length + '</b>장</div></div>';
    // 역할 필터: 전체 / 타자 / 투수
    h += '<div class="chip-row">'
      + chip('rp-role', 'all', '전체', r.role) + chip('rp-role', 'B', '타자', r.role) + chip('rp-role', 'P', '투수', r.role)
      + '</div>';
    // 카드 종류 필터 (보유 수 표시)
    var tcnt = {}; save.roster.forEach(function (c) { var s = srcOf(c); if (s) tcnt[s.cardType] = (tcnt[s.cardType] || 0) + 1; });
    h += '<div class="chip-row"><button type="button" class="chip' + (r.type === 'all' ? ' on' : '') + '" data-act="rp-type" data-v="all">전체 종류 ' + save.roster.length + '</button>';
    TYPE_ORDER.forEach(function (t) {
      h += '<button type="button" class="chip ct-' + t + (r.type === t ? ' on' : '') + '" data-act="rp-type" data-v="' + t + '">' + CARD_TYPES[t].name + ' ' + (tcnt[t] || 0) + '</button>';
    });
    h += '</div>';
    // 정렬: OVR / 연도
    h += '<div class="chip-row rp-sort-row"><span class="rp-sort-lab">정렬</span>'
      + '<button type="button" class="chip' + (r.sort !== 'year' ? ' on' : '') + '" data-act="rp-sort" data-v="ovr">OVR 높은 순</button>'
      + '<button type="button" class="chip' + (r.sort === 'year' ? ' on' : '') + '" data-act="rp-sort" data-v="year">연도 최신 순</button>'
      + '<span class="rp-count">' + list.length + '장</span></div>';
    if (!list.length) return h + '<div class="empty">조건에 맞는 카드가 없습니다.</div>';
    h += '<div class="card-grid big roster-pick-grid">';
    list.forEach(function (c) { h += cardHtml(c, 'big', 'pick-card'); });
    h += '</div>';
    return h;
  }

  /* ------------------------------------------------------------------
     v1.4.2 — 다중 겹침 스탯 게이지 바 (100 단위 레이어)
     0~100   : 1층 기본 바(파랑→골드) val%
     101~200 : 1층 100% 꽉 참 + 2층 골드 바 (val-100)%
     201~300 : 2층 100% 꽉 참 + 3층 마젠타 바 (val-200)%
     301+    : 3층 100% 꽉 참 + 4층 에메랄드 바 (val-300)% (400+ 100% 고정)
     ------------------------------------------------------------------ */
  function statTierOf(val) {
    var v = Number(val) || 0;
    if (v > 300) return 4;
    if (v > 200) return 3;
    if (v > 100) return 2;
    return 1;
  }
  function statBarHtml(val, extraClass) {
    var v = Math.max(0, Number(val) || 0), tier = statTierOf(v);
    var h = '<span class="sbar sb-t' + tier + (extraClass ? ' ' + extraClass : '') + '" data-val="' + v + '" data-tier="' + tier + '">';
    h += '<i class="sb-l sb-l1" style="width:' + r1(Math.min(v, 100)) + '%"></i>';
    if (tier >= 2) h += '<i class="sb-l sb-l2" style="width:' + r1(Math.min(Math.max(v - 100, 0), 100)) + '%"></i>';
    if (tier >= 3) h += '<i class="sb-l sb-l3" style="width:' + r1(Math.min(Math.max(v - 200, 0), 100)) + '%"></i>';
    if (tier >= 4) h += '<i class="sb-l sb-l4" style="width:' + r1(Math.min(Math.max(v - 300, 0), 100)) + '%"></i>';
    h += '</span>';
    return h;
  }
  function statTierCls(val) { var t = statTierOf(val); return t > 1 ? ' sv-t' + t : ''; }
  function statTierTag(val) {
    var t = statTierOf(val);
    if (t < 2) return '<span class="sb-x sb-x0" aria-hidden="true"></span>';   // 자리 유지 — 모든 행의 바 길이를 같게
    var tip = t === 2 ? '101~200 — 2층 골드 겹침 바' : t === 3 ? '201~300 — 3층 마젠타 겹침 바' : '301+ — 4층 에메랄드 겹침 바';
    return '<span class="sb-x sb-x' + t + '" title="' + tip + '">×' + t + '</span>';
  }

  function growStatPreview(title, k, afterFinal, afterOvr, note) {
    var keys = k.src.role === 'P' ? P_KEYS : B_KEYS;
    var h = '<div class="grow-preview"><div class="row between"><span class="pill">' + title + '</span>'
      + '<span class="gp-ovr">OVR <b>' + k.ovr + '</b> <i>→</i> <b class="gp-up">' + afterOvr + '</b></span></div>'
      + '<div class="stat-grid">';
    keys.forEach(function (key) {
      var cur = k.final[key] || 0, aft = afterFinal[key] != null ? afterFinal[key] : cur;
      var delta = r1(aft - cur);
      h += '<div class="stat-row"><span class="sl">' + STAT_NAME[key] + '</span><span class="sv' + statTierCls(cur) + '">' + cur + '</span>'
        + '<span class="gp-arrow">→</span><span class="sv gp-up' + statTierCls(aft) + '">' + aft + '</span>'
        + (delta ? '<span class="gp-delta">+' + delta + '</span>' : '')
        + statBarHtml(aft) + statTierTag(aft) + '</div>';
    });
    h += '</div>' + (note ? '<div class="hint">' + note + '</div>' : '') + '</div>';
    return h;
  }

  function viewRosterGrow() {
    var r = ui.roster, c = findCard(r.uid);
    var src = srcOf(c), k = cardCalc(c), mode = r.mode, meta = GROW_MODES[mode];
    var keys = src.role === 'P' ? P_KEYS : B_KEYS;
    var spec = CARD_TYPES[src.cardType];
    var h = '<div class="sub-topbar"><button type="button" class="backbtn" data-act="roster-back">← 선수 목록</button></div>';
    h += '<div class="page-head"><h1>' + meta.ico + ' ' + meta.label + '</h1><div class="page-sub">' + meta.sub + ' · ' + esc(src.name) + '</div></div>';
    h += '<div class="grow-top cd-top"><div class="cd-card">' + cardHtml(c, 'big', 'growth-card') + '</div><div class="cd-info">'
      + '<div class="cd-name">' + esc(src.name) + '</div>'
      + '<div class="cd-meta">' + src.year + ' · ' + esc(teamShort(src.teamId)) + ' · ' + src.pos + ' (' + POS_NAME[src.pos] + ') · ' + spec.name + ' ' + stars(c.star) + '</div>'
      + '<div class="cd-meta">카드 OVR <b style="color:var(--gold);font-size:16px">' + k.ovr + '</b></div>'
      + '<div class="cd-meta">훈련 LV ' + (c.lv || 0) + '/' + k.maxTrain + ' · 강화 +' + (c.enh || 0) + '/' + k.maxEnh + ' · 한계 돌파 ' + (c.limitLv || 0) + '/' + LB_MAX + '</div>'
      + (k.spTrainLv > 0 ? '<span class="grow-badge sp">🌟 특훈 Lv.' + k.spTrainLv + '</span>' : '')
      + (k.trainCapBonus > 0 ? '<span class="grow-badge tb">📈 훈련 돌파 ' + k.trainCapBonus + '/' + TRAIN_BREAK_MAX + '</span>' : '')
      + '</div></div>';
    h += '<div class="grow-desc">' + meta.desc + '</div>';

    if (mode === 'train') {
      if (!k.atMaxTrain) {
        var tAlloc = allocWeightedFixed(TRAIN_STAT_GAIN, src), tAfter = {};
        keys.forEach(function (key) { tAfter[key] = r1((k.final[key] || 0) + (tAlloc[key] || 0)); });
        h += growStatPreview('다음 훈련 LV ' + ((c.lv || 0) + 1) + ' 능력치 미리보기', k, tAfter, previewOvr(src, tAfter), '레벨업 시 총 능력치 +' + TRAIN_STAT_GAIN + ' (카드 능력치 비중에 따라 자동 분배)');
      }
      var need = Math.max(0, k.trainReq - c.exp);
      var nCards = Math.min(save.res.tc || 0, Math.ceil(need / TRAIN_CARD_EXP) || 1);
      var lvCost = 1000 * ((c.lv || 0) + 1);
      h += '<div class="cd-body"><div class="row between"><b>훈련 LV ' + (c.lv || 0) + ' / ' + k.maxTrain + '</b><span class="pill">보유 훈련카드 ' + (save.res.tc || 0) + '장</span></div>'
        + '<div class="gauge mt6"><span class="gauge-fill' + (c.exp >= k.trainReq ? ' full' : '') + '" style="width:' + clamp(c.exp / k.trainReq * 100, 0, 100) + '%"></span></div>'
        + '<div class="cd-costline">경험치 ' + fmtInt(c.exp) + ' / ' + fmtInt(k.trainReq) + ' · 훈련카드 1장 = +' + TRAIN_CARD_EXP + ' exp · 레벨업 비용 P ' + fmtInt(lvCost) + '</div>';
      if (k.atMaxTrain) {
        h += '<div class="notice warn mt6">훈련 최대 레벨입니다. <b>훈련 돌파</b> 또는 <b>한계 돌파</b>로 최대 레벨을 올리세요.</div>'
          + '<div class="btn-row"><button type="button" class="btn btn-primary" data-act="growth-switch" data-mode="trainBreak">📈 훈련 돌파</button><button type="button" class="btn btn-outline" data-act="growth-switch" data-mode="limit">🔓 한계 돌파</button></div>';
      } else if (c.exp >= k.trainReq) {
        h += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="cd-train-lvup">⬆ 훈련 레벨업 (P ' + fmtInt(lvCost) + ')</button></div>';
      } else {
        h += '<div class="btn-row"><button type="button" class="btn btn-outline" data-act="cd-train-insert" data-n="1"' + ((save.res.tc || 0) < 1 ? ' disabled' : '') + '>🎴 1장 넣기</button>'
          + '<button type="button" class="btn btn-primary" data-act="cd-train-insert" data-n="' + nCards + '"' + ((save.res.tc || 0) < 1 ? ' disabled' : '') + '>🎴 ' + nCards + '장 넣기 (가득)</button></div>';
      }
      h += '<div class="hint">최대 훈련 LV ' + k.maxTrain + ' = ★' + k.star + ' 기본 ' + STAR_MAX_TRAIN[k.star - 1] + ' + 한계 돌파 ' + (2 * (c.limitLv || 0)) + ' + 훈련 돌파 ' + (TRAIN_BREAK_STEP * k.trainCapBonus) + '</div></div>';
    } else if (mode === 'enh') {
      var pv = enhPreview(c, cdState.enhCards);
      var maxCards = Math.min(ENH_MAX_CARDS, save.res.hc || 0);
      if (!k.atMaxEnh) {
        var eAlloc = allocWeightedFixed(ENH_STAT_GAIN, src), eAfter = {};
        keys.forEach(function (key) { eAfter[key] = r1((k.final[key] || 0) + (eAlloc[key] || 0)); });
        h += growStatPreview('강화 성공 시 능력치 미리보기 (+' + (c.enh || 0) + ' → +' + ((c.enh || 0) + 1) + ')', k, eAfter, previewOvr(src, eAfter), '성공 시 총 능력치 +' + ENH_STAT_GAIN + ' · 크리티컬(5%)은 2단계 상승!');
      }
      h += '<div class="cd-body"><div class="row between"><b>강화 +' + (c.enh || 0) + ' / +' + k.maxEnh + '</b><span class="pill">보유 강화카드 ' + (save.res.hc || 0) + '장</span></div>'
        + '<div class="cd-costline">기본 성공률 ' + pv.base + '% · 강화카드 +' + pv.bonus + '%p · 연속 실패 보정 +' + pv.failBonus + '%p → <b style="color:var(--gold)">성공률 ' + pv.rate + '%</b> · 크리티컬 ' + pv.crit + '%</div>'
        + '<div class="row wrap mt6"><span class="pill">강화카드 사용</span>';
      for (var en = 0; en <= Math.min(ENH_MAX_CARDS, maxCards); en++) {
        h += '<button type="button" class="mat-chip' + (cdState.enhCards === en ? ' on' : '') + '" data-act="cd-enh-cards" data-n="' + en + '">' + en + '장</button>';
      }
      h += '</div>';
      if (k.atMaxEnh) {
        if (k.maxEnh < ENH_MAX_BASE + LB_MAX) {
          h += '<div class="notice warn mt6">최대 강화(+' + k.maxEnh + ') 도달 — <b>한계 돌파</b>로 최대 강화를 +' + (k.maxEnh + 1) + '로 올리세요.</div>'
            + '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="growth-switch" data-mode="limit">🔓 한계 돌파로 이동</button></div>';
        } else {
          h += '<div class="notice ok mt6">최대 강화 +' + k.maxEnh + ' 달성!</div>';
        }
      } else {
        h += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="cd-enhance"' + (cdState.enhCards < 1 ? ' disabled' : '') + '>⚒ 강화하기 (' + pv.rate + '%)</button></div>';
      }
      h += '<div class="hint">실패 시 연속 실패 보정이 쌓입니다(최대 +' + ENH_FAIL_CAP + '%p). ' + (k.protect >= 50 ? '<b>올스타 카드는 강화 완전 보호!</b>' : '강화 +' + k.protect + ' 초과에서 실패하면 35% 확률로 1단계 하락합니다.') + '</div></div>';
    } else if (mode === 'trainBreak') {
      var tbn = k.trainCapBonus, tbCost = trainBreakCost(tbn), tbNextMax = k.maxTrain + TRAIN_BREAK_STEP;
      var tbDups = save.roster.filter(function (x) { return x.uid !== c.uid && srcOf(x).name === src.name; });
      h += '<div class="cd-body"><div class="row between"><b>훈련 돌파 ' + tbn + ' / ' + TRAIN_BREAK_MAX + '</b><span class="pill">보유 돌파권 ' + (save.res.lb || 0) + '장</span></div>'
        + '<div class="grow-cap"><span>최대 훈련 LV <b>' + k.maxTrain + '</b></span><span class="gp-arrow">→</span><span class="gp-up"><b>' + tbNextMax + '</b></span><span class="gp-delta">(+' + TRAIN_BREAK_STEP + ')</span></div>'
        + '<div class="cd-costline">비용: <b>P ' + fmtInt(tbCost) + '</b> + <b>돌파권 1장</b> 또는 <b>같은 선수(' + esc(src.name) + ')의 다른 카드 1장</b></div>';
      if (tbn >= TRAIN_BREAK_MAX) {
        h += '<div class="notice ok mt6">훈련 돌파 최대 (' + TRAIN_BREAK_MAX + '회 · 최대 훈련 +' + (TRAIN_BREAK_STEP * TRAIN_BREAK_MAX) + ') 달성!</div>';
      } else {
        var tbNoPt = (save.res.pt || 0) < tbCost;
        if (tbDups.length) {
          h += '<div class="mat-list">';
          tbDups.forEach(function (d) {
            var ds = srcOf(d);
            h += '<button type="button" class="btn btn-outline btn-sm" data-act="cd-tb" data-mat="' + d.uid + '"' + (tbNoPt ? ' disabled' : '') + '>📈 ' + ds.year + ' ' + CARD_TYPES[ds.cardType].name + ' ★' + d.star + ' 카드로 돌파</button>';
          });
          h += '</div>';
        }
        h += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="cd-tb" data-mat=""' + ((tbNoPt || (save.res.lb || 0) < 1) ? ' disabled' : '') + '>🔓 돌파권으로 훈련 돌파 (P ' + fmtInt(tbCost) + ')</button></div>';
        if (!tbDups.length) h += '<div class="hint">같은 선수의 다른 카드가 없어도 <b>돌파권</b>으로 돌파할 수 있습니다.</div>';
      }
      h += '</div>';
    } else if (mode === 'limit') {
      var lbDups = save.roster.filter(function (x) { return x.uid !== c.uid && srcOf(x).name === src.name; });
      var lbN = c.limitLv || 0;
      h += '<div class="cd-body"><div class="row between"><b>한계 돌파 ' + lbN + ' / ' + LB_MAX + '</b><span class="pill">보유 돌파권 ' + (save.res.lb || 0) + '장</span></div>'
        + '<div class="grow-cap"><span>최대 강화 <b>+' + k.maxEnh + '</b> · 최대 훈련 <b>' + k.maxTrain + '</b></span><span class="gp-arrow">→</span><span class="gp-up"><b>+' + (k.maxEnh + 1) + ' · ' + (k.maxTrain + 2) + '</b></span></div>'
        + '<div class="cd-costline">돌파 시 <b>최대 강화 +1</b> · <b>최대 훈련 +2</b> · 비용: <b>돌파권 1장</b> 또는 <b>같은 선수(' + esc(src.name) + ')의 다른 카드 1장</b></div>';
      if (lbN >= LB_MAX) {
        h += '<div class="notice ok mt6">한계 돌파 최대 (' + LB_MAX + '회 · 최대 강화 +' + (ENH_MAX_BASE + LB_MAX) + ') 달성!</div>';
      } else if (!k.atMaxEnh) {
        h += '<div class="notice warn mt6">최대 강화(+' + k.maxEnh + ')에 도달해야 한계 돌파할 수 있습니다.</div>'
          + '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="growth-switch" data-mode="enh">⚒ 강화로 이동</button></div>';
      } else {
        if (lbDups.length) {
          h += '<div class="mat-list">';
          lbDups.forEach(function (d) {
            var ls = srcOf(d);
            h += '<button type="button" class="btn btn-outline btn-sm" data-act="cd-lb" data-mat="' + d.uid + '">🔓 ' + ls.year + ' ' + CARD_TYPES[ls.cardType].name + ' ★' + d.star + ' 카드로 돌파</button>';
          });
          h += '</div>';
        }
        h += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="cd-lb" data-mat=""' + ((save.res.lb || 0) < 1 ? ' disabled' : '') + '>🔓 돌파권으로 한계 돌파</button></div>';
      }
      h += '</div>';
    } else if (mode === 'special') {
      var spLv = k.spTrainLv, spCost = specialTrainCost(spLv);
      var spDups = save.roster.filter(function (x) { return x.uid !== c.uid && srcOf(x).name === src.name; });
      if (spLv < SPECIAL_MAX) {
        var sAfter = {};
        keys.forEach(function (key) { sAfter[key] = r1((k.final[key] || 0) + SPECIAL_STAT_GAIN); });
        h += growStatPreview('특훈 Lv.' + (spLv + 1) + ' 능력치 미리보기 (모든 능력치 +' + SPECIAL_STAT_GAIN + ')', k, sAfter, previewOvr(src, sAfter), '특훈은 실패 없이 모든 능력치를 확정으로 올립니다 · 카드에 특훈 배지 표시');
      }
      h += '<div class="cd-body"><div class="row between"><b>🌟 특훈 Lv.' + spLv + ' / ' + SPECIAL_MAX + '</b><span class="pill">보유 레전드 코인 ' + (save.res.lc || 0) + '개</span></div>'
        + '<div class="cd-costline">1레벨당 <b>모든 능력치 +' + SPECIAL_STAT_GAIN + '</b> · 현재 특훈 보너스 +' + (SPECIAL_STAT_GAIN * spLv) + ' / 능력치 (최대 +' + (SPECIAL_STAT_GAIN * SPECIAL_MAX) + ')</div>';
      if (spLv >= SPECIAL_MAX) {
        h += '<div class="notice ok mt6">🌟 특훈 최대 Lv.' + SPECIAL_MAX + ' 달성! 모든 능력치 +' + (SPECIAL_STAT_GAIN * SPECIAL_MAX) + '</div>';
      } else {
        var spNoPt = (save.res.pt || 0) < spCost;
        h += '<div class="cd-costline">비용: <b>P ' + fmtInt(spCost) + '</b> + <b>같은 선수(' + esc(src.name) + ') 다른 카드 1장</b> 또는 <b>돌파권 1장</b> 또는 <b>레전드 코인 ' + SPECIAL_COIN + '개</b></div>';
        if (spDups.length) {
          h += '<div class="mat-list">';
          spDups.forEach(function (d) {
            var ss = srcOf(d);
            h += '<button type="button" class="btn btn-outline btn-sm" data-act="cd-sp" data-method="card" data-mat="' + d.uid + '"' + (spNoPt ? ' disabled' : '') + '>🌟 ' + ss.year + ' ' + CARD_TYPES[ss.cardType].name + ' ★' + d.star + ' 카드로 특훈</button>';
          });
          h += '</div>';
        }
        h += '<div class="btn-row"><button type="button" class="btn btn-primary" data-act="cd-sp" data-method="lb"' + ((spNoPt || (save.res.lb || 0) < 1) ? ' disabled' : '') + '>🔓 돌파권으로 특훈</button>'
          + '<button type="button" class="btn btn-gold" data-act="cd-sp" data-method="coin"' + ((spNoPt || (save.res.lc || 0) < SPECIAL_COIN) ? ' disabled' : '') + '>🪙 코인 ' + SPECIAL_COIN + '개로 특훈</button></div>';
        h += '<div class="hint">★ 특훈은 Lv.' + SPECIAL_MAX + '까지 — Lv.1당 모든 능력치 +' + SPECIAL_STAT_GAIN + ', 카드에 금빛·보랏빛 <b>특훈 Lv.X</b> 배지가 붙습니다.</div>';
      }
      h += '</div>';
    } else if (mode === 'pot') {
      // v1.4.0 — 잠재력 강화 화면: A~E 5종 · 25단계 · 배지 4등급 재고 · 다음 단계 비용 · [잠재력 강화]
      var potArr = normalizePotArr(c.pot);
      var pb = normalizePotBadges(save.res.potBadges);
      var roleLab = src.role === 'P' ? '투수' : '타자';
      h += '<div class="cd-body pot-wrap">'
        + '<div class="row between"><b>💎 잠재력 5종 · 25단계 (E → SR+)</b><span class="pill">보유 포인트 P ' + fmtInt(save.res.pt || 0) + '</span></div>'
        + '<div class="hint">잠재력 A~E 각각은 <b>E(0) → SR+(24)</b> 25단계입니다. 단계가 오를수록 해당 능력치 보너스가 커지고(2단계마다 +1, 최고 +12), 높은 단계일수록 더 높은 등급의 배지가 필요합니다. 배지는 <b>홈 → 플레이 → 💎 잠재력 배지</b> 던전에서 요일에 맞는 잠재력으로 획득합니다.</div>';
      POT_DEFS.forEach(function (pd, pi) {
        var cur = potArr[pi], maxed = cur >= POT_MAX;
        var cost = maxed ? null : potUpgradeCost(cur);
        var lab = src.role === 'P' ? pd.pit : pd.bat;
        var otherLab = src.role === 'P' ? pd.bat : pd.pit;
        var statKey = src.role === 'P' ? pd.pitStat : pd.batStat;
        var bonusNow = potTierBonus(cur), bonusNext = maxed ? bonusNow : potTierBonus(cur + 1);
        h += '<div class="pot-card' + (maxed ? ' maxed' : '') + '">';
        h += '<div class="pot-card-head"><span class="pot-key">' + pd.key + '</span><div class="pot-card-main"><div class="pot-name">' + esc(lab) + ' <small>' + roleLab + ' · ' + STAT_NAME[statKey] + '</small></div>'
          + '<div class="pot-sub">타자 ' + esc(pd.bat) + ' / 투수 ' + esc(pd.pit) + ' · ' + pd.days + ' 던전 오픈</div></div>'
          + '<span class="pot-tier tier-' + (cur >= 18 ? 3 : cur >= 12 ? 2 : cur >= 5 ? 1 : 0) + '">' + POT_TIERS[cur] + '</span></div>';
        h += '<div class="pot-prog"><div class="gauge"><span class="gauge-fill" style="width:' + (cur / POT_MAX * 100) + '%"></span></div><span class="pot-step">' + cur + ' / ' + POT_MAX + ' 단계</span></div>';
        h += '<div class="pot-bonus">현재 <b>' + STAT_NAME[statKey] + ' +' + bonusNow + '</b>' + (maxed ? '' : ' <span class="gp-arrow">→</span> 다음 <b class="gp-up">+' + bonusNext + '</b>') + '</div>';
        h += '<div class="pot-badges">';
        for (var g = 0; g < 4; g++) {
          h += '<span class="pot-badge g' + g + (cost && cost.grade === g ? ' need' : '') + '">' + POT_GRADE_ICO[g] + ' ' + POT_GRADE_NAMES[g] + ' <b>' + fmtInt(pb[pd.key][g]) + '</b></span>';
        }
        h += '</div>';
        if (maxed) {
          h += '<div class="notice ok mt6">🏆 ' + pd.key + ' 잠재력 최고 등급 <b>' + POT_TIERS[POT_MAX] + '</b> 달성!</div>';
        } else {
          var have = pb[pd.key][cost.grade] || 0;
          var enoughBadge = have >= cost.badges, enoughPt = (save.res.pt || 0) >= cost.pt;
          h += '<div class="pot-cost">다음 <b>' + POT_TIERS[cost.target] + '</b> 강화: <b>' + POT_GRADE_NAMES[cost.grade] + ' 잠재력 배지 ×' + cost.badges + '</b> <span class="' + (enoughBadge ? 'ok' : 'lack') + '">(보유 ' + fmtInt(have) + ')</span> + <b>P ' + fmtInt(cost.pt) + '</b></div>';
          h += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="cd-pot" data-v="' + pi + '"' + ((!enoughBadge || !enoughPt) ? ' disabled' : '') + '>💎 잠재력 강화 (' + POT_TIERS[cur] + ' → ' + POT_TIERS[cost.target] + ')</button></div>';
        }
        h += '</div>';
      });
      h += '</div>';
    }
    // 다른 성장으로 빠른 이동 (같은 선수 유지)
    h += '<div class="grow-switch"><span class="hint">이 선수로 다른 성장</span><div class="chip-row">';
    GROW_MODE_ORDER.forEach(function (m2) {
      h += '<button type="button" class="chip' + (m2 === mode ? ' on' : '') + '" data-act="growth-switch" data-mode="' + m2 + '">' + GROW_MODES[m2].ico + ' ' + GROW_MODES[m2].label + '</button>';
    });
    h += '</div></div>';
    return h;
  }
  function chip(act, v, label, cur) { return '<button type="button" class="chip' + (cur === v ? ' on' : '') + '" data-act="' + act + '" data-v="' + v + '">' + label + '</button>'; }

  /* ------------------------------------------------------------------
     18. 카드 상세 모달 (훈련 / 강화 / 한계 돌파 / 라인업)
     ------------------------------------------------------------------ */
  var cdState = { uid: null, tab: 'stat', enhCards: 1, matPick: null };

  function openCardModal(uid) {
    var c = findCard(uid); if (!c) { toast('보유하지 않은 카드입니다.'); return; }
    cdState.uid = uid; cdState.tab = 'stat'; cdState.enhCards = 1; cdState.matPick = null;
    renderCardModal(true);
  }

  function renderCardModal(fresh) {
    var c = findCard(cdState.uid); if (!c) { closeModal(); return; }
    var src = srcOf(c), k = cardCalc(c), spec = CARD_TYPES[src.cardType];
    var keys = src.role === 'P' ? P_KEYS : B_KEYS;
    var w = src.role === 'P' ? P_WEIGHT : B_WEIGHT;

    var statsHtml = '<div class="stat-grid">';
    keys.forEach(function (key) {
      var v = k.final[key] || 0;
      statsHtml += '<div class="stat-row"><span class="sl">' + STAT_NAME[key] + '</span><span class="sv' + statTierCls(v) + '">' + v + '</span>' + statBarHtml(v) + statTierTag(v) + '</div>';
    });
    statsHtml += '</div>';

    var tabs = [['stat', '📊 능력치'], ['train', '🎴 훈련'], ['enh', '⚒ 강화'], ['lb', '🔓 돌파'], ['line', '👥 라인업']];
    var tabsHtml = '<div class="cd-tabs">' + tabs.map(function (t) {
      return '<button type="button" class="chip' + (cdState.tab === t[0] ? ' on' : '') + '" data-act="cd-tab" data-v="' + t[0] + '">' + t[1] + '</button>';
    }).join('') + '</div>';

    var body = '<div class="cd-top"><div class="cd-card">' + cardHtml(c, 'big') + '</div><div class="cd-info">'
      + '<div class="cd-name">' + esc(src.name) + '</div>'
      + '<div class="cd-meta">' + src.year + ' · ' + esc(teamShort(src.teamId)) + ' · ' + src.pos + ' (' + POS_NAME[src.pos] + ') · ' + spec.name + ' ' + stars(c.star) + '</div>'
      + '<div class="cd-meta">카드 OVR <b style="color:var(--gold)">' + k.ovr + '</b> (기본 능력치 ×' + (STAR_COEF[c.star - 1] * spec.coef).toFixed(2) + ')</div>'
      + '<div class="cd-desc">' + esc(src.desc || '') + '</div>'
      + (spec.protect >= 50 ? '<span class="cd-protect">🛡 강화 완전 보호 — 실패해도 강화 단계가 내려가지 않습니다</span>' : '')
      + '</div></div>' + statsHtml;
    if (cdState.tab === 'stat') {
      // v1.3.0 — 선수관리 5칸 성장 화면으로 바로가기
      body += '<div class="cd-body cd-quick-grow"><div class="row between"><b>빠른 성장</b><span class="hint">선수관리 성장 화면으로 이동</span></div><div class="quick-grow-grid">';
      GROW_MODE_ORDER.forEach(function (gm) {
        var mm = GROW_MODES[gm];
        body += '<button type="button" class="btn btn-outline btn-sm" data-act="cd-grow-jump" data-uid="' + c.uid + '" data-mode="' + gm + '">' + mm.ico + ' ' + mm.label + '</button>';
      });
      body += '</div></div>';
    }

    if (cdState.tab === 'train') {
      var need = Math.max(0, k.trainReq - c.exp);
      var nCards = Math.min(save.res.tc || 0, Math.ceil(need / TRAIN_CARD_EXP) || 1);
      body += '<div class="cd-body"><div class="row between"><b>훈련 LV ' + (c.lv || 0) + ' / ' + k.maxTrain + '</b><span class="pill">보유 훈련카드 ' + (save.res.tc || 0) + '장</span></div>'
        + '<div class="gauge mt6"><span class="gauge-fill' + (c.exp >= k.trainReq ? ' full' : '') + '" style="width:' + clamp(c.exp / k.trainReq * 100, 0, 100) + '%"></span></div>'
        + '<div class="cd-costline">경험치 ' + fmtInt(c.exp) + ' / ' + fmtInt(k.trainReq) + ' · 훈련카드 1장 = +' + TRAIN_CARD_EXP + ' exp · 레벨업 비용 P ' + fmtInt(1000 * ((c.lv || 0) + 1)) + '</div>'
        + (k.atMaxTrain ? '<div class="notice warn mt6">훈련 최대 레벨입니다. <b>한계 돌파</b>로 최대 레벨을 올리세요.</div>' : (
          c.exp >= k.trainReq
            ? '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="cd-train-lvup">⬆ 훈련 레벨업 (P ' + fmtInt(1000 * ((c.lv || 0) + 1)) + ')</button></div>'
            : '<div class="btn-row"><button type="button" class="btn btn-outline" data-act="cd-train-insert" data-n="1"' + ((save.res.tc || 0) < 1 ? ' disabled' : '') + '>🎴 1장 넣기</button><button type="button" class="btn btn-primary" data-act="cd-train-insert" data-n="' + nCards + '"' + ((save.res.tc || 0) < 1 ? ' disabled' : '') + '>🎴 ' + nCards + '장 넣기 (가득)</button></div>'
        ))
        + '<div class="hint">레벨업 1회당 총 능력치 +' + TRAIN_STAT_GAIN + ' (카드 능력치 비중에 따라 자동 분배)</div></div>';
    } else if (cdState.tab === 'enh') {
      var pv = enhPreview(c, cdState.enhCards);
      var maxCards = Math.min(ENH_MAX_CARDS, save.res.hc || 0);
      body += '<div class="cd-body"><div class="row between"><b>강화 +' + (c.enh || 0) + ' / +' + k.maxEnh + '</b><span class="pill">보유 강화카드 ' + (save.res.hc || 0) + '장</span></div>'
        + '<div class="cd-costline">기본 성공률 ' + pv.base + '% · 강화카드 +' + pv.bonus + '%p · 연속 실패 보정 +' + pv.failBonus + '%p → <b style="color:var(--gold)">성공률 ' + pv.rate + '%</b> · 크리티컬 ' + pv.crit + '%</div>'
        + '<div class="row wrap mt6"><span class="pill">강화카드 사용</span>';
      for (var n = 0; n <= Math.min(ENH_MAX_CARDS, maxCards); n++) {
        body += '<button type="button" class="mat-chip' + (cdState.enhCards === n ? ' on' : '') + '" data-act="cd-enh-cards" data-n="' + n + '">' + n + '장</button>';
      }
      body += '</div>';
      if (k.atMaxEnh) {
        body += '<div class="notice ' + (k.maxEnh < ENH_MAX_BASE + LB_MAX ? 'warn' : 'ok') + ' mt6">' + (k.maxEnh < ENH_MAX_BASE + LB_MAX ? '최대 강화(+' + k.maxEnh + ') 도달 — <b>한계 돌파</b>가 필요합니다.' : '최대 강화 +10 달성!') + '</div>';
      } else {
        body += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="cd-enhance"' + (cdState.enhCards < 1 ? ' disabled' : '') + '>⚒ 강화하기 (' + pv.rate + '%)</button></div>';
      }
      body += '<div class="hint">실패 시 연속 실패 보정이 쌓입니다(최대 +' + ENH_FAIL_CAP + '%p). ' + (k.protect >= 50 ? '<b>올스타 카드는 강화 완전 보호!</b>' : '강화 +' + k.protect + ' 초과에서 실패하면 35% 확률로 1단계 하락합니다.') + '</div></div>';
    } else if (cdState.tab === 'lb') {
      var dups = save.roster.filter(function (x) { return x.uid !== c.uid && srcOf(x).name === src.name; });
      body += '<div class="cd-body"><div class="row between"><b>한계 돌파 ' + (c.limitLv || 0) + ' / ' + LB_MAX + '</b><span class="pill">보유 돌파권 ' + (save.res.lb || 0) + '장</span></div>'
        + '<div class="cd-costline">최대 강화 +' + k.maxEnh + ' · 최대 훈련 LV ' + k.maxTrain + ' → 돌파 시 +1 강화 / +2 훈련</div>';
      if (k.atMaxEnh) {
        body += '<div class="notice mt6">재료: <b>같은 선수(' + esc(src.name) + ')의 다른 카드 1장</b> 또는 <b>돌파권 1장</b></div>';
        if (dups.length) {
          body += '<div class="mat-list">';
          dups.forEach(function (d) {
            body += '<button type="button" class="btn btn-outline btn-sm" data-act="cd-lb" data-mat="' + d.uid + '">' + esc(srcOf(d).name) + ' ' + srcOf(d).year + ' (' + CARD_TYPES[srcOf(d).cardType].name + ' ★' + d.star + ') 로 돌파</button>';
          });
          body += '</div>';
        } else {
          body += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="cd-lb" data-mat=""' + ((save.res.lb || 0) < 1 ? ' disabled' : '') + '>🔓 돌파권으로 돌파</button></div>';
        }
      } else {
        body += '<div class="notice warn mt6">최대 강화(+' + k.maxEnh + ')에 도달해야 한계 돌파할 수 있습니다.</div>';
      }
      body += '</div>';
    } else if (cdState.tab === 'line') {
      var inBat = save.lineup.batters.indexOf(c.uid), inSp = save.lineup.sp.indexOf(c.uid), inRp = save.lineup.rp.indexOf(c.uid);
      var where = inBat >= 0 ? (inBat + 1) + '번 타자 · ' + POS_NAME[src.pos] : inSp >= 0 ? '선발 ' + (inSp + 1) + '선발' : inRp >= 0 ? (inRp === 0 ? '불펜' : '마무리') : '라인업 미편성';
      body += '<div class="cd-body"><div class="row between"><b>현재: ' + where + '</b></div>';
      if (src.role === 'B') {
        body += '<div class="hint">넣을 타순(1~9번)을 선택하세요. 이미 다른 타순에 있으면 두 선수가 맞바뀝니다.</div><div class="mat-list">';
        for (var bsl = 0; bsl < 9; bsl++) {
          var bcur = save.lineup.batters[bsl] && findCard(save.lineup.batters[bsl]);
          var bwho = bcur ? esc(srcOf(bcur).name) : '빈 자리';
          body += '<button type="button" class="btn btn-outline btn-xs' + (bsl === inBat ? ' sel' : '') + '" data-act="cd-line-in" data-slot="b' + bsl + '">' + (bsl + 1) + '번 · ' + bwho + '</button>';
        }
        body += '</div>';
      } else {
        body += '<div class="hint">투수 슬롯을 선택해 바로 투입하세요.</div><div class="mat-list">';
        for (var s = 0; s < 5; s++) body += '<button type="button" class="btn btn-outline btn-xs" data-act="cd-line-in" data-slot="sp' + s + '">선발 ' + (s + 1) + '</button>';
        for (s = 0; s < 2; s++) body += '<button type="button" class="btn btn-outline btn-xs" data-act="cd-line-in" data-slot="rp' + s + '">' + (s === 0 ? '불펜' : '마무리') + '</button>';
        body += '</div>';
      }
      if (inBat >= 0 || inSp >= 0 || inRp >= 0) body += '<div class="btn-row"><button type="button" class="btn btn-danger-ghost btn-block" data-act="cd-line-out">✕ 라인업에서 빼기</button></div>';
      body += '</div>';
    }
    var cdTitle = spec.name + ' 카드 · ' + src.name;
    if (fresh) openModal({ title: cdTitle, body: body });
    else updateModal(cdTitle, body);
  }

  /* ------------------------------------------------------------------
     19. 라인업 화면
     ------------------------------------------------------------------ */
  function slotRow(kind, idx, label, sub, uid, roleNeed) {
    var c = uid && findCard(uid);
    if (c) {
      var src = srcOf(c), k = cardCalc(c);
      return '<div class="slot" data-act="slot" data-kind="' + kind + '" data-idx="' + idx + '">'
        + '<span class="s-tag"><b>' + label + '</b><small>' + sub + '</small></span>'
        + '<span class="s-mini" style="--tc:' + teamColor(src.teamId) + ';--frame:' + '#4a5872' + '">' + '<span class="s-fb ' + nameLenCls(src.name) + '">' + esc(src.name) + '</span>' + photoImgHtml(src.photo, src.photoFallback, src.name, true) + '</span>'
        + '<span class="s-main"><span class="s-name">' + esc(src.name) + ' <small class="dim">' + src.year + ' ' + esc(teamShort(src.teamId)) + '</small></span><span class="s-sub">' + CARD_TYPES[src.cardType].name + ' ★' + c.star + ' · LV ' + (c.lv || 0) + ' · +' + (c.enh || 0) + '</span></span>'
        + '<span class="s-ovr">' + k.ovr + '</span>'
        + '<button type="button" class="s-x" data-act="slot-clear" data-kind="' + kind + '" data-idx="' + idx + '">✕</button></div>';
    }
    return '<div class="slot empty-slot" data-act="slot" data-kind="' + kind + '" data-idx="' + idx + '">'
      + '<span class="s-tag"><b>' + label + '</b><small>' + sub + '</small></span>'
      + '<span class="s-main"><span class="s-name">+ ' + (roleNeed === 'B' ? '타자' : '투수') + ' 선택</span><span class="s-sub">눌러서 카드 고르기</span></span><span class="s-ovr dim">—</span></div>';
  }

  // v1.6.0 — 타순(1~9번) 줄: 타순 배지 · 포지션 · 주요 타격 스탯 · ▲ ↕ ▼ 버튼
  function batSlotRow(idx, uid) {
    var c = uid && findCard(uid);
    var cls = 'slot bat-slot';
    if (ui.lineupSwapMode) cls += ' swap-on';
    if (ui.lineupSwapFrom === idx) cls += ' swap-src';
    var upDis = idx === 0 ? ' disabled' : '';
    var dnDis = idx === 8 ? ' disabled' : '';
    var ctl = '<span class="bat-ctl">'
      + '<button type="button" class="ord-up" data-act="bat-up" data-idx="' + idx + '" aria-label="' + (idx + 1) + '번을 위 타순으로"' + upDis + '>▲</button>'
      + '<button type="button" class="ord-swap' + (ui.lineupSwapFrom === idx ? ' on' : '') + '" data-act="bat-swap" data-idx="' + idx + '" aria-label="' + (idx + 1) + '번 타순 바꾸기">↕</button>'
      + '<button type="button" class="ord-down" data-act="bat-down" data-idx="' + idx + '" aria-label="' + (idx + 1) + '번을 아래 타순으로"' + dnDis + '>▼</button>'
      + '</span>';
    if (!c) {
      return '<div class="' + cls + ' empty-slot" data-act="slot" data-kind="b" data-idx="' + idx + '">'
        + '<div class="bat-top"><span class="s-tag"><b>' + (idx + 1) + '번</b><small>타자</small></span>'
        + '<span class="s-main"><span class="s-name">+ ' + (idx + 1) + '번 타자 선택</span><span class="s-sub">눌러서 카드 고르기</span></span><span class="s-ovr dim">—</span></div>'
        + '<div class="bat-bot"><span class="bat-stats dim">빈 타순 — 카드를 넣어 주세요</span>' + ctl + '</div></div>';
    }
    var src = srcOf(c), k = cardCalc(c);
    var posNm = POS_NAME[src.pos] || src.pos;
    var statsTxt = '컨택 ' + k.final.con + ' · 파워 ' + k.final.pwr + ' · 선구 ' + k.final.eye + ' · 주루 ' + k.final.spd;
    return '<div class="' + cls + '" data-act="slot" data-kind="b" data-idx="' + idx + '">'
      + '<div class="bat-top">'
      + '<span class="s-tag"><b>' + (idx + 1) + '번</b><small>' + posNm + '</small></span>'
      + '<span class="s-mini" style="--tc:' + teamColor(src.teamId) + ';--frame:#4a5872"><span class="s-fb ' + nameLenCls(src.name) + '">' + esc(src.name) + '</span>' + photoImgHtml(src.photo, src.photoFallback, src.name, true) + '</span>'
      + '<span class="s-main"><span class="s-name">' + esc(src.name) + ' <small class="dim">' + src.year + ' ' + esc(teamShort(src.teamId)) + ' · ' + posNm + '</small></span><span class="s-sub">' + CARD_TYPES[src.cardType].name + ' ★' + c.star + ' · LV ' + (c.lv || 0) + ' · +' + (c.enh || 0) + '</span></span>'
      + '<span class="s-ovr">' + k.ovr + '</span>'
      + '<button type="button" class="s-x" data-act="slot-clear" data-kind="b" data-idx="' + idx + '" aria-label="' + (idx + 1) + '번 비우기">✕</button>'
      + '</div>'
      + '<div class="bat-bot"><span class="bat-stats">' + statsTxt + '</span>' + ctl + '</div></div>';
  }

  function viewLineup() {
    var tp = teamPower();
    var h = '<div class="page-head"><h1>👥 라인업</h1><div class="page-sub">타자 9명(1~9번 타순 자유 설정) + 선발 5명 + 불펜·마무리 2명</div></div>';

    h += '<div class="panel"><div class="row between"><div><div class="hint">팀 전력</div><b style="font-size:24px">' + tp.power.toFixed(1) + '</b></div>'
      + '<div style="text-align:right"><div class="hint">타자 ' + tp.batAvg + ' · 선발 ' + tp.spAvg + ' · 불펜 ' + tp.rpAvg + '</div><div class="hint">세트덱 <b>+' + tp.deck + '</b> (' + tp.deckPts + 'p)</div></div></div>'
      + (tp.deckTeams.length ? '<div class="setdeck on">🎯 ' + tp.deckTeams.map(function (x) { return teamShort(x.id) + ' ×' + x.n; }).join(' · ') + ' — 세트덱 발동!</div>' : '<div class="setdeck">🎯 같은 구단(전신 포함) 카드 2장 이상이면 세트덱 발동</div>')
      + '<div class="btn-row"><button type="button" class="btn btn-primary" data-act="auto-lineup">⚡ 자동 편성</button><button type="button" class="btn btn-gold" data-act="recommend-order">🧠 추천 타순</button></div>'
      + '<div class="btn-row"><button type="button" class="btn btn-outline' + (ui.lineupSwapMode ? ' on' : '') + '" data-act="lineup-swap-toggle">↕ 타순 교체 모드' + (ui.lineupSwapMode ? ' · 켜짐' : '') + '</button><button type="button" class="btn btn-outline" data-act="clear-lineup">전체 비우기</button></div>'
      + '<div class="hint lineup-tip">▲▼ 버튼으로 한 칸씩 이동 · <b>↕</b> 버튼을 누른 뒤 다른 줄을 누르면 두 타순이 맞바뀝니다. <b>↕ 타순 교체 모드</b>에서는 줄 자체를 눌러도 바뀝니다.</div></div>';

    h += '<div class="panel lineage-sec"><div class="sec-head"><h2>⚾ 타순 (1~9번)</h2><span class="sec-sub">' + (ui.lineupSwapMode ? '교체 모드 — 줄을 눌러 바꾸기' : '탭해서 카드 교체 · ↕로 타순 바꾸기') + '</span></div>';
    if (ui.lineupSwapFrom != null) {
      h += '<div class="bat-swap-hint"><span>↕ <b>' + (ui.lineupSwapFrom + 1) + '번</b> ↔ 바꿀 타순을 누르세요</span><button type="button" data-act="lineup-swap-cancel">취소</button></div>';
    } else if (ui.lineupSwapMode) {
      h += '<div class="bat-swap-hint"><span>↕ <b>타순 교체 모드</b> — 바꿀 타자 줄을 차례로 누르세요</span><button type="button" data-act="lineup-swap-cancel">끄기</button></div>';
    }
    h += '<div class="slot-list">';
    for (var i = 0; i < 9; i++) h += batSlotRow(i, save.lineup.batters[i]);
    h += '</div></div>';

    h += '<div class="panel"><div class="sec-head"><h2>🎯 선발 로테이션 (5명)</h2><span class="sec-sub">선발 투수</span></div><div class="slot-list">';
    for (i = 0; i < 5; i++) h += slotRow('sp', i, '선발' + (i + 1), 'SP', save.lineup.sp[i], 'P');
    h += '</div></div>';

    h += '<div class="panel"><div class="sec-head"><h2>🔥 불펜 / 마무리 (2명)</h2><span class="sec-sub">RP</span></div><div class="slot-list">';
    for (i = 0; i < 2; i++) h += slotRow('rp', i, i === 0 ? '불펜' : '마무리', 'RP', save.lineup.rp[i], 'P');
    h += '</div></div>';
    return h;
  }

  function openSlotPicker(kind, idx) {
    var roleNeed = kind === 'b' ? 'B' : 'P';
    var cur = kind === 'b' ? save.lineup.batters[idx] : kind === 'sp' ? save.lineup.sp[idx] : save.lineup.rp[idx];
    var slotPos = kind === 'b' ? 'B' : (kind === 'sp' ? 'SP' : 'RP');
    var list = save.roster.filter(function (c) { return srcOf(c).role === roleNeed; });
    list.sort(function (a, b) {
      var sa = (kind === 'b' ? 0 : (srcOf(a).pos === slotPos ? 100 : 0)) + cardOvr(a);
      var sb = (kind === 'b' ? 0 : (srcOf(b).pos === slotPos ? 100 : 0)) + cardOvr(b);
      return sb - sa;
    });
    var html = '<div class="hint mb8">' + (kind === 'b' ? '<b>' + (idx + 1) + '번 타순</b>에 넣을 타자를 고르세요. 이미 다른 타순에 있으면 두 선수가 <b>맞바뀝니다.</b>' : (kind === 'sp' ? '선발 ' + (idx + 1) + '선발' : (idx === 0 ? '불펜' : '마무리')) + ' 슬롯에 넣을 투수를 고르세요. <b>포지션이 맞으면 보너스</b>가 붙습니다.') + '</div>';
    if (!list.length) html += '<div class="empty">보유한 ' + (roleNeed === 'B' ? '타자' : '투수') + ' 카드가 없습니다.</div>';
    else {
      html += '<div class="card-grid big">';
      list.forEach(function (c) {
        var src = srcOf(c);
        var mark = c.uid === cur ? ' sel' : '';
        html += '<div class="' + cardHtml(c, 'big').replace('class="card ', 'class="card ').replace('" data-act="card"', mark + '" data-act="slot-pick"').replace('data-uid="', 'data-kind="' + kind + '" data-idx="' + idx + '" data-uid="') + '';
      });
      html += '</div>';
    }
    openModal({ title: '카드 선택 — ' + (kind === 'b' ? (idx + 1) + '번 타순' : (kind === 'sp' ? '선발 ' + (idx + 1) + '선발' : (idx === 0 ? '불펜' : '마무리'))), body: html });
  }

  function assignSlot(kind, idx, uid) {
    var c = findCard(uid); if (!c) return;
    if (kind === 'b') {
      // v1.6.0 — 타순 맞바꾸기: 선택한 카드가 이미 다른 타순에 있으면 그 자리 선수와 교체(빈칸·중복 없음)
      var arr = save.lineup.batters;
      var prev = arr.indexOf(uid);
      var old = arr[idx];
      if (prev >= 0 && prev !== idx) { arr[prev] = old; arr[idx] = uid; }
      else { arr[idx] = uid; }
      saveGame();
      return;
    }
    // remove card from any other slot
    ['batters', 'sp', 'rp'].forEach(function (k) { save.lineup[k] = save.lineup[k].map(function (u) { return u === uid ? null : u; }); });
    if (kind === 'sp') save.lineup.sp[idx] = uid;
    else save.lineup.rp[idx] = uid;
    saveGame();
  }

  /* ------------------------------------------------------------------
     20. 스카우트 화면
     ------------------------------------------------------------------ */
  var SCOUT_CARDS = [
    { kind: 'live', ico: '⚾', name: '라이브 스카우트', desc: '1982~2026 전 시즌 라이브 · ★1~★5 확률 뽑기!', c1: '#3a86ff', c2: 'rgba(90,150,255,.35)' },
    { kind: 'season', ico: '🗓', name: '시즌 무작위', desc: '2026 제외 전 시즌 라이브 · ★1~★5 확률!', c1: '#16a085', c2: 'rgba(60,220,170,.3)' },
    { kind: 'impact', ico: '⚡', name: '임팩트 스카우트', desc: '전 시즌 임팩트 ★4 · 798종 확정!', c1: '#b5480f', c2: 'rgba(255,150,60,.35)' }
  ];

  function viewScout() {
    var h = '<div class="page-sub" style="margin:2px 2px 8px">자금으로 카드를 뽑고, <b>10회 뽑기</b>는 10% 할인!</div>';
    h += '<div class="notice">💰 보유 자금 <b>' + fmtWon(save.res.cash) + '</b> · 🎟 스카우트권 <b>' + (save.res.tk || 0) + '</b>장 <span class="dim">(시즌 무작위 1회 무료)</span></div>';
    h += '<div class="scout-grid scout-grid-3">';
    SCOUT_CARDS.forEach(function (s) {
      var pool = scoutPool(s.kind);
      var cost = SCOUT_COST[s.kind];
      h += '<div class="scout-card" style="--sc1:' + s.c1 + ';--sc2:' + s.c2 + '">'
        + '<div class="sc-ico">' + s.ico + '</div><div class="sc-name">' + s.name + '</div>'
        + '<div class="sc-desc">' + s.desc + '<br><span class="dim">풀 ' + fmtInt(pool.length) + '종</span></div>'
        + '<div class="sc-price">' + fmtWon(cost) + ' / 1회 · ' + fmtWon(Math.round(cost * 9)) + ' / 10회</div>'
        + '<div class="sc-btns"><button type="button" class="btn btn-primary" data-act="scout" data-kind="' + s.kind + '" data-n="1">1회</button>'
        + '<button type="button" class="btn btn-gold" data-act="scout" data-kind="' + s.kind + '" data-n="10">10회</button></div>'
        + (s.kind === 'season' ? '<div class="sc-btns" style="margin-top:5px"><button type="button" class="btn btn-outline" data-act="scout-ticket"' + ((save.res.tk || 0) < 1 ? ' disabled' : '') + '>🎟 스카우트권으로 1회 무료</button></div>' : '')
        + '</div>';
    });
    h += '</div>';
    h += '<div class="panel mt14"><div class="sec-head"><h2>📌 스카우트 안내</h2></div>'
      + '<div class="hint">• <b>라이브</b>: 1982~2026 전 시즌 라이브 카드 ' + fmtInt(scoutPool('live').length) + '종 — <b>★1 40% · ★2 25% · ★3 18% · ★4 11% · ★5 6%</b> 확률로 성급을 먼저 뽑고, 그 성급의 카드 1장을 지급합니다.<br>'
      + '• <b>시즌 무작위</b>: 2026 제외 과거 시즌 라이브 카드 ' + fmtInt(scoutPool('season').length) + '종 · 같은 확률(★1 40% ~ ★5 6%)로 성급을 뽑고 그 성급 카드 1장!<br>'
      + '• <b>임팩트</b>: 전 시즌 임팩트 카드 ' + scoutPool('impact').length + '종 · ★4 확정!<br>'
      + '• <b>성급은 카드에 고정</b> — ★1 카드가 ★5로 승급하지 않습니다. ★1~★5는 각각 별도 카드이며, 더 높은 성급은 스카우트로 얻으세요!<br>'
      + '• <b>골든글러브 · 올스타 · 국가대표</b> 카드는 스카우트가 아니라 <b>관리 → 특별 소집</b>(국가대표 · 골든글러브 · 올스타 소집)으로만 획득합니다.<br>'
      + '• 중복 카드는 <b>강화 재료 · 한계 돌파 재료</b>로 유용합니다.</div></div>';
    return h;
  }

  function showScoutResult(res, kind) {
    if (!res.ok) { toast(res.msg); return; }
    var cards = res.results;
    var html = '<div class="draw-flash">';
    if (cards.length === 1) {
      var r = cards[0];
      html += '<div class="df-card">' + cardHtml(r.card, 'big') + '</div>';
      html += '<div class="notice ' + (r.src.cardType === 'national' || r.src.cardType === 'gg' || r.src.cardType === 'allstar' ? 'ok' : '') + '" style="margin-top:10px">'
        + '<b>' + esc(r.src.year) + ' ' + esc(r.src.name) + '</b> (' + esc(teamShort(r.src.teamId)) + ' · ' + CARD_TYPES[r.src.cardType].name + ' ★' + r.star + ' · OVR ' + r.ovr + ')</div>';
    } else {
      html += '<div class="hint center">★ 최고 등급: <b>' + Math.max.apply(null, cards.map(function (x) { return x.star; })) + '★</b> · ' + cards.length + '장 획득!</div>';
      html += '<div class="scout-result-grid">';
      cards.forEach(function (r) { html += cardHtml(r.card, 'mini'); });
      html += '</div>';
    }
    html += '</div><div class="modal-foot"><button type="button" class="btn btn-primary" data-act="modal-close">확인</button></div>';
    updateModal('🎯 스카우트 결과 — ' + cards.length + '장', html);
    render();
  }

  /* ------------------------------------------------------------------
     21. 리그 화면
     ------------------------------------------------------------------ */
  function viewLeague() {
    var sub = ui.league.sub;
    var h = '<div class="page-sub" style="margin:2px 2px 8px">' + RANKS[save.league.rank].name + ' · ' + save.seasonNo + '번째 시즌 · 정규리그 ' + save.league.total + '경기</div>';
    h += '<div class="subtabs">'
      + subTab('stand', '💠 팀순위') + subTab('record', '📊 기록') + subTab('sched', '📅 일정') + subTab('play', '🏟 경기 진행')
      + '</div>';
    if (sub === 'stand') h += leagueStandHtml();
    else if (sub === 'record') h += leagueRecordHtml();
    else if (sub === 'sched') h += leagueSchedHtml();
    else h += leaguePlayHtml();
    return h;
  }
  function subTab(k, label) { return '<button type="button" class="subtab' + (ui.league.sub === k ? ' on' : '') + '" data-act="league-sub" data-v="' + k + '">' + label + '</button>'; }

  function leagueStandHtml() {
    var lg = save.league, st = standings();
    var h = '<div class="panel"><div class="sec-head"><h2>팀 순위</h2><span class="sec-sub">' + Math.min(lg.round, lg.total) + ' / ' + lg.total + '라운드</span></div>'
      + '<table class="stand-tbl"><thead><tr><th>순위</th><th style="text-align:left">팀</th><th>경기</th><th>승</th><th>패</th><th>무</th><th>승률</th><th>득점</th><th>실점</th><th>득실</th></tr></thead><tbody>';
    st.forEach(function (s) {
      h += '<tr class="' + (s.id === save.teamId ? 'me' : '') + '"><td><b>' + s.rank + '</b></td><td class="tname"><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:' + s.color + ';margin-right:5px"></span>' + esc(s.name) + '</td>'
        + '<td>' + s.g + '</td><td class="w">' + s.w + '</td><td class="l">' + s.l + '</td><td>' + s.d + '</td><td>' + s.pct.toFixed(3).replace(/^0\./, '.') + '</td><td>' + s.rf + '</td><td>' + s.ra + '</td><td>' + (s.diff >= 0 ? '+' : '') + s.diff + '</td></tr>';
    });
    h += '</tbody></table>';
    var g = RANKS[lg.rank].group;
    h += '<div class="hint">' + (g >= HAS_POSTSEASON_FROM_GROUP ? '정규리그 상위 4팀이 <b>4강(3판 2선) → 결승(5판 3선)</b> 포스트시즌에 진출합니다.' : '루키 리그는 정규리그 1위가 곧 우승·승격입니다.') + '</div></div>';

    // postseason bracket
    if (lg.postseason) {
      var ps = lg.postseason;
      h += '<div class="panel"><div class="sec-head"><h2>🏆 포스트시즌</h2><span class="sec-sub">' + (ps.champion ? '챔피언 ' + esc(teamShort(ps.champion)) : '진행 중') + '</span></div><div class="bracket"><div class="br-col"><h4>4강 (3판 2선)</h4>';
      ps.series.forEach(function (s) {
        h += seriesHtml(s);
      });
      h += '</div><div class="br-col"><h4>결승 (5판 3선)</h4>';
      if (ps.final) h += seriesHtml(ps.final); else h += '<div class="br-note dim">4강 완료 후 편성</div>';
      h += '</div></div></div>';
    }
    if (lg.finished) {
      var aw = lg.awards || {};
      var champT = teamOf(lg.champion);
      h += '<div class="panel"><div class="sec-head"><h2>🏁 시즌 결과</h2></div>'
        + '<div class="center" style="font-size:17px;font-weight:900">🏆 ' + esc(champT ? champT.name : '') + ' 우승!</div>'
        + '<div class="hint center">내 팀 최종 순위: <b>' + (aw.myRank || '-') + '위</b>' + (aw.isChamp ? ' — 우승!' : '') + '</div>'
        + (aw.reward ? '<div class="notice ok">시즌 보상: <b>' + rewardText(aw.reward) + '</b></div>' : '')
        + (aw.rankedUp ? '<div class="notice ok">승격! 다음 리그: <b>' + RANKS[aw.nextRank].name + '</b></div>' : '')
        + '<div class="btn-row"><button type="button" class="btn btn-primary btn-lg btn-block" data-act="new-season">🔄 새 시즌 시작</button></div></div>';
    }
    return h;
  }
  function seriesHtml(s) {
    if (!s) return '';
    return '<div class="br-series"><div class="br-team' + (s.wa > s.wb ? ' win' : '') + '"><span>' + esc(teamShort(s.a)) + '</span><b>' + s.wa + '</b></div>'
      + '<div class="br-team' + (s.wb > s.wa ? ' win' : '') + '"><span>' + esc(teamShort(s.b)) + '</span><b>' + s.wb + '</b></div>'
      + '<div class="br-note">' + (s.done ? '종료' : '진행 중') + ' · ' + s.games.map(function (g) { return g.hs + '-' + g.as; }).join(' / ') + '</div></div>';
  }

  function leagueRecordHtml() {
    var lg = save.league;
    var st = standings();
    var h = '<div class="panel"><div class="sec-head"><h2>📊 팀 기록</h2><span class="sec-sub">경기당 득점 · 실점</span></div>'
      + '<table class="stand-tbl"><thead><tr><th style="text-align:left">팀</th><th>경기</th><th>득점</th><th>실점</th><th>경기당 득점</th><th>경기당 실점</th></tr></thead><tbody>';
    st.forEach(function (s) {
      var g = Math.max(1, s.g);
      h += '<tr class="' + (s.id === save.teamId ? 'me' : '') + '"><td class="tname">' + esc(s.name) + '</td><td>' + s.g + '</td><td>' + s.rf + '</td><td>' + s.ra + '</td><td>' + (s.rf / g).toFixed(2) + '</td><td>' + (s.ra / g).toFixed(2) + '</td></tr>';
    });
    h += '</tbody></table></div>';

    var bs = Object.keys(lg.myBatters || {}).map(function (k) { return lg.myBatters[k]; });
    bs.sort(function (a, b) { return (b.hr * 4 + b.rbi * 2 + b.h) - (a.hr * 4 + a.rbi * 2 + a.h); });
    h += '<div class="panel"><div class="sec-head"><h2>🃏 내 팀 타자 기록</h2><span class="sec-sub">이번 시즌 누적</span></div>';
    if (!bs.length) h += '<div class="empty">아직 치른 경기가 없습니다.</div>';
    else {
      h += '<table class="box-tbl"><thead><tr><th style="text-align:left">선수</th><th>G</th><th>AB</th><th>R</th><th>H</th><th>HR</th><th>RBI</th><th>BB</th><th>SO</th></tr></thead><tbody>';
      bs.slice(0, 15).forEach(function (b) {
        h += '<tr><td class="bname">' + esc(b.name) + '</td><td>' + b.g + '</td><td>' + b.ab + '</td><td>' + b.r + '</td><td>' + b.h + '</td><td>' + b.hr + '</td><td>' + b.rbi + '</td><td>' + b.bb + '</td><td>' + b.so + '</td></tr>';
      });
      h += '</tbody></table>';
    }
    h += '</div>';

    var ps = Object.keys(lg.myPitchers || {}).map(function (k) { return lg.myPitchers[k]; });
    ps.sort(function (a, b) { return b.ip - a.ip; });
    h += '<div class="panel"><div class="sec-head"><h2>⚾ 내 팀 투수 기록</h2><span class="sec-sub">이번 시즌 누적</span></div>';
    if (!ps.length) h += '<div class="empty">아직 치른 경기가 없습니다.</div>';
    else {
      h += '<table class="box-tbl"><thead><tr><th style="text-align:left">선수</th><th>G</th><th>IP</th><th>H</th><th>R</th><th>ER</th><th>BB</th><th>SO</th></tr></thead><tbody>';
      ps.forEach(function (p) {
        h += '<tr><td class="bname">' + esc(p.name) + '</td><td>' + p.g + '</td><td>' + (Math.round(p.ip * 3 * 10) / 10 === Math.round(p.ip * 3) ? Math.floor(p.ip) + (Math.round(p.ip * 3) % 3 ? ' ' + (Math.round(p.ip * 3) % 3) + '/3' : '') : p.ip.toFixed(1)) + '</td><td>' + p.h + '</td><td>' + p.r + '</td><td>' + p.er + '</td><td>' + p.bb + '</td><td>' + p.so + '</td></tr>';
      });
      h += '</tbody></table>';
    }
    h += '</div>';
    return h;
  }

  function leagueSchedHtml() {
    var lg = save.league;
    var h = '<div class="row between mb8"><span class="hint">전체 라운드 일정 · 결과</span><button type="button" class="chip' + (ui.league.myOnly ? ' on' : '') + '" data-act="toggle-myonely">' + (ui.league.myOnly ? '✓ 내 팀 경기만' : '내 팀 경기만') + '</button></div>';
    for (var r = 0; r < lg.schedule.length; r++) {
      var round = lg.schedule[r];
      var isNext = (r === lg.round && !lg.postseason && !lg.finished);
      var games = round.filter(function (g) { return !ui.league.myOnly || g.home === save.teamId || g.away === save.teamId; });
      if (ui.league.myOnly && !games.length) continue;
      if (!isNext && r > lg.round + 2) break; // 먼 미래 라운드는 생략
      h += '<div class="sched-round' + (isNext ? ' next' : '') + '"><div class="sr-head"><span>' + (r + 1) + '라운드' + (isNext ? ' · 다음 라운드' : '') + '</span><span>' + (r < lg.round ? '완료' : '예정') + '</span></div>';
      games.forEach(function (g) {
        var mine = g.home === save.teamId || g.away === save.teamId;
        var hw = g.hs > g.as;
        h += '<div class="sr-game' + (mine ? ' mine' : '') + '"><span class="g-t ' + (g.played && hw ? 'win' : '') + '">' + esc(teamShort(g.home)) + '</span>'
          + '<span class="g-s">' + (g.played ? g.hs + ' : ' + g.as : 'vs') + '</span>'
          + '<span class="g-b ' + (g.played && !hw && g.hs !== g.as ? 'win' : '') + '">' + esc(teamShort(g.away)) + '</span></div>';
      });
      h += '</div>';
    }
    return h;
  }

  function leaguePlayHtml() {
    var lg = save.league;
    var ng = nextMyGame();
    var h = '<div class="panel">';
    if (lg.finished) {
      h += '<div class="center" style="font-size:15px;font-weight:900">시즌이 종료되었습니다.</div><div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="new-season">🔄 새 시즌 시작</button></div></div>';
      return h;
    }
    if (!ng) { h += '<div class="center hint">진행할 경기가 없습니다.</div></div>'; return h; }
    var oppId = ng.homeId === save.teamId ? ng.awayId : ng.homeId;
    var isHome = ng.homeId === save.teamId;
    h += '<div class="sec-head"><h2>🏟 경기 진행</h2><span class="sec-sub">' + (ng.mode === 'post' ? (ng.stage === 'sf' ? '4강 ' : '결승 ') + ng.gameNo + '차전' : '정규리그 ' + (lg.round + 1) + '/' + lg.total + ' 라운드') + '</span></div>'
      + '<div class="ng-teams"><span>' + (isHome ? '🏠 ' : '✈️ ') + esc(teamShort(save.teamId)) + '</span><span class="ng-vs">VS</span><span>' + esc(teamShort(oppId)) + '</span></div>'
      + '<div class="ng-sub">' + (isHome ? '홈' : '원정') + ' · 상대 전력 ' + myPowerFor(oppId).toFixed(1) + ' · 내 전력 ' + teamPower().power.toFixed(1) + '</div>'
      + '<div class="btn-row"><button type="button" class="btn btn-primary btn-lg btn-block" data-act="play-next">▶ 경기 진행 (경기장 관전)</button></div>';
    if (ng.mode === 'regular') h += '<div class="btn-row"><button type="button" class="btn btn-outline" data-act="play-round">⏩ 라운드 진행 (' + lg.schedule[lg.round].length + '경기 즉시 시뮬)</button></div>';
    h += '</div>';
    // recent results
    if (lg.results.length) {
      h += '<div class="panel"><div class="sec-head"><h2>📋 최근 결과</h2></div>';
      lg.results.slice(-10).reverse().forEach(function (r) {
        var hw = r.hs > r.as;
        h += '<div class="sr-game' + (r.mine ? ' mine' : '') + '"><span class="g-t ' + (hw ? 'win' : '') + '">' + esc(teamShort(r.home)) + '</span><span class="g-s">' + r.hs + ' : ' + r.as + '</span><span class="g-b ' + (!hw && r.hs !== r.as ? 'win' : '') + '">' + esc(teamShort(r.away)) + '</span></div>';
      });
      h += '</div>';
    }
    return h;
  }

  /* ------------------------------------------------------------------
     22. 도감
     ------------------------------------------------------------------ */
  function viewDex(embed) {
    var f = ui.dex;
    var owned = save.dex || {};
    var total = DATA.cards.length, got = Object.keys(owned).filter(function (k) { return DATA.cardByUid[k]; }).length;
    var h = '';
    if (!embed) h += '<div class="page-head"><h1>📚 도감</h1><div class="page-sub">1982~2026 KBO 시즌 카드 수집 현황</div></div>';
    h += '<div class="dex-stats"><div class="dex-cell"><small>수집 카드</small><b>' + fmtInt(got) + '</b></div><div class="dex-cell"><small>전체 카드</small><b>' + fmtInt(total) + '</b></div><div class="dex-cell"><small>수집률</small><b>' + (total ? Math.round(got / total * 100) : 0) + '%</b></div></div>';
    h += '<div class="gauge mb8"><span class="gauge-fill" style="width:' + (total ? got / total * 100 : 0) + '%"></span></div>';

    // type chips
    h += '<div class="chip-row"><button type="button" class="chip' + (f.type === 'all' ? ' on' : '') + '" data-act="dex-type" data-v="all">전체</button>';
    TYPE_ORDER.forEach(function (t) {
      var all = DATA.byType[t] || []; var have = all.filter(function (c) { return owned[c.uid]; }).length;
      h += '<button type="button" class="chip ct-' + t + (f.type === t ? ' on' : '') + '" data-act="dex-type" data-v="' + t + '">' + CARD_TYPES[t].name + ' ' + fmtInt(have) + '/' + fmtInt(all.length) + '</button>';
    });
    h += '</div>';
    // v1.2.1 — 성급 필터 (전체 · ★1 · ★2 · ★3 · ★4 · ★5)
    h += '<div class="chip-row" aria-label="성급 필터"><button type="button" class="chip' + (f.star === 'all' ? ' on' : '') + '" data-act="dex-star" data-v="all">전체</button>';
    for (var stf = 1; stf <= 5; stf++) {
      h += '<button type="button" class="chip' + (String(f.star) === String(stf) ? ' on' : '') + '" data-act="dex-star" data-v="' + stf + '">★' + stf + '</button>';
    }
    h += '</div>';
    // team chips
    h += '<div class="chip-row"><button type="button" class="chip' + (f.team === 'all' ? ' on' : '') + '" data-act="dex-team" data-v="all">전체 구단</button>';
    DATA.teams.forEach(function (t) {
      var all = DATA.cards.filter(function (c) { return c.teamId === t.id; }); var have = all.filter(function (c) { return owned[c.uid]; }).length;
      h += '<button type="button" class="chip' + (f.team === t.id ? ' on' : '') + '" data-act="dex-team" data-v="' + t.id + '">' + esc(t.short) + ' ' + fmtInt(have) + '/' + fmtInt(all.length) + '</button>';
    });
    h += '</div>';
    // year select
    h += '<div class="row mb8"><span class="hint">연도</span><select class="text-input" style="padding:8px 10px;font-size:13px" id="dexYearSel" data-act="dex-year">';
    h += '<option value="all"' + (f.year === 'all' ? ' selected' : '') + '>전체 연도 (1982~2026)</option>';
    DATA.years.forEach(function (y) {
      h += '<option value="' + y + '"' + (String(f.year) === String(y) ? ' selected' : '') + '>' + y + ' 시즌 (' + DATA.cards.filter(function (c) { return c.year === y && (f.type === 'all' || c.cardType === f.type) && (f.team === 'all' || c.teamId === f.team) && (f.star === 'all' || c.star === Number(f.star)); }).length + '종)</option>';
    });
    h += '</select></div>';

    var list = DATA.cards.filter(function (c) {
      if (f.type !== 'all' && c.cardType !== f.type) return false;
      if (f.team !== 'all' && c.teamId !== f.team) return false;
      if (f.year !== 'all' && String(c.year) !== String(f.year)) return false;
      if (f.star !== 'all' && c.star !== Number(f.star)) return false;
      return true;
    });
    var lim = f.limit || 120;
    var haveN = list.filter(function (c) { return owned[c.uid]; }).length;
    h += '<div class="list-meta"><span>수집: ' + fmtInt(haveN) + ' / ' + fmtInt(list.length) + ' · 표시 ' + fmtInt(Math.min(lim, list.length)) + '종</span><span>보유 = 컬러 · 미보유 = 잠금</span></div>';
    if (!list.length) return h + '<div class="empty">조건에 맞는 카드가 없습니다.</div>';
    h += '<div class="card-grid">';
    list.slice(0, lim).forEach(function (c) { h += dataCardHtml(c, !owned[c.uid], ''); });
    h += '</div>';
    if (list.length > lim) h += '<div class="btn-row"><button type="button" class="btn btn-outline btn-block" data-act="dex-more">더 보기 (+120종 · 남은 ' + fmtInt(list.length - lim) + '종)</button></div>';
    else if (list.length > 120) h += '<div class="hint center mt10">전체 ' + fmtInt(list.length) + '종 표시 완료</div>';
    return h;
  }

  function showDexCard(uid) {
    var d = DATA.cardByUid[uid]; if (!d) return;
    var have = !!(save.dex && save.dex[uid]);
    var spec = CARD_TYPES[d.cardType];
    var keys = d.role === 'P' ? P_KEYS : B_KEYS;
    var liveMult = d.cardType === 'live' ? STAR_COEF[clamp(d.star, 1, 5) - 1] : 1;   // 라이브는 성급별 고정 능력치
    var stats = '<div class="stat-grid">';
    keys.forEach(function (k) {
      var sv = d.cardType === 'live' ? r1((d.stats[k] || 0) * liveMult) : (d.stats[k] || 0);
      stats += '<div class="stat-row"><span class="sl">' + STAT_NAME[k] + '</span><span class="sv' + statTierCls(sv) + '">' + sv + '</span>' + statBarHtml(sv) + statTierTag(sv) + '</div>';
    });
    stats += '</div>';
    var body = '<div class="cd-top"><div class="cd-card">' + dataCardHtml(d, false, '') + '</div><div class="cd-info">'
      + '<div class="cd-name">' + esc(d.name) + '</div>'
      + '<div class="cd-meta">' + d.year + ' · ' + esc(teamShort(d.teamId)) + ' · ' + d.pos + ' (' + POS_NAME[d.pos] + ') · ' + spec.name + ' ' + stars(d.star) + '</div>'
      + '<div class="cd-meta">기본 OVR <b style="color:var(--gold)">' + d.ovr + '</b>' + (d.cardType === 'impact' ? ' · 임팩트 ×1.04' : d.cardType === 'live' ? ' · ★' + d.star + ' 고정 (능력치 ×' + STAR_COEF[clamp(d.star, 1, 5) - 1].toFixed(2) + ' · 훈련·강화로 성장)' : '') + '</div>'
      + '<div class="cd-desc">' + esc(d.desc || '') + '</div>'
      + '<div class="cd-meta" style="margin-top:6px">' + (have ? '<span class="ok">✔ 수집 완료 — 보유 중</span>' : '<span class="dim">🔒 아직 수집하지 못한 카드</span>') + ' · 사진: ' + ({ season: '해당 시즌 사진', action: '다른 시즌 활동 사진', 'action-real': '실제 활동 사진 (Wikimedia Commons)', legend: 'KBO 공식 레전드 40 포스터', fallback: '이미지 없음(스타일 폴백)' }[d.photoType] || d.photoType) + (d.photoFallback ? ' (실패 시 KBO 공식 사진으로 자동 대체)' : '') + (d.photoNote ? ' — ' + esc(d.photoNote) : '') + '</div>'
      + '</div></div>' + stats;
    if (have) {
      var instances = save.roster.filter(function (c) { return c.card === uid; });
      body += '<div class="notice ok">보유 ' + instances.length + '장 · 고정 ★' + d.star + '</div>';
    }
    openModal({ title: '📚 도감 · ' + d.name, body: body });
  }

  /* ------------------------------------------------------------------
     23. 상점 / 출석 / 미션 / 국가대표 페이지
     ------------------------------------------------------------------ */
  function viewShop() {
    var sub = (ui.shop && ui.shop.sub) || 'normal';
    var h = '<div class="page-head"><h1>🛒 상점</h1><div class="page-sub">' + (sub === 'special' ? '레전드 코인으로 아이템 · 재료를 구매하세요 (카드 팩 없음!)' : '포인트 · 자금으로 아이템을 구매하세요') + '</div></div>';
    h += '<div class="subtabs">'
      + '<button type="button" class="subtab' + (sub === 'normal' ? ' on' : '') + '" data-act="shop-sub" data-v="normal">🛒 일반 상점</button>'
      + '<button type="button" class="subtab' + (sub === 'special' ? ' on' : '') + '" data-act="shop-sub" data-v="special">🪙 특별 상점</button>'
      + '</div>';
    if (sub === 'special') return h + specialShopBody();
    var att = attendStatus();
    h += '<div class="event-banner mb8" data-act="page" data-page="attend"><span class="eb-ico">📅</span><div class="eb-main"><div class="eb-title">7일 출석체크</div><div class="eb-sub">' + (att.can ? '오늘 출석 가능! Day ' + att.day + ' 보상 받기' : '오늘 출석 완료 · 연속 ' + att.streak + '일') + '</div></div><span>→</span></div>';
    h += '<div class="event-banner mb8" data-act="page" data-page="special"><span class="eb-ico">🎖</span><div class="eb-main"><div class="eb-title">특별 소집 — 국가대표 · 골든글러브 · 올스타</div><div class="eb-sub">기본 카드 + 재화 + 재료 카드(+배지) → 국가대표 · 골든글러브 · 올스타 ★5</div></div><span>→</span></div>';
    h += '<div class="event-banner mb8" data-act="page" data-page="missions"><span class="eb-ico">🏆</span><div class="eb-main"><div class="eb-title">업적 — 경험 · 플레이 · 달성</div><div class="eb-sub">' + (achClaimableCount() > 0 ? '받을 수 있는 보상 ' + achClaimableCount() + '개!' : '3탭 업적과 보상 확인하기') + '</div></div><span>→</span></div>';

    h += '<div class="panel"><div class="sec-head"><h2>🛒 아이템</h2><span class="sec-sub">P ' + fmtInt(save.res.pt) + ' · ' + fmtWon(save.res.cash) + '</span></div><div class="shop-list">';
    SHOP_ITEMS.forEach(function (it) {
      var price = it.price.pt ? ('P ' + fmtInt(it.price.pt)) : fmtWon(it.price.cash);
      var can = (!it.price.pt || save.res.pt >= it.price.pt) && (!it.price.cash || save.res.cash >= it.price.cash);
      h += '<div class="shop-item"><span class="si-ico">' + it.ico + '</span><div class="si-main"><div class="si-name">' + it.name + '</div><div class="si-desc">' + it.desc + '</div><div class="si-price">' + price + '</div></div>'
        + '<button type="button" class="btn btn-primary btn-sm" data-act="shop-buy" data-id="' + it.id + '"' + (can ? '' : ' disabled') + '>구매</button></div>';
    });
    h += '</div></div>';
    return h;
  }

  /* v1.2.3 — 특별 상점 (레전드 코인 상점): 아이템·재료만! 골든글러브/올스타 카드 팩 없음! */
  function specialShopBody() {
    var h = '<div class="notice sp-coin-bar">🪙 보유 레전드 코인 <b>' + fmtInt(save.res.lc) + '</b> · 🎁 랜덤박스 <b>' + fmtInt(save.res.lbox) + '</b> · 🥇 골든 배지 <b>' + fmtInt(save.res.gbadge) + '</b> · ⭐ 올스타 배지 <b>' + fmtInt(save.res.abadge) + '</b></div>';
    h += '<div class="hint mb8">레전드 코인은 이벤트 <b>우승 레전드 승부</b> 승리로 모을 수 있습니다. <b>골든글러브 · 올스타 카드 팩은 판매하지 않습니다</b> — 카드는 <b>특별 소집</b>으로만 획득하세요!</div>';
    h += '<div class="panel"><div class="sec-head"><h2>🪙 특별 상점</h2><span class="sec-sub">레전드 코인 전용</span></div><div class="shop-list">';
    SP_SHOP_ITEMS.forEach(function (it) {
      var can = (save.res.lc || 0) >= it.price.lc;
      h += '<div class="shop-item special"><span class="si-ico">' + it.ico + '</span><div class="si-main"><div class="si-name">' + it.name + '</div><div class="si-desc">' + it.desc + '</div><div class="si-price">🪙 레전드 코인 ' + fmtInt(it.price.lc) + '</div></div>'
        + '<button type="button" class="btn btn-gold btn-sm" data-act="spshop-buy" data-id="' + it.id + '"' + (can ? '' : ' disabled') + '>구매</button></div>';
    });
    h += '</div></div>';
    if (save.res.lbox > 0) h += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="lbox-open">🎁 랜덤박스 ' + fmtInt(save.res.lbox) + '개 열기</button></div>';
    return h;
  }
  function viewSpecialShop() {
    return '<div class="page-head"><h1>🛒 특별 상점</h1><div class="page-sub">레전드 코인으로 아이템 · 재료를 구매하세요</div></div>' + specialShopBody();
  }

  function pageAttendHtml() {
    var st = attendStatus();
    var a = save.attend;
    var h = '<div class="panel"><div class="sec-head"><h2>📅 7일 출석체크</h2><span class="sec-sub">연속 ' + (a.streak || 0) + '일</span></div>'
      + '<div class="attend-grid">';
    ATTEND_REWARDS.forEach(function (rw, i) {
      var day = i + 1;
      var done = (a.day > i) || (a.last === todayStr() && a.day === day);
      var isToday = st.can && st.day === day;
      var label = rw.pt ? ('P ' + fmtInt(rw.pt)) : rw.tc ? ('🎴 ×' + rw.tc) : rw.hc ? ('⚒ ×' + rw.hc) : ('🎟 ×' + rw.tk);
      h += '<div class="attend-day' + (done ? ' done' : '') + (isToday ? ' today' : '') + '"><span class="ad-ico">' + (done ? '✅' : isToday ? '🎁' : '📅') + '</span><b>Day ' + day + '</b>' + label + '</div>';
    });
    h += '</div><div class="btn-row"><button type="button" class="btn btn-primary btn-lg btn-block" data-act="attend"' + (st.can ? '' : ' disabled') + '>' + (st.can ? '📅 오늘 출석하기 (Day ' + st.day + ')' : '오늘 출석 완료!') + '</button></div>'
      + '<div class="hint">하루 1회 출석 · 7일 완주 후 다음 날 Day1부터 다시 시작합니다.</div></div>';
    return h;
  }
  /* v1.2.3 — 업적 3탭 (경험 · 플레이 · 달성) */
  function pageMissionsHtml() {
    var tab = (ui.ach && ui.ach.tab) || 'exp';
    var claimedN = 0, total = ACH_DEFS.length;
    for (var i = 0; i < ACH_DEFS.length; i++) if (achIsClaimed(ACH_DEFS[i])) claimedN++;
    var h = '<div class="panel"><div class="sec-head"><h2>🏆 업적</h2><span class="sec-sub">' + esc(save.manager) + ' 감독 · 달성 ' + claimedN + ' / ' + total + '</span></div>'
      + '<div class="hint">진짜 업적을 <b>경험 · 플레이 · 달성</b> 3탭으로 나눴습니다. 진행도 바를 채우고 <b>[받기]</b>로 보상을 받으세요. 받을 수 있는 보상 <b>' + achClaimableCount() + '</b>개!</div></div>';
    h += '<div class="subtabs ach-tabs">';
    ACH_TABS.forEach(function (t) {
      var list = ACH_DEFS.filter(function (a) { return a.tab === t.id; });
      var ready = list.filter(function (a) { return !achIsClaimed(a) && achDone(a); }).length;
      h += '<button type="button" class="subtab' + (tab === t.id ? ' on' : '') + '" data-act="ach-tab" data-v="' + t.id + '">' + t.ico + ' ' + t.name + (ready ? ' <span class="ach-dot">' + ready + '</span>' : '') + '</button>';
    });
    h += '</div>';
    var list = ACH_DEFS.filter(function (a) { return a.tab === tab; });
    var tabInfo = ACH_TABS.filter(function (t) { return t.id === tab; })[0] || ACH_TABS[0];
    h += '<div class="panel"><div class="sec-head"><h2>' + tabInfo.ico + ' ' + tabInfo.name + ' 업적</h2><span class="sec-sub">' + tabInfo.desc + ' · ' + list.length + '개</span></div><div class="mission-list">';
    list.forEach(function (a) {
      var curRaw = a.cur() || 0, cur = Math.min(a.target, curRaw);
      var done = cur >= a.target, claimed = achIsClaimed(a);
      var pct = clamp(cur / a.target * 100, 0, 100);
      h += '<div class="mission ach-item' + (done ? ' done' : '') + (claimed ? ' claimed' : '') + '"><span class="m-ico">' + a.ico + '</span>'
        + '<div class="m-main"><div class="m-name">' + esc(a.name) + '</div><div class="m-reward">보상: ' + rewardText(a.reward) + '</div>'
        + '<div class="ach-prog-row"><div class="gauge ach-gauge"><span class="gauge-fill' + (done ? ' full' : '') + '" style="width:' + pct + '%"></span></div><span class="ach-prog">' + fmtInt(cur) + ' / ' + fmtInt(a.target) + '</span></div></div>'
        + (claimed ? '<span class="pill">완료</span>' : (done ? '<button type="button" class="btn btn-primary btn-sm" data-act="ach-claim" data-id="' + a.id + '">받기</button>' : '<span class="pill dim">진행 중</span>'))
        + '</div>';
    });
    h += '</div></div>';
    return h;
  }

  /* v1.2.3 — 특별 소집 허브 (국가대표 · 골든글러브 · 올스타 3탭) */
  function nationalCandidateCount() { return callCandidateNames('national').length; }
  function pageSpecialHtml() {
    var tab = (ui.call && ui.call.tab) || 'national';
    if (CALL_KINDS.indexOf(tab) < 0) tab = 'national';
    var h = '<div class="panel"><div class="sec-head"><h2>🎖 특별 소집</h2><span class="sec-sub">국가대표 · 골든글러브 · 올스타</span></div>'
      + '<div class="hint">기본 카드 + 재화 + 재료 카드(+배지 아이템)로 <b>특별 카드 ★5</b>를 소집합니다. 소집하면 기본 카드가 대상 카드로 변신합니다. (기본 카드의 성장 정보는 초기화됩니다)</div></div>';
    h += '<div class="subtabs call-tabs">';
    CALL_KINDS.forEach(function (k) {
      var inf = CALL_COST[k], n = callCandidateNames(k).length;
      h += '<button type="button" class="subtab' + (tab === k ? ' on' : '') + '" data-act="call-tab" data-v="' + k + '">' + inf.ico + ' ' + inf.label + ' 소집 <small>' + n + '</small></button>';
    });
    h += '</div>';
    var c = CALL_COST[tab];
    var badgeTxt = c.badge ? (' · ' + c.badgeName + ' 보유 <b>' + fmtInt(save.res[c.badge] || 0) + '</b>개 (선택: 재료 카드 1장 면제)') : '';
    h += '<div class="panel"><div class="sec-head"><h2>' + c.ico + ' ' + c.label + ' 소집</h2><span class="sec-sub">비용: P ' + fmtInt(c.pt) + ' · ' + fmtWon(c.cash) + ' · 재료 카드 ' + c.mats + '장' + (c.badge ? ' + 선택 ' + c.badgeName : '') + '</span></div>'
      + '<div class="hint">보유: P <b>' + fmtInt(save.res.pt) + '</b> · ' + fmtWon(save.res.cash) + ' · 재료 카드 <b>' + Math.max(0, save.roster.length - 1) + '</b>장' + badgeTxt + '</div></div>';
    var names = callCandidateNames(tab);
    if (!names.length) {
      var empties = {
        national: '국가대표 이력이 있는 선수의 카드가 선수단에 없습니다.<br>2000 시드니·2008 베이징·2009 WBC·2015 프리미어12·2022 항저우·2024 프리미어12 대표 선수의 카드를 보유하면 소집할 수 있습니다.',
        gg: '골든글러브 수상 이력이 있는 선수의 카드가 선수단에 없습니다.<br>골든글러브 수상 선수의 카드를 보유하면 소집할 수 있습니다.',
        allstar: '올스타전 MVP 이력이 있는 선수의 카드가 선수단에 없습니다.<br>올스타 선수의 카드를 보유하면 소집할 수 있습니다.'
      };
      return h + '<div class="empty">' + empties[tab] + '</div>';
    }
    var map = callMapOf(tab);
    h += '<div class="panel"><div class="sec-head"><h2>소집 가능 선수</h2><span class="sec-sub">' + names.length + '명</span></div><div class="slot-list">';
    names.forEach(function (nm) {
      var cards = save.roster.filter(function (c) { return srcOf(c).name === nm; });
      var targets = map[nm];
      h += '<div class="shop-item"><span class="si-ico">' + c.ico + '</span><div class="si-main"><div class="si-name">' + esc(nm) + ' <small class="dim">(' + cards.length + '장 보유)</small></div><div class="si-desc">→ ' + targets.map(function (n) { return n.year + ' ' + esc(n.desc || (c.label + ' 카드')); }).join(' / ') + '</div></div>'
        + '<button type="button" class="btn btn-gold btn-sm" data-act="call-open" data-kind="' + tab + '" data-name="' + esc(nm) + '">소집</button></div>';
    });
    h += '</div></div>';
    return h;
  }

  function openSpecialModal(kind, name) {
    var map = callMapOf(kind);
    var cards = save.roster.filter(function (c) { return srcOf(c).name === name; });
    var targets = map[name] || [];
    if (!cards.length || !targets.length) { toast('소집 정보가 없습니다.'); return; }
    window.__callSt = { kind: kind, baseUid: cards[0].uid, targetUid: targets[0].uid, mats: [], useBadge: false };
    window.__callFresh = true;
    renderSpecialModal();
  }
  function renderSpecialModal() {
    var st = window.__callSt; if (!st) return;
    var kind = st.kind, cost = CALL_COST[kind];
    if (!cost) { closeModal(); return; }
    var base = findCard(st.baseUid);
    if (!base) { closeModal(); return; }
    var name = srcOf(base).name;
    var cards = save.roster.filter(function (c) { return srcOf(c).name === name; });
    var targets = callMapOf(kind)[name] || [];
    var badgeOn = !!(st.useBadge && cost.badge && (save.res[cost.badge] || 0) > 0);
    var needMats = Math.max(0, cost.mats - (badgeOn ? 1 : 0));
    var body = '<div class="hint mb8">기본 카드 1장 + 재료 카드 ' + needMats + '장 + P ' + fmtInt(cost.pt) + ' + ' + fmtWon(cost.cash) + (badgeOn ? ' + ' + cost.badgeName + ' 1개' : '') + ' → ' + cost.label + ' ★5 카드 변신</div>';
    body += '<div class="cd-body"><b>① 기본 카드</b><div class="card-grid" style="margin-top:6px">';
    cards.forEach(function (c) {
      var on = c.uid === st.baseUid;
      body += '<div style="' + (on ? 'outline:2px solid var(--gold);outline-offset:2px;border-radius:13px' : '') + '">' + cardHtml(c, 'big').replace('data-act="card"', 'data-act="call-base"') + '</div>';
    });
    body += '</div><div class="hint">선택: ' + esc(srcOf(base).year) + ' ' + esc(name) + '</div></div>';
    body += '<div class="cd-body"><b>② ' + cost.label + ' 카드 선택</b><div class="card-grid" style="margin-top:6px">';
    targets.forEach(function (n) {
      body += '<div style="' + (st.targetUid === n.uid ? 'outline:2px solid var(--gold);outline-offset:2px;border-radius:13px' : '') + '">' + dataCardHtml(n, false, '').replace('data-act="dexcard"', 'data-act="call-target"') + '</div>';
    });
    var tgt = DATA.cardByUid[st.targetUid] || targets[0];
    body += '</div><div class="hint">선택: ' + esc(tgt.year) + ' ' + esc(tgt.desc || (cost.label + ' 카드')) + '</div></div>';
    if (cost.badge) {
      var haveB = save.res[cost.badge] || 0;
      body += '<div class="cd-body"><b>선택 아이템 — ' + cost.badgeName + '</b><div class="btn-row">'
        + '<button type="button" class="btn ' + (badgeOn ? 'btn-gold' : 'btn-outline') + '" data-act="call-badge"' + (haveB < 1 && !badgeOn ? ' disabled' : '') + '>' + (badgeOn ? '✓ ' + cost.badgeName + ' 사용 중 (재료 -1장)' : cost.badgeName + ' 사용 (보유 ' + haveB + '개 · 재료 -1장)') + '</button></div>'
        + '<div class="hint">' + cost.badgeName + '는 특별 상점(레전드 코인)이나 랜덤박스에서 얻습니다.</div></div>';
    }
    body += '<div class="cd-body"><b>③ 재료 카드 선택 (' + Math.min(st.mats.length, needMats) + ' / ' + needMats + ')</b>';
    if (needMats === 0) body += '<div class="notice ok mt6">' + (badgeOn ? cost.badgeName + ' 사용으로 재료 카드가 필요 없습니다!' : '재료 카드가 필요 없습니다.') + '</div>';
    else {
      body += '<div class="card-grid" style="margin-top:6px">';
      var pool = save.roster.filter(function (c) { return c.uid !== st.baseUid; }).sort(function (a, b) { return cardOvr(a) - cardOvr(b); }).slice(0, 30);
      pool.forEach(function (c) {
        var on = st.mats.indexOf(c.uid) >= 0;
        body += '<div style="' + (on ? 'outline:2px solid var(--gold);outline-offset:2px;border-radius:13px;opacity:.85' : '') + '">' + cardHtml(c, 'mini').replace('data-act="card"', 'data-act="call-mat"') + '</div>';
      });
      body += '</div><div class="hint">낮은 OVR 순 30장 표시 · 중복 카드나 불필요한 카드를 재료로!</div>';
    }
    body += '</div>';
    body += '<div class="modal-foot"><button type="button" class="btn btn-gold" data-act="call-confirm">' + cost.ico + ' ' + cost.label + ' 소집하기</button></div>';
    var title = cost.ico + ' ' + cost.label + ' 소집 — ' + name;
    if (window.__callFresh) { window.__callFresh = false; openModal({ title: title, body: body }); }
    else updateModal(title, body);
  }

  function pageHelpHtml() {
    return '<div class="panel"><div class="sec-head"><h2>❓ KBO경영 - 더 레전드 도움말</h2></div>'
      + '<div class="patch-item">• <b>카드 6종</b>: 라이브(<b>★1~★5 각각 별도 카드</b>, ×1.00 · 성급 고정 · 승급 없음) · 임팩트(★4, ×1.04) — <b>모든 시즌·모든 선수 798명</b>에게 라이브 5장 + 임팩트 1장씩! · 시그니처(★5, ×1.08) · 골든글러브(★5, ×1.05) · 올스타(★5, ×1.05 · 강화 완전 보호) · 국가대표(★5, ×1.07) — 특수 카드는 자격 선수만. <b>총 5,344장</b> (라이브 3,990 · 임팩트 798 · 시그니처 106 · 골든글러브 353 · 올스타 20 · 국가대표 77).</div>'
      + '<div class="patch-item">• <b>하단 탭 5개</b>: 선수관리 · 라인업 · 홈 · 상점 · 관리. <b>스카우트</b>와 <b>리그</b>는 홈의 버튼으로 여는 전용 페이지이며 ← 홈 버튼으로 돌아옵니다.</div>'
      + '<div class="patch-item">• <b>관리</b>: 도감 · 패치노트 · 설정/도움말 · <b>특별 소집</b> 바로가기.</div>'
      + '<div class="patch-item">• <b>스카우트</b>: 라이브(전 시즌 3,990종 · ★1 40% · ★2 25% · ★3 18% · ★4 11% · ★5 6% 확률로 성급을 먼저 뽑고 그 성급 카드!) · 시즌 무작위(2026 제외 3,035종 · 같은 성급 확률) · 임팩트(798종 · ★4 확정) <b>3종</b>. 10회 뽑기 10% 할인, 스카우트권은 시즌 무작위 1회 무료. 골든글러브·올스타·국가대표는 스카우트가 아니라 <b>특별 소집</b>으로만!</div>'
      + '<div class="patch-item">• <b>성장</b>: 훈련(훈련카드 + 포인트) → 강화(+1~+10, 강화카드) → 한계 돌파(같은 선수 카드 또는 돌파권). 성급은 카드에 고정 — <b>승급 없음</b>!</div>'
      + '<div class="patch-item">• <b>도감</b>: 종류 · 구단 · 연도 · <b>성급(전체 · ★1~★5)</b> 필터와 120장씩 더 보기 페이징. 라이브 카드는 정확한 단일 성급(예: ★3)으로 표시!</div>'
      + '<div class="patch-item">• <b>라인업</b>: 타자 9명(1~9번 · C/1B/2B/3B/SS/LF/CF/RF/DH) + 선발 5명 + 불펜·마무리 2명. 같은 구단(전신 포함) 카드 2장 이상 → <b>세트덱</b> 포인트 합산!</div>'
      + '<div class="patch-item">• <b>리그</b>: 루키 3리그 → 아마추어 → 세미프로 → 익스트림 → 프로 → 마스터 → 그랜드마스터 → 월드챔피언십 (24단계). 아마추어 이상은 4강·결승 포스트시즌.</div>'
      + '<div class="patch-item">• <b>경기 관전</b>: 경기 시작 → 스플래시 → 탑다운 야구장 생중계(관전 전용). KBO 중계 스타일 스코어보드 · 이닝 라인스코어 · B/S/O 표시등 · 주자 다이아몬드 · 투수/타자 매치업 · 구속 배지 · 임팩트 배너 · 최근 중계 3줄 로그. 1x/2x/4x 배속, 결과 바로보기 가능.</div>'
      + '<div class="patch-item">• <b>특별 소집 (3탭)</b>: 🇰🇷 국가대표(기본 카드 + P 20,000 + ₩1,000만 + 재료 2장) · 🥇 골든글러브(골든글러브 수상 선수의 기본 카드 + P 15,000 + ₩800만 + 재료 2장 + 선택 골든 배지) · ⭐ 올스타(올스타 선수의 기본 카드 + P 12,000 + ₩600만 + 재료 1장 + 선택 올스타 배지) → 각 ★5. 배지 아이템을 넣으면 재료 카드 1장을 면제합니다. <b>골든글러브·올스타 카드 팩은 없습니다.</b></div>'
      + '<div class="patch-item">• <b>업적 (3탭)</b>: <b>경험</b>(첫 취임·첫 승리·첫 훈련·첫 강화·첫 스카우트·첫 임팩트 영입·첫 특별 소집·첫 우승 레전드 승부 도전 등) · <b>플레이</b>(누적 경기·승리·훈련·강화·스카우트·우승 레전드 승부 승리) · <b>달성</b>(도감 50/150/500/1,000장 · 리그 승격 · 리그 우승 1/3/5회 · 평균 OVR 60/70/80/90). 진행도 바 + [받기] 보상!</div>'
      + '<div class="patch-item">• <b>이벤트 — 우승 레전드 승부 ' + EVENT_PERIOD_TEXT + '</b>: 10단계 난이도(매우쉬움 OVR 40 → 쉬움 50 → 보통 60 → 약간어려움 70 → 어려움 80 → 매우어려움 90 → 마스터3 100 → 마스터2 110 → 마스터1 120 → 월드마스터 130). 상대는 실제 KBO 한국시리즈 우승팀(2018 SK · 2019 두산 · 2020 NC · 2021 KT · 2022 SSG · 2023 LG · 2024 KIA · 2025 LG · 2016 두산 · 2017 KIA) 라인업. 승리 시 <b>레전드 코인</b> + <b>랜덤박스</b>, 패배 시 약 30% 위로 코인.</div>'
      + '<div class="patch-item">• <b>특별 상점 (레전드 코인 상점)</b>: 상점 → <b>특별 상점</b> 서브탭 또는 이벤트 안에서 입장. 훈련 카드 묶음 · 강화 카드 묶음 · 돌파권 · 스카우트권 · 포인트 주머니 · 자금 가방 · 랜덤박스 · 골든 배지 · 올스타 배지를 레전드 코인으로 구매합니다.</div>'
      + '<div class="patch-item">• <b>저장</b>: 이 기기 브라우저(localStorage 키 <code>kbo_legend_save_v1</code>)에 자동 저장됩니다. 관리 → 설정/도움말에서 초기화할 수 있습니다.</div>'
      + '<div class="patch-item">• <b>데이터 출처</b>: KBO 공식 기록(koreabaseball.com) · 레전드 40 · 골든글러브 · 올스타전 MVP · 국가대표 명단. 시즌 사진은 KBO CDN 공식 선수 이미지.</div>'
      + '</div>';
  }

  /* ------------------------------------------------------------------
     24. 경기 시작 → 로딩 전환 → 라이브 관전
     ------------------------------------------------------------------ */
  var pendingGame = null;   // { sim, ctx }

  function startMatchFlow() {
    var lg = save.league;
    var ng = nextMyGame();
    if (!ng) { toast('진행할 경기가 없습니다.'); return; }
    var sim = simulateGame(ng.homeId, ng.awayId);
    var ctx = { mode: ng.mode, round: ng.round, stage: ng.stage, series: ng.series, seriesIndex: ng.seriesIndex, gameNo: ng.gameNo };
    pendingGame = { sim: sim, ctx: ctx };
    // 경기장 준비 전환 오버레이 (splash.jpg) ~1.2s
    var ml = byId('matchLoading');
    byId('mlTitle').textContent = '경기장 준비 중...';
    byId('mlMatch').textContent = sim.awayName + ' vs ' + sim.homeName + (ng.mode === 'post' ? ' · ' + (ng.stage === 'sf' ? '4강' : '결승') + ' ' + ng.gameNo + '차전' : ' · 정규리그 ' + (lg.round + 1) + '라운드');
    ml.hidden = false; ml.classList.remove('is-hidden'); ml.setAttribute('aria-hidden', 'false');
    setTimeout(function () {
      ml.classList.add('is-hidden');
      setTimeout(function () { ml.hidden = true; }, 460);
      Live.open(sim, ctx);
    }, 1200);
  }

  function finishMatchFlow(sim, ctx) {
    if (ctx && ctx.mode === 'pot') {
      var pr = recordPotResult(sim, ctx);
      showPotResultModal(sim, ctx, pr);
      return;
    }
    if (ctx && ctx.mode === 'event') {
      var ev = recordEventResult(sim, ctx);
      showEventResultModal(sim, ctx, ev);
      return;
    }
    if (ctx.mode === 'post') {
      commitPostseasonGame(sim, ctx);
      var lg = save.league;
      // 포스트시즌 진행(내 팀 탈락/승리 후 나머지 자동)
      advancePostseason();
      if (!lg.postseason.champion) { try { nextPostseasonGame(); } catch (e) {} }
    } else {
      commitRegularGame(sim);
    }
    // 보상
    var win = sim.winnerId === save.teamId;
    var rw = { pt: win ? 1500 + save.league.rank * 200 : 600 + save.league.rank * 80, cash: win ? 1000000 : 400000, tc: win ? 1 : 0 };
    applyReward(rw);
    saveGame();
    showResultModal(sim, rw);
  }

  function linescoreHtml(sim) {
    var inns = Math.max(sim.lines.home.length, sim.lines.away.length);
    var h = '<table class="box-tbl"><thead><tr><th style="text-align:left">팀</th>';
    for (var i = 0; i < inns; i++) h += '<th>' + (i + 1) + '</th>';
    h += '<th>R</th><th>H</th><th>E</th></tr></thead><tbody>';
    ['away', 'home'].forEach(function (side) {
      var ls = sim.lines[side]; var bx = sim.box[side];
      h += '<tr><td class="bname">' + esc(side === 'away' ? (sim.awayName || teamShort(sim.awayId)) : (sim.homeName || teamShort(sim.homeId))) + '</td>';
      for (i = 0; i < inns; i++) h += '<td>' + (i < ls.length ? ls[i] : (side === 'home' && i >= ls.length ? 'X' : '')) + '</td>';
      h += '<td><b>' + (side === 'away' ? sim.as : sim.hs) + '</b></td><td>' + bx.hits + '</td><td>' + bx.errs + '</td></tr>';
    });
    h += '</tbody></table>';
    return h;
  }

  function boxHtml(sim) {
    var h = '';
    ['away', 'home'].forEach(function (side) {
      var bx = sim.box[side]; var id = side === 'away' ? sim.awayId : sim.homeId;
      var nm = side === 'away' ? (sim.awayName || teamShort(id)) : (sim.homeName || teamShort(id));
      h += '<div class="box-sec-title">⚾ ' + esc(nm) + ' 타자</div><table class="box-tbl"><thead><tr><th>타순</th><th style="text-align:left">선수</th><th>포지션</th><th>AB</th><th>R</th><th>H</th><th>HR</th><th>RBI</th><th>BB</th><th>SO</th></tr></thead><tbody>';
      bx.batters.forEach(function (b) {
        if (!b.ab && !b.bb) return;
        var isMvp = sim.mvp && sim.mvp.name === b.name && sim.mvp.side === bx.name;
        h += '<tr class="' + (isMvp ? 'mvp' : '') + '"><td>' + (b.order || (b.idx + 1)) + '번</td><td class="bname">' + esc(b.name) + (isMvp ? ' ⭐' : '') + '</td><td>' + b.pos + '</td><td>' + b.ab + '</td><td>' + b.r + '</td><td>' + b.h + '</td><td>' + b.hr + '</td><td>' + b.rbi + '</td><td>' + b.bb + '</td><td>' + b.so + '</td></tr>';
      });
      h += '</tbody></table>';
      h += '<div class="box-sec-title">🔥 ' + esc(nm) + ' 투수</div><table class="box-tbl"><thead><tr><th style="text-align:left">선수</th><th>IP</th><th>H</th><th>R</th><th>ER</th><th>BB</th><th>SO</th></tr></thead><tbody>';
      bx.pitchers.forEach(function (p) {
        if (!p.ip) return;
        h += '<tr><td class="bname">' + esc(p.name) + '</td><td>' + ipStr(p.ip) + '</td><td>' + p.h + '</td><td>' + p.r + '</td><td>' + p.er + '</td><td>' + p.bb + '</td><td>' + p.so + '</td></tr>';
      });
      h += '</tbody></table>';
    });
    return h;
  }
  function ipStr(ip) {
    var outs = Math.round(ip * 3);
    var whole = Math.floor(outs / 3), rem = outs % 3;
    return whole + (rem ? ' ' + rem + '/3' : '');
  }

  function showResultModal(sim, rw) {
    var lg = save.league;
    var mySide = sim.homeId === save.teamId ? 'home' : 'away';
    var win = sim.winnerId === save.teamId, draw = sim.draw;
    // v1.2.2 — 승패 하이라이트는 '내 팀 승리 여부'가 아니라 양 팀 점수로 판정 (원정 승리 시 진 팀(홈)이 골드가 되던 버그 수정)
    var homeWL = winLoseCls(sim.hs, sim.as), awayWL = winLoseCls(sim.as, sim.hs);
    var label = ctxLabelOf(sim, win, draw);
    var h = '<div class="result-hero"><div class="rh-label">' + label + '</div>'
      + '<div class="rh-score"><span class="rh-' + homeWL + '">' + esc(teamShort(sim.homeId)) + ' ' + sim.hs + '</span><small>:</small><span class="rh-' + awayWL + '">' + sim.as + ' ' + esc(teamShort(sim.awayId)) + '</span></div>'
      + '<div class="rh-teams">' + esc(sim.homeFull) + ' vs ' + esc(sim.awayFull) + ' · ' + sim.plays.length + '개 플레이</div></div>';
    if (sim.mvp) {
      h += '<div class="mvp-banner"><span class="mvp-ico">🏅</span><div>경기 MVP — <b>' + esc(sim.mvp.name) + '</b> (' + esc(sim.mvp.side) + ') · ' + esc(sim.mvp.line) + '</div></div>';
    }
    h += linescoreHtml(sim);
    if (rw) h += '<div class="notice ok">경기 보상: <b>' + rewardText(rw) + '</b></div>';
    if (lg.finished && lg.awards) {
      var aw = lg.awards; var champT = teamOf(lg.champion);
      h += '<div class="notice ' + (aw.isChamp ? 'ok' : '') + '">🏁 시즌 종료 — 챔피언 <b>' + esc(champT ? champT.name : '') + '</b> · 시즌 보상: ' + rewardText(aw.reward) + (aw.rankedUp ? ' · <b>' + RANKS[aw.nextRank].name + ' 승격!</b>' : '') + '</div>';
      h += '<div class="btn-row"><button type="button" class="btn btn-primary btn-block" data-act="new-season-modal">🔄 새 시즌 시작</button></div>';
    }
    h += '<details class="mt10"><summary style="cursor:pointer;font-weight:800;font-size:13px">📋 전체 박스스코어 보기</summary>' + boxHtml(sim) + '</details>';
    h += '<div class="modal-foot"><button type="button" class="btn btn-primary" data-act="modal-close">확인</button></div>';
    openModal({ title: (win ? '🎉 승리!' : draw ? '🤝 무승부' : '😢 패배') + ' — ' + sim.homeName + ' ' + sim.hs + ' : ' + sim.as + ' ' + sim.awayName, body: h });
    render();
  }
  function ctxLabelOf(sim, win, draw) {
    var lg = save.league;
    if (lg.postseason && lg.postseason.stage && !lg.finished) {
      var s = null;
      if (lg.postseason.stage === 'final') s = lg.postseason.final;
      return '🏆 ' + (lg.postseason.stage === 'sf' ? '4강' : '결승') + ' · 정규리그 ' + RANKS[lg.rank].name;
    }
    return '⚾ ' + RANKS[lg.rank].name + ' · 정규리그 ' + Math.min(lg.round, lg.total) + '/' + lg.total + '라운드';
  }

  /* ------------------------------------------------------------------
     25. 라이브 경기장 (탑다운 캔버스 관전)
     ------------------------------------------------------------------ */
  var Live = (function () {
    var canvas, ctx, W = 720, H = 560;
    var sim = null, ctxInfo = null;
    var plays = [], idx = 0, speed = 1;
    var state = { inn: 1, half: 'T', outs: 0, b: 0, s: 0, bases: [false, false, false], away: 0, home: 0, hits: { away: 0, home: 0 } };
    var anim = { active: false, t0: 0, dur: 1100, play: null, parts: [], started: false };
    var raf = 0, running = false, gapUntil = 0, finished = false;
    var logs = [];   // 최근 중계 로그 (최신이 앞)
    var GEOM = {};
    var BASE_POS = { '1': [462, 392], '2': [360, 292], '3': [258, 392], 'H': [360, 498], 'B': [396, 492], 'X': [492, 430] };
    var MOUND = [360, 392];

    function geomInit() {
      GEOM.home = [360, 498];
      GEOM.fenceR = 452;
      GEOM.foulL = [34, 172]; GEOM.foulR = [686, 172];
      GEOM.fielder = {
        P: [360, 392], C: [360, 524], '1B': [452, 380], '2B': [410, 310], '3B': [268, 380], SS: [310, 310],
        LF: [140, 225], CF: [360, 118], RF: [580, 225]
      };
    }
    geomInit();

    function open(simData, ctxData) {
      sim = simData; ctxInfo = ctxData;
      plays = sim.plays || []; idx = 0; speed = 1; finished = false; logs = [];
      state = { inn: 1, half: 'T', outs: 0, b: 0, s: 0, bases: [false, false, false], away: 0, home: 0, hits: { away: 0, home: 0 } };
      anim = { active: false, t0: 0, dur: 1100, play: null, parts: [] };
      gapUntil = 0;
      var lv = byId('liveView');
      lv.hidden = false; lv.classList.remove('hr-shake'); lv.setAttribute('aria-hidden', 'false');
      canvas = byId('liveCanvas'); ctx = canvas.getContext('2d');
      var sp = byId('liveSpeed').querySelectorAll('.spd');
      for (var i = 0; i < sp.length; i++) sp[i].classList.toggle('on', sp[i].getAttribute('data-speed') === '1');
      var bEl = byId('liveBanner'); if (bEl) { bEl.innerHTML = ''; bEl.className = 'live-banner'; }
      var ieEl = byId('liveInningEnd'); if (ieEl) { ieEl.innerHTML = ''; ieEl.className = 'live-inning-end'; }
      var pvEl = byId('livePitch'); if (pvEl) { pvEl.innerHTML = ''; pvEl.className = 'live-pitch'; }
      logs = ['🔔 플레이볼! ' + sim.awayName + ' vs ' + sim.homeName + ' — 경기 시작!'];
      renderTicker();
      renderScoreboard(null);
      running = true;
      var last = performance.now();
      function loop(ts) {
        if (!running) return;
        var dt = Math.min(64, ts - last); last = ts;
        step(ts);
        draw(ts);
        raf = requestAnimationFrame(loop);
      }
      raf = requestAnimationFrame(loop);
      // 첫 플레이 시작
      nextPlay(performance.now() + 500);
    }

    function close() {
      running = false; cancelAnimationFrame(raf);
      var lv = byId('liveView'); lv.hidden = true; lv.setAttribute('aria-hidden', 'true');
    }

    function setSpeed(s) {
      speed = s;
      var sp = byId('liveSpeed').querySelectorAll('.spd');
      for (var i = 0; i < sp.length; i++) sp[i].classList.toggle('on', Number(sp[i].getAttribute('data-speed')) === s);
    }

    function nextPlay(now) {
      if (idx >= plays.length) { endGame(); return; }
      var p = plays[idx];
      anim.play = p; anim.active = true; anim.t0 = now; anim.started = false;
      anim.dur = playDuration(p);
      anim.parts = [];
      // BSO 표시
      state.b = p.b; state.s = p.s; state.outs = p.outs;
      state.bases = (p.bases || [false, false, false]).slice();
      state.away = p.away; state.home = p.home;
      idx++;
      // 최근 중계 로그 (3줄) + 하이라이트 배너 + 스코어보드
      logs.unshift(p.text);
      if (logs.length > 12) logs.length = 12;
      renderTicker();
      renderScoreboard(p);
      showBanner(p);
    }
    function playDuration(p) {
      if (p.type === 'HR') return 1150;
      if (p.type === 'H2' || p.type === 'H3') return 860;
      if (p.type === 'H1' || p.type === 'ERR') return 780;
      if (p.type === 'K' || p.type === 'BB' || p.type === 'HBP') return 520;
      return 560;
    }

    function step(ts) {
      if (finished) return;
      if (anim.active) {
        var p = anim.play;
        // HR 파티클 발생
        if (!anim.started && (p.type === 'H2' || p.type === 'H3' || p.type === 'HR')) {
          anim.started = true;
          if (p.type === 'HR' && anim.dur > 0) {
            for (var i = 0; i < 28; i++) anim.parts.push({ x: 360 + (Math.random() - .5) * 80, y: 60 + Math.random() * 40, vx: (Math.random() - .5) * 3, vy: -1 - Math.random() * 2.5, life: 1, col: ['#ffd45c', '#ff8a3d', '#fff', '#ff5d6c'][Math.floor(Math.random() * 4)] });
          }
        }
        // 파티클 업데이트
        for (var k = anim.parts.length - 1; k >= 0; k--) {
          var pt = anim.parts[k]; pt.x += pt.vx; pt.y += pt.vy; pt.vy += 0.06; pt.life -= 0.012; if (pt.life <= 0) anim.parts.splice(k, 1);
        }
        if ((ts - anim.t0) * speed >= anim.dur) {
          anim.active = false;
          // 점수 반영 & 다음 플레이
          if (idx < plays.length) gapUntil = ts + Math.max(90, 240 / speed);
          else endGame();
        }
      } else if (!finished && ts >= gapUntil && gapUntil > 0) {
        gapUntil = 0;
        nextPlay(ts);
      }
    }

    function endGame() {
      if (finished) return;
      finished = true;
      var lastP = plays.length ? plays[plays.length - 1] : null;
      logs.unshift('🏁 경기 종료! ' + sim.awayName + ' ' + sim.as + ' : ' + sim.hs + ' ' + sim.homeName);
      renderTicker();
      renderScoreboard(lastP);
      var ic = byId('liveInningEnd'); if (ic) { ic.innerHTML = '<b>경기 종료</b>'; ic.className = 'live-inning-end show'; }
      var myCtx = ctxInfo, mySim = sim;
      setTimeout(function () {
        close();
        finishMatchFlow(mySim, myCtx);
        pendingGame = null;
      }, 700 / speed);
    }

    function skip() {
      if (finished) return;
      finished = true;
      close();
      var myCtx = ctxInfo, mySim = sim;
      finishMatchFlow(mySim, myCtx);
      pendingGame = null;
    }

    /* ---- 그리기 ---- */
    function draw(ts) {
      if (!ctx) return;
      var c = ctx;
      c.clearRect(0, 0, W, H);
      drawSky(c);
      drawField(c);
      // 현재 애니메이션 progress
      var p = anim.play;
      var t = 0;
      if (anim.active && p) t = clamp(((ts - anim.t0) * speed) / anim.dur, 0, 1);
      drawPlayersAndBall(c, p, t, anim.active);
      drawParts(c);
      drawVignette(c);
    }

    function drawSky(c) {
      var g = c.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, '#081326'); g.addColorStop(0.55, '#0a1c2c'); g.addColorStop(1, '#0c1a12');
      c.fillStyle = g; c.fillRect(0, 0, W, H);
      // 경기장 조명 (밤 경기)
      var spots = [[70, 46], [650, 46], [24, 300], [696, 300]];
      spots.forEach(function (s) {
        var rg = c.createRadialGradient(s[0], s[1], 4, s[0], s[1], 230);
        rg.addColorStop(0, 'rgba(255, 240, 190, .5)'); rg.addColorStop(0.25, 'rgba(255, 230, 150, .12)'); rg.addColorStop(1, 'rgba(255, 230, 150, 0)');
        c.fillStyle = rg; c.beginPath(); c.arc(s[0], s[1], 230, 0, Math.PI * 2); c.fill();
        c.fillStyle = '#ffe9a8'; c.beginPath(); c.arc(s[0], s[1], 4.5, 0, Math.PI * 2); c.fill();
        c.strokeStyle = 'rgba(255,255,255,.25)'; c.lineWidth = 2; c.beginPath(); c.moveTo(s[0], s[1] + 4); c.lineTo(s[0], s[1] + 26); c.stroke();
      });
    }

    function drawField(c) {
      var home = GEOM.home, R = GEOM.fenceR;
      // 외야 잔디 (부채꼴)
      c.save();
      c.beginPath(); c.moveTo(home[0], home[1]);
      c.arc(home[0], home[1], R, Math.PI * 1.25, Math.PI * 1.75, false);
      c.closePath(); c.clip();
      // 잔디 줄무늬
      c.fillStyle = '#14432a'; c.fillRect(0, 0, W, H);
      c.fillStyle = '#1a5334';
      for (var i = 0; i < 16; i++) {
        var rr = 60 + i * 30;
        c.beginPath(); c.arc(home[0], home[1], rr + 15, Math.PI * 1.2, Math.PI * 1.8, false);
        c.arc(home[0], home[1], rr, Math.PI * 1.8, Math.PI * 1.2, true);
        c.closePath(); c.fill();
      }
      // 담장
      c.strokeStyle = '#2b3c55'; c.lineWidth = 14;
      c.beginPath(); c.arc(home[0], home[1], R + 4, Math.PI * 1.25, Math.PI * 1.75, false); c.stroke();
      c.strokeStyle = '#5d7ba6'; c.lineWidth = 2;
      c.beginPath(); c.arc(home[0], home[1], R + 11, Math.PI * 1.25, Math.PI * 1.75, false); c.stroke();
      c.restore();
      // 펜스 광고판 색 포인트
      c.save();
      c.strokeStyle = 'rgba(255, 184, 61, .5)'; c.lineWidth = 3; c.setLineDash([14, 18]);
      c.beginPath(); c.arc(home[0], home[1], R + 4, Math.PI * 1.28, Math.PI * 1.72, false); c.stroke();
      c.restore();

      // 파울 라인
      c.strokeStyle = 'rgba(255,255,255,.85)'; c.lineWidth = 2.5;
      c.beginPath(); c.moveTo(home[0], home[1]); c.lineTo(GEOM.foulL[0], GEOM.foulL[1]); c.stroke();
      c.beginPath(); c.moveTo(home[0], home[1]); c.lineTo(GEOM.foulR[0], GEOM.foulR[1]); c.stroke();

      // 내야 흙 (다이아몬드)
      c.save();
      c.translate(360, 397);
      c.rotate(Math.PI / 4);
      c.fillStyle = '#8a6038';
      roundRect(c, -152, -152, 304, 304, 26); c.fill();
      c.fillStyle = '#77512e';
      roundRect(c, -132, -132, 264, 264, 22); c.fill();
      c.fillStyle = '#1d5a36';
      roundRect(c, -88, -88, 176, 176, 16); c.fill();
      c.restore();

      // 마운드
      c.fillStyle = '#8a6038'; c.beginPath(); c.arc(MOUND[0], MOUND[1], 26, 0, Math.PI * 2); c.fill();
      c.fillStyle = '#a87a4a'; c.beginPath(); c.arc(MOUND[0], MOUND[1], 21, 0, Math.PI * 2); c.fill();
      c.strokeStyle = 'rgba(255,255,255,.8)'; c.lineWidth = 2; c.beginPath(); c.moveTo(MOUND[0] - 8, MOUND[1] + 2); c.lineTo(MOUND[0] + 8, MOUND[1] + 2); c.stroke();

      // 홈플레이트 주변 흙
      c.fillStyle = '#8a6038'; c.beginPath(); c.arc(home[0], home[1], 34, 0, Math.PI * 2); c.fill();
      c.fillStyle = '#a87a4a'; c.beginPath(); c.arc(home[0], home[1], 26, 0, Math.PI * 2); c.fill();

      // 베이스
      drawBase(c, 462, 392); drawBase(c, 360, 292); drawBase(c, 258, 392);
      // 홈 플레이트
      c.fillStyle = '#fff'; c.beginPath(); c.moveTo(352, 498); c.lineTo(368, 498); c.lineTo(372, 506); c.lineTo(360, 514); c.lineTo(348, 506); c.closePath(); c.fill();

      // 덕아웃 글로우
      [['#2f6bff', 44, 540], ['#ff8a2a', 676, 540]].forEach(function (d) {
        var rg = c.createRadialGradient(d[1], d[2], 2, d[1], d[2], 90);
        rg.addColorStop(0, d[0] + 'aa'); rg.addColorStop(1, d[0] + '00');
        c.fillStyle = rg; c.beginPath(); c.arc(d[1], d[2], 90, 0, Math.PI * 2); c.fill();
      });
      // 덕아웃 박스
      c.fillStyle = 'rgba(10, 16, 28, .85)'; roundRect(c, 16, 514, 110, 34, 6); c.fill(); roundRect(c, 594, 514, 110, 34, 6); c.fill();
      c.fillStyle = 'rgba(255,255,255,.08)'; roundRect(c, 20, 518, 102, 8, 4); c.fill(); roundRect(c, 598, 518, 102, 8, 4); c.fill();
    }
    function roundRect(c, x, y, w, h, r) {
      c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
    }
    function drawBase(c, x, y) {
      c.save(); c.translate(x, y); c.rotate(Math.PI / 4);
      c.fillStyle = '#fff'; c.fillRect(-7, -7, 14, 14);
      c.strokeStyle = 'rgba(0,0,0,.35)'; c.lineWidth = 1; c.strokeRect(-7, -7, 14, 14);
      c.restore();
    }

    function teamCol(id) { return teamColor(id) || '#ffb83d'; }
    function drawMarker(c, x, y, col, label, isBatter) {
      c.save();
      c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = 6;
      c.fillStyle = col; c.beginPath(); c.arc(x, y, isBatter ? 9 : 8.5, 0, Math.PI * 2); c.fill();
      c.shadowBlur = 0;
      c.strokeStyle = 'rgba(255,255,255,.9)'; c.lineWidth = 2; c.beginPath(); c.arc(x, y, 8.5, 0, Math.PI * 2); c.stroke();
      c.fillStyle = '#fff'; c.font = 'bold 8.5px Pretendard, sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
      c.fillText(label, x, y + 0.5);
      c.restore();
    }

    // v1.2.2 — 캔버스 이름표: 앞 두 글자 자르기 없이 전체 이름 표시 · 4~5+글자는 글자 크기 자동 축소
    function drawNameTag(c, x, y, name) {
      if (!name) return;
      var txt = String(name);
      var size = txt.length <= 3 ? 13 : txt.length === 4 ? 11.5 : txt.length === 5 ? 10.5 : 9.5;
      c.save();
      c.font = 'bold ' + size + 'px Pretendard, sans-serif';
      c.textAlign = 'center'; c.textBaseline = 'middle';
      var tw = (c.measureText ? c.measureText(txt).width : 0) || txt.length * size * 0.9;
      var w = tw + 10, hh = size + 6;
      var bx = Math.max(2, Math.min(W - w - 2, x - w / 2)), by = y;
      c.fillStyle = 'rgba(4, 8, 16, .82)';
      roundRect(c, bx, by, w, hh, 5); c.fill();
      c.strokeStyle = 'rgba(255, 255, 255, .4)'; c.lineWidth = 1; roundRect(c, bx, by, w, hh, 5); c.stroke();
      c.fillStyle = '#fff';
      c.fillText(txt, bx + w / 2, by + hh / 2 + 0.5);
      c.restore();
    }

    function lerp(a, b, t) { return a + (b - a) * clamp(t, 0, 1); }
    function ease(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }

    function drawPlayersAndBall(c, p, t, active) {
      // 투수 팀 / 타자 팀
      var battingSide = state.half;  // 'T' = away bats, 'B' = home bats
      if (p) { battingSide = p.half; }
      var defId = battingSide === 'T' ? sim.homeId : sim.awayId;
      var offId = battingSide === 'T' ? sim.awayId : sim.homeId;
      var defCol = teamCol(defId), offCol = teamCol(offId);
      var FD = GEOM.fielder;
      // 야수 위치 (공 타구에 따라 이동)
      var hp = hitTarget(p);
      var ballPos = null;
      var phase1 = 0.32, phase2 = 0.46, phase3 = 0.86;

      // 필더 이동 목표
      function fpos(key) {
        var base = FD[key].slice();
        if (!p || !hp) return base;
        var tgt = hp.target;
        var followKeys = hp.fielders || [];
        if (followKeys.indexOf(key) >= 0) {
          var tt = ease(clamp((t - 0.42) / 0.30, 0, 1));
          base[0] = lerp(base[0], tgt[0], tt * 0.92); base[1] = lerp(base[1], tgt[1], tt * 0.92);
        }
        return base;
      }

      // 필더들 그리기
      ['LF', 'CF', 'RF', '3B', 'SS', '2B', '1B'].forEach(function (k) {
        var pos = fpos(k);
        drawMarker(c, pos[0], pos[1], defCol, k === '3B' ? '5' : k === 'SS' ? '6' : k === '2B' ? '4' : k === '1B' ? '3' : k, false);
      });
      // 투수
      var P = fpos('P');
      // 투구 애니메이션: 공이 마운드 → 홈
      var arm = 0;
      if (active && p && t < phase1) {
        var pt = t / phase1;
        arm = Math.sin(pt * Math.PI);
      }
      drawMarker(c, P[0], P[1] + arm * 4, defCol, '1', false);
      // 포수
      var C = FD.C;
      drawMarker(c, C[0], C[1], defCol, '2', false);
      // 타자
      var batPos = BASE_POS['B'];
      var swing = 0;
      if (active && p && t >= phase1 && t < phase2 + 0.08) swing = Math.sin(clamp((t - phase1) / 0.12, 0, 1) * Math.PI);
      drawMarker(c, batPos[0] - swing * 6, batPos[1], offCol, '타', true);
      if (p) drawNameTag(c, batPos[0], batPos[1] + 13, p.batter);   // v1.2.2 — 타자 전체 이름
      if (swing > 0.05) {
        c.save(); c.strokeStyle = 'rgba(255,255,255,' + (0.8 * swing) + ')'; c.lineWidth = 3;
        c.beginPath(); c.arc(batPos[0] + 10, batPos[1] - 4, 20, -0.9, 0.9); c.stroke(); c.restore();
      }

      // 주자들 (애니메이션)
      var runners = [];
      var prevNm = nameBases(idx - 1), curNm = nameBases(idx);   // v1.2.2 — 주자 전체 이름표용
      if (p && p.moves && p.moves.length) {
        var froms = {};
        p.moves.forEach(function (m) { froms[m.from] = m; });
        ['1', '2', '3'].forEach(function (b) {
          if (froms[b]) {
            var m = froms[b];
            var a = BASE_POS[b], z = BASE_POS[m.to === 'H' ? 'H' : m.to];
            var tt = ease(clamp((t - 0.44) / 0.42, 0, 1));
            var rnm = prevNm[Number(b) - 1] || '';
            if (m.to === 'H' && tt >= 1) { runners.push({ x: 360, y: 540, done: true, name: rnm }); return; }
            if (m.to === 'X') { var tt2 = ease(clamp((t - 0.44) / 0.35, 0, 1)); runners.push({ x: lerp(a[0], BASE_POS.X[0], tt2), y: lerp(a[1], BASE_POS.X[1], tt2), done: false, name: rnm }); return; }
            runners.push({ x: lerp(a[0], z[0], tt), y: lerp(a[1], z[1], tt) + (m.to === 'H' ? tt * 30 : 0), done: false, name: rnm });
          } else if (!p.bases || true) {
            // 이전 상태에서 이 베이스에 있던 주자(안 움직임)
            var prevHas = pPrevBases(p)[b];
            if (prevHas) runners.push({ x: BASE_POS[b][0], y: BASE_POS[b][1], done: false, name: prevNm[Number(b) - 1] || '' });
          }
        });
        // 타자 주자
        var bm = froms['B'];
        if (bm) {
          var a0 = BASE_POS['B'], z0 = BASE_POS[bm.to === 'H' ? 'H' : bm.to];
          var tt3 = ease(clamp((t - 0.44) / 0.42, 0, 1));
          if (bm.to === 'H' && tt3 >= 1) { runners.push({ x: 360, y: 540, done: true, name: p.batter || '' }); }
          else runners.push({ x: lerp(a0[0], z0[0], tt3), y: lerp(a0[1], z0[1], tt3), done: false, name: p.batter || '' });
        }
      } else {
        // 정적 주자
        (state.bases || []).forEach(function (on, i) {
          if (on) runners.push({ x: BASE_POS[String(i + 1)][0], y: BASE_POS[String(i + 1)][1], done: false, name: curNm[i] || '' });
        });
      }
      runners.forEach(function (r) { if (!r.done) { drawMarker(c, r.x, r.y, offCol, '주', false); drawNameTag(c, r.x, r.y + 12, r.name); } });

      // 공
      if (active && p) {
        if (t < phase1) {
          var pt2 = t / phase1;
          ballPos = [lerp(P[0], 360, pt2), lerp(P[1] - 6, 498, pt2) - Math.sin(pt2 * Math.PI) * 16];
          drawBall(c, ballPos[0], ballPos[1], 4);
        } else if (t < phase2) {
          // 타격 순간 플래시
          if (hp) { c.save(); c.fillStyle = 'rgba(255,255,255,' + (1 - (t - phase1) / (phase2 - phase1)) + ')'; c.beginPath(); c.arc(390, 492, 14, 0, Math.PI * 2); c.fill(); c.restore(); }
        } else if (hp && t < 0.98) {
          var tt4 = clamp((t - phase2) / (phase3 - phase2), 0, 1);
          var from = [388, 488], to = hp.target;
          var bx = lerp(from[0], to[0], tt4), by = lerp(from[1], to[1], tt4);
          if (hp.kind === 'HR') {
            // 홈런 아크: 펜스 밖으로
            by -= Math.sin(tt4 * Math.PI) * 90;
            if (tt4 > 0.85) { c.save(); c.globalAlpha = 1 - (tt4 - 0.85) / 0.15; }
            drawBall(c, bx, by, 5);
            if (tt4 > 0.85) c.restore();
            // 홈런 불꽃 텍스트
            c.save(); c.font = 'bold 26px Pretendard, sans-serif'; c.textAlign = 'center';
            c.fillStyle = 'rgba(255, 210, 90, ' + (1 - tt4 * 0.7) + ')'; c.shadowColor = '#ff7a1f'; c.shadowBlur = 16;
            c.fillText('HOME RUN!', 360, 70 + Math.sin(tt4 * 10) * 2); c.restore();
          } else {
            if (hp.kind === 'OUT') by -= Math.sin(tt4 * Math.PI) * 45;
            drawBall(c, bx, by, 4);
            // 송구 라인 (필더 → 베이스) — 타구 처리 후
            if (tt4 > 0.75) {
              c.save(); c.strokeStyle = 'rgba(255,255,255,.55)'; c.lineWidth = 2; c.setLineDash([4, 4]);
              c.beginPath(); c.moveTo(to[0], to[1]); c.lineTo(to[0] + (360 - to[0]) * 0.25, to[1] + (398 - to[1]) * 0.25); c.stroke(); c.restore();
            }
          }
        }
      }
    }
    function pPrevBases(p) {
      // p.bases는 플레이 이후 상태 → 이전 상태는 moves를 참고해 역산 (근사)
      var prev = [false, false, false];
      var movedFrom = {};
      (p.moves || []).forEach(function (m) { movedFrom[m.from] = m; });
      ['1', '2', '3'].forEach(function (b, i) {
        if (movedFrom[b]) prev[i] = true;
        else if (p.bases && p.bases[i] && !(p.moves || []).some(function (m) { return m.to === b; })) prev[i] = true;
      });
      return prev;
    }
    function hitTarget(p) {
      if (!p) return null;
      if (p.type === 'K' || p.type === 'BB' || p.type === 'HBP') return null;
      var k = (p.type === 'HR') ? 'HR' : p.type === 'H2' ? 'H2' : p.type === 'H3' ? 'H3' : p.type === 'OUT' ? 'OUT' : 'H1';
      // 타구 방향 랜덤(플레이 번호 시드)
      var seed = (p.n * 9301 + 49297) % 233280 / 233280;
      var ang = (seed - 0.5) * 1.5; // 좌우 각도
      var dist = k === 'HR' ? 470 : k === 'H2' ? 400 : k === 'H3' ? 430 : k === 'OUT' ? 280 : (200 + seed * 120);
      var cx = 360 + Math.sin(ang) * dist;
      var cy = 498 - Math.cos(ang) * dist;
      // 타구에 가장 가까운 야수 두 명
      var fd = GEOM.fielder, best = [], arr = ['LF', 'CF', 'RF', '3B', 'SS', '2B', '1B', 'P'];
      arr.forEach(function (key) { var dx = fd[key][0] - cx, dy = fd[key][1] - cy; best.push({ key: key, d: dx * dx + dy * dy }); });
      best.sort(function (a, b) { return a.d - b.d; });
      return { kind: k, target: [cx, cy], fielders: [best[0].key, best[1].key] };
    }
    function drawBall(c, x, y, r) {
      c.save(); c.shadowColor = '#fff'; c.shadowBlur = 10; c.fillStyle = '#fff';
      c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
      c.strokeStyle = '#d33'; c.lineWidth = 1; c.beginPath(); c.arc(x, y, r - 1, 0.6, 2.2); c.stroke(); c.restore();
    }
    function drawParts(c) {
      anim.parts.forEach(function (pt) {
        c.save(); c.globalAlpha = clamp(pt.life, 0, 1); c.fillStyle = pt.col;
        c.beginPath(); c.arc(pt.x, pt.y, 3, 0, Math.PI * 2); c.fill(); c.restore();
      });
    }
    function drawVignette(c) {
      var g = c.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 0.85);
      g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,.55)');
      c.fillStyle = g; c.fillRect(0, 0, W, H);
    }

    /* ---- 방송형 스코어보드 / 중계 연출 (v1.2.0) ---- */
    function hashStr(s) { s = String(s || ''); var h = 0; for (var i = 0; i < s.length; i++) h = ((h << 5) - h + s.charCodeAt(i)) | 0; return Math.abs(h); }
    function pitchesInPlay(p) { return 2 + ((p.n * 7 + (p.type === 'K' ? 3 : 0)) % 5); }
    function pitchSpeedOf(p) { return 138 + (hashStr((p.pitcher || 'P') + '#' + p.n) % 20); }

    function bannerFor(p) {
      if (!p) return null;
      var txt = p.text || '', runs = p.runs || 0;
      if (p.type === 'HR') return { t: '홈런!', cls: 'bn-hr', big: true };
      if (p.type === 'H3') return { t: '3루타!', cls: 'bn-hit', big: true };
      if (p.type === 'H2') return { t: '2루타!', cls: 'bn-hit', big: true };
      if (p.type === 'H1') return runs > 0 ? { t: '적시타!', cls: 'bn-rbi', big: true } : { t: '안타!', cls: 'bn-hit', big: false };
      if (p.type === 'K') return { t: '삼진!', cls: 'bn-k', big: false };
      if (txt.indexOf('병살타') >= 0) return { t: '병살타!', cls: 'bn-dp', big: true };
      if (txt.indexOf('희생플라이') >= 0) return { t: '희생플라이!', cls: 'bn-hit', big: false };
      if (p.type === 'BB') return { t: '볼넷!', cls: 'bn-bb', big: false };
      if (p.type === 'HBP') return { t: '몸에 맞는 공!', cls: 'bn-bb', big: false };
      if (p.type === 'ERR') return { t: '실책 출루!', cls: 'bn-err', big: false };
      return { t: '아웃!', cls: 'bn-out', big: false };
    }

    function showBanner(p) {
      var el = byId('liveBanner');
      var bn = bannerFor(p);
      if (el) {
        if (!bn) { el.innerHTML = ''; el.className = 'live-banner'; }
        else {
          el.innerHTML = '<span class="bn-text">' + bn.t + '</span>' + (p.batter ? '<span class="bn-sub">' + (p.batterOrder ? p.batterOrder + '번 · ' : '') + esc(p.batter) + '</span>' : '');
          el.className = 'live-banner show ' + bn.cls + (bn.big ? ' bn-big' : '');
          void el.offsetWidth;
          el.classList.add('bn-anim');
        }
      }
      var ie = byId('liveInningEnd');
      if (ie) {
        if (p && p.outs >= 3) {
          ie.innerHTML = '<b>' + p.inn + '회 ' + (p.half === 'T' ? '초' : '말') + '</b> · 이닝 종료!';
          ie.className = 'live-inning-end show';
        } else { ie.innerHTML = ''; ie.className = 'live-inning-end'; }
      }
      var lv = byId('liveView'), fl = byId('liveFlash');
      if (p && bn && (bn.cls === 'bn-hr' || bn.cls === 'bn-rbi' || bn.cls === 'bn-hit')) {
        if (fl) { fl.classList.remove('flash-on'); void fl.offsetWidth; fl.classList.add('flash-on'); setTimeout(function () { fl.classList.remove('flash-on'); }, 420); }
        if (p.type === 'HR' && lv) { lv.classList.remove('hr-shake'); void lv.offsetWidth; lv.classList.add('hr-shake'); setTimeout(function () { lv.classList.remove('hr-shake'); }, 620); }
      }
      var pv = byId('livePitch');
      if (pv) {
        if (p && p.pitcher) {
          var spd = pitchSpeedOf(p);
          pv.innerHTML = '<span class="pv-ico">⚾</span><b>' + spd + '</b><small>km/h</small>';
          pv.className = 'live-pitch show' + (spd >= 150 ? ' pv-hot' : '');
        } else { pv.innerHTML = ''; pv.className = 'live-pitch'; }
      }
    }

    function renderTicker() {
      var el = byId('liveTicker'); if (!el) return;
      var h = '<div class="tk-head"><span class="tk-live"><i></i>LIVE 중계</span></div><div class="tk-lines">';
      for (var i = 0; i < Math.min(3, logs.length); i++) {
        h += '<div class="tk-line' + (i === 0 ? ' new' : '') + '"><span class="tk-num">' + (i === 0 ? '●' : '○') + '</span><span class="tk-text">' + esc(logs[i]) + '</span></div>';
      }
      h += '</div>';
      el.innerHTML = h;
    }

    function liveLines(shownN) {
      var away = [], home = [], maxInn = 1;
      for (var i = 0; i < shownN; i++) {
        var pl = plays[i]; if (!pl) continue;
        var inn = pl.inn; if (inn > maxInn) maxInn = inn;
        while (away.length < inn) away.push(0);
        while (home.length < inn) home.push(0);
        if (pl.half === 'T') away[inn - 1] += (pl.runs || 0);
        else home[inn - 1] += (pl.runs || 0);
      }
      return { away: away, home: home, maxInn: maxInn };
    }

    function nameBases(shownN) {
      var cur = ['', '', ''];
      for (var i = 0; i < shownN; i++) {
        var pl = plays[i]; if (!pl) continue;
        var old = cur.slice();
        var mv = pl.moves || [];
        for (var m = 0; m < mv.length; m++) {
          var from = mv[m].from, to = mv[m].to;
          var nm = from === 'B' ? (pl.batter || '') : (old[Number(from) - 1] || '');
          if (to === '1' || to === '2' || to === '3') cur[Number(to) - 1] = nm;
        }
        if (pl.bases) for (var k = 0; k < 3; k++) if (!pl.bases[k]) cur[k] = '';
      }
      return cur;
    }
    // v1.2.2 — 공격 중인 팀은 은은하게(batting), 경기 종료 후에는 이긴 팀만 골드(win) · 진 팀은 뮤트(lose) · 무는 중립(draw)
    function sideWL(side, awayScore, homeScore) {
      return winLoseCls(side === 'away' ? awayScore : homeScore, side === 'away' ? homeScore : awayScore);
    }
    function sideStateCls(side, half, awayScore, homeScore) {
      if (finished) return ' ' + sideWL(side, awayScore, homeScore);
      return (half === 'T' ? 'away' : 'home') === side ? ' batting' : '';
    }

    function renderScoreboard(p) {
      if (!sim) return;
      var shownN = idx;
      var lastP = p || (shownN ? plays[shownN - 1] : null);
      var inn = lastP ? lastP.inn : 1;
      var half = lastP ? lastP.half : 'T';
      var awayScore = lastP ? lastP.away : 0, homeScore = lastP ? lastP.home : 0;
      var ah = lastP ? (lastP.ah || 0) : 0, hh = lastP ? (lastP.hh || 0) : 0;
      var ae = lastP ? (lastP.ae || 0) : 0, he = lastP ? (lastP.he || 0) : 0;

      // ---- 방송 스코어보드 바 ----
      var innBadge = finished
        ? '<span class="bs-final">경기 종료</span>'
        : '<span class="bs-inn"><span class="bs-arrow">' + (half === 'T' ? '▲' : '▼') + '</span><b>' + inn + '회</b></span>';
      byId('liveScoreboard').innerHTML = '<div class="bs-bar">'
        + '<div class="bs-side away' + sideStateCls('away', half, awayScore, homeScore) + '" style="--tcol:' + sim.awayColor + '">'
        + '<span class="bs-cbar"></span>'
        + '<div class="bs-tinfo"><span class="bs-abbr">' + esc(sim.awayName) + '</span><span class="bs-rhe">R ' + awayScore + ' · H ' + ah + ' · E ' + ae + '</span></div>'
        + '<span class="bs-score">' + awayScore + '</span>'
        + '</div>'
        + '<div class="bs-center">' + innBadge + '<span class="bs-tag">KBO 중계</span></div>'
        + '<div class="bs-side home' + sideStateCls('home', half, awayScore, homeScore) + '" style="--tcol:' + sim.homeColor + '">'
        + '<span class="bs-score">' + homeScore + '</span>'
        + '<div class="bs-tinfo right"><span class="bs-abbr">' + esc(sim.homeName) + '</span><span class="bs-rhe">R ' + homeScore + ' · H ' + hh + ' · E ' + he + '</span></div>'
        + '<span class="bs-cbar"></span>'
        + '</div>'
        + '</div>';

      // ---- 1~9회(+연장) 이닝 라인스코어 스트립 ----
      var lines, maxInn;
      if (finished) {
        lines = sim.lines; maxInn = Math.max(lines.away.length, lines.home.length, 9);
      } else {
        var ll = liveLines(shownN); lines = { away: ll.away, home: ll.home }; maxInn = Math.max(ll.maxInn, 9);
      }
      var curInn = finished ? -1 : inn;
      var h = '<div class="ls-wrap"><table class="ls-tbl"><thead><tr><th class="ls-teamh">팀</th>';
      for (var i = 1; i <= maxInn; i++) h += '<th class="' + (i === curInn ? 'cur' : '') + '">' + i + '</th>';
      h += '<th class="ls-rheh">R</th><th class="ls-rheh">H</th><th class="ls-rheh">E</th></tr></thead><tbody>';
      ['away', 'home'].forEach(function (side) {
        var arr = lines[side] || [];
        var totR = side === 'away' ? awayScore : homeScore;
        var totH = side === 'away' ? ah : hh;
        var totE = side === 'away' ? ae : he;
        // v1.2.2 — 종료 후 라인스코어 행도 승리팀만 골드, 진 팀은 뮤트
        var rowWL = finished ? ' ' + sideWL(side, awayScore, homeScore) : '';
        h += '<tr class="ls-' + side + rowWL + '"><td class="ls-teamcell"><i class="ls-dot" style="background:' + (side === 'away' ? sim.awayColor : sim.homeColor) + '"></i>' + esc(side === 'away' ? sim.awayName : sim.homeName) + '</td>';
        for (i = 1; i <= maxInn; i++) {
          var val = '';
          if (i <= arr.length) val = arr[i - 1];
          else if (finished && side === 'home' && i <= (lines.away || []).length) val = 'X';
          else if (!finished && i < curInn) val = 0;
          var isBat = (i === curInn) && ((side === 'away' && half === 'T') || (side === 'home' && half === 'B'));
          h += '<td class="' + (i === curInn ? 'cur' : '') + (isBat ? ' bat' : '') + '">' + val + '</td>';
        }
        h += '<td class="ls-rhecell"><b>' + totR + '</b></td><td class="ls-rhecell">' + totH + '</td><td class="ls-rhecell">' + totE + '</td></tr>';
      });
      h += '</tbody></table></div>';
      byId('liveStrip').innerHTML = h;

      // ---- B / S / O LED ----
      var b = lastP ? lastP.b : 0, s = lastP ? lastP.s : 0, o = lastP ? lastP.outs : 0;
      function led(cls, lab, n, onN) {
        var out = '<div class="bso-led ' + cls + '"><span class="led-lab">' + lab + '</span>';
        for (var k = 0; k < n; k++) out += '<i class="led-dot' + (k < onN ? ' on' : '') + '"></i>';
        return out + '</div>';
      }
      byId('liveBso').innerHTML = led('b', 'B', 3, b) + led('s', 'S', 2, s) + led('o', 'O', 2, Math.min(2, o));

      // ---- 다이아몬드 주자 + 주자 이름 ----
      var bs = lastP ? (lastP.bases || [false, false, false]) : [false, false, false];
      var nmB = nameBases(shownN);
      byId('liveDiamond').innerHTML = '<div class="ld-box">'
        + '<span class="ld-base b2' + (bs[1] ? ' on' : '') + '"></span>'
        + '<span class="ld-base b3' + (bs[2] ? ' on' : '') + '"></span>'
        + '<span class="ld-base b1' + (bs[0] ? ' on' : '') + '"></span>'
        + '<span class="ld-home"></span>'
        + (bs[1] && nmB[1] ? '<span class="ld-nm n2 ' + nameLenCls(nmB[1]) + '">' + esc(nmB[1]) + '</span>' : '')
        + (bs[2] && nmB[2] ? '<span class="ld-nm n3 ' + nameLenCls(nmB[2]) + '">' + esc(nmB[2]) + '</span>' : '')
        + (bs[0] && nmB[0] ? '<span class="ld-nm n1 ' + nameLenCls(nmB[0]) + '">' + esc(nmB[0]) + '</span>' : '')
        + '</div>';

      // ---- 투수 vs 타자 매치업 스트립 ----
      var mu = byId('liveMatchup');
      if (lastP) {
        var batBox = lastP.half === 'T' ? sim.box.away : sim.box.home;
        var pitBox = lastP.half === 'T' ? sim.box.home : sim.box.away;
        var batOvr = 0, pitOvr = 0;
        (batBox.batters || []).forEach(function (x) { if (x.name === lastP.batter) batOvr = x.ovr || 0; });
        (pitBox.pitchers || []).forEach(function (x) { if (x.name === lastP.pitcher) pitOvr = x.ovr || 0; });
        var ab = 0, hitsToday = 0, pc = 0;
        for (i = 0; i < shownN; i++) {
          var q = plays[i]; if (!q) continue;
          if (q.batter === lastP.batter) {
            if (q.type !== 'BB' && q.type !== 'HBP') ab++;
            if (q.type === 'H1' || q.type === 'H2' || q.type === 'H3' || q.type === 'HR') hitsToday++;
          }
          if (q.pitcher === lastP.pitcher) pc += pitchesInPlay(q);
        }
        mu.innerHTML = '<div class="mu-side pit"><div class="mu-line"><span class="mu-tag">투수</span><b class="mu-name ' + nameLenCls(lastP.pitcher || '-') + '">' + esc(lastP.pitcher || '-') + '</b></div><span class="mu-meta">' + pc + '구 · OVR ' + pitOvr + '</span></div>'
          + '<div class="mu-vs">VS</div>'
          + '<div class="mu-side bat"><div class="mu-line"><b class="mu-name ' + nameLenCls(lastP.batter || '-') + '">' + esc(lastP.batter || '-') + '</b><span class="mu-tag">' + (lastP.batterOrder ? lastP.batterOrder + '번 타자' : '타자') + '</span></div><span class="mu-meta">오늘 ' + ab + '타수 ' + hitsToday + '안타 · OVR ' + batOvr + '</span></div>';
      } else {
        var homeP = (sim.box.home.pitchers || [])[0] || {}, awayB = (sim.box.away.batters || [])[0] || {};
        mu.innerHTML = '<div class="mu-side pit"><div class="mu-line"><span class="mu-tag">투수</span><b class="mu-name ' + nameLenCls(homeP.name || '-') + '">' + esc(homeP.name || '-') + '</b></div><span class="mu-meta">0구 · OVR ' + (homeP.ovr || 0) + '</span></div>'
          + '<div class="mu-vs">VS</div>'
          + '<div class="mu-side bat"><div class="mu-line"><b class="mu-name ' + nameLenCls(awayB.name || '-') + '">' + esc(awayB.name || '-') + '</b><span class="mu-tag">' + ((awayB.order || 1) + '번 타자') + '</span></div><span class="mu-meta">오늘 0타수 0안타 · OVR ' + (awayB.ovr || 0) + '</span></div>';
      }
    }
    function sumArr(a) { return a.reduce(function (x, y) { return x + y; }, 0); }
    function sumRange(n) { return 0; }

    return { open: open, close: close, skip: skip, setSpeed: setSpeed, isOpen: function () { return running; }, tick: function (ts) { step(ts); draw(ts); } };
  })();

  /* ------------------------------------------------------------------
     26. 이벤트 위임
     ------------------------------------------------------------------ */
  document.addEventListener('click', function (ev) {
    var t = ev.target.closest ? ev.target.closest('[data-act]') : null;
    if (!t) return;
    var act = t.getAttribute('data-act');
    // 온보딩
    if (act === 'ob-team') { ui.ob.teamId = t.getAttribute('data-team'); ui.ob.rep = null; var inp = byId('obName'); if (inp) ui.ob.manager = inp.value; renderOnboarding(); return; }
    if (act === 'ob-rep') { ui.ob.rep = t.getAttribute('data-uid'); var inp2 = byId('obName'); if (inp2) ui.ob.manager = inp2.value; renderOnboarding(); return; }
    if (act === 'ob-start') {
      var inp3 = byId('obName'); ui.ob.manager = inp3 ? inp3.value.trim() : ui.ob.manager;
      if (ui.ob.manager.length < 2) { toast('감독 이름을 2자 이상 입력하세요.'); return; }
      if (!ui.ob.teamId || !ui.ob.rep) { toast('구단과 팀 대표 은퇴 선수를 선택하세요.'); return; }
      newSave(ui.ob.manager, ui.ob.teamId, ui.ob.rep);
      autoLineup();
      ui.tab = 'home'; render();
      toast('⚾ ' + ui.ob.manager + ' 감독 취임! 선수단이 지급되었습니다.', 2600);
      // 환영 모달
      openModal({ title: '⚾ 감독 취임을 환영합니다!', body: '<div class="hint">' + esc(ui.ob.manager) + ' 감독님, <b>' + esc(teamOf(ui.ob.teamId).name) + '</b>의 지휘봉을 잡으셨습니다!</div><div class="notice ok">팀 대표 은퇴 선수 <b>' + esc(DATA.cardByUid[ui.ob.rep].year + ' ' + DATA.cardByUid[ui.ob.rep].name) + '</b> (★5)와 <b>2026 라이브 ★1 선수단 ' + (DATA.live2026ByTeam[ui.ob.teamId] || []).length + '장</b>이 지급되었습니다.<br>라인업은 자동 편성되어 있습니다.</div><div class="modal-foot"><button type="button" class="btn btn-primary" data-act="modal-close">시작하기</button></div>' });
      return;
    }
    // tabs
    if (act === 'tab') { setTab(t.getAttribute('data-tab')); return; }
    if (act === 'modal-close') { closeModal(); return; }
    if (act === 'open-help') { openPage('help'); return; }
    if (act === 'page-back') { closePage(); return; }
    if (act === 'page') { openPage(t.getAttribute('data-page')); return; }
    if (act === 'open-scout') { openPage('scout'); return; }
    if (act === 'open-coupon') { openCouponModal(); return; }
    // v1.5.0 — 전체 플레이어 랭킹
    if (act === 'open-ranking') { openRankingModal(); return; }
    if (act === 'rank-tab') { setRankTab(t.getAttribute('data-v')); return; }
    if (act === 'rank-sync') { manualRankSync(); return; }
    if (act === 'rank-claim') { claimRankBonus(); return; }
    if (act === 'coupon-redeem') { submitCoupon(); return; }
    if (act === 'open-league') { ui.league.sub = 'play'; openPage('league'); return; }
    // v1.4.0 — 홈 플레이 버튼 → 플레이 모드 선택 모달(리그 경기 / 잠재력 배지)
    if (act === 'open-play') { if (!save) return; openPlayModal(); return; }
    if (act === 'play-league') { if (!save) return; closeModal(); ui.league.sub = 'play'; openPage('league'); return; }
    if (act === 'play-pot-dungeon') { if (!save) return; closeModal(); ui.potDungeon.type = null; openPage('potdungeon'); return; }
    if (act === 'open-event') { openPage('event'); return; }
    if (act === 'open-ach') { openPage('missions'); return; }
    if (act === 'open-attend') { openPage('attend'); return; }
    if (act === 'open-spshop') {
      // 이벤트 페이지에서 특별 상점으로 — 상점 탭의 특별 상점 서브탭으로 이동
      if (ui.page) { ui.page = null; var prs = byId('pageRoot'); if (prs) { prs.hidden = true; prs.innerHTML = ''; } }
      ui.tab = 'shop'; ui.shop.sub = 'special'; render(); return;
    }
    if (act === 'mgmt-sub') { ui.mgmt.sub = t.getAttribute('data-v'); render(); return; }
    if (act === 'reset-save') {
      openModal({ title: '⚠️ 게임 데이터 초기화', body: '<div class="notice warn">저장된 선수단·리그·자원이 모두 삭제되고 처음부터 다시 시작합니다. <b>되돌릴 수 없습니다.</b></div><div class="modal-foot"><button type="button" class="btn btn-outline" data-act="modal-close">취소</button><button type="button" class="btn btn-danger" data-act="reset-confirm">초기화</button></div>' });
      return;
    }
    if (act === 'reset-confirm') { closeModal(); try { localStorage.removeItem(SAVE_KEY); } catch (e) {} location.reload(); return; }
    if (act === 'open-res') { openModal({ title: '💎 보유 재화', body: '<div class="res-grid">'
        + '<div class="res-cell"><small>포인트 (P)</small><b>' + fmtInt(save.res.pt) + '</b><span>훈련 레벨업 · 상점 · 국가대표 소집</span></div>'
        + '<div class="res-cell"><small>자금</small><b>' + fmtWon(save.res.cash) + '</b><span>스카우트 · 국가대표 소집</span></div>'
        + '<div class="res-cell"><small>훈련카드</small><b>' + fmtInt(save.res.tc) + '장</b><span>카드 훈련 경험치</span></div>'
        + '<div class="res-cell"><small>강화카드</small><b>' + fmtInt(save.res.hc) + '장</b><span>강화 성공률 보정</span></div>'
        + '<div class="res-cell"><small>돌파권</small><b>' + fmtInt(save.res.lb) + '장</b><span>한계 돌파 · 훈련 돌파 · 특훈 재료</span></div>'
        + '<div class="res-cell"><small>스카우트권</small><b>' + fmtInt(save.res.tk) + '장</b><span>시즌 무작위 1회 무료</span></div>'
        + '<div class="res-cell"><small>레전드 코인</small><b>' + fmtInt(save.res.lc) + '</b><span>특별 상점 · 우승 레전드 승부 · 특훈 재료</span></div>'
        + '<div class="res-cell"><small>랜덤박스</small><b>' + fmtInt(save.res.lbox) + '개</b><span>열면 랜덤 보상!</span></div>'
        + '<div class="res-cell"><small>골든 배지</small><b>' + fmtInt(save.res.gbadge) + '개</b><span>골든글러브 소집 재료 (카드 1장 면제)</span></div>'
        + '<div class="res-cell"><small>올스타 배지</small><b>' + fmtInt(save.res.abadge) + '개</b><span>올스타 소집 재료 (카드 1장 면제)</span></div>'
        + '</div><div class="modal-foot"><button type="button" class="btn btn-outline" data-act="modal-close">닫기</button></div>' }); return; }

    if (!save) return;   // 이하 로그인(온보딩 완료) 후 동작

    // ---- v1.3.0 선수관리 5칸 성장 허브 ----
    if (act === 'growth-tile') {
      var gm = t.getAttribute('data-mode');
      if (!GROW_MODES[gm]) return;
      ui.roster.mode = gm; ui.roster.view = 'pick'; ui.roster.uid = null;
      ui.roster.role = 'all'; ui.roster.type = 'all'; ui.roster.sort = 'ovr';
      refreshRosterView(); return;
    }
    if (act === 'growth-switch') {
      var gs = t.getAttribute('data-mode');
      if (!GROW_MODES[gs] || !ui.roster.uid) return;
      ui.roster.mode = gs; ui.roster.view = 'grow'; cdState.uid = ui.roster.uid; cdState.enhCards = 1; cdState.matPick = null;
      refreshRosterView(); return;
    }
    if (act === 'roster-back') {
      if (ui.roster.view === 'grow') { ui.roster.view = 'pick'; ui.roster.uid = null; }
      else { ui.roster.view = 'hub'; ui.roster.mode = null; ui.roster.uid = null; }
      refreshRosterView(); return;
    }
    if (act === 'roster-browse') {
      ui.roster.mode = 'browse'; ui.roster.view = 'pick'; ui.roster.uid = null;
      ui.roster.role = 'all'; ui.roster.type = 'all'; ui.roster.sort = 'ovr';
      refreshRosterView(); return;
    }
    if (act === 'rp-role') { ui.roster.role = t.getAttribute('data-v'); refreshRosterView(); return; }
    if (act === 'rp-type') { ui.roster.type = t.getAttribute('data-v'); refreshRosterView(); return; }
    if (act === 'rp-sort') { ui.roster.sort = t.getAttribute('data-v') === 'year' ? 'year' : 'ovr'; refreshRosterView(); return; }
    if (act === 'pick-card') {
      var pu = t.getAttribute('data-uid');
      if (!findCard(pu)) return;
      if (ui.roster.mode === 'browse') { openCardModal(pu); return; }
      if (!GROW_MODES[ui.roster.mode]) return;
      ui.roster.uid = pu; ui.roster.view = 'grow'; cdState.uid = pu; cdState.enhCards = 1; cdState.matPick = null;
      refreshRosterView(); return;
    }
    if (act === 'growth-card') { openCardModal(t.getAttribute('data-uid')); return; }
    if (act === 'cd-grow-jump') {
      var jm = t.getAttribute('data-mode'), ju = t.getAttribute('data-uid');
      if (!GROW_MODES[jm] || !findCard(ju)) return;
      closeModal();
      ui.tab = 'roster'; ui.roster.view = 'grow'; ui.roster.mode = jm; ui.roster.uid = ju;
      cdState.uid = ju; cdState.enhCards = 1; render(); return;
    }

    // ---- 로스터/도감 필터 ----
    if (act === 'roster-role') { ui.roster.role = t.getAttribute('data-v'); refreshRosterView(); return; }
    if (act === 'roster-type') { ui.roster.type = t.getAttribute('data-v'); refreshRosterView(); return; }
    if (act === 'roster-team') { ui.roster.team = t.getAttribute('data-v'); refreshRosterView(); return; }
    if (act === 'dex-type') { ui.dex.type = t.getAttribute('data-v'); ui.dex.limit = 120; render(); return; }
    if (act === 'dex-star') { ui.dex.star = t.getAttribute('data-v'); ui.dex.limit = 120; render(); return; }
    if (act === 'dex-team') { ui.dex.team = t.getAttribute('data-v'); ui.dex.limit = 120; render(); return; }
    if (act === 'dex-more') { ui.dex.limit = (ui.dex.limit || 120) + 120; render(); return; }
    if (act === 'card') { openCardModal(t.getAttribute('data-uid')); return; }
    if (act === 'dexcard') { showDexCard(t.getAttribute('data-uid')); return; }

    // ---- 카드 상세 ----
    if (act === 'cd-tab') { cdState.tab = t.getAttribute('data-v'); cdState.enhCards = 1; renderCardModal(); return; }
    if (act === 'cd-train-insert') {
      var r1x = actTrainInsert(activeGrowthUid(), Number(t.getAttribute('data-n')));
      if (!r1x.ok) { toast(r1x.msg); return; }
      toast('🎴 훈련카드 ' + r1x.cards + '장 투입! +' + r1x.gain + ' exp' + (r1x.full ? ' — 레벨업 가능!' : ''));
      refreshActiveGrowth(); return;
    }
    if (act === 'cd-train-lvup') {
      var r2x = actTrainLevelUp(activeGrowthUid());
      if (!r2x.ok) { toast(r2x.msg); return; }
      toast('⬆ 훈련 LV ' + r2x.level + ' 달성! ' + r2x.allocText);
      refreshActiveGrowth(); return;
    }
    if (act === 'cd-enh-cards') { cdState.enhCards = Number(t.getAttribute('data-n')); refreshActiveGrowth(); return; }
    if (act === 'cd-enhance') {
      var r3x = actEnhance(activeGrowthUid(), cdState.enhCards);
      if (!r3x.ok) { toast(r3x.msg); return; }
      if (r3x.success) toast('⚒ 강화 성공! +' + r3x.from + ' → +' + r3x.to + (r3x.crit ? ' (크리티컬!)' : '') + (r3x.allocText ? ' · ' + r3x.allocText : ''), 2400);
      else toast('💥 강화 실패...' + (r3x.dropped ? ' 강화 단계 -' + r3x.dropped : ' (다음 성공률 보정 +' + r3x.failBonusAfter + '%p)') + (r3x.protected ? ' · 올스타 보호!' : ''), 2400);
      refreshActiveGrowth(); return;
    }
    if (act === 'cd-lb') {
      var mat = t.getAttribute('data-mat') || null;
      var r4x = actLimitBreak(activeGrowthUid(), mat);
      if (!r4x.ok) { toast(r4x.msg); return; }
      toast('🔓 한계 돌파! 최대 강화 +' + r4x.maxEnh + ' (' + r4x.usedCard + ')', 2400);
      if (isGrowthUi()) refreshActiveGrowth(); else { renderCardModal(); updateHeader(); render(); } return;
    }
    if (act === 'cd-tb') {
      var tbMat = t.getAttribute('data-mat') || null;
      var rtb = actTrainBreak(activeGrowthUid(), tbMat);
      if (!rtb.ok) { toast(rtb.msg); return; }
      toast('📈 훈련 돌파! 최대 훈련 LV ' + rtb.maxTrainBefore + ' → ' + rtb.maxTrain + ' (' + rtb.usedCard + ')', 2600);
      refreshActiveGrowth(); return;
    }
    if (act === 'cd-sp') {
      var spMethod = t.getAttribute('data-method') || 'lb';
      var spMat = t.getAttribute('data-mat') || null;
      var rsp = actSpecialTrain(activeGrowthUid(), spMethod, spMat);
      if (!rsp.ok) { toast(rsp.msg); return; }
      toast('🌟 특훈 Lv.' + rsp.spTrainLv + ' 달성! 모든 능력치 +' + rsp.gain + ' · OVR ' + rsp.ovrBefore + ' → ' + rsp.ovrAfter + ' (' + rsp.used + ')', 2800);
      refreshActiveGrowth(); return;
    }
    if (act === 'cd-pot') {
      var potIdx = Number(t.getAttribute('data-v'));
      var rpot = actPotUpgrade(activeGrowthUid(), potIdx);
      if (!rpot.ok) { toast(rpot.msg); return; }
      toast('💎 ' + rpot.key + ' 잠재력 ' + rpot.tier + ' → ' + rpot.nextTier + '! ' + rpot.gradeName + ' 배지 ×' + rpot.badges + ' 사용 · OVR ' + rpot.ovrBefore + ' → ' + rpot.ovrAfter + ' (보너스 +' + rpot.bonusBefore + ' → +' + rpot.bonusAfter + ')', 2800);
      refreshActiveGrowth(); return;
    }
    if (act === 'cd-line-in') {
      var slot = t.getAttribute('data-slot');
      var kind = slot.slice(0, 2) === 'sp' ? 'sp' : slot.slice(0, 2) === 'rp' ? 'rp' : 'b';
      assignSlot(kind, Number(slot.replace(/[a-z]+/, '')), cdState.uid);
      toast('👥 라인업에 배치했습니다.'); renderCardModal(); return;
    }
    if (act === 'cd-line-out') {
      ['batters', 'sp', 'rp'].forEach(function (k) { save.lineup[k] = save.lineup[k].map(function (u) { return u === cdState.uid ? null : u; }); });
      saveGame(); toast('라인업에서 뺐습니다.'); renderCardModal(); return;
    }

    // ---- 라인업 ----
    if (act === 'slot') {
      var sKind = t.getAttribute('data-kind'), sIdx = Number(t.getAttribute('data-idx'));
      // v1.6.0 — 타순 교체 모드이거나 첫 탭으로 강조된 상태면 줄 탭 = 타순 맞바꾸기
      if (sKind === 'b' && (ui.lineupSwapMode || ui.lineupSwapFrom != null)) {
        var sr = batSwapTap(sIdx);
        if (sr.swapped) toast('↕ ' + (sr.swapped[0] + 1) + '번 ↔ ' + (sr.swapped[1] + 1) + '번 타순 교체!');
        if (sr.cancelled) toast('타순 교체를 취소했습니다.');
        return;
      }
      openSlotPicker(sKind, sIdx); return;
    }
    if (act === 'slot-clear') {
      var k2 = t.getAttribute('data-kind'), i2 = Number(t.getAttribute('data-idx'));
      ev.stopPropagation();
      if (k2 === 'b') save.lineup.batters[i2] = null; else if (k2 === 'sp') save.lineup.sp[i2] = null; else save.lineup.rp[i2] = null;
      if (k2 === 'b' && ui.lineupSwapFrom === i2) ui.lineupSwapFrom = null;
      saveGame(); render(); return;
    }
    if (act === 'slot-pick') {
      var pkKind = t.getAttribute('data-kind'), pkIdx = Number(t.getAttribute('data-idx'));
      var pkBefore = pkKind === 'b' ? save.lineup.batters[pkIdx] : null;
      assignSlot(pkKind, pkIdx, t.getAttribute('data-uid'));
      closeModal(); render();
      var pkAfter = pkKind === 'b' ? save.lineup.batters[pkIdx] : null;
      if (pkKind === 'b' && pkAfter && pkBefore && pkBefore !== pkAfter) toast('👥 ' + (pkIdx + 1) + '번 타순에 배치 · 원래 선수와 맞바꿨습니다.');
      else toast('👥 라인업에 배치했습니다.');
      return;
    }
    if (act === 'auto-lineup') { autoLineup(); closeModal(); render(); toast('⚡ 자동 편성 완료! 추천 타순으로 정렬했습니다.'); return; }
    if (act === 'recommend-order') {
      var anyBat = save.lineup.batters.some(function (u) { return !!u; });
      if (!anyBat) autoLineup();
      var rr = recommendBattingOrder();
      render();
      toast(rr.ok ? '🧠 추천 타순으로 정렬했습니다! (1~2번 테이블세터 · 3~5번 클린업)' : '먼저 타자를 배치해 주세요.');
      return;
    }
    if (act === 'bat-up' || act === 'bat-down') {
      var mIdx = Number(t.getAttribute('data-idx'));
      var mDir = act === 'bat-up' ? -1 : 1;
      var mTo = mIdx + mDir;
      if (mTo < 0 || mTo > 8) return;
      moveBatSlot(mIdx, mDir);
      if (ui.lineupSwapFrom != null) ui.lineupSwapFrom = null;
      render();
      toast('↕ ' + (mIdx + 1) + '번 ↔ ' + (mTo + 1) + '번 타순 교체!');
      return;
    }
    if (act === 'bat-swap') {
      var swr = batSwapTap(Number(t.getAttribute('data-idx')));
      if (swr.swapped) toast('↕ ' + (swr.swapped[0] + 1) + '번 ↔ ' + (swr.swapped[1] + 1) + '번 타순 교체!');
      else if (swr.cancelled) toast('타순 교체를 취소했습니다.');
      else if (swr.picked != null) toast('↕ ' + (swr.picked + 1) + '번 — 바꿀 타순을 누르세요.');
      return;
    }
    if (act === 'lineup-swap-toggle') {
      ui.lineupSwapMode = !ui.lineupSwapMode;
      ui.lineupSwapFrom = null;
      render();
      toast(ui.lineupSwapMode ? '↕ 타순 교체 모드 — 바꿀 타자 줄을 차례로 누르세요.' : '타순 교체 모드를 껐습니다.');
      return;
    }
    if (act === 'lineup-swap-cancel') { cancelBatSwap(); return; }
    if (act === 'clear-lineup') { save.lineup = { batters: [null, null, null, null, null, null, null, null, null], sp: [null, null, null, null, null], rp: [null, null] }; ui.lineupSwapFrom = null; ui.lineupSwapMode = false; saveGame(); render(); toast('라인업을 비웠습니다.'); return; }

    // ---- 스카우트 ----
    if (act === 'scout') {
      var kind2 = t.getAttribute('data-kind'), n2 = Number(t.getAttribute('data-n'));
      if (n2 === 10 && (save.res.cash || 0) < Math.round(SCOUT_COST[kind2] * 9)) { toast('자금이 부족합니다. (필요 ' + fmtWon(Math.round(SCOUT_COST[kind2] * 9)) + ')'); return; }
      if (n2 === 1 && (save.res.cash || 0) < SCOUT_COST[kind2]) { toast('자금이 부족합니다. (필요 ' + fmtWon(SCOUT_COST[kind2]) + ')'); return; }
      var res = doScout(kind2, n2, false);
      if (!res.ok) { toast(res.msg); return; }
      updateHeader();
      // 결과 모달 먼저 열기
      openModal({ title: '🎯 스카우트 중...', body: '<div class="draw-flash"><div class="ml-spin" style="margin:20px auto"></div><div class="hint center">카드를 뽑는 중...</div></div>' });
      setTimeout(function () { showScoutResult(res, kind2); }, 420);
      return;
    }
    if (act === 'scout-ticket') {
      var rest = doScout('season', 1, true);
      if (!rest.ok) { toast(rest.msg); return; }
      updateHeader();
      openModal({ title: '🎯 스카우트권 사용...', body: '<div class="draw-flash"><div class="ml-spin" style="margin:20px auto"></div></div>' });
      setTimeout(function () { showScoutResult(rest, 'season'); }, 380);
      return;
    }

    // ---- 리그 ----
    if (act === 'league-sub') { ui.league.sub = t.getAttribute('data-v'); render(); return; }
    if (act === 'toggle-myonely') { ui.league.myOnly = !ui.league.myOnly; render(); return; }
    if (act === 'play-next') { startMatchFlow(); return; }
    if (act === 'play-round') { playRoundInstant(); return; }
    if (act === 'new-season' || act === 'new-season-modal') { closeModal(); if (ui.page) { ui.page = null; var prx = byId('pageRoot'); if (prx) { prx.hidden = true; prx.innerHTML = ''; } } startNewSeason(); ui.tab = 'home'; render(); toast('🔄 새 시즌 시작! ' + RANKS[save.league.rank].name, 2400); return; }

    // ---- 상점 / 출석 / 업적 / 특별 소집 / 이벤트 ----
    if (act === 'shop-sub') { ui.shop.sub = t.getAttribute('data-v'); render(); return; }
    if (act === 'shop-buy') {
      var rb = buyShop(t.getAttribute('data-id'));
      if (!rb.ok) { toast(rb.msg || '구매 실패'); return; }
      toast('🛒 ' + rb.item.name + ' 구매 완료! (' + rewardText(rb.item.give) + ')'); updateHeader(); render(); return;
    }
    if (act === 'spshop-buy') {
      var rsb = buySpecialShop(t.getAttribute('data-id'));
      if (!rsb.ok) { toast(rsb.msg || '구매 실패'); return; }
      toast('🪙 ' + rsb.item.name + ' 구매 완료! (' + rewardText(rsb.item.give) + ')', 2400); updateHeader(); render(); return;
    }
    if (act === 'lbox-open') {
      var rl = openRandomBox();
      if (!rl.ok) { toast(rl.msg); return; }
      showRandomBoxModal(rl);
      return;
    }
    if (act === 'attend') {
      var ra = doAttend();
      if (!ra.ok) { toast(ra.msg); return; }
      toast('📅 Day ' + ra.day + ' 출석 완료! 보상: ' + rewardText(ra.reward), 2400); updateHeader(); renderPage(); return;
    }
    if (act === 'ach-tab') { ui.ach.tab = t.getAttribute('data-v'); renderPage(); return; }
    if (act === 'ach-claim') {
      var rma = claimAchievement(t.getAttribute('data-id'));
      if (!rma.ok) { toast('아직 달성하지 못했거나 이미 받은 업적입니다.'); return; }
      toast('🏆 업적 달성 보상! ' + rewardText(rma.ach.reward), 2400); updateHeader(); renderPage(); return;
    }
    // ---- 특별 소집 (국가대표 · 골든글러브 · 올스타) ----
    if (act === 'call-tab') { ui.call.tab = t.getAttribute('data-v'); renderPage(); return; }
    if (act === 'call-open') { openSpecialModal(t.getAttribute('data-kind'), t.getAttribute('data-name')); return; }
    if (act === 'call-base') {
      var cst0 = window.__callSt; var cuid0 = t.getAttribute('data-uid');
      if (cst0 && cuid0) { cst0.baseUid = cuid0; cst0.mats = cst0.mats.filter(function (x) { return x !== cuid0; }); renderSpecialModal(); }
      return;
    }
    if (act === 'call-target') { var cst1 = window.__callSt; if (cst1) { cst1.targetUid = t.getAttribute('data-uid'); renderSpecialModal(); } return; }
    if (act === 'call-mat') {
      var cst2 = window.__callSt; var cum = t.getAttribute('data-uid');
      if (cst2) {
        var ccost = CALL_COST[cst2.kind] || CALL_COST.national;
        var cbadgeOn = !!(cst2.useBadge && ccost.badge && (save.res[ccost.badge] || 0) > 0);
        var cNeed = Math.max(0, ccost.mats - (cbadgeOn ? 1 : 0));
        var cix = cst2.mats.indexOf(cum);
        if (cix >= 0) cst2.mats.splice(cix, 1);
        else if (cst2.mats.length < cNeed) cst2.mats.push(cum);
        else toast('재료 카드는 ' + cNeed + '장까지 선택할 수 있습니다.');
        renderSpecialModal();
      }
      return;
    }
    if (act === 'call-badge') {
      var cst3 = window.__callSt;
      if (cst3) {
        cst3.useBadge = !cst3.useBadge;
        var ccost3 = CALL_COST[cst3.kind] || CALL_COST.national;
        var need3 = Math.max(0, ccost3.mats - (cst3.useBadge && (save.res[ccost3.badge] || 0) > 0 ? 1 : 0));
        if (cst3.mats.length > need3) cst3.mats = cst3.mats.slice(0, need3);
        renderSpecialModal();
      }
      return;
    }
    if (act === 'call-confirm') {
      var st3 = window.__callSt; if (!st3) return;
      var rn = actSpecialCall(st3.kind, st3.baseUid, st3.targetUid, st3.mats, { useBadge: st3.useBadge });
      if (!rn.ok) { toast(rn.msg); return; }
      closeModal();
      updateHeader(); renderPage();
      var nd = rn.src, nk = CALL_COST[rn.kind];
      openModal({ title: nk.ico + ' ' + nk.label + ' 카드 탄생!', body: '<div class="draw-flash"><div class="df-card">' + cardHtml(rn.card, 'big') + '</div>'
        + '<div class="notice ok" style="margin-top:10px"><b>' + esc(nd.year) + ' ' + esc(nd.name) + '</b> — ' + esc(nd.desc || nk.label + ' 카드') + (rn.badgeUsed ? ' · ' + nk.badgeName + ' 사용' : '') + '</div>'
        + '<div class="modal-foot"><button type="button" class="btn btn-primary" data-act="modal-close">확인</button></div></div>' });
      toast(nk.ico + ' ' + nd.name + ' ' + nk.label + ' 소집 성공!', 2600);
      return;
    }
    // ---- 이벤트 우승 레전드 승부 ----
    if (act === 'event-challenge') { startEventMatch(Number(t.getAttribute('data-tier')), false); return; }
    if (act === 'event-quick') { startEventMatch(Number(t.getAttribute('data-tier')), true); return; }

    // ---- v1.4.0 잠재력 배지 던전 ----
    if (act === 'pot-tab') { ui.potDungeon.type = Number(t.getAttribute('data-v')); renderPage(); return; }
    if (act === 'pot-challenge') { startPotMatch(Number(t.getAttribute('data-type')), Number(t.getAttribute('data-stage')), false); return; }
    if (act === 'pot-quick') { startPotMatch(Number(t.getAttribute('data-type')), Number(t.getAttribute('data-stage')), true); return; }

    // ---- 라이브 관전 조작 ----
    if (act === 'live-speed') { Live.setSpeed(Number(t.getAttribute('data-speed'))); return; }
    if (act === 'live-skip') { Live.skip(); return; }
    if (act === 'live-exit') { Live.skip(); return; }
  });

  // 입력 이벤트 (온보딩 이름, 도감 연도)
  document.addEventListener('input', function (ev) {
    if (ev.target && ev.target.id === 'obName') { ui.ob.manager = ev.target.value; var btn = document.querySelector('[data-act="ob-start"]'); if (btn) btn.disabled = !(ui.ob.manager.trim().length >= 2 && ui.ob.teamId && ui.ob.rep); }
  });
  document.addEventListener('change', function (ev) {
    if (ev.target && ev.target.id === 'dexYearSel') { ui.dex.year = ev.target.value; ui.dex.limit = 120; render(); }
  });

  // v1.3.1 — 쿠폰 코드 입력란에서 Enter 로 바로 등록
  document.addEventListener('keydown', function (ev) {
    if (!ev || ev.key !== 'Enter' || !ev.target || ev.target.id !== 'couponCode') return;
    if (ev.preventDefault) ev.preventDefault();
    submitCoupon();
  });

  function playRoundInstant() {
    var lg = save.league;
    if (!lg || lg.finished || lg.round >= lg.total || lg.postseason) { toast('진행할 라운드가 없습니다.'); return; }
    var round = lg.schedule[lg.round];
    var myRes = null;
    for (var i = 0; i < round.length; i++) {
      if (round[i].played) continue;
      var s2 = simulateGame(round[i].home, round[i].away);
      round[i].played = true; round[i].hs = s2.hs; round[i].as = s2.as;
      applyGameToStandings(s2);
      var mine = round[i].home === save.teamId || round[i].away === save.teamId;
      lg.results.push({ round: lg.round, home: s2.homeId, away: s2.awayId, hs: s2.hs, as: s2.as, mine: mine });
      if (mine) {
        myRes = s2;
        save.stat.games = (save.stat.games || 0) + 1;
        if (s2.winnerId === save.teamId) save.stat.wins = (save.stat.wins || 0) + 1;
        else if (s2.draw) save.stat.draws = (save.stat.draws || 0) + 1;
        else save.stat.losses = (save.stat.losses || 0) + 1;
        accumulateMyStats(s2);
      }
    }
    lg.round++;
    if (lg.results.length > 60) lg.results = lg.results.slice(-60);
    var win = myRes && myRes.winnerId === save.teamId;
    if (myRes) {
      var rw = { pt: win ? 1500 + lg.rank * 200 : 600 + lg.rank * 80, cash: win ? 1000000 : 400000, tc: win ? 1 : 0 };
      applyReward(rw);
      toast((win ? '🎉 ' : myRes.draw ? '🤝 ' : '😢 ') + myRes.homeName + ' ' + myRes.hs + ' : ' + myRes.as + ' ' + myRes.awayName + ' — 보상 ' + rewardText(rw), 2600);
    }
    if (lg.round >= lg.total) beginPostseason();
    saveGame();
    rankSync();   // v1.5.0 — 라운드 일괄 진행 후에도 랭킹 자동 갱신 (15초 스로틀)
    render();
  }

  /* ------------------------------------------------------------------
     27. 부트
     ------------------------------------------------------------------ */
  function hideSplash() {
    var sp = byId('splash');
    if (!sp) return;
    sp.classList.add('is-hidden');
    setTimeout(function () { sp.style.display = 'none'; sp.hidden = true; }, 600);
  }
  function fatal(msg, err) {
    hideSplash();
    var view = byId('view');
    view.innerHTML = '<div class="fatal"><div class="fatal-ico">⚠️</div><h1>게임을 불러오지 못했습니다</h1><p>' + esc(msg) + '</p>'
      + '<p><code>data/teams.json</code> · <code>data/players.json</code> 를 불러오려면 로컬 서버가 필요합니다.<br>예: <code>python3 -m http.server 8000</code> → <code>http://localhost:8000/</code></p>'
      + (err ? '<p class="dim">' + esc(String(err)) + '</p>' : '') + '</div>';
  }

  function boot() {
    if (typeof fetch !== 'function') { fatal('이 브라우저는 fetch를 지원하지 않습니다.'); return; }
    Promise.all([
      fetch('data/teams.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error('teams.json ' + r.status); return r.json(); }),
      fetch('data/players.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error('players.json ' + r.status); return r.json(); })
    ]).then(function (arr) {
      initData(arr[0], arr[1]);
      save = loadSave();
      if (save) ensureLeague();
      render();
      setTimeout(hideSplash, 250);
    }).catch(function (err) {
      fatal('데이터 파일을 읽지 못했습니다.', err && err.message ? err.message : err);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();

  // v1.2.2 — 카드/라인업 사진 로드 실패 처리: 1차로 기존 KBO 공식 사진(data-fb), 그것도 실패하면 폴백 이름(noimg)
  global.__kboPhotoErr = function (img) {
    if (!img) return;
    var fb = img.getAttribute && img.getAttribute('data-fb');
    if (fb) {
      img.removeAttribute('data-fb');
      img.setAttribute('src', fb);
      return;
    }
    var art = img.parentNode;          // .c-art 또는 .s-mini
    var box = art && art.parentNode;   // .card (또는 .slot)
    if (box && box.classList && box.classList.add) box.classList.add('noimg');
    if (art && art.removeChild) art.removeChild(img);
    else if (img.remove) img.remove();
  };

  // 외부 검증/디버그용
  global.KBOLegend = {
    version: VERSION,
    data: function () { return DATA; }, save: function () { return save; },
    calc: cardCalc, sim: simulateGame, teamPower: teamPower, scout: doScout,
    nextMyGame: nextMyGame, commitRegularGame: commitRegularGame, commitPostseasonGame: commitPostseasonGame,
    startNewSeason: startNewSeason, playRoundInstant: playRoundInstant, autoLineup: autoLineup,
    attend: doAttend, shop: buyShop, specialShop: buySpecialShop, trainInsert: actTrainInsert, trainLevelUp: actTrainLevelUp,
    enhance: actEnhance, limitBreak: actLimitBreak, nationalCall: actNationalCall, specialCall: actSpecialCall,
    // v1.3.0 검증용
    trainBreak: actTrainBreak, specialTrain: actSpecialTrain, loadSave: loadSave, cardHtml: cardHtml,
    growthModes: function () { return GROW_MODES; }, growthModeOrder: function () { return GROW_MODE_ORDER; }, viewRoster: viewRoster,
    trainBreakCost: trainBreakCost, specialTrainCost: specialTrainCost,
    ui: function () { return ui; }, render: render, setTab: setTab, openPage: openPage, renderPage: renderPage,
    openCardModal: openCardModal, openSlotPicker: openSlotPicker, showDexCard: showDexCard, live: Live,
    reset: function () { try { localStorage.removeItem(SAVE_KEY); } catch (e) {} location.reload(); },
    // v1.2.2 검증용
    nameLenCls: nameLenCls, winLoseCls: winLoseCls, photoImgHtml: photoImgHtml, showResultModal: showResultModal,
    actionPhotos: function () { return ACTION_PHOTOS; },
    // v1.2.3 검증용
    scoutKinds: function () { return SCOUT_KINDS; }, scoutCost: function () { return SCOUT_COST; }, scoutPool: scoutPool,
    achDefs: function () { return ACH_DEFS; }, achTabs: function () { return ACH_TABS; }, achClaim: claimAchievement,
    achClaimable: achClaimableCount, achDone: achDone, achIsClaimed: achIsClaimed,
    callCost: function () { return CALL_COST; }, callKinds: function () { return CALL_KINDS; }, callCandidates: callCandidateNames,
    openSpecialModal: openSpecialModal, renderSpecialModal: renderSpecialModal,
    eventTiers: function () { return EVENT_TIERS; }, eventDday: eventDday, eventLineup: eventTierLineup,
    eventSim: simulateEventGame, eventStart: startEventMatch, eventRecord: recordEventResult,
    randomBox: openRandomBox, spShopItems: function () { return SP_SHOP_ITEMS; },
    showEventResultModal: showEventResultModal, pageEventHtml: pageEventHtml, pageMissionsHtml: pageMissionsHtml, pageSpecialHtml: pageSpecialHtml,
    // v1.3.1 검증용
    coupons: function () { return COUPONS; }, couponKey: couponKey, redeemCoupon: redeemCoupon,
    openCouponModal: openCouponModal, couponModalHtml: couponModalHtml, submitCoupon: submitCoupon,
    showCouponRewardModal: showCouponRewardModal, couponRewardItems: couponRewardItems,
    // v1.4.0 검증용 — 잠재력 · 잠재력 배지 던전 · 플레이 모드 선택
    potTiers: function () { return POT_TIERS; }, potDefs: function () { return POT_DEFS; },
    potGradeNames: function () { return POT_GRADE_NAMES; }, potTierBonus: potTierBonus,
    potUpgradeCost: potUpgradeCost, potUpgrade: actPotUpgrade, potNormalize: normalizePotArr,
    potBadgesNormalize: normalizePotBadges, potStageInfo: potStageInfo, potStages: function () { return POT_DUNGEON_STAGES; },
    potDayOpen: potDayOpen, potDayInfo: potDungeonDayInfo, potSim: simulatePotGame, potRecord: recordPotResult,
    potStart: startPotMatch, showPotResultModal: showPotResultModal, pagePotDungeon: pagePotDungeon,
    // v1.4.1 검증용 — 잠재력 던전 OVR 해금
    potTeamOvr: potTeamOvr, potStageOvrOk: potStageOvrOk, potStageOpen: potStageOpen, potOvrLockMsg: potOvrLockMsg,
    playModeModalHtml: playModeModalHtml, openPlayModal: openPlayModal, viewHome: viewHome,
    // v1.4.2 검증용 — 다중 겹침 스탯 게이지 바
    statBarHtml: statBarHtml, statTierOf: statTierOf, statTierTag: statTierTag, statTierCls: statTierCls,
    growStatPreview: growStatPreview, renderCardModal: renderCardModal,
    // v1.5.0 검증용 — 전체 플레이어 랭킹 · 1~3위 일일 보너스
    rankConfig: rankConfig, rankRecord: rankRecord, rankUuid: uuidV4, rankPlayerId: getPlayerId,
    seoulDateStr: seoulDateStr, rankState: function () { return rankState; },
    rankFetchTop: rankFetchTop, rankSync: rankSync, rankRefresh: rankRefresh, rankLoadInto: rankLoadInto,
    rankMyRank: rankMyRank, rankBonus: function () { return RANK_BONUS; }, rankCats: function () { return RANK_CATS; },
    rankBonusClaimed: rankBonusClaimed, rankClaimState: rankClaimState, rankErrText: rankErrText,
    openRankingModal: openRankingModal, rankingModalHtml: rankingModalHtml, refreshRankModal: refreshRankModal,
    setRankTab: setRankTab, manualRankSync: manualRankSync, claimRankBonus: claimRankBonus,
    rankWinRateText: rankWinRateText,
    // v1.6.0 검증용 — 타순 설정 (1~9번)
    swapBatSlots: swapBatSlots, moveBatSlot: moveBatSlot, batSwapTap: batSwapTap,
    recommendBattingOrder: recommendBattingOrder, viewLineup: viewLineup, batSlotRow: batSlotRow,
    assignSlot: assignSlot, myLineupPlayers: myLineupPlayers, boxHtml: boxHtml
  };

})(window);
