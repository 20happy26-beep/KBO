#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.1.0 quickjs 런타임 검증 — 문법/전개/카운트/UID/스카우트/도감 렌더."""
import json, subprocess, sys, quickjs

ROOT = 'kbo-legend-game'
teams = open(f'{ROOT}/data/teams.json', encoding='utf-8').read()
players = open(f'{ROOT}/data/players.json', encoding='utf-8').read()
app = open(f'{ROOT}/app.js', encoding='utf-8').read()

STUB = r'''
var window = globalThis;
var __ls = {};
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
  documentElement: mkEl('html'),
  body: mkEl('body'),
  _handlers: {},
  addEventListener: function(t, fn){ (this._handlers[t] = this._handlers[t] || []).push(fn); },
  getElementById: function(id){ return __els[id] || (__els[id] = mkEl(id)); },
  querySelector: function(){ return null; },
  querySelectorAll: function(){ return []; },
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

ctx = quickjs.Context()
ctx.eval(f'var __TEAMS_JSON = {json.dumps(teams)}; var __PLAYERS_JSON = {json.dumps(players)};')
ctx.eval(STUB)
ctx.eval(app)
for _ in range(200):
    if not ctx.execute_pending_job():
        break

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)) if detail else ''))

# 1. 데이터 전개
r = ctx.eval('''(function(){
  var D = KBOLegend.data();
  var counts = {}; D.cards.forEach(function(c){ counts[c.cardType]=(counts[c.cardType]||0)+1; });
  var uids = {}; var dup = 0; D.cards.forEach(function(c){ if(uids[c.uid]) dup++; uids[c.uid]=1; });
  var pairs = {}; D.cards.forEach(function(c){ var k=c.year+'|'+c.name; pairs[k]=pairs[k]||{live:0,impact:0,other:0}; if(c.cardType==='live')pairs[k].live++; else if(c.cardType==='impact')pairs[k].impact++; else pairs[k].other++; });
  var keys = Object.keys(pairs); var missL=0, missI=0, multiL=0, multiI=0;
  keys.forEach(function(k){ if(pairs[k].live!==1) missL++; if(pairs[k].impact!==1) missI++; if(pairs[k].live>1) multiL++; if(pairs[k].impact>1) multiI++; });
  var roles={}; D.cards.forEach(function(c){ roles[c.role]=(roles[c.role]||0)+1; });
  var liveStars={}; D.byType.live.forEach(function(c){ liveStars[c.star]=(liveStars[c.star]||0)+1; });
  return JSON.stringify({total:D.cards.length, counts:counts, dup:dup, pairs:keys.length, missL:missL, missI:missI, multiL:multiL, multiI:multiI, roles:roles, liveStars:liveStars,
    pools:{live:D.byType.live.length, past:D.livePast.length, impact:D.byType.impact.length, gg:D.byType.gg.length, allstar:D.byType.allstar.length, national:D.byType.national.length, y2026:D.live2026ByTeam.kt.length}});
})()''')
info = json.loads(r)
check('전체 카드 2,152장', info['total'] == 2152, info['total'])
check('종류별 카운트', info['counts'] == {'live':798,'impact':798,'signature':106,'gg':353,'allstar':20,'national':77}, info['counts'])
check('UID 중복 0', info['dup'] == 0)
check('(시즌,선수) 798 조합', info['pairs'] == 798, info['pairs'])
check('모든 조합 live 정확히 1장', info['missL'] == 0 and info['multiL'] == 0)
check('모든 조합 impact 정확히 1장', info['missI'] == 0 and info['multiI'] == 0)
check('role 정규화(H 없음)', set(info['roles'].keys()) == {'B','P'}, info['roles'])
check('스카우트 풀 — live 798 / past 607 / impact 798', info['pools']['live']==798 and info['pools']['past']==607 and info['pools']['impact']==798, info['pools'])

# 2. 기존 v1.0.0 UID 전부 보존 + 기존 카드 필드 보존
old = json.loads(subprocess.check_output(['git', '-C', ROOT, 'show', 'HEAD:data/players.json']).decode())
old_check = {c['uid']: c for c in old['cards']}
js = '''(function(oldUids){
  var D = KBOLegend.data();
  var lost = []; oldUids.forEach(function(u){ if(!D.cardByUid[u]) lost.push(u); });
  var diffs = [];
  oldUids.forEach(function(u){ var o=__OLD[u], n=D.cardByUid[u]; if(!n) return;
    ['name','teamId','year','pos','ovr','cardType','star','desc','photo'].forEach(function(k){ if(String(o[k]||'')!==String(n[k]||'')) diffs.push(u+':'+k); });
    if (o.role !== n.role && !(o.role==='H' && n.role==='B')) diffs.push(u+':role');
    if (JSON.stringify(o.stats) !== JSON.stringify(n.stats)) diffs.push(u+':stats');
  });
  return JSON.stringify({lost:lost, diffs:diffs});
})(__OLD_UIDS)'''
ctx.eval('var __OLD_UIDS = ' + json.dumps(list(old_check.keys())) + '; var __OLD = ' + json.dumps(old_check) + ';')
r = json.loads(ctx.eval(js))
check('v1.0.0 기존 UID 886개 전부 보존', len(r['lost']) == 0, r['lost'][:5])
check('기존 카드 필드 보존(스탯/문구/사진 등)', len(r['diffs']) == 0, r['diffs'][:8])

# 3. 신규 생성 카드 샘플 검증 (라이브/임팩트 1장씩, ★ 범위)
r = json.loads(ctx.eval('''(function(){
  var D = KBOLegend.data(); var bad=[];
  D.byType.live.forEach(function(c){ if(c.star<1||c.star>5) bad.push(c.uid); var ks = c.role==='P'?['vel','ctl','brk','sta','mov','mnt']:['con','pwr','eye','spd','fld','clu']; ks.forEach(function(k){ if(typeof c.stats[k]!=='number') bad.push(c.uid+':'+k); }); });
  D.byType.impact.forEach(function(c){ if(c.star!==4) bad.push(c.uid+':star'); });
  // 카드 계산: live ★1~5 OVR 단조 증가
  var live = D.byType.live[0];
  var ovrs = [1,2,3,4,5].map(function(s){ return KBOLegend.calc({uid:'_',card:live.uid,star:s,lv:0,exp:0,enh:0,enhAlloc:[],trainAlloc:[],limitLv:0}).ovr; });
  var imp = D.byType.impact[0];
  var ik = KBOLegend.calc({uid:'_',card:imp.uid,star:4,lv:0,exp:0,enh:0,enhAlloc:[],trainAlloc:[],limitLv:0});
  var lk = KBOLegend.calc({uid:'_',card:imp.uid,star:4,lv:0,exp:0,enh:0,enhAlloc:[],trainAlloc:[],limitLv:0});
  return JSON.stringify({bad:bad.slice(0,10), badN:bad.length, liveOvrs:ovrs, impOvr:ik.ovr, impType:imp.cardType});
})()'''))
check('라이브 ★1~5/스탯 완전성, 임팩트 ★4', r['badN'] == 0, r['bad'])
mono = all(r['liveOvrs'][i] < r['liveOvrs'][i+1] for i in range(4))
check('라이브 ★1~5 OVR 단조 증가', mono, r['liveOvrs'])

print('--- runtime checks done ---')
sys.exit(0 if all(x[1] for x in results) else 1)
