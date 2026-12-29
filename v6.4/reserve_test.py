"""Synthetic optical recheck under delayed diagnostics."""
import unittest
from planner import check, book, q
from reserve import policy, card
from evidence import remaining, schedule

ACTIONS = {"stop":[], "redo-L":["L"], "redo-R":["R"], "redo-both":["L","R"]}
OPTIONS = {"short":list(ACTIONS), "long":list(ACTIONS)}
SIGNALS = {"ok":"clear", "L":"alarm", "R":"alarm"}


def assess(plan, action, event):
    chosen = ACTIONS[action]
    # Original work was prepaid. End times differ by the slot reserved in advance.
    end,fee = {"short":(14,1), "long":(18,3)}[plan]
    free = remaining({"optics":[(0,end)]},10)
    jobs = {k:(4,["optics"],[]) for k in chosen}
    run = book(free,jobs)
    if run["ok"] and schedule(free,jobs,run["schedule"]):
        raise ArithmeticError("invalid replay")
    bill = 20+fee+2*len(chosen)
    gates = {"covers_loss":{"ok":event=="ok" or event in chosen},
             "time":run,"budget":check(bill,"<=",27,"credits","demo")}
    return gates,bill,dict(sunk=20,reservation=fee,repeats=chosen,available=free)


def demo5():
    return policy(OPTIONS,SIGNALS,assess)


class Recovery(unittest.TestCase):
    def test_signal(self):
        r = demo5()
        self.assertEqual(r['checked'],24)
        self.assertEqual((r['actual']['choice'],r['actual']['worst']),("long",27))
        a = r['actual']['plans']["long"]["actions"]
        self.assertEqual(a["alarm"]["action"],"redo-both")
        self.assertEqual(a['clear']["action"],"stop")
        self.assertEqual(len(a["alarm"]["events"]),2)
        self.assertIn("27",card(r,"点")[1])
        self.assertEqual(r["perfect_information"]["choice"],"short")
        self.assertEqual(r["ideal_saving"],4)
        self.assertEqual(r["fixed_action"]["worst"],27)

    def test_same_observation(self):
        r = policy({"short":list(ACTIONS)},SIGNALS,assess)
        self.assertEqual(r["actual"]["status"],"no_policy")
        self.assertEqual(len(r["actual"]["plans"]["short"]["blocked"]["alarm"]),4)
        self.assertIsNone(r["ideal_saving"])
        self.assertEqual(r["perfect_information"]["worst"],23)

    def test_revealed(self):
        r = policy(OPTIONS,{e:e for e in SIGNALS},assess)
        self.assertEqual(r["actual"]["worst"],23)
        self.assertEqual(r["ideal_saving"],0)
        self.assertEqual(r["actual"]["plans"]["short"]["actions"]["L"]["action"],"redo-L")

    def test_incomplete(self):
        def unknown(p,a,e):
            gates,cost,rows = assess(p,a,e)
            if p=="short":
                gates["time"] = {"ok":None}
            return gates,cost,rows
        r = policy(OPTIONS,SIGNALS,unknown)
        self.assertEqual(r['actual']['status'],"best_seen")
        self.assertIsNone(r['ideal_saving'])
        r = policy({"short":list(ACTIONS)},SIGNALS,unknown)
        self.assertEqual(r['actual']['status'],"undetermined")
        self.assertEqual(len(card(r,'点')),2)

    def test_budget_and_identifiers(self):
        for options in ({},{"other":[]},{"x":["x","x"]}):
            with self.assertRaises(ValueError):
                policy(options,SIGNALS,assess)
        with self.assertRaises(ValueError):
            policy(OPTIONS,SIGNALS,assess,limit=23)
        with self.assertRaises(TimeoutError):
            policy(OPTIONS,SIGNALS,assess,seconds=0)
        with self.assertRaises(ValueError):
            policy(OPTIONS,SIGNALS,lambda *args:({"x":{"ok":1}},0,{}))

    def test_ties_and_precision(self):
        r = policy({"P":["x"],"Q":["y"]},{"e":"clear"},lambda *args:({"x":{"ok":True}},"0.03",{}))
        self.assertEqual(r["actual"]["ties"],["P","Q"])
        self.assertEqual(r["actual"]["worst"],q("3/100"))
        self.assertEqual(r["actual"]["choice"],"P")


if __name__ == "__main__":
    print(*card(demo5(),"点"),sep="\n")
    unittest.main(verbosity=2)
