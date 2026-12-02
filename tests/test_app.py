import json, os, threading, unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import app

class Validation(unittest.TestCase):
    def payload(self,**changes):return {'consent':True,'phone':'+12025550123','region':'US','username':'','name':'','providers':[],**changes}
    def test_normalize(self):self.assertEqual(app.validate(self.payload(phone='(202) 555-0123'))['phone'],'+12025550123')
    def test_consent_required(self):
        for consent in [False,'true',1,None]:
            with self.subTest(consent=consent),self.assertRaises(ValueError):app.validate(self.payload(consent=consent))
    def test_invalid_phones(self):
        for v in ['1','$(whoami)','+1202;rm -rf /','https://example.com','x'*65]:
            with self.subTest(v=v),self.assertRaises(ValueError):app.validate(self.payload(phone=v))
    def test_command_username(self):
        for v in ['--help','a;whoami','../x','a b','x'*65]:
            with self.subTest(v=v),self.assertRaises(ValueError):app.validate(self.payload(username=v))
    def test_unsupported_fields(self):
        with self.assertRaises(ValueError):app.validate(self.payload(cnic='123'))
    def test_empty_input(self):
        with self.assertRaises(ValueError):app.validate(self.payload(phone=''))
    def test_unknown_provider(self):
        with self.assertRaises(ValueError):app.validate(self.payload(providers=['http://localhost']))
    def test_provider_dedup(self):self.assertEqual(app.validate(self.payload(providers=['twilio','twilio']))['providers'],['twilio'])
    def test_catalog_count(self):self.assertEqual(len(app.CATALOG),20);self.assertEqual(len({c['id'] for c in app.CATALOG}),20)
    def test_all_runnable_tools_validate(self):
        runnable=[c['id'] for c in app.CATALOG if c['mode']!='import']
        self.assertEqual(app.validate(self.payload(providers=runnable))['providers'],runnable)

class Collectors(unittest.TestCase):
    def setUp(self):self.ctx=app.validate({'consent':True,'phone':'+12025550123','region':'US','username':'example_demo','name':'Ada Lovelace','providers':[]})
    @patch.dict(os.environ,{},clear=True)
    def test_missing_credentials(self):
        for tool in app.CONFIG:self.assertEqual(app.collect(tool,self.ctx)['status'],'FREE_MODE_DISABLED' if tool in ('twilio','numverify','vonage') else 'NEEDS_CREDENTIALS')
    @patch.dict(os.environ,{},clear=True)
    def test_disabled_clis(self):
        for tool in ['sherlock','maigret','phoneinfoga']:self.assertEqual(app.collect(tool,self.ctx)['status'],'CLI_DISABLED')
    @patch('app.request_json',return_value={'search':[{'id':'Q7259','label':'Ada Lovelace','description':'English mathematician'}]})
    def test_wikidata(self,get):
        r=app.collect('wikidata',self.ctx);self.assertEqual(r['status'],'OK');self.assertEqual(r['data'][0]['id'],'Q7259');self.assertIn('source_url',r)
    @patch('app.request_json',return_value={'search':[]})
    def test_no_results(self,get):self.assertEqual(app.collect('wikidata',self.ctx)['status'],'NO_RESULTS')
    @patch('app.request_json',side_effect=app.ProviderError('RATE_LIMITED','Provider returned HTTP 429.'))
    def test_rate_limit(self,get):self.assertEqual(app.collect('wikidata',self.ctx)['status'],'RATE_LIMITED')
    @patch.dict(os.environ,{'FREE_ONLY':'0','NUMVERIFY_KEY':'test_secret'},clear=True)
    @patch('app.request_json',return_value={'success':False,'error':{'info':'test_secret'}})
    def test_api_error_redacted(self,get):
        r=app.collect('numverify',self.ctx);self.assertEqual(r['status'],'PROVIDER_ERROR');self.assertNotIn('test_secret',json.dumps(r))
    @patch.dict(os.environ,{'FREE_ONLY':'0','NUMVERIFY_KEY':'test_secret'},clear=True)
    @patch('app.request_json',return_value={'valid':True,'carrier':'Example','line_type':'mobile','country_code':'US','international_format':'+12025550123'})
    def test_numverify(self,get):self.assertEqual(app.collect('numverify',self.ctx)['data']['carrier'],'Example')
    @patch.dict(os.environ,{'FREE_ONLY':'0','TWILIO_ACCOUNT_SID':'example','TWILIO_AUTH_TOKEN':'secret'},clear=True)
    @patch('app.request_json',return_value={'valid':True,'phone_number':'+12025550123','country_code':'US','account_sid':'private'})
    def test_twilio_minimizes(self,get):
        r=app.collect('twilio',self.ctx);self.assertTrue(r['data']['valid']);self.assertNotIn('account_sid',r['data'])
    @patch.dict(os.environ,{'FREE_ONLY':'0','VONAGE_JWT':'secret'},clear=True)
    @patch('app.request_json',return_value={'insights':{'format':{'status':{'code':'OK'},'is_format_valid':True}}})
    def test_vonage(self,get):self.assertTrue(app.collect('vonage',self.ctx)['data']['is_format_valid'])
    @patch.dict(os.environ,{'FREE_ONLY':'0','VONAGE_JWT':'secret'},clear=True)
    @patch('app.request_json',return_value={'insights':{'format':{'status':{'code':'NO_COVERAGE'}}}})
    def test_vonage_failure(self,get):self.assertEqual(app.collect('vonage',self.ctx)['status'],'PROVIDER_ERROR')
    @patch.dict(os.environ,{'ORCID_TOKEN':'secret'},clear=True)
    @patch('app.request_json',return_value={'expanded-result':[{'orcid-id':'test-id','given-names':'Example','family-names':'Researcher','email':'private'}]})
    def test_orcid(self,get):
        r=app.collect('orcid',self.ctx);self.assertEqual(r['data'][0]['orcid-id'],'test-id');self.assertNotIn('email',r['data'][0])
    @patch.dict(os.environ,{'OPENALEX_KEY':'secret'},clear=True)
    @patch('app.request_json',return_value={'results':[{'id':'https://openalex.org/A1','display_name':'Example','works_count':2,'last_known_institutions':[{'display_name':'Example University'}]}]})
    def test_openalex(self,get):self.assertEqual(app.collect('openalex',self.ctx)['data'][0]['institutions'],['Example University'])
    @patch('app.request_json',return_value={'results':[{'id':'https://openalex.org/A1','display_name':'Example','last_known_institutions':None}]})
    def test_openalex_null_institutions(self,get):self.assertEqual(app.collect('openalex',self.ctx)['data'][0]['institutions'],[])
    @patch('app.request_json',return_value=['wrong','shape'])
    def test_malformed_provider(self,get):self.assertEqual(app.collect('wikidata',self.ctx)['status'],'INVALID_RESPONSE')
    def test_missing_input(self):
        self.ctx['name']='';self.assertEqual(app.collect('wikidata',self.ctx)['status'],'MISSING_INPUT')
    @patch.dict(os.environ,{'FREE_ONLY':'1','TWILIO_ACCOUNT_SID':'example','TWILIO_AUTH_TOKEN':'private'},clear=True)
    @patch('app.request_json')
    def test_free_only_does_not_call_account_service(self,get):
        self.assertEqual(app.collect('twilio',self.ctx)['status'],'FREE_MODE_DISABLED');get.assert_not_called()
    def test_child_environment_drops_credentials(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'GITHUB_TOKEN':'private','OPENAI_API_KEY':'private','TWILIO_AUTH_TOKEN':'private','SECRET_OTHER':'private'}):
            env=app.child_environment(tmp)
            for key in ['GITHUB_TOKEN','OPENAI_API_KEY','TWILIO_AUTH_TOKEN','SECRET_OTHER']:self.assertNotIn(key,env)
            self.assertIn(tmp,env['HOME'])
    @patch('app.subprocess.run')
    def test_cli_no_shell(self,run):
        run.return_value.returncode=0;run.return_value.stdout='candidate';run.return_value.stderr=''
        app.run_cli('sherlock',self.ctx);self.assertIs(run.call_args.kwargs['shell'],False);self.assertIn('--site',run.call_args.args[0]);self.assertIn(self.ctx['username'],run.call_args.args[0])
    @patch('app.subprocess.run')
    def test_maigret_windows_encoding_and_scope(self,run):
        run.return_value.returncode=0;run.return_value.stdout='candidate';run.return_value.stderr=''
        app.run_cli('maigret',self.ctx)
        self.assertEqual(run.call_args.kwargs['env']['PYTHONIOENCODING'],'utf-8')
        for flag in ['--no-progressbar','--no-extracting','--no-recursion','--no-autoupdate']:self.assertIn(flag,run.call_args.args[0])

class HTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def test_health_no_secrets(self):
        with patch.dict(os.environ,{'FREE_ONLY':'0','NUMVERIFY_KEY':'never_print_me'}),urlopen(self.base+'/api/health') as r:
            body=r.read().decode();self.assertNotIn('never_print_me',body);self.assertEqual(len(json.loads(body)['collectors']),20)
    def test_public_page(self):
        with urlopen(self.base+'/') as r:self.assertEqual(r.status,200);self.assertIn(b'Signal Desk',r.read())
    def test_secret_path(self):
        with self.assertRaises(HTTPError) as caught:urlopen(self.base+'/../.env.example')
        self.assertEqual(caught.exception.code,404)
    def test_consent_validation(self):
        with self.assertRaises(HTTPError) as caught:urlopen(Request(self.base+'/api/run',data=b'{}',headers={'Content-Type':'application/json'}))
        self.assertEqual(caught.exception.code,400)
    def test_cross_origin(self):
        with self.assertRaises(HTTPError) as caught:urlopen(Request(self.base+'/api/run',data=b'{}',headers={'Content-Type':'application/json','Origin':'https://evil.example'}))
        self.assertEqual(caught.exception.code,403)
    def test_run_without_network(self):
        payload={'consent':True,'username':'example_demo','providers':[]}
        with urlopen(Request(self.base+'/api/run',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})) as r:self.assertEqual(json.load(r)['results'],[])

if __name__=='__main__':unittest.main()
