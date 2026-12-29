"""Synthetic counterexample and executable checks for Plan Audit 4.0."""
import json
import unittest
import tempfile
from pathlib import Path
from evidence import bind, locate, schedule, remaining
from proof import compare, contrast, dot, exact, threshold
from planner import q, book, check
from example import scenario


def witness():
    # Control and treatment are monitored over two days.
    c = [0,1,0]
    aliased = [[1,0,0],[1,0,0],[1,1,1],[1,1,1]]
    balanced = [[1,0,0],[1,1,0],[1,0,1],[1,1,1]]
    return contrast(aliased,c),contrast(balanced,c)


def budget():
    originals = {"draft-1":{"pairs":2},"draft-2":{"pairs":4},"draft-3":{"pairs":5}}
    return [compare({"pairs":[2,3,4]},scenario(cap,cal),originals)
            for cap,cal in [(43,[(0,28)]),(34,[(0,10),(12,24)])]]


class Counterexamples(unittest.TestCase):
    def test_confound(self):
        a,b = witness()
        self.assertFalse(a["estimable"])
        self.assertEqual(a["alias"],[0,1,-1])
        self.assertEqual(b["weights"],[q("-1/2"),q("1/2")]*2)
        self.assertEqual(b["iid_variance_factor"],1)

    def test_rank_is_not_decisive(self):
        x = [[1,0,0,0],[1,1,0,0],[1,0,1,1],[1,1,1,1]]
        self.assertTrue(contrast(x,[0,1,0,0])["estimable"])
        self.assertFalse(contrast(x,[0,0,1,0])["estimable"])

    def test_revision(self):
        a,b = budget()
        self.assertEqual([x["choice"]["point"]["pairs"] for x in [a,b]],[4,3])
        self.assertEqual(a["runner_up"]["point"]["pairs"],3)
        self.assertIs(b["audits"]["draft-3"]["feasible"],False)
        self.assertEqual(b["nearest_feasible"]["draft-2"]["changes"],{"pairs":[4,3]})
        self.assertNotIn("cash",b["one_bound_only"])
        restored = compare({"pairs":[4]},scenario(34,[(0,28)]))
        self.assertEqual(restored["one_bound_only"]["cash"]["change"],q("8.50"))

    def test_stop(self):
        evaluator = scenario(100,[(0,100)])
        self.assertFalse(compare({"pairs":[2,3]},evaluator,limit=1)["decisive"])
        self.assertEqual(threshold([2,3,4],lambda v:v>=3)["last_failure"],2)
        self.assertFalse(threshold([1,2,3],lambda v:None if v==2 else v>=3)["complete_to_first"])

    def test_missing(self):
        r = compare({"x":[1,2]},lambda p:({"cash":check(p["x"],"<=",None)},(),{}))
        self.assertEqual((r["unresolved"],r["status"]),(2,"undetermined"))

    def test_replay(self):
        windows = {"A":[(0,5),(6,9)]}
        jobs = {"x":(2,["A"],[]),"y":(3,["A"],["x"])}
        plan = book(windows,jobs)["schedule"]
        self.assertFalse(schedule(windows,jobs,plan))
        for bad in [{"y":[0,3]}, {"x":[0,2],"y":[1,4]}, {"x":[0,2],"y":[3,6]}]:
            self.assertTrue(schedule(windows,jobs,bad))

    def test_anchor(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,"x.txt").write_text("alpha beta\fnew   price",encoding="utf8")
            Path(d,"s.json").write_text('{"a":[3]}',encoding="utf8")
            rows=locate(d,[dict(id="f1",file="x.txt",quote="new price",page=2),
                           dict(id="f2",file="x.txt",quote="alpha",page=2),
                           dict(id="f3",file="s.json",pointer="/a/0",value=3)])
            self.assertEqual([r["found"] for r in rows],[True,False,True])

    def test_no_time_travel(self):
        windows = {"A":[(0,10),(12,26)]}
        left = remaining(windows,15,{"A":[(17,20),(19,22)]})
        self.assertEqual(left["A"],[(15,17),(22,26)])
        self.assertFalse(book(left,{"redo":(6,["A"],[])})["ok"])
        gap = {"A":[(0,17),(18,19)]}
        result = book(gap,{i:(2,["A"],[]) for i in range(9)})
        self.assertIs(result["ok"],False)
        self.assertLess(result["nodes"],20)

    def test_damaged_output(self):
        c={"case_id":"d","output_contract":{"required_fields":["plan","change"]}}
        r={"case_id":"d","plan":[{"n":4}],"change":"reduced"}
        p={"/plan/0/n":4}
        self.assertFalse(bind(c,r,p)["errors"])
        r["plan"][0]["n"]=5
        self.assertTrue(bind(c,r,p)["errors"])
        del r["change"]
        self.assertTrue(bind(c,r,{})["errors"])


if __name__=="__main__":
    print(json.dumps({"contrast":witness(),
                      "selected":[r["choice"]["point"] for r in budget()]},default=exact))
    unittest.main(verbosity=2)
