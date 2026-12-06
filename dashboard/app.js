'use strict';
const $ = id => document.getElementById(id);
let selected = null, revision = 0, busy = false;
const create = (tag, text, cls) => { const el=document.createElement(tag); if(text!==undefined)el.textContent=text; if(cls)el.className=cls; return el; };
async function request(path, method='GET', body) {
  const options={method,headers:{Accept:'application/json','X-DevOps-Action':'1'}};
  if(body!==undefined){options.headers['Content-Type']='application/json';options.body=JSON.stringify(body);}
  const res=await fetch(path,options);const data=await res.json();
  if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:`Request failed (${res.status})`);return data;
}
function notice(text=''){ $('notice').textContent=text; }
function tag(value){return create('span',value,'tag '+String(value).replace(/[^a-z-]/g,''));}
async function refresh(){
  try{
    const filter=$('filter').value;
    const [stats,rows]=await Promise.all([request('/api/stats'),request('/api/incidents'+(filter?'?status='+encodeURIComponent(filter):''))]);
    if(filter!==$('filter').value)return;
    for(const k of ['total','open','firing','verified'])$(k).textContent=stats[k];
    $('updated').textContent='Updated '+new Date().toLocaleTimeString();
    const list=$('incidents');list.replaceChildren();
    if(!rows.length){const tr=create('tr'),td=create('td','No incidents yet. Trigger a simulated fault to begin.','muted');td.colSpan=4;tr.append(td);list.append(tr);}
    for(const item of rows){const tr=create('tr');if(item.id===selected)tr.className='selected';const name=create('td'),button=create('button',item.alert_name,'link-button');button.addEventListener('click',()=>selectIncident(item.id));name.append(button,create('small',item.service));tr.append(name);for(const k of ['severity','monitoring_status','status']){const td=create('td');td.append(tag(item[k]));tr.append(td);}list.append(tr);}
    if(selected&&!busy){const id=selected, rev=revision;const item=await request('/api/incidents/'+encodeURIComponent(id));if(id===selected&&rev===revision)renderDetail(item,false);}
  }catch(error){notice(error.message);}
}
function renderDetail(item,reset){
  $('detail-title').textContent=item.alert_name;
  $('detail-meta').textContent=`${item.service} · ${item.severity} · ${item.monitoring_status} · ${item.status} · ${item.id}`;
  $('description').textContent=[item.summary,item.description].filter(Boolean).join(' — ')||'No annotations supplied.';
  $('actions').hidden=false;
  $('verify-form').hidden=!(item.status==='open'&&item.monitoring_status==='resolved');
  if(reset){$('analysis').replaceChildren();$('cause').value='';$('resolution').value='';}
  const vd=$('verified-detail');vd.replaceChildren();
  if(item.status==='verified'){vd.append(create('h3','Verified memory'),create('p','Root cause: '+item.root_cause),create('p','Resolution: '+item.resolution));}
}
async function selectIncident(id){
  const rev=++revision;selected=id;notice();$('analysis').replaceChildren();$('actions').hidden=true;$('verify-form').hidden=true;
  try{const item=await request('/api/incidents/'+encodeURIComponent(id));if(rev===revision){renderDetail(item,true);await refresh();}}catch(error){notice(error.message);}
}
$('analyze').addEventListener('click',async()=>{
  const id=selected,rev=revision;if(!id||busy)return;busy=true;$('analyze').disabled=true;notice();$('analysis').textContent='Analyzing…';
  try{const result=await request('/api/incidents/'+encodeURIComponent(id)+'/analyze','POST');if(rev!==revision)return;const out=$('analysis');out.replaceChildren(create('h3','Analysis · '+result.mode.replaceAll('_',' ')),create('p',result.hypothesis));
    const ul=create('ul');for(const check of result.recommended_checks)ul.append(create('li',check));out.append(ul,create('p',`Retrieval: ${result.retrieval_mode} · ${result.semantic_status}`,'muted'),create('h3','Verified historical matches'));
    if(!result.matches.length)out.append(create('p','No sufficiently similar verified incidents yet.','muted'));
    for(const m of result.matches){const card=create('article',undefined,'match');card.append(create('strong',m.alert_name+' · '+m.service),create('p',`Similarity ${Math.round(m.score*100)}%`,'score'),create('p','Incident: '+m.id,'muted'),create('p','Root cause: '+m.root_cause),create('p','Resolution: '+m.resolution));out.append(card);}
    if(result.llm_advice)out.append(create('h3','Optional LLM advice'),create('p',result.llm_advice));else out.append(create('p','LLM: '+result.llm_status.replaceAll('_',' ')+' — local analysis remains available.','muted'));
    out.append(create('p',result.disclaimer,'muted'));
  }catch(error){if(rev===revision){$('analysis').replaceChildren();notice(error.message);}}finally{busy=false;$('analyze').disabled=typeof role!=='undefined'&&role==='viewer';}
});
$('verify-form').addEventListener('submit',async event=>{
  event.preventDefault();if(busy||!selected)return;const id=selected,rev=revision;busy=true;const button=event.target.querySelector('button');button.disabled=true;
  try{const item=await request('/api/incidents/'+encodeURIComponent(id)+'/verify','POST',{root_cause:$('cause').value,resolution:$('resolution').value});if(rev===revision){renderDetail(item,true);notice('Verified resolution saved. Future occurrences can retrieve this memory.');}await refresh();}catch(error){notice(error.message);}finally{busy=false;button.disabled=typeof role!=='undefined'&&role==='viewer';}
});
$('refresh').addEventListener('click',refresh);$('filter').addEventListener('change',refresh);refresh();setInterval(refresh,7000);
