"""Explicit, contiguous record layouts. All numeric comparisons use integers."""
import json
import re
from dataclasses import dataclass


class Invalid(ValueError):
    """An unusable layout or extract. Never include record contents in errors."""


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise Invalid("duplicate JSON property")
    return obj


def require(condition, reason):
    if not condition:
        raise Invalid(reason)


def bounded(value, lo, hi):
    return type(value) is int and lo <= value <= hi


@dataclass(frozen=True)
class Field:
    name: str
    offset: int
    width: int
    kind: str
    encoding: str
    scale: int
    digits: int

    @property
    def family(self):
        return self.kind if self.kind in ("text", "bytes") else "number"

    def read(self, row):
        data = row[self.offset:self.offset + self.width]
        if self.kind == "bytes":
            return data
        if self.kind == "binary":
            return int.from_bytes(data, "big", signed=True)
        if self.kind == "packed":
            digits, sign = data.hex()[:-1], data[-1] & 15
            if sign not in (12, 13, 15) or not digits.isdigit():
                raise ValueError
            if len(digits) > self.digits and digits[0] != "0":
                raise ValueError
            return int(digits) * (-1 if sign == 13 else 1)
        text = data.decode(self.encoding)
        if self.kind == "text":
            return text
        if self.kind == "display":
            if not re.fullmatch(r"[0-9]+", text):
                raise ValueError
            return int(text)
        # Edited fixed-point text must have the declared number of decimal places.
        fraction = rf"\.[0-9]{{{self.scale}}}" if self.scale else ""
        if not re.fullmatch(r" *[+-]?[0-9]+" + fraction + " *", text):
            raise ValueError
        return int(text.replace(".", ""))


def layout(spec, side):
    require(isinstance(spec, dict) and set(spec) == {"encoding", "length", "fields"},
            f"{side} needs encoding, length and fields")
    enc = spec["encoding"]
    require(enc in ("ascii", "latin-1", "cp037", "cp500"), f"{side} has unsupported encoding")
    require(bounded(spec["length"], 1, 1048576), f"{side} has invalid record length")
    require(isinstance(spec["fields"], list) and spec["fields"], f"{side} needs fields")
    fields, offset = {}, 0
    for i, item in enumerate(spec["fields"], 1):
        label = f"{side} field {i}"
        require(isinstance(item, dict) and {"name", "type", "width"} <= set(item),
                f"{label} needs name, type and width")
        name, kind, width = item["name"], item["type"], item["width"]
        require(isinstance(name, str) and re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,63}", name)
                and name not in fields, f"{label} has invalid or repeated name")
        require(kind in ("text", "bytes", "display", "decimal", "packed", "binary"),
                f"{label} has unknown type")
        require(bounded(width, 1, spec["length"]), f"{label} has invalid width")
        allowed = {"name", "type", "width"}
        if kind not in ("text", "bytes"):
            allowed.add("scale")
            require(width <= 64 and "scale" in item, f"{label} needs scale and width <= 64")
        if kind == "packed":
            allowed.add("digits")
            require(bounded(item.get("digits"), 1, 31) and item["digits"] // 2 + 1 == width,
                    f"{label} needs 1..31 digits consistent with packed width")
        if kind == "binary":
            require(width in (2, 4, 8), f"{label} needs 2, 4 or 8 bytes")
        require(set(item) == allowed, f"{label} has unexpected properties")
        scale = item.get("scale", 0)
        capacity = item.get("digits", width)
        if kind == "binary":
            capacity = {2: 4, 4: 9, 8: 18}[width]
        require(bounded(scale, 0, min(31, capacity)), f"{label} has invalid scale")
        if kind == "decimal" and scale:
            require(width >= scale + 2, f"{label} has no room for a decimal point")
        fields[name] = Field(name, offset, width, kind, enc, scale, item.get("digits", 0))
        offset += width
    require(offset == spec["length"], f"{side} field widths do not cover the declared length")
    return fields


def contract(raw):
    try:
        spec = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError):
        raise Invalid("expected UTF-8 JSON with unique properties") from None
    require(isinstance(spec, dict) and set(spec) == {"version", "key", "legacy", "candidate"}
            and bounded(spec["version"], 1, 1), "expected version 1, key, legacy and candidate")
    old, new = (layout(spec[side], side) for side in ("legacy", "candidate"))
    require(old.keys() == new.keys(), "both layouts must name the same fields")
    for name, field in old.items():
        other = new[name]
        require((field.family, field.scale) == (other.family, other.scale),
                f"{name} needs the same family and scale on both sides")
    keys = spec["key"]
    require(isinstance(keys, list) and keys and all(isinstance(k, str) and k in old for k in keys)
            and len(keys) == len(set(keys)), "key must list distinct field names from both layouts")
    return old, new, keys
