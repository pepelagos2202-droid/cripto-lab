import unittest,json,time
from unittest.mock import patch
import research
from market import size_order
from engine import Engine,DEFAULT
import test_lab
from test_lab import spec,bars

class ShortTests(unittest.TestCase):
    def setUp(self):
        self.h=test_lab.EngineTests();self.h.setUp();self.e=self.h.e
        self.k=self.h.ready('futures')
        self.e.db.execute('INSERT INTO models VALUES (?,?,?,?)',('short-test','futures','BTC',json.dumps({'market':'futures','base':'BTC'})))
        self.e.command('policy',{'key':self.k,'policy':'neural','model':'short-test'})
    def tearDown(self):self.h.tearDown()
    def tick(self,prob=.3):
        with patch('research.forward',return_value=(prob,{})):self.h.process('futures')
    def test_entry_bid_and_close_ask_with_adverse_slippage(self):
        self.tick();p=self.e.s['positions'][0]
        self.assertEqual(p['direction'],-1);self.assertLess(p['price'],103)
        self.e.s['quotes'][self.k].update(bid=99,ask=100)
        self.assertAlmostEqual(self.e.unrealized(p),(p['price']-100)*p['units'])
        self.e.command('close',{'id':p['id']})
        fill=self.e.snapshot()['trade_events'][0]['data']
        self.assertEqual((fill['side'],fill['effect'],fill['direction']),('buy','close',-1))
        self.assertGreater(fill['price'],100);self.assertGreater(fill['net'],0)
        self.assertFalse(self.e.accounting_error())
    def test_neural_long_still_opens_at_threshold(self):
        self.tick(.6)
        self.assertEqual(len(self.e.s['positions']),1)
        self.assertEqual(self.e.s['positions'][0]['direction'],1)
        self.assertEqual(self.e.snapshot()['trade_events'][0]['data']['side'],'buy')
        self.assertFalse(self.e.accounting_error())
    def test_rising_price_stops_short(self):
        self.tick();self.e.s['quotes'][self.k].update(bid=106,ask=106.01);self.tick()
        self.assertFalse(self.e.s['positions']);self.assertLess(self.e.s['realized'],0)
        self.assertFalse(self.e.accounting_error())
    def test_falling_price_takes_profit(self):
        self.tick();self.e.s['quotes'][self.k].update(bid=99,ask=99.01);self.tick()
        self.assertFalse(self.e.s['positions']);self.assertGreater(self.e.s['realized'],0)
    def test_neutral_closes_and_restart_does_not_duplicate(self):
        self.tick();self.tick();self.assertEqual(len(self.e.s['positions']),1)
        self.e.db.close();self.h.e=Engine(self.h.path);self.e=self.h.e
        self.tick();self.assertEqual(len(self.e.s['positions']),1)
        self.tick(.5);self.assertFalse(self.e.s['positions']);self.assertFalse(self.e.accounting_error())
    def test_pause_does_not_stop_management(self):
        self.tick();self.e.command('pause');self.e.s['quotes'][self.k].update(bid=106,ask=106.01);self.tick()
        self.assertFalse(self.e.s['positions'])
    def test_stale_quotes_cannot_close(self):
        self.tick();self.e.s['quotes'][self.k].update(bid=106,ask=106.01,received=time.time()-500);self.tick()
        self.assertEqual(len(self.e.s['positions']),1)
    def test_spot_never_shorts_and_threshold_validation(self):
        self.assertEqual(research.neural_signal(.1,DEFAULT,'spot'),0)
        with self.assertRaises(ValueError):size_order(DEFAULT,spec(),100,1000,'spot',-1)
        for config in ({'long_threshold':.3},{'short_threshold':.6},{'short_threshold':float('nan')}):
            with self.assertRaises(ValueError):self.e.configure(config)
        self.e.configure({'long_threshold':.7,'short_threshold':.2})
        self.tick(.3);self.assertFalse(self.e.s['positions'])
        self.e.s['last_signal'].clear();self.tick(.1);self.assertEqual(self.e.s['positions'][0]['direction'],-1)
    def test_historical_short_direction_and_conservative_stop(self):
        rows=bars(30)
        for r in rows:r.update(o=100,c=100,h=100.1,l=99.9)
        rows[22].update(o=100,c=95,h=100.1,l=94)
        with patch('research.forward',return_value=(.1,{})):
            result=research.backtest(rows,DEFAULT,spec('futures'),'futures',{})
        self.assertEqual(result['trades'][0]['direction'],-1);self.assertGreater(result['trades'][0]['pnl'],0)
        rows[22].update(h=105,l=94)
        with patch('research.forward',return_value=(.1,{})):
            result=research.backtest(rows,DEFAULT,spec('futures'),'futures',{})
        self.assertLess(result['trades'][0]['pnl'],0)
