"""Render the scoped public example. Optionally check ranges against a local Git object database."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/crypto-migration-guidance/scripts"))
import render

REV = "de2be2ab883217c609a22b3872f200d9fad9cfb9"
# Counts at the pinned public revision. No application source is vendored.
LINES = {"users/models.go": 148, "users/routers.go": 197, "users/validators.go": 116}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="Local RealWorld Go + Gin clone containing the pinned commit")
    parser.add_argument("--out", type=Path, default=ROOT / "dist/example")
    args = parser.parse_args()
    counts = LINES.copy()
    if args.repo:
        for path in counts:
            blob = subprocess.check_output(["git", "-C", str(args.repo), "show", f"{REV}:{path}"])
            counts[path] = len(blob.splitlines())
        if counts != LINES:
            raise SystemExit(f"Source counts changed at {REV}: {counts}")
    text = (ROOT / "examples/realworld/report.md").read_text(encoding="utf-8")
    doc = render.parse(text)
    errors = render.check(doc, counts.get, [], text)
    if REV not in doc["meta"] or any(f"/{REV}/{path}" not in text for path in counts):
        errors.append("Missing pinned public references")
    if errors:
        raise SystemExit("\n".join(errors))
    args.out.mkdir(parents=True, exist_ok=True)
    pages = render.pdf(doc, args.out / "report.pdf", REV)
    (args.out / "report.html").write_text(render.webpage(doc), encoding="utf-8")
    (args.out / "report.md").write_text(text, encoding="utf-8")
    print(pages, "pages. Reference ranges checked against", "Git objects." if args.repo else "recorded line counts.")


if __name__ == "__main__":
    main()
