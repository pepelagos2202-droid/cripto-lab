import unittest,json,time
from unittest.mock import patch
import test_lab as fixtures
from demo_signals import fixed_network,run_demo

class SignalTests(unittest.TestCase):
    setUp=fixtures.EngineTests.setUp
    tearDown=fixtures.EngineTests.tearDown
    ready=fixtures.EngineTests.ready
    process=fixtures.EngineTests.process
    def insert_model(self,id,p):
        with self.e.db:self.e.db.execute('INSERT INTO models VALUES (?,?,?,?)',(id,'spot','BTC',json.dumps(fixed_network(p))))
    def test_model_switch_same_bar_refreshes_prediction_not_order(self):
        self.ready();self.insert_model('old',.75);self.insert_model('new',.8)
        self.e.command('policy',{'key':'spot:BTC','policy':'neural','model':'old'});self.process()
        self.e.command('policy',{'key':'spot:BTC','policy':'neural','model':'new'})
        self.assertNotIn('spot:BTC',self.e.snapshot()['latest_predictions'])
        self.process();s=self.e.snapshot()
        self.assertEqual(s['latest_predictions']['spot:BTC']['data']['model'],'new')
        self.assertAlmostEqual(s['latest_predictions']['spot:BTC']['data']['probability'],.8)
        self.assertEqual(len(s['positions']),1)
        self.assertEqual(len([x for x in s['events'] if x['kind']=='fill']),1)
    def test_prediction_survives_global_event_window(self):
        self.ready();self.insert_model('active',.55);self.e.command('policy',{'key':'spot:BTC','policy':'neural','model':'active'});self.process()
        with self.e.db:
            for i in range(210):self.e.event('control',test=i)
        s=self.e.snapshot();self.assertFalse(any(x['kind']=='prediction' for x in s['events']));self.assertEqual(s['latest_predictions']['spot:BTC']['data']['model'],'active')
    def test_stale_candles_do_not_predict(self):
        self.ready();self.insert_model('active',.75);self.e.command('policy',{'key':'spot:BTC','policy':'neural','model':'active'})
        with patch('engine.time.time',return_value=time.time()+600):self.process();s=self.e.snapshot()
        self.assertIsNone(s['analysis']['spot:BTC']['probability']);self.assertFalse(s['signal_summary']['spot:BTC']['fresh']);self.assertEqual(s['positions'],[])
    def test_stop_is_visible_as_sell_decision(self):
        k=self.ready();self.process();self.e.s['quotes'][k]['bid']=90;self.process()
        self.assertEqual(self.e.snapshot()['signal_summary'][k]['last_decision']['action'],'SELL')
    def test_offline_demo(self):self.assertEqual(run_demo()['passed'],9)

class SignalHTTPTests(unittest.TestCase):
    setUp=fixtures.SecurityTests.setUp
    tearDown=fixtures.SecurityTests.tearDown
    request=fixtures.SecurityTests.request
    login=fixtures.SecurityTests.login
    def test_authenticated_state_and_signal_assets(self):
        self.login();s=json.load(self.request('/api/state'))
        self.assertIn('signal_summary',s);self.assertIn('latest_predictions',s)
        self.assertIn(b'SignalView',self.request('/signal-view.js').read())
        self.assertIn(b'id="signals"',self.request('/').read())

if __name__=='__main__':unittest.main(verbosity=2)
