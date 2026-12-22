# Compare fixed-record extracts offline

Python 3.8+ standard library. Run from the repository root. No account, network,
database, Java or COBOL compiler required for this module. Use approved,
immutable files and a fresh output directory on a controlled machine.

## Rehearse with synthetic data

```sh
python3 -m reconcile demo --out evidence-demo
python3 -m reconcile compare examples/settlement.json evidence-demo/legacy.dat evidence-demo/repaired.dat --out evidence-repeat --verify-against evidence-demo/after
```

The demo generates a CP037 file with packed amounts and binary day counts,
an ASCII replacement with fields in a different order, and a corrected file.
Both initial totals equal 1,200.00. Row 2 is high by 125.00 and row 4 is low by
125.00. The absolute difference is 250.00. The demo exits 0 only if the first run
requires review and the second matches.

## Run a comparison

```sh
python3 -m reconcile compare examples/settlement.json evidence-demo/legacy.dat evidence-demo/candidate.dat --out evidence-review --expect-rows 4
```

This example deliberately returns **1**. For your run, substitute an approved
contract, two different file paths and the independent expected record count.
On Windows use `py -3` in place of `python3`.

| compare exit | Meaning | Next step |
|---|---|---|
| 0 · MATCH | Keys, mapped values, positions and requested controls agree | Check unmapped business behavior and upstream assumptions |
| 1 · REVIEW | One or more checks differ | Inspect reasons, counts and affected rows |
| 2 · INVALID | Unusable input, I/O failure, invalid configuration or failed replay | Correct the cause and use a fresh directory |

Treat any other termination or an `INCOMPLETE` marker as **no decision**.
Never reuse a prior report after a failed invocation. Check exit status before
reading any output.

- `--expect-rows N` checks each side against the same positive independent count.
  Without it, identical omissions may pass. An equal count cannot detect every substitution.
- `--require-bytes` additionally requires equal SHA-256 file digests. Set this
  when the output must stay byte-identical. The default allows representation
  changes such as CP037 to ASCII and packed to printed decimals.
- `--verify-against DIR` recomputes the comparison and requires all three output
  files to match the prior run. Keep the same code, layout bytes, flags and inputs.
  A reproduced REVIEW still exits 1. Keep original evidence under independent
  controls. Hashes do not establish who produced the files.

## Specify the layouts

Copy [settlement.json](../examples/settlement.json). Use version 1 and a nonempty
list of unique key fields. Each side declares a record length in bytes (1 to
1,048,576), a single-byte encoding (`ascii`, `latin-1`, `cp037`, `cp500`) and a list
of named fields **in physical order**. Widths must cover the record exactly.
Name every field including filler. Both sides need the same names, families and
numeric scales. Each numeric field needs an explicit scale. No implicit rounding.

| Type | Rule |
|---|---|
| text | Decode exactly, including spaces. Use for identifiers with leading zeros. |
| bytes | Compare opaque bytes directly. Useful for filler or an uninterpreted overlay. |
| packed | COMP-3 with 1–31 declared `digits`, zero leading pad for even digits, signs C/F positive or D negative. Other signs are rejected under this conservative profile. |
| binary | Signed big-endian two’s complement, 2, 4 or 8 bytes. |
| display | Unsigned digit characters, implied decimal point. |
| decimal | Optional leading sign, digits, literal point if scaled, exact fractional width and optional outer spaces. |

The four numeric types interoperate using integer units. Signed zero compares
as zero. Use strict mode when storage differences matter. Blank text keys,
duplicate keys, empty extracts, malformed numbers and partial final records
invalidate the run. A key change appears as missing plus extra. A shifted record
has a different one-based position, which can result from an earlier deletion.

## Read and protect the results

- `report.html` is a printable offline summary. `report.json` holds the decision,
  per-field counts, numeric controls, offsets, widths, settings and fingerprints.
- `findings.jsonl` contains every changed, shifted, missing and extra record event
  with positions and changed field names. Count and digest failures appear in
  report reasons. Locate a field at `(row - 1) * record_length + offset` bytes.
- Sums cover each whole file. Net and absolute deltas cover paired records only.
  Numeric keys are excluded. Confirm units before interpreting any aggregate.
- The reports omit raw keys, row values and file paths. Aggregates, positions,
  layout names and fingerprints can still disclose information. Store all
  evidence privately. Use synthetic files only on public CI.

## Boundaries

One flat record type per file, no separators, headers, trailers, RDWs or block
framing. Split and verify controls separately. No automatic copybook parsing,
variable records, overpunch, multi-layout dispatch, DB2 or CICS replay. A wrong
mapping or code page can decode successfully. Confirm using known examples.
The join retains legacy values and candidate keys in memory. Size a representative
sample before a full batch. It compares supplied extracts and cannot tell whether
a job ran successfully or shared the same inputs. Use the
[review record](../docs/review-record.md) for those decisions.

Run `python3 -m unittest discover -s tests -v` for the regression suite.
[Replay the actual COBOL/Java experiment](../docs/case-study.md) for a separate
test with compiled programs.
