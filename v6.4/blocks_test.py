"""Portable local example, using hypothetical timing and prices."""
import unittest
from blocks import arrange,amount,invoice,shortlist,rescue,scalar


def example():
    def evaluate(p):
        k=p['batches']
        t=arrange([(0,8),(12,29)],k,6)
        bill=invoice(2,{'meter':(k,'1.20')},{'pad':(3*k,1,5,'7.40')})
        return {'time':not t['missing'],'bill':bill['total']<=21},(-k,bill['total']),dict(t=t,bill=bill)
    return shortlist({'batches':[2,3,4]},evaluate)


class Batch(unittest.TestCase):
    def test_demo(self):
        z=example()
        self.assertEqual([x['point']['batches'] for x in z['top']],[3,2])
        self.assertEqual(z['top'][0]['details']['bill']['total'],amount("20.4"))
        self.assertEqual(z['failures'],{'time':1,'bill':1})
        b=z['top'][0]['details']['bill']
        s=rescue(b,b['total'],[(0,8),(12,29)],24,6,{'meter':(1,'1.20')},{'pad':3})
        self.assertEqual(s['total'],29)
        self.assertEqual(s['job']['missing'],1)
    def test_gap(self):
        t=arrange([(0,5),(8,13)],3,4)
        self.assertEqual(t['extend_last'],3)
        self.assertIsNone(arrange([],1,1)['extend_last'])
        with self.assertRaises(ValueError):
            arrange(None,1,1)
    def test_amounts(self):
        with self.assertRaises(ValueError):
            scalar(amount('1/3'))
        self.assertEqual(scalar(amount('0.10')),0.1)
    def test_unknown(self):
        self.assertEqual(shortlist({},lambda p:({'a':None},(),{}))['status'],'unknown')
        self.assertEqual(shortlist({},lambda p:({'a':False},(),{}))['status'],'infeasible')
        self.assertFalse(shortlist({'t':[1,2]},lambda p:({'x':True},(1,),{}),limit=1)['decisive'])


if __name__=='__main__':
    import json
    print(json.dumps(example(),default=scalar))
    unittest.main()
