#!/usr/bin/env python3
"""Validate claim records and export the ones that a clinician has reviewed.

Usage:
  python tools/claims.py check
  python tools/claims.py export [--jurisdiction UK] [--as-of YYYY-MM-DD]

Standard library only. A record counts as reviewed only with an attestation by a person listed in
claims/reviewers.json. Passing CI, or a page's front matter, never makes a claim reviewed.
Format and rules: claims/README.md.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb as kbtool  # noqa: E402

ROOT = kbtool.ROOT
SCHEMA_VERSION = "1.0"
STATUSES = ("pending", "reviewed", "expired", "superseded")
JURISDICTIONS = ("UK", "US", "EU", "AU", "PK", "WHO")
# Project policy: the longest time between a review and the next one, by risk.
MAX_REVIEW_DAYS = {"high": 180, "moderate": 365, "low": 730}
CERTAINTY = ("high", "moderate", "low", "very-low", "not-assessed")
STRENGTH = ("strong", "conditional", "good-practice", "not-assessed")
TEXT_FIELDS = ("id", "claim", "population", "reuse_rights")
FIELDS = set(TEXT_FIELDS) | {
    "jurisdiction", "warnings", "applicability", "source", "status", "risk", "evidence_certainty",
    "recommendation_strength", "review_due", "attestation", "superseded_by"}
SOURCE_FIELDS = ("page", "section", "page_last_reviewed", "citation")
ATTESTATION_FIELDS = ("reviewer_id", "date", "statement")
INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|above)|disregard (all|any|the|previous|prior)|system prompt"
    r"|you are now|do not (tell|inform) the user|<\s*/?\s*(system|script|assistant)|[\x00-\x08\x0b-\x1f\u200b-\u200f\u202a-\u202e]",
    re.IGNORECASE)


def parse_date(value):
    try:
        return dt.date.fromisoformat(value) if isinstance(value, str) and len(value) == 10 else None
    except ValueError:
        return None


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _filled(value):
    return isinstance(value, str) and bool(value.strip())


def _check_source(source, kb):
    if not isinstance(source, dict) or any(not _filled(source.get(k)) for k in SOURCE_FIELDS):
        return [f"source needs {', '.join(SOURCE_FIELDS)}"]
    page = kb.pages.get(source["page"])
    if page is None:
        return [f"source page does not exist: {source['page']}"]
    errors = []
    if source["section"] not in [heading for heading, _ in page["_sections"]]:
        errors.append(f"source section does not exist: {source['section']!r}")
    if source["citation"] not in page["sources"]:
        errors.append("source citation is not in the page's sources")
    if parse_date(source["page_last_reviewed"]) is None:
        errors.append("source page_last_reviewed must be YYYY-MM-DD")
    return errors


def _check_attestation(record, reviewers, today):
    att = record.get("attestation")
    if record.get("status") == "pending":
        return ["a pending record must not have an attestation"] if att is not None else []
    if record.get("status") == "superseded" and att is None:
        return []
    if not isinstance(att, dict) or any(not _filled(att.get(k)) for k in ATTESTATION_FIELDS):
        return [f"attestation needs {', '.join(ATTESTATION_FIELDS)}"]
    errors = []
    reviewer = reviewers.get(att["reviewer_id"])
    if reviewer is None:
        errors.append(f"attestation by unknown reviewer {att['reviewer_id']!r}")
    date, due = parse_date(att["date"]), parse_date(record.get("review_due"))
    if date is None or date > today:
        errors.append("attestation date must be a past YYYY-MM-DD date")
    elif due is None:
        errors.append("review_due must be YYYY-MM-DD")
    else:
        limit = MAX_REVIEW_DAYS.get(record.get("risk"))
        if due <= date or (limit and (due - date).days > limit):
            errors.append(f"review_due must be 1 to {limit} days after the attestation for this risk")
        page_date = parse_date((record.get("source") or {}).get("page_last_reviewed"))
        if page_date and date < page_date:
            errors.append("attestation is older than the source page version that it covers")
    return errors


def validate(record, kb, reviewers, today):
    """Return a list of problems in one record."""
    if not isinstance(record, dict):
        return ["record must be an object"]
    errors = [f"unknown field {k!r}" for k in sorted(set(record) - FIELDS)]
    errors += [f"missing field {k!r}" for k in sorted(FIELDS - {"superseded_by"} - set(record))]
    errors += [f"{k!r} must be a non-empty string" for k in TEXT_FIELDS if k in record and not _filled(record[k])]
    if _filled(record.get("id")) and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)+", record["id"]):
        errors.append("id must be lower-case words joined by hyphens")
    for key, allowed in (("status", STATUSES), ("risk", tuple(MAX_REVIEW_DAYS)), ("evidence_certainty", CERTAINTY),
                         ("recommendation_strength", STRENGTH)):
        if key in record and record[key] not in allowed:
            errors.append(f"{key} must be one of {', '.join(allowed)}")
    places = record.get("jurisdiction")
    if not isinstance(places, list) or not places or any(p not in JURISDICTIONS for p in places):
        errors.append(f"jurisdiction must list one or more of {', '.join(JURISDICTIONS)}")
    for key in ("warnings", "applicability"):
        value = record.get(key)
        if not isinstance(value, list) or not value or not all(_filled(v) for v in value):
            errors.append(f"{key} must be a non-empty list of strings")
    if record.get("status") == "superseded" and not _filled(record.get("superseded_by")):
        errors.append("a superseded record needs superseded_by")
    if any(INJECTION.search(text) for text in _strings(record)):
        errors.append("text looks like an instruction to an AI agent, or has control characters")
    return errors + _check_source(record.get("source"), kb) + _check_attestation(record, reviewers, today)


def effective_status(record, kb, today):
    """Stored status, corrected for time and for a source page that changed after the review."""
    if record["status"] != "reviewed":
        return record["status"]
    if parse_date(record["review_due"]) < today:
        return "expired"
    if kb.pages[record["source"]["page"]]["last_reviewed"] != record["source"]["page_last_reviewed"]:
        return "superseded"
    return "reviewed"


def load(root=ROOT):
    data = json.loads((root / "claims" / "claims.json").read_text(encoding="utf-8"))
    people = json.loads((root / "claims" / "reviewers.json").read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION or not isinstance(data.get("claims"), list):
        raise ValueError(f"claims.json needs schema_version {SCHEMA_VERSION!r} and a claims list")
    reviewers = {}
    for person in people.get("reviewers", []):
        if any(not _filled(person.get(k)) for k in ("id", "name", "profession", "registration")):
            raise ValueError("each reviewer needs id, name, profession and registration")
        if person["id"] in reviewers:
            raise ValueError(f"duplicate reviewer id {person['id']!r}")
        reviewers[person["id"]] = person
    return data["claims"], reviewers


def validate_all(claims, kb, reviewers, today):
    errors, seen = [], set()
    for n, record in enumerate(claims, 1):
        name = record.get("id") if isinstance(record, dict) else None
        errors += [f"claim #{n} ({name}): {problem}" for problem in validate(record, kb, reviewers, today)]
        if isinstance(name, str):
            if name in seen:
                errors.append(f"claim #{n} ({name}): duplicate id")
            seen.add(name)
    for record in claims:
        target = record.get("superseded_by") if isinstance(record, dict) else None
        if target is not None and (target not in seen or target == record.get("id")):
            errors.append(f"claim ({record.get('id')}): superseded_by does not name another claim")
    return errors


def export(claims, kb, reviewers, today, jurisdiction=None):
    """Return JSONL of trusted claims only. The same input always gives the same bytes."""
    errors = validate_all(claims, kb, reviewers, today)
    if errors:
        raise ValueError("\n".join(errors))
    lines = []
    for record in sorted(claims, key=lambda r: r["id"]):
        if effective_status(record, kb, today) != "reviewed":
            continue
        if jurisdiction and jurisdiction not in record["jurisdiction"]:
            continue
        row = {"schema_version": SCHEMA_VERSION, "effective_status": "reviewed", "as_of": today.isoformat(), **record}
        lines.append(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return "".join(lines)


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description="Validate claim records and export reviewed ones.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    out = sub.add_parser("export")
    out.add_argument("--jurisdiction", choices=JURISDICTIONS)
    out.add_argument("--as-of", help="date to judge expiry on (default: today)")
    args = parser.parse_args(argv)
    today = dt.date.today()
    if getattr(args, "as_of", None):
        today = parse_date(args.as_of)
        if today is None:
            parser.error("--as-of must be YYYY-MM-DD")
    try:
        claims, reviewers = load(root)
        kb = kbtool.KnowledgeBase(root)
        if args.command == "check":
            errors = validate_all(claims, kb, reviewers, today)
            if errors:
                raise ValueError("\n".join(errors))
            states = [effective_status(r, kb, today) for r in claims]
            print(f"OK: {len(claims)} claims (" + ", ".join(f"{states.count(s)} {s}" for s in STATUSES) + ")")
            return 0
        text = export(claims, kb, reviewers, today, args.jurisdiction)
    except (OSError, ValueError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(text)
    print(f"Exported {text.count(chr(10))} of {len(claims)} claims; the rest are pending, expired, superseded "
          "or for another jurisdiction.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
