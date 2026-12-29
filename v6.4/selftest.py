"""Run with python3 selftest.py. Synthetic regression checks, no network or case files."""
import unittest
from planner import item, q, check, search, book
from verify import verify
from example import demo, scenario


class TestPlan(unittest.TestCase):
    def test_decimal(self):
        self.assertTrue(check(item(3, "0.1")["amount"], "<=", "0.3")["ok"])
        self.assertFalse(check("0.3", "<", "0.3")["ok"])
        self.assertEqual(check("0.3", ">=", "0.1")["slack"], q("0.2"))

    def test_pack(self):
        self.assertEqual(item(7, 4, 3, 1)["amount"], 8)
        self.assertEqual(item(8, 4, 3, 1)["amount"], 12)
        self.assertEqual(item(1, 4, 3, 7)["balance"], 6)
        with self.assertRaises(ValueError):
            item(-1, 4)

    def test_demo(self):
        a, b = demo()
        for r, n, cost, count in [(a, 4, "42.50", 3), (b, 3, 31, 2)]:
            report = r["comparison"]
            self.assertEqual(report["feasible"], count)
            self.assertEqual(report["best"]["point"]["pairs"], n)
            self.assertEqual(report["best"]["ledger"]["cost"], q(cost))
            self.assertIn("domain", r["as_given"]["w2"]["failed"])
        self.assertEqual(set(b["as_given"]["v3"]["failed"]), {"cash", "booking"})

    def test_gap(self):
        self.assertFalse(book({"m": [(0, 4), (6, 10)]}, {"t": (8, ["m"], [])})["ok"])
        self.assertTrue(book({"m": [(0, 4), (6, 10)]}, {"t": (4, ["m"], [])})["ok"])

    def test_two_independent_limits(self):
        p = {"pairs": 4}
        self.assertLess(q(7) * q("8.50") / 3 + 12 + 5, 40)
        cash, _, _ = scenario(40, [(0, 28)])(p)
        self.assertFalse(cash["cash"]["ok"])
        self.assertTrue(cash["booking"]["ok"])
        time, _, _ = scenario(43, [(0, 15), (17, 30)])(p)
        self.assertTrue(time["cash"]["ok"])
        self.assertFalse(time["booking"]["ok"])

    def test_reorder(self):
        r = book({"m": [(0, 10)], "a": [(0, 4)]},
                 {"x": (6, ["m"], []), "y": (4, ["a", "m"], [])})
        self.assertEqual(r["schedule"], {"y": (0, 4), "x": (4, 10)})

    def test_dependency(self):
        cal = {"m": [(0, 10)], "a": [(0, 4)]}
        jobs = {"x": (6, ["m"], []), "y": (4, ["a"], ["x"])}
        self.assertFalse(book(cal, jobs)["ok"])
        self.assertIsNone(book(cal, jobs, max_nodes=1)["ok"])
        jobs["x"] = (1, ["m"], ["y"])
        with self.assertRaises(ValueError):
            book(cal, jobs)

    def test_invalid_input(self):
        for levels in [[], [1, 1], [None]]:
            with self.assertRaises(ValueError):
                search({"pairs": levels}, scenario(99, [(0, 60)]))
        with self.assertRaises(ValueError):
            book({"m": [(0, 1)]}, {"task": (-1, ["m"], [])})

    def test_unknown(self):
        self.assertEqual(search({"pairs": [2]}, scenario(None, [(0, 60)]))["status"], "undetermined")
        self.assertEqual(search({"pairs": [2]}, scenario(0, [(0, 60)]))["status"], "infeasible")
        self.assertEqual(search({"pairs": [2, 3]}, scenario(99, [(0, 60)]), limit=1)["status"], "best_seen")

    def test_ties(self):
        report = search({"x": [1, 2]}, lambda p: ({"a": check(p["x"], ">", 0)}, [1], {}))
        self.assertEqual(report["ties_seen"], 2)

    def test_fields(self):
        c = {"case_id": "A", "output_contract": {"required": ["answer"],
             "properties": {"answer": {"type": "array", "minItems": 1,
                                       "items": {"type": "integer"}}}}}
        self.assertFalse(verify(c, {"case_id": "A", "answer": [2]})[0])
        for bad in [{"case_id": "A"}, {"case_id": "B", "answer": [2]},
                    {"case_id": "A", "answer": []}, {"case_id": "A", "answer": [False]}]:
            self.assertTrue(verify(c, bad)[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
