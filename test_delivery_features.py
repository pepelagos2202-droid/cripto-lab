import unittest,sqlite3,json,io
from unittest.mock import patch
import reporting,market
from engine import Engine
from test_lab import bars,spec
import tempfile
from pathlib import Path

class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE events(id INTEGER PRIMARY KEY,t REAL,kind TEXT,payload TEXT)')
        data=[('order',dict(id='s',position=dict(key='futures:BTC',direction=-1,policy='neural',model='m'))),('fill',dict(id='s',side='sell',fee=.1,price=100,qty=2,direction=-1,effect='open')),('fill',dict(id='s-close',side='buy',fee=.09,price=90,qty=2,net=19.81,direction=-1,effect='close',position=dict(key='futures:BTC',direction=-1),reason='=untrusted'))]
        for i,(kind,d) in enumerate(data):self.db.execute('INSERT INTO events VALUES (?,?,?,?)',(i+1,100+i,kind,json.dumps(d)))
    def tearDown(self):self.db.close()
    def test_diagnostics_separates_costs_and_missing_data(self):
        rows=[dict(net=-.1,gross=.1,duration_seconds=60,market='spot:BTC',direction='long',reason='signal'),
              dict(net=-.3,gross=-.1,duration_seconds=300,market='futures:BTC',direction='short',reason='stop'),
              dict(net=.5,gross=None,duration_seconds=None,market='spot:BTC',direction='long',reason='legacy')]
        d=reporting.diagnostics(rows);t=d['total']
        self.assertAlmostEqual(t['net'],.1);self.assertAlmostEqual(t['roundtrip_fees'],.4)
        self.assertEqual(t['cost_sample'],2);self.assertEqual(t['cost_flipped'],1)
        self.assertEqual(t['quick_closes'],1);self.assertEqual(t['duration_sample'],2)
        self.assertAlmostEqual(t['profit_factor'],1.25)
        self.assertEqual(len(d['groups']),2)
        self.assertIsNone(reporting.diagnostics([])['total']['profit_factor'])

    def test_filters_full_history_costs_and_csv(self):
        r=reporting.report(self.db,{'direction':'short','market':'futures:BTC'})
        self.assertEqual(len(r['rows']),2);self.assertAlmostEqual(r['summary']['fees'],.19);self.assertEqual(r['summary']['net'],19.81)
        self.assertIn("'=untrusted",reporting.csv_bytes(r).decode('utf-8-sig'))
        self.assertEqual(reporting.report(self.db,{'direction':'long'})['summary']['executions'],0)
        self.assertEqual(reporting.report(self.db,{'from':'102','to':'103'})['summary']['closes'],1)
        self.assertEqual(reporting.report(self.db,{'to':'102'})['summary']['closes'],0)
        with self.assertRaises(ValueError):reporting.report(self.db,{'from':'nan'})
        with self.assertRaises(ValueError):reporting.report(self.db,{'direction':'invented'})

class CollectionTests(unittest.TestCase):
    def test_one_batch_preserves_timestamp_and_missing_symbol(self):
        with patch('market.get',return_value={'data':[dict(symbol='BTC_USDT',bid1=99,ask1=100,timestamp=100000)]}) as get,patch('market.time.time',return_value=101):
            batch=market.futures_quotes(['BTC','ETH'])
        self.assertEqual(get.call_count,1);self.assertEqual(batch['BTC']['received'],101);self.assertNotIn('ETH',batch)
    def test_cycle_shares_quotes_and_deduplicates_closed_minute(self):
        with tempfile.TemporaryDirectory() as tmp:
            e=Engine(Path(tmp)/'lab.sqlite');e.s['collecting']=True;e.s['config'].update(markets=['futures'],symbols=['BTC','ETH'],auto_start=False)
            rows=bars(30,end=1800000000)
            q=dict(bid=100,ask=101,received=1800000000,market_time=1800000000)
            with patch('engine.time.time',return_value=1800000000),patch('engine.mx.specs',return_value=dict(spec('futures'),received=1800000000)),patch('engine.mx.candles',return_value=rows) as candles,patch('engine.mx.futures_quotes',return_value={'BTC':q,'ETH':q}) as quotes,patch.object(e,'process'):
                e.cycle();e.cycle()
            self.assertEqual(quotes.call_count,2);self.assertEqual(candles.call_count,2)
            e.db.close()

if __name__=='__main__':unittest.main()
