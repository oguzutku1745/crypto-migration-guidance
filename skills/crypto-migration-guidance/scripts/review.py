"""Tie verdicts to the inputs the reviewer actually inspected.

A digest detects stale inputs. It cannot authenticate the reviewer or prove a claim.
"""
import hashlib
import json
import re
import subprocess


def review_ids(kind, text, rows, repo, revision):
    commit = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "--verify", "--end-of-options", revision + "^{commit}"],
        text=True,
    ).strip()
    sections = re.split(r"(?m)(?=^## )", text)
    ids = {}
    for row in sorted({c[0] for c in rows}):
        page = [s for s in sections if re.match(r"## " + re.escape(row) + r"\s", s)]
        table = [s for s in text.splitlines() if re.match(r"\s*\|\s*" + re.escape(row) + r"\s*\|", s)]
        evidence = sorted(c for c in rows if c[0] == row)
        payload = ["review-v1", kind, commit, row, table, page, evidence]
        ids[row] = hashlib.sha256(json.dumps(payload, ensure_ascii=True).encode()).hexdigest()
    return ids


def verdicts(path, ids, allowed, bad):
    seen = {}
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        fields = [x.strip() for x in line.split("\t")]
        if len(fields) != 5 or not all(fields) or fields[2] not in allowed:
            raise SystemExit(f"{path.name} line {n}: need row, subject, {' or '.join(allowed)}, evidence and current review ID")
        row, subject, result, why, digest = fields
        if ids.get(row) != digest:
            bad.append(f"{row}: stale or unknown review ID in {path.name} line {n}. Review the changed evidence again")
        key = row, subject
        if key in seen:
            bad.append(f"{row}: duplicate verdict for {subject[:60]}")
        seen[key] = result, why
    return seen


def check_reviews(args, kind, rows, allowed, bad):
    if not (args.review_ids or args.verdicts):
        return None
    ids = review_ids(kind, args.report.read_text(encoding="utf-8"), rows, args.repo, args.revision)
    if args.review_ids:
        if bad:
            raise SystemExit("\n".join(bad))
        for row, digest in ids.items():
            print(row, digest, sep="\t")
        raise SystemExit(0)
    seen = verdicts(args.verdicts, ids, allowed, bad)
    expected = [(c[0], c[1]) for c in rows]
    if len(set(expected)) != len(expected):
        bad.append(f"Duplicate {kind} evidence. Give each subject one entry per finding")
    for row, item in seen.keys() - set(expected):
        bad.append(f"{row}: the reviewer found this {kind} without a matching line: {item[:60]}")
    for key in expected:
        result, why = seen.get(key, ("not reviewed in this wording", ""))
        if result != allowed[0]:
            bad.append(f"{key[0]} {key[1][:60]}: {result}")
    return seen
