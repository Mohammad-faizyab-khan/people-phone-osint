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
from job_queue import Jobs

ROOT=Path(__file__).resolve().parent
WEB=ROOT/'web'
CATALOG=json.loads((WEB/'catalog.json').read_text(encoding='utf-8'))
CONFIG={'numverify':['NUMVERIFY_KEY'],'twilio':['TWILIO_ACCOUNT_SID','TWILIO_AUTH_TOKEN'],'vonage':['VONAGE_JWT']}
BUSY=threading.BoundedSemaphore(2)
CLI_PACKAGES={'sherlock':'sherlock_project','maigret':'maigret','socialanalyzer':'social-analyzer','nexfil':'nexfil'}
PLATFORMS=['GitHub','GitLab','Codeberg','Bitbucket','Keybase','Dev.to','Medium','HackerNews','Docker Hub','PyPI','Replit','HackerRank','LeetCode','Codewars','Kaggle','Hugging Face']

def child_environment(directory):
    allowed=('PATH','SystemRoot','WINDIR','COMSPEC','PATHEXT','LANG','LC_ALL','SSL_CERT_FILE','SSL_CERT_DIR')
    env={k:os.environ[k] for k in allowed if k in os.environ}
    home=Path(directory)/'home';home.mkdir(exist_ok=True)
    env.update(HOME=str(home),USERPROFILE=str(home),TEMP=str(directory),TMP=str(directory),PYTHONIOENCODING='utf-8',PYTHONUTF8='1',NO_COLOR='1')
    return env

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
    allowed={c['id'] for c in CATALOG if c['mode'] in ('api','cli','dataset')}
    if not isinstance(providers,list) or not all(isinstance(p,str) and p in allowed for p in providers) or len(providers)>20:raise ValueError('Choose supported collectors.')
    if not any(out[k] for k in ('phone','username','name')):raise ValueError('Enter at least one identifier.')
    out['providers']=list(dict.fromkeys(providers));return out

def capability(c):
    mode=c['mode'];missing=[k for k in CONFIG.get(c['id'],[]) if not os.environ.get(k)]
    if mode=='import':return 'REPORT_IMPORT'
    if c.get('account_service') and os.environ.get('FREE_ONLY','1')=='1':return 'FREE_MODE_DISABLED'
    if mode=='cli':
        if os.environ.get('ENABLE_CLI')!='1':return 'CLI_DISABLED'
        if c['id']=='reconng' and os.name=='nt':return 'LINUX_RUNTIME_REQUIRED'
        if c['id']=='phoneinfoga':return 'READY' if (ROOT/'.tools/bin'/('phoneinfoga.exe' if os.name=='nt' else 'phoneinfoga')).is_file() or shutil.which('phoneinfoga') else 'NOT_INSTALLED'
        if c['id'] in CLI_PACKAGES:return 'READY' if importlib.util.find_spec(CLI_PACKAGES[c['id']]) else 'NOT_INSTALLED'
        source=ROOT/'.tools'/c['id']
        return 'READY' if source.is_dir() else 'NOT_INSTALLED'
    return 'NEEDS_CREDENTIALS' if missing else 'READY'

def run_cli(tool,ctx):
    with tempfile.TemporaryDirectory(prefix='people-phone-') as tmp:
        if tool=='sherlock':cmd=[sys.executable,'-m','sherlock_project',ctx['username'],'--site','GitHub','--site','GitLab','--site','Codeberg','--site','Bitbucket','--site','Keybase','--site','Dev.to','--site','Medium','--timeout','8','--no-color','--txt','--output',str(Path(tmp)/'result.txt')]
        elif tool=='maigret':cmd=[sys.executable,'-m','maigret',ctx['username'],'--site','GitHub','--site','GitLab','--site','Codeberg','--site','Bitbucket','--site','Keybase','--no-recursion','--no-extracting','--no-autoupdate','--no-color','--no-progressbar','--dns-resolver','threaded','--retries','0','--timeout','8','--max-connections','3','--json','simple','--folderoutput',tmp]
        elif tool=='phoneinfoga':
            binary=ROOT/'.tools/bin'/('phoneinfoga.exe' if os.name=='nt' else 'phoneinfoga')
            cmd=[str(binary) if binary.is_file() else 'phoneinfoga','scan','-n',ctx['phone']]
        else:cmd=[sys.executable,str(ROOT/'cli_bridge.py'),tool,ctx['phone'] if tool in ('phunter','searchphone','spiderfoot') else ctx['username'],ctx.get('region','PK')]
        try:p=subprocess.run(cmd,cwd=tmp,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90,shell=False,env=child_environment(tmp))
        except subprocess.TimeoutExpired:raise ProviderError('TIMEOUT','Collector exceeded its 90 second limit.') from None
        if p.returncode:raise ProviderError('TOOL_ERROR','Collector failed. Check the installed version and provider configuration.')
        files={f.name:f.read_text(encoding='utf-8',errors='replace')[:100000] for f in Path(tmp).rglob('*') if f.is_file() and f.stat().st_size<500000}
        output=re.sub(r'\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))','',p.stdout)
        parsed=None
        if 'SIGNAL_DESK_RESULT=' in output:
            try:parsed=json.loads(output.rsplit('SIGNAL_DESK_RESULT=',1)[1].strip())
            except ValueError:pass
        return {'output':output[:100000],'structured':parsed,'files':files,'interpretation':'Candidate findings, not confirmed identities. Coverage errors are not evidence of absence.'}

def check_username_rules(username):
    rules=json.loads((WEB/'vendor/whatsmyname-public.json').read_text(encoding='utf-8'))['sites']
    def check(rule):
        url=rule['uri_check'].replace('{account}',quote(username,safe=''))
        result={'platform':rule['name'],'url':url,'status':'UNVERIFIED_RESPONSE'}
        try:
            req=Request(url,headers={'User-Agent':'SignalDesk/1.1 public-profile research'})
            with urlopen(req,timeout=8) as response:code=response.status;body=response.read(300000).decode('utf-8',errors='replace')
            if any(t in body.lower() for t in ('verify you are human','cf-chl-','captcha')):result['status']='BLOCKED'
            elif rule.get('m_string') and rule['m_string'] in body:result['status']='NOT_FOUND_AT_CHECK'
            elif code==rule.get('e_code') and rule.get('e_string') and rule['e_string'] in body:result['status']='CANDIDATE_FOUND'
        except HTTPError as e:result['status']={404:'NOT_FOUND_AT_CHECK',403:'ACCESS_DENIED',429:'RATE_LIMITED'}.get(e.code,'HTTP_ERROR')
        except (URLError,TimeoutError,OSError):result['status']='NETWORK_ERROR'
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:return {'checks':list(pool.map(check,rules)),'dataset_status':'Archived; rule results remain unverified.'}

def collect(tool,ctx):
    c=next(c for c in CATALOG if c['id']==tool)
    result={'id':tool,'source':c['name'],'collected_at':stamp(),'source_url':c['url']}
    state=capability(c)
    if state!='READY':return {**result,'status':state,'message':c['note']}
    if not ctx.get(c['input']):return {**result,'status':'MISSING_INPUT','message':f"Enter {c['input']} for this collector."}
    try:
        phone=quote(ctx['phone'],safe='');name=ctx['name']
        if c['mode']=='cli':data=run_cli(tool,ctx)
        elif tool=='whatsmyname':data=check_username_rules(ctx['username'])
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
            raw=request_json('https://pub.orcid.org/v3.0/expanded-search/?'+urlencode({'q':q,'rows':5}))
            data=[{k:r.get(k) for k in ('orcid-id','given-names','family-names','institution-name')} for r in (raw.get('expanded-result') or [])]
        elif tool=='openalex':
            raw=request_json('https://api.openalex.org/authors?'+urlencode({'search':name,'per-page':5}))
            data=[{'id':r.get('id'),'name':r.get('display_name'),'orcid':r.get('orcid'),'works_count':r.get('works_count'),'institutions':[i.get('display_name') for i in (r.get('last_known_institutions') or [])]} for r in raw.get('results',[])]
        if c['mode']=='cli':
            partial=any(word in data['output'].lower() for word in ('access denied','too many errors','connection error','captcha','error:','failed','no api key','not configured'))
            if isinstance(data.get('structured'),dict):
                observations=data['structured'].get('requests',[])
                partial=partial or any(r.get('error') or r.get('status') not in (200,404) for r in observations)
            return {**result,'status':'PARTIAL' if partial else 'COMPLETED_UNVERIFIED','data':data}
        if c['mode']=='dataset':return {**result,'status':'PARTIAL' if any(x['status'] in ('BLOCKED','ACCESS_DENIED','RATE_LIMITED','NETWORK_ERROR','HTTP_ERROR') for x in data['checks']) else 'COMPLETED_UNVERIFIED','data':data}
        return {**result,'status':'OK' if data else 'NO_RESULTS','data':data}
    except ProviderError as e:return {**result,'status':e.status,'message':str(e)}
    except Exception:return {**result,'status':'INVALID_RESPONSE','message':'Collector returned an unexpected response.'}

JOBS=Jobs(collect)

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(WEB),**kwargs)
    def log_message(self,*args):pass # Do not log identifiers or request bodies.
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Cache-Control','no-store');super().end_headers()
    def send_json(self,data,status=200):
        raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.path=='/api/health':return self.send_json({'ok':True,'free_only':os.environ.get('FREE_ONLY','1')=='1','collectors':[{**c,'state':capability(c)} for c in CATALOG]})
        if re.fullmatch(r'/api/jobs/[0-9a-f]{32}',self.path):
            job=JOBS.read(self.path.rsplit('/',1)[1],self.headers.get('X-Job-Token',''))
            return self.send_json(job if job else {'error':'Job not found'},200 if job else 404)
        if self.path.startswith('/api/'):return self.send_json({'error':'Not found'},404)
        return super().do_GET()
    def do_POST(self):
        if self.path not in ('/api/run','/api/jobs'):return self.send_json({'error':'Not found'},404)
        # Same-origin only, including Codespaces port forwarding. No browser cross-origin API keys.
        origin=self.headers.get('Origin')
        if origin and urlsplit(origin).netloc!=self.headers.get('Host'):return self.send_json({'error':'Cross-origin requests are not accepted.'},403)
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send_json({'error':'Use application/json.'},415)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=8192:raise ValueError('Request must be between 1 byte and 8 KB.')
            ctx=validate(json.loads(self.rfile.read(length)))
        except (ValueError,UnicodeError):return self.send_json({'error':'Invalid request. Confirm consent, identifiers and collector selection.'},400)
        if self.path=='/api/jobs':
            try:
                ident,token=JOBS.start(ctx['providers'],ctx)
                return self.send_json({'job':ident,'token':token},202)
            except RuntimeError as e:return self.send_json({'error':str(e)},429)
        if not BUSY.acquire(blocking=False):return self.send_json({'error':'Two runs are already active. Try again shortly.'},429)
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(partial(collect,ctx=ctx),ctx['providers']))
            self.send_json({'created_at':stamp(),'results':results,'note':'Public candidate findings require manual verification. No case was stored on this server.'})
        finally:BUSY.release()
    def do_DELETE(self):
        if not re.fullmatch(r'/api/jobs/[0-9a-f]{32}',self.path):return self.send_json({'error':'Not found'},404)
        ok=JOBS.cancel(self.path.rsplit('/',1)[1],self.headers.get('X-Job-Token',''))
        return self.send_json({'cleared':ok},200 if ok else 404)

if __name__=='__main__':
    host=os.environ.get('BIND_HOST','127.0.0.1');port=int(os.environ.get('PORT','8787'))
    print(f'People & Phone workbench: http://{host}:{port}',flush=True)
    ThreadingHTTPServer((host,port),Handler).serve_forever()
