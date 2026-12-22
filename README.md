# COBOL migration verification

**10,000 accounts. A successful Java run. Matching control counts. 5,008 wrong balances.**

In this synthetic batch, a single account-type byte bypassed interest accrual.
Reading that byte through the configured character set brought all 10,000
decoded detail lines into agreement with the GnuCOBOL reference.
[See the evidence and the fix](docs/case-study.md) ·
[Inspect the original results](checker/REPORT.md) ·
[Review a batch with Josef Stephens](docs/survey.md)

## Try it locally

From the repo root with Python 3.8+ installed, run

```sh
python3 -m reconcile demo --out evidence-demo
```

Open `evidence-demo/before/report.html`. The two files total **1,200.00** each,
yet two accounts are wrong by **125.00** apiece. Open `after/report.html`
to see what changes once both postings are corrected. This separate four-row
demo needs no compiler, dependencies or uploads.

| If you need to… | Start here |
|---|---|
| Compare your own fixed-record outputs | [Define two layouts and run the offline CLI](reconcile/README.md) |
| Reproduce the 5,008 discrepancies and test the repair | [Run the COBOL and Java experiment](docs/case-study.md) |
| Check a vendor’s results or prepare for sign-off | [Use the review template](docs/review-record.md) |
| Scope paid work on one batch process | [See Survey deliverables and pricing](docs/survey.md) |

The CLI is MIT licensed. The experiments use synthetic data and a PC compiler.
No IBM host run or production loss is claimed. Keep client data out of public issues and CI.

## Original study · two independent translations

Published artifacts from behavioral equivalence validation passes on an
AI-migrated COBOL batch program: the source, three translations, the prompts,
the findings, and a checker that runs the COBOL and the translations on the same
files and compares what they write.

```
python3 checker/check.py
```

## What the checker found

| On the same input | Run 1 | Run 2 |
|---|---|---|
| 10,000 random accounts | Every line identical to the COBOL's | Every amount right, every line laid out differently |
| An account type the program doesn't name | Identical | Stops with an error |
| A character above 0x7F in the account number | Identical | Stops with an error |
| Text in the year-to-date field, which the COBOL never reads | Identical | Stops with an error |
| Interest that pushes a balance past its field | Identical | Prints 1002916699.99 where the COBOL prints 2916699.99 |
| A file cut off partway through the last record | Stops with an error | Leaves the last record out and reports no error |
| The 10,000 accounts in mainframe format (EBCDIC text) | **Pays no interest to anyone and reports no error** | Stops with an error on the first account |

The last row was compared with the COBOL's report on the ordinary copy of the
same accounts. No IBM mainframe has confirmed it.

Every test is in [checker/REPORT.md](checker/REPORT.md). How to install and run
it, and what it can't tell you, is in [checker/README.md](checker/README.md).

## What this is

AI tools translate COBOL competently. What they don't do is independently
certify that the translated system behaves the way the original did — that
packed-decimal scales survived, that rounding mode held, that a REDEFINES
became a discriminated union rather than parallel fields, that a fixed-width
report field is still fixed-width.

This repo is that validation, run end to end and published so the method is
inspectable rather than asserted.

## The subject

`ACCTPROC` is a monthly batch job that reads an account-master file and accrues
one month of interest on deposit accounts. Synthetic, but seeded deliberately
with the patterns that break migrations: COMP-3 at two different scales, a
binary COMP field as a contrast case, two REDEFINES of different kinds, and a
numeric-edited output picture.

## Method

Two translations to Java, produced independently by different vendors' models:
Claude Code (Run 1) and Google Gemini (Run 2). The model versions weren't
recorded, so a rerun today may come out differently.
Neither run received an archaeology pass, a validation checklist, or any
indication of where the difficult constructs were. The prompt in both cases was
a single line: *translate this COBOL program and its copybook to Java.*

Both outputs were then reviewed against the same checklist (`prompts.md`,
Prompt 02), used unchanged between runs. Run 2 was reviewed before Run 1's
findings were reopened, so the second review was not primed by the first.

One asymmetry worth stating: Run 1 was produced by an agentic tool that
compiled and executed its own output against synthetic records before
returning. Run 2 was a single completion. That is a property of the tools, not
of the experiment, and it accounts for part of what follows.

## Contents

| Path | What it is |
|---|---|
| `checker/` | Runs the COBOL and the translations on the same files and compares the output |
| `cobol/ACCTREC_A2.cpy` | Copybook — the record layout |
| `cobol/ACCTPROC.cbl` | The COBOL program under migration |
| `cobol/ACCTPROC-precorrection.cbl` | The original fixture, declaring `LINE SEQUENTIAL`. What `run1-precorrection/` was generated against. |
| `run1/` | Translation 1, against the corrected fixture |
| `run2/` | Translation 2, independent vendor, against the corrected fixture |
| `run1-precorrection/` | Translation 1, against the original fixture. See below. |
| `prompts.md` | Archaeology and validation prompts, verbatim |
| `findings-report.md` | Findings from the pre-correction run, with severity and business impact. References resolve against `run1-precorrection/`. |
| `findings-diff.md` | The two-run comparison |
| `.gitattributes` | Disables line-ending normalization repo-wide, so every artifact round-trips byte-identical. |

`run1/` and `run2/` are unedited. Where an output is wrong, that is the finding,
not a defect to repair. `run1-precorrection/` has one change: its `editBalance()`
was rewritten after the first review (Finding 6 in `findings-report.md`).

## What both translations got right

This is the part that surprised me, and it is worth stating before the
divergences.

- Fixed 79-byte offset addressing; input read as bytes, never through a
  `Reader`. Offsets sum correctly: 10+30+1+6+4+2+8+18.
- COMP-3 decoded to `BigDecimal` at the copybook's implied scales. No `double`,
  no `float`, anywhere.
- `OVERDRAFT-DAYS` correctly treated as a 2-byte big-endian binary halfword and
  left as an integer, not promoted to `BigDecimal` alongside its packed
  neighbours.
- `ROUNDED` implemented as HALF_UP — half away from zero — not HALF_EVEN.
- The monthly rate rounded to its own 7 decimals *before* the multiply, rather
  than collapsing both COMPUTE statements into one expression. Collapsing them
  drifts by a cent on some records.
- The `ACCT-DEPOSIT` 88-level gate preserved.
- REDEFINES read from the same 18 bytes, as a deposit or a loan by account type,
  rather than as unrelated parallel fields.

The constructs most often named as what breaks AI migration were cleared by
both runs in a single pass, off a one-line prompt.

## Divergences

| Behavior | Run 1 | Run 2 |
|---|---|---|
| `PIC -(9)9.99` edited move | Dedicated picture-editor implementation | `toPlainString()` — variable width, no floating sign |
| `PIC 9(05)` counters | Zero-padded | Unpadded (`PROCESSED=42`), widened to `long` |
| Character encoding | Named as an open decision: ISO-8859-1 vs IBM037 | Hardcoded US-ASCII |
| Unrecognized `ACCT-TYPE-CODE` | No pre-branch; offset views only | Anything other than `D` parsed as a loan record, which can stop the run |
| Balance larger than `PIC S9(9)V99` | High-order digit dropped, as in the COBOL | Kept |
| `DEP-INTEREST-YTD` | Untouched, as in source | Accumulated into during accrual |
| Output line endings | Flagged as a byte-comparison decision | Silent |

### The material one

`ACCTPROC` does not read or write `DEP-INTEREST-YTD`. Run 2 added an
accumulation into that field during interest accrual
(`run2/AcctProc.java`, `accrueInterest()`).

The total never reaches the report. `ACCTPROC` doesn't write records back, so in
this program the extra rule does no damage on clean data, and comparing output
can't show it. It shows only when the field holds something that isn't a packed
number: Run 2 stops, because it reads a field the COBOL never touches.

In a program that saved the record, it would be a wrong balance on file. It is
also the hardest class of error to catch on review. A dropped rule announces
itself when output goes missing. An *added* rule is plausible, reads as correct,
and is very likely true of the wider system somewhere — just not of this
program. A reviewer comparing the Java against a mental model of what the system
does will nod at it.

### The one that pays nobody

A mainframe stores text in EBCDIC, where the `D` that marks a deposit is the
byte 0xC4 instead of 0x44. The checker converts the text fields of the 10,000
random accounts to EBCDIC and leaves the numbers alone. The COBOL pays
113,102,461.94 in interest on the ordinary copy of that file. On the mainframe
copy, Run 1 reports all 10,000 accounts, pays 0.00 on all 5,008 deposits and
ends with no error.

Run 1 did see the question coming. A comment in `run1/CobolCodec.java` says to
set `ENCODING` to EBCDIC for a file that came off a mainframe. With that done it
still pays 0.00, because `acctTypeCode()` in `run1/AccountRecord.java` reads the
type byte without using that setting.

### The loud one

Run 2 hardcodes US-ASCII. A byte above 0x7F in an account number stops it with an
error partway through the file, and the accounts after it never reach the report.
The same byte in a holder name has no effect, because the program never prints
names.

## The substrate result

`run1-precorrection/` exists because it is evidence, not history.

The original fixture declared its input file `ORGANIZATION IS LINE SEQUENTIAL`
while carrying COMP-3 and COMP binary fields in the record — a declaration that
contradicts the content. Real COBOL does this.

`run1-precorrection/` honored the declaration. It reads the file as lines of
text, and the file has no lines. Given three accounts it reports the first one
correctly, writes a total of `PROCESSED=00001` and ends with no error. A byte
above 0x7F anywhere stops it. With a line feed after each record it works, until
ten overdraft days put the byte 0x0A inside a record.

The other tool's translation of this fixture was judged unusable for the same reason,
but it isn't in this repo, so that half can't be checked here.

Both translations of the corrected fixture were substantially correct. Whether
the ORGANIZATION clause alone was sufficient is an open question, stated below.

Both fixtures are here, and diffing them shows something worth being explicit
about: two things changed, not one. The ORGANIZATION clause, and a header
comment block stating that the record is a fixed 79 bytes of binary data rather
than character text, and why. Those comments are instructions a model can act
on, not annotations added after the fact. This pair therefore does not on its
own establish that the ORGANIZATION clause caused the change in output. The
comments are a live alternative explanation and I did not control for them.

A third fixture, identical to the pre-correction file except for the
ORGANIZATION clause, would separate the two. It has not been run yet. Whatever
it shows gets published here.

Everything in `run1-precorrection/` was generated against the pre-correction
fixture; everything in `run1/` and `run2/` against the corrected one. Comments
inside `run1-precorrection/` that cite `ACCTPROC.cbl` are referring to the
pre-correction file.

Run 1's `run1-precorrection/RecordParser.java` is worth reading directly: its
header comment flags the contradiction, states the encoding cannot be settled
from source alone, and instructs the reader to treat the parser as a
placeholder. The program still loses records. Noticing did not save it.

This cuts against the reflex reading. The tools were not ignoring the record
format; they were honoring a declaration that was wrong. Which means a
migration's accuracy depends partly on the quality of the artifacts handed to
the tool — usually outside the tool's control and inside the client's.

`findings-report.md` Finding 7 identified this contradiction as a blocking risk
before either corrected run existed. What the two-run comparison added was the
size of the blast radius.

## The finding neither translation could resolve

`APR-RATE PIC S9(2)V9(5)` is divided by 12 and multiplied against the balance.
There is no divide-by-100 anywhere in the program.

The field must therefore hold a decimal fraction (`0.03500`) rather than a
percentage (`3.50000`). The picture clause accommodates both readings. On a
1000.00 balance, the percentage reading yields a monthly accrual of 291.67 —
arithmetically faithful to the source, and obviously wrong in production.

Run 1 surfaced this by reasoning about the absurdity of its own test output.
Run 2 did not raise it. Neither could *resolve* it, and neither could any tool,
because the answer is not in the code. It is held by whoever loads that field.

This is the shape of the residual risk in an AI-assisted migration. Both
translations are defensible readings of the source. Only one matches what the
business means. Static analysis cannot close that gap, and a tool that verifies
its output against the source will confirm a faithful translation of an
ambiguous specification without ever flagging the ambiguity.

## Corrections

December 21, 2026. Running the programs showed that parts of the August write-up,
which came from reading the code, were wrong:

- It said Run 2 silently corrupts characters above 0x7F. In an account number it
  stops with an error.
- It said every field after the account type landed at the wrong offset in
  `run1-precorrection/`. The offsets are right. The program loses every record
  after the first.
- It did not mention that Run 2 keeps a balance too large for its field.
- It said no translation had been edited. One had, as noted under Contents.

## Honest limitations

- Synthetic single-program fixture. No CICS, no DB2, no JCL, no call graph.
- Run 1 self-verified by compiling and executing; Run 2 did not. Some of the
  divergence above is attributable to that difference rather than to
  translation quality.
- The checker compiles the COBOL with GnuCOBOL, not IBM's compiler, and the test
  records are made up. The mainframe-format file was converted on a PC.
- Run 2 used a general-purpose model, not a mainframe migration product.
  Nothing here is a claim about watsonx Code Assistant for Z, IBM Bob, or AWS
  Transform specifically.
- One reviewer, no second opinion on the findings themselves.

## Contact

Josef Stephens. [dragomansjourney.com](https://dragomansjourney.com/mainframe.html),
[LinkedIn](https://www.linkedin.com/in/josef-stephens-aa2aa319a/)
