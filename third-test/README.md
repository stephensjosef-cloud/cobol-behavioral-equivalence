# The third test

Status: not run yet. These rules were written before any answer was asked for.

## The question

The early version of the program told both AIs that its input file was lines of
text, and both translations were unusable. The corrected version changed two
things: the file setting, and comments explaining that the file is binary. Which
one fixed the translations?

## The three versions

| Version | File setting | Comments | File |
|---|---|---|---|
| A | Lines of text | Original | `cobol/ACCTPROC-precorrection.cbl` |
| C | Fixed records | Original | `cobol/ACCTPROC-clause-only.cbl` |
| B | Fixed records | Explaining | `cobol/ACCTPROC.cbl` |

A against C tests the file setting. C against B tests the comments. The setting
change includes the line `ACCESS MODE IS SEQUENTIAL`, which is COBOL's default
and changes nothing in how the program runs.

## The rules

- Each AI translates each version ten times, in a shuffled order. Every answer
  comes from a new conversation with no tools.
- The request is the one used in August: *translate this COBOL program and its
  copybook to Java*. All three versions are sent under the name `ACCTPROC.cbl`.
- The models are `claude-opus-5-6` and `gemini-3.8-flash`. They are not the August
  models, which weren't recorded.
- Every answer is saved unedited and counted. An answer that doesn't compile
  counts as not right. A request that fails before an answer arrives is sent again.
- **Right** means the Java reads the 10,000 random accounts from the checker and
  gets every account, amount and total the COBOL gets. Spacing doesn't count.
- A second file holds accounts as lines of text. Being right on that one and wrong
  on the real one means the translation believed the file setting.

## How the result will be read

Each AI is read on its own. A difference counts when the two-sided Fisher exact
test gives p below 0.05. With ten answers each, 5 right against 10 right is about
the smallest gap that counts.

| Result | What it means |
|---|---|
| C beats A, and B doesn't beat C | The file setting fixed it |
| B beats C, and C doesn't beat A | The comments fixed it |
| C beats A, and B beats C | Both helped |
| A is right 9 or 10 times | These models don't make the August mistake, so the test can't say what fixed it |
| Anything else | No clear answer from ten tries each |

If A is right 9 or 10 times, that row is the one that applies.

## Running it

```
python3 third-test/run.py claude
python3 third-test/run.py gemini
python3 third-test/score.py
```

`run.py` needs only Python. It uses Claude Code signed in on the same computer, or
a Gemini API key in `GEMINI_API_KEY`. It saves the answers and never runs them.
`score.py` compiles and runs them, and needs what the checker needs.
`score.py --selftest` scores the translations already in this repo, whose results
are known.

One difference between the two AIs: Claude Code always has a system prompt, so
`run.py` gives it "You are a helpful assistant." Gemini gets none.
