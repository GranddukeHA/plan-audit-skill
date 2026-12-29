import copy
import unittest
from reconcile import review,read
from pathlib import Path
from tempfile import TemporaryDirectory


def demo():
    expected=[{"key":"old","rev":"1","total":2,"faults":["time","fee"]},
              {"key":"old","rev":"2","total":4,"faults":[]}]
    out=dict(case_id=42,table=copy.deepcopy(expected),plan=dict(pay=4,free=6,
             intervals=[[0,2],[4,6]]),basis="Terms A")
    def check(x):
        return review(x,42,["table","plan","basis"],strict=True,required=["/basis"],
            expected={"plan":{"pay":4,"free":6}},
            tables=[("/table",expected,["key","rev"],["faults"])],
            jobs=[("/plan/intervals",[[0,2],[4,8]],2,2)])
    return out,check


class ReadBack(unittest.TestCase):
    def test_equivalent(self):
        x,check=demo()
        self.assertFalse(check(x))
        x["table"][0]["faults"].reverse()
        x["table"].reverse()
        x["plan"]["intervals"][-1]=[6,8]
        self.assertFalse(check(x))

    def test_corruption(self):
        for error in [
            lambda x:x["table"].__setitem__(0,x["table"][1]),
            lambda x:x["table"][0].update(rev=1),
            lambda x:x["table"][0].update(total="2"),
            lambda x:x["table"][0]["faults"].append("time"),
            lambda x:x["plan"].update(pay=5,free=5),
            lambda x:x.update(basis="  "),
            lambda x:x["plan"].update(intervals=[[0,2],[3,5]]),
            lambda x:x["plan"].update(intervals=[[4,6],[5,7]]),
            lambda x:x["plan"].update(intervals=[[0,2],[4,True]]),
            lambda x:x.update(case_id=42.0)]:
            x,check=demo()
            error(x)
            self.assertTrue(check(x))

    def test_parse(self):
        with TemporaryDirectory() as d:
            f=Path(d)/'temp.json'
            for s in ['{"n":1,"n":2}','{"n":NaN}']:
                f.write_text(s,encoding='utf8')
                with self.assertRaises(ValueError):
                    read(f)


if __name__=="__main__":
    unittest.main()
