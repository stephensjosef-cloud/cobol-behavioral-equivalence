"""Compare two fixed-record extracts locally, or generate a synthetic rehearsal."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from .demo import CONTRACT, demo_files
from .engine import compare
from .layout import Invalid
from .report import render


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.digest()


def run(layout, legacy, candidate, out, strict=False, expected=None, verify=None):
    # Reserve a new directory. Never overwrite a previous run or an input.
    out.mkdir(mode=0o700)
    partial = out / "INCOMPLETE"
    partial.write_text("Discard this run. No valid decision.\n", encoding="utf-8")
    with (out / "findings.jsonl").open("xb") as stream:
        result = compare(layout.read_bytes(), legacy, candidate, stream, strict, expected)
    (out / "report.html").write_bytes(render(result).encode())
    (out / "report.json").write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    if verify is not None:
        if (verify / "INCOMPLETE").exists():
            raise Invalid("previous run is incomplete")
        for file in ("report.json", "report.html", "findings.jsonl"):
            if fingerprint(out / file) != fingerprint(verify / file):
                raise Invalid(f"replay differs from prior {file}")
        print("Replay reproduced all three files.")
    partial.unlink()
    print(result["decision"], result["counts"], *result["reasons"])
    return result["decision"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    demo = commands.add_parser("demo", help="generate two synthetic runs and check both outcomes")
    check = commands.add_parser("compare", help="compare immutable extracts under a JSON contract")
    for command in (demo, check):
        command.add_argument("--out", required=True, type=Path, help="new directory in an existing folder")
    for name in ("layout", "legacy", "candidate"):
        check.add_argument(name, type=Path)
    check.add_argument("--require-bytes", action="store_true", help="also require identical file digests")
    check.add_argument("--expect-rows", type=int, help="independent expected count for each extract")
    check.add_argument("--verify-against", type=Path, help="also reproduce a previous report directory")
    args = parser.parse_args(argv)
    try:
        if args.operation == "compare":
            decision = run(args.layout, args.legacy, args.candidate, args.out, args.require_bytes,
                           args.expect_rows, args.verify_against)
            return 0 if decision == "MATCH" else 1
        args.out.mkdir(mode=0o700)
        demo_files(args.out)
        decisions = [run(CONTRACT, args.out / "legacy.dat", args.out / filename, args.out / label)
                     for filename, label in [("candidate.dat", "before"), ("repaired.dat", "after")]]
        if decisions != ["REVIEW", "MATCH"]:
            raise Invalid("unexpected demo outcomes")
        print("Demo verified. Open before/report.html and after/report.html under --out.")
        return 0
    except Invalid as error:
        print(f"INVALID: {error}", file=sys.stderr)
    except FileExistsError:
        print("INVALID: --out must be a new directory", file=sys.stderr)
    except OSError as error:
        print(f"INVALID: file operation failed ({error.strerror})", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
