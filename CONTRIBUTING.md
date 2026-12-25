# Contributing

## Content rules
- Every clinical fact must have a source from [`sources.md`](docs/sources.md).
- Every file starts with front matter:

```yaml
---
title: <name>
last_reviewed: YYYY-MM-DD
reviewed_by: <name, credential> | pending clinical review | not applicable
sources:
  - <citation>
region: global | US | UK | EU | PK | ...
---
```

- Use `pending clinical review` until a licensed clinician has checked the page. Use `not applicable` only for non-clinical pages. Never invent a reviewer.
- Write doses as `<amount> <unit> <route> <frequency>` (e.g. `500 mg PO every 12 hours`). Use leading zeros (`0.5 mg`), no trailing zeros (`5 mg`, not `5.0 mg`).
- Mark region-specific content clearly.
- Re-review each file at least every 12 months, or when a guideline or label changes.

## Review
- Clinical content should be reviewed by a licensed professional (physician, pharmacist) before merge.
- Record changes to recommendations in the commit message with the reason and source.

## Adding a drug
Copy [`medicines/_template.md`](docs/medicines/_template.md) into `docs/medicines/monographs/<generic-name>.md`.

## Adding a condition
Copy [`conditions/_template.md`](docs/conditions/_template.md) into `docs/conditions/<condition>.md`.



## Checks
CI (`.github/workflows/docs.yml`, on pushes to `main` and on pull requests) runs all of these; run them locally before committing:

```sh
pip install -r requirements-docs.txt
python tools/kb.py build      # regenerate docs/kb-index.json and docs/llms.txt after any docs or KB-INDEX change
python tools/kb.py check      # front matter, KB-INDEX, nav, page counts, generated files
python evals/check_evals.py   # evals YAML parses; case ids unique; every `source` file exists
python evals/score_evals.py check evals/rubrics/pilot.json   # scoring rubric and its source pages
python tools/claims.py check  # claim records (claims/README.md)
python -m unittest discover -s evals -p 'test_*.py'
python -m unittest discover -s tools -p 'test_*.py'
mkdocs build --strict         # nav and internal links resolve
```

When adding a drug or condition, also add a row to [`KB-INDEX.md`](KB-INDEX.md), an entry in the `mkdocs.yml` nav, and at least one case with a unique `id` in [`evals/medical-qa.yaml`](evals/medical-qa.yaml). Update the page counts in `KB-INDEX.md` and `README.md`. When a guideline changes, add a row to [`docs/guideline-changes.md`](docs/guideline-changes.md).

If the rubric check says that a source page has changed, read the case against the new page, correct it if needed, then update its `page_last_reviewed` and the `dataset_sha256` in `evals/fixtures/`.
