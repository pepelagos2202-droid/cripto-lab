import unittest
from unittest.mock import patch
import research
from engine import DEFAULT
from test_lab import bars,spec

class ExitTimingTests(unittest.TestCase):
    def test_open_decisions_precede_later_intrabar_stop(self):
        for direction,prob in ((1,.8),(-1,.2)):
            for reason in ('señal','tiempo'):
                with self.subTest(direction=direction,reason=reason):
                    rows=bars(23)
                    for r in rows:r.update(o=100,c=100,h=100.1,l=99.9)
                    rows[22].update(h=120,l=80)
                    cfg=dict(DEFAULT,max_minutes=1 if reason=='tiempo' else 60)
                    probabilities=[prob,prob if reason=='tiempo' else .5]
                    with patch('research.forward',side_effect=[(v,{}) for v in probabilities]):
                        result=research.backtest(rows,cfg,spec('futures'),'futures',{})
                    self.assertEqual(result['trades'][0]['reason'],reason)
                    self.assertEqual(result['trades'][0]['direction'],direction)
