# Parallel-run review record

Copy into the approved project workspace. Keep completed records out of this repository.

| Baseline | Record before testing |
|---|---|
| Scope | Job and step, data window, in-scope outputs, side effects, exclusions |
| Versions | Reference and target build IDs, compiler options, job return codes, environment |
| Inputs | Approved snapshot identifiers, transfer mode, source count from an independent control |
| Mapping | Copybook revision, record format and length, code page, key uniqueness, scales, signs |
| Acceptance | Who requires order, exact bytes, or decoded equality? How are trailers reconciled? |
| Evidence | Checker commit, contract digest, run directory, command, reviewer, date and retention owner |

## Finding register

| ID | Observation | Impact to check | Evidence needed | Decision owner | Status |
|---|---|---|---|---|---|
| EX-01 (example) | APR divides by 12 without a percent conversion | Two implementations may agree while units are wrong | Producer specification and an approved worked example | Rate owner | Open |

For each issue record both row positions, field offsets, reproduction case,
observed and expected behavior, verified cause or hypothesis, corrective change,
and rerun result. Keep sensitive examples in the controlled environment.
Preserve prior findings when a fix lands.

## Disposition

- [ ] Both jobs completed on the same approved inputs and business date.
- [ ] Independent counts, control totals, rejects, trailers and downstream effects reviewed.
- [ ] Differences explained, retested or accepted by a named owner with a reason and expiry.
- [ ] A second operator reproduced the evidence using the recorded command and versions.
- [ ] Unknowns and exclusions are visible to the release owner.

Record the decision, owner, date, evidence version and conditions for reopening.
A passing comparison alone cannot authorize release.
