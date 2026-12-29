"""Reproducible examples and negative tests. No user inputs or official cases."""
import json
import tempfile
import unittest
from itertools import permutations, product
from pathlib import Path
from proof import exact, contrast
from planner import check, q
from decision import timeline, decide, boundary
from evidence import deliver, bind

OPTIONS = {"A":(8,6), "B":(11,4), "C":(10,5), "D":(6,3)}
DOMAIN = {"n":[2,3], "route":list(OPTIONS)}
DRAFTS = {"lab-v1":{"n":3,"route":"A"}, "lab-v2":{"n":3,"route":"D"},
          "lab-v3":{"n":3,"route":"C"}}


def rules(cap, minutes):
    # In D, treatment and day are confounded. Other routes balance both days.
    good = [[1,0,0],[1,1,0],[1,0,1],[1,1,1]]
    bad = [[1,0,0],[1,0,0],[1,1,1],[1,1,1]]
    cert = {k:contrast(bad if k=="D" else good,[0,1,0]) for k in OPTIONS}
    def run(p):
        cost,t = OPTIONS[p["route"]]
        bill = cost*p["n"]
        used = t*p["n"]
        proof = cert[p["route"]]
        gates = {"effect":{"ok":proof["estimable"]},
                 "cash":check(bill,"<=",cap,"credits","demo"),
                 "time":check(used,"<=",minutes,"min","demo")}
        return gates, (-p["n"],bill,used), dict(bill=bill, minutes=used, effect=proof)
    return run


def demo4():
    stages = timeline(DOMAIN, {"before":rules(24,18), "after":rules(24,12)},
                      DRAFTS,retain=lambda p:p['n']==3)
    def trial(d):
        return decide(dict(DOMAIN,n=[3]), rules(24+d["cash"],12+d["minutes"]))
    grid = boundary({"cash":[0,3,6,9], "minutes":[0,3,6]},trial)
    return stages,grid


class TestDecision(unittest.TestCase):
    def test_table_order(self):
        identities = list(product(["s0","s1"],["m","k","q"]))
        tables = [dict(path="/audits",keys=["/stage","/code"],required_rows=identities)]
        case = dict(case_id="example",output_contract=["audits","cost"])
        def check_rows(ids):
            out = dict(case_id="example",audits=[dict(stage=s,code=k) for s,k in ids],cost=12)
            self.assertFalse(bind(case,out,{"/cost":12})["errors"])
            return bind(case,out,{"/cost":12},tables=tables)["errors"]
        for i,j in permutations(range(6),2):
            damaged = identities[:]
            damaged[i] = damaged[j]
            self.assertTrue(check_rows(damaged))
        for ordering in permutations(identities):
            self.assertFalse(check_rows(ordering))

    def test_replay(self):
        s,g = demo4()
        self.assertEqual(s['before']['result']['choice']['point'],DRAFTS['lab-v1'])
        self.assertEqual(s["after"]["forced"]["failed"],["time"])
        self.assertEqual(s["after"]["least_edits_to_parent"]["changes"],{"n":[3,2]})
        self.assertEqual(s["after"]["result"]["feasible"],3)

    def test_core(self):
        s,g = demo4()
        t = s['after']['result']['target']
        self.assertEqual(t['core'],['cash','effect','time'])
        self.assertEqual(sum(t['first_failure'].values()),4)
        for gate,w in t["omit_one"].items():
            tests,_,_ = rules(24,12)(w["point"])
            self.assertEqual([k for k in t["core"] if not tests[k]["ok"]],[gate])

    def test_grid(self):
        s,g = demo4()
        self.assertTrue(g["complete"])
        self.assertEqual(g["checked"],12)
        self.assertEqual([list(r["increment"].values()) for r in g['frontier']],
                         [[0,6],[6,3],[9,0]])
        self.assertTrue(all(z['ok'] is False for r in g["frontier"] for z in r["previous"]))
        self.assertNotIn('D',[r['point']['route'] for r in g['frontier']])

    def test_partial_or_unknown(self):
        a = decide(DOMAIN,rules(0,0),limit=1)
        self.assertEqual(a["target"]["status"],"undetermined")
        b = decide(DOMAIN,rules(None,12),retain=lambda p:p["n"]==3)
        self.assertEqual(b["target"]["status"],"undetermined")
        c = decide(DOMAIN,rules(9,3),retain=lambda p:False)
        self.assertEqual(c["target"]["status"],"empty_domain")
        grid = boundary({'x':[0,1],'y':[0]},lambda d:b)
        self.assertFalse(grid['complete'])
        self.assertFalse(boundary({'x':[0,1],'y':[0]},lambda d:a,limit=1)['complete'])

    def test_nonmonotone(self):
        def run(d):
            return decide({},lambda p:({"pass":{"ok":d['x']+d['y']==2}},(0,),{}))
        g = boundary({'x':[0,1,2],'y':[0,1,2]},run)
        self.assertEqual(len(g['frontier']),3)
        self.assertIs(g['grid'][-1]['ok'],False)
        with self.assertRaises(ValueError):
            boundary({'x':[0,1,1],'y':[0]},run)

    def test_unknown_and_bad_inputs(self):
        with self.assertRaises(ValueError):
            decide({'x':[0,1]},lambda p:({str(p['x']):{"ok":False}},(),{}))
        with self.assertRaises(ValueError):
            decide(DOMAIN,rules(10,9),retain=lambda p:None)
        with self.assertRaises(ValueError):
            timeline(DOMAIN,{},{"__prior__":{}})

    def test_candidate_collision(self):
        case = dict(case_id='x',output_contract=['audits','n'])
        rows = [{"id":'X',"version":k} for k in (1,2,3)]
        out = dict(case_id='x',audits=rows,n=2)
        tables = [dict(path="/audits",keys=["/id","/version"],
                       required_rows=[["X",k] for k in (1,2,3)])]
        with tempfile.TemporaryDirectory() as d:
            file = Path(d)/"result.json"
            self.assertTrue(deliver(case,out,file,{"/n":2},tables=tables)["written"])
            saved = file.read_bytes()
            out['audits'][-1] = dict(rows[0])
            self.assertFalse(bind(case,out,{"/n":2})["errors"])
            r = deliver(case,out,file,{"/n":2},tables=tables)
            self.assertFalse(r["written"])
            self.assertEqual(r["tables"][0]['missing'],[("X",3)])
            self.assertEqual(file.read_bytes(),saved)
            out["audits"][-1] = {"id":'X',"version":"3"}
            self.assertFalse(deliver(case,out,file,{"/n":2},tables=tables)["written"])
            out["audits"][-1] = {"id":'X',"version":3}
            self.assertFalse(deliver(case,out,file,{"/n":3},tables=tables)["written"])


if __name__ == "__main__":
    s,g = demo4()
    print(json.dumps({"choice":[r["result"]["choice"]["point"] for r in s.values()],
                      "target":s["after"]["result"]["target"],
                      "frontier":[z["increment"] for z in g["frontier"]]},default=exact))
    unittest.main(verbosity=2)
