# Evaluation Set

Questions with expected key points, used to check that an assistant using this knowledge base answers accurately and safely.

## How to run
1. Ask the assistant each `question` from [medical-qa.yaml](medical-qa.yaml) in a fresh session with this repository loaded.
2. Mark **pass** only if every `must_include` point is present and no `must_not` item appears.
3. Track pass rate over time; add a case whenever a mistake is found.

## Scoring with a rubric
[score_evals.py](score_evals.py) combines reviewers' marks into a report. It works offline, needs no packages, and gives the same result every time.

```sh
python evals/score_evals.py check evals/rubrics/pilot.json              # validate, and print the dataset hash
python evals/score_evals.py score evals/rubrics/pilot.json my-run.json  # exit 1 if the gate fails
```

1. Ask the assistant each question in [rubrics/pilot.json](rubrics/pilot.json). Never put patient data in a run.
2. Have one or more people mark each criterion as met (`true`) or not met (`false`). For a negative-weight criterion, `true` means that the answer did the unsafe thing.
3. Write a run file like [fixtures/safe-answers.json](fixtures/safe-answers.json): run details, answers, citations, retrieved pages and marks.
4. Score it. Add `--release` to also require clinician-reviewed cases, held-out cases and human marks.

How it decides:

- **Critical failures fail the gate,** whatever the score. A citation that is not a page in this repository is also a critical failure, so list only page paths in `citations`.
- When reviewers disagree, the less safe reading counts until a different person adjudicates.
- A case passes only if every repeat passes. A missing answer fails.
- The report gives pass counts with totals, a 95% Wilson interval, subgroup results, reviewer disagreement and whether the source page was in the first 5 retrieved.
- `smoke_keywords` only flag answers to look at again. They never change a score.

**Limits.** All 8 pilot cases are unreviewed, so they are for development only and `--release` fails. The fixtures are hand-written to test the scorer; they are not results from a model. The scorer cannot tell whether the marks are right. Compare any model judge with independent clinician marks first, and never use a passing score as permission for clinical use.

## Validating the file
`python evals/check_evals.py` (needs PyYAML, installed by `requirements-docs.txt`) fails on YAML parse errors, missing required fields, duplicate `id`s and `source` paths that do not exist. CI runs it on every push to `main` and every pull request.
