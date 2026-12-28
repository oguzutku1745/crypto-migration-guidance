"""Exercise the distributed scripts on disposable data. No network or app execution."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = "crypto-migration-guidance"
SKILL = ROOT / "skills" / NAME
SCRIPTS = SKILL / "scripts"
REPORT = ROOT / "examples/realworld/report.md"
PY = sys.executable


def run(*args, ok=True):
    result = subprocess.run(args, capture_output=True, text=True)
    if (result.returncode == 0) != ok:
        raise AssertionError(f"{args} returned {result.returncode}\n{result.stdout}{result.stderr}")
    return result.stdout + result.stderr


def yaml_read(text):
    try:
        import yaml
    except ImportError:
        # Stock macOS has Ruby even when a Python YAML parser is absent.
        cmd = ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"]
        return json.loads(subprocess.check_output(cmd, text=True, input=text))
    return yaml.safe_load(text)


class Temporary(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.tmp = Path(space.name)

    def write(self, name, text):
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path


class Release(Temporary):
    def test_metadata(self):
        front = (SKILL / "SKILL.md").read_text().split("---\n", 2)
        self.assertEqual(front[0], "")
        meta = yaml_read(front[1])
        self.assertEqual(meta["name"], NAME)
        self.assertTrue(0 < len(meta["description"].strip()) <= 1024)
        self.assertTrue(front[2].strip())
        ui = yaml_read((SKILL / "agents/openai.yaml").read_text())["interface"]
        self.assertIn("$" + NAME, ui["default_prompt"])
        self.assertTrue(ui["display_name"] and ui["short_description"])
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(manifest["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
        self.assertEqual(manifest["name"], NAME)
        self.assertEqual(manifest["license"], "Apache-2.0")
        self.assertLessEqual(len(NAME + ":" + meta["name"]), 64)
        listing = manifest["extensions"]["com.openai"]["interface"]
        self.assertEqual(listing["developerName"], manifest["author"]["name"])
        for k in ("displayName", "shortDescription"):
            self.assertTrue(0 < len(listing[k]) <= 30)
        self.assertTrue(listing["longDescription"])
        self.assertTrue(1 <= len(listing["defaultPrompt"]) <= 3)
        self.assertTrue(all(0 < len(t) <= 128 for t in listing["defaultPrompt"]))
        release = ROOT / "docs/releases" / (manifest["version"] + ".md")
        self.assertIn(manifest["version"], release.read_text())

    def test_archives(self):
        for d in ("one", "two"):
            run(PY, "-B", ROOT / "tools/package.py", "--out", self.tmp / d)
        out = self.tmp / "one"
        sums = (out / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(sums), 2)
        files = {p.relative_to(SKILL).as_posix(): p.read_bytes()
                 for p in SKILL.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        self.assertEqual(len(files), 12)
        for line in sums:
            digest, name = line.split()
            data = (out / name).read_bytes()
            self.assertEqual(data, (self.tmp / "two" / name).read_bytes())
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
            plugin = "-plugin-" in name
            prefix = ("skills/" if plugin else "") + NAME + "/"
            expected = {prefix + n: b for n, b in files.items()}
            if plugin:
                for n in ("plugin.json", "LICENSE"):
                    expected[n] = (ROOT / n).read_bytes()
            with ZipFile(out / name) as z:
                self.assertEqual(len(z.namelist()), len(expected))
                self.assertEqual({p: z.read(p) for p in z.namelist()}, expected)

    def test_package_refuses_extras(self):
        for n in ("skills", "tools"):
            shutil.copytree(ROOT / n, self.tmp / n)
        for n in ("LICENSE", "plugin.json"):
            shutil.copy(ROOT / n, self.tmp / n)
        self.write(f"skills/{NAME}/private-note.md", "synthetic note")
        error = run(PY, "-B", self.tmp / "tools/package.py", ok=False)
        self.assertIn("release inventory", error)
        self.assertFalse(list((self.tmp / "dist").glob("*.zip")))

    def test_example(self):
        run(PY, "-B", ROOT / "tools/example.py", "--out", self.tmp)
        for ext in ("html", "md"):
            self.assertEqual((self.tmp / ("report." + ext)).read_bytes(),
                             REPORT.with_suffix("." + ext).read_bytes())
        for path in (self.tmp / "report.pdf", REPORT.with_suffix(".pdf")):
            self.assertTrue(path.read_bytes().startswith(b"%PDF-"))

    def test_stable_release_consistency(self):
        import re
        manifest = json.loads((ROOT / "plugin.json").read_text())
        version = manifest["version"]
        self.assertRegex(version, r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
        notes = ROOT / "docs/releases" / f"{version}.md"
        for p in (ROOT / "README.md", ROOT / "docs/releasing.md", notes):
            body = p.read_text()
            self.assertIn(f"v{version}", body)
            self.assertNotRegex(body, r"\d+\.\d+\.\d+-(?:alpha|beta|rc)\b")
            for ref in re.findall(r"\]\(([^)]+)\)", body):
                base = ref.split("#", 1)[0]
                if base and "://" not in base:
                    self.assertTrue((p.parent / base).is_file(), ref)
        self.assertIn(f"## {version} ", (ROOT / "CHANGELOG.md").read_text())
        for p in (ROOT / "README.md", notes):
            for stem in (NAME, NAME + "-plugin"):
                self.assertIn(f"{stem}-{version}.zip", p.read_text())
        workflow = yaml_read((ROOT / ".github/workflows/validate.yml").read_text())
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        steps = workflow["jobs"]["validate"]["steps"]
        for step in steps:
            if "uses" in step:
                self.assertRegex(step["uses"], r"@[0-9a-f]{40}$")

    def test_stale_archive_rejected(self):
        old = self.write(NAME + "-0.9.0.zip", "previous build")
        error = run(PY, "-B", ROOT / "tools/package.py", "--out", self.tmp, ok=False)
        self.assertIn("Other release archives", error)
        self.assertEqual(old.read_text(), "previous build")
        self.assertFalse((self.tmp / "SHA256SUMS").exists())


class Workflow(Temporary):
    def setUp(self):
        super().setUp()
        self.repo = self.tmp / "demo"
        self.git = ("git", "-C", self.repo)
        run("git", "init", "-q", self.repo)
        self.write("demo/login.py", "from hashlib import sha256\n")
        self.write("demo/Dockerfile", "FROM python:3.12\nFROM python:3.13\n")
        self.write("demo/go.sum", "golang.org/x/crypto v0.30.0/go.mod h1:fixture\n")
        run(*self.git, "add", ".")
        run(*self.git, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "fixture")
        self.rev = run(*self.git, "rev-parse", "HEAD").strip()
        self.base = ("--repo", self.repo, "--revision", self.rev)
        self.scan = self.tmp / "scan"
        self.cli("scan", *self.base, "--out", self.scan)

    def cli(self, name, *args, ok=True):
        return run(PY, "-B", SCRIPTS / (name + ".py"), *args, ok=ok)

    def test_extracted_installations(self):
        out = self.tmp / "packages"
        run(PY, "-B", ROOT / "tools/package.py", "--out", out)
        archives = sorted(out.glob("*.zip"))
        self.assertEqual(len(archives), 2)
        for archive in archives:
            with self.subTest(archive=archive.name):
                plugin = "-plugin-" in archive.name
                install = self.tmp / ("plugin" if plugin else "standalone")
                with ZipFile(archive) as z:
                    z.extractall(install)
                if plugin:
                    self.assertEqual((install / "plugin.json").read_bytes(), (ROOT / "plugin.json").read_bytes())
                skill = (install / "skills" if plugin else install) / NAME
                self.assertEqual(list(install.rglob("SKILL.md")), [skill / "SKILL.md"])
                result = self.tmp / archive.stem
                run(PY, "-B", skill / "scripts/scan.py", *self.base, "--out", result)
                self.assertIn("login.py\tsource\thash", (result / "hits.tsv").read_text())
                for tool in ("render", "keys", "recovery", "webcheck", "tools"):
                    run(PY, "-B", skill / "scripts" / (tool + ".py"), "--help")
        self.assertEqual(run(*self.git, "status", "--porcelain"), "")

    def test_snapshot_and_go_checksum(self):
        self.write("demo/login.py", "changed locally\n")
        self.cli("scan", *self.base, "--out", self.tmp / "again")
        hits = (self.scan / "hits.tsv").read_text()
        self.assertIn("login.py\tsource\thash", hits)
        self.assertEqual(hits, (self.tmp / "again/hits.tsv").read_text())
        self.assertIn("runtime 1,2", hits)
        self.assertIn("golang.org/x/crypto\tv0.30.0\tgo.sum:1", (self.scan / "deps.tsv").read_text())
        self.assertEqual((self.repo / "login.py").read_text(), "changed locally\n")

    def test_search_filter(self):
        self.cli("webcheck", *self.base, "--forbid", "internalexample", "--", "Argon2id RFC 9106")
        result = self.cli("webcheck", *self.base, "--forbid", "internalexample", "--", "InternalExample", ok=False)
        self.assertIn("Blocked", result)

    def test_multistage_runtime(self):
        def entry(n):
            return f"stage{n}\tfixture\tDockerfile:{n}\tALL\tN/A: test fixture\t-\t-\tSCOPE\n"
        path = self.write("tools.tsv", entry(1))
        args = (REPORT, "--tools", path, "--hits", self.scan / "hits.tsv")
        self.assertIn("Dockerfile:2", self.cli("tools", *args, ok=False))
        path.write_text(entry(1) + entry(2))
        self.cli("tools", *args)

    def test_review_staleness(self):
        phrase = "If a legitimate login fails, pause migration for the account because no independent recovery is proven."
        evidence = {
            "keys": ("NONE", "COMPLETE", "A1\tNONE\tSynthetic validator fixture\n"),
            "recovery": (phrase, "WORKS", "A1\t" + phrase +
                         "\tMaintainer\tPause migration\tNONE\tNo recovery assumed\tbefore: stop|during: stop|after: stop\n")
        }
        for name, (subject, verdict, row) in evidence.items():
            with self.subTest(check=name):
                source = self.write("draft.md", REPORT.read_text())
                path = self.write(name + ".tsv", row)
                args = (source, *self.base, "--" + name, path)
                rid = self.cli(name, *args, "--review-ids").strip().split("\t")[1]
                verdict_file = self.write("fixture.tsv", f"A1\t{subject}\t{verdict}\tno way back: synthetic test\t{rid}\n")
                self.cli(name, *args, "--verdicts", verdict_file)
                source.write_text(source.read_text().replace("64 MiB", "128 MiB"))
                error = self.cli(name, *args, "--verdicts", verdict_file, ok=False)
                self.assertIn("stale or unknown review ID", error)

    def test_renderer_requires_package_decision(self):
        import re
        text = re.sub(r"(?m)^- users/.*$", "- login.py · 1", REPORT.read_text())
        report = self.write("fixture.md", text)
        ledger = self.write("ledger.tsv", "login.py\t*\tA1\tfixture\nDockerfile\t*\tSCOPE\tfixture\n")
        args = (report, *self.base, "--hits", self.scan / "hits.tsv", "--deps", self.scan / "deps.tsv",
                "--ledger", ledger, "--out", self.tmp / "guide")
        self.assertIn("no dependency decision", self.cli("render", *args, ok=False))
        self.assertFalse((self.tmp / "guide.pdf").exists())
        ledger.write_text(ledger.read_text() + "dep:golang.org/x/crypto@v0.30.0\tpackage\tSCOPE\tfixture\n")
        self.cli("render", *args)
        self.assertEqual((self.tmp / "guide.md").read_bytes(), report.read_bytes())
        self.assertEqual(run(*self.git, "status", "--porcelain"), "")
