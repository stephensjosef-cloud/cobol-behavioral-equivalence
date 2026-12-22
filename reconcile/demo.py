"""A balanced batch can still post the wrong amounts to individual accounts."""
from pathlib import Path

from .engine import fixed

CONTRACT = Path(__file__).resolve().parents[1] / "examples" / "settlement.json"


def demo_files(destination):
    rows = [("01", "000401", 85000, 10), ("01", "000402", 17550, 0),
            ("02", "000401", -2550, 5), ("02", "000402", 20000, 0)]
    old, new, repaired = bytearray(), bytearray(), bytearray()
    for (branch, account, cents, days), drift in zip(rows, [0, 12500, 0, -12500]):
        old.extend((branch + account + "A").encode("cp037"))
        old.extend(bytes.fromhex(f"{abs(cents):09d}" + ("d" if cents < 0 else "c")))
        old.extend(days.to_bytes(2, "big", signed=True))
        for target, amount in [(new, cents + drift), (repaired, cents)]:
            target.extend(f"{account}{branch}{fixed(amount, 2):>11}{days:05d}A".encode("ascii"))
    for name, data in [("legacy", old), ("candidate", new), ("repaired", repaired)]:
        (destination / (name + ".dat")).write_bytes(data)
