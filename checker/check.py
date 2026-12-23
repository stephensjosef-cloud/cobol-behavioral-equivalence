#!/usr/bin/env python3
"""Run ACCTPROC and its Java translations on the same files and compare the output.

    python3 checker/check.py              run everything and write checker/REPORT.md
    python3 checker/check.py --verify     run everything and fail if REPORT.md would change
    python3 checker/check.py --selftest   plant known mistakes in a copy of run1 and
                                          fail if the comparison misses one

Needs cobc (GnuCOBOL), javac, java and Python 3.8 or later. It reports what differs.
Whether a difference is acceptable is for a person to decide.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from records import (RECORD_LENGTH, cases, mainframe_format, many_accounts, random_accounts,
                     record)

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
REPORT = HERE / "REPORT.md"

TRANSLATIONS = [
    ("run1", REPO / "run1", "legacybridge.demo.AcctProc"),
    ("run2", REPO / "run2", "AcctProc"),
]
PRECORRECTION = ("run1-precorrection", REPO / "run1-precorrection", "AcctProc")

SAME, LAYOUT, VALUES, STOPPED = "same bytes", "layout differs", "**values differ**", "**stops early**"


class Result:
    def __init__(self, code, output, error):
        self.code, self.output, self.error = code, output, error


def build(command):
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit(f"build failed: {' '.join(map(str, command))}\n{done.stdout}{done.stderr}")


def build_java(source, target):
    build(["javac", "-encoding", "UTF-8", "-d", target, *sorted(source.glob("*.java"))])


# Edits tried on copies of run1 for a file off a mainframe: (file, old, new).
# CobolCodec.java says to make the first one. The second reads the type byte through it.
SET_ENCODING = ("CobolCodec.java", 'Charset.forName("ISO-8859-1")', 'Charset.forName("IBM037")')
READ_TYPE = ("AccountRecord.java", "(char) (image[OFF_TYPE_CODE] & 0xFF)",
             "CobolCodec.getAlphanumeric(image, OFF_TYPE_CODE, 1).charAt(0)")


def edited_run1(scratch, name, edits):
    """Build a copy of run1 with some edits, and return the command that runs it."""
    source = scratch / f"{name}-source"
    shutil.copytree(REPO / "run1", source)
    for file, old, new in edits:
        text = (source / file).read_text(encoding="utf-8")
        if text.count(old) != 1:
            sys.exit(f"cannot find the line to edit in run1/{file}")
        (source / file).write_text(text.replace(old, new), encoding="utf-8")
    build_java(source, scratch / name)
    return ["java", "-cp", str(scratch / name), "legacybridge.demo.AcctProc"]


def run(command, data):
    """Run one program in its own empty folder, holding only ACCTREC.DAT."""
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "ACCTREC.DAT").write_bytes(data)
        done = subprocess.run(command, cwd=folder, capture_output=True, timeout=120)
        report = Path(folder, "ACCTRPT.DAT")
        output = report.read_bytes() if report.exists() else b""
    thrown = re.search(rb'^Exception in thread "main" (?:[\w$]+\.)*([\w$]+)', done.stderr, re.M)
    error = thrown.group(1).decode() if thrown else ""
    return Result(done.returncode, output, error)


def run_all(jobs):
    """Run (command, data) pairs a few at a time. Results come back in order."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda job: run(*job), jobs))


def values(output):
    """The report as values only: spacing, padding and leading zeros removed.
    A line that does not look like an ACCTPROC line is kept as it is."""
    out = []
    for line in output.splitlines():
        account = re.fullmatch(rb"(.{10})  (.)  BAL= *(-?[\d.]+) *", line, re.S)
        totals = re.fullmatch(rb"PROCESSED=(\d+) +OVERDRAWN=(\d+) *", line)
        if account:
            out.append(account.groups())
        elif totals:
            out.append(tuple(int(n) for n in totals.groups()))
        else:
            out.append(line)
    return out


def compare(original, translated):
    if translated.code != original.code:
        return STOPPED
    if translated.output == original.output:
        return SAME
    if values(translated.output) == values(original.output):
        return LAYOUT
    return VALUES


def first_difference(a, b):
    """Offset of the first byte that differs, or None if the outputs are the same."""
    if a == b:
        return None
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return min(len(a), len(b))


def show(result):
    text = result.output.decode("latin-1").replace("\r", "<CR>")
    lines = text.splitlines() or ["(nothing written)"]
    if result.code != 0:
        lines.append(f"[stopped: {result.error or 'exit code ' + str(result.code)}]")
    return lines


def write_report(programs, precorrection, run1_ebcdic, run1_repaired):
    names = [name for name, _ in programs[1:]]
    out = [
        "# What the checker found",
        "",
        "Written by `python3 checker/check.py`. Do not edit it by hand.",
        "",
        "Each program read the same file, and its report was compared with the one the",
        "original COBOL wrote.",
        "",
        "- **same bytes**: the two reports are identical.",
        "- **layout differs**: every account number, type, amount and total is the same, and the",
        "  spacing or zero padding is not.",
        "- **values differ**: an account, an amount or a total is different or missing.",
        "- **stops early**: the translation stopped with an error on a file the COBOL finished.",
        "",
        "The checker sees only the report file. A mistake that never reaches that file, such as",
        "run2's extra year-to-date total, shows up here only when it also breaks something else.",
        "",
        "## Labeled records",
        "",
        "| Test | What it covers | " + " | ".join(names) + " |",
        "| --- | --- |" + " --- |" * len(names),
    ]
    details = []
    tests = cases()
    finished = run_all([(command, data) for _, _, data in tests for _, command in programs])
    for number, (name, covers, data) in enumerate(tests):
        results = finished[number * len(programs):(number + 1) * len(programs)]
        original = results[0]
        if original.code != 0:
            sys.exit(f"the COBOL program itself failed on {name}")
        verdicts = [compare(original, r) for r in results[1:]]
        out.append(f"| `{name}` | {covers} | " + " | ".join(verdicts) + " |")
        if any(v in (VALUES, STOPPED) for v in verdicts):
            details += [f"### {name}", "", f"{covers}.", "", "```text"]
            for (label, _), result, verdict in zip(programs, results, ["", *verdicts]):
                at = first_difference(original.output, result.output)
                where = "" if at is None else f" (first differing byte: {at})"
                details += [f"{label}{where}", *("    " + line.rstrip() for line in show(result))]
            details += ["```", ""]

    data = random_accounts()
    count = len(data) // RECORD_LENGTH
    results = run_all([(command, data) for _, command in programs])
    original = results[0]
    if original.code != 0:
        sys.exit("the COBOL program itself failed on the random accounts")
    want_lines, want_values = original.output.splitlines(), values(original.output)
    out += [
        "", f"## {count:,} random accounts", "",
        "Ordinary deposits and loans, made from a fixed seed. The fields the COBOL never reads vary",
        "too, so a translation that uses one shows up here. The last line of a report is its totals",
        "line.", "",
        "| Program | Lines written | Lines with the same bytes | Lines with the same values |",
        "| --- | --- | --- | --- |",
        f"| COBOL | {len(want_lines):,} | | |",
    ]
    for (label, _), result in zip(programs[1:], results[1:]):
        lines, got = result.output.splitlines(), values(result.output)
        same = sum(a == b for a, b in zip(want_lines, lines))
        same_values = sum(a == b for a, b in zip(want_values, got))
        stopped = f" (stopped: {result.error})" if result.code != 0 else ""
        out.append(f"| {label} | {len(lines):,}{stopped} | {same:,} | {same_values:,} |")
    out += mainframe_section(programs, run1_ebcdic, run1_repaired, data, original)
    out += counter_section(programs)
    out += precorrection_section(precorrection, data)
    out += ["", "## Reports that differ in more than layout", "", *details]
    return "\n".join(out).rstrip() + "\n"


def packed_cents(data):
    digits = data.hex()
    return int(digits[:-1]) * (-1 if digits[-1] == "d" else 1)


def balances(output, encoding):
    """Every balance in a report, in cents."""
    text = output.decode(encoding)
    return [int(Decimal(amount) * 100) for amount in re.findall(r"BAL= *(-?\d+\.\d\d)", text)]


def mainframe_section(programs, run1_ebcdic, run1_repaired, data, original):
    """The translations read the random accounts as a mainframe would store them."""
    records = [data[i:i + RECORD_LENGTH] for i in range(0, len(data), RECORD_LENGTH)]
    before = [packed_cents(r[41:47]) for r in records]
    deposits = [i for i, r in enumerate(records) if r[40:41] == b"D"]
    converted = mainframe_format(data)
    _, (run1, run1_command), (run2, run2_command) = programs
    rows = [(run1, run1_command, "latin-1"),
            (f"{run1}, with its `ENCODING` set to IBM037", run1_ebcdic, "cp037"),
            (f"{run1}, with that and one more line changed", run1_repaired, "cp037"),
            (run2, run2_command, "latin-1")]
    results = run_all([(command, converted) for _, command, _ in rows])

    out = [
        "", "## The same accounts in mainframe format", "",
        "A mainframe stores text in EBCDIC, where the `D` that marks a deposit is a different byte.",
        "This is the same file with its text fields converted to EBCDIC (code page 037). The packed",
        "and binary numbers are unchanged.", "",
        "The COBOL row is GnuCOBOL reading the ordinary file, because the COBOL compiled on a PC looks",
        "for an ordinary `D` too. No IBM mainframe has confirmed this result.", "",
        "| Program | File | Accounts reported | Deposits paid interest | Total interest | How it ended |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    finished = [("COBOL", "ordinary", original, "latin-1")]
    finished += [(label, "mainframe", r, enc) for (label, _, enc), r in zip(rows, results)]
    for label, file, result, encoding in finished:
        after = balances(result.output, encoding)
        ending = f"stopped: {result.error}" if result.code != 0 else "no error"
        if len(after) == len(records):
            interest = [after[i] - before[i] for i in deposits]
            paid = f"{sum(x != 0 for x in interest):,} of {len(deposits):,}"
            total = f"{Decimal(sum(interest)) / 100:,.2f}"
        else:
            paid = total = ""
        out.append(f"| {label} | {file} | {len(after):,} | {paid} | {total} | {ending} |")

    repaired = results[2].output.decode("cp037").splitlines()
    expected = original.output.decode("ascii").splitlines()
    same = sum(a == b for a, b in zip(repaired, expected))
    out += [
        "",
        f"The one more line is in `{READ_TYPE[0]}`, where the type byte is read. With that byte",
        f"read through `ENCODING` too, {same:,} of the COBOL's {len(expected):,} report lines match, spaces",
        "included. Both edits are made in a copy. `run1/` is unchanged.",
    ]
    return out


def counter_section(programs):
    """More accounts than PIC 9(05) can count."""
    data = many_accounts()
    out = [
        "", "## 100,000 accounts", "",
        "The COBOL counts accounts in five digits, so its count rolls over to zero here.", "",
        "| Program | Totals line |", "| --- | --- |",
    ]
    for (label, _), result in zip(programs, run_all([(command, data) for _, command in programs])):
        out.append(f"| {label} | `{result.output.splitlines()[-1].decode('ascii')}` |")
    return out


def precorrection_section(command, random_data):
    """run1-precorrection was told the file is lines of text, so it is tested apart."""
    three = [record(f"D00000000{n}") for n in (1, 2, 3)]
    ten_days = [three[0], record("D000000002", days=10), three[2]]
    files = [
        ("One account", 1, three[0]),
        ("Three accounts", 3, b"".join(three)),
        ("Three accounts, a line feed after each", 3, b"".join(r + b"\n" for r in three)),
        ("The same, with ten overdraft days on the second", 3, b"".join(r + b"\n" for r in ten_days)),
        ("The random accounts", len(random_data) // RECORD_LENGTH, random_data),
    ]
    out = [
        "", "## run1-precorrection", "",
        "This translation was made from a program that described the input as lines of text. The",
        "real file has no line breaks.", "",
        "| Input | Accounts in the file | Accounts reported | How it ended |",
        "| --- | --- | --- | --- |",
    ]
    for (label, count, _), result in zip(files, run_all([(command, data) for _, _, data in files])):
        reported = sum(b"  BAL=" in line for line in result.output.splitlines())
        ending = f"stopped: {result.error}" if result.code != 0 else "no error"
        out.append(f"| {label} | {count:,} | {reported:,} | {ending} |")
    return out


# (what the mistake is, file in run1, original text, replacement, expected result)
PLANTED = [
    ("no mistake planted", "AcctProc.java", "", "", {SAME}),
    ("banker's rounding on the interest", "AcctProc.java",
     ".setScale(SCALE_MONEY, RoundingMode.HALF_UP)", ".setScale(SCALE_MONEY, RoundingMode.HALF_EVEN)", {VALUES}),
    ("monthly rate not rounded first", "AcctProc.java",
     "SCALE_MONTHLY_RATE, RoundingMode.HALF_UP", "20, RoundingMode.HALF_UP", {VALUES}),
    ("interest paid on every account type", "AcctProc.java",
     "if (acctRecord.isAcctDeposit())", "if (true)", {VALUES}),
    ("minus sign ignored", "CobolCodec.java", "if (sign == 0x0D || sign == 0x0B)", "if (false)", {VALUES}),
    ("no interest at 90 or more overdraft days", "AcctProc.java", "if (acctRecord.isAcctDeposit())",
     "if (acctRecord.isAcctDeposit() && acctRecord.overdraftDays() < 90)", {VALUES}),
    ("no interest without activity in 2026", "AcctProc.java", "if (acctRecord.isAcctDeposit())",
     "if (acctRecord.isAcctDeposit() && acctRecord.lastActivityDate() >= 20260101L)", {VALUES}),
    ("no interest for one tier", "AcctProc.java", "if (acctRecord.isAcctDeposit())",
     'if (acctRecord.isAcctDeposit() && !"T2".equals(acctRecord.depTierCode()))', {VALUES}),
    ("counter never rolls over", "PictureEditor.java", "if (s.length() > digits) {",
     "if (false) {", {VALUES}),
    ("counters lose their zero padding", "PictureEditor.java", "sb.append('0');", "", {LAYOUT}),
]


def selftest(cobol, scratch):
    missed = 0
    inputs = [(name, data) for name, _, data in cases() if name != "cut-off-file"]
    inputs += [("random accounts", random_accounts()), ("100,000 accounts", many_accounts())]
    names = [name for name, _ in inputs]
    originals = dict(zip(names, run_all([(cobol, data) for _, data in inputs])))
    for number, (mistake, file, old, new, expected) in enumerate(PLANTED):
        source, classes = scratch / f"planted{number}", scratch / f"planted{number}-classes"
        shutil.copytree(REPO / "run1", source)
        text = (source / file).read_text(encoding="utf-8")
        if old and text.count(old) != 1:
            sys.exit(f"cannot plant '{mistake}': expected its text once in {file}")
        if old:
            (source / file).write_text(text.replace(old, new), encoding="utf-8")
        build_java(source, classes)
        command = ["java", "-cp", str(classes), "legacybridge.demo.AcctProc"]
        results = run_all([(command, data) for _, data in inputs])
        found = {name: compare(originals[name], result) for name, result in zip(names, results)}
        differing = [name for name, verdict in found.items() if verdict != SAME]
        ok = (set(found.values()) == expected if expected == {SAME}
              else expected <= set(found.values()))
        missed += not ok
        print(f"{'caught' if old and ok else 'ok' if ok else 'MISSED'}: {mistake}"
              + (f" ({', '.join(differing)})" if differing else ""))
    return missed


def main():
    option = sys.argv[1] if len(sys.argv) == 2 else ""
    if len(sys.argv) > 2 or option not in ("", "--verify", "--selftest"):
        sys.exit(__doc__)
    for tool in ("cobc", "javac", "java"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is not installed (see checker/README.md)")

    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        build(["cobc", "-x", "-std=ibm", "-I", REPO / "cobol", "-o", scratch / "acctproc",
               REPO / "cobol" / "ACCTPROC.cbl"])
        cobol = [str(scratch / "acctproc")]
        if option == "--selftest":
            sys.exit(1 if selftest(cobol, scratch) else 0)

        commands = {}
        for name, source, main_class in [*TRANSLATIONS, PRECORRECTION]:
            build_java(source, scratch / name)
            commands[name] = ["java", "-cp", str(scratch / name), main_class]
        programs = [("COBOL", cobol)] + [(name, commands[name]) for name, _, _ in TRANSLATIONS]

        run1_ebcdic = edited_run1(scratch, "run1-ebcdic", [SET_ENCODING])
        run1_repaired = edited_run1(scratch, "run1-repaired", [SET_ENCODING, READ_TYPE])

        report = write_report(programs, commands[PRECORRECTION[0]], run1_ebcdic, run1_repaired)

    if option == "--verify":
        if not REPORT.exists() or REPORT.read_text(encoding="utf-8") != report:
            (HERE / "REPORT.new.md").write_text(report, encoding="utf-8")
            sys.exit("the results differ from checker/REPORT.md; see checker/REPORT.new.md")
        print("the results match checker/REPORT.md")
    else:
        REPORT.write_text(report, encoding="utf-8")
        print(f"wrote {REPORT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
