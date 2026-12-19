'use strict';
const $ = id => document.getElementById(id);
const esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const time = n => n === 1440 ? '24:00' : String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
const minutes = t => Number(t.split(':')[0])*60+Number(t.split(':')[1]);
const slotLabel = id => {const s=plan?.slots.find(s=>s.id===id); return s ? time(s.start)+'–'+time(s.end) : 'Waitlisted';};
let plan, version=0, published=null, preview=null, busy=false, dirty=true, advisor=null, suggestions=null;
let endpoint='/api', token='';
function notice(msg,error=false){$('notice').textContent=msg;$('notice').classList.toggle('error',error);}
function markDirty(){dirty=true;advisor=null;suggestions=null;render();notice('Inputs changed. Optimise to preview the updated roster.');}
function payload(){return {plan,base_version:version};}
async function api(path,method='GET',body=null){
  const response=await fetch(endpoint+path,{method,headers:{...(body?{'Content-Type':'application/json'}:{}),...(token?{Authorization:'Bearer '+token}:{})},...(body?{body:JSON.stringify(body)}:{})});
  const data=await response.json();if(!response.ok)throw Error(data.error||'Request failed ('+response.status+')');return data;
}
async function run(action){
  if(busy)return;busy=true;renderControls();
  try{await action();}catch(e){notice(e.message,true);}finally{busy=false;renderControls();}
}
function renderControls(){
  const view=!!plan;
  $('workspace').hidden=!view;
  $('preview').disabled=busy||!view;
  $('reload').disabled=busy;
  $('approve').disabled=busy||dirty||!preview;
  $('exam').disabled=busy||!published||dirty;
  $('planState').textContent=dirty?'Inputs changed':(preview?.published?'Published':'Preview');
  $('version').textContent=version?'Roster v'+version:'Unpublished';
  $('workspace').querySelectorAll('input,select,button[data-edit]').forEach(el=>el.disabled=busy||el.dataset.disabled==='true');
  $('addRequest').querySelector('button').disabled=busy;
}
async function loadDemo(reset=false){
  const d=await api('/demo');version=d.current.version;published=d.current.result;
  plan=structuredClone(!reset&&d.current.plan?d.current.plan:d.plan);
  preview=null;advisor=null;suggestions=null;dirty=true;render();
  await optimise();
}
async function optimise(){
  preview=await api(version?'/rosters/repair':'/rosters/generate','POST',payload());
  preview.published=false;dirty=false;advisor=null;suggestions=null;render();
  notice('Preview ready. Review the allocation and approve to publish.');
}
function render(){
  if(!plan){renderControls();return;}
  const r=preview?.result;
  $('metrics').innerHTML=[['Residents served',r?r.served+' / '+r.total:'—','Optimised coverage'],['First-come baseline',preview?.baseline?preview.baseline.served+' / '+r.total:'—',version?'Greedy repair baseline':'Earliest compatible booking'],['Waitlisted',r?r.waitlisted:'—','Unmatched requests'],['Moved bookings',r?r.movements:'—','Previously assigned residents']].map(([label,val,sub])=>'<div class="metric"><div class="label">'+label+'</div><strong>'+esc(val)+'</strong><small>'+sub+'</small></div>').join('');
  $('roster').innerHTML=plan.slots.map((s,i)=>{
    const people=r?Object.entries(r.assignments).filter(([,v])=>v===s.id).map(([k])=>k):[];
    const open=Math.max(0,s.capacity-people.length);
    return '<div class="slot"><div class="slot-title"><strong>'+time(s.start)+' – '+time(s.end)+'</strong><label>Capacity <input aria-label="Capacity '+time(s.start)+'" type="number" min="0" max="250" value="'+s.capacity+'" data-cap="'+i+'"></label></div><div class="seats">'+people.map(p=>'<span class="seat">'+esc(p)+'</span>').join('')+Array.from({length:Math.min(open,12)},()=>'<span class="seat open">Open</span>').join('')+(open>12?'<span class="seat open">+'+(open-12)+'</span>':'')+'</div></div>';
  }).join('')+(r?'<div class="slot"><div class="slot-title"><strong>Waitlist</strong></div><div class="seats">'+Object.entries(r.assignments).filter(([,v])=>v===null).map(([k])=>'<span class="seat wait">'+esc(k)+'</span>').join('')+'</div></div>':'')+(r?.changes.length?'<div class="change">'+r.changes.map(c=>esc(c.id)+': '+esc(slotLabel(c.from))+' → '+esc(slotLabel(c.to))).join('<br>')+'</div>':'');
  $('bottlenecks').innerHTML=dirty||!r?'<div class="placeholder">Optimise to identify compatible capacity shortages.</div>':r.bottlenecks.length?r.bottlenecks.map(b=>'<div class="warning"><strong>'+b.deficit+' '+(b.deficit===1?'student':'students')+' cannot be served</strong><p>'+b.demand+' eligible requests compete for '+b.capacity+' compatible positions'+(b.slots.length?' ('+b.slots.map(s=>esc(slotLabel(s))).join(', ')+')':'')+'.</p></div>').join(''):'<div class="clear">All active requests have a compatible slot.</div>';
  $('advisor').innerHTML=advisor?advisor.options.map((o,i)=>'<div class="option"><div><strong>'+esc(slotLabel(o.slot_id))+'</strong><br><span class="muted">'+o.served+' served · '+o.movements+' moved</span></div><span class="gain '+(!o.gain?'zero':'')+'">'+(o.gain?'+'+o.gain:'No gain')+'</span><button data-edit data-apply="'+i+'" data-disabled="'+(!o.gain)+'" class="secondary" '+(!o.gain?'disabled':'')+'>Preview +1</button></div>').join(''):'<button id="analyze" class="secondary" '+(dirty||!r?'disabled':'')+'>Compare capacity changes</button>';
  const existing=$('studentPicker').value;
  $('studentPicker').innerHTML=plan.requests.map(x=>'<option value="'+esc(x.id)+'">'+esc(x.id)+'</option>').join('');
  if(plan.requests.some(x=>x.id===existing))$('studentPicker').value=existing;
  else if(r){const wait=Object.keys(r.assignments).find(k=>r.assignments[k]===null);if(wait)$('studentPicker').value=wait;}
  renderStudent();
  $('requestRows').innerHTML=plan.requests.map((x,i)=>'<tr><td>'+esc(x.id)+'</td><td><input aria-label="'+esc(x.id)+' start" type="time" data-row="'+i+'" data-field="start" value="'+time(x.start)+'"></td><td><input aria-label="'+esc(x.id)+' end" type="time" data-row="'+i+'" data-field="end" value="'+time(x.end)+'"></td><td><input aria-label="'+esc(x.id)+' history" type="number" min="0" max="7" data-row="'+i+'" data-field="history" value="'+(x.history||0)+'"></td><td><button data-edit data-remove="'+i+'" class="delete" aria-label="Remove '+esc(x.id)+'">Remove</button></td></tr>').join('');
  renderControls();
}
function renderStudent(){
  const id=$('studentPicker').value;const r=preview?.result;
  if(!id||!r||dirty){$('studentStatus').innerHTML='<p class="placeholder">Select a resident after generating a preview.</p>';return;}
  const sid=r.assignments[id];const b=r.bottlenecks.find(b=>b.waitlisted.includes(id));
  $('studentStatus').innerHTML='<div class="student-result"><div><strong>'+esc(id)+' · '+esc(sid?slotLabel(sid):'Waitlisted')+'</strong><p>'+esc(sid?'A full service period is available within your confirmed window.':b?b.demand+' requests compete for '+b.capacity+' compatible positions.':'No compatible service available.')+'</p></div>'+(sid?'':'<button id="findAlt" class="secondary">Find alternative</button>')+'</div>'+(suggestions?.id===id?(suggestions.options.length?suggestions.options.map((o,i)=>'<div class="option"><div><strong>'+esc(slotLabel(o.slot_id))+'</strong><br><span class="muted">Extend availability to '+time(o.start)+'–'+time(o.end)+' · '+o.extension_minutes+' extra minutes</span></div><button data-edit data-alternative="'+i+'" class="primary">Accept & preview</button></div>').join(''):'<p class="muted">No tested extension improves coverage without moving an existing booking.</p>'):'');
}
$('connection').addEventListener('submit',e=>{e.preventDefault();let url=$('endpoint').value.trim().replace(/\/$/,'');if(url!='/api'&&!/^https:\/\/[^\s]+$/.test(url)){notice('Enter /api locally or the HTTPS AWS API endpoint.',true);return;}endpoint=url;token=$('token').value;run(()=>loadDemo());});
$('reload').addEventListener('click',()=>run(()=>loadDemo(true)));
$('preview').addEventListener('click',()=>run(optimise));
$('approve').addEventListener('click',()=>run(async()=>{if(dirty||!preview)return;const data=await api('/rosters/approve','POST',payload());version=data.version;published=data.result;plan=data.plan;preview={result:data.result,baseline:preview.baseline,published:true};dirty=false;render();notice('Roster v'+version+' published successfully.');}));
$('exam').addEventListener('click',()=>run(async()=>{const s=plan.slots[0],last=plan.slots.at(-1);const rid=Object.keys(published.assignments).find(k=>k.startsWith('E')&&published.assignments[k]===s.id);if(!rid||!last||last.id===s.id)throw Error('Load and approve the original synthetic example first.');const r=plan.requests.find(r=>r.id===rid);r.start=last.start;r.end=last.end;dirty=true;await optimise();notice(rid+' changed availability. Review the repair before publishing.');}));
$('roster').addEventListener('change',e=>{const i=e.target.dataset.cap;if(i!==undefined){const n=Number(e.target.value);if(!Number.isInteger(n)||n<0||n>250){notice('Capacity must be between 0 and 250.',true);render();return;}plan.slots[+i].capacity=n;markDirty();}});
$('requestRows').addEventListener('change',e=>{const {row,field}=e.target.dataset;if(row===undefined)return;const r=plan.requests[+row];const value=field==='history'?Number(e.target.value):minutes(e.target.value);if(!Number.isInteger(value)||(field==='history'&&(value<0||value>7))){notice('Invalid request value.',true);render();return;}r[field]=value;markDirty();});
$('requestRows').addEventListener('click',e=>{if(e.target.dataset.remove!==undefined){plan.requests.splice(+e.target.dataset.remove,1);markDirty();}});
$('addRequest').addEventListener('submit',e=>{e.preventDefault();const id=$('newId').value.trim(),start=minutes($('newStart').value),end=minutes($('newEnd').value);if(!id||plan.requests.some(r=>r.id===id)||!(start<end)){notice('Enter a unique student ID and valid availability.',true);return;}plan.requests.push({id,start,end,history:0});e.target.reset();markDirty();});
$('advisor').addEventListener('click',e=>{if(e.target.id==='analyze')run(async()=>{advisor=await api('/rosters/what-if','POST',payload());render();notice('Capacity scenarios evaluated; no capacity has been changed.');});else if(e.target.dataset.apply!==undefined)run(async()=>{const o=advisor.options[+e.target.dataset.apply];plan.slots.find(s=>s.id===o.slot_id).capacity+=o.added;dirty=true;await optimise();});});
$('studentPicker').addEventListener('change',()=>{suggestions=null;renderStudent();});
$('studentStatus').addEventListener('click',e=>{if(e.target.id==='findAlt')run(async()=>{const id=$('studentPicker').value;const d=await api('/rosters/alternatives','POST',{...payload(),student_id:id});suggestions={id,options:d.options};renderStudent();notice('Alternative windows tested. Nothing has been changed.');});else if(e.target.dataset.alternative!==undefined)run(async()=>{const o=suggestions.options[+e.target.dataset.alternative],r=plan.requests.find(r=>r.id===suggestions.id);r.start=o.start;r.end=o.end;dirty=true;await optimise();});});
run(()=>loadDemo());
