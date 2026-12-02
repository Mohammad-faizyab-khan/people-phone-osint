export function phoneFacts(value, region, lib) {
  if (!value.trim()) return null;
  if (value.length > 64 || !/^[+\d\s().-]+$/.test(value)) throw new Error('Enter a phone number using digits and an optional + country code.');
  const p=lib.parsePhoneNumberFromString(value,region);
  if (!p) throw new Error('This number could not be parsed. Include its country code.');
  return {e164:p.number,international:p.formatInternational(),national:p.formatNational(),country:p.country||'Non-geographic',possible:p.isPossible(),valid:p.isValid(),type:p.getType()||'Unknown',meaning:'Numbering-plan metadata only. Valid format does not prove assignment, reachability, ownership or current location.'};
}
export function validateUsername(value) {
  const v=value.trim();
  if(v && !/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(v)) throw new Error('Use a username of 1–64 letters, digits, dots, underscores or hyphens.');
  return v;
}
export function safeURL(value) {
  try { const u=new URL(value);return ['https:','http:'].includes(u.protocol)&&!u.username&&!u.password ? u.href:null; } catch { return null; }
}
export function profileLinks(username) {
  const u=validateUsername(username); if(!u)return [];
  const e=encodeURIComponent(u);
  return [['GitHub',`https://github.com/${e}`],['GitLab',`https://gitlab.com/${e}`],['Codeberg',`https://codeberg.org/${e}`],['Reddit',`https://www.reddit.com/user/${e}/`],['Keybase',`https://keybase.io/${e}`]].map(([source,url])=>({source,url,status:'UNVERIFIED_LINK'}));
}
export function csvCell(value) {const s=String(value??'');return '"'+(/^[\s]*[=+@\-]/.test(s)?"'":'')+s.replaceAll('"','""')+'"';}
export async function wikidataSearch(name,fetcher=fetch) {
  if(typeof name!=='string'||name.trim().length<2||name.length>120)throw Error('Enter a public professional name of 2–120 characters.');
  const url='https://www.wikidata.org/w/api.php?'+new URLSearchParams({origin:'*',action:'wbsearchentities',search:name.trim(),language:'en',format:'json',type:'item',limit:'5'});
  const response=await fetcher(url,{signal:AbortSignal.timeout(15000)});
  if(!response.ok)throw Error(`Wikidata returned HTTP ${response.status}.`);
  const raw=await response.json();if(!Array.isArray(raw.search))throw Error('Unexpected Wikidata response.');
  return {id:'wikidata',source:'Wikidata',collected_at:new Date().toISOString(),source_url:'https://www.wikidata.org/wiki/Wikidata:Data_access',status:raw.search.length?'OK':'NO_RESULTS',data:raw.search.map(r=>({id:r.id,label:r.label,description:r.description,url:'https://www.wikidata.org/wiki/'+encodeURIComponent(r.id)}))};
}
export async function publicSearch(provider,name,fetcher=fetch) {
  if(provider==='wikidata')return wikidataSearch(name,fetcher);
  if(!['orcid','openalex'].includes(provider)||typeof name!=='string'||name.trim().length<2||name.length>120)throw Error('Enter a public name of 2–120 characters and choose a supported provider.');
  const url=provider==='orcid'?'https://pub.orcid.org/v3.0/expanded-search/?'+new URLSearchParams({q:'given-and-family-names:"'+name.replace(/["\\]/g,' ')+'"',rows:'5'}):'https://api.openalex.org/authors?'+new URLSearchParams({search:name,'per-page':'5'});
  const response=await fetcher(url,{headers:{Accept:'application/json'},signal:AbortSignal.timeout(15000)});if(!response.ok)throw Error(`${provider} returned HTTP ${response.status}.`);
  const raw=await response.json();let data;
  if(provider==='orcid'){
    if(!('expanded-result' in raw))throw Error('Unexpected ORCID response.');
    data=(raw['expanded-result']||[]).map(r=>({id:r['orcid-id'],name:[r['given-names'],r['family-names']].filter(Boolean).join(' '),institutions:r['institution-name'],url:'https://orcid.org/'+encodeURIComponent(r['orcid-id'])}));
  }else{
    if(!Array.isArray(raw.results))throw Error('Unexpected OpenAlex response.');
    data=raw.results.map(r=>({url:r.id,name:r.display_name,orcid:r.orcid,works_count:r.works_count,institutions:(r.last_known_institutions||[]).map(i=>i.display_name)}));
  }
  return {id:provider,source:provider==='orcid'?'ORCID':'OpenAlex',collected_at:new Date().toISOString(),status:data.length?'OK':'NO_RESULTS',data};
}
export function parseCSV(text) {
  const rows=[];let row=[],cell='',quoted=false;
  for(let i=0;i<text.length;i++){let c=text[i];if(c==='"'){if(quoted&&text[i+1]==='"'){cell+='"';i++;}else quoted=!quoted;}else if(c===','&&!quoted){row.push(cell);cell='';}else if(c==='\n'&&!quoted){row.push(cell.replace(/\r$/,''));rows.push(row);row=[];cell='';}else cell+=c;}
  if(quoted)throw new Error('Unclosed quote in CSV.');
  if(cell||row.length){row.push(cell.replace(/\r$/,''));rows.push(row);}return rows;
}
export function importEvidence(text, name, source) {
  if(text.length>2_000_000) throw new Error('Import files must be under 2 MB.');
  let data;
  if(/\.json$/i.test(name))data=JSON.parse(text);
  else if(/\.csv$/i.test(name)){const rows=parseCSV(text);const header=rows.shift()||[];data=rows.map(row=>Object.fromEntries(header.map((k,i)=>[k,row[i]??''])));}
  else if(/\.txt$/i.test(name))data={text};else throw new Error('Choose a JSON, CSV or TXT export.');
  return {source,status:'IMPORTED_UNVERIFIED',imported_at:new Date().toISOString(),filename:name,data};
}
export function reportCSV(report) {
  const rows=[['source','status','collected_at','evidence']];
  if(report.phone)rows.push(['Local numbering metadata','OFFLINE',report.created_at,JSON.stringify(report.phone)]);
  for(const item of [...(report.links||[]),...(report.results||[]),...(report.imports||[])])rows.push([item.source||item.id,item.status,item.collected_at||item.imported_at||report.created_at,JSON.stringify(item.data??item.url??item)]);
  return rows.map(row=>row.map(csvCell).join(',')).join('\r\n');
}
export function candidateLinks(report) {
  const found=new Map();let visited=0;
  function add(url,source,status='UNVERIFIED'){
    const safe=safeURL(url);if(!safe)return;
    const u=new URL(safe);if([...u.searchParams.keys()].some(k=>/token|key|password|secret/i.test(k)))return;
    u.hash='';const key=u.href.replace(/\/$/,'');const item=found.get(key)||{url:u.href,sources:[],status:'UNVERIFIED'};
    if(!item.sources.includes(source))item.sources.push(source);found.set(key,item);
  }
  function walk(value,source,depth=0){
    if(depth>12||++visited>20000||value==null)return;
    if(Array.isArray(value)){for(const item of value)walk(item,source,depth+1);return;}
    if(typeof value==='object'){
      if(value.error||typeof value.status==='number'&&value.status>=400)return;
      if(value.status&&/NOT_FOUND|NOT-FOUND|ERROR|DENIED|BLOCKED|RATE_LIMITED|FAILED|NONE/.test(value.status))return;
      for(const [k,v] of Object.entries(value)){
        if(k==='requests'||k.endsWith('.log')||(k==='output'&&value.structured))continue;
        if(typeof v==='string'&&/^(url|link|profile_url|uri)$/i.test(k))add(v,source);
        else walk(v,source,depth+1);
      }
    }else if(typeof value==='string'){
      if(value.trim().startsWith('{')||value.trim().startsWith('[')){try{walk(JSON.parse(value),source,depth+1);return;}catch{}}
      const user=report.inputs?.username;
      if(user)for(const match of value.matchAll(/https:\/\/[^\s<>"'\x1b]+/g))if(match[0].toLowerCase().includes(encodeURIComponent(user).toLowerCase()))add(match[0],source);
    }
  }
  for(const r of report.links||[])add(r.url,r.source);
  for(const r of [...(report.results||[]),...(report.imports||[])])walk(r.data,r.source||r.id);
  return [...found.values()].slice(0,300);
}
export function exchangeCSV(report) {
  const rows=[['Entity Type','URL','Evidence Source','Collected At','Verification']];
  for(const link of candidateLinks(report))rows.push(['Website',link.url,link.sources.join('; '),report.created_at,'UNVERIFIED']);
  return rows.map(r=>r.map(csvCell).join(',')).join('\r\n');
}
export function evidenceGraph(report) {
  const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&apos;');
  const links=candidateLinks(report),sources=[...new Set(links.flatMap(x=>x.sources))];
  let xml='<?xml version="1.0" encoding="UTF-8"?><graphml xmlns="http://graphml.graphdrawing.org/xmlns"><key id="label" for="node" attr.name="label" attr.type="string"/><key id="kind" for="node" attr.name="kind" attr.type="string"/><graph id="evidence" edgedefault="directed">';
  sources.forEach((s,i)=>xml+=`<node id="s${i}"><data key="label">${esc(s)}</data><data key="kind">source</data></node>`);
  links.forEach((l,i)=>{xml+=`<node id="u${i}"><data key="label">${esc(l.url)}</data><data key="kind">unverified URL</data></node>`;for(const s of l.sources)xml+=`<edge source="s${sources.indexOf(s)}" target="u${i}"/>`;});
  return xml+'</graph></graphml>';
}
export function restoreCase(text) {
  const data=JSON.parse(text);
  if(data.schema!=='signal-desk/1'||!data.inputs||typeof data.inputs!=='object'||!Array.isArray(data.links)||!Array.isArray(data.results)||!Array.isArray(data.imports))throw Error('This is not a supported Signal Desk case. Use tool-report import for other files.');
  if(data.inputs.username)validateUsername(data.inputs.username);
  for(const key of ['phone','region','username','name'])if(data.inputs[key]!==undefined&&(typeof data.inputs[key]!=='string'||data.inputs[key].length>120))throw Error('Invalid saved case inputs.');
  if(data.phone){for(const key of ['e164','international','national','country','type','meaning'])if(typeof data.phone[key]!=='string')throw Error('Invalid saved phone metadata.');}
  data.links=data.links.filter(l=>safeURL(l.url));return data;
}
