"""Join two immutable extracts by unique key. Keep raw field values in memory only."""
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from .layout import Invalid, contract, require


def fixed(value, scale):
    digits = str(abs(value)).zfill(scale + 1)
    if scale:
        digits = digits[:-scale] + "." + digits[-scale:]
    return ("-" if value < 0 else "") + digits


def records(path, side, fields, keys, metadata):
    length = sum(f.width for f in fields.values())
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        while True:
            row = stream.read(length)
            if not row:
                break
            count += 1
            where = f"{side} record {count}"
            require(len(row) == length, f"{where} is truncated")
            digest.update(row)
            values = {}
            for field in fields.values():
                try:
                    values[field.name] = field.read(row)
                except ValueError:
                    raise Invalid(f"{where} has invalid {field.kind} in {field.name}") from None
            key = tuple(values[k] for k in keys)
            require(all(not isinstance(v, (str, bytes)) or v.strip() for v in key),
                    f"{where} has a blank key component")
            yield key, count, values
    require(count, f"{side} has zero records")
    metadata[side] = {"records": count, "record_length": length, "sha256": digest.hexdigest(),
                      "fields": [asdict(f) for f in fields.values()]}


def compare(raw, legacy, candidate, findings, strict=False, expected=None):
    require(expected is None or (type(expected) is int and expected > 0),
            "expected row count must be positive")
    old, new, keys = contract(raw)
    require(not legacy.samefile(candidate), "supply two distinct extract files")
    sources, baseline, seen = {}, {}, set()
    counts = dict(paired=0, changed=0, missing=0, extra=0, shifted=0)
    differences = {name: 0 for name in old}
    totals = {name: dict(legacy=0, candidate=0, net=0, absolute=0)
              for name, field in old.items() if field.family == "number" and name not in keys}
    examples = []
    digest = hashlib.sha256()

    def log(kind, left, right, names):
        counts[kind] += 1
        entry = dict(kind=kind, legacy_record=left, candidate_record=right, fields=names)
        data = (json.dumps(entry, sort_keys=True) + "\n").encode()
        findings.write(data)
        digest.update(data)
        if len(examples) < 8:
            examples.append(entry)

    for key, pos, values in records(legacy, "legacy", old, keys, sources):
        require(key not in baseline, f"legacy record {pos} repeats a key")
        baseline[key] = pos, values
        for name in totals:
            totals[name]["legacy"] += values[name]
    for key, pos, values in records(candidate, "candidate", new, keys, sources):
        require(key not in seen, f"candidate record {pos} repeats a key")
        seen.add(key)
        for name in totals:
            totals[name]["candidate"] += values[name]
        if key not in baseline:
            log("extra", None, pos, [])
            continue
        left, original = baseline.pop(key)
        counts["paired"] += 1
        changed = [k for k in old if values[k] != original[k]]
        if changed:
            log("changed", left, pos, changed)
            for name in changed:
                differences[name] += 1
                if name in totals:
                    delta = values[name] - original[name]
                    totals[name]["net"] += delta
                    totals[name]["absolute"] += abs(delta)
        if left != pos:
            log("shifted", left, pos, [])
    for pos, _ in baseline.values():
        log("missing", pos, None, [])

    for name, metrics in totals.items():
        totals[name] = {k: fixed(v, old[name].scale) for k, v in metrics.items()}
    same_bytes = sources["legacy"]["sha256"] == sources["candidate"]["sha256"]
    reasons = [k for k in ("changed", "extra", "missing", "shifted") if counts[k]]
    if expected is not None:
        reasons.extend(side + "_count" for side, src in sources.items() if src["records"] != expected)
    if strict and not same_bytes:
        reasons.append("bytes")
    code = hashlib.sha256()
    for module in sorted(Path(__file__).parent.glob("*.py")):
        code.update(module.name.encode())
        code.update(hashlib.sha256(module.read_bytes()).digest())
    return dict(version=1, decision="REVIEW" if reasons else "MATCH",
                expected_rows=expected, reasons=reasons,
                policy="values+order+bytes" if strict else "values+order",
                same_bytes=same_bytes, sources=sources, keys=keys, counts=counts,
                changed_by_field=differences, numeric=totals, examples=examples,
                contract_sha256=hashlib.sha256(raw).hexdigest(),
                checker_sha256=code.hexdigest(), findings_sha256=digest.hexdigest())
