import unittest,json,hashlib,hmac,urllib.parse
from unittest.mock import patch
from private_readonly import signed_request,AccountReader,safe_error,read

class PrivateReadOnlyTests(unittest.TestCase):
 def test_safe_error_never_echoes_secrets(self):
  error=safe_error({'code':602,'message':'API SECRET private-key private-secret'},401)
  self.assertIn('602',error);self.assertNotIn('private-key',error);self.assertNotIn('private-secret',error)
  self.assertNotIn('secret',safe_error({'code':'secret-url-token'},401))
 def test_exchange_time_and_http_error(self):
  import io,urllib.error
  from unittest.mock import MagicMock
  opener=MagicMock();opener.open.side_effect=urllib.error.HTTPError('https://api.mexc.com/private?secret=hidden',401,'Unauthorized',{},io.BytesIO(b'{"code":703,"message":"hidden"}'))
  with patch('private_readonly.server_time',return_value=1234),patch('private_readonly.urllib.request.build_opener',return_value=opener):
   with self.assertRaisesRegex(ValueError,'703') as caught:read('futures','/api/v1/private/position/open_positions','key','secret')
  self.assertNotIn('hidden',str(caught.exception));self.assertEqual(opener.open.call_args.args[0].get_header('Request-time'),'1234000')
 def test_whitelist(self):
  for path in ['/api/v3/order','/api/v1/private/order/submit','https://evil.example']:
   with self.assertRaises(ValueError):signed_request('spot',path,'key','secret')
 def test_spot_signature(self):
  r=signed_request('spot','/api/v3/openOrders','key','secret',now=1000);q=urllib.parse.urlsplit(r.full_url).query;a,b=q.rsplit('&signature=',1)
  self.assertEqual(b,hmac.new(b'secret',a.encode(),hashlib.sha256).hexdigest());self.assertEqual(r.get_method(),'GET');self.assertEqual(urllib.parse.urlsplit(r.full_url).hostname,'api.mexc.com')
 def test_futures_signature(self):
  r=signed_request('futures','/api/v1/private/order/list/open_orders','key','secret',{'page_size':100,'page_num':1},now=1000)
  sig=hmac.new(b'secret',b'key1000000page_num=1&page_size=100',hashlib.sha256).hexdigest()
  self.assertEqual(r.get_header('Signature'),sig);self.assertEqual(r.get_method(),'GET')
 def test_no_keys_in_response_and_disconnect(self):
  a=AccountReader();a.configure({'market':'spot','key':'private-key','secret':'private-secret'})
  with patch('private_readonly.read',return_value=[]):s=a.snapshot()
  self.assertNotIn('private-key',json.dumps(s));self.assertNotIn('private-secret',json.dumps(s));self.assertEqual(s['markets']['spot']['orders'],[])
  a.disconnect();self.assertFalse(a.snapshot()['configured'])
 def test_error_not_empty_orders(self):
  a=AccountReader();a.configure({'market':'futures','key':'k','secret':'s'})
  with patch('private_readonly.read',side_effect=ValueError('HTTP 403')):s=a.snapshot()
  self.assertIn('error',s['markets']['futures']);self.assertNotIn('orders',s['markets']['futures'])
 def test_pagination_and_positions(self):
  a=AccountReader();a.configure({'market':'futures','key':'k','secret':'s'})
  with patch('private_readonly.read',side_effect=[[{'side':1}]*100,[{'side':3}],[{'positionType':2}]]) as read:s=a.snapshot()
  self.assertEqual(len(s['markets']['futures']['orders']),101);self.assertEqual(read.call_count,3);self.assertEqual(s['markets']['futures']['positions'][0]['positionType'],2)
if __name__=='__main__':unittest.main(verbosity=2)
