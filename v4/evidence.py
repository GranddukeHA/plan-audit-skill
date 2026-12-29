"""Plan Audit 4.0. Local source, coverage and schedule checks. Optional atomic delivery."""
import hashlib
import json
import re
import sys
from pathlib import Path
from functools import lru_cache
from collections import Counter
from tempfile import NamedTemporaryFile
from planner import q
from verify import read, verify, same


def at(obj, pointer):
    if pointer == "":
        return obj
    if not pointer.startswith("/"):
        raise ValueError("use JSON Pointer, e.g. /design/0/n")
    for raw in pointer.split("/")[1:]:
        key = raw.replace("~1","/").replace("~0","~")
        if isinstance(obj, list):
            if not re.fullmatch("0|[1-9][0-9]*",key):
                raise KeyError(key)
            obj = obj[int(key)]
        elif isinstance(obj,dict):
            obj = obj[key]
        else:
            raise KeyError(key)
    return obj


def required(spec):
    """Support explicit vectors and named, required descriptors. Never infer from prose."""
    if isinstance(spec,dict):
        for k in ("required", "required_fields", "required_keys", "required_top_level_keys"):
            if k in spec and isinstance(spec[k], list):
                return required(spec[k])
        if isinstance(spec.get("fields"),list):
            return [v["name"] for v in spec["fields"] if isinstance(v,dict)
                    and v.get("required") is True and isinstance(v.get("name"),str)]
    if isinstance(spec,list):
        return [v if isinstance(v,str) else v["name"] for v in spec
                if isinstance(v,str) or (isinstance(v,dict) and v.get("required") is not False
                                         and isinstance(v.get("name"),str))]
    return []


def coverage(result, path, keys, required_rows):
    """Check the MULTISET of local JSON-pointer identities in a table."""
    def token(row):
        if len(row) != len(keys) or not all(type(v) in (str,int) for v in row):
            raise ValueError("each identity needs one string/integer per key")
        return tuple(row)
    rows = at(result,path)
    if not keys or not isinstance(rows,list):
        raise ValueError("expected a table with identity keys")
    want = Counter(token(v) for v in required_rows)
    seen = Counter(token([at(r,k) for k in keys]) for r in rows)
    return dict(path=path, missing=list((want-seen).elements()),
                excess=list((seen-want).elements()), count=len(rows), **{"pass":want==seen})


def bind(case, result, expected, tolerance=None, tables=()):
    """expected maps JSON pointers to independently recomputed values.
    tolerance maps individual numeric pointers to an absolute allowable error.
    """
    tolerance = tolerance or {}
    if set(tolerance) - set(expected):
        raise ValueError("tolerance without a checked value")
    errors, review = verify(case,result,required(case.get("output_contract")))
    checks = []
    for path, want in expected.items():
        try:
            seen = at(result,path)
            ok = same(seen,want)
            if path in tolerance:
                tol = q(tolerance[path])
                if tol < 0:
                    raise ValueError("negative tolerance")
                ok = type(seen) in (int,float) and abs(q(seen)-q(want)) <= tol
            checks.append({"pointer":path,"expected":want,"observed":seen,
                           "abs_tolerance":tolerance.get(path,0),"pass":ok})
            if not ok:
                errors.append(path+" inconsistent with independent check")
        except (KeyError,IndexError):
            errors.append(path+" absent")
    identities = []
    for rule in tables:
        try:
            row = coverage(result,**rule)
            if not row["pass"]:
                errors.append(row["path"]+" missing, extra or repeated identities")
            identities.append(row)
        except (KeyError,IndexError,ValueError,TypeError) as e:
            errors.append("table identity check failed: "+str(e))
    return dict(errors=sorted(set(errors)),review=review,checks=checks,tables=identities)


def deliver(case, result, dest, expected, tolerance=None, tables=()):
    """Validate the serialized candidate before replacing an existing deliverable.
    Use for a complete revision only. Preserve honest partial results separately.
    """
    dest = Path(dest)
    data = json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+"\n"
    dest.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent,delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(data.encode("utf-8"))
        report = bind(case, read(tmp), expected, tolerance, tables)
        report["written"] = not report["errors"]
        if report["written"]:
            tmp.replace(dest)
        return report
    finally:
        tmp.unlink(missing_ok=True)


def locate(root, claims):
    """Cite existing input only. Each claim has id, file and either pointer+value OR
    a short literal quote; optional 1-based page for form-feed separated text."""
    root = Path(root).resolve()
    ids = set()
    out = []
    @lru_cache(maxsize=8)
    def source(path):
        data = path.read_bytes()
        return data.decode("utf-8-sig"),hashlib.sha256(data).hexdigest()
    for c in claims:
        if not c.get("id") or c["id"] in ids:
            raise ValueError("missing or duplicate claim id")
        ids.add(c["id"])
        row = dict(c,found=False)
        try:
            p = (root / c["file"]).resolve()
            if root not in p.parents or not p.is_file():
                raise ValueError("file unavailable under source root")
            content,row["sha256"] = source(p)
            if "pointer" in c:
                actual = at(read(p),c["pointer"])
                row["found"] = same(actual,c["value"])
            else:
                segment = content
                if "page" in c:
                    if type(c["page"]) is not int or c["page"] < 1:
                        raise ValueError("page must be positive")
                    segment = content.split("\f")[c["page"]-1]
                quote = " ".join(c["quote"].split())
                if not quote:
                    raise ValueError("empty anchor")
                matches = list(re.finditer(r"\s+".join(map(re.escape,quote.split())), segment))
                row["found"] = len(matches)==1
                row["occurrences"] = len(matches)
                if row["found"]:
                    row["line"] = 1+segment.count("\n",0,matches[0].start())
        except (IndexError, ValueError, KeyError, OSError, TypeError) as e:
            row["issue"] = str(e)
        out.append(row)
    return out


def remaining(windows, now, reserved=None):
    """Free time AFTER discovery, excluding immutable reservations and downtime."""
    reserved = reserved or {}
    if type(now) is not int or now < 0 or set(reserved)-set(windows):
        raise ValueError("invalid event time or resource")
    free = {}
    for r, spans in windows.items():
        slots = []
        prev = 0
        holds = sorted(reserved.get(r, []))
        for lo,hi in sorted(spans):
            if not (type(lo) is int and type(hi) is int and prev <= lo < hi):
                raise ValueError("invalid or overlapping windows")
            prev = hi
            cursor = max(lo,now)
            for a,b in holds:
                if not (type(a) is int and type(b) is int and 0 <= a < b):
                    raise ValueError("invalid reservation")
                if b <= cursor or a >= hi:
                    continue
                if cursor < a:
                    slots.append((cursor,a))
                cursor = max(cursor,b)
            if cursor < hi:
                slots.append((cursor,hi))
        free[r] = slots
    return free


def schedule(windows,jobs,plan):
    """Independent replay of book() output. Return all identifiable defects."""
    defects = []
    for name in set(plan)-set(jobs):
        defects.append("unexpected job "+str(name))
    for name,(d,resources,preds) in jobs.items():
        if name not in plan:
            defects.append("missing job "+str(name))
            continue
        a,b = plan[name]
        if type(a) is not int or type(b) is not int or b-a != d or a>=b:
            defects.append("duration "+str(name))
        if any(j not in plan or plan[j][1]>a for j in preds):
            defects.append("precedence "+str(name))
        for r in resources:
            if not any(lo<=a<b<=hi for lo,hi in windows.get(r,[])):
                defects.append("window "+str((name,r)))
    for r in windows:
        occupied = sorted((plan[j][0],plan[j][1],str(j)) for j in jobs if j in plan and r in jobs[j][1])
        for x,y in zip(occupied,occupied[1:]):
            if x[1]>y[0]:
                defects.append("overlap "+str((r,x[2],y[2])))
    return defects


if __name__ == "__main__":
    if not 2 <= len(sys.argv) <= 4:
        sys.exit("usage: evidence.py CASE [RESULT [EXPECTATIONS]]")
    case = read(sys.argv[1])
    if len(sys.argv)==2:
        print(json.dumps({"case_id":case.get("case_id"),"input_keys":list(case),
                          "explicit_keys":required(case.get("output_contract")),
                          "output_contract":case.get("output_contract")},ensure_ascii=False,indent=2))
    else:
        opts = read(sys.argv[3]) if len(sys.argv)==4 else {"expected":{}}
        report = bind(case,read(sys.argv[2]),**opts)
        print(json.dumps(report, ensure_ascii=False,indent=2,allow_nan=False))
        sys.exit(int(bool(report["errors"])))
