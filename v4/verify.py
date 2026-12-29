"""Offline structural checks only. Does not infer the scientific contract."""
import json
import math
import sys
from pathlib import Path


def pairs(items):
    out = {}
    for k, v in items:
        if k in out:
            raise ValueError("duplicate key: " + k)
        out[k] = v
    return out


def finite(v):
    v = float(v)
    if not math.isfinite(v):
        raise ValueError("non-finite JSON number")
    return v


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"),
                      object_pairs_hook=pairs, parse_float=finite, parse_constant=finite)


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return a == b


def schema_check(obj, spec, path, errors, notes):
    if not isinstance(spec, dict):
        notes.append(path + " descriptive contract: review manually")
        return
    known = {"type", "required", "properties", "additionalProperties", "items",
             "minItems", "maxItems", "enum", "const", "minimum", "maximum",
             "minLength", "title", "description", "$schema", "examples", "default"}
    extra = sorted(set(spec) - known)
    if extra:
        notes.append(path + " manual review: " + ", ".join(extra))
    if "type" in spec:
        kinds = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
        mapping = {"boolean": (bool,), "string": (str,), "number": (int, float),
                   "integer": (int,), "null": (type(None),), "array": (list,),
                   "object": (dict,)}
        if not all(isinstance(k, str) and k in mapping for k in kinds):
            notes.append(path + " nonstandard type, review manually")
        elif not any(type(obj) in mapping[k] for k in kinds):
            errors.append(path + " wrong type " + type(obj).__name__)
            return
    if "enum" in spec and not any(same(obj, x) for x in spec["enum"]):
        errors.append(path + " outside enum")
    if "const" in spec and not same(obj, spec["const"]):
        errors.append(path + " const mismatch")
    if isinstance(obj, dict):
        req = spec.get("required", [])
        if not isinstance(req, list) or not all(isinstance(k, str) for k in req):
            notes.append(path + " nonstandard required, review manually")
            req = []
        props = spec.get("properties", {})
        if not isinstance(props, dict):
            notes.append(path + " nonstandard properties, review manually")
            props = {}
        for k in req:
            if k not in obj:
                errors.append(path + " missing " + k)
            elif obj[k] is None or (isinstance(obj[k], (list, dict, str)) and not obj[k]):
                notes.append(path + "." + k + " empty, verify allowed and explained")
        for k in obj:
            if k in props:
                schema_check(obj[k], props[k], path + "." + k, errors, notes)
            elif spec.get("additionalProperties") is False:
                errors.append(path + " unexpected " + k)
            elif isinstance(spec.get("additionalProperties"), dict):
                schema_check(obj[k], spec["additionalProperties"], path + "." + k, errors, notes)
    if isinstance(obj, list):
        if len(obj) < spec.get("minItems", 0) or len(obj) > spec.get("maxItems", math.inf):
            errors.append(path + " array length")
        if "items" in spec:
            for i, x in enumerate(obj):
                schema_check(x, spec["items"], path + "[" + str(i) + "]", errors, notes)
    if isinstance(obj, str) and len(obj) < spec.get("minLength", 0):
        errors.append(path + " string length")
    if type(obj) in (int, float):
        if obj < spec.get("minimum", -math.inf) or obj > spec.get("maximum", math.inf):
            errors.append(path + " outside bounds")


def verify(case, result, fields=()):
    issues, notes = [], []
    if not isinstance(case, dict) or not isinstance(result, dict):
        return ["expected JSON objects"], []
    if ("case_id" not in case or case["case_id"] is None or
            type(result.get("case_id")) != type(case["case_id"]) or
            result.get("case_id") != case["case_id"]):
        issues.append("missing or mismatched case_id")
    spec = case.get("output_contract")
    if isinstance(spec, list) and all(isinstance(k, str) for k in spec):
        spec = {"required": spec}
    if isinstance(spec, dict) and ("required" in spec or "properties" in spec or spec.get("type") == "object"):
        schema_check(result, spec, "$", issues, notes)
        if not spec.get("required"):
            notes.append("no explicit required list: verify keys manually")
    else:
        notes.append("custom contract: map keys and semantics manually, pass exact required keys as arguments")
        if isinstance(spec, dict):
            notes.append("contract keys: " + ", ".join(spec.keys()))
    if fields:
        schema_check(result, {"required": list(fields)}, "$", issues, notes)
    return issues, sorted(set(notes))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: verify.py CASE RESULT [EXTRA_REQUIRED_KEY ...]")
    try:
        errors, notes = verify(read(sys.argv[1]), read(sys.argv[2]), sys.argv[3:])
    except (OSError, TypeError, ValueError, KeyError, RecursionError) as exc:
        sys.exit("Check input, schema or parser: " + str(exc))
    print(json.dumps({"structural_errors": errors, "review": notes,
                      "scope": "partial schema only; verify all semantics and artifacts separately"},
                     ensure_ascii=False, indent=2))
    sys.exit(1 if errors else 0)
