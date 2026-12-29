"""Small synthetic usage example. No official data or solution."""
import json
from planner import item, check, book, search, evaluate_row


def scenario(budget, windows):
    def evaluate(p):
        n = p["pairs"]
        # One matched pair per block, two samples plus one reference, single setup.
        supplies = item(2 * n, price="8.50", pack=3, stock=1)
        cost = supplies["amount"] + 3 * n + 5
        jobs = {"setup": (4, ["meter"], [])}
        for i in range(n):
            jobs["pair" + str(i + 1)] = (6, ["meter"], ["setup"])
        run = book({"meter": windows}, jobs)
        hard = {"domain": check(n, "in", [2, 3, 4], "pairs", "example D"),
                "cash": check(cost, "<=", budget, "credits", "example C"),
                "booking": run}
        return hard, (-n, cost), {"supplies": supplies, "cost": cost, "readings": 3*n}
    return evaluate


def demo():
    rows = []
    for label, cap, windows in [("initial", 43, [(0, 28)]),
                                ("revised", 34, [(0, 10), (12, 24)])]:
        evaluate = scenario(cap, windows)
        original = {code: evaluate_row({"pairs": n}, evaluate)
                    for code, n in [("u1", 2), ("v3", 4), ("w2", 5)]}
        report = search({"pairs": [2, 3, 4]}, evaluate)
        rows.append({"scenario": label, "as_given": original, "comparison": report})
    return rows


if __name__ == "__main__":
    print(json.dumps(demo(), default=str, indent=2))
