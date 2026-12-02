"""Short-lived in-memory collector jobs, authorized by an unguessable per-job token."""
import concurrent.futures,secrets,threading,time

class Jobs:
    def __init__(self,collector,max_jobs=2,ttl=900):
        self.collector=collector;self.max_jobs=max_jobs;self.ttl=ttl;self.jobs={};self.lock=threading.Lock();self.slots=threading.BoundedSemaphore(max_jobs)
    def start(self,providers,context):
        with self.lock:
            now=time.monotonic()
            self.jobs={k:j for k,j in self.jobs.items() if now-j['born']<self.ttl}
            if not self.slots.acquire(blocking=False):raise RuntimeError('Two collector jobs are already running.')
            ident=secrets.token_hex(16);token=secrets.token_urlsafe(32)
            self.jobs[ident]={'token':token,'born':now,'status':'running','total':len(providers),'completed':0,'results':[]}
        threading.Thread(target=self._run,args=(ident,providers,context),daemon=True).start()
        cleanup=threading.Timer(max(0,self.ttl),self.expire,args=(ident,));cleanup.daemon=True;cleanup.start()
        return ident,token
    def expire(self,ident):
        with self.lock:self.jobs.pop(ident,None)
    def _run(self,ident,providers,context):
        try:self._execute(ident,providers,context)
        finally:self.slots.release()
    def _execute(self,ident,providers,context):
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futures=[pool.submit(self.collector,p,context) for p in providers]
            for f in concurrent.futures.as_completed(futures):
                try:r=f.result()
                except Exception:r={'status':'TOOL_ERROR','message':'Collector failed.'}
                with self.lock:
                    job=self.jobs.get(ident)
                    if not job or job['status']=='cancelled':
                        for pending in futures:pending.cancel()
                        return
                    job['results'].append(r);job['completed']+=1
        with self.lock:
            if ident in self.jobs:self.jobs[ident]['status']='complete'
    def read(self,ident,token):
        with self.lock:
            j=self.jobs.get(ident)
            if not j or time.monotonic()-j['born']>=self.ttl or not secrets.compare_digest(j['token'],token or ''):return None
            return {k:v for k,v in j.items() if k not in ('token','born')}
    def cancel(self,ident,token):
        with self.lock:
            j=self.jobs.get(ident)
            if not j or not secrets.compare_digest(j['token'],token or ''):return False
            j['status']='cancelled';j['results']=[];return True
