"""Small, portable finite-design helpers for parallel pricing and serial work.
Independent of the output schema. Units must be normalized by the caller.
"""
from fractions import Fraction
from decimal import Decimal
from itertools import product
from math import ceil, prod
from time import monotonic


def amount(v):
    if isinstance(v,bool) or v is None:
        raise ValueError("Missing amount or boolean")
    return Fraction(str(v))


def scalar(x):
    """Convert exact rationals for numeric JSON, rejecting silent rounding."""
    if isinstance(x,(Fraction,Decimal)):
        n=amount(x)
        if n.denominator==1:
            return int(n)
        f=float(n)
        if amount(f)!=n:
            raise ValueError("apply the contract's rounding explicitly")
        return f
    raise TypeError(type(x).__name__)


def limits(windows):
    if windows is None:
        raise ValueError("unconfirmed calendar")
    end=0
    for a,b in windows:
        if type(a)!=int or type(b)!=int or not end<=a<b:
            raise ValueError("use sorted disjoint nonnegative integer windows")
        end=b


def arrange(windows, count, length):
    """Exactly one machine, non-splittable identical jobs, no setup outside jobs."""
    if type(count)!=int or count<1 or type(length)!=int or length<1:
        raise ValueError("need positive integer count and length")
    if windows is None:
        raise ValueError("unconfirmed calendar")
    windows=list(windows)
    limits(windows)
    table=[]
    capacity=[]
    for a,b in windows:
        can=(b-a)//length
        capacity.append(can)
        for k in range(min(count-len(table),can)):
            start=a+k*length
            table.append([start,start+length])
    # Tight lower bound on extending ONLY the right end of the last window.
    missing=count-len(table)
    extension=None
    if windows:
        lo,hi=windows[-1]
        extension=max(0,(count-sum(capacity[:-1]))*length-(hi-lo))
    return dict(intervals=table,capacity=capacity,missing=missing,extend_last=extension)


def invoice(fixed, rates, goods):
    """rates={name:(quantity,unit_price)}, goods={sku:(need,stock,pack,price)}.
    Aggregate fungible materials before invoicing. No implied rounding."""
    lines={}
    if set(rates)&set(goods):
        raise ValueError("ambiguous item name")
    fixed=amount(fixed)
    if fixed<0:
        raise ValueError("negative charge")
    for key,(units,rate) in rates.items():
        n,r=map(amount,(units,rate))
        if min(n,r)<0:
            raise ValueError("negative quantity or rate")
        lines[key]=dict(quantity=n,unit_price=r,subtotal=n*r)
    for key,(need,stock,pack,price) in goods.items():
        n,s,k,v=map(amount,(need,stock,pack,price))
        if min(n,s,v)<0 or k<=0:
            raise ValueError("invalid supply contract")
        packs=ceil(max(0,n-s)/k)
        lines[key]=dict(need=n,stock=s,pack=k,packs=packs,unit_price=v,
                        remaining=s+k*packs-n,subtotal=packs*v)
    return dict(fixed=fixed,items=lines,total=fixed+sum(v['subtotal'] for v in lines.values()))


def shortlist(domains, evaluate, *, limit=100000, seconds=15, trace=None):
    """evaluate(p)->(named booleans or None, numeric lexicographic loss, details).
    Keep top two records, count ties and all failed conditions. Every domain
    point is checked. For auditing proposals, also call evaluate on unedited data.
    """
    stop=monotonic()+seconds
    for k,v in domains.items():
        if not isinstance(v,(tuple,list,range)) or not v or len(set(v))!=len(v) or None in v:
            raise ValueError("invalid domain: "+k)
    size=prod(map(len,domains.values()))
    seen=valid=unknown=ties=0
    top=[]
    names=width=None
    counts={}
    for p in product(*domains.values()):
        if seen>=limit or monotonic()>=stop:
            break
        point=dict(zip(domains,p))
        gates,rank,details=evaluate(point.copy())
        if names is None:
            names=set(gates)
        if not names or set(gates)!=names or any(x is not None and type(x)!=bool for x in gates.values()):
            raise ValueError("inconsistent gate names or types")
        seen+=1
        bad=[k for k,v in gates.items() if v is False]
        missing=[k for k,v in gates.items() if v is None]
        if trace:
            trace(point.copy(),bad[:],missing[:],details)
        if bad:
            for k in bad:
                counts[k]=counts.get(k,0)+1
            continue
        if missing:
            unknown+=1
            continue
        loss=tuple(map(amount,rank))
        if not loss or (width is not None and len(loss)!=width):
            raise ValueError("missing or inconsistent ranking")
        width=len(loss)
        valid+=1
        if not top or loss<top[0]["loss"]:
            ties=1
        elif loss==top[0]["loss"]:
            ties+=1
        top.append(dict(point=point,loss=loss,details=details))
        top.sort(key=lambda x:x["loss"])
        del top[2:]
    decisive=seen==size and unknown==0
    return dict(total=size,checked=seen,feasible=valid,unresolved=unknown,decisive=decisive,
                ties=ties,failures=counts,top=top,
                status=("optimal" if top else "infeasible") if decisive else ("best_seen" if top else "unknown"))


def rescue(bill,spent,free,when,length,extra_rates,extra_goods):
    """Incremental cost from remaining in-hand stock AFTER the original bill.
    spent is the sum already charged. Extra fixed fees go in extra_rates.
    Supply only truly free windows after deducting immutable reservations.
    """
    if type(when)!=int or when<0 or amount(spent)<0:
        raise ValueError("invalid fault time or spent amount")
    if free is None:
        raise ValueError("unconfirmed calendar")
    free=list(free)
    limits(free)
    offers={k:(n,bill['items'][k]['remaining'],bill['items'][k]['pack'],
               bill['items'][k]['unit_price']) for k,n in extra_goods.items()}
    extra=invoice(0,extra_rates,offers)
    future=[(max(a,when),b) for a,b in free if b>when]
    job=arrange(future,1,length)
    return dict(additional=extra,total=amount(spent)+extra['total'],future=future,job=job)
