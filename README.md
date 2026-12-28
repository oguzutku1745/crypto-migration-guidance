# Cryptographic Migration Guidance

[Example PDF](examples/realworld/report.pdf) · [Read the report](examples/realworld/report.md) · [Release notes](docs/releases/1.0.0.md) · [Security](SECURITY.md)

A Codex skill for engineers planning a cryptographic migration. It traces a decision to the code that makes it, identifies what must remain compatible, and proposes an order for changing readers, writers and keys.

**v1.0.0** · Apache-2.0 · Git and Python 3.11+ · ReportLab for PDF output

## What a report looks like

The [public Go + Gin example](examples/realworld/report.md) follows a password from registration to login. One shared writer means two application paths must switch together. A login service running the previous build still needs to read the result.

| Use | Current method | Proposed destination | First check |
| --- | --- | --- | --- |
| User passwords | bcrypt with DefaultCost | Argon2id, 64 MiB, three passes | Sign in against mixed records and race a rehash against a password change |

Each decision gets a page covering the current operation, recommendation, first action, transition, compatibility and proposed tests. Separate sections record protocol constraints, unresolved deployment questions and file ranges. The same draft produces [Markdown](examples/realworld/report.md), [HTML](examples/realworld/report.html) and [PDF](examples/realworld/report.pdf).

The workflow leaves the reviewed tree untouched. It does not run the application, rotate keys, implement changes or test vulnerabilities. Treat each report as engineering guidance. A scanner match alone cannot establish the algorithm in use.

## Install

Choose one route to avoid duplicate skill entries. Use a host with access to the target Git checkout, a shell and Python. Public research requires access to standards and provider documentation.

### From source for Codex

On macOS or Linux, clone the repository and set up an isolated renderer.

```sh
git clone https://github.com/oguzutku1745/crypto-migration-guidance.git
cd crypto-migration-guidance
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 tools/example.py
```

Open `dist/example/report.pdf` to check the renderer. Register the skill for your user account with a symlink, keeping this clone in place.

```sh
mkdir -p "$HOME/.agents/skills"
dest="$HOME/.agents/skills/crypto-migration-guidance"
if [ -e "$dest" ] || [ -L "$dest" ]; then
  echo "Existing installation found. No changes made."
else
  ln -s "$PWD/skills/crypto-migration-guidance" "$dest"
fi
```

Start Codex from the activated environment, or tell it the absolute path to the virtual environment's Python interpreter. If the skill does not appear, restart Codex. For a single repository, copy the skill directory into that repository’s `.agents/skills/` instead. See [Codex skill locations](https://developers.openai.com/codex/skills/).

### From a ZIP

Download both archives and `SHA256SUMS` from the same [release](https://github.com/oguzutku1745/crypto-migration-guidance/releases), or [build locally](#validate-and-package). Check the files before installing.

```sh
shasum -a 256 -c SHA256SUMS
```

- **Standalone skill** — extract `crypto-migration-guidance-1.0.0.zip` into an empty staging directory. Move the enclosed folder into `~/.agents/skills/` after checking for an existing installation.
- **OpenAI plugin** — import `crypto-migration-guidance-plugin-1.0.0.zip` through a host that supports plugin ZIPs, or extract it into a [local plugin marketplace](https://developers.openai.com/plugins/build/plugins). The archive contains the root manifest, license and skill. It has no connector, server or lifecycle hook.

Neither ZIP bundles Python packages. In the Python environment used by the host, install the renderer with `python3 -m pip install reportlab==4.4.9`. Keep a backup outside the skill search path before replacing an older copy.

## Use it

Open the repository you want to review. In Codex, invoke the standalone skill as shown below. For the plugin installation, select the namespaced entry `$crypto-migration-guidance:crypto-migration-guidance` in the skill picker.

```text
Use $crypto-migration-guidance to review the current Git commit.
Trace password storage, token verification and signing dependencies.
Write the PDF, HTML and Markdown outside the repository.
Separate changes we can make now from those requiring vendor support.
```

For a reproducible comparison, give both runs the same full commit and scope.

```text
Use $crypto-migration-guidance on RealWorld Go + Gin at
de2be2ab883217c609a22b3872f200d9fad9cfb9.
Focus on registration, password updates and login. Cite the code and
explain how to avoid overwriting a password changed during a login upgrade.
```

The [example](examples/realworld/report.md) is a scoped illustration. To inspect the original public files and check the cited ranges, run the following from this project's root.

```sh
demo="$(mktemp -d)"
git clone --no-checkout https://github.com/realworld-apps/golang-gin-realworld-example-app.git "$demo/app"
python3 tools/example.py --repo "$demo/app"
```

This reads Git objects without executing the demonstration app. Without `--repo`, the example uses the recorded line counts. Neither mode performs a fresh repository-wide assessment.

### Run just the inventory

Use an absolute target path and a temporary output directory. The example below assumes you are in the release repository.

```sh
target=/absolute/path/to/your/checkout
rev="$(git -C "$target" rev-parse --verify 'HEAD^{commit}')"
out="$(mktemp -d)"
python3 skills/crypto-migration-guidance/scripts/scan.py \
  --repo "$target" --revision "$rev" --out "$out"
printf 'Inventory saved in %s\n' "$out"
```

`hits.tsv` maps files to cryptographic terms. `deps.tsv` records possible dependencies and their versions. The agent then follows callers, checks sources and writes findings. Running the scanner alone produces only those two inventories.

## Review and privacy

- Keep working evidence, file paths, logs and any private note in a restricted directory. Inspect reports before distributing them.
- Public searches should contain public product or standard names only. The search filter checks for known identifiers and paths. It cannot guarantee that every sensitive term is caught. The agent host still controls how repository context is processed.
- Ask a second reviewer to check recovery and key ownership. If unavailable, keep the result marked as a self-reviewed draft. A review ID detects changed inputs and cannot authenticate a reviewer.
- Treat operational checks as proposals until they have been rehearsed. Do not retire a reader or signer based on a passing format check.

See the [workflow](skills/crypto-migration-guidance/SKILL.md), [evidence format](skills/crypto-migration-guidance/references/report.md) and [review procedure](skills/crypto-migration-guidance/references/review.md).

## Validate and package

From the activated environment, use a clean checkout or move earlier ZIPs out of `dist/`. Run the core CI checks.

```sh
python3 -m pip install PyYAML==6.0.3
python3 -m unittest discover -s tests -v
python3 tools/package.py
(cd dist && shasum -a 256 -c SHA256SUMS)
```

The [workflow](.github/workflows/validate.yml) runs on pushes, pull requests and manual dispatch. Tests use disposable Git repositories and require no model credentials. The Python 3.12 job also checks the public revision and saves the release archives, checksums and example for review. Publishing a release is a separate manual step.

[Changelog](CHANGELOG.md) · [Maintainer checklist](docs/releasing.md) · [Apache License 2.0](LICENSE)
