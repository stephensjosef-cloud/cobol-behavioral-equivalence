# The checker

It runs the original COBOL and the Java translations on the same input files and
compares what they write. The latest result is in [REPORT.md](REPORT.md).

You need GnuCOBOL, Java 11 or later and Python 3.8 or later. On Ubuntu 24.04:

```
sudo apt-get install gnucobol default-jdk python3
python3 checker/check.py
```

| Command | What it does |
|---|---|
| `python3 checker/repair.py --out evidence-repair` | Reproduce the CP037 failure and verify a repair in a temporary copy. [Case study](../docs/case-study.md) |
| `python3 checker/check.py` | Runs everything and writes `REPORT.md` |
| `python3 checker/check.py --verify` | Runs everything and fails if `REPORT.md` would change |
| `python3 checker/check.py --selftest` | Plants nine known mistakes in a copy of `run1/` and fails if one gets past the comparison |

`records.py` builds the test records from the copybook. Each one is labeled with
what it covers.

## What it can't tell you

- **What a mainframe would do.** The COBOL is compiled with GnuCOBOL's IBM
  setting, not IBM's compiler. The mainframe-format file is made by converting
  the text fields on a PC, and its COBOL figure comes from the ordinary copy.
  Three other tests depend on that most: `blank-balance`,
  where a mainframe may stop on invalid packed data, `cut-off-file`, where
  GnuCOBOL fills the missing bytes from the record before, and `overflow`.
- **What never reaches the report file.** `run2` adds interest to a
  year-to-date total the COBOL never touches. The total is never written out, so
  no comparison of the output can show it. It was found by reading the code.
- **Whether a difference is acceptable.** That's for a person who knows what the
  report is used for.
