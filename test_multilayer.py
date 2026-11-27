import unittest,random,math,json,copy
import research
from test_lab import bars

def deep_model():
    rng=random.Random(7);sizes=[6,16,8,1]
    return dict(mean=[0]*6,scale=[1]*6,architecture=sizes,layers=[dict(weights=[[rng.uniform(-.2,.2) for _ in range(a)] for _ in range(b)],biases=[.03]*b) for a,b in zip(sizes,sizes[1:])])

class MultilayerTests(unittest.TestCase):
    def test_gradients_match_finite_differences_in_every_layer(self):
        m=deep_model();x=[.1,-.2,.3,-.4,.5,-.6];grads=research.deep_gradients(m,x,1);eps=1e-5
        def loss():return -math.log(research.forward(m,x)[0])
        for i,layer in enumerate(m['layers']):
            for j,k in [(0,0),(len(layer['weights'])-1,len(layer['weights'][0])-1)]:
                old=layer['weights'][j][k]
                layer['weights'][j][k]=old+eps;a=loss()
                layer['weights'][j][k]=old-eps;b=loss()
                layer['weights'][j][k]=old
                self.assertAlmostEqual((a-b)/(2*eps),grads[i]['weights'][j][k],places=7)
            old=layer['biases'][0];layer['biases'][0]=old+eps;a=loss();layer['biases'][0]=old-eps;b=loss();layer['biases'][0]=old
            self.assertAlmostEqual((a-b)/(2*eps),grads[i]['biases'][0],places=7)
    def test_step_updates_all_layers_and_reduces_loss(self):
        m=deep_model();old=copy.deepcopy(m);x=[.3]*6
        p=research.forward(m,x)[0];research.deep_step(m,x,1)
        self.assertGreater(research.forward(m,x)[0],p)
        for a,b in zip(old['layers'],m['layers']):self.assertNotEqual(a,b)
    def test_old_format_and_new_format_activations(self):
        old=dict(mean=[0]*6,scale=[1]*6,w1=[[.1]*6]*8,b1=[0]*8,w2=[.2]*8,b2=.1)
        p,a=research.forward(old,[.5]*6)
        expected=1/(1+math.exp(-(8*.2*math.tanh(.3)+.1)))
        self.assertAlmostEqual(p,expected);self.assertEqual([len(x) for x in a['hidden_layers']],[8])
        m=deep_model();p,a=research.forward(m,[.5]*6)
        self.assertEqual([len(x) for x in a['hidden_layers']],[16,8]);self.assertEqual(research.forward(json.loads(json.dumps(m)),[.5]*6),(p,a))
        m['calibrator']={'a':.7,'b':.1};pc,ac=research.forward(m,[.5]*6)
        self.assertEqual(ac['output'],[p]);self.assertAlmostEqual(pc,research.calibrated_probability(m['calibrator'],p))
    def test_training_and_heldout_labels_do_not_change_weights(self):
        rows=bars(700,end=100000)
        a=research.train(rows,'spot','BTC',architecture='deep')
        changed=copy.deepcopy(rows)
        for r in changed[-80:]:r['c']*=1.005;r['h']=max(r['h'],r['c'])
        b=research.train(changed,'spot','BTC',architecture='deep')
        self.assertEqual(a['layers'],b['layers']);self.assertEqual(a['architecture'],[6,16,8,1])
        self.assertEqual(len(a['layers']),3);self.assertTrue(math.isfinite(a['report']['test']['network']['log_loss']))
        self.assertLess(a['report']['train']['range'][1],a['report']['validation']['range'][0])
        self.assertLess(a['report']['validation']['range'][1],a['report']['test']['range'][0])
    def test_invalid_architecture(self):
        with self.assertRaisesRegex(ValueError,'Arquitectura'):research.train([],'spot','BTC',architecture='other')
