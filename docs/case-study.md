# The trailer agreed. 5,008 balances differed.

**Synthetic parallel run · ACCTPROC · COBOL to Java · December 2026**

A migration team checks the exit status, row count and control trailer. All three
agree. Should it accept the batch?

| Check | Java with IBM037 configured | After one field decoder change |
|---|---:|---:|
| Successful process exit | Yes | Yes |
| Detail records paired by account | 10,000 | 10,000 |
| Processed and overdrawn counts match the reference | Yes | Yes |
| Wrong account types | 10,000 | 0 |
| Different balances | 5,008 | 0 |
| Sum of candidate balances minus reference | −113,102,461.94 | 0.00 |
| Decision for the mapped detail records | **REVIEW** | **MATCH** |

These are generated balances in arbitrary units. No customer lost money.
[Inspect the successful run](https://github.com/stephensjosef-cloud/cobol-behavioral-equivalence/actions/runs/50995037000)
or [read the original experiment](../checker/REPORT.md).

## Follow the discrepancy to one byte

1. **Symptom.** Deposits retain their starting balance. Loans already pay no interest.
   Both types print incorrectly. That points to the type field before the rounding logic.
2. **Mechanism.** At zero-based offset 40, a deposit is `44` in ASCII and `C4` in
   CP037 (hex). [AccountRecord.java](../run1/AccountRecord.java) casts the raw
   byte to a character. Setting the codec to IBM037 leaves this cast untouched.
   The test for `'D'` fails, so the program skips accrual.
3. **Intervention.** In a temporary copy, route that single byte through
   `CobolCodec.getAlphanumeric(image, OFF_TYPE_CODE, 1).charAt(0)`. Hold the
   inputs, runtime and IBM037 setting constant.
4. **Retest.** Join every detail record by account, compare each mapped field,
   check positions and verify the control trailer separately. After the change,
   every decoded detail line also matches including spaces. Raw files still
   differ because the encodings differ.

## Reproduce both decisions

From the repository root with the [checker prerequisites](../checker/README.md) installed, run

```sh
python3 checker/repair.py --out evidence-repair
```

Open `evidence-repair/before/report.html` and `evidence-repair/after/report.html`.
The [experiment](../checker/repair.py) fails if the expected defect disappears,
the trailer changes or the proposed repair fails. It leaves the published Java intact.

## Scope of the result

GnuCOBOL reads the ordinary synthetic file. Java reads a copy with the number,
holder, type and date converted to CP037. The packed numbers, binary fields and
mixed detail area stay unchanged. The reference is a PC run, with no IBM host
validation. The result covers this workload and these fields only. For a real
release, obtain the actual host output, confirm the transfer mode, and ask
downstream owners whether decoded values or exact bytes govern acceptance.

**Have a parallel run that needs a decision?** [Scope a one-job review](survey.md)
with a description of the output and the sign-off question. Keep data private.
