"""Constrained adapters for upstream public-source methods. No AI, login or browser bypass."""
import asyncio,contextlib,importlib,importlib.util,io,json,os,runpy,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
tool,subject=sys.argv[1:3]
tmp=Path.cwd()
SAFE_SITES={'github','gitlab','codeberg','keybase','dev.to','medium','hackernews','stackoverflow','bitbucket','pypi','dockerhub','npm','reddit'}
OBSERVED=[]

def emit(value):
    value.setdefault('requests',OBSERVED)
    print('\nSIGNAL_DESK_RESULT='+json.dumps(value,ensure_ascii=True))

def secure_requests():
    import requests
    original=requests.sessions.Session.request
    def secure(self,method,url,*args,**kwargs):
        if not str(url).startswith('https://'):raise ValueError('Adapter requires HTTPS.')
        kwargs['verify']=True
        if tool=='reconng' and str(url)=='https://raw.githubusercontent.com/WebBreacher/WhatsMyName/main/wmn-data.json':
            r=requests.Response();r.status_code=200;r._content=(ROOT/'web/vendor/whatsmyname-public.json').read_bytes();r.url=url;OBSERVED.append({'url':str(url),'status':200,'cached_dataset':True});return r
        try:
            response=original(self,method,url,*args,**kwargs);OBSERVED.append({'url':str(url).split('?')[0],'status':response.status_code});return response
        except Exception as e:OBSERVED.append({'url':str(url).split('?')[0],'error':type(e).__name__});raise
    requests.sessions.Session.request=secure

def module_file(name,file):
    spec=importlib.util.spec_from_file_location(name,file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

secure_requests()
if tool=='searchphone':
    # Use only documented free methods, not the all-sources routine or breach lookup.
    mod=module_file('signal_searchphone',ROOT/'.tools/searchphone/search_phone.py')
    client=mod.PhoneOSINT()
    client.api_keys={key:'' for key in client.api_keys}
    import requests
    observed=[];original=requests.sessions.Session.request
    def tracked(self,method,url,*args,**kw):
        try:
            r=original(self,method,url,*args,**kw);observed.append({'url':str(url),'status':r.status_code});return r
        except Exception as e:observed.append({'url':str(url),'error':type(e).__name__});raise
    requests.sessions.Session.request=tracked
    data={'numbering_metadata':client.validate_phone(subject,sys.argv[3] if len(sys.argv)>3 else 'PK'),'duckduckgo':client.search_duckduckgo(subject),'reddit':client.search_reddit(subject),'requests':observed,'coverage':'Free methods only: numbering metadata, DuckDuckGo Instant Answer and Reddit public search. No Google, GitHub token, paid lookup or breach endpoint.'}
    emit(data)
elif tool=='phunter':
    source=ROOT/'.tools/phunter';sys.path.insert(0,str(source));os.chdir(source)
    from lib.lookup import lookup
    from lib.Requests import Request
    original_get=Request.get
    async def monitored(self):
        r=await original_get(self);OBSERVED.append({'url':self.url,'status':r.status_code});return r
    Request.get=monitored
    async def unavailable(*args,**kw):print('SKIPPED: directory scraping and binary spam verdicts are outside this adapter.')
    # Keep upstream parsing/reputation; omit fragile private-directory and spam verdict helpers.
    lookup.__globals__['free']=unavailable;lookup.__globals__['spamcalls']=unavailable
    asyncio.run(lookup(subject))
    emit({'coverage':'Upstream numbering metadata and reputation only. Country-prefix lists are not current physical location. No directory or account-registration checks.'})
elif tool=='socialanalyzer':
    mod=importlib.import_module('social-analyzer.__main__')
    result=mod.SocialAnalyzer(silent=True).run_as_object(username=subject,websites='github gitlab keybase',mode='fast',method='find',output='json',options='link,rate',profiles='all',timeout=8,ret=True,silent=True)
    emit({'profiles':result,'coverage':'Public profile detection only. TLS verification is enforced; no screenshots, extraction or AI inference.'})
elif tool=='nexfil':
    # Use the original checker functions against a curated subset, without its browser launcher.
    import aiohttp,nexfil,nexfil.share
    from nexfil.method import test_method
    from nexfil.string_case import test_string
    from nexfil.redirect import test_redirect
    from nexfil.api import test_api
    from nexfil.alt import test_alt
    from nexfil.url import test_url
    nexfil.share.LOG_FILE_PATH=str(tmp/'nexfil.log')
    rows=json.loads((Path(nexfil.__file__).parent/'url_store.json').read_text(encoding='utf-8'))
    from urllib.parse import urlsplit
    domains={'github.com','gitlab.com','codeberg.org','keybase.io','dev.to','medium.com','bitbucket.org','pypi.org','hub.docker.com','www.npmjs.com','www.reddit.com','reddit.com'}
    rows=[r for r in rows if urlsplit(r.get('url','')).hostname in domains and r.get('test') not in ('headless','subdomain')][:12]
    async def run():
        checked=[]
        trace=aiohttp.TraceConfig()
        async def received(session,context,params):OBSERVED.append({'url':str(params.url),'status':params.response.status})
        async def failed(session,context,params):OBSERVED.append({'url':str(params.url),'error':type(params.exception).__name__})
        trace.on_request_end.append(received)
        trace.on_request_exception.append(failed)
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=True,limit=3),timeout=aiohttp.ClientTimeout(total=10),trace_configs=[trace]) as session:
            for row in rows:
                url=row['url'].format(subject);kind=row.get('test');data=row.get('data')
                try:
                    if not url.startswith('https://'):continue
                    if kind=='method':await test_method(session,False,'',url)
                    elif kind=='string':await test_string(session,False,'',url,data)
                    elif kind=='redirect':await test_redirect(session,False,'',url)
                    elif kind=='api':await test_api(session,False,'',url,data.format(subject))
                    elif kind=='alt':await test_alt(session,False,'',url,data.format(subject))
                    else:
                        async with session.head(url,allow_redirects=True) as response:
                            if response.status==200:await test_url(response.url)
                    checked.append({'url':url,'state':'CHECK_COMPLETED_UNVERIFIED'})
                except Exception as e:checked.append({'url':url,'state':'ERROR','reason':type(e).__name__})
        successful={r['url'] for r in OBSERVED if r.get('status')==200}
        return {'candidates':[str(u) for u in nexfil.share.found if str(u) in successful],'checks':checked,'coverage':'Curated public platforms using upstream NExfil checker functions. No browser automation; certificate verification enabled. A checker result is not proof of ownership.'}
    emit(asyncio.run(run()))
elif tool=='spiderfoot':
    import hashlib,types
    sys.path.insert(0,str(ROOT/'.tools/spiderfoot'))
    from spiderfoot import SpiderFootEvent
    from modules.sfp_phone import sfp_phone
    plugin=sfp_phone();plugin.__name__='sfp_phone';plugin.__scanId__='signal-desk';events=[]
    plugin.setup(types.SimpleNamespace(hashstring=lambda value:hashlib.sha256(str(value).encode()).hexdigest()))
    plugin.notifyListeners=lambda event:events.append({'type':event.eventType,'value':event.data})
    origin=SpiderFootEvent('ROOT',subject,'signal-desk',None)
    plugin.handleEvent(SpiderFootEvent('PHONE_NUMBER',subject,'signal-desk',origin))
    emit({'module':'sfp_phone','events':events,'coverage':'Actual SpiderFoot phone plugin, headless and offline. A carrier prefix mapping is not current carrier, ownership or location. No other SpiderFoot module was run.'})
elif tool=='reconng':
    import shutil,sqlite3
    source=ROOT/'.tools/reconng';sys.path.insert(0,str(source))
    home=Path(os.environ['HOME'])/'.recon-ng';module=home/'modules/recon/profiles-profiles/profiler.py';module.parent.mkdir(parents=True)
    shutil.copyfile(ROOT/'.tools/reconng-marketplace/modules/recon/profiles-profiles/profiler.py',module)
    sys.argv=[str(source/'recon-cli'),'-w','signaldesk','--no-version','--no-analytics','--no-marketplace','-m','recon/profiles-profiles/profiler','-o','SOURCE='+subject,'-g','TIMEOUT=8','-g','THREADS=3','-g','VERBOSITY=0','-x']
    try:runpy.run_path(str(source/'recon-cli'),run_name='__main__')
    except SystemExit as e:
        if e.code not in (0,None):raise
    database=home/'workspaces/signaldesk/data.db'
    with sqlite3.connect(database) as db:
        db.row_factory=sqlite3.Row;profiles=[dict(r) for r in db.execute('SELECT username,url,resource,category FROM profiles WHERE url IS NOT NULL')]
    emit({'profiles':profiles,'coverage':'Actual Recon-ng profiler module with the local 24-platform WhatsMyName subset. Analytics, marketplace updates and other modules disabled. Names remain candidate matches.'})
elif tool=='blackbird':
    import aiohttp
    original_request=aiohttp.ClientSession._request
    async def verified_request(self,method,url,*args,**kwargs):
        if not str(url).startswith('https://'):raise ValueError('Adapter requires HTTPS.')
        kwargs['ssl']=True
        try:
            response=await original_request(self,method,url,*args,**kwargs);OBSERVED.append({'url':str(url),'status':response.status});return response
        except Exception as e:OBSERVED.append({'url':str(url),'error':type(e).__name__});raise
    aiohttp.ClientSession._request=verified_request
    source=ROOT/'.tools/blackbird';sys.path.insert(0,str(source));sys.path.insert(0,str(source/'src'))
    # Assets are read from the pinned tree; reports/logs stay in the isolated run directory.
    import shutil
    for name in ('assets','data'):shutil.copytree(source/name,tmp/name)
    dataset=tmp/'data/wmn-data.json';data=json.loads((ROOT/'web/vendor/whatsmyname-public.json').read_text(encoding='utf-8'))
    data['sites']=[s for s in data['sites'] if s['name'].lower().replace(' ','') in SAFE_SITES]
    dataset.write_text(json.dumps(data),encoding='utf-8')
    sys.argv=['blackbird.py','--username',subject,'--json','--no-update','--no-nsfw','--timeout','8','--max-concurrent-requests','3']
    try:runpy.run_path(str(source/'blackbird.py'),run_name='__main__')
    except SystemExit as e:
        if e.code not in (0,None):raise
    emit({'coverage':'Pinned upstream public-username checks with verified TLS; no AI, cookies, email probes or automatic updates.'})
else:raise SystemExit('Unsupported adapter.')
