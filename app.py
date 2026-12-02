"""Same-origin research workbench. No stored cases, arbitrary URLs or shell execution."""
from __future__ import annotations
import base64, concurrent.futures, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen
import phonenumbers

ROOT=Path(__file__).resolve().parent
WEB=ROOT/'web'
CATALOG=json.loads((WEB/'catalog.json').read_text(encoding='utf-8'))
CONFIG={'numverify':['NUMVERIFY_KEY'],'twilio':['TWILIO_ACCOUNT_SID','TWILIO_AUTH_TOKEN'],'vonage':['VONAGE_JWT'],'orcid':['ORCID_TOKEN'],'openalex':['OPENALEX_KEY']}
BUSY=threading.BoundedSemaphore(2)

def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

class ProviderError(Exception):
    def __init__(self,status,message):self.status=status;super().__init__(message)

def request_json(url,headers=None,payload=None):
    hdr={'User-Agent':'PeoplePhoneWorkbench/1.0 (public metadata research)','Accept':'application/json',**(headers or {})}
    if payload is not None:hdr['Content-Type']='application/json'
    req=Request(url,data=json.dumps(payload).encode() if payload is not None else None,headers=hdr)
    try:
        with urlopen(req,timeout=15) as response:
            raw=response.read(1_000_001)
            if len(raw)>1_000_000:raise ProviderError('RESPONSE_TOO_LARGE','Provider response exceeded 1 MB.')
            return json.loads(raw)
    except HTTPError as e:
        raise ProviderError({401:'AUTH_ERROR',403:'ACCESS_DENIED',404:'NOT_FOUND',429:'RATE_LIMITED'}.get(e.code,'HTTP_ERROR'),f'Provider returned HTTP {e.code}.') from None
    except (URLError,TimeoutError,OSError):raise ProviderError('NETWORK_ERROR','Provider could not be reached.') from None
    except (ValueError,UnicodeDecodeError):raise ProviderError('INVALID_RESPONSE','Provider did not return valid JSON.') from None

def validate(payload):
    if not isinstance(payload,dict):raise ValueError('Expected a JSON object.')
    if payload.get('consent') is not True:raise ValueError('Confirm consent before running checks.')
    if set(payload)-{'phone','region','username','name','providers','consent'}:raise ValueError('Unsupported input fields.')
    out={}
    for k,limit in [('phone',64),('username',64),('name',120),('region',2)]:
        v=payload.get(k,'')
        if not isinstance(v,str) or len(v)>limit:raise ValueError(f'Invalid {k}.')
        out[k]=v.strip()
    if out['username'] and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}',out['username']):raise ValueError('Invalid username.')
    if out['name'] and (len(out['name'])<2 or any(ord(c)<32 for c in out['name'])):raise ValueError('Invalid public professional name.')
    if out['region'] and not re.fullmatch('[A-Z]{2}',out['region']):raise ValueError('Invalid country code.')
    if out['phone']:
        if not re.fullmatch(r'[+\d\s().-]+',out['phone']):raise ValueError('Invalid phone characters.')
        try:
            p=phonenumbers.parse(out['phone'],out['region'] or None)
            if not phonenumbers.is_possible_number(p):raise ValueError('Phone length is not possible.')
            out['phone']=phonenumbers.format_number(p,phonenumbers.PhoneNumberFormat.E164)
        except phonenumbers.NumberParseException:raise ValueError('Phone number could not be parsed.') from None
    providers=payload.get('providers',[])
    allowed={c['id'] for c in CATALOG if c['mode'] in ('api','cli')}
    if not isinstance(providers,list) or not all(isinstance(p,str) and p in allowed for p in providers) or len(providers)>9:raise ValueError('Choose up to nine supported collectors.')
    if not any(out[k] for k in ('phone','username','name')):raise ValueError('Enter at least one identifier.')
    out['providers']=list(dict.fromkeys(providers));return out

def capability(c):
    mode=c['mode'];missing=[k for k in CONFIG.get(c['id'],[]) if not os.environ.get(k)]
    if mode=='import':return 'REPORT_IMPORT'
    if mode=='cli':
        if os.environ.get('ENABLE_CLI')!='1':return 'CLI_DISABLED'
        if c['id']=='phoneinfoga':return 'READY' if shutil.which('phoneinfoga') else 'NOT_INSTALLED'
        return 'READY' if importlib.util.find_spec('sherlock_project' if c['id']=='sherlock' else 'maigret') else 'NOT_INSTALLED'
    return 'NEEDS_CREDENTIALS' if missing else 'READY'

def run_cli(tool,ctx):
    with tempfile.TemporaryDirectory(prefix='people-phone-') as tmp:
        if tool=='sherlock':cmd=[sys.executable,'-m','sherlock_project',ctx['username'],'--site','GitHub','--site','GitLab','--timeout','8','--no-color','--output',str(Path(tmp)/'result.txt')]
        elif tool=='maigret':cmd=[sys.executable,'-m','maigret',ctx['username'],'--site','GitHub','--site','GitLab','--no-recursion','--no-extracting','--no-autoupdate','--no-color','--no-progressbar','--dns-resolver','threaded','--retries','0','--timeout','8','--max-connections','2','--json','simple','--folderoutput',tmp]
        else:cmd=['phoneinfoga','scan','-n',ctx['phone']]
        try:p=subprocess.run(cmd,cwd=tmp,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90,shell=False,env={**os.environ,'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1'})
        except subprocess.TimeoutExpired:raise ProviderError('TIMEOUT','Collector exceeded its 90 second limit.') from None
        if p.returncode:raise ProviderError('TOOL_ERROR','Collector failed. Check the installed version and provider configuration.')
        files={f.name:f.read_text(encoding='utf-8',errors='replace')[:100000] for f in Path(tmp).rglob('*') if f.is_file() and f.stat().st_size<500000}
        return {'output':p.stdout[:100000],'files':files,'interpretation':'Candidate findings, not confirmed identities.'}

def collect(tool,ctx):
    c=next(c for c in CATALOG if c['id']==tool)
    result={'id':tool,'source':c['name'],'collected_at':stamp(),'source_url':c['url']}
    state=capability(c)
    if state!='READY':return {**result,'status':state,'message':c['note']}
    if not ctx.get(c['input']):return {**result,'status':'MISSING_INPUT','message':f"Enter {c['input']} for this collector."}
    try:
        phone=quote(ctx['phone'],safe='');name=ctx['name']
        if c['mode']=='cli':data=run_cli(tool,ctx)
        elif tool=='twilio':
            auth=base64.b64encode((os.environ['TWILIO_ACCOUNT_SID']+':'+os.environ['TWILIO_AUTH_TOKEN']).encode()).decode()
            raw=request_json('https://lookups.twilio.com/v2/PhoneNumbers/'+phone,{'Authorization':'Basic '+auth})
            data={k:raw.get(k) for k in ('phone_number','national_format','country_code','valid','validation_errors')}
        elif tool=='numverify':
            raw=request_json('https://apilayer.net/api/validate?'+urlencode({'access_key':os.environ['NUMVERIFY_KEY'],'number':ctx['phone']}))
            if raw.get('success') is False or 'error' in raw:raise ProviderError('PROVIDER_ERROR','Numverify rejected the request. Check credentials, HTTPS access and quota.')
            data={k:raw.get(k) for k in ('valid','international_format','country_code','carrier','line_type')}
        elif tool=='vonage':
            raw=request_json('https://api-eu.vonage.com/identity-insights/v1/requests',{'Authorization':'Bearer '+os.environ['VONAGE_JWT']},{'phone_number':ctx['phone'].lstrip('+'),'insights':{'format':{}}})
            data=raw.get('insights',{}).get('format',{})
            if data.get('status',{}).get('code')!='OK':raise ProviderError('PROVIDER_ERROR','Vonage format insight was not successful.')
        elif tool=='wikidata':
            raw=request_json('https://www.wikidata.org/w/api.php?'+urlencode({'action':'wbsearchentities','search':name,'language':'en','format':'json','type':'item','limit':5}))
            if 'error' in raw:raise ProviderError('PROVIDER_ERROR','Wikidata rejected the query.')
            data=[{'id':r['id'],'label':r.get('label'),'description':r.get('description'),'url':'https://www.wikidata.org/wiki/'+r['id']} for r in raw.get('search',[])]
        elif tool=='orcid':
            q='given-and-family-names:"'+name.replace('"',' ')+'"'
            raw=request_json('https://pub.orcid.org/v3.0/expanded-search/?'+urlencode({'q':q,'rows':5}),{'Authorization':'Bearer '+os.environ['ORCID_TOKEN']})
            data=[{k:r.get(k) for k in ('orcid-id','given-names','family-names','institution-name')} for r in (raw.get('expanded-result') or [])]
        elif tool=='openalex':
            raw=request_json('https://api.openalex.org/authors?'+urlencode({'search':name,'per-page':5,'api_key':os.environ['OPENALEX_KEY']}))
            data=[{'id':r.get('id'),'name':r.get('display_name'),'orcid':r.get('orcid'),'works_count':r.get('works_count'),'institutions':[i.get('display_name') for i in r.get('last_known_institutions',[])]} for r in raw.get('results',[])]
        if c['mode']=='cli':
            partial=any(word in data['output'].lower() for word in ('access denied','too many errors','connection error','captcha'))
            return {**result,'status':'PARTIAL' if partial else 'COMPLETED_UNVERIFIED','data':data}
        return {**result,'status':'OK' if data else 'NO_RESULTS','data':data}
    except ProviderError as e:return {**result,'status':e.status,'message':str(e)}
    except Exception:return {**result,'status':'INVALID_RESPONSE','message':'Collector returned an unexpected response.'}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(WEB),**kwargs)
    def log_message(self,*args):pass # Do not log identifiers or request bodies.
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Cache-Control','no-store');super().end_headers()
    def send_json(self,data,status=200):
        raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.path=='/api/health':return self.send_json({'ok':True,'collectors':[{**c,'state':capability(c)} for c in CATALOG]})
        if self.path.startswith('/api/'):return self.send_json({'error':'Not found'},404)
        return super().do_GET()
    def do_POST(self):
        if self.path!='/api/run':return self.send_json({'error':'Not found'},404)
        # Same-origin only, including Codespaces port forwarding. No browser cross-origin API keys.
        origin=self.headers.get('Origin')
        if origin and urlsplit(origin).netloc!=self.headers.get('Host'):return self.send_json({'error':'Cross-origin requests are not accepted.'},403)
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_json({'error':'Use application/json.'},415)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=8192:raise ValueError('Request must be between 1 byte and 8 KB.')
            ctx=validate(json.loads(self.rfile.read(length)))
        except (ValueError,UnicodeError):return self.send_json({'error':'Invalid request. Confirm consent, identifiers and collector selection.'},400)
        if not BUSY.acquire(blocking=False):return self.send_json({'error':'Two runs are already active. Try again shortly.'},429)
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(partial(collect,ctx=ctx),ctx['providers']))
            self.send_json({'created_at':stamp(),'results':results,'note':'Public candidate findings require manual verification. No case was stored on this server.'})
        finally:BUSY.release()

if __name__=='__main__':
    host=os.environ.get('BIND_HOST','127.0.0.1');port=int(os.environ.get('PORT','8787'))
    print(f'People & Phone workbench: http://{host}:{port}',flush=True)
    ThreadingHTTPServer((host,port),Handler).serve_forever()
