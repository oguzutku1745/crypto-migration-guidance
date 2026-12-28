"""Check that a migration report follows each key through its whole life.

Every finding needs a line in keys.tsv for each key, secret or credential it adds,
replaces, retires or keeps as a way back. This script checks that the cited code
exists, that no file loading the key was left out, and that the promised steps are
printed in the finding. It cannot judge whether the steps are right.
"""
import argparse, re, subprocess, sys
from fnmatch import fnmatch
from pathlib import Path
from review import check_reviews
from recovery import findings, place

STAGES = ("arrives", "copy", "leak", "end")
SKIP = re.compile(r"(?i)(^|/)(tests?|__tests__|specs?|fixtures?|docs?|node_modules|vendor)/|\.(test|spec)\.|_test\.|\.(md|mdx|lock|txt)$|(^|/)(package-lock\.json|pnpm-lock\.yaml|go\.sum)$")


def grep(repo, rev, pattern):
    p = subprocess.run(["git", "-C", str(repo), "grep", "-I", "-n", "-E", pattern, rev], capture_output=True, text=True, errors="replace")
    if p.returncode not in (0, 1):
        sys.exit(f"Cannot check key uses: {p.stderr.strip()}")
    for line in p.stdout.splitlines():
        path, n, text = line[len(rev) + 1:].split(":", 2)
        if not SKIP.search(path):
            yield path, n, text


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", type=Path)
    ap.add_argument("--keys", type=Path, required=True)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--review-ids", action="store_true", help="show IDs for the reviewer after checking the evidence")
    group.add_argument("--verdicts", type=Path, help="the reviewer's keys-check.tsv")
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--revision", required=True)
    a = ap.parse_args()
    found, bad, rows = findings(a.report.read_text(encoding="utf-8")), [], []
    for n, line in enumerate(a.keys.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            c = [x.strip() for x in line.split("\t")]
            if not all(c) or len(c) != (3 if len(c) > 1 and c[1] == "NONE" else 10):
                sys.exit(f"{a.keys.name} line {n}: need 10 filled cells separated by tabs, or 'row, NONE, reason'")
            rows.append(c)
    for row in found:
        if not any(c[0] == row for c in rows):
            bad.append(f"{row}: no line. List its keys, or 'NONE' with the reason")
    for c in rows:
        if c[0] not in found:
            bad.append(f"{c[0]}: no such finding")
            continue
        if c[1] == "NONE":
            if sum(r[0] == c[0] for r in rows) > 1:
                bad.append(f"{c[0]}: NONE conflicts with other key entries")
            continue
        row, key, names, users, outside, holds = c[:6]
        tag, body = f"{row} {key}", " ".join(found[row].split())
        for stage, cell in zip(STAGES, c[6:]):
            if not re.match(r"N/A: \S", cell) and " ".join(cell.split()) not in body:
                bad.append(f"{tag}: the '{stage}' sentence is not in the finding word for word")
        if re.fullmatch(r"(?i)none|n/a|-", outside):
            bad.append(f"{tag}: say which systems outside this repository use it, or 'none: reason'")
        exact = ";".join(u for u in users.split(";") if "*" not in u)
        if exact and (p := place(exact, a.repo, a.revision)):
            bad.append(f"{tag}: {p}")
        if names == "-" or re.fullmatch(r"PROPOSED: .+", names):
            continue
        listed = {x.strip() for x in names.split(";")}
        if "" in listed or "!" in listed or all(x.startswith("!") for x in listed):
            bad.append(f"{tag}: list a real name, PROPOSED: description or -")
            continue
        mine, other = {x for x in listed if x[0] != "!"}, {x[1:] for x in listed if x[0] == "!"}
        paths = [re.split(r"\s*[·:]\s*\d", u.strip())[0] for u in users.split(";")]
        for name in sorted(mine):
            hits = list(grep(a.repo, a.revision, rf"(^|[^A-Za-z0-9_]){re.escape(name)}([^A-Za-z0-9_]|$)"))
            if not hits:
                bad.append(f"{tag}: '{name}' does not appear in the code")
            for path in sorted({h[0] for h in hits}):
                if not any(fnmatch(path, p) for p in paths):
                    bad.append(f"{tag}: {path} also uses {name}")
            if name != name.upper():
                continue
            near = {}
            for path, n, text in grep(a.repo, a.revision, rf"[A-Z0-9_]*{re.escape(name)}[A-Z0-9_]*"):
                for w in re.findall(rf"\b[A-Z0-9_]*{re.escape(name)}[A-Z0-9_]*\b", text):
                    near.setdefault(w, f"{path}:{n}")
            for path, n, text in hits:
                if re.search(r"\|\||\?\?|\bor\b|:-|getenv|fallback|alias|default", text):
                    for w in re.findall(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b", text):
                        near.setdefault(w, f"{path}:{n}")
            for w, at in sorted(near.items()):
                if w not in mine | other:
                    bad.append(f"{tag}: is {w} ({at}) another name for this key? Add it, or '!{w}' if not")
    check_reviews(a, "key", rows, ("COMPLETE", "GAP"), bad)
    if bad:
        print("\n".join(dict.fromkeys(bad)))
        sys.exit(f"{len(set(bad))} key problems.")
    print(f"{len(rows)} key entries checked" + (", with current verdicts." if a.verdicts else ". Not reviewed yet."))


if __name__ == "__main__":
    main()
