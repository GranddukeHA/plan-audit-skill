"""One-file independent output checker. Supply semantic expectations from a
second computation, not from a saved answer. No network or writes."""
import json
import re
from unicodedata import category
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path


def read(path):
    def clean(pairs):
        obj=dict(pairs)
        if len(obj)!=len(pairs):
            raise ValueError("duplicate JSON member")
        return obj
    def invalid(s):
        raise ValueError("non-finite number "+s)
    return json.loads(Path(path).read_text(encoding="utf-8-sig"),object_pairs_hook=clean,
                      parse_float=Decimal,parse_constant=invalid)


def numeric(v):
    return type(v) in (int,float,Decimal,Fraction)


def number(v):
    if not numeric(v):
        raise ValueError("expected a number, not a string or boolean")
    return Fraction(str(v))


def path(obj,pointer):
    if not pointer:
        return obj
    if not pointer.startswith('/'):
        raise ValueError("use JSON pointer")
    for name in pointer[1:].split('/'):
        if re.search(r'~(?![01])',name):
            raise ValueError('bad pointer escape')
        k=name.replace('~1','/').replace('~0','~')
        if isinstance(obj,list) and re.fullmatch(r'0|[1-9][0-9]*',k):
            obj=obj[int(k)]
        elif isinstance(obj,dict):
            obj=obj[k]
        else:
            raise KeyError(k)
    return obj


def identity(row,keys):
    vals=tuple(row[k] for k in keys)
    if not vals or not all(type(x) in (int,str) and str(x).strip() for x in vals):
        raise ValueError("incomplete identifier or wrong identifier type")
    return vals


def compare(found,want,where,errors,tolerance=None):
    """Compare the requested subset recursively. Empty lists are meaningful."""
    if isinstance(want,dict) and isinstance(found,dict):
        for k,v in want.items():
            suffix=where+"/"+str(k).replace("~","~0").replace("/","~1")
            if k not in found:
                errors.append(suffix+" absent")
            else:
                compare(found[k],v,suffix,errors,tolerance)
    elif isinstance(want,(list,tuple)) and isinstance(found,list):
        if len(want)!=len(found):
            errors.append(where+" wrong length")
        for i,(x,y) in enumerate(zip(found,want)):
            compare(x,y,where+"/"+str(i),errors,tolerance)
    elif numeric(want):
        tol=number((tolerance or {}).get(where,0))
        if tol<0:
            raise ValueError("negative tolerance")
        if not numeric(found) or abs(number(found)-number(want))>tol:
            errors.append(where+" wrong value: "+repr(found)+" expected "+repr(want))
    elif type(want)!=type(found) or want!=found:
        errors.append(where+" mismatch")


def table(rows,reference,keys,unordered=()):
    """Compare with independently generated records by compound identity."""
    errors=[]
    if not isinstance(rows,list):
        return ["expected a table"]
    def index(items):
        result={}
        for r in items:
            code=identity(r,keys)
            if code in result:
                raise ValueError("duplicate identity "+repr(code))
            result[code]=r
        return result
    left=index(rows)
    right=index(reference)
    if left.keys()!=right.keys():
        errors.append("missing "+repr(right.keys()-left.keys())+" surplus "+repr(left.keys()-right.keys()))
    for k,expected in right.items():
        if k not in left:
            continue
        for field,v in expected.items():
            tag=repr(k)+"/"+field
            if field not in left[k]:
                errors.append(tag+" absent")
                continue
            actual=left[k][field]
            if field in unordered:
                if not (isinstance(actual,list) and isinstance(v,(list,tuple)) and
                        all(type(z)==str for z in list(v)+actual) and Counter(actual)==Counter(v)):
                    errors.append(tag+" label counts differ")
            else:
                compare(actual,v,tag,errors)
    return errors


def serial(intervals,windows,count,length,ordered=True):
    """Read back the supplied execution, accepting alternative legal schedules."""
    if type(count)!=int or count<=0 or type(length)!=int or length<=0:
        raise ValueError("invalid resource contract")
    windows=calendar(windows)
    if type(intervals)!=list or len(intervals)!=count:
        return ["wrong number of intervals"]
    last=None
    errors=[]
    for i,pair in enumerate(intervals):
        if type(pair)!=list or len(pair)!=2 or any(type(t)!=int for t in pair):
            return ["invalid time at "+str(i)]
        a,b=pair
        if b-a!=length or not any(lo<=a<b<=hi for lo,hi in windows):
            errors.append("duration or booking "+str(i))
        if ordered and last is not None and a<last:
            errors.append("chronology "+str(i))
        last=b
    seq=sorted(intervals)
    if any(x[1]>y[0] for x,y in zip(seq,seq[1:])):
        errors.append("overlap")
    return errors


def filled(value):
    if isinstance(value,dict):
        return any(filled(v) for v in value.values())
    if isinstance(value,list):
        return any(filled(v) for v in value)
    if isinstance(value,str):
        return any(not c.isspace() and category(c) not in ('Cc','Cf') for c in value)
    return value is not None


def calendar(windows):
    if windows is None:
        raise ValueError('unconfirmed calendar')
    slots=list(windows)
    end=0
    for a,b in slots:
        if type(a)!=int or type(b)!=int or not end<=a<b:
            raise ValueError('calendar: expected sorted disjoint half-open integer ranges')
        end=b
    return slots


def first_true(predicate):
    """Nonnegative integers only. Caller establishes monotonicity and existence."""
    if predicate(0):
        return 0
    a,b=0,1
    while not predicate(b):
        a,b=b,b*2
        if b.bit_length()>128:
            raise ValueError("bound not found within supported range")
    while b-a>1:
        m=(a+b)//2
        if predicate(m):
            b=m
        else:
            a=m
    return b


def reprice(fixed,rates,goods):
    """Independent whole-package verification by the two adjacent inequalities.
    Pass ledger inputs reconstructed from the raw contract. Exact arithmetic.
    """
    if set(rates)&set(goods):
        raise ValueError("colliding fee and material identifiers")
    total=number(fixed)
    if total<0:
        raise ValueError("negative fee")
    packs={}
    for units,price in rates.values():
        x,y=number(units),number(price)
        if min(x,y)<0:
            raise ValueError("negative charge")
        total+=x*y
    for key,(need,stock,size,price) in goods.items():
        n,s,z,p=map(number,(need,stock,size,price))
        if z<=0 or min(n,s,p)<0:
            raise ValueError("invalid purchase")
        k=first_true(lambda v:s+v*z>=n)
        if s+k*z<n or (k>0 and s+(k-1)*z>=n):
            raise ArithmeticError("pack bound failed")
        total+=k*p
        packs[key]=k
    return total,packs


def backwards(windows,count,length):
    """Latest-first packing. Binary search the first sufficient final extension.
    Co-valid with arrange only for identical contiguous single-resource jobs.
    """
    if type(count)!=int or not 0<count<=100000 or type(length)!=int or length<=0:
        raise ValueError("invalid or unsupported job size")
    w=calendar(windows)
    if not w:
        return False,None
    def feasible(extra):
        left=count
        for index in range(len(w)-1,-1,-1):
            a,t=w[index]
            if index==len(w)-1:
                t+=extra
            while t-length>=a:
                t-=length
                left-=1
                if not left:
                    return True
        return False
    change=first_true(feasible)
    if not feasible(change) or (change and feasible(change-1)):
        raise ArithmeticError("calendar bound failed")
    return change==0,change


def review(data,case_id,fields,*,expected=None,required=(),tables=(),jobs=(),
           strict=False,tolerance=None,unordered=()):
    """Return a list of issues. Empty means only the specified checks passed.
    tables: (pointer, independent rows, identity fields, unordered fields)
    jobs: (pointer, windows, count, duration [, ordered])
    unordered: (pointer, sequence of expected string codes)
    """
    if type(data)!=dict:
        return ["result is not an object"]
    errors=[]
    if type(data.get('case_id'))!=type(case_id) or data.get("case_id")!=case_id or case_id is None:
        errors.append("case_id value or type")
    keys=set(fields)|{'case_id'}
    if not keys<=data.keys() or (strict and set(data)!=keys):
        errors.append("top level keys differ")
    def inspect(ptr,fn):
        try:
            errs=fn(path(data,ptr))
            errors.extend(ptr+" "+s for s in errs)
        except (KeyError,IndexError,ValueError,TypeError,ArithmeticError) as exc:
            errors.append(ptr+" "+type(exc).__name__+" "+str(exc))
    for ptr in required:
        inspect(ptr,lambda v:[] if filled(v) else ["unfilled"])
    if expected is not None:
        compare(data,expected,"",errors,tolerance)
    for ptr,ref,ids,labels in tables:
        inspect(ptr,lambda rows:table(rows,ref,ids,labels))
    for ptr,*settings in jobs:
        inspect(ptr,lambda rows:serial(rows,*settings))
    for ptr,ref in unordered:
        inspect(ptr,lambda v:[] if type(v)==list and all(type(x)==str for x in v)
                and Counter(v)==Counter(ref) else ["unexpected code list"])
    return errors
