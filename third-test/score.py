#!/usr/bin/env python3
"""Compile and run every answer run.py saved, and compare it with the COBOL.

    python3 third-test/score.py              score the answers and write RESULTS.md
    python3 third-test/score.py --selftest   score the translations already in this repo,
                                             whose results are known

This runs code an AI wrote. Use a computer you don't mind it running on.
Needs cobc (GnuCOBOL), javac, java and Python 3.8 or later.
"""
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "checker"))
import check  # noqa: E402
from records import RECORD_LENGTH, random_accounts  # noqa: E402

VERSIONS = {
    "A": "Lines of text, original comments",
    "C": "Fixed records, original comments",
    "B": "Fixed records, explaining comments",
}
RIGHT, WRONG, STOPS, BROKEN = "right", "wrong, no error", "stops with an error", "does not compile"
TYPE = re.compile(r"^(?:(?:public|final|abstract|sealed|strictfp)\s+)*"
                  r"(?:class|record|interface|enum)\s+(\w+)", re.M)


def java_files(answer):
    """{file name: source} for each code block that declares a type at the left margin.
    If two blocks declare the same type, the later one is used."""
    files = {}
    for block in re.findall(r"^```[ \t]*java[^\n]*\n(.*?)^```", answer, re.M | re.S | re.I):
        names = TYPE.findall(block)
        if names:
            public = re.search(r"^public\s+(?:\w+\s+)*?(?:class|record|interface|enum)\s+(\w+)",
                               block, re.M)
            files[(public.group(1) if public else names[0]) + ".java"] = block
    return files


def main_class(files):
    found = []
    for name, source in files.items():
        if re.search(r"static\s+void\s+main\s*\(", source):
            package = re.search(r"^\s*package\s+([\w.]+)\s*;", source, re.M)
            found.append((package.group(1) + "." if package else "") + name[:-len(".java")])
    # An answer may include a second program that makes test data.
    found.sort(key=lambda name: "acctproc" not in name.lower())
    return found[0] if found else None


def run_java(classes, main, data):
    command = ["java", "-cp", str(classes), main]
    result = check.run(command, data)
    if not result.output:  # some programs want the file names passed to them
        named = check.run(command + ["ACCTREC.DAT", "ACCTRPT.DAT"], data)
        result = named if named.output or result.code == 0 else result
    return result


def judge(original, result):
    if result.code != 0:
        return STOPS
    return RIGHT if check.values(result.output) == check.values(original.output) else WRONG


def score(answer, tests):
    """One verdict per test file."""
    files = java_files(answer)
    main = main_class(files)
    if not main:
        return [BROKEN] * len(tests)
    with tempfile.TemporaryDirectory() as folder:
        source, classes = Path(folder, "source"), Path(folder, "classes")
        source.mkdir()
        for name, text in files.items():
            (source / name).write_text(text, encoding="utf-8")
        done = subprocess.run(["javac", "-encoding", "UTF-8", "-d", str(classes),
                               *map(str, source.glob("*.java"))], capture_output=True)
        if done.returncode != 0:
            return [BROKEN] * len(tests)
        verdicts = []
        for original, data in tests:
            try:
                verdicts.append(judge(original, run_java(classes, main, data)))
            except subprocess.TimeoutExpired:
                verdicts.append(STOPS)
        return verdicts


def test_files(scratch):
    """The real file, and a smaller one with a line feed after each record. The smaller one
    keeps only the records a program reading lines of text can get through: no line feed, no
    carriage return and no byte above 0x7F."""
    cobol = scratch / "acctproc"
    check.build(["cobc", "-x", "-std=ibm", "-I", REPO / "cobol", "-o", cobol,
                 REPO / "cobol" / "ACCTPROC.cbl"])
    fixed = random_accounts()
    records = [fixed[i:i + RECORD_LENGTH] for i in range(0, len(fixed), RECORD_LENGTH)]
    safe = [r for r in records if b"\n" not in r and b"\r" not in r and max(r) < 0x80]
    if len(safe) < 10:
        sys.exit("too few records left for the file of lines")
    return [(check.run([str(cobol)], fixed), fixed),
            (check.run([str(cobol)], b"".join(safe)), b"".join(r + b"\n" for r in safe))]


def fisher(a, b, n, m):
    """Two-sided Fisher exact test: a of n against b of m."""
    total, right = n + m, a + b
    def chance(k):
        return comb(n, k) * comb(m, right - k) / comb(total, right)
    seen = chance(a)
    return sum(chance(k) for k in range(max(0, right - m), min(n, right) + 1)
               if chance(k) <= seen * (1 + 1e-9))


def report(results):
    out = ["# Third test: results", "",
           "Written by `python3 third-test/score.py`. Do not edit it by hand. The rules are in",
           "[README.md](README.md) and were set before any answer was asked for.", ""]
    for ai, scored in results.items():
        out += [f"## {ai}", "",
                "| Version | Answers | Right on the real file | Wrong, no error | Stops with an error "
                "| Does not compile | Right on a file of lines |",
                "| --- | --- | --- | --- | --- | --- | --- |"]
        right = {}
        for version, label in VERSIONS.items():
            rows = [v for name, v in scored.items() if name.startswith(version)]
            real, lines = Counter(r[0] for r in rows), Counter(r[1] for r in rows)
            right[version] = (real[RIGHT], len(rows))
            out.append(f"| {version}: {label} | {len(rows)} | {real[RIGHT]} | {real[WRONG]} | "
                       f"{real[STOPS]} | {real[BROKEN]} | {lines[RIGHT]} |")
        out.append("")
        for first, second, what in (("A", "C", "The file setting"), ("C", "B", "The comments")):
            (a, n), (b, m) = right[first], right[second]
            if n and m:
                p = fisher(a, b, n, m)
                out.append(f"- {what} ({first} against {second}): {a} of {n} right against "
                           f"{b} of {m}, p {'< 0.001' if p < 0.001 else f'= {p:.3f}'}")
        out += ["", "| Answer | Real file | File of lines |", "| --- | --- | --- |"]
        out += [f"| {name} | {real} | {lines} |" for name, (real, lines) in sorted(scored.items())]
        out.append("")
    return "\n".join(out)


def selftest(tests):
    """run1 and run2 read the real file and run1-precorrection reads lines, so each is
    right on one file and not on the other."""
    expected = {"run1": (True, False), "run2": (True, False), "run1-precorrection": (False, True)}
    failed = False
    for folder, verdict in expected.items():
        answer = "".join(f"```java\n{p.read_text(encoding='utf-8')}\n```\n"
                         for p in sorted((REPO / folder).glob("*.java")))
        got = score(answer, tests)
        good = tuple(v == RIGHT for v in got) == verdict
        failed |= not good
        print(f"{'ok' if good else 'FAILED'}: {folder}: real file {got[0]}, "
              f"file of lines {got[1]}")
    empty, cut = score("no code here", tests), score("```java\npublic class AcctProc {\n```\n", tests)
    failed |= empty[0] != BROKEN or cut[0] != BROKEN
    print(f"{'FAILED' if empty[0] != BROKEN or cut[0] != BROKEN else 'ok'}: no code, and code cut short")
    if abs(fisher(5, 10, 10, 10) - 0.0325) > 0.0001 or fisher(10, 10, 10, 10) != 1:
        failed = True
        print("FAILED: Fisher exact test")
    return 1 if failed else 0


def main():
    with tempfile.TemporaryDirectory() as folder:
        tests = test_files(Path(folder))
        if sys.argv[1:] == ["--selftest"]:
            sys.exit(selftest(tests))
        results = {}
        for ai in sorted(p for p in (HERE / "answers").glob("*") if p.is_dir()):
            names = sorted(p.stem for p in ai.glob("*.json"))
            with ThreadPoolExecutor(max_workers=3) as pool:
                verdicts = pool.map(
                    lambda n: score((ai / f"{n}.md").read_text(encoding="utf-8"), tests), names)
                results[ai.name] = dict(zip(names, verdicts))
        if not any(results.values()):
            sys.exit("no answers yet. Run third-test/run.py first.")
        (HERE / "RESULTS.md").write_text(report(results), encoding="utf-8")
        print("wrote third-test/RESULTS.md")


if __name__ == "__main__":
    main()
