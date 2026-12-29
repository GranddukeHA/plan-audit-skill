"""Plan Audit 4.0. Decisions, necessary blockers and joint recovery on finite sets."""
from itertools import product
from time import monotonic
from planner import q
from proof import compare


def decide(domains, evaluate, originals=None, *, retain=None, visit=None, **bounds):
    """Drop-in compare. retain(point) restricts a SECOND query (e.g. preserve
    original power requirement). All points remain in the ordinary optimization.
    Keep one witness per distinct failure set. No claims about unscanned points.
    """
    labels = None
    patterns = {}
    unknown = n = 0
    possible = None

    def observe(row):
        nonlocal labels, unknown, n, possible
        if visit:
            visit(row)
        if labels is None:
            labels = tuple(sorted(row['checks']))
        if set(labels) != set(row['checks']):
            raise ValueError("inconsistent hard conditions across points")
        p = row["point"]
        keep = True if retain is None else retain(dict(p))
        if type(keep) is not bool:
            raise ValueError("retain must return a boolean")
        if not keep:
            return
        n += 1
        if row["unknown"]:
            unknown += 1
        elif row["feasible"]:
            if possible is None or row['rank'] < possible['rank']:
                possible = row
        elif possible is None:
            key = frozenset(row["failed"])
            if key not in patterns:
                patterns[key] = {"point":p, "count":0}
            patterns[key]["count"] += 1

    r = compare(domains, evaluate, originals, visit=observe, **bounds)
    info = dict(scope="retained subset" if retain is not None else "whole domain",
                checked=n, with_unknown=unknown)
    r["target"] = info
    if possible is not None:
        info.update(status="attainable", witness=possible["point"])
    elif not r["exhausted"] or unknown:
        info.update(status="undetermined")
    elif n == 0:
        info.update(status="empty_domain")
    else:
        # A core hits every observed failure set. Deleting a redundant gate
        # cannot make a previously indispensable gate redundant.
        core = set(labels)
        for name in labels:
            if all(bad & (core - {name}) for bad in patterns):
                core.remove(name)
        # Disjoint first-failure counts cover the entire target population.
        counts = dict.fromkeys(sorted(core), 0)
        drops = {}
        for bad, rec in patterns.items():
            active = sorted(core & bad)
            counts[active[0]] += rec['count']
            if len(active) == 1:
                drops.setdefault(active[0], dict(point=rec["point"],
                                                  also_fails_outside_core=sorted(bad-core)))
        if set(drops) != core or sum(counts.values()) != n:
            raise ArithmeticError("incomplete conflict certificate")
        info.update(status="impossible", core=sorted(core),
                    first_failure=counts, omit_one=drops)
    return r


def boundary(axes, trial, *, limit=400, seconds=30):
    """Exactly two explicitly permitted, increasing resource increments, starting at 0.
    trial(delta) reruns the FULL constrained search for the required capability.
    Report all nondominated feasible grid points. No monotonicity assumption.
    """
    if len(axes) != 2:
        raise ValueError("supply exactly two ordered axes")
    x, y = axes
    a,b = [list(map(q, levels)) for levels in axes.values()]
    for levels in (a,b):
        if not levels or levels[0] != 0 or any(t<=s for s,t in zip(levels,levels[1:])):
            raise ValueError("use increasing nonnegative increments including zero")
    stop = monotonic()+seconds
    grid = {}
    front = []
    best_y = len(b)
    unknown = 0
    for i,j in product(range(len(a)), range(len(b))):
        if len(grid)>=limit or monotonic()>=stop:
            break
        delta = {x:a[i],y:b[j]}
        r = trial(dict(delta))
        choice = r["choice"]
        ok = True if choice is not None else False if r["decisive"] else None
        if ok is None:
            unknown += 1
        grid[i,j] = dict(increment=delta, ok=ok, feasible_seen=r["feasible"],
                         checked=r["checked"], total=r["total"], decisive=r["decisive"])
        if ok and j<best_y:
            best_y = j
            prev = [grid[z] for z in [(i-1,j),(i,j-1)] if z in grid]
            front.append(dict(grid[i,j], point=choice["point"], previous=prev))
    size = len(a)*len(b)
    complete = len(grid)==size and not unknown
    return dict(cells=size, checked=len(grid), unresolved=unknown, complete=complete,
                status=("exact" if complete else "seen_only"), frontier=front,
                grid=list(grid.values()))


def timeline(domains, scenarios, originals, *, retain=None, **bounds):
    """For successive versions with the same mutable domain. Reprice the last
    chosen design under the next contract BEFORE reoptimizing. No carry over
    after a stage without a feasible witness. Freeze past work in the callbacks.
    """
    if "__prior__" in originals:
        raise ValueError("reserved id: __prior__")
    steps = {}
    prior = parent = None
    for label, f in scenarios.items():
        candidates = dict(originals)
        if prior is not None:
            candidates["__prior__"] = prior
        outcome = decide(domains, f, candidates, retain=retain, **bounds)
        forced = outcome["audits"].pop("__prior__", None)
        repair = outcome["nearest_feasible"].pop("__prior__", None)
        steps[label] = dict(parent=parent, forced=forced, least_edits_to_parent=repair,
                            result=outcome)
        parent = label
        prior = outcome["choice"]["point"] if outcome["choice"] is not None else None
    return steps
