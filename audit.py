"""Offline check for a documentation claim against explicitly scoped evidence."""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

IDENT = re.compile(r"[a-z][a-z0-9-]{0,62}")
RELEASE = re.compile(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})")
LIMIT_BYTES = 262144


def fields(value, expected, label):
    if type(value) is not dict or value.keys() != set(expected.split()):
        raise ValueError(f"{label}: expected fields {expected}")
    return value


def identifier(value, label):
    if type(value) is not str or not IDENT.fullmatch(value):
        raise ValueError(f"{label}: expected a lowercase identifier")
    return value


def sequence(value, label):
    if type(value) is not list or not value:
        raise ValueError(f"{label}: expected a nonempty list")
    return value


def fact(row, label):
    identifier(row["id"], f"{label} ID")
    identifier(row["capability"], f"{label} capability")
    identifier(row["plan"], f"{label} plan")
    if type(row["release"]) is not str or not RELEASE.fullmatch(row["release"]):
        raise ValueError(f"{label}: expected an exact x.y.z release")
    if type(row["enabled"]) is not bool:
        raise ValueError(f"{label}: enabled must be a boolean")
    return row


def register(rows, fieldspec, label):
    result = {}
    for raw in sequence(rows, label):
        row = fact(fields(raw, fieldspec, label), label)
        if row["id"] in result:
            raise ValueError(f"{label}: duplicate ID {row['id']}")
        result[row["id"]] = row
    return result


def audit(payload):
    fields(payload, "claims sources", "input")
    cols = "id capability plan release enabled"
    claims = register(payload["claims"], cols + " cites", "claim")
    sources = register(payload["sources"], cols + " excerpt", "source")
    for row in sources.values():
        excerpt = row["excerpt"]
        if type(excerpt) is not str or not excerpt.strip() or len(excerpt) > 600:
            raise ValueError("source: excerpt must contain 1–600 characters")
    report = []
    for claim_id, claim in sorted(claims.items()):
        citations = sequence(claim["cites"], "cites")
        for pointer in citations:
            identifier(pointer, "citation ID")
        if len(set(citations)) != len(citations):
            raise ValueError(f"{claim_id}: duplicate citation")
        reasons = {}
        for pointer in sorted(citations):
            row = sources.get(pointer)
            if row is None:
                reasons[pointer] = ["UNKNOWN_SOURCE"]
                continue
            issues = [f"WRONG_{k.upper()}" for k in ("capability", "plan", "release") if row[k] != claim[k]]
            if not issues:
                issues = ["SUPPORT" if row["enabled"] == claim["enabled"] else "CONTRADICTS"]
            reasons[pointer] = issues
        values = set(x for issues in reasons.values() for x in issues)
        if "CONTRADICTS" in values:
            status = "CONFLICT"
        elif "UNKNOWN_SOURCE" in values:
            status = "MISSING_SOURCE"
        elif values == {"SUPPORT"}:
            status = "VERIFIED"
        elif "SUPPORT" in values:
            status = "MIXED_SCOPE"
        else:
            status = "SCOPE_MISMATCH"
        report.append({"claim": claim_id, "status": status, "evidence": reasons})
    return {"claims": report, "counts": dict(sorted(Counter(x["status"] for x in report).items()))}


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    try:
        with args.input.open("rb") as f:
            raw = f.read(LIMIT_BYTES + 1)
        if len(raw) > LIMIT_BYTES:
            raise ValueError("input exceeds 256 KiB")
        report = audit(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_json))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"audit: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(set(report["counts"]) != {"VERIFIED"})


if __name__ == "__main__":
    sys.exit(main())
