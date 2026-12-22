# Bring one batch job to a migration review

For engineering leads and delivery partners who need to explain a discrepancy
before cutover. Start with a job that writes a file another system consumes.
A useful first question is “Could this batch balance while posting to the wrong accounts?”

[Request a briefing with Josef Stephens](https://dragomansjourney.com/briefing.html#ask=briefing)
· [Services and pricing](https://dragomansjourney.com/mainframe.html)
· [Sample finding](case-study.md)

## What to bring to the conversation

Send a short description only. Please leave source, records, production names,
screenshots, credentials and logs out of GitHub, email and public forms.

> We are moving a [batch function] from [runtime] to [target].
> The output is [fixed records / report / other]. Both runs are [available / planned].
> Our release decision is [date or milestone]. The team needs to resolve [one question].
> The owner of the acceptance rule is [role]. The review must run in [environment].

## The Survey

**From $8,000 · three weeks · one agreed group of related programs.**
The fee counts toward the Checker under the [published offer](https://dragomansjourney.com/mainframe.html).
Scope, data handling and access are agreed before work starts.

| Stage | Work | Evidence the team receives |
|---|---|---|
| Week 1 | Trace a representative job from input through output. Compare code, copybooks, job settings and permitted examples. | A map of record boundaries, encodings, keys, sign conventions, scales and downstream consumers. |
| Week 2 | Resolve contradictions where evidence permits. Identify tests that distinguish competing explanations. | A register of discrepancies and unknowns, each with the evidence, likely consequence and owner needed to settle it. |
| Week 3 | Review the acceptance rules with engineering and business owners. | A scoped replay plan, remaining risks and fixed quote for a reusable Checker. |

**Decision after the Survey:** proceed with a defined comparison, collect missing
evidence, or stop. If the layout, semantics or reference output cannot be established,
that uncertainty belongs in the deliverable.

The **Checker starts at $15,000**. The tailored work covers agreed run adapters,
test cases, diagnosis and rerun instructions your team keeps. The open-source
comparator can be used independently under the [MIT license](../LICENSE).
It does not operate a host environment, approve a release or certify a system.

## Example of a decision the tool cannot make

The field `APR-RATE` fits both `0.03500` and `3.50000`. Both runtimes can agree
on the wrong interpretation. Before signing off, identify the upstream producer,
obtain an approved example with known units and expected accrual, and record who
confirmed it. [See the evidence template](review-record.md).
