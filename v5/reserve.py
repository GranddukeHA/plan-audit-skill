"""Two decisions, one observation. Minimize the largest total bill across specified events."""
from collections import defaultdict
from time import monotonic
from planner import q


def policy(options, signals, assess, *, limit=20000, seconds=10):
    """options maps a commitment to its allowed later actions (string IDs).
    signals maps each possible event to its observation at action time.
    assess(commitment, action, event) returns (hard checks, total bill, ledger).
    Total bill includes the commitment. Unavailable actions must fail a check.
    Costs must be comparable. Finite mutually exclusive events, one action stage.
    """
    def label(x):
        return type(x) is str and bool(x.strip())
    if not options or not signals or not all(map(label, list(options)+list(signals)+list(signals.values()))):
        raise ValueError("nonempty string identifiers and observations required")
    for actions in options.values():
        if (not isinstance(actions,(list,tuple)) or not actions or
                not all(map(label,actions)) or len(actions)!=len(set(actions))):
            raise ValueError("give distinct explicit action IDs per commitment")
    by_signal = defaultdict(list)
    for event,signal in signals.items():
        by_signal[signal].append(event)
    count = sum(len(a) for a in options.values())*len(signals)
    if count>limit:
        raise ValueError("too many branches; reduce domain explicitly or revise limit")
    stop = monotonic()+seconds
    table = {}
    names = None
    for plan,actions in options.items():
        for action in actions:
            for event in signals:
                if monotonic()>=stop:
                    raise TimeoutError("incomplete event table; no policy certified")
                checks, cost, rows = assess(plan,action,event)
                if names is None:
                    names = set(checks)
                if not names or names!=set(checks):
                    raise ValueError("use the same named hard checks at every leaf")
                no, pending = [],[]
                for k,gate in checks.items():
                    if gate["ok"] is False:
                        no.append(k)
                    elif gate["ok"] is None:
                        pending.append(k)
                    elif gate["ok"] is not True:
                        raise ValueError("checks must use True/False/None")
                if cost is None:
                    pending.append("total bill")
                cost = q(cost) if cost is not None else None
                if cost is not None and cost<0:
                    raise ValueError("expected a nonnegative total bill")
                table[plan,action,event] = dict(event=event,bill=cost,failed=no,
                   unknown=pending,checks=checks,ledger=rows)

    def solve(groups):
        results = {}
        best = None
        open_cases = False
        for plan,actions in options.items():
            choices = {}
            failures = {}
            for signal,events in groups.items():
                best_action = None
                rejected = []
                for action in actions:
                    cases = [table[plan,action,e] for e in events]
                    bad = [r for r in cases if r["failed"]]
                    unknown = [r for r in cases if r["unknown"]]
                    if bad or unknown:
                        r = (bad or unknown)[0]
                        rejected.append(dict(action=action,event=r["event"],
                            failed=r["failed"],unknown=r["unknown"]))
                        if not bad:
                            open_cases = True
                        continue
                    bill = max(r["bill"] for r in cases)
                    if best_action is None or bill<best_action["worst"]:
                        best_action = dict(action=action,worst=bill,events=cases)
                if best_action is not None:
                    choices[signal] = best_action
                failures[signal] = rejected
            robust = len(choices)==len(groups)
            worst = max(c["worst"] for c in choices.values()) if robust else None
            results[plan] = dict(covered=robust, actions=choices, blocked=failures, worst=worst)
            if robust and (best is None or worst<results[best]['worst']):
                best = plan
        amount = results[best]["worst"] if best is not None else None
        ties = [p for p in options if results[p]["covered"] and results[p]["worst"]==amount]
        return dict(choice=best,worst=amount,plans=results,ties=ties,complete=not open_cases,
                    status=("best_seen" if best else "undetermined") if open_cases else
                           ("optimal" if best else "no_policy"))

    observed = solve(by_signal)
    ideal = solve({e:[e] for e in signals})
    fixed = solve({"one action":list(signals)})
    saving = None
    if all(z["complete"] and z["choice"] is not None for z in (observed,ideal)):
        saving = observed["worst"]-ideal["worst"]
        if saving<0:
            raise ArithmeticError("information bound violated")
    return dict(checked=count,actual=observed,perfect_information=ideal,
                fixed_action=fixed,ideal_saving=saving)


def card(report, unit):
    """Plain text view generated only from the selected policy, for review."""
    r = report["actual"]
    lines = ["当前可见信息下的决策 | "+r["status"]]
    if r["choice"] is None:
        return lines+["没有已证实能覆盖全部指定情景的方案。请查看各行动被排除的反例。"]
    lines.append(f'先选 {r["choice"]}，所列情景下最高总支出 {r["worst"]} {unit}')
    for signal, row in r["plans"][r["choice"]]["actions"].items():
        parts = [e["event"]+"="+str(e["bill"]) for e in row["events"]]
        lines.append(f'观察到 {signal} 时执行 {row["action"]}，各情景总额（{unit}）为 '+", ".join(parts))
    if report["ideal_saving"] is not None:
        lines.append(f'假设行动前免费辨清全部事件，最坏总支出可降低 {report["ideal_saving"]} {unit}')
    return lines
