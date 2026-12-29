"""Independent checks of resources and delivery, no official data."""
from unittest import TestCase,main
from reconcile import reprice,backwards,review,serial
from blocks import invoice,arrange,amount
from decimal import Decimal
from random import Random


class Differential(TestCase):
    def test_extensions(self):
        g=Random(729130)
        for _ in range(300):
            n=g.randint(1,20)
            length=g.randint(1,8)
            windows=[(0,g.randint(1,24)),(28,28+g.randint(1,35))]
            a=arrange(iter(windows),n,length)
            ok,x=backwards(windows,n,length)
            self.assertEqual((not a['missing'],a['extend_last']),(ok,x))
            restored=[windows[0],(28,windows[1][1]+x)]
            self.assertFalse(serial(arrange(restored,n,length)['intervals'],restored,n,length))
            if x:
                self.assertGreater(arrange([windows[0],(28,restored[-1][1]-1)],n,length)['missing'],0)
    def test_charges(self):
        for stock in range(8):
            for need in range(27):
                fee={'meter':(need,Decimal('0.08'))}
                supplies={'pad':(need,stock,4,Decimal("3.50")),'case':(2,1,1,1)}
                v=invoice(1,fee,supplies)
                total,packs=reprice(1,fee,supplies)
                self.assertEqual(total,v["total"])
                self.assertEqual(packs["pad"],v["items"]["pad"]["packs"])
    def test_invisible(self):
        for data in [[{}],["\u200b"],{"ref":None},"\ufeff "]:
            self.assertTrue(review({"case_id":7,"basis":data},7,["basis"],required=["/basis"]))
        self.assertFalse(review({"case_id":7,"count":0},7,["count"],required=["/count"]))
    def test_unconfirmed(self):
        with self.assertRaises(ValueError):
            backwards(None,2,2)
        with self.assertRaises(ValueError):
            backwards([(0,4),(1,6)],2,2)
        self.assertEqual(backwards([],2,2),(False,None))
        with self.assertRaises(ValueError):
            reprice(2,{},dict(x=(4,0,0,1)))

if __name__=="__main__":main()
