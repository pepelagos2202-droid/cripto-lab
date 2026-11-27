import unittest,tempfile,time,json,math,threading,urllib.request,urllib.error,http.cookiejar
from pathlib import Path
from unittest.mock import patch
from engine import Engine,DEFAULT
from market import size_order,rounded
from research import features,train,forward,backtest,dataset
from app import make_server

def bars(n=800,end=None):
    end=int((end or time.time())//60)*60
    rows=[]
    for i in range(n):
        c=100*math.exp(.0001*i+.003*math.sin(i/13));o=c*.9999
        rows.append(dict(t=end-(n-i)*60,o=o,h=c*1.001,l=o*.999,c=c,v=10+i%7))
    return rows
def spec(m='spot'):
    return dict(step=.00001 if m=='spot' else 1,min_qty=.00001 if m=='spot' else 1,size=1 if m=='spot' else .001,tick=.01,min_notional=1 if m=='spot' else 0,max_notional=1e8,max_qty=1e8,fee=.0005,max_leverage=5,received=time.time())

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'lab.sqlite';self.e=Engine(self.path)
        self.e.command('config',{'markets':['spot'],'symbols':['BTC']})
    def tearDown(self):self.e.db.close();self.tmp.cleanup()
    def ready(self,m='spot'):
        e=self.e;k=m+':BTC';rows=bars(30)
        # monotonic series ensures transparent rule enters
        for i,r in enumerate(rows):r.update(o=100+i*.1,c=100+i*.1,h=101+i*.1,l=99+i*.1)
        e.ingest(m,'BTC',rows,'test_fixture');e.s['specs'][k]=spec(m);e.s['quotes'][k]=dict(bid=103,ask=103.01,received=time.time(),market_time=None)
        e.command('start');return k
    def process(self,m='spot'):
        with self.e.lock,self.e.db:self.e.process(m,'BTC');self.e.save()
    def test_budget_includes_fee(self):
        p=size_order(DEFAULT,spec(),103,1000,'spot');self.assertLessEqual(p['nominal']+p['fee'],10)
    def test_leverage_only_reduces_margin(self):
        a=size_order(dict(DEFAULT,leverage=1),spec('futures'),103,1000,'futures');b=size_order(dict(DEFAULT,leverage=5),spec('futures'),103,1000,'futures')
        self.assertEqual(a['nominal'],b['nominal']);self.assertAlmostEqual(a['margin']/5,b['margin'])
    def test_minimum_rejection(self):
        with self.assertRaisesRegex(ValueError,'Mínimo'):size_order(DEFAULT,dict(spec('futures'),size=1),100,1000,'futures')
    def test_decimal_rounding(self):self.assertEqual(rounded(.000039,.00001),.00003);self.assertEqual(rounded(100.001,.01,True),100.01)
    def test_risk_reduces_budget(self):
        p=size_order(dict(DEFAULT,risk_pct=.01),dict(spec(),min_notional=.1),100,100,'spot');self.assertLess(p['nominal'],1)
    def test_duplicate_candles(self):
        rows=bars(30);self.assertEqual(self.e.ingest('spot','BTC',rows,'test_fixture'),30);self.assertEqual(self.e.ingest('spot','BTC',rows,'test_fixture'),0)
    def test_end_to_end_and_restart(self):
        k=self.ready();self.process();self.assertEqual(len(self.e.s['positions']),1);self.assertFalse(self.e.accounting_error());self.process();self.assertEqual(len(self.e.s['positions']),1)
        self.e.db.close();self.e=Engine(self.path);self.process();self.assertEqual(len(self.e.s['positions']),1)
        self.e.s['quotes'][k]['bid']=95;self.process();self.assertEqual(len(self.e.s['positions']),0);self.assertLess(self.e.s['realized'],0);self.assertFalse(self.e.accounting_error())
        fills=[e for e in self.e.snapshot()['events'] if e['kind']=='fill'];self.assertEqual(len(fills),2)
    def test_futures_accounting(self):
        k=self.ready('futures');self.process('futures');self.assertEqual(len(self.e.s['positions']),1);self.assertFalse(self.e.accounting_error())
        self.e.s['quotes'][k]['bid']=106;self.process('futures');self.assertFalse(self.e.accounting_error());self.assertGreater(self.e.s['realized'],0)

    def test_chart_executions_survive_event_noise(self):
        k=self.ready();self.process()
        self.e.s['quotes'][k]['bid']=95;self.process()
        for i in range(210):self.e.event('diagnostic',sequence=i)
        snapshot=self.e.snapshot()
        self.assertFalse(any(e['kind']=='fill' for e in snapshot['events']))
        fills=snapshot['trade_events']
        self.assertEqual(len(fills),2)
        self.assertEqual({e['data']['key'] for e in fills},{k})
        self.assertEqual({e['data']['side'] for e in fills},{'buy','sell'})
        self.assertAlmostEqual(fills[0]['data']['net'],self.e.s['realized'])
    def test_stale_quote_blocks(self):
        k=self.ready();self.e.s['quotes'][k]['received']-=500;self.process();self.assertEqual(self.e.s['positions'],[])
    def test_old_market_timestamp_blocks(self):
        k=self.ready();self.e.s['quotes'][k]['market_time']=time.time()-500;self.process();self.assertEqual(self.e.s['positions'],[])
    def test_unresolved_error_blocks(self):
        self.ready();self.e.s['errors']['futures:BTC']='HTTP 403';self.process();self.assertEqual(self.e.s['positions'],[])
    def test_corrupt_accounting_blocks(self):
        self.ready();self.e.s['accounts']['spot']+=1;self.process();self.assertEqual(self.e.s['positions'],[])
    def test_pause_manages_stop(self):
        k=self.ready();self.process();self.e.command('pause');self.assertTrue(self.e.s['managing']);self.e.s['quotes'][k]['bid']=90;self.process();self.assertEqual(self.e.s['positions'],[])
    def test_stop_does_not_close_or_reset(self):
        k=self.ready();self.process();accounts=self.e.s['accounts'].copy();self.e.command('stop');self.e.s['quotes'][k]['bid']=90;self.process();self.assertEqual(len(self.e.s['positions']),1);self.assertEqual(accounts,self.e.s['accounts'])
    def test_manual_override_persists(self):
        self.e.command('config',{'auto_start':True});self.e.command('pause');self.e.db.close();self.e=Engine(self.path);self.assertTrue(self.e.s['manual_override']);self.assertFalse(self.e.s['entries'])
    def test_close_stale_rejected(self):
        k=self.ready();self.process();self.e.s['quotes'][k]['received']-=500
        with self.assertRaises(ValueError):self.e.command('close')
        self.assertEqual(len(self.e.s['positions']),1)
    def test_capital_locked(self):
        self.ready();self.process()
        with self.assertRaises(ValueError):self.e.command('config',{'capital':2000})
        self.assertEqual(self.e.s['initial'],1000)
    def test_exposure_limit(self):
        self.ready();self.e.command('config',{'max_exposure':1});self.process();self.assertEqual(self.e.s['positions'],[])
    def test_daily_limit(self):
        self.ready();self.e.command('config',{'daily_loss':1});self.e.s['day']=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).date().isoformat();self.e.s['day_equity']=1002;self.process();self.assertEqual(self.e.s['positions'],[])
    def test_gap_features_rejected(self):
        rows=bars(30);rows[-3]['t']-=1;self.assertIsNone(features(rows))
    def test_disconnect_records_error(self):
        self.e.command('collect')
        with patch('engine.mx.specs',side_effect=OSError('sin conexión')):self.e.cycle()
        self.assertIn('spot:BTC',self.e.s['errors']);self.assertEqual(self.e.s['positions'],[])
    def test_collection_cycle_real_flow_fixture(self):
        self.e.command('collect');self.e.command('start');r=bars(30)
        for i,x in enumerate(r):x.update(o=100+i,c=100+i,h=101+i,l=99+i)
        with patch('engine.mx.specs',return_value=spec()),patch('engine.mx.candles',return_value=r),patch('engine.mx.quote',return_value=dict(bid=129,ask=129.01,received=time.time(),market_time=None)):
            self.e.cycle();self.e.cycle()
        self.assertEqual(len(self.e.s['positions']),1);self.assertEqual(len(self.e.rows('spot','BTC')),30)
    def test_invalid_configuration(self):
        for d in [{'budget':float('nan')},{'markets':[]},{'auto_start':'yes'},{'leverage':6},{'max_positions':1.2}]:
            with self.assertRaises(ValueError):self.e.command('config',d)
    def test_multiple_markets_share_capital(self):
        self.ready();self.ready('futures');self.process();self.process('futures')
        self.assertEqual(len(self.e.s['positions']),2);self.assertFalse(self.e.accounting_error())
        self.assertAlmostEqual(sum(self.e.s['accounts'].values())+sum(p['margin']+p['fee'] for p in self.e.s['positions']),1000)
    def test_position_limit(self):
        self.ready();self.ready('futures');self.e.command('config',{'max_positions':1});self.process();self.process('futures');self.assertEqual(len(self.e.s['positions']),1)
    def test_time_exit(self):
        self.ready();self.process();self.e.s['positions'][0]['opened']-=7200;self.process();self.assertEqual(self.e.s['positions'],[])
    def test_signal_exit(self):
        self.ready();self.process()
        with patch('engine.research.rule',return_value=0):self.process()
        self.assertEqual(self.e.s['positions'],[])
    def test_auto_start_cannot_override_manual_stop(self):
        self.e.command('config',{'auto_start':True});self.e.command('collect');self.e.command('stop')
        with patch('engine.mx.specs',return_value=spec()),patch('engine.mx.candles',return_value=bars(30)),patch('engine.mx.quote',return_value=dict(bid=100,ask=100.01,received=time.time(),market_time=None)):self.e.cycle()
        self.assertFalse(self.e.s['entries']);self.assertFalse(self.e.s['managing'])
    def test_cycle_failure_rolls_back_memory_and_disk(self):
        self.e.command('collect');before=self.e.s['accounts'].copy()
        def fail(*args):self.e.s['accounts']['spot']=0;raise RuntimeError('test transaction failure')
        with patch('engine.mx.specs',return_value=spec()),patch('engine.mx.candles',return_value=bars(30)),patch('engine.mx.quote',return_value=dict(bid=100,ask=100.01,received=time.time(),market_time=None)),patch.object(self.e,'process',side_effect=fail):self.e.cycle()
        self.assertEqual(self.e.s['accounts'],before);self.assertEqual(self.e.load('state')['accounts'],before)
    def test_neural_prediction_persisted_and_compatible(self):
        self.ready();model=train(bars(800),'spot','BTC')
        with self.e.db:self.e.db.execute('INSERT INTO models VALUES (?,?,?,?)',('candidate','spot','BTC',json.dumps(model)))
        with self.assertRaises(ValueError):self.e.command('policy',{'key':'futures:BTC','policy':'neural','model':'candidate'})
        self.e.command('policy',{'key':'spot:BTC','policy':'neural','model':'candidate'});self.process()
        ev=next(e for e in self.e.snapshot()['events'] if e['kind']=='prediction')
        self.assertEqual(len(ev['data']['activations']['hidden']),8);self.assertIsInstance(ev['data']['probability'],float)
        self.e.command('policy',{'key':'spot:BTC','policy':'rules'});self.assertEqual(self.e.s['policy']['spot:BTC'],'rules')

class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.rows=bars(820,end=1700000040);cls.model=train(cls.rows,'spot','BTC')
    def test_chronology_and_purge(self):
        m=self.model;self.assertLess(m['train_end'],m['validation_start']);self.assertLess(m['report']['validation']['range'][1],m['reserve'])
    def test_scaler_only_training(self):
        altered=[dict(r) for r in self.rows]
        for r in altered:
            if r['t']>=self.model['reserve']:r['c']*=1.5;r['h']*=1.5
        m=train(altered,'spot','BTC',self.model['reserve']);self.assertEqual(m['mean'],self.model['mean']);self.assertEqual(m['w1'],self.model['w1'])
    def test_reproducible_network(self):
        m=train(self.rows,'spot','BTC');self.assertEqual(m['w1'],self.model['w1']);p,a=forward(m,features(self.rows));self.assertTrue(0<p<1);self.assertEqual(len(a['hidden']),8)
    def test_backtest_costs(self):
        a=backtest(self.rows,DEFAULT,spec(),'spot');b=backtest(self.rows,dict(DEFAULT,slippage_bps=200,history_spread_bps=100),spec(),'spot');self.assertTrue(a['trades']);self.assertLess(b['net'],a['net'])
    def test_insufficient_data(self):
        with self.assertRaises(ValueError):train(self.rows[:80],'spot','BTC')
    def test_progressive_reserve_excluded(self):
        rows=bars(1300,end=1700000040+480*60)
        block=self.model['reserved_block'];m=train(rows,'spot','BTC',excluded=[block],incumbent=self.model)
        for t in m['sample_times']['train']:
            self.assertFalse(t-20*60<=block[1] and t+5*60>=block[0])
        self.assertGreater(m['train_end'],self.model['train_end'])

class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.e=Engine(Path(self.tmp.name)/'lab.sqlite');self.server,self.password=make_server(self.e,0,'test-session-password');self.port=self.server.server_port;self.url=f'http://127.0.0.1:{self.port}';threading.Thread(target=self.server.serve_forever,daemon=True).start();self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def tearDown(self):self.server.shutdown();self.server.server_close();self.e.db.close();self.tmp.cleanup()
    def request(self,path,data=None,origin=None,csrf=None):
        headers={}
        if data is not None:headers={'Content-Type':'application/json','Origin':origin or self.url}
        if csrf:headers['X-CSRF']=csrf
        req=urllib.request.Request(self.url+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
        return self.opener.open(req)
    def login(self):
        self.request('/api/login',{'password':self.password});return json.load(self.request('/api/state'))['csrf']
    def test_unauthenticated_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as c:self.request('/api/state')
        self.assertEqual(c.exception.code,401)
        c.exception.close()
    def test_csrf_and_origin(self):
        token=self.login()
        for origin,csrf in [(self.url,'bad'),('http://evil.example',token)]:
            with self.assertRaises(urllib.error.HTTPError) as c:self.request('/api/command',{'action':'start'},origin,csrf)
            self.assertEqual(c.exception.code,403)
            c.exception.close()
        self.request('/api/command',{'action':'pause'},csrf=token);self.assertTrue(self.e.s['manual_override'])
    def test_backup_recoverable(self):
        self.login();data=self.request('/api/backup').read();import zipfile,io
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIn('data/lab.sqlite',z.namelist());self.assertIn('app.py',z.namelist())
            target=Path(self.tmp.name)/'restored.sqlite';target.write_bytes(z.read('data/lab.sqlite'))
        restored=Engine(target);self.assertEqual(restored.s['accounts'],self.e.s['accounts']);self.assertFalse(restored.accounting_error());restored.db.close()
    def test_host_rebinding_rejected(self):
        req=urllib.request.Request(self.url+'/api/state',headers={'Host':'evil.example'})
        with self.assertRaises(urllib.error.HTTPError) as c:self.opener.open(req)
        self.assertEqual(c.exception.code,403);c.exception.close()

if __name__=='__main__':unittest.main(verbosity=2)
