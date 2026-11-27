import unittest,math,json
from unittest.mock import patch
import research

def model():
    return dict(mean=[0]*6,scale=[1]*6,w1=[[0]*6 for _ in range(8)],b1=[0]*8,w2=[0]*8,b2=2,train_end=100,report={'train':{'range':[0,100]},'validation':{'range':[101,200]},'test':{'range':[201,300]},'evidence':''})

def samples():
    return [dict(t=2000+i*360,end=2300+i*360,x=[0]*6,y=i%2) for i in range(250)]

class CalibrationTests(unittest.TestCase):
    def test_sigmoid_improves_overconfident_constant(self):
        ys=[0,1]*100;ps=[.9]*200;c=research.fit_sigmoid(ys,ps)
        adjusted=[research.calibrated_probability(c,p) for p in ps]
        self.assertLess(research.metrics(ys,adjusted)['brier'],research.metrics(ys,ps)['brier'])
        self.assertTrue(all(0<p<1 for p in adjusted))
    def test_separation_and_immutable_version(self):
        original=model();before=json.dumps(original,sort_keys=True)
        with patch('research.dataset',return_value=samples()):result=research.calibrate([],original,'parent')
        r=result['calibration_report']
        self.assertLess(r['fit_range'][1],r['test_range'][0])
        self.assertGreater(r['fit_range'][0],300)
        self.assertEqual(json.dumps(original,sort_keys=True),before)
        self.assertNotEqual(research.forward(result,[0]*6)[0],research.forward(original,[0]*6)[0])
        restored=json.loads(json.dumps(result));self.assertEqual(research.forward(result,[0]*6),research.forward(restored,[0]*6))
    def test_test_labels_do_not_fit_calibrator(self):
        data=samples()
        with patch('research.dataset',return_value=data):a=research.calibrate([],model(),'p')
        for s in data[130:]:s['y']=1-s['y']
        with patch('research.dataset',return_value=data):b=research.calibrate([],model(),'p')
        self.assertEqual(a['calibrator'],b['calibrator'])
    def test_insufficient_and_previously_reserved_data(self):
        with patch('research.dataset',return_value=samples()):
            with self.assertRaisesRegex(ValueError,'Datos insuficientes'):research.calibrate([],model(),'p',[[0,1000000]])
        with patch('research.dataset',return_value=samples()[:30]):
            with self.assertRaisesRegex(ValueError,'Datos insuficientes'):research.calibrate([],model(),'p')
    def test_both_classes_required(self):
        data=samples()
        for s in data:s['y']=1
        with patch('research.dataset',return_value=data):
            with self.assertRaisesRegex(ValueError,'20 subidas'):research.calibrate([],model(),'p')
    def test_bins_account_for_every_sample(self):
        bins=research.reliability([0,1,1],[0,.5,1]);self.assertEqual(sum(b['n'] for b in bins),3)
