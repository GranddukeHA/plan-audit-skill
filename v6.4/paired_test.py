"""Synthetic development examples. No measured data."""
from paired import isolate, batch, repeat, scan
from blocks import scalar
from decimal import Decimal
from itertools import combinations
from fractions import Fraction
import unittest


def example(reverse):
    # One purchase, two billable categories, an indivisible operation.
    def measure(p,rev):
        return batch(p['runs'],5,[(2,14),(20,36)],Decimal("18.25"),3,
                     {'reading':(p['cycles'],Decimal("0.75"))},
                     {'strip':(2,2,4,6)}, {'suitable':p['cycles']>=2},reverse=rev)
    return scan({'runs':[2,3,4,5],'cycles':[1,2,3]},measure,
                lambda p,b:(-p['runs'],-p['cycles'],b['cost']),
                previous={'runs':5,'cycles':3},proposals=[{'runs':4,'cycles':1}],reverse=reverse)


class Prescribed(unittest.TestCase):
    def test_probes(self):
        from paired import probes
        from reconcile import review
        x={'case_id':1,'p/q':[{'id':1,'v':5},{'id':2,'v':6}],'slots':[[0,1],[1,2]]}
        def check(y):
            return review(y,1,x.keys(),tables=[('/p~1q',x['p/q'],['id'],[])],
                          jobs=[('/slots',[(0,5)],2,1)])
        bad={'/p~1q/1/v':5,'/slots/0':[1,2]}
        good={'/p~1q':lambda a:a[::-1],'/slots/1':[3,4]}
        self.assertEqual(len(probes(check,x,bad,good)),5)
        with self.assertRaises(AssertionError):
            probes(lambda o:[],x,bad,good)
        with self.assertRaises(ValueError):
            probes(check,x,{'/p~1q/1/v':6},good)
    def test_fixed_versus_free(self):
        from proof import contrast
        x=[[1,int(i>=2),i] for i in range(4)]
        free=contrast(x,[0,1,0])
        self.assertTrue(free['estimable'])
        def test(w,reverse):
            return isolate('AABB',w,{'A':-1,'B':1},{'drift':range(4)},reverse=reverse)
        for rev in (False,True):
            self.assertTrue(test(free['weights'],rev)['valid'])
            w=[-.5,-.5,.5,.5]
            self.assertEqual(test(w,rev)['failures']['drift']['residual'],2)

    def test_exhaustive(self):
        for k in range(2,6):
            for a in combinations(range(k*2),k):
                lab=['A' if i in a else 'B' for i in range(k*2)]
                w=[Fraction(-1 if key=='A' else 1,k) for key in lab]
                args=(lab,w,{'A':-1,'B':1},{'slope':range(2*k)})
                x=isolate(*args)
                self.assertEqual(x,isolate(*args,reverse=True))
                self.assertEqual(x['valid'],2*sum(a)==sum(range(2*k)))

    def test_wrong_scale(self):
        c=isolate('AB',[-2,2],{'A':-1,'B':1},{'constant':[1,1]})
        self.assertEqual(set(c['failures']),{'A','B'})
        with self.assertRaises(ValueError):
            isolate('AB',[-1,1],{'A':-1,'B':1},{'A':[1,2]})

    def test_pair(self):
        left,right=example(False),example(True)
        for row in left['top']+left['original']+[left['held']]:
            row['record'].pop('schedule')
        self.assertEqual(left,right)
        self.assertEqual(left['top'][0]['point'],dict(runs=3,cycles=3))
        self.assertEqual(left['held']['record']['extra_money'],8)
        self.assertEqual(left['original'][0]['record']['rejected'],['suitable'])

    def test_retry_uses_actual_finish(self):
        slots=[(2,14),(20,36)]
        params=(slots,30,3,{'x':(2,1)},{'y':(2,2,4,6)})
        x=batch(3,5,*params,{'c':True})
        for rev in (False,True):
            y=repeat(x,x['schedule'],*params,reverse=rev)
            z=repeat(x,[[2,7],[7,12],[29,34]],*params,reverse=rev)
            self.assertTrue(y['time_ok'])
            self.assertFalse(z['time_ok'])
            self.assertEqual(y['deadline'],31)
            self.assertEqual(y['cumulative'],23)
            self.assertEqual(y['new_packs'],{'y':1})
            self.assertTrue(y['cash_ok'])
            self.assertFalse(y['stock_sufficient'])

    def test_invalid(self):
        for bad in [dict(z=None),dict(z=0),{}]:
            with self.assertRaises(ValueError):
                batch(1,1,[],3,0,{},{},bad)
        with self.assertRaises(ValueError):
            batch(1,1,[],None,0,{},{},{'z':True})
        z=batch(1,1,[],3,0,{},{},{'z':True})
        self.assertEqual(z['rejected'],['window'])
        self.assertIsNone(z['extra_time'])

    def test_ties_and_infeasibility(self):
        for ok in (True,False):
            a=[scan({'t':[2,1],'g':['x','y']},lambda p,r:dict(rejected=[] if ok else ['bad']),
                    lambda p,b:(1,),reverse=rev) for rev in (False,True)]
            self.assertEqual(a[0],a[1])
            self.assertEqual(a[0]['ties'],4 if ok else 0)
        with self.assertRaises(TimeoutError):
            scan({'a':[1]},None,None,seconds=-1)


if __name__=='__main__':
    import json
    print(json.dumps(example(False),default=scalar))
    unittest.main()
