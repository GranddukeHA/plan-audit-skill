"""Plan Audit 4.0. Exact accounting, finite alternatives and small shared calendars."""
import itertools
import math
from fractions import Fraction
from collections import Counter
from time import monotonic


def q(value):
    """Read exact integers, decimals or fractions. Supply original lexical decimals."""
    if value is None or isinstance(value, bool):
        raise ValueError("missing or boolean quantity")
    return Fraction(str(value))


def item(need, price, pack=1, stock=0):
    """Pay per whole pack after using available stock. No implicit rounding of cash."""
    need, price, pack, stock = map(q, (need, price, pack, stock))
    if min(need, price, stock) < 0 or pack <= 0:
        raise ValueError("invalid quantity, stock, pack or price")
    take = min(need, stock)
    count = math.ceil((need - take) / pack)
    return dict(need=need, used_stock=take, packs=count, bought=count * pack,
                balance=stock + count * pack - need, amount=count * price)


def check(actual, op, limit, unit="", source=""):
    """Unknown comparisons are never silently satisfied. Positive slack is spare."""
    row = dict(actual=actual, op=op, limit=limit, unit=unit, source=source)
    if op not in ("<=", ">=", "==", "<", ">", "in"):
        raise ValueError("unsupported comparison")
    if actual is None or limit is None:
        return dict(row, ok=None)
    if op == "in":
        if isinstance(limit, str):
            raise ValueError("membership needs a collection of levels")
        return dict(row, ok=any(actual == v and isinstance(actual, bool) == isinstance(v, bool) for v in limit))
    if op == "==":
        return dict(row, ok=actual == limit and isinstance(actual, bool) == isinstance(limit, bool))
    slack = q(limit) - q(actual)
    if op.startswith(">"):
        slack = -slack
    return dict(row, slack=slack, ok=slack >= 0 if "=" in op else slack > 0)


def evaluate_row(point, evaluate):
    """evaluate(point) returns (named hard checks, ranking tuple, ledger)."""
    checks, rank, ledger = evaluate(dict(point))
    if not isinstance(checks, dict) or not checks:
        raise ValueError("give named hard checks")
    bad, unknown = [], []
    for name, row in checks.items():
        flag = row["ok"]
        if flag is False:
            bad.append(name)
        elif flag is None:
            unknown.append(name)
        elif flag is not True:
            raise ValueError("use True/False/None for ok")
    if not bad and not unknown:
        if not isinstance(rank, (list, tuple)) or not rank:
            raise ValueError("provide a nonempty lexicographic ranking")
        rank = tuple(q(v) for v in rank)
    return dict(point=point, checks=checks, failed=bad, unknown=unknown,
                feasible=False if bad else None if unknown else True,
                rank=rank, ledger=ledger)


def search(domains, evaluate, seconds=15, limit=200000, visit=None):
    """Enumerate a finite product. Fixed settings: use {} to check a single point."""
    stop = monotonic() + seconds
    pools = {}
    for name, values in domains.items():
        if not isinstance(values, (list, tuple, range)) or not values:
            raise ValueError("empty or unspecified domain: " + name)
        if any(x is None or (isinstance(x, float) and not math.isfinite(x)) for x in values):
            raise ValueError("missing or non-finite level: " + name)
        if len(set(values)) != len(values):
            raise ValueError("duplicate levels: " + name)
        pools[name] = values
    size = math.prod(map(len, pools.values()))
    rejected, uncertain, seen, count, ties = Counter(), 0, 0, 0, 0
    first_failure = {}
    best = closest = unresolved = None
    for values in itertools.product(*pools.values()):
        if seen >= limit or monotonic() >= stop:
            break
        row = evaluate_row(dict(zip(pools, values)), evaluate)
        seen += 1
        if visit:
            visit(row)
        if row["failed"]:
            rejected.update(row["failed"])
            for reason in row["failed"]:
                first_failure.setdefault(reason, row)
            if not row["unknown"] and (closest is None or len(row["failed"]) < len(closest["failed"])):
                closest = row
        elif row["unknown"]:
            uncertain += 1
            if unresolved is None:
                unresolved = row
        else:
            count += 1
            if best and len(row["rank"]) != len(best["rank"]):
                raise ValueError("inconsistent rank length")
            if best is None or row["rank"] < best["rank"]:
                best, ties = row, 1
            elif row["rank"] == best["rank"]:
                ties += 1
    complete = seen == size and uncertain == 0
    return dict(total=size, checked=seen, unresolved=uncertain, feasible=count,
                exhausted=seen == size, decisive=complete,
                status=("optimal" if best else "infeasible") if complete else
                       ("best_seen" if best else "undetermined"),
                best=best, ties_seen=ties, failure_counts=dict(rejected),
                first_failure=first_failure, fewest_failed=closest, first_unknown=unresolved)


def book(windows, jobs, max_nodes=10000):
    """One nonpreemptive job needs all its resources at once. Integer time ticks.
    windows={resource:[(a,b),...]}, jobs={job:(duration,resources,predecessors)}.
    Return the first feasible schedule, a bounded unknown, or an exhaustive failure.
    """
    def tick(x):
        return type(x) is int and x >= 0

    cal = {}
    for r, spans in windows.items():
        cal[r] = sorted(spans)
        end = 0
        for a, b in cal[r]:
            if not tick(a) or not tick(b) or a >= b or a < end:
                raise ValueError("invalid or overlapping windows")
            end = b
    for j, (d, rs, deps) in jobs.items():
        if not tick(d) or not d or not rs or len(set(rs)) != len(rs):
            raise ValueError("invalid duration or resources")
        if set(rs) - set(cal) or set(deps) - set(jobs):
            raise ValueError("missing calendar or predecessor")
    left = set(jobs)
    while left:
        ready = {j for j in left if not left.intersection(jobs[j][2])}
        if not ready:
            raise ValueError("cyclic predecessor")
        left -= ready

    def first(t, d, rs):
        # Move to the next legal start on every required calendar until stable.
        while True:
            old = t
            for r in rs:
                for a, b in cal[r]:
                    if max(t, a) + d <= b:
                        t = max(t, a)
                        break
                else:
                    return None
            if old == t:
                return t

    nodes = 0
    # Cache exhausted states of the same resource order prefix.
    failed_states = set()
    def dfs(done, free):
        nonlocal nodes
        if nodes >= max_nodes:
            raise TimeoutError
        nodes += 1
        if len(done) == len(jobs):
            return done
        waiting = [j for j in jobs if j not in done]
        needed = {p for j in waiting for p in jobs[j][2] if p in done}
        state = (frozenset(waiting), frozenset(free.items()), frozenset((p,done[p][1]) for p in needed))
        if state in failed_states:
            return None
        if any(sum(jobs[j][0] for j in waiting if r in jobs[j][1]) >
               sum(max(0,b-max(a,free.get(r,0))) for a,b in spans)
               for r, spans in cal.items()):
            failed_states.add(state)
            return None
        tried = set()
        for j, (d, rs, deps) in jobs.items():
            if j in done or any(p not in done for p in deps):
                continue
            t = max([free.get(r, 0) for r in rs] + [done[p][1] for p in deps])
            # Terminal jobs with identical resources, lengths and releases are interchangeable.
            if not any(j in jobs[k][2] for k in waiting):
                sig = (d, frozenset(rs), t)
                if sig in tried:
                    continue
                tried.add(sig)
            t = first(t, d, rs)
            if t is None:  # Later starts cannot restore a missing common window.
                return None
            updated = free.copy()
            updated.update({r: t + d for r in rs})
            child = done.copy()
            child[j] = (t, t + d)
            ans = dfs(child, updated)
            if ans is not None:
                return ans
        failed_states.add(state)
        return None

    try:
        plan = dfs({}, {})
        return dict(ok=plan is not None, schedule=plan, nodes=nodes)
    except (TimeoutError, RecursionError):
        return dict(ok=None, schedule=None, nodes=nodes)
