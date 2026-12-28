"""Build deterministic distribution archives from an explicit release inventory."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "crypto-migration-guidance"
SKILL = ROOT / "skills" / NAME
FILES = (
    "SKILL.md", "agents/openai.yaml", "references/guidance.md",
    "references/report.md", "references/review.md", "scripts/scan.py",
    "scripts/webcheck.py", "scripts/tools.py", "scripts/keys.py",
    "scripts/recovery.py", "scripts/review.py", "scripts/render.py",
)


def archive(path, entries):
    with ZipFile(path, "w") as z:
        for name, content in entries.items():
            info = ZipInfo(name, (2026, 12, 26, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as z:
        if z.testzip() or z.namelist() != list(entries) or any(
            z.read(n) != b for n, b in entries.items()
        ):
            raise ValueError(f"Archive verification failed for {path}")


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = ROOT / "plugin.json"
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    version = meta["version"]
    if meta["name"] != NAME or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-rc\.[0-9]+)?", version):
        raise ValueError("Invalid release identity")
    files = set()
    for p in [ROOT / "skills", manifest, ROOT / "LICENSE", *(ROOT / "skills").rglob("*")]:
        if p.is_symlink():
            raise ValueError(f"Refusing link {p}")
        if p.is_file() and p.is_relative_to(ROOT / "skills"):
            if "__pycache__" in p.parts and p.suffix == ".pyc":
                continue
            files.add(p.relative_to(ROOT / "skills").as_posix())
    expected = {f"{NAME}/{n}" for n in FILES}
    if files != expected:
        raise ValueError(f"Review the release inventory before packaging {files ^ expected}")
    skill = {f"{NAME}/{n}": (SKILL / n).read_bytes() for n in FILES}
    plugin = {"plugin.json": manifest.read_bytes(), "LICENSE": (ROOT / "LICENSE").read_bytes()}
    plugin.update({"skills/" + n: b for n, b in skill.items()})
    assets = {f"{NAME}-{version}.zip": skill, f"{NAME}-plugin-{version}.zip": plugin}
    stale = sorted(p.name for p in out.glob(f"{NAME}-*.zip") if p.name not in assets)
    if stale:
        raise ValueError(f"Use a clean output directory. Other release archives found: {stale}")
    sums = []
    for filename, entries in assets.items():
        path = out / filename
        archive(path, entries)
        sums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {filename}\n")
    (out / "SHA256SUMS").write_text("".join(sums), encoding="utf-8")
    print("".join(sums), end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    build(parser.parse_args().out)
