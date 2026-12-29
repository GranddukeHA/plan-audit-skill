"""Plan Audit 4.0. Witnesses for contrasts, feasible choices and changes. Standard library."""
from collections import Counter
from fractions import Fraction
from planner import q, evaluate_row, search, check


def dot(x, y):
    if len(x) != len(y):
        raise ValueError("incompatible vectors")
    return sum((a*b for a,b in zip(x, y)), Fraction())


def contrast(X, target):
    """For mean X beta, prove whether c' beta is identifiable. Small exact designs only."""
    c = list(map(q, target))
    x = [list(map(q, row)) for row in X]
    p = len(c)
    if not x or not any(c) or any(len(row) != p for row in x):
        raise ValueError("nonempty rectangular design and nonzero contrast required")
    cols = list(zip(*x))
    # Solve (X'X)u=c while tracking left transformations on I. The resulting
    # vector Xu has minimum norm among all w satisfying X'w=c.
    a = [[dot(j,k) for k in cols] + [c[i]] + [q(int(i == h)) for h in range(p)]
         for i,j in enumerate(cols)]
    pivots = []
    for j in range(p):
        r = len(pivots)
        v = next((i for i in range(r,p) if a[i][j]), None)
        if v is None:
            continue
        a[r],a[v] = a[v],a[r]
        div = a[r][j]
        a[r] = [z/div for z in a[r]]
        for i in range(p):
            if i != r and a[i][j]:
                a[i] = [z - a[i][j]*h for z,h in zip(a[i], a[r])]
        pivots.append(j)
    info = {"n_rows":len(x), "rank":len(pivots), "columns":p}
    for row in a[len(pivots):]:
        if row[p]:
            h = [z/row[p] for z in row[p+1:]]
            if any(dot(t,h) for t in x) or dot(c,h) != 1:
                raise ArithmeticError("invalid alias witness")
            return dict(info, estimable=False, alias=h, effect_shift=1)
    u = [Fraction()]*p
    for i,j in enumerate(pivots):
        u[j] = a[i][p]
    w = [dot(row,u) for row in x]
    if [dot(col,w) for col in cols] != c:
        raise ArithmeticError("invalid contrast weights")
    return dict(info, estimable=True, weights=w, iid_variance_factor=dot(w,w))


def compare(domains, evaluate, originals=None, *, limit=200000, seconds=20, visit=None):
    """Scan a finite design once. Originals map versioned IDs to design settings only.
    evaluate returns (checks, numeric lexicographic loss, evidence ledger).
    A repair minimizes number of changed settings, then uses the supplied loss.
    """
    originals = originals or {}
    audit = {}
    nearest = {}
    for code, old in originals.items():
        if set(old) != set(domains):
            raise ValueError("align candidate settings with domain keys: " + str(code))
        original = evaluate_row(old, evaluate)
        for name, levels in domains.items():
            gate = check(old[name], "in", levels)
            if gate["ok"] is not True:
                label = "level:" + name
                original["checks"][label] = gate
                original["unknown" if gate["ok"] is None else "failed"].append(label)
        original["feasible"] = False if original["failed"] else None if original["unknown"] else True
        audit[code] = original
    top = []
    known = Counter()
    one_gate = {}
    def collect(row):
        if visit:
            visit(row)
        if row["feasible"] is True:
            top.append(row)
            top.sort(key=lambda x:x["rank"])
            del top[2:]
            for code, old in originals.items():
                if any(val is None for val in old.values()):
                    continue
                changes = {k:[v,row["point"][k]] for k,v in old.items()
                           if v != row["point"][k] or isinstance(v,bool) != isinstance(row["point"][k],bool)}
                priority = (len(changes),row["rank"])
                if code not in nearest or priority < nearest[code]["priority"]:
                    nearest[code] = dict(priority=priority, changes=changes,
                                         point=row["point"], ledger=row["ledger"])
        elif not row["unknown"]:
            reasons = tuple(sorted(row["failed"]))
            known[reasons] += 1
            if len(reasons) == 1:
                k = reasons[0]
                gate = row["checks"][k]
                if gate.get("op") in ("<=",">=") and "slack" in gate:
                    shortfall = -gate["slack"]
                    if k not in one_gate or shortfall < one_gate[k]["change"]:
                        one_gate[k] = dict(change=shortfall, point=row["point"], check=gate)
    s = search(domains, evaluate, limit=limit, seconds=seconds, visit=collect)
    summary = {k:s[k] for k in ("total","checked","feasible","unresolved","status","decisive",
                                "exhausted","failure_counts","ties_seen","first_unknown")}
    summary["choice"] = top[0] if top else None
    summary["runner_up"] = top[1] if len(top)>1 else None
    summary["audits"] = audit
    summary["nearest_feasible"] = nearest
    summary["one_bound_only"] = one_gate
    summary["failure_patterns"] = [{"failed":list(g),"count":n} for g,n in known.most_common(10)]
    summary["unclassified_failures"] = s["checked"] - s["feasible"] - s["unresolved"] - sum(known.values())
    return summary


def threshold(levels, feasible):
    """Smallest supplied ordered scalar value that works; return preceding failure."""
    if not levels or any(q(a) >= q(b) for a,b in zip(levels,levels[1:])):
        raise ValueError("provide all relevant levels in increasing order")
    previous = None
    for level in levels:
        status = feasible(level)
        if status is True:
            return {"first":level, "last_failure":previous, "complete_to_first":True}
        if status is not False:
            return {"first":None, "unknown_at":level, "complete_to_first":False}
        previous = level
    return {"first":None, "last_failure":previous, "complete_to_first":True}


def exact(x):
    """Default JSON encoder for audit sidecars only; keep result.json in the required types."""
    if isinstance(x, Fraction):
        return int(x) if x.denominator == 1 else str(x)
    raise TypeError(type(x).__name__)
