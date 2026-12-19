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
    this.id = id; this.value = ''; this.innerHTML = ''; this.textContent = '';
    this.hidden = false; this.disabled = false; this.dataset = {};
    this.listeners = {}; this.attrs = {}; this.classList = {toggle() {}};
  }
  addEventListener(name, fn) { this.listeners[name] = fn; }
  setAttribute(name, value) { this.attrs[name] = value; }
  querySelector() { return this.button ||= new Element('child'); }
  querySelectorAll() { return this.children || []; }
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
    getElementById: id => { assert.ok(elems[id], 'Missing HTML id: '+id); return elems[id]; },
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
  assert.equal(elems.workspace.hidden,true);
  await click('wardenTab');
  assert.equal(elems.workspace.hidden,false);
  assert.match(elems.wardenTitle.textContent,/Boys/);
  await click('approve');
  await click('studentTab');
  assert.match(elems.studentStatus.innerHTML,/Published allocation/);
  await click('hostelSwitch',buttons[1]);
  assert.match(elems.greeting.textContent,/Bhoomi/);
  assert.match(elems.studentStatus.innerHTML,/No slot yet/);
  assert.match(elems.studentStatus.innerHTML,/6 requests compete for 4/);
  await click('wardenTab');
  await click('approve');
  await click('studentTab');
  await click('studentStatus', {id:'findAlt', dataset:{}});
  assert.match(elems.studentStatus.innerHTML,/06:15–06:30/);
  assert.match(elems.studentStatus.innerHTML,/15 min more/);
  await click('studentStatus', {id:'', dataset:{alternative:'0'}});
  assert.match(elems.studentStatus.innerHTML,/Proposed allocation/);
  await click('wardenTab');
  await click('approve');
  await click('studentTab');
  assert.match(elems.studentStatus.innerHTML,/Published allocation/);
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
  console.log('UI logic smoke passed: role switching, Aadi, Bhoomi, alternative, independent publications.');
})().catch(e=>{console.error(e);process.exitCode=1;});
