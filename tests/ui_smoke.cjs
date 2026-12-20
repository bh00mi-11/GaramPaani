// Headless logic smoke test against the real local HTTP API.
// Does not emulate layout, CSS or browser accessibility. Run against a fresh
// local server with: node tests/ui_smoke.cjs http://127.0.0.1:8000
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const base = process.argv[2] || 'http://127.0.0.1:8000';
const root = path.join(__dirname, '..', 'web');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);

class Element {
  constructor(id) {
    this.id = id; this.value = ''; this.innerHTML = ''; this.textContent = ''; this.checked = false;
    this.hidden = false; this.disabled = false; this.dataset = {};
    this.listeners = {}; this.attrs = {}; this.classList = {toggle() {}};
  }
  set innerHTML(value) {
    this._html=value;
    if(this.id==='releaseReview' && value){
      for(const id of ['confirmRelease','releaseConsent']) {
        if(value.includes('id="'+id+'"'))elems[id]=new Element(id);
        else delete elems[id];
      }
      this.children=[...value.matchAll(/data-offer="(\d+)"/g)].map(m=>{const e=new Element('offer'+m[1]);e.dataset.offer=m[1];return e;});
    }
  }
  get innerHTML(){return this._html;}
  addEventListener(name, fn) { this.listeners[name] = fn; }
  setAttribute(name, value) { this.attrs[name] = value; }
  querySelector() { return this.button ||= new Element('child'); }
  querySelectorAll(selector) { return (this.children || []).filter(e=>!selector?.includes(':checked')||e.checked); }
  insertAdjacentHTML(_where, html) { this.innerHTML += html; }
  trigger(name, target = this) {
    const result = this.listeners[name]?.({target, preventDefault() {}});
    return result;
  }
}
const elems = Object.fromEntries(ids.map(id => [id, new Element(id)]));
const buttons = ['boys', 'girls'].map(id => {
  const b = new Element(id); b.dataset.hostel = id; b.closest = () => b; return b;
});
elems.hostelSwitch.children = buttons;
const requests = [];
const context = vm.createContext({
  document: {
    getElementById: id => { if(id==='confirmRelease'||id==='releaseConsent')return elems[id]||null; assert.ok(elems[id], 'Missing HTML id: '+id); return elems[id]; },
    querySelectorAll: () => [],
  },
  window: {GARAM_PANI_API_URL: '/api'},
  structuredClone, URL, console,
  fetch: (url, options) => { requests.push(url); return fetch(base + url, options); },
});
vm.runInContext(fs.readFileSync(path.join(root, 'app.js'), 'utf8'), context);
async function idle() {
  for(let i=0;i<300;i++) {
    if(!vm.runInContext('busy', context))return;
    await new Promise(r=>setTimeout(r,20));
  }
  throw Error('Frontend operation timed out');
}
async function click(id, target) { elems[id].trigger('click', target); await idle(); }
(async()=>{
  await idle();
  assert.match(elems.greeting.textContent,/Aadi/);
  assert.match(elems.studentStatus.innerHTML,/06:15–06:30/);
  assert.match(elems.studentStatus.innerHTML,/Proposed allocation/);
  assert.match(elems.studentTimeline.innerHTML,/Your slot/);
  assert.equal(elems.confetti.innerHTML,'');
  assert.equal(elems.workspace.hidden,true);
  await click('wardenTab');
  assert.equal(elems.workspace.hidden,false);
  assert.match(elems.wardenTitle.textContent,/Boys/);
  assert.match(elems.impactSummary.innerHTML,/\+3 more residents allocated/);
  assert.match(elems.studentReplayResults.innerHTML,/6 \/ 9 allocated/);
  await click('replayStudent');
  assert.match(elems.studentReplayResults.innerHTML,/9 \/ 9 allocated/);
  assert.match(elems.studentReplayResults.innerHTML,/Optimised result/);
  assert.match(elems.verificationTitle.textContent,/5 checks passed/);
  assert.match(elems.recommendations.innerHTML,/All requests can be allocated/);
  await click('approve');
  await click('studentTab');
  assert.match(elems.studentStatus.innerHTML,/Published allocation/);
  assert.match(elems.confetti.innerHTML,/--piece:/);
  await click('wardenTab'); await click('studentTab');
  assert.equal(elems.confetti.innerHTML,'');
  await click('hostelSwitch',buttons[1]);
  assert.match(elems.greeting.textContent,/Bhoomi/);
  assert.match(elems.studentStatus.innerHTML,/No slot yet/);
  assert.equal(elems.confetti.innerHTML,'');
  assert.match(elems.studentStatus.innerHTML,/6 requests compete for 4/);
  await click('wardenTab');
  assert.match(elems.impactSummary.innerHTML,/\+3 more residents allocated/);
  assert.match(elems.recommendations.innerHTML,/Add 1 service position/);
  assert.match(elems.recommendations.innerHTML,/Ask Bhoomi to extend availability/);
  await click('approve');
  await click('studentTab');
  await click('studentStatus', {id:'findAlt', dataset:{}});
  assert.match(elems.studentStatus.innerHTML,/06:15–06:30/);
  assert.match(elems.studentStatus.innerHTML,/15 min more/);
  await click('studentStatus', {id:'', dataset:{alternative:'0'}});
  assert.match(elems.studentStatus.innerHTML,/Proposed allocation/);
  assert.equal(elems.confetti.innerHTML,'');
  await click('wardenTab');
  await click('approve');
  await click('studentTab');
  assert.match(elems.studentStatus.innerHTML,/Published allocation/);
  assert.match(elems.confetti.innerHTML,/--piece:/);
  await click('hostelSwitch',buttons[0]);
  assert.match(elems.greeting.textContent,/Aadi/);
  assert.match(elems.studentStatus.innerHTML,/Published allocation/);
  const boys = await (await fetch(base+'/api/hostels/boys/rosters/current')).json();
  const girls = await (await fetch(base+'/api/hostels/girls/rosters/current')).json();
  assert.equal(boys.version,1);
  assert.equal(girls.version,2);
  assert.equal(girls.result.assignments.E5,'S2');
  assert.equal(boys.result.assignments.F1,'S2');
  assert.ok(requests.every(url=>/^\/api\/hostels\/(boys|girls)\//.test(url)));
  await click('hostelSwitch',buttons[1]);
  await click('wardenTab');
  const released=Object.keys(girls.result.assignments).find(k=>girls.result.assignments[k]==='S1');
  elems.releaseStudent.value=released;
  elems.releaseReason.value='no_show';
  elems.releaseTime.value='05:55';
  elems.releaseForm.trigger('submit');await idle();
  assert.match(elems.releaseReview.innerHTML,/1 replacement offer/);
  elems.releaseReview.children[0].checked=true;
  elems.releaseConsent.checked=true;
  elems.releaseConsent.trigger('change');
  await click('confirmRelease');
  assert.match(elems.notice.textContent,/Recovery published/);
  assert.match(elems.verificationTitle.textContent,/7 checks passed/);
  elems.closeConfirmed.checked=true;
  elems.closeConfirmed.trigger('change');
  await click('nextDay');
  assert.equal(elems.dayBadge.textContent,'Day 2');
  assert.match(elems.notice.textContent,/Fairness history updated/);
  await click('approve');
  const day2=await (await fetch(base+'/api/hostels/girls/rosters/current')).json();
  assert.equal(day2.day,2);
  assert.equal(day2.history.length,1);
  assert.ok(!day2.history[0].missed.includes(released));
  await click('roomMode');
  assert.match(elems.roomMetrics.innerHTML,/11 \/ 13/);
  assert.match(elems.roomMetrics.innerHTML,/7 \/ 13/);
  assert.match(elems.roomReplayResults.innerHTML,/7 \/ 13 allocated/);
  await click('replayRoom');
  assert.match(elems.roomReplayResults.innerHTML,/11 \/ 13 allocated/);
  assert.match(elems.roomVerificationTitle.textContent,/4 checks passed/);
  assert.match(elems.roomWaitlist.innerHTML,/R106/);
  await click('roomSave');
  assert.match(elems.roomState.textContent,/Saved · v1/);
  await click('individualMode');
  assert.equal(elems.individualWorkspace.hidden,false);
  const stillDay2=await (await fetch(base+'/api/hostels/girls/rosters/current')).json();
  assert.deepEqual(stillDay2,day2);
  console.log('UI logic smoke passed: morning replay, timeline, one-time confirmation confetti, room allocation and isolated save; role switching, Aadi, Bhoomi, alternative, independent publications, no-show recovery and daily fairness.');
})().catch(e=>{console.error(e);process.exitCode=1;});

