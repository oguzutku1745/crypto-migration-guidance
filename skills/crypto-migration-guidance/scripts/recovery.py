"""Check recovery entries, citations and the freshness of reviewer decisions.

Sentence matching can miss instructions. A reviewer must trace actions and decide
whether the cited mechanism works in the stated conditions.
"""
import argparse, re, subprocess, sys
from pathlib import Path
from review import check_reviews

CUE = re.compile(r"(?i)\bif\b[^.;]*\b(fails?|failed|is refused|are refused|is rejected|cannot|is lost|breaks?|goes wrong|leaks?|leaked|stolen|compromised|lost)\b|\bafter\b[^.;]{0,40}\brestor(?:e|ed|ing)\b")
NOWAY = re.compile(r"(?i)\b(no|not|cannot|never)\b[^.]*\b(recover\w*|way back|undone|undo|restored?|reversed?|repaired?)\b")
STAGES = ("before", "during", "after")
VERDICTS = ("WORKS", "BLOCKED", "UNPROVEN")


def flat(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def findings(text):
    parts = re.split(r"(?m)^## ([A-Z]{1,3}\d+)\s+.*$|^## .*$", text)
    return {k: b.partition("**Source evidence**")[0] for k, b in zip(parts[1::2], parts[2::2]) if k}


def table(path, width):
    rows = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            cells = [c.strip() for c in line.split("\t")]
            if len(cells) != width or not all(cells):
                sys.exit(f"{path.name} line {n}: need {width} filled cells separated by tabs")
            rows.append(cells)
    return rows


def place(cell, repo, revision):
    """None when every item is an https link or an existing 'path · lines'; otherwise what is wrong."""
    for item in (i.strip() for i in cell.split(";")):
        if item.startswith("https://"):
            continue
        m = re.fullmatch(r"(\S.*?)\s*[·:]\s*(\d+(?:[-–]\d+)?(?:\s*,\s*\d+(?:[-–]\d+)?)*)", item)
        if not m:
            return f"'{item}' is not 'path · lines', an https link or NONE"
        try:
            data = subprocess.check_output(["git", "-C", str(repo), "show", f"{revision}:{m[1]}"], stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            return "no such file at this revision: " + m[1]
        for part in m[2].split(","):
            ends = [int(x) for x in re.split(r"[-–]", part)]
            if not 1 <= ends[0] <= ends[-1] <= len(data.splitlines()):
                return "lines outside the file: " + item


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", type=Path)
    ap.add_argument("--recovery", type=Path, required=True)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--review-ids", action="store_true", help="show IDs for the reviewer after checking the evidence")
    group.add_argument("--verdicts", type=Path, help="the reviewer's recovery-check.tsv")
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--revision", required=True)
    a = ap.parse_args()
    found, bad = findings(a.report.read_text(encoding="utf-8")), []
    steps = table(a.recovery, 7)

    for row, step, who, access, where, why, stages in steps:
        tag = f"{row}: \"{step[:60]}\""
        if row not in found:
            bad.append(f"{tag}: no such finding")
        elif " ".join(step.split()) not in " ".join(found[row].split()):
            bad.append(f"{tag}: not in the finding word for word")
        said = {}
        for part in stages.split("|"):
            stage, _, value = part.strip().partition(":")
            if stage not in STAGES or stage in said or not value.strip():
                bad.append(f"{tag}: invalid or repeated rollout stage {stage!r}")
            said[stage] = value.strip()
        if missing := [s for s in STAGES if s not in said]:
            bad.append(f"{tag}: the last cell does not say what happens {', '.join(missing)} the change")
        if where == "NONE":
            if not NOWAY.search(step):
                bad.append(f"{tag}: nothing accepts it, so the sentence must say plainly that there is no way back")
        elif (p := place(where, a.repo, a.revision)):
            bad.append(f"{tag}: {p}")
    for row, body in found.items():
        mine = [flat(s[1]) for s in steps if s[0] == row]
        check = flat(body.partition("**Proposed check.**")[2])
        if not any(m in check for m in mine):
            bad.append(f"{row}: no proof line for what the team does if a valid item fails")
        # The recommendation weighs hybrids ("safe if one part fails"); that is not a recovery step.
        acts = re.sub(r"(?s)\*\*Recommendation\.\*\*.*?(?=\n\*\*|\Z)", "", body)
        for s in re.split(r"(?<=[.;])\s+", re.sub(r"\*\*[^*]+\*\*", "", acts)):
            if (CUE.search(s) or re.search(r"(?i)no (?:proven )?way back", s)) and not any(m in flat(s) or flat(s) in m for m in mine):
                bad.append(f"{row}: no proof line for \"{' '.join(s.split())[:110]}\"")
    checked = check_reviews(a, "recovery step", steps, VERDICTS, bad)
    if checked is not None:
        for (row, step), (v, why) in checked.items():
            if v != "WORKS":
                continue
            if not why.partition(":")[2].strip():
                bad.append(f"{row}: explain the recovery verdict with specific evidence")
            if why.lower().startswith("built first:"):
                quotes = [flat(q) for q in re.findall(r'"([^"]+)"', why)]
                if not any(len(q.split()) > 3 and q in flat(found.get(row, "")) and q != flat(step) for q in quotes):
                    bad.append(f"{row}: built first but no sentence of the row that rehearses it is quoted")
            elif why.lower().startswith("no way back:"):
                if not NOWAY.search(step):
                    bad.append(f"{row}: no way back must be explicit in the report")
            elif not why.lower().startswith("existing:"):
                bad.append(f"{row}: distinguish existing:, built first: and no way back: in the verdict")
            if any(r == row and s == step and where == "NONE" for r, s, _, _, where, *_ in steps) and not why.lower().startswith("no way back:"):
                bad.append(f"{row}: NONE requires a no way back: verdict")
    if bad:
        print("\n".join(bad))
        sys.exit(f"{len(bad)} recovery problems.")
    print(f"{len(steps)} recovery entries checked" + (", with current verdicts." if a.verdicts else ". Not reviewed yet."))


if __name__ == "__main__":
    main()
