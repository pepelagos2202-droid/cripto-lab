import io, unittest, urllib.error
from unittest.mock import patch
import market

class RateLimitTests(unittest.TestCase):
    def tearDown(self):market._rate_state.clear()
    def test_shared_endpoint_backoff_and_recovery(self):
        market._rate_state.clear()
        with patch('market.time.monotonic',return_value=100) as clock, patch('market.urllib.request.urlopen') as request:
            request.return_value=io.StringIO('{"success":false,"code":510}')
            with self.assertRaises(market.RateLimited):market.get('futures','/api/v1/contract/ticker',symbol='BTC_USDT')
            with self.assertRaises(market.RateLimited):market.get('futures','/api/v1/contract/ticker',symbol='ETH_USDT')
            self.assertEqual(request.call_count,1)
            clock.return_value=161
            request.return_value=io.StringIO('{"success":false,"code":510}')
            with self.assertRaises(market.RateLimited):market.get('futures','/api/v1/contract/ticker')
            self.assertEqual(market._rate_state[('futures','/api/v1/contract/ticker')],(281,120))
            clock.return_value=282
            request.return_value=io.StringIO('{"success":true,"code":0,"data":{}}')
            market.get('futures','/api/v1/contract/ticker')
            self.assertEqual(market._rate_state,{})
    def test_http_retry_after(self):
        with patch('market.time.monotonic',return_value=100),patch('market.urllib.request.urlopen',side_effect=urllib.error.HTTPError('url',429,'limited',{'Retry-After':'180'},None)):
            with self.assertRaises(market.RateLimited):market.get('spot','/api/v3/time')
            self.assertEqual(market._rate_state[('spot','/api/v3/time')],(280,180))
