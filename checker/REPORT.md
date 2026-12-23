# What the checker found

Written by `python3 checker/check.py`. Do not edit it by hand.

Each program read the same file, and its report was compared with the one the
original COBOL wrote.

- **same bytes**: the two reports are identical.
- **layout differs**: every account number, type, amount and total is the same, and the
  spacing or zero padding is not.
- **values differ**: an account, an amount or a total is different or missing.
- **stops early**: the translation stopped with an error on a file the COBOL finished.

The checker sees only the report file. A mistake that never reaches that file, such as
run2's extra year-to-date total, shows up here only when it also breaks something else.

## Labeled records

| Test | What it covers | run1 | run2 |
| --- | --- | --- | --- |
| `deposit` | An ordinary deposit account | same bytes | layout differs |
| `loan` | A loan, which earns no interest | same bytes | layout differs |
| `overdrawn` | A deposit account below zero | same bytes | layout differs |
| `half-cent-up` | Interest of exactly half a cent | same bytes | layout differs |
| `half-cent-down` | Interest of exactly minus half a cent | same bytes | layout differs |
| `rate-order` | A cent changes if the monthly rate is not rounded first | same bytes | layout differs |
| `zero` | A zero balance | same bytes | layout differs |
| `negative-zero` | Zero stored with a minus sign | same bytes | layout differs |
| `small-negative` | Minus five cents at a zero rate | same bytes | layout differs |
| `largest-balance` | The largest balance the field holds, at a zero rate | same bytes | layout differs |
| `overflow` | Interest pushes the balance past the size of its field | same bytes | **values differ** |
| `rate-as-percent` | The same 3.5% rate stored as 3.50000 | same bytes | layout differs |
| `newline-byte` | Ten overdraft days, stored as the bytes 00 0A, and 0A is a line feed | same bytes | layout differs |
| `return-byte` | An overdrawn balance ending in the byte 0D, a carriage return | same bytes | layout differs |
| `short-number` | An account number padded with spaces | same bytes | layout differs |
| `accent-in-name` | A byte above 0x7F in the holder name | same bytes | layout differs |
| `accent-in-number` | A byte above 0x7F in the account number | same bytes | **stops early** |
| `unknown-type` | A type code the program does not name | same bytes | **stops early** |
| `ytd-large` | A different year-to-date total, which the program never reads | same bytes | layout differs |
| `ytd-text` | Text in the year-to-date field | same bytes | **stops early** |
| `ytd-spaces` | Spaces in the year-to-date field | same bytes | layout differs |
| `blank-balance` | Spaces in the balance field | same bytes | layout differs |
| `cut-off-file` | The last record stops halfway | **stops early** | **values differ** |
| `empty-file` | No records at all | same bytes | layout differs |

## 10,000 random accounts

Ordinary deposits and loans, made from a fixed seed. The fields the COBOL never reads vary
too, so a translation that uses one shows up here. The last line of a report is its totals
line.

| Program | Lines written | Lines with the same bytes | Lines with the same values |
| --- | --- | --- | --- |
| COBOL | 10,001 | | |
| run1 | 10,001 | 10,001 | 10,001 |
| run2 | 10,001 | 0 | 10,001 |

## The same accounts in mainframe format

A mainframe stores text in EBCDIC, where the `D` that marks a deposit is a different byte.
This is the same file with its text fields converted to EBCDIC (code page 037). The packed
and binary numbers are unchanged.

The COBOL row is GnuCOBOL reading the ordinary file, because the COBOL compiled on a PC looks
for an ordinary `D` too. No IBM mainframe has confirmed this result.

| Program | File | Accounts reported | Deposits paid interest | Total interest | How it ended |
| --- | --- | --- | --- | --- | --- |
| COBOL | ordinary | 10,000 | 5,008 of 5,008 | 113,102,461.94 | no error |
| run1 | mainframe | 10,000 | 0 of 5,008 | 0.00 | no error |
| run1, with its `ENCODING` set to IBM037 | mainframe | 10,000 | 0 of 5,008 | 0.00 | no error |
| run1, with that and one more line changed | mainframe | 10,000 | 5,008 of 5,008 | 113,102,461.94 | no error |
| run2 | mainframe | 0 |  |  | stopped: IllegalArgumentException |

The one more line is in `AccountRecord.java`, where the type byte is read. With that byte
read through `ENCODING` too, 10,001 of the COBOL's 10,001 report lines match, spaces
included. Both edits are made in a copy. `run1/` is unchanged.

## 100,000 accounts

The COBOL counts accounts in five digits, so its count rolls over to zero here.

| Program | Totals line |
| --- | --- |
| COBOL | `PROCESSED=00000  OVERDRAWN=00000` |
| run1 | `PROCESSED=00000  OVERDRAWN=00000` |
| run2 | `PROCESSED=100000 OVERDRAWN=0` |

## run1-precorrection

This translation was made from a program that described the input as lines of text. The
real file has no line breaks.

| Input | Accounts in the file | Accounts reported | How it ended |
| --- | --- | --- | --- |
| One account | 1 | 1 | no error |
| Three accounts | 3 | 1 | no error |
| Three accounts, a line feed after each | 3 | 3 | no error |
| The same, with ten overdraft days on the second | 3 | 0 | stopped: ArrayIndexOutOfBoundsException |
| The random accounts | 10,000 | 0 | stopped: MalformedInputException |

## Reports that differ in more than layout

### overflow

Interest pushes the balance past the size of its field.

```text
COBOL
    FIRST00001  D  BAL=      1002.92
    D000000001  D  BAL=   2916699.99
    LAST000001  D  BAL=      1002.92
    PROCESSED=00003  OVERDRAWN=00000
run1
    FIRST00001  D  BAL=      1002.92
    D000000001  D  BAL=   2916699.99
    LAST000001  D  BAL=      1002.92
    PROCESSED=00003  OVERDRAWN=00000
run2 (first differing byte: 19)
    FIRST00001  D  BAL=1002.92
    D000000001  D  BAL=1002916699.99
    LAST000001  D  BAL=1002.92
    PROCESSED=3 OVERDRAWN=0
```

### accent-in-number

A byte above 0x7F in the account number.

```text
COBOL
    FIRST00001  D  BAL=      1002.92
    D00é000009  D  BAL=      1002.92
    LAST000001  D  BAL=      1002.92
    PROCESSED=00003  OVERDRAWN=00000
run1
    FIRST00001  D  BAL=      1002.92
    D00é000009  D  BAL=      1002.92
    LAST000001  D  BAL=      1002.92
    PROCESSED=00003  OVERDRAWN=00000
run2 (first differing byte: 19)
    FIRST00001  D  BAL=1002.92
    D00
    [stopped: UnmappableCharacterException]
```

### unknown-type

A type code the program does not name.

```text
COBOL
    FIRST00001  D  BAL=      1002.92
    X000000001  X  BAL=      1000.00
    LAST000001  D  BAL=      1002.92
    PROCESSED=00003  OVERDRAWN=00000
run1
    FIRST00001  D  BAL=      1002.92
    X000000001  X  BAL=      1000.00
    LAST000001  D  BAL=      1002.92
    PROCESSED=00003  OVERDRAWN=00000
run2 (first differing byte: 19)
    FIRST00001  D  BAL=1002.92
    [stopped: IllegalArgumentException]
```

### ytd-text

Text in the year-to-date field.

```text
COBOL
    FIRST00001  D  BAL=      1002.92
    D000000001  D  BAL=      1002.92
    LAST000001  D  BAL=      1002.92
    PROCESSED=00003  OVERDRAWN=00000
run1
    FIRST00001  D  BAL=      1002.92
    D000000001  D  BAL=      1002.92
    LAST000001  D  BAL=      1002.92
    PROCESSED=00003  OVERDRAWN=00000
run2 (first differing byte: 19)
    FIRST00001  D  BAL=1002.92
    [stopped: IllegalArgumentException]
```

### cut-off-file

The last record stops halfway.

```text
COBOL
    FIRST00001  D  BAL=      1002.92
    D000000001  D  BAL=      1002.92
    LAST000001  D  BAL=      1005.85
    PROCESSED=00003  OVERDRAWN=00000
run1 (first differing byte: 66)
    FIRST00001  D  BAL=      1002.92
    D000000001  D  BAL=      1002.92
    [stopped: EOFException]
run2 (first differing byte: 19)
    FIRST00001  D  BAL=1002.92
    D000000001  D  BAL=1002.92
    PROCESSED=2 OVERDRAWN=0
```
