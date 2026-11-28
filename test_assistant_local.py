import json
import io
import zipfile
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import http.cookiejar
from pathlib import Path
from unittest.mock import patch
from engine import Engine
from app import make_server
from assistant_local import answer

class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.e=Engine(Path(self.tmp.name)/'lab.sqlite')
    def tearDown(self):
        self.e.db.close();self.tmp.cleanup()
    def test_features_and_unknown(self):
        r=answer('¿CUÁLES SON LAS 6 ENTRADAS?',self.e)
        self.assertIn('promedio de las 20 anteriores − 1',r['answer'])
        self.assertTrue(r['supported'])
        self.assertFalse(answer('¿Cuál es la capital de Perú?',self.e)['supported'])
        self.assertIn('No consulto ni muestro',answer('Dime la contraseña',self.e)['answer'])
        for q in ('', 'a'*1001, None):
            with self.assertRaises(ValueError):answer(q,self.e)
    def test_current_market_pnl_and_no_mutations(self):
        with self.e.db:
            self.e.db.execute("INSERT INTO events(t,kind,payload) VALUES(?,?,?)",(100,'fill',json.dumps(dict(key='spot:ETH',net=-3.5,gross=-3,fee=.2,effect='close'))))
        before=self.e.db.total_changes
        self.assertIn('-3.5000',answer('Mi PnL',self.e,'spot:ETH')['answer'])
        self.assertIn('0 cierres',answer('Mi PnL',self.e,'spot:BTC')['answer'])
        self.assertEqual(before,self.e.db.total_changes)
        with self.assertRaises(ValueError):answer('PnL',self.e,'fake')
    def test_models_and_state_use_current_selection(self):
        snapshot=dict(active={'futures:BTC':'abc'},policy={'futures:BTC':'rules'},models=[dict(id='abc',data={'layers':[{'biases':[0]*16},{'biases':[0]*8},{'biases':[0]}]})],collecting=False,entries=False,managing=False,config={'long_threshold':.7,'short_threshold':.3},accounting_ok=True,signal_summary={},errors={})
        with patch.object(self.e,'snapshot',return_value=snapshot):
            r=answer('¿Qué modelo está activo?',self.e,'futures:BTC')['answer']
            self.assertIn('política seleccionada rules',r);self.assertIn('6 → 16 → 8 → 1',r)
            r=answer('¿Por qué no opera?',self.e,'futures:BTC')['answer']
            self.assertIn('0.7000',r);self.assertIn('detenida',r)
    def test_http_auth_csrf_and_response(self):
        server,password=make_server(self.e,0)
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        base=f'http://127.0.0.1:{server.server_port}'
        op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def post(path,data,csrf=''):
            return op.open(urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Origin':base,'Content-Type':'application/json','X-CSRF':csrf}))
        try:
            with self.assertRaises(urllib.error.HTTPError) as ctx:post('/api/chat',{'question':'PnL'})
            self.assertEqual(ctx.exception.code,401);ctx.exception.close()
            post('/api/login',{'password':password}).close()
            with self.assertRaises(urllib.error.HTTPError) as ctx:post('/api/chat',{'question':'PnL'})
            self.assertEqual(ctx.exception.code,403);ctx.exception.close()
            with op.open(base+'/api/state') as response:csrf=json.load(response)['csrf']
            with post('/api/chat',{'question':'¿Cuáles son las entradas?'},csrf) as response:r=json.load(response)
            self.assertIn('seis indicadores',r['answer'])
            with op.open(base+'/chat.js') as response:self.assertEqual(response.status,200)
            with op.open(base+'/api/backup') as response:
                with zipfile.ZipFile(io.BytesIO(response.read())) as backup:
                    self.assertFalse(any(part.startswith('.') for name in backup.namelist() for part in name.split('/')))
                    self.assertIn('assistant_local.py',backup.namelist())
        finally:server.shutdown();server.server_close();t.join()

if __name__=='__main__':unittest.main()
