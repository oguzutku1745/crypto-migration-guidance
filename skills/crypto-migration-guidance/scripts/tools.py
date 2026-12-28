"""Check that every pinned tool was compared for cryptographic changes.

Each language, base image or tool pinned in the code needs an answer in tools.tsv
to the same five questions. This script checks that none was skipped and that a
changed answer has a home in the report. It cannot judge whether an answer is right.
"""
import argparse, re, sys
from fnmatch import fnmatch
from pathlib import Path
from recovery import findings

ASKED = ("key-exchange", "handshake-signatures", "certificate-signatures", "downloads", "other-defaults")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", type=Path)
    ap.add_argument("--tools", type=Path, required=True)
    ap.add_argument("--hits", type=Path, required=True)
    a = ap.parse_args()
    rows, found, bad = {}, findings(a.report.read_text(encoding="utf-8")), []
    for n, line in enumerate(a.tools.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            c = [x.strip() for x in line.split("\t")]
            if len(c) != 8 or not all(c):
                sys.exit(f"{a.tools.name} line {n}: need 8 filled cells separated by tabs")
            if c[3] not in (*ASKED, "ALL"):
                sys.exit(f"{a.tools.name} line {n}: question must be ALL or one of {', '.join(ASKED)}")
            rows.setdefault(c[0], []).append(c)
    pins = {}
    for line in a.hits.read_text(encoding="utf-8").splitlines()[1:]:
        path, kind, families, where = line.split("\t")
        if kind != "source" or "runtime" not in families.split(","):
            continue
        loc = re.search(r"(?:^|;\s*)runtime ([0-9,]+)(?:;|$)", where)
        if not loc:
            sys.exit(f"{path}: incomplete runtime locations. Run scan.py again")
        pins[path] = set(loc[1].split(","))
    owners = {}
    for tool, cs in rows.items():
        if len({(c[1], c[2]) for c in cs}) != 1:
            bad.append(f"{tool}: keep versions and locations consistent across answers. Separate different installations")
        for selector in cs[0][2].split(";"):
            m = re.fullmatch(r"(.+?)(?::([0-9,]+))?", selector.strip())
            if not m:
                bad.append(f"{tool}: empty location")
                continue
            matched = False
            for path, lines in pins.items():
                if not fnmatch(path, m[1]):
                    continue
                if not m[2] and len(lines) > 1:
                    bad.append(f"{tool}: {path} has multiple pins. Use path:line for each stage")
                    continue
                for n in (m[2].split(",") if m[2] else lines):
                    if n not in lines:
                        bad.append(f"{tool}: {path}:{n} is not a runtime pin")
                        continue
                    matched = True
                    prior = owners.setdefault((path, n), tool)
                    if prior != tool:
                        bad.append(f"{path}:{n} assigned to both {prior} and {tool}")
            if not matched:
                bad.append(f"{tool}: {selector} matches no source pin")
        asked = [c[3] for c in cs]
        if len(asked) != len(set(asked)) or ("ALL" in asked and len(asked) != 1):
            bad.append(f"{tool}: answer each question once or use ALL alone")
        for q in () if "ALL" in asked else ASKED:
            if q not in asked:
                bad.append(f"{tool}: no answer for {q}")
        for _, versions, _, q, old, new, sources, home in cs:
            at = f"{tool} {q}"
            if q == "ALL" and not re.match(r"N/A: \S", old):
                bad.append(f"{at}: ALL is only for a tool that does not matter here; write 'N/A: reason'")
            if old.startswith("N/A"):
                if not re.match(r"N/A: \S", old):
                    bad.append(f"{at}: give the reason after 'N/A: '")
                continue
            if "->" not in versions:
                bad.append(f"{at}: give the versions as 'pinned -> newest patch'")
            links = {x.strip() for x in sources.split(";") if x.strip().startswith("https://")}
            if versions.startswith("UNKNOWN:"):
                if not re.match(r"UNKNOWN: .+ -> .+", versions) or not old.startswith("UNKNOWN: ") or home != "SCOPE" or not links:
                    bad.append(f"{at}: unknown current build requires UNKNOWN: reason, candidate source and SCOPE")
                continue
            old_version, _, new_version = versions.partition("->")
            if not old_version.strip() or not new_version.strip() or "->" in new_version:
                bad.append(f"{at}: give one current version and one patch")
            if old.startswith("UNKNOWN:"):
                bad.append(f"{at}: mark the version UNKNOWN: too")
            if len(links) < (1 if old_version.strip() == new_version.strip() else 2):
                bad.append(f"{at}: link the published source or notes for both versions")
            if home == "SAME":
                if old != new:
                    bad.append(f"{at}: the two answers differ, so it needs a finding or SCOPE")
            elif home != "SCOPE" and home not in found:
                bad.append(f"{at}: '{home}' is not a finding, SCOPE or SAME")
            elif old == new:
                bad.append(f"{at}: the two answers are equal; write SAME, or say what changed")
    for path, lines in pins.items():
        for n in sorted(lines, key=int):
            if (path, n) not in owners:
                bad.append(f"{path}:{n}: pins a tool that no line covers")
    if bad:
        print("\n".join(dict.fromkeys(bad)))
        sys.exit(f"{len(set(bad))} tool problems.")
    print(f"{len(rows)} pinned tools compared.")


if __name__ == "__main__":
    main()
