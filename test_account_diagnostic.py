import unittest,json
from unittest.mock import Mock
from diagnose_account import diagnose
class DiagnosticTests(unittest.TestCase):
 def test_same_credentials_separate_failures_no_account_data(self):
  reader=Mock(side_effect=[[{'orderId':'private-order'}],ValueError('MEXC HTTP 401 · código 402'),ValueError('MEXC HTTP 401 · código 402')])
  result=diagnose('test-key','test-secret',reader)
  self.assertEqual([x['status'] for x in result['tests']],['OK','ERROR','ERROR'])
  for c in reader.call_args_list:self.assertEqual(c.args[2:4],('test-key','test-secret'))
  for value in ['test-key','test-secret','private-order']:self.assertNotIn(value,json.dumps(result))
 def test_positions_checked_even_if_orders_fail(self):
  result=diagnose('k','s',Mock(side_effect=[[],ValueError('error'),[{'positionType':2}]]))
  self.assertEqual(result['tests'][2]['status'],'OK')
if __name__=='__main__':unittest.main()
