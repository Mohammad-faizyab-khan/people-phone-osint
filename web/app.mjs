import {phoneFacts,validateUsername,profileLinks,importEvidence,reportCSV,wikidataSearch} from './core.mjs';
const $=id=>document.getElementById(id);
const catalog=await fetch('./catalog.json').then(r=>{if(!r.ok)throw Error('Could not load tool catalog.');return r.json();});
let state=null,health=null,busy=false;
const statusNames={READY:'Ready to run',NEEDS_CREDENTIALS:'Needs server credentials',CLI_DISABLED:'CLI not enabled',NOT_INSTALLED:'Not installed',REPORT_IMPORT:'Report import',BACKEND_OFFLINE:'Cloud workspace required'};
const make=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
function message(text,error=false){$('message').textContent=text;$('message').className=error?'error':'';}
function blank(){return {schema:'signal-desk/1',created_at:new Date().toISOString(),inputs:{},phone:null,links:[],results:[],imports:[],note:'Candidate leads and imported evidence are unverified. Number metadata does not prove ownership. No personal case data was published.'};}
function detail(title,data){const d=make('details');d.append(make('summary',title),make('pre',JSON.stringify(data,null,2)));return d;}
function render(){
  $('empty').hidden=!!state;$('case-output').hidden=!state;$('case-state').textContent=state?'LOCAL CASE · UNSAVED':'NO CASE LOADED';
  for(const id of ['phone-output','links-output','results-output','imports-output'])$(id).replaceChildren();
  if(!state)return;
  if(state.phone){const p=state.phone;const type=p.type==='FIXED_LINE_OR_MOBILE'?'Fixed line or mobile':p.type.replaceAll('_',' ').toLowerCase();$('phone-output').append(make('p',p.international,'phone-number'));const grid=make('div',undefined,'facts');for(const [k,v] of [['Country',p.country],['E.164',p.e164],['Type',type],['Valid pattern',p.valid?'Yes':'No'],['Possible length',p.possible?'Yes':'No'],['Method','Offline metadata']]){const fact=make('div',undefined,'fact');fact.append(make('span',k),make('strong',String(v)));grid.append(fact);}$('phone-output').append(grid,make('p',p.meaning,'hint'));}
  if(state.links.length){$('links-output').append(make('h3','Public profile leads'));for(const lead of state.links){const row=make('div',undefined,'lead'),a=make('a',lead.source);a.href=lead.url;a.target='_blank';a.rel='noopener noreferrer';row.append(a,make('span','UNVERIFIED · opens external site'));$('links-output').append(row);}}
  if(state.inputs.name){const q=encodeURIComponent(state.inputs.name);const row=make('div',undefined,'lead'),a=make('a','Search public Wikidata records');a.href=`https://www.wikidata.org/w/index.php?search=${q}`;a.target='_blank';a.rel='noopener noreferrer';row.append(a,make('span','MANUAL REVIEW'));$('links-output').append(row);}
  for(const result of state.results)$('results-output').append(detail(`${result.source}: ${result.status}`,result));
  for(const item of state.imports)$('imports-output').append(detail(`${item.source} · ${item.filename} · imported / unverified`,item.data));
}
function tools(){
  $('tools').replaceChildren();const filter=$('tool-filter').value;
  for(const c of catalog.filter(c=>filter==='All'||c.category===filter)){
    const tool=make('article',undefined,'tool'),top=make('div',undefined,'tool-top'),label=make('label');
    const check=make('input');check.type='checkbox';check.name='provider';check.value=c.id;
    const stateCode=health?.collectors.find(x=>x.id===c.id)?.state||(c.mode==='import'?'REPORT_IMPORT':c.id==='wikidata'?'READY':'BACKEND_OFFLINE');
    if(c.mode!=='import'){check.disabled=stateCode!=='READY'||busy;check.checked=selected.has(c.id);check.addEventListener('change',()=>check.checked?selected.add(c.id):selected.delete(c.id));label.append(check);}
    label.append(make('span',c.name));top.append(label,make('span',c.mode.toUpperCase(),'mode'));
    const a=make('a','Documentation');a.href=c.url;a.target='_blank';a.rel='noopener noreferrer';
    tool.append(top,make('span',statusNames[stateCode]||stateCode,'status'),make('p',c.note),a);$('tools').append(tool);
  }
  $('run-collectors').disabled=busy;
}
const selected=new Set();
for(const c of catalog){const o=make('option',c.name);o.value=c.id;$('import-source').append(o);}
$('research-form').addEventListener('submit',e=>{e.preventDefault();try{
  if(!$('consent').checked)throw Error('Confirm consent before continuing.');
  const inputs={phone:$('phone').value.trim(),region:$('region').value,username:validateUsername($('username').value),name:$('person').value.trim()};
  if(!inputs.phone&&!inputs.username&&!inputs.name)throw Error('Enter a phone number, username or public professional name.');
  if(inputs.name.length>120||/[\x00-\x1f]/.test(inputs.name))throw Error('Enter a valid public professional name.');
  const phone=phoneFacts(inputs.phone,inputs.region,window.libphonenumber),links=profileLinks(inputs.username);
  state={...blank(),inputs,phone,links};render();message('Local analysis complete. External services have not been queried.');
}catch(err){message(err.message,true);}});
$('demo').addEventListener('click',()=>{$('phone').value='+1 202 555 0123';$('region').value='US';$('username').value='example_research_demo';$('person').value='Ada Lovelace';$('consent').checked=true;$('research-form').requestSubmit();message('Example loaded: a reserved fictional US number and a demonstration username. Profile links are illustrative.');});
$('tool-filter').addEventListener('change',tools);
$('run-collectors').addEventListener('click',async()=>{
  if(busy)return;
  if(!state||!$('consent').checked){message('Analyze your inputs and confirm consent first.',true);return;}
  if(!selected.size){message('Select at least one ready collector in the tool library.',true);return;}
  busy=true;tools();message('Running selected collectors. This can take up to 90 seconds.');
  const caseRef=state;try{let data;
    if(!health){if([...selected].some(id=>id!=='wikidata'))throw Error('Open a cloud workspace for server collectors.');data={results:[await wikidataSearch(state.inputs.name)]};}
    else {const response=await fetch('./api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...state.inputs,providers:[...selected],consent:true}),signal:AbortSignal.timeout(100000)});data=await response.json();if(!response.ok)throw Error(data.error||'Collector request failed.');}
    if(state!==caseRef)throw Error('The case changed while the request was running. Results were discarded.');state.results.push(...data.results);render();message('Collector run complete. Review each returned status and verify candidate matches.');}catch(err){message(err.message,true);}finally{busy=false;tools();}
});
$('import-form').addEventListener('submit',async e=>{e.preventDefault();try{const file=$('import-file').files[0];if(!file)throw Error('Choose a report file.');if(file.size>2_000_000)throw Error('Choose a report under 2 MB.');const c=catalog.find(c=>c.id===$('import-source').value);const item=importEvidence(await file.text(),file.name,c.name);state??=blank();state.imports.push(item);render();$('import-file').value='';message('Report imported locally as unverified evidence.');}catch(err){message(err.message,true);}});
function download(text,type,name){if(!state){message('Create a case first.',true);return;}const url=URL.createObjectURL(new Blob([text],{type})),a=make('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$('json-export').addEventListener('click',()=>download(JSON.stringify(state,null,2),'application/json','signal-desk-case.json'));
$('csv-export').addEventListener('click',()=>download(reportCSV(state),'text/csv;charset=utf-8','signal-desk-case.csv'));
$('print-report').addEventListener('click',()=>{document.querySelectorAll('details').forEach(d=>d.open=true);window.print();});
$('clear').addEventListener('click',()=>{state=null;$('research-form').reset();$('import-file').value='';selected.clear();render();tools();message('Case cleared from this tab. Previously downloaded reports remain on your device.');});
try{const r=await fetch('./api/health',{signal:AbortSignal.timeout(2500)});if(r.ok&&r.headers.get('content-type')?.includes('application/json')){const d=await r.json();if(d.ok&&Array.isArray(d.collectors))health=d;}}catch{}
$('runtime').textContent=health?'Collectors connected':'Browser workspace';
$('runtime-note').textContent=health?'Selected online checks run through this workspace. Credentials stay on the server; case data is held in memory.':'Phone analysis, profile leads, imports, exports and selected Wikidata searches work here. Open the cloud workspace for other collectors.';
tools();render();
