# Claim Records

Single clinical statements with their source, scope and review state, for tools that must use only clinician-reviewed content.

**All 10 pilot records are pending, so the trusted export is empty.** That is correct: no licensed clinician has reviewed them.

```sh
python tools/claims.py check                       # validate; CI runs this
python tools/claims.py export --jurisdiction UK    # reviewed, current claims as JSON Lines
```

## States
| State | Meaning | Exported |
|---|---|---|
| `pending` | Nobody has reviewed it | No |
| `reviewed` | Attested by a person in `reviewers.json`, and still current | Yes |
| `expired` | `review_due` has passed | No |
| `superseded` | Replaced by another claim, or the source page has changed since the review | No |

The tool works out `expired` and `superseded` on the day it runs, so a stored `reviewed` is never enough by itself. A changed `last_reviewed` date on the source page always needs a new review.

## Fields
| Field | Content |
|---|---|
| `id` | Stable; never reuse it for another claim |
| `claim`, `population`, `applicability`, `warnings` | One statement, who it is for, limits, and what must always be shown with it |
| `jurisdiction` | One or more of UK, US, EU, AU, PK, WHO |
| `source` | Page, exact section heading, the page's `last_reviewed` date, and one citation copied from that page |
| `risk` | `high`, `moderate` or `low`. Longest time to the next review: 180, 365 or 730 days (project policy) |
| `evidence_certainty`, `recommendation_strength` | Two separate judgements. Use `not-assessed` when unknown; never guess |
| `review_due`, `attestation` | `null` until reviewed |
| `reuse_rights` | What is known about reusing the text |

## Reviewing a claim
1. A maintainer checks the clinician's identity and registration, and adds them to `reviewers.json` with `id`, `name`, `profession` and `registration`. Get the person's consent: this file is public.
2. The clinician checks the claim against the current source, not only against the page.
3. In a pull request that the clinician approves, set `status` to `reviewed`, and add `review_due` and `attestation` (`reviewer_id`, `date`, `statement`).

An AI agent or a passing check must never add a reviewer or an attestation. The tool checks the format and the reviewer list. It cannot prove that a review took place.
