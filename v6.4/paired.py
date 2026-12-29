"""Compact helpers for known linear contrasts and repeated single-machine jobs.
Only the Python standard library and local blocks, reconcile are needed.
"""
from itertools import product
from math import prod
from time import monotonic
from blocks import amount, arrange, invoice, shortlist
from reconcile import number, reprice, backwards, serial, path
from copy import deepcopy


def isolate(labels, weights, target, nuisance, *, reverse=False):
    """Test the prescribed weights. Labels map observations to free cell means.
    nuisance maps a named additive disturbance to its loading in read order.
    target maps each cell to its required coefficient including explicit zeros.
    """
    labs=list(labels)
    w=list(map(number,weights))
    if not w or len(labs)!=len(w) or set(labs)!=set(target):
        raise ValueError('align all observations, labels and target cells')
    if not any(map(number,target.values())):
        raise ValueError('zero target')
    fields=list(target)+list(nuisance)
    if not all(isinstance(k,str) and k.strip() for k in fields) or len(set(fields))!=len(fields):
        raise ValueError('use distinct named cells and disturbances')
    cols={k:[int(x==k) for x in labs] for k in target}
    cols.update({k:list(map(number,v)) for k,v in nuisance.items()})
    if any(len(v)!=len(w) for v in cols.values()):
        raise ValueError('each disturbance must cover every reading')
    errors={}
    for key,v in cols.items():
        ideal=number(target.get(key,0))
        if reverse:
            # Replay the authorized estimator on two hypothetical records.
            base=list(range(len(w)))
            estimate=lambda y:sum(q*x for q,x in zip(w,y))
            shift=estimate([x+z for x,z in zip(base,v)])-estimate(base)
        else:
            shift=sum(x*q for x,q in zip(v,w))
        if shift!=ideal:
            errors[key]=dict(unit_input=v,observed_change=shift,required_change=ideal,residual=shift-ideal)
    return dict(valid=not errors,failures=errors,assumed=list(nuisance))


def batch(count, duration, windows, cap, fixed, rates, goods, checks, *, reverse=False):
    """rates={item:(units PER JOB,unit price)}, goods={sku:(quantity PER JOB,
    initial stock,package size,pack price)}. All numeric inputs in consistent units.
    Same jobs, uninterrupted, one machine, one fixed fee. Extra checks name -> bool.
    """
    q=number if reverse else amount
    if type(count)!=int or not 1<=count<=100000:
        raise ValueError('invalid lot count')
    if cap is None or windows is None:
        raise ValueError('missing resource contract')
    win=list(windows)
    if q(cap)<0 or set(checks)&{'cash','window'}:
        raise ValueError('negative cap or reserved constraint name')
    if not checks or any(type(x)!=bool for x in checks.values()):
        raise ValueError('provide confirmed design checks')
    rates0={k:(q(x),q(u)) for k,(x,u) in rates.items()}
    goods0={k:tuple(map(q,v)) for k,v in goods.items()}
    def payment(n):
        r={k:(a*n,b) for k,(a,b) in rates0.items()}
        s={k:(a*n,b,c,d) for k,(a,b,c,d) in goods0.items()}
        if reverse:
            return reprice(q(fixed),r,s)
        bill=invoice(fixed,r,s)
        return bill['total'],{k:bill['items'][k]['packs'] for k in s}
    total,packs=payment(count)
    if reverse:
        fits,extra=backwards(win,count,duration)
        slots=None
    else:
        run=arrange(win,count,duration)
        slots=run['intervals'] if not run['missing'] else None
        extra=run['extend_last']
        fits=not run['missing']
    gates=dict(checks,cash=total<=q(cap),window=fits)
    record=dict(cost=total,spare=q(cap)-total,packages=packs,count=count,duration=duration,
                units={k:n*count for k,(n,r) in rates0.items()},occupied=count*duration,
                rejected=sorted(k for k,x in gates.items() if not x),
                extra_money=max(0,total-q(cap)),extra_time=extra,
                remaining={k:b+c*packs[k]-a*count for k,(a,b,c,d) in goods0.items()})
    if not reverse:
        record['schedule']=slots
    return record


def repeat(record, schedule, windows, cap, fixed, rates, goods, *, reverse=False):
    """Last job failure detected at actual finish. One extra full job, no refund.
    Supplies assumed immediately available at the original unit price if reordered.
    Reports resources only. No extension, additional fee or release is assumed.
    """
    n,d=record['count'],record['duration']
    win=list(windows)
    if record['rejected'] or serial(schedule,win,n,d):
        raise ValueError('first supply a feasible plan and its actual schedule')
    when=schedule[-1][1]
    rec=batch(n+1,d,win,cap,fixed,rates,goods,{'unchanged':True},reverse=reverse)
    new={k:v-record['packages'][k] for k,v in rec['packages'].items()}
    latest=max((b-d for a,b in win if b-a>=d),default=None)
    room=latest is not None and latest>=when
    if not reverse:
        room=any(b-max(a,when)>=d for a,b in win)
    return dict(deadline=latest,stock_sufficient=not any(new.values()),new_packs=new,
                cumulative=rec['cost'],spare=rec['spare'],cash_ok=rec['spare']>=0,time_ok=room)


def scan(domain, evaluate, order, *, proposals=(), previous=None, reverse=False,
         limit=50000, seconds=20, visit=None):
    """evaluate(point,reverse) returns a record with rejected=list of reasons.
    order(point,record) returns a numeric lexicographic loss. Full finite domain only.
    Proposals are input points in original order. Check domain membership separately.
    """
    deadline=monotonic()+seconds
    keys=list(domain)
    if any(not isinstance(domain[k],(list,tuple,range)) or len(domain[k])>limit for k in keys):
        raise ValueError('provide bounded ordered domains')
    levels=[list(domain[k]) for k in keys]
    if not keys or any(not x or len(set(x))!=len(x) or None in x for x in levels):
        raise ValueError('expected nonempty finite distinct levels')
    total=prod(map(len,levels))
    if total>limit:
        raise ValueError('domain exceeds search limit')
    width=None
    def calc(p):
        nonlocal width
        if monotonic()>deadline:
            raise TimeoutError('search unfinished')
        if p.keys()!=domain.keys():
            raise ValueError('align parameter keys')
        data=evaluate(dict(p),reverse)
        if type(data['rejected'])!=list:
            raise ValueError('list all failed conditions')
        loss=tuple(map(number,order(dict(p),data))) if not data['rejected'] else ()
        if not data['rejected']:
            if not loss or (width is not None and len(loss)!=width):
                raise ValueError('inconsistent objectives')
            width=len(loss)
        return dict(point=dict(p),loss=loss,record=data)
    original=[calc(p) for p in proposals]
    held=None if previous is None else calc(previous)
    if not reverse:
        def judge(p):
            row=calc(p)
            if visit:visit(row)
            return {'ok':not row['record']['rejected']},row['loss'],row['record']
        s=shortlist(dict(zip(keys,levels)),judge,seconds=seconds,limit=limit)
        if not s['decisive']:
            raise TimeoutError('partial search')
        best=[dict(point=z['point'],loss=z['loss'],record=z['details']) for z in s['top']]
        ok,ties=s['feasible'],s['ties']
    else:
        # Traverse with the first variable changing fastest. Rank the full valid set.
        valid=[]
        for vals in product(*reversed(levels)):
            row=calc(dict(zip(keys,reversed(vals))))
            if visit:visit(row)
            if not row['record']['rejected']:
                valid.append(row)
        ok=len(valid)
        pos=[{v:i for i,v in enumerate(x)} for x in levels]
        valid.sort(key=lambda z:(z['loss'],tuple(p[z['point'][k]] for k,p in zip(keys,pos))))
        best=valid[:2]
        ties=sum(v['loss']==best[0]['loss'] for v in valid)
    if monotonic()>deadline:
        raise TimeoutError('search unfinished')
    return dict(total=total,feasible=ok,ties=ties,top=best,original=original,held=held)


def probes(check, data, bad, good):
    """Run once on the original then on one edit at a time. check(obj) returns
    a list of issues. bad/good map JSON pointers to replacement values or
    functions of the old value. Actual checker exceptions must be investigated.
    """
    if not bad or not good:
        raise ValueError('include a negative and a positive control')
    trials=[]
    def run(obj,label,valid):
        before=deepcopy(obj)
        errors=check(obj)
        if not isinstance(errors,list) or obj!=before:
            raise ValueError('use a read-only checker returning a list of issues')
        if bool(errors)==valid:
            raise AssertionError((label,'expected valid' if valid else 'missed error',errors[:2]))
        trials.append(dict(pointer=label,expected=valid,accepted=not errors))
    run(deepcopy(data),'',True)
    for valid,edits in [(False,bad),(True,good)]:
        for ptr,edit in edits.items():
            x=deepcopy(data)
            old=path(x,ptr)
            parent,leaf=ptr.rsplit('/',1)
            host=path(x,parent)
            key=int(leaf) if isinstance(host,list) else leaf.replace('~1','/').replace('~0','~')
            host[key]=edit(old) if callable(edit) else deepcopy(edit)
            if x==data:
                raise ValueError('no change at '+ptr)
            run(x,ptr,valid)
    return trials
