# COBOL Behavioral Equivalence: Two Independent Translations

I made up a small COBOL banking program and had two AIs translate it to Java. Then
I ran the COBOL and the Java on the same files to see whether they do the same
thing. The program, three translations, the prompts and what I found are here,
along with a checker you can run yourself.

```
python3 checker/check.py
```

## What the checker found

| On the same input | Run 1 (Claude Code) | Run 2 (Google Gemini) |
|---|---|---|
| 10,000 random accounts | Every line identical to the COBOL's | Every amount right, every line laid out differently |
| An account type the program doesn't name | Identical | Stops with an error |
| A character above 0x7F in the account number | Identical | Stops with an error |
| Text in the year-to-date field, which the COBOL never reads | Identical | Stops with an error |
| Interest that pushes a balance past its field | Identical | Prints 1002916699.99 where the COBOL prints 2916699.99 |
| A file cut off partway through the last record | Stops with an error | Leaves the last record out and reports no error |
| The 10,000 accounts in mainframe format (EBCDIC text) | **Pays no interest to anyone and reports no error** | Stops with an error on the first account |

I compared the last row with the COBOL's report on the ordinary copy of the same
accounts. No IBM mainframe has confirmed it.

Every test is in [checker/REPORT.md](checker/REPORT.md). How to install and run
it, and what it can't tell you, is in [checker/README.md](checker/README.md).

## Why I did this

AI tools translate COBOL competently. They don't independently certify that the
new system behaves the way the old one did: that the packed-decimal scales
survived and the rounding held, or that a fixed-width field on a report is still
fixed-width. So I ran that check on one program, start to finish, and published it
so you can see how it was done.

## The program

`ACCTPROC` is a monthly batch job. It reads a file of accounts and adds one month
of interest to the deposit accounts. There is no client data in it. I put in the
things that break migrations on purpose: COMP-3 at two different scales, a binary
COMP field beside them, two different kinds of REDEFINES, and a numeric-edited
picture on the report.

## How I ran it

Claude Code did Run 1 and Google Gemini did Run 2. I didn't record the model
versions, so a rerun today may come out differently. Both got the same one line:
*translate this COBOL program and its copybook to Java.* Neither one got an
archaeology pass first, a checklist, or any hint about where the hard parts were.

Then I reviewed both against the same checklist, word for word (`prompts.md`,
Prompt 02). Run 1's review came first. I didn't look at it again until I had
finished Run 2's, so it couldn't steer me.

The two runs weren't even. Claude Code compiled its own Java and ran it on made-up
records before it handed anything back. Gemini answered once. That comes from the
tools and not from how I set this up, and it accounts for some of the differences
below.

## What's in here

| Path | What it is |
|---|---|
| `checker/` | Runs the COBOL and the translations on the same files and compares the output |
| `cobol/ACCTREC_A2.cpy` | The copybook, which is the record layout |
| `cobol/ACCTPROC.cbl` | The COBOL program |
| `cobol/ACCTPROC-precorrection.cbl` | The first version of it, declaring `LINE SEQUENTIAL`. `run1-precorrection/` was made from this one. |
| `cobol/ACCTPROC-clause-only.cbl` | The first version with only the `ORGANIZATION` clause changed. For the third test. |
| `third-test/` | The third test, with its rules, its scripts and every answer. Claude is done, Gemini is not. |
| `run1/` | Translation 1, from the corrected program |
| `run2/` | Translation 2, from the corrected program, by a different vendor's AI |
| `run1-precorrection/` | Translation 1, from the first version. See below. |
| `prompts.md` | The archaeology and validation prompts, word for word |
| `findings-report.md` | What I found in the first version's translation, with severity and business impact. Its references point to `run1-precorrection/`. |
| `findings-diff.md` | The two runs compared |
| `.gitattributes` | Turns off line-ending changes, so every file comes down byte for byte the same |

I haven't edited `run1/` or `run2/`. Where the output is wrong, I left it wrong,
because that's the finding. `run1-precorrection/` has one change: its
`editBalance()` was rewritten after the first review (Finding 6 in
`findings-report.md`).

## What both translations got right

This is the part that surprised me. The things people usually say will break an AI
migration, both of them got through in a single pass, off that one line.

- They read the file as bytes at fixed 79-byte offsets, never through a `Reader`,
  and the offsets add up: 10+30+1+6+4+2+8+18.
- COMP-3 came out as `BigDecimal` at the copybook's scales. There is no `double`
  and no `float` anywhere.
- `OVERDRAFT-DAYS` was read as a 2-byte big-endian binary number and stayed an
  integer, even with packed fields right before it.
- `ROUNDED` became HALF_UP, which rounds half away from zero, and not HALF_EVEN.
- The monthly rate is rounded to its own 7 decimals *before* the multiply. Put both
  COMPUTE statements into one expression and some records drift by a cent.
- The `ACCT-DEPOSIT` check survived, so loans still earn no interest.
- The account detail is read from the same 18 bytes, as a deposit or a loan
  depending on the account type.

## Where they differ

| Behavior | Run 1 | Run 2 |
|---|---|---|
| `PIC -(9)9.99` edited move | Its own picture editor | `toPlainString()`, so the width varies and the sign doesn't float |
| `PIC 9(05)` counters | Zero-padded | Unpadded (`PROCESSED=42`), widened to `long` |
| Character encoding | Named as an open decision: ISO-8859-1 or IBM037 | Hardcoded US-ASCII |
| Unrecognized `ACCT-TYPE-CODE` | No branch on it; reads the fields by offset | Reads anything other than `D` as a loan, which can stop the run |
| Balance larger than `PIC S9(9)V99` | High-order digit dropped, as in the COBOL | Kept |
| `DEP-INTEREST-YTD` | Untouched, as in the COBOL | Adds interest to it |
| Output line endings | Flagged as something to decide before comparing bytes | Not mentioned |

### The rule nobody asked for

`ACCTPROC` never reads or writes `DEP-INTEREST-YTD`. Run 2 adds interest to it
anyway (`run2/AcctProc.java`, `accrueInterest()`).

You can't see it in the report. `ACCTPROC` doesn't write records back, so on clean
data the extra rule does no damage and comparing output can't show it. It shows
only when that field holds something that isn't a packed number. Then Run 2 stops,
because it read a field the COBOL never touches.

In a program that saved the record, that's a wrong balance on file. It's also the
hardest kind of mistake to catch in a review. When a rule gets dropped, output
goes missing and you have something to notice. An added rule reads as correct, and
it's very likely true somewhere else in the system. Whoever reviews the Java
against what they remember of the system will nod right at it.

### The one that pays nobody

A mainframe stores text in EBCDIC, where the `D` that marks a deposit is the byte
0xC4 instead of 0x44. The checker converts the text fields of the 10,000 random
accounts to EBCDIC and leaves the numbers alone. The COBOL pays 113,102,461.94 in
interest on the ordinary copy of that file. On the mainframe copy, Run 1 reports
all 10,000 accounts, pays 0.00 on all 5,008 deposits and ends with no error.

Run 1 did see the question coming. A comment in `run1/CobolCodec.java` says to set
`ENCODING` to EBCDIC for a file that came off a mainframe. The checker does that
too, and Run 1 still pays 0.00, because `acctTypeCode()` in
`run1/AccountRecord.java` reads the type byte without using that setting.

Then the checker fixes that line, so the byte that says deposit or loan is read
through the setting as well. Run 1 pays all 113,102,461.94, and every line of its report matches the
COBOL's. I left the mistake in `run1/`. The fix is only made in a copy.

### The one that stops

Run 2 hardcodes US-ASCII. A byte above 0x7F in an account number stops it with an
error partway through the file, and the accounts after it never reach the report.
The same byte in a holder name does nothing, because the program never prints
names.

## The wrong file setting

My first version of the program said its input file was `ORGANIZATION IS LINE
SEQUENTIAL`, which means lines of text. The records hold COMP-3 and binary COMP
fields, so that setting was wrong. Real COBOL does this too. I kept the
translation that came out of it, in `run1-precorrection/`, because it's evidence.

That translation believed the setting. It reads the file as lines of text, and the
file has no lines. Give it three accounts and it reports the first one correctly,
writes a total of `PROCESSED=00001` and ends with no error. A byte above 0x7F
anywhere stops it. With a line feed after each record it works, until ten
overdraft days put the byte 0x0A inside a record.

I judged the other AI's translation of this version unusable for the same reason,
but it isn't in this repo, so you can't check that half here.

Then I corrected the program, and both translations came out substantially
correct. But I had changed two things, and I didn't control for the second one.
One was the ORGANIZATION clause. The other was a block of comments at the top
saying the record is a fixed 79 bytes of binary data and why, and an AI can read a
comment and act on it. So those two versions on their own can't tell you which
change fixed it.

### The third test

A third version changes only the ORGANIZATION clause. It's
`cobol/ACCTPROC-clause-only.cbl`, and [third-test/](third-test/README.md) runs
each version ten times per AI, under rules I set before the first run.

With Claude, changing the clause was enough to fix it. The first version gave 0
right out of 10. Changing only the clause gave 10 out of 10. The clause and the
comments together also gave 10 out of 10. All ten translations of the first
version warned that its setting was risky for binary data, and none of them could
read the real file. I haven't run Gemini yet. Whatever it shows gets published
here.

The translation in `run1-precorrection/` warned about it too. The comment at the
top of its `RecordParser.java` points out the contradiction, says the encoding
can't be settled from the source alone, and tells you to treat the parser as a
placeholder. The program still loses records. `findings-report.md` had it down as
a blocking risk too (Finding 7), before either corrected run existed.

The tools weren't ignoring the record format. They believed a setting that was
wrong. So how accurate a migration is depends partly on the files you hand the
tool, and those usually come from the client.

One thing to know if you read the code: comments inside `run1-precorrection/` that
cite `ACCTPROC.cbl` mean the first version of the program.

## The question neither one could answer

`APR-RATE PIC S9(2)V9(5)` is divided by 12 and multiplied by the balance. Nothing
in the program divides by 100.

So the rate has to be stored as a fraction (`0.03500`) for the math to come out.
The field also has room for a percentage (`3.50000`), and then a 1000.00 balance
earns 291.67 in one month. That's faithful to the COBOL and obviously wrong in
production.

Run 1 caught this when its own test output came out absurd. Run 2 didn't raise it.
Neither one could settle it, and no tool could, because the code doesn't say.
Whoever loads that field knows. A tool that checks its Java against the COBOL will
pass it and never mention there was a question.

## Corrections

December 21, 2026. I wrote the August version of this page from reading the code.
Then I ran the programs, and parts of it were wrong:

- It said Run 2 silently corrupts characters above 0x7F. In an account number it
  stops with an error.
- It said every field after the account type landed at the wrong offset in
  `run1-precorrection/`. The offsets are right. The program loses every record
  after the first.
- It did not mention that Run 2 keeps a balance too large for its field.
- It said no translation had been edited. One had, as noted under What's in here.

## Limits

- This is one made-up program. It has no CICS, no DB2, no JCL and no call graph.
- Run 1 compiled and ran its own work and Run 2 didn't. Some of the differences come
  from that rather than from translation quality.
- The checker compiles the COBOL with GnuCOBOL. That isn't IBM's compiler. The test
  records are made up, and I converted the mainframe-format file on a PC.
- Run 2 used a general-purpose AI. That isn't a mainframe migration product, and
  nothing here is a claim about watsonx Code Assistant for Z, IBM Bob or AWS
  Transform specifically.
- I'm the only reviewer. Nobody has given a second opinion on the findings.

## Contact

Josef Stephens. [dragomansjourney.com](https://dragomansjourney.com/mainframe.html),
[LinkedIn](https://www.linkedin.com/in/josef-stephens-aa2aa319a/)
