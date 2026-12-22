"""Reproduce the CP037 defect, fix a scratch copy, and reconcile both runs."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from check import REPO, build, mainframe_format, random_accounts, run, run1_variant


def split(result, encoding, count):
    if result.code:
        sys.exit(f"unexpected process failure ({result.code})")
    # Decode before looking for a newline. Never split binary data on 0x0A.
    lines = result.output.decode(encoding).splitlines()
    if len(lines) != count + 1 or any(len(line) != 32 for line in lines):
        sys.exit("unexpected report shape")
    if not lines[-1].startswith(f"PROCESSED={count:05d}  OVERDRAWN="):
        sys.exit("unexpected trailer")
    return "".join(lines[:-1]).encode(encoding), lines[-1]


def experiment(reference, scratch, destination):
    data = random_accounts()
    converted = mainframe_format(data)
    original = run(reference, data)
    baseline, trailer = split(original, "ascii", 10000)
    legacy = destination / "legacy.dat"
    legacy.write_bytes(baseline)
    for stage, repair in (("before", False), ("after", True)):
        command = run1_variant(scratch, stage, repair=repair)
        result = run(command, converted)
        detail, actual = split(result, "cp037", 10000)
        if actual != trailer:
            sys.exit(f"{stage}: control trailer differs")
        candidate = destination / (stage + ".dat")
        candidate.write_bytes(detail)
        out = destination / stage
        done = subprocess.run([sys.executable, "-m", "reconcile", "compare",
                               "examples/acctproc.json", legacy, candidate, "--out", out,
                               "--expect-rows", "10000"], cwd=REPO)
        if done.returncode != (0 if repair else 1):
            sys.exit(f"{stage}: unexpected comparison outcome")
        summary = json.loads((out / "report.json").read_bytes())
        changes = summary["changed_by_field"]
        net = summary["numeric"]["balance"]["net"]
        expected = 0 if repair else 5008
        if (changes["balance"] != expected or changes["type"] != (0 if repair else 10000)
                or net != ("0.00" if repair else "-113102461.94")
                or summary["counts"]["paired"] != 10000):
            sys.exit(f"{stage}: unexpected field counts or balance delta")
        print(f"{stage}: {changes['balance']:,} balances differ, net {net}, trailer agrees")
        if repair and detail.decode("cp037") != baseline.decode("ascii"):
            sys.exit("repair left unexpected formatting differences")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="new directory for synthetic evidence")
    args = parser.parse_args()
    destination = args.out.resolve()
    destination.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        build(["cobc", "-x", "-std=ibm", "-I", REPO / "cobol", "-o", scratch / "acctproc",
               REPO / "cobol" / "ACCTPROC.cbl"])
        experiment([str(scratch / "acctproc")], scratch, destination)


if __name__ == "__main__":
    main()
