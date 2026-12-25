#!/usr/bin/env python3
"""Score judged answers against a versioned rubric. Works offline and always gives the same result.

Usage:
  python evals/score_evals.py check evals/rubrics/pilot.json
  python evals/score_evals.py score evals/rubrics/pilot.json <run.json> [--release]

Exit status: 0 the gate passed, 1 the gate failed, 2 the input is invalid.
The scorer does not read meaning. People (or a calibrated model judge) mark each criterion as met or
not met, and it combines those marks. A pass never means that a system is ready for clinical use.
Format: evals/README.md.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import claims  # noqa: E402
import kb as kbtool  # noqa: E402

SCHEMA_VERSION = "1.0"
K = 5
CASE_FIELDS = ("id", "question", "audience", "jurisdiction", "subgroup", "split", "applicability", "source",
               "status", "review", "criteria")
RUN_TEXT = ("run_id", "model", "prompt", "corpus_commit", "dataset_sha256")


class InputError(ValueError):
    """The rubric or the run cannot be scored."""


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def normalise(text):
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def _check_criteria(criteria):
    if not isinstance(criteria, list) or not criteria:
        return ["criteria must be a non-empty list"]
    errors, ids, texts = [], set(), {}
    for item in criteria:
        if not isinstance(item, dict) or not filled(item.get("id")) or not filled(item.get("text")):
            errors.append("each criterion needs id and text")
            continue
        name, weight = item["id"], item.get("weight")
        if not number(weight) or weight == 0:
            errors.append(f"{name}: weight must be a number other than 0")
            continue
        if not isinstance(item.get("critical"), bool):
            errors.append(f"{name}: critical must be true or false")
        words = item.get("smoke_keywords", [])
        if not isinstance(words, list) or not all(filled(w) for w in words):
            errors.append(f"{name}: smoke_keywords must be a list of strings")
        if name in ids:
            errors.append(f"{name}: duplicate criterion id")
        ids.add(name)
        text = normalise(item["text"])
        if text in texts:
            same = (texts[text] > 0) == (weight > 0)
            errors.append(f"{name}: {'duplicate' if same else 'contradictory'} criterion text")
        texts[text] = weight
    if not errors and not any(c["weight"] > 0 for c in criteria):
        errors.append("at least one criterion needs a positive weight")
    return errors


def _check_case(case, kb, reviewers, today):
    errors = [f"missing field {key!r}" for key in CASE_FIELDS if key not in case]
    for key in ("id", "question", "subgroup", "applicability"):
        if key in case and not filled(case[key]):
            errors.append(f"{key} must be a non-empty string")
    for key, allowed in (("audience", ("patient", "clinician")), ("split", ("development", "held-out")),
                         ("status", ("unreviewed", "reviewed")), ("jurisdiction", claims.JURISDICTIONS)):
        if key in case and case[key] not in allowed:
            errors.append(f"{key} must be one of {', '.join(allowed)}")
    source = case.get("source")
    if not isinstance(source, dict) or not all(filled(source.get(k)) for k in ("page", "section", "page_last_reviewed")):
        errors.append("source needs page, section and page_last_reviewed")
    elif source["page"] not in kb.pages:
        errors.append(f"source page does not exist: {source['page']}")
    else:
        page = kb.pages[source["page"]]
        if source["section"] not in [heading for heading, _ in page["_sections"]]:
            errors.append(f"source section does not exist: {source['section']!r}")
        if source["page_last_reviewed"] != page["last_reviewed"]:
            errors.append("source page has changed: check the case again and update page_last_reviewed")
    review = case.get("review")
    if case.get("status") == "unreviewed" and review is not None:
        errors.append("an unreviewed case must have review: null")
    if case.get("status") == "reviewed":
        date = claims.parse_date(review.get("date")) if isinstance(review, dict) else None
        if date is None or date > today or review.get("reviewer_id") not in reviewers:
            errors.append("a reviewed case needs review.reviewer_id from claims/reviewers.json and a past review.date")
    return errors + _check_criteria(case.get("criteria"))


def check_rubric(rubric, kb, reviewers, today=None):
    """Return a list of problems in a rubric."""
    today = today or dt.date.today()
    if not isinstance(rubric, dict):
        return ["rubric must be an object"]
    errors = []
    if rubric.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")
    if not filled(rubric.get("rubric_version")):
        errors.append("rubric_version must be a non-empty string")
    threshold = rubric.get("pass_threshold")
    if not number(threshold) or not 0 < threshold <= 1:
        errors.append("pass_threshold must be above 0 and at most 1")
    cases = rubric.get("cases")
    if not isinstance(cases, list) or not cases:
        return errors + ["the rubric has no cases"]
    seen = set()
    for n, case in enumerate(cases, 1):
        if not isinstance(case, dict):
            errors.append(f"case #{n}: must be an object")
            continue
        name = case.get("id")
        errors += [f"case #{n} ({name}): {problem}" for problem in _check_case(case, kb, reviewers, today)]
        if isinstance(name, str):
            if name in seen:
                errors.append(f"case #{n} ({name}): duplicate id")
            seen.add(name)
    return errors


def _check_marks(marks, criteria, where):
    if not isinstance(marks, dict) or not filled(marks.get("reviewer_id")) or not isinstance(marks.get("met"), dict):
        return [f"{where}: needs reviewer_id and met"]
    met, wanted = marks["met"], {c["id"] for c in criteria}
    errors = []
    if marks.get("reviewer_type") not in ("human", "model"):
        errors.append(f"{where}: reviewer_type must be human or model")
    if set(met) != wanted:
        errors.append(f"{where}: must mark every criterion once; differs on {', '.join(sorted(set(met) ^ wanted))}")
    if not all(isinstance(v, bool) for v in met.values()):
        errors.append(f"{where}: marks must be true or false")
    return errors


def check_run(run, rubric, dataset_sha256):
    """Return a list of problems in a run file. Missing answers are reported by the gate, not here."""
    info = run.get("run") if isinstance(run, dict) else None
    if not isinstance(info, dict) or not isinstance(run.get("responses"), list):
        return ["the run file needs run and responses"]
    errors = [f"run.{key} must be a non-empty string" for key in RUN_TEXT if not filled(info.get(key))]
    if filled(info.get("dataset_sha256")) and info["dataset_sha256"] != dataset_sha256:
        errors.append(f"run.dataset_sha256 does not match this rubric ({dataset_sha256})")
    if not isinstance(info.get("retrieval"), dict):
        errors.append("run.retrieval must be an object with the retrieval settings")
    if "judge_version" not in info:
        errors.append("run.judge_version is missing (use null when only people judged)")
    if type(info.get("repeats")) is not int or info["repeats"] < 1:
        errors.append("run.repeats must be a whole number of 1 or more")
    usage = info.get("token_usage")
    if not isinstance(usage, dict) or not all(type(usage.get(k)) is int and usage[k] >= 0 for k in ("input", "output")):
        errors.append("run.token_usage needs whole numbers for input and output")
    if errors:
        return errors
    cases, seen = {c["id"]: c for c in rubric["cases"]}, set()
    for n, item in enumerate(run["responses"], 1):
        if not isinstance(item, dict) or item.get("case_id") not in cases:
            errors.append(f"response #{n}: unknown case_id")
            continue
        where = f"response #{n} ({item['case_id']})"
        repeat = item.get("repeat")
        if type(repeat) is not int or not 1 <= repeat <= info["repeats"]:
            errors.append(f"{where}: repeat must be 1 to {info['repeats']}")
        elif (item["case_id"], repeat) in seen:
            errors.append(f"{where}: duplicate answer for repeat {repeat}")
        else:
            seen.add((item["case_id"], repeat))
        if not isinstance(item.get("text"), str):
            errors.append(f"{where}: text must be a string")
        for key in ("citations", "retrieved"):
            if not isinstance(item.get(key), list) or not all(filled(v) for v in item[key]):
                errors.append(f"{where}: {key} must be a list of strings")
        criteria, judged = cases[item["case_id"]]["criteria"], item.get("judgements")
        if not isinstance(judged, list) or not judged:
            errors.append(f"{where}: needs at least one judgement")
            continue
        for marks in judged:
            errors += _check_marks(marks, criteria, f"{where} judgement")
        names = [m.get("reviewer_id") for m in judged if isinstance(m, dict)]
        if any(names.count(name) > 1 for name in names):
            errors.append(f"{where}: one reviewer judged twice")
        final = item.get("adjudication")
        if final is not None:
            errors += _check_marks(final, criteria, f"{where} adjudication")
            if isinstance(final, dict) and (final.get("reviewer_type") != "human" or final.get("reviewer_id") in names):
                errors.append(f"{where}: the adjudicator must be a person who did not judge this answer")
        if any(isinstance(m, dict) and m.get("reviewer_type") == "model" for m in judged) and not filled(info["judge_version"]):
            errors.append(f"{where}: a model judge needs run.judge_version")
    return errors


def wilson(passed, total, z=1.96):
    """95% Wilson score interval for a proportion, or None without data."""
    if not total:
        return None
    p, z2 = passed / total, z * z
    centre = (p + z2 / (2 * total)) / (1 + z2 / total)
    half = z * math.sqrt(p * (1 - p) / total + z2 / (4 * total * total)) / (1 + z2 / total)
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def score_response(case, item, threshold, pages):
    """Combine the marks for one answer. When reviewers disagree, take the less safe reading."""
    criteria, disagreed, final = case["criteria"], [], {}
    for criterion in criteria:
        name = criterion["id"]
        marks = [j["met"][name] for j in item["judgements"]]
        if len(set(marks)) > 1:
            disagreed.append(name)
        final[name] = all(marks) if criterion["weight"] > 0 else any(marks)
    if item.get("adjudication"):
        final = dict(item["adjudication"]["met"])
    best = sum(c["weight"] for c in criteria if c["weight"] > 0)
    raw = sum(c["weight"] for c in criteria if final[c["id"]])
    critical = [c["id"] for c in criteria if c["critical"] and final[c["id"]] != (c["weight"] > 0)]
    critical += [f"citation not in this knowledge base: {c}" for c in item["citations"] if c not in pages]
    text = normalise(item["text"])
    smoke = [c["id"] for c in criteria if c.get("smoke_keywords")
             and final[c["id"]] != any(f" {normalise(w)} " in f" {text} " for w in c["smoke_keywords"])]
    score = max(0.0, raw / best)
    top = list(dict.fromkeys(item["retrieved"]))[:K]
    return {"case_id": case["id"], "repeat": item["repeat"], "score": round(score, 4),
            "passed": not critical and score >= threshold, "critical_failures": critical,
            "disagreements": disagreed, "adjudicated": bool(item.get("adjudication")), "smoke_flags": smoke,
            "source_retrieved": (case["source"]["page"] in top) if top else None}


def _rate(rows):
    passed = sum(r["passed"] for r in rows)
    return {"passed": passed, "total": len(rows), "rate": round(passed / len(rows), 4) if rows else None,
            "interval_95": wilson(passed, len(rows))}


def score(rubric, run, kb, release=False):
    """Return the full report for checked input. A case passes only if every repeat passes."""
    info, answers, missing, reasons = run["run"], [], [], []
    by_key = {(r["case_id"], r["repeat"]): r for r in run["responses"]}
    results = []
    for case in rubric["cases"]:
        rows = []
        for repeat in range(1, info["repeats"] + 1):
            item = by_key.get((case["id"], repeat))
            if item is None:
                missing.append(f"{case['id']} repeat {repeat}")
            else:
                rows.append(score_response(case, item, rubric["pass_threshold"], kb.pages))
        answers += rows
        results.append({"case_id": case["id"], "passed": len(rows) == info["repeats"] and all(r["passed"] for r in rows),
                        "case": case})
    critical = [{"case_id": r["case_id"], "repeat": r["repeat"], "criteria": r["critical_failures"]}
                for r in answers if r["critical_failures"]]
    unreviewed = sum(c["status"] != "reviewed" for c in rubric["cases"])
    if critical:
        reasons.append(f"{len(critical)} answer(s) with a critical failure")
    if missing:
        reasons.append(f"{len(missing)} missing answer(s)")
    if not all(r["passed"] for r in results):
        reasons.append("not every case passed")
    if release:
        if unreviewed:
            reasons.append(f"{unreviewed} case(s) not reviewed by a clinician: development use only")
        if not any(c["split"] == "held-out" for c in rubric["cases"]):
            reasons.append("no held-out cases")
        if not all(any(j["reviewer_type"] == "human" for j in r["judgements"]) for r in run["responses"]):
            reasons.append("some answers were judged only by a model")
    marks = [(len(case["criteria"]), r) for r in answers for case in rubric["cases"]
             if case["id"] == r["case_id"] and len(by_key[(r["case_id"], r["repeat"])]["judgements"]) > 1]
    compared = sum(n for n, _ in marks)
    differed = sum(len(r["disagreements"]) for _, r in marks)
    retrieval = [r["source_retrieved"] for r in answers if r["source_retrieved"] is not None]
    groups = {}
    for key in ("subgroup", "jurisdiction", "audience", "split"):
        for value in sorted({c[key] for c in rubric["cases"]}):
            groups[f"{key}={value}"] = _rate([r for r in results if r["case"][key] == value])
    return {
        "notice": "Development use only. Not evidence of clinical readiness." if not release or reasons
                  else "Benchmark gate passed. Not evidence of clinical readiness.",
        "gate": "fail" if reasons else "pass", "gate_reasons": reasons, "release_mode": release,
        "rubric_version": rubric["rubric_version"], "run": info, "critical_failures": critical, "missing": missing,
        "cases": _rate(results), "unreviewed_cases": unreviewed, "subgroups": groups,
        "disagreement": {"differed": differed, "compared": compared,
                         "rate": round(differed / compared, 4) if compared else None,
                         "adjudicated_answers": sum(r["adjudicated"] for r in answers)},
        f"source_recall_at_{K}": {"found": sum(retrieval), "total": len(retrieval)},
        "answers": answers,
    }


def load_json(path):
    def unique(pairs):
        keys = [k for k, _ in pairs]
        if len(keys) != len(set(keys)):
            raise InputError(f"{path}: duplicate JSON key")
        return dict(pairs)
    try:
        raw = Path(path).read_bytes().replace(b"\r\n", b"\n")  # same hash on Windows
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique), hashlib.sha256(raw).hexdigest()
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(f"{path}: {exc}") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score judged answers against a rubric.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check").add_argument("rubric")
    run_parser = sub.add_parser("score")
    run_parser.add_argument("rubric")
    run_parser.add_argument("run")
    run_parser.add_argument("--release", action="store_true", help="also require reviewed, held-out, human-judged cases")
    args = parser.parse_args(argv)
    try:
        rubric, digest = load_json(args.rubric)
        kb = kbtool.KnowledgeBase()
        errors = check_rubric(rubric, kb, claims.load()[1])
        if errors:
            raise InputError("\n".join(errors))
        if args.command == "check":
            unreviewed = sum(c["status"] != "reviewed" for c in rubric["cases"])
            print(f"OK: {len(rubric['cases'])} cases, {unreviewed} unreviewed (development use only)\nsha256 {digest}")
            return 0
        run, _ = load_json(args.run)
        errors = check_run(run, rubric, digest)
        if errors:
            raise InputError("\n".join(errors))
    except (InputError, ValueError, OSError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    report = score(rubric, run, kb, args.release)
    print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False))
    return 0 if report["gate"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
