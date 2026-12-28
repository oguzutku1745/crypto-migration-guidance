"""List files that use cryptography, and locked cryptographic packages.

Reads a Git commit (--revision) or the working tree. Writes hits.tsv and
deps.tsv. No source text is copied. Hits are places to read, not findings.
"""
import argparse, re, subprocess
from pathlib import Path

FAMILIES = {
    "rsa": r"\brsa(?:ssa|es)?\b|rsa[-_]?(?:pss|oaep|2048|3072|4096)|\b[RP]S(?:256|384|512)\b|generateRSA|parseRSA",
    "ec": r"ecdsa|eddsa|ed25519|secp\d{3}[kr]1|\bp-?(?:256|384|521)\b|p256|\bES(?:256K?|384|512)\b|elliptic|\becc\b|prime256v1",
    "kex": r"\becdh|x25519|diffie.?hellman|\becies\b|\bhpke\b|ml-?kem|kyber|tls_?(?:1[._]|min|max|version|config)|ssl_protocols|cipher_?suites?",
    "pqc": r"ml-?dsa|slh-?dsa|dilithium|falcon-?512|sphincs|post-?quantum|\bpqc?\b",
    "hash": r"\bsha-?(?:1|224|256|384|512)\b|sha3|keccak|createHash|\bmd5\b|blake[23]|hashlib|message_?digest|solidityPacked|hash_?typed_?data|(?:get|compute|build|pack)_?user_?op(?:eration)?(?:_?hash)?\b",
    "mac": r"hmac|timing_?safe_?equal|webhook_?(?:secret|signature)|verify\w*(?:hook|digest)\w*sig",
    "password": r"bcrypt|argon2|scrypt|pbkdf2|password_?hash|hash_?password",
    "cipher": r"\baes\b|aes[-_]?(?:128|256|gcm|cbc)|chacha20|\b3?des(?:-ede)?\b|rc4|createCipher|createDecipher|aead|(?:en|de)crypt(?:ion|ed|or)?\b|\bkms\b",
    "token": r"\bjwt|jsonwebtoken|\bjws\b|\bjwks?\b|\bjose\b|id-token|oidc|verify_?(?:access|auth|id)_?token|pkce|code_challenge",
    "credential": r"webauthn|passkey|\bcose\b|fido|attestation|authenticator",
    "signature": r"sign_?(?:message|typed_?data|transaction|user_?op\w*|hash)|recover_?(?:message|typed|public|auth|address|signer)\w*|verify_?(?:message|typed_?data|signature)|is_?valid_?signature|ecrecover|\bhsm\b|signature_?verif|private_?key|public_?key|swap_?owner|signing_?key",
    "certificate": r"x\.?509|certificate|\.pem\b|\bmtls\b|root_?ca|ca_?bundle|ssl_certificate",
    "tree": r"merkle",
}
FAMILIES = {k: re.compile(v, re.I) for k, v in FAMILIES.items()}
# Languages, images and tools fixed to a version. Their upgrades change cryptographic defaults.
RUNTIME = re.compile(r"""(?ix)^\s*from\s+(?!.*\bscratch\b)\S*[:$]\S+ | ^\s*-?\s*image:\s*\S+ | ^\s*(?:go|toolchain)\s+(?:go)?\d+\.\d+ |
    ^\s*arg\s+\w*(?:version|image|node|python|java|rust|golang)\w*= | \b(?:go|node|python|java|ruby|dotnet|rust)-version(?:-file)?: | "(?:node|npm|pnpm|yarn|packageManager)"\s*:\s*"[^"]*\d |
    ^\s*(?:requires-python|rust-version|channel)\s*= | ^distributionUrl= | <(?:java\.version|maven\.compiler\.release)>""")
RUNTIME_FILE = re.compile(r"(?i)(?:^|/)(?:[\w.-]*(?:docker|container)file[\w.-]*|[\w.-]*compose[\w.-]*\.ya?ml|go\.(?:mod|work)|package\.json|pyproject\.toml|cargo\.toml|rust-toolchain(?:\.toml)?|pom\.xml|gradle-wrapper\.properties|\.github/workflows/[^/]+\.ya?ml|\.gitlab-ci\.yml)$")
RUNTIME_ONLY = re.compile(r"(?:^|/)(?:\.nvmrc|\.node-version|\.python-version|\.ruby-version|\.java-version|\.tool-versions|\.go-version)$")
LOCKS = re.compile(r"(?:package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|go\.(?:mod|sum)|Cargo\.lock|poetry\.lock|uv\.lock|Pipfile\.lock|requirements[\w.-]*\.txt|composer\.lock|Gemfile\.lock|pom\.xml|build\.gradle(?:\.kts)?|packages\.lock\.json|gradle\.lockfile)$")
PACKAGE = re.compile(r"""(?ix)(?:crypt|jose|jwt|jsonwebtoken|webauthn|passkey|fido|argon|secp256|noble|curves|elliptic|ethers|viem|web3|
    openssl|rustls|\bring\b|tls|certifi|x509|pki|node-forge|tweetnacl|sodium|bouncy|bcprov|pynacl|pyca|paseto|oidc|oauth|keycloak|
    kms|hsm|vault|openbao|merkle|protocol-kit|permissionless|account-abstraction|privy|ed25519|sha\.?js|hash|kyber|dilithium|circl|\bsaml)""")
TEST = re.compile(r"(?i)(?:^|/)(?:tests?|__tests__|spec|specs|fixtures?|mocks?|testdata|e2e)/|[._-](?:test|spec)\.[a-z]+$|_test\.go$")
GENERATED = re.compile(r"\.(?:png|jpe?g|gif|ico|webp|woff2?|ttf|otf|zip|gz|pdf|mp4|map|svg)$|\.min\.(?:js|css)$|(?:^|/)(?:node_modules|vendor|dist)/", re.I)
GIT = ["git", "--no-optional-locks", "-c", "core.fsmonitor=false"]


def files(repo, rev):
    """Yield (path, bytes) for every regular tracked or unignored file."""
    def git(*args):
        return subprocess.check_output([*GIT, "-C", str(repo), *args])
    if not rev:
        for raw in sorted(set(git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0"))):
            path = repo / raw.decode()
            if raw and path.is_file() and not path.is_symlink():
                yield raw.decode(), path.read_bytes()
        return
    entries = []
    for item in git("ls-tree", "-r", "-z", rev).split(b"\0"):
        if item:
            meta, path = item.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if kind == b"blob" and mode != b"120000":
                entries.append((path.decode(), oid))
    with subprocess.Popen([*GIT, "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        for path, oid in entries:
            p.stdin.write(oid + b"\n")
            p.stdin.flush()
            size = int(p.stdout.readline().split()[2])
            data = p.stdout.read(size)
            p.stdout.read(1)
            yield path, data
        p.stdin.close()


def packages(path, lines):
    """Yield (name, version, line) for crypto-looking entries in common lockfiles."""
    name = at = None
    for n, line in enumerate(lines, 1):
        s = line.strip()
        if m := re.match(r'"(?:.*node_modules/)?([^"]+)": \{$', s):          # npm
            name, at = m[1], n
        elif m := re.match(r'name = "([^"]+)"', s):                          # cargo, poetry, uv
            name, at = m[1], n
        elif m := re.match(r'"?((?:@[^@/]+/)?[^@"\s]+)@[^:]*:$', s):          # yarn, pnpm
            name, at = m[1], n
        elif m := re.match(r'(?:require )?([\w.-]+\.[a-z]+/\S+) (v\S+)', s):  # go
            yield m[1], m[2].removesuffix("/go.mod"), n
        elif m := re.match(r'([A-Za-z][\w.\[\]-]*)==([^\s;]+)', s):           # pip
            yield m[1], m[2], n
        elif m := re.search(r'<artifactId>([^<]+)|["\']([\w.-]+:[\w.-]+):[\w.-]+["\']', s):  # maven, gradle
            yield m[1] or m[2], "see file", n
        elif name and (m := re.match(r'"?version"?\s*[:=]?\s*"?([^",\s]+)', s)):
            yield name, m[1], at
            name = None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--revision")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if a.repo.resolve() in [a.out.resolve(), *a.out.resolve().parents]:
        ap.error("write outside the reviewed repository")
    a.out.mkdir(parents=True, exist_ok=True)
    total, hits, deps, opaque = 0, [], set(), []
    for path, data in files(a.repo, a.revision):
        total += 1
        if GENERATED.search(path) or b"\0" in data[:4096]:
            opaque.append(path)
            continue
        lines = data.decode("utf-8", "replace").splitlines()
        found = {}
        if RUNTIME_ONLY.search(path) or RUNTIME_FILE.search(path):
            pins = [n for n, line in enumerate(lines, 1) if RUNTIME_ONLY.search(path) and line.strip() or RUNTIME.search(line)]
            if pins:
                found["runtime"] = pins
        if LOCKS.search(path):
            deps.update((n, v, f"{path}:{i}") for n, v, i in packages(path, lines) if PACKAGE.search(n))
            lines = []
        for n, line in enumerate(lines, 1):
            for family, rx in FAMILIES.items():
                if rx.search(line):
                    found.setdefault(family, []).append(n)
        if found:
            # Each runtime line is a separate pin, including stages beyond the preview.
            where = "; ".join(f"{f} {','.join(map(str, ns))}" for f, ns in found.items())
            hits.append((path, "test" if TEST.search(path) else "source", ",".join(found), where))
    (a.out / "hits.tsv").write_text("path\tkind\tfamilies\tlines\n" + "".join("\t".join(h) + "\n" for h in hits), encoding="utf-8")
    (a.out / "deps.tsv").write_text("package\tversion\tlocation\n" + "".join("\t".join(d) + "\n" for d in sorted(deps)), encoding="utf-8")
    source = sum(h[1] == "source" for h in hits)
    print(f"{total} files read; {source} source and {len(hits) - source} test files mention cryptography; {len(deps)} package records; {len(opaque)} binary or generated files not searched")


if __name__ == "__main__":
    main()
