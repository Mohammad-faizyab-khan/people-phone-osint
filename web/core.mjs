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
