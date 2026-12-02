import threading,time,unittest
from job_queue import Jobs

class JobTests(unittest.TestCase):
    def test_tokens_and_progress(self):
        finish=threading.Event()
        def collect(tool,ctx):finish.wait(2);return {'id':tool,'status':'OK','data':ctx['example']}
        jobs=Jobs(collect,max_jobs=1);ident,token=jobs.start(['one'],{'example':'synthetic'})
        self.assertIsNone(jobs.read(ident,'wrong'))
        self.assertNotIn('token',jobs.read(ident,token))
        self.assertEqual(jobs.read(ident,token)['completed'],0)
        with self.assertRaises(RuntimeError):jobs.start([], {})
        finish.set()
        deadline=time.monotonic()+2
        while jobs.read(ident,token)['status']=='running' and time.monotonic()<deadline:threading.Event().wait(.01)
        result=jobs.read(ident,token);self.assertEqual(result['completed'],1);self.assertEqual(result['results'][0]['data'],'synthetic')
        self.assertTrue(jobs.cancel(ident,token));self.assertEqual(jobs.read(ident,token)['results'],[])
    def test_cancellation_does_not_free_active_process_slots(self):
        release=threading.Event()
        jobs=Jobs(lambda t,c:release.wait(2),max_jobs=1)
        ident,token=jobs.start(['one'],{})
        self.assertFalse(jobs.cancel(ident,'wrong'));self.assertTrue(jobs.cancel(ident,token))
        with self.assertRaises(RuntimeError):jobs.start([], {})
        release.set()
    def test_expired_job_unreadable(self):
        jobs=Jobs(lambda t,c:{},ttl=-1);ident,token=jobs.start([],{});self.assertIsNone(jobs.read(ident,token))

if __name__=='__main__':unittest.main()
