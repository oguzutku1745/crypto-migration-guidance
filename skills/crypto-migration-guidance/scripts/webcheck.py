"""Stop web searches that would reveal the reviewed code.

Check text:  webcheck.py --repo REPO --revision COMMIT --forbid WORD -- TEXT
As a hook:   webcheck.py --repo REPO --revision COMMIT --forbid WORD --hook
             (reads a tool call as JSON; exit code 2 blocks it)

Blocks forbidden words, names declared in the repository, and its file paths.
Names imported from outside packages are public and pass.
"""
import argparse, json, re, sys
from pathlib import Path
from urllib.parse import unquote, urlsplit
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scan import GENERATED, LOCKS, files

COMPOUND = re.compile(r"[A-Za-z][a-z0-9]*[A-Z]\w*|[A-Za-z]\w*_\w+")
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{5,}")
DECLARED = re.compile(r"""(?mx)\b(?:function|class|const|let|var|type|interface|enum|def|struct|contract|event|error|modifier|library)\s+\*?([A-Za-z_]\w{5,}) |
    \bfunc\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w{5,}) | ^\s*(?:(?:public|private|protected|static|async|readonly|export)\s+)*([A-Za-z_]\w{5,})\??\s*(?::|\([^()\n]*\)\s*(?::[^\n{]*)?\{) |
    [{,]\s*([A-Za-z_]\w{5,})\s*: | ^\s+([A-Z]\w{5,})\s+[\w.*\[\]]+(?:\s+`|\s*$) | ^\s*"?([a-z]\w*_\w+)"?\s+(?:uuid|text|bytea|varchar|integer|bigint|boolean|jsonb?|timestamp)""")
IMPORTED = re.compile(r"""import\s+(?:type\s+)?(?:[\w$]+\s*,\s*)?\{([^}]*)\}\s*from\s*["']([^"'.@~][^"']*|@[\w-]+/[^"']+)["']""")


def private_names(repo, rev):
    declared, public, paths = set(), set(), set()
    for path, data in files(repo, rev):
        paths.add(path)
        if GENERATED.search(path) or LOCKS.search(path) or b"\0" in data[:2048]:
            continue
        text = data.decode("utf-8", "replace")
        for m in DECLARED.finditer(text):
            declared.update(x for x in m.groups() if x and COMPOUND.fullmatch(x))
        for m in IMPORTED.finditer(text):
            public.update(re.split(r"\s+as\s+", x.strip().removeprefix("type "))[0] for x in m[1].split(","))
    return declared - public, paths


def problems(text, names, paths, forbid):
    low = text.lower()
    found = [w for w in forbid if w.lower() in low]
    found += sorted({w for w in WORD.findall(text) if w in names})
    found += [p for p in re.findall(r"[\w.-]+(?:/[\w.-]+)+", text) if any(q == p or q.endswith("/" + p) for q in paths)]
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--revision")
    ap.add_argument("--forbid", action="append", default=[], metavar="WORD")
    ap.add_argument("--hook", action="store_true")
    ap.add_argument("text", nargs="*")
    a = ap.parse_args()
    if a.hook:
        call = json.load(sys.stdin)["tool_input"]
        url = call.get("url")
        if url:
            u = urlsplit(url)
            text, strict = unquote(u.query + " " + u.fragment), unquote(url)
        else:
            text = strict = call["query"] + " " + " ".join(call.get("allowed_domains") or [])
    else:
        text = strict = " ".join(a.text)
    names, paths = private_names(a.repo, a.revision)
    found = list(dict.fromkeys(problems(text, names, paths, a.forbid) + [w for w in a.forbid if w.lower() in strict.lower()]))
    if found:
        print("Blocked: this would send names from the reviewed code to a website: " + ", ".join(found) + ". Ask about the public product, standard or library in plain words.", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a filter that fails must block
        print(f"Blocked: the search check failed ({type(e).__name__}).", file=sys.stderr)
        sys.exit(2)
