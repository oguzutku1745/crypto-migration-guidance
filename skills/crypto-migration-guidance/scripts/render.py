"""Check a migration report against its format, then write PDF, HTML and Markdown.

Needs reportlab. Checks structure, citations and the ledger. It cannot judge
whether a recommendation is right.
"""
import argparse, fnmatch, html, re, subprocess, sys
from pathlib import Path

SLOTS = ["Current operation", "Recommendation", "Start now", "Transition", "Compatibility", "Proposed check"]
STATUS = ("start now", "provider dependency", "device dependency", "contract dependency", "network dependency", "renew by")
LINK = re.compile(r"\[([^\]]+)\]\((https://[^)\s]+)\)")
SOURCE = re.compile(r"^- `?([^`·]+?)`?\s+·\s+([\d–,\s-]+)$")
LIMIT, KLIMIT, SLIMIT = 580, 160, 70


def words(text):
    text = LINK.sub("", text)
    return len(re.findall(r"\S*\w\S*", text))


def split_sources(body):
    head, _, tail = body.partition("**Source evidence**")
    if not tail:                       # scope notes list sources without a label
        lines = body.splitlines()
        src = [l for l in lines if SOURCE.match(l)]
        return "\n".join(l for l in lines if l not in src).strip(), [SOURCE.match(l).groups() for l in src]
    return head.strip(), [m.groups() for l in tail.splitlines() if (m := SOURCE.match(l.strip()))]


def paragraphs(text):
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def parse(text):
    """Turn the draft into a plain dictionary. Raise on missing structure."""
    m = re.match(r"# (.+)\n+([^#\n].*)\n", text)
    if not m:
        raise ValueError("start with '# PROJECT' and a metadata line")
    doc = {"title": m[1].strip(), "meta": m[2].strip(), "rows": [], "findings": {}, "constraints": {}, "scope": [], "brief": ""}
    parts = re.split(r"(?m)^## (.+)$", text[m.end():])
    for name, body in zip(parts[1::2], parts[2::2]):
        name, body = name.strip(), body.strip()
        fid = re.match(r"([A-Z]{1,3}\d+)\s+(.+)", name)
        if name == "Decision brief":
            doc["brief"] = body
        elif name == "Algorithms":
            for line in body.splitlines()[2:]:
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) != 5:
                    raise ValueError("Algorithms rows need five cells: " + line)
                doc["rows"].append(cells)
        elif name == "Protocol constraints":
            bits = re.split(r"(?m)^### ([A-Z]{1,3}\d+)\s+(.+)$", body)
            for k, title, b in zip(bits[1::3], bits[2::3], bits[3::3]):
                prose, src = split_sources(b)
                doc["constraints"][k] = {"title": title.strip(), "prose": prose, "sources": src}
        elif name == "Scope and limits":
            for block in re.split(r"(?m)^(?=\*\*)", body):
                if block.strip():
                    prose, src = split_sources(block)
                    doc["scope"].append({"prose": prose, "sources": src})
        elif fid:
            prose, src = split_sources(body)
            ps = paragraphs(prose)
            f = {"title": fid[2], "tags": ps[0], "opening": [], "slots": {}, "order": [], "links": "", "sources": src}
            for p in ps[1:]:
                s = re.match(r"\*\*([^*]+?)\.\*\*\s*(.*)", p)
                if s and s[1] in SLOTS:
                    f["slots"][s[1]] = s[2]
                    f["order"].append(s[1])
                elif LINK.match(p) and not re.sub(r"[·\s]", "", LINK.sub("", p)):
                    f["links"] = p
                elif f["order"]:
                    f["slots"][f["order"][-1]] += " " + p
                else:
                    f["opening"].append(p)
            doc["findings"][fid[1]] = f
        else:
            raise ValueError("unexpected section '## %s'" % name)
    return doc


def tokens(cell):
    """Distinctive method names in a table cell, normalised for comparison."""
    out = re.findall(r"[A-Za-z]+[-_]?\d[\w-]*|[A-Z][A-Z0-9-]{2,}|bcrypt|scrypt|Argon2\w*|secp\w+|Ed25519", cell)
    return {re.sub(r"[-_]", "", t).lower() for t in out}


def check(doc, size, forbid, text):
    bad = []
    ids = [r[0] for r in doc["rows"]]
    if not doc["brief"]:
        bad.append("missing '## Decision brief'")
    if ids != list(doc["findings"]):
        bad.append(f"table rows {ids} and findings {list(doc['findings'])} must match, in the same order")
    for r in doc["rows"]:
        fid, use, current, dest, step = r
        f = doc["findings"].get(fid)
        if not all(r):
            bad.append(f"{fid}: fill all five cells of the Algorithms row")
        if re.match(r"(?i)(test|confirm|keep|check|verify|ensure|review|establish|identify|investigate|maintain)\b", dest):
            bad.append(f"{fid}: destination '{dest}' is an activity. Name an algorithm, format or key generation, or drop the row")
        if not tokens(current) and not re.search(r"(?i)\bdefaults?\b", current):
            bad.append(f"{fid}: current cell '{current}' names no algorithm; if the code leaves it to a runtime default, say so")
        if not f:
            continue
        if f["order"] != SLOTS:
            bad.append(f"{fid}: slots are {f['order']}, expected {SLOTS}")
            continue
        if not f["opening"]:
            bad.append(f"{fid}: no opening paragraph")
        if not any(s in f["tags"].lower() for s in STATUS):
            bad.append(f"{fid}: status line needs one of {STATUS}")
        flat = lambda s: re.sub(r"[-_]", "", s).lower()
        if tokens(current) and not any(t in flat(" ".join(f["opening"]) + f["slots"]["Current operation"]) for t in tokens(current)):
            bad.append(f"{fid}: the opening and Current operation never name '{current}'")
        if tokens(dest) and not any(t in flat(f["slots"]["Recommendation"]) for t in tokens(dest)):
            bad.append(f"{fid}: the Recommendation never names '{dest}'")
        n = words(" ".join(f["opening"] + list(f["slots"].values())))
        if n > LIMIT:
            bad.append(f"{fid}: {n} words, limit {LIMIT}. Cut sentences that do not concern this algorithm change")
        if not f["links"]:
            bad.append(f"{fid}: no line of source links")
        if not f["sources"]:
            bad.append(f"{fid}: no source evidence")
    for k, c in doc["constraints"].items():
        if not any(re.search(rf"\b{i}\b", c["title"] + c["prose"]) for i in ids):
            bad.append(f"{k}: name the migrating row this constraint belongs to")
        if words(c["prose"]) > KLIMIT:
            bad.append(f"{k}: {words(c['prose'])} words, limit {KLIMIT}")
        if not c["sources"]:
            bad.append(f"{k}: no source evidence")
    for s in doc["scope"]:
        if s["prose"].startswith("**") and words(s["prose"]) > SLIMIT:
            bad.append(f"scope note over {SLIMIT} words: {s['prose'][:60]}")
    groups = [*doc["findings"].values(), *doc["constraints"].values(), *doc["scope"]]
    for path, ranges in {x for g in groups for x in g["sources"]}:
        n = size(path)
        if n is None:
            bad.append("no such file at this revision: " + path)
            continue
        for r in re.split(r",\s*", ranges.strip().strip(",")):
            lo, _, hi = r.replace("–", "-").partition("-")
            if not 1 <= int(lo) <= int(hi or lo) <= n:
                bad.append(f"{path}: range {r} outside 1-{n}")
    for word in forbid:
        if re.search(re.escape(word), text, re.I):
            bad.append(f"internal name '{word}' appears in the report")
    return bad


def check_ledger(doc, hits, ledger, deps):
    rules, bad, assigned = [], [], set()
    records = deps.read_text(encoding="utf-8").splitlines()
    if not records or records[0] != "package\tversion\tlocation":
        raise ValueError("need deps.tsv from scan.py")
    packages = set()
    for line in records[1:]:
        name, version, location = line.split("\t")
        packages.add(f"dep:{name}@{version}")
    homes = {*doc["findings"], *doc["constraints"], "SCOPE", "OUT"}
    for n, line in enumerate(ledger.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        cells = line.split("\t")
        if len(cells) != 4 or not cells[3].strip():
            bad.append(f"ledger line {n}: need pattern, families, home, reason")
        elif cells[2] not in homes:
            bad.append(f"ledger line {n}: unknown home {cells[2]}")
        else:
            if cells[0].startswith("dep:"):
                if cells[1] != "package" or cells[0] not in packages or cells[0] in assigned:
                    bad.append(f"ledger line {n}: unknown or repeated dependency. Use dep:name@version and family package")
                assigned.add(cells[0])
            elif cells[0].strip("*") == "" and cells[2] == "OUT":
                bad.append(f"ledger line {n}: a global OUT rule hides unreviewed hits")
            else:
                rules.append((cells[0], cells[1].split(","), cells[2]))
    for package in sorted(packages - assigned):
        bad.append(f"no dependency decision: {package}")
    count = {}
    for row in hits.read_text(encoding="utf-8").splitlines()[1:]:
        path, kind, families, _ = row.split("\t")
        for fam in families.split(","):
            home = next((h for g, fs, h in rules if fnmatch.fnmatchcase(path, g) and (fs == ["*"] or fam in fs)), None)
            count[home] = count.get(home, 0) + 1
            if home is None:
                bad.append(f"no ledger home: {path} ({fam})")
    return bad, count


# ---------- output ----------
INK, GREEN, BLUE, GREY, MINT, PALE, RULE = "#10253F", "#00664F", "#1450A3", "#4A5D75", "#E6F5F0", "#EEF4F9", "#D5E0E8"


def rich(text, link=True):
    out, pos = [], 0
    esc = lambda s: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(s, quote=False)).replace("`", "")
    for m in LINK.finditer(text):
        out += [esc(text[pos:m.start()]), f'<a href="{html.escape(m[2])}" color="{BLUE}">{esc(m[1])}</a>' if link else esc(m[1])]
        pos = m.end()
    return "".join(out) + esc(text[pos:])


def brief_parts(doc):
    ps = paragraphs(doc["brief"])
    lead, items, rest, links = "", [], [], ""
    for p in ps:
        m = re.match(r"\*\*((?:[A-Z]{1,3}\d+(?:,\s*|\s+))+)(.+?)\*\*\s*(.*)", p)
        if m:
            items.append((re.findall(r"[A-Z]+\d+", m[1]), m[2].strip(), m[3]))
        elif LINK.match(p):
            links = p
        elif not lead and not items:
            lead = p
        else:
            rest.append(p)
    return lead, items, rest, links


def pdf(doc, out, revision):
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Paragraph

    faces = ("Helvetica", "Helvetica-Bold", "Courier")
    for reg, bold, mono in [("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Courier New.ttf"),
                            ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")]:
        if all(Path(p).exists() for p in (reg, bold, mono)):
            for n, p in zip(("Body", "Strong", "Mono"), (reg, bold, mono)):
                pdfmetrics.registerFont(TTFont(n, p))
            pdfmetrics.registerFontFamily("Body", normal="Body", bold="Strong", italic="Body", boldItalic="Strong")
            faces = ("Body", "Strong", "Mono")
            break
    body, strong, mono = faces
    W, H = A4
    M = 42
    CW = W - 2 * M
    BOTTOM = H - 62

    def style(size=9.6, color=INK, font=body, lead=1.45):
        return ParagraphStyle("s", fontName=font, fontSize=size, leading=size * lead, textColor=HexColor(color))

    def draw(pages, total):
        """Two passes: the first learns page numbers, the second prints them."""
        c = canvas.Canvas(str(out), pagesize=A4)
        c.setTitle(doc["title"] + " | Cryptographic migration guide")
        where, state = {}, {"n": 0, "y": 0}

        def text(x, y, s, size=9, font=body, color=INK, right=False):
            c.setFont(font, size)
            c.setFillColor(HexColor(color))
            (c.drawRightString if right else c.drawString)(x, H - y, s)

        def para(s, st, x=M, w=CW, y=None, paint=True):
            p = Paragraph(s, st)
            _, h = p.wrap(w, 5000)
            if paint:
                p.drawOn(c, x, H - y - h)
            return h

        def rect(x, y, w, h, color):
            c.setFillColor(HexColor(color))
            c.rect(x, H - y - h, w, h, stroke=0, fill=1)

        def line(y):
            c.setStrokeColor(HexColor(RULE))
            c.line(M, H - y, W - M, H - y)

        def goto(key, x, y, w, h):
            if key in pages:
                c.linkRect("", key, (x, H - y - h, x + w, H - y), relative=0, thickness=0)

        def page(label, key=None):
            if state["n"]:
                c.showPage()
            state["n"] += 1
            rect(0, 0, W, 6, GREEN)
            text(M, 35, doc["title"], 9, strong)
            text(W - M, 35, label.upper()[:60], 7.5, strong, GREEN, True)
            line(48)
            line(H - 50)
            text(M, H - 32, "CRYPTOGRAPHIC MIGRATION   /   " + revision[:8].upper(), 7, strong, GREY)
            text(W - M - 90, H - 32, "CONTENTS", 7, strong, BLUE, True)
            goto("contents", W - M - 145, H - 42, 60, 16)
            text(W - M, H - 32, f"{state['n']:02d}  /  {total:02d}", 7, strong, GREY, True)
            if key:
                mark(key)
            state["y"] = 72

        def mark(key):
            where[key] = state["n"]
            c.bookmarkPage(key)

        def room(h, label):
            if state["y"] + h > BOTTOM:
                page(label)

        # cover
        lead, items, rest, links = brief_parts(doc)
        page("Engineering advisory", "brief")
        h = para(rich(lead), style(10, "#FFFFFF"), w=CW - 20, paint=False)
        rect(0, 49, W, 100 + h, INK)
        text(M, 100, "Cryptographic migration guide", 24, strong, "#FFFFFF")
        para(rich(lead), style(10, "#FFFFFF"), w=CW - 20, y=122)
        y = 49 + 100 + h + 32
        text(M, y, "Where to start", 14, strong)
        y += 20
        for i, (keys, head, txt) in enumerate(items, 1):
            hh = para(rich(head), style(10.5, INK, strong), x=M + 46, w=CW - 100, paint=False)
            th = para(rich(txt), style(9), x=M + 46, w=CW - 60, paint=False)
            if y + hh + th + 20 > BOTTOM:
                page("Engineering advisory")
                y = 72
            rect(M, y, 32, 26, MINT)
            text(M + 9, y + 17, f"{i:02d}", 9, strong, GREEN)
            para(rich(head), style(10.5, INK, strong), x=M + 46, w=CW - 100, y=y)
            text(W - M, y + 11, "p. %s" % pages.get(keys[0], "?"), 8, strong, BLUE, True)
            goto(keys[0], M, y, CW, hh + th)
            para(rich(txt), style(9), x=M + 46, w=CW - 60, y=y + hh + 4)
            y += hh + th + 22
        for r in rest:
            h = para(rich(r), style(8.8), w=CW - 24, paint=False)
            if y + h + 24 > BOTTOM:
                page("Engineering advisory")
                y = 72
            rect(M, y, CW, h + 20, PALE)
            para(rich(r), style(8.8), x=M + 12, w=CW - 24, y=y + 9)
            y += h + 30
        if links and y < BOTTOM - 26:
            para(rich(links), style(8, BLUE, strong), y=y)
            y += 18
        if y < BOTTOM - 10:
            para(html.escape(doc["meta"]), style(7.5, GREY), y=y)

        # table
        page("Navigation", "contents")
        text(M, 92, "Which algorithms change?", 20, strong)
        cols = [M, M + 38, M + 185, M + 325]
        y = 122
        for x, t in zip(cols, ("ID", "USE AND CURRENT METHOD", "DESTINATION", "NEXT STEP")):
            text(x, y, t, 7, strong, GREY)
        text(W - M, y, "PAGE", 7, strong, GREY, True)
        y += 10
        for fid, use, cur, dest, step in doc["rows"]:
            cells = [(use, cols[1], 138, style(9, INK, strong)), (dest, cols[2], 130, style(8.6, GREEN, strong)), (step, cols[3], 152, style(8.6))]
            hu = para(rich(use), cells[0][3], w=138, paint=False)
            rowh = max(hu + 2 + para(rich(cur), style(8.4, GREY), w=138, paint=False), *(para(rich(t), s, w=w, paint=False) for t, _, w, s in cells[1:])) + 16
            if y + rowh > BOTTOM:
                page("Navigation")
                y = 72
            line(y)
            text(cols[0], y + 17, fid, 9, strong, GREEN)
            for t, x, w, s in cells:
                para(rich(t), s, x=x, w=w, y=y + 7)
            para(rich(cur), style(8.4, GREY), x=cols[1], w=138, y=y + 9 + hu)
            text(W - M, y + 17, str(pages.get(fid, "?")), 9, strong, BLUE, True)
            goto(fid, M, y, CW, rowh)
            y += rowh
        y += 8
        for key, label in (("constraints", "Protocol constraints: what must not change"), ("scope", "What stays, and limits of the evidence"), ("sources", "Source ranges")):
            if key == "constraints" and not doc["constraints"]:
                continue
            if y + 30 > BOTTOM:
                page("Navigation")
                y = 72
            rect(M, y, CW, 24, PALE)
            text(M + 10, y + 16, label, 9, strong)
            text(W - M - 8, y + 16, str(pages.get(key, "?")), 9, strong, BLUE, True)
            goto(key, M, y, CW, 24)
            y += 30

        # findings, one page each: step the type size down until the page fits
        for fid, f in doc["findings"].items():
            tags = [t.strip() for t in f["tags"].split("·")]
            page(tags[0], fid)
            for size in (10.8, 10.4, 10.1, 9.8, 9.5, 9.2, 8.9, 8.6, 8.3, 8.0):
                gap = size * 1.5
                st, bold = style(size), style(size + .7, INK, strong, 1.4)
                def layout(paint):
                    y = 74
                    if paint:
                        text(M, y, f"{fid}   /   {(tags + [''])[1].upper()}", 8, strong, GREEN)
                        text(W - M, y, tags[-1], 8, strong, GREY, True)
                    y += 12
                    y += para(rich(f["title"]), style(19, INK, strong, 1.18), y=y, paint=paint) + 8
                    for p in f["opening"]:
                        y += para(rich(p), bold, y=y, paint=paint) + 5
                    y += gap * .5
                    for name in SLOTS:
                        box = name in ("Recommendation", "Start now")
                        w = CW - 22 if box else CW
                        h = para(rich(f["slots"][name]), st, w=w, paint=False)
                        if box:
                            if paint:
                                rect(M, y, CW, h + 26, MINT)
                                rect(M, y, 3, h + 26, GREEN)
                                text(M + 11, y + 13, name.upper(), 7, strong, GREEN)
                                para(rich(f["slots"][name]), st, x=M + 11, w=w, y=y + 17)
                            y += h + 28 + (gap * .6 if name == "Start now" else 0)
                        else:
                            if paint:
                                text(M, y + 8, name.upper(), 7, strong, GREY)
                                para(rich(f["slots"][name]), st, y=y + 12, paint=True)
                            y += h + 13 + gap
                    if paint:
                        line(y)
                    y += 7
                    names = ", ".join(dict.fromkeys(p.rsplit("/", 1)[-1] for p, _ in f["sources"]))
                    y += para(f"<b>Code</b>  {html.escape(names)}", style(7.5, GREY), w=CW - 110, y=y, paint=paint) + 5
                    if paint:
                        text(W - M, y - 7, "Source ranges  /  p. %s" % pages.get("src-" + fid, "?"), 7.5, strong, BLUE, True)
                        goto("src-" + fid, W - M - 110, y - 18, 110, 16)
                    return y + para(rich(f["links"]), style(7.8, BLUE, strong), y=y, paint=paint)
                if layout(False) <= BOTTOM + 6:
                    break
            else:
                print(f"WARNING {fid} overflows one page; shorten it")
            layout(True)

        # constraints and scope flow over as many pages as they need
        def flow(key, label, title, blocks):
            page(label, key)
            text(M, 92, title, 20, strong)
            state["y"] = 116
            for k, head, ps in blocks:
                hs = [para(rich(p), style(9.4), paint=False) + 6 for p in ps]
                hh = para(rich(head), style(11, GREEN, strong), paint=False) if head else 0
                room(hh + sum(hs) + 22, label)
                if k:
                    mark(k)
                if head:
                    para(rich(head), style(11, GREEN, strong), y=state["y"])
                    state["y"] += hh + 4
                for p, h in zip(ps, hs):
                    para(rich(p), style(9.4), y=state["y"])
                    state["y"] += h
                state["y"] += 16
        if doc["constraints"]:
            flow("constraints", "Protocol constraints", "What a migration must preserve",
                 [(k, k + "  " + v["title"], paragraphs(v["prose"])) for k, v in doc["constraints"].items()])
        scope = []
        for s in doc["scope"]:
            m = re.match(r"\*\*(.+?)\*\*\s*(.*)", s["prose"], re.S)
            scope.append((None, m[1] if m else "", paragraphs(m[2] if m else s["prose"])))
        flow("scope", "Scope", "What stays, and what is unknown", scope)

        # sources
        page("Code references", "sources")
        text(M, 92, "Source ranges", 20, strong)
        text(M, 110, "Paths are relative to the reviewed revision " + revision, 8, body, GREY)
        state["y"] = 126
        groups = [(k, v["title"], v["sources"]) for k, v in [*doc["findings"].items(), *doc["constraints"].items()]]
        groups += [("", re.sub(r"\*\*(.+?)\*\*.*", r"\1", s["prose"], flags=re.S)[:80], s["sources"]) for s in doc["scope"] if s["sources"]]
        small = style(7.4, INK, mono, 1.35)
        for k, title, src in groups:
            room(50, "Code references")
            if k:
                mark("src-" + k)
            rect(M, state["y"], CW, 19, MINT)
            text(M + 6, state["y"] + 13, k, 8, strong, GREEN)
            text(M + (36 if k else 6), state["y"] + 13, title.replace("`", ""), 8, strong)
            state["y"] += 23
            for path, ranges in src:
                s = f"{html.escape(path)}  ·  {ranges}"
                h = para(s, small, w=CW - 8, paint=False)
                room(h + 4, "Code references")
                para(s, small, x=M + 4, w=CW - 8, y=state["y"])
                state["y"] += h + 1
            state["y"] += 10
        c.save()
        return where, state["n"]

    where, total = draw({}, 0)
    for _ in range(3):
        again, n = draw(where, total)
        if (again, n) == (where, total):
            break
        where, total = again, n
    return total


CSS = """:root{--ink:#10253F;--green:#00664F;--mint:#E6F5F0;--blue:#1450A3;--grey:#4A5D75;--rule:#D5E0E8;--bg:#fff}
*{box-sizing:border-box}body{margin:0;font:16px/1.6 -apple-system,"Segoe UI",Arial,sans-serif;color:var(--ink);background:var(--bg);overflow-wrap:break-word}
header{background:var(--ink);color:#fff;border-top:6px solid var(--green);padding:40px 20px}main,header>div{max-width:860px;margin:auto}main{padding:20px 20px 80px}
h1{margin:0 0 4px;font-size:2rem;line-height:1.2}h2{line-height:1.25;margin:0 0 .5em}a{color:var(--blue)}section{border-top:1px solid var(--rule);padding:32px 0}
.k{font-size:.75rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--grey);margin:1.3em 0 .2em}.box{background:var(--mint);border-left:4px solid var(--green);padding:2px 16px 12px;margin:3px 0}
.box .k,.t{color:var(--green)}.lead{font-weight:650}.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:640px}td,th{text-align:left;vertical-align:top;padding:10px 8px;border-bottom:1px solid var(--rule)}th{font-size:.75rem;color:var(--grey)}
code,details li{font:.8rem/1.6 ui-monospace,Menlo,monospace}summary{cursor:pointer;color:var(--blue)}.s{font-size:.85rem;color:var(--grey)}p{margin:.3em 0 .8em}"""


def webpage(doc):
    r = lambda s: rich(s).replace(f' color="{BLUE}"', "")
    src = lambda ss: "<details><summary>Source ranges</summary><ul>" + "".join(f"<li>{html.escape(p)} · {x}</li>" for p, x in ss) + "</ul></details>" if ss else ""
    lead, items, rest, links = brief_parts(doc)
    o = [f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(doc["title"])} | Cryptographic migration guide</title><style>{CSS}</style>',
         f'<header><div><p>{html.escape(doc["title"])}</p><h1>Cryptographic migration guide</h1><p>{r(lead)}</p></div></header><main><p class="s">{html.escape(doc["meta"])}</p><h2>Where to start</h2><ol>']
    o += [f'<li><a href="#{k[0]}"><b>{r(h)}</b></a><br>{r(t)}</li>' for k, h, t in items]
    o += ["</ol>", *(f"<p>{r(p)}</p>" for p in rest), f'<p class="s">{r(links)}</p><section><h2>Which algorithms change?</h2><div class="wrap"><table><tr><th>ID<th>Use<th>Current<th>Destination<th>Next step</tr>']
    o += [f'<tr><td><a href="#{x[0]}">{x[0]}</a>' + "".join(f"<td>{r(v)}" for v in x[1:]) + "</tr>" for x in doc["rows"]]
    o.append("</table></div></section>")
    for k, f in doc["findings"].items():
        o.append(f'<section id="{k}"><p class="k t">{k} · {html.escape(f["tags"])}</p><h2>{r(f["title"])}</h2>' + "".join(f'<p class="lead">{r(p)}</p>' for p in f["opening"]))
        for s in SLOTS:
            box = ' class="box"' if s in ("Recommendation", "Start now") else ""
            o.append(f'<div{box}><p class="k">{s}</p><p>{r(f["slots"][s])}</p></div>')
        o.append(f'<p class="s">{r(f["links"])}</p>{src(f["sources"])}</section>')
    if doc["constraints"]:
        o.append("<section><h2>What a migration must preserve</h2>")
        o += [f'<h3 id="{k}">{k} {r(v["title"])}</h3>' + "".join(f"<p>{r(p)}</p>" for p in paragraphs(v["prose"])) + src(v["sources"]) for k, v in doc["constraints"].items()]
        o.append("</section>")
    o.append("<section><h2>What stays, and what is unknown</h2>")
    o += ["".join(f"<p>{r(p)}</p>" for p in paragraphs(s["prose"])) + src(s["sources"]) for s in doc["scope"]]
    return "\n".join(o) + "</section></main></html>\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("draft", type=Path)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--revision", help="full commit; omit for the working tree")
    ap.add_argument("--hits", type=Path, required=True)
    ap.add_argument("--deps", type=Path, required=True, help="dependency records from scan.py")
    ap.add_argument("--ledger", type=Path, required=True)
    ap.add_argument("--forbid", action="append", default=[], metavar="WORD")
    ap.add_argument("--out", type=Path, required=True, help="output path without extension")
    a = ap.parse_args()
    text = a.draft.read_text(encoding="utf-8")

    def size(path, cache={}):
        if path not in cache:
            try:
                data = subprocess.check_output(["git", "-C", str(a.repo), "show", f"{a.revision}:{path}"], stderr=subprocess.DEVNULL) if a.revision else (a.repo / path).read_bytes()
                cache[path] = len(data.splitlines())
            except (subprocess.CalledProcessError, OSError):
                cache[path] = None
        return cache[path]

    try:
        doc = parse(text)
    except ValueError as e:
        sys.exit("FORMAT " + str(e))
    bad = check(doc, size, a.forbid, text)
    try:
        more, count = check_ledger(doc, a.hits, a.ledger, a.deps)
    except (ValueError, OSError) as e:
        sys.exit("LEDGER " + str(e))
    bad += more
    if bad:
        print("\n".join(bad[:60]))
        sys.exit(f"{len(bad)} problems. Nothing written.")
    name = lambda ext: a.out.with_name(a.out.name + ext)
    if name(".md").resolve() == a.draft.resolve():
        ap.error("choose an output name different from the draft")
    pages = pdf(doc, name(".pdf"), a.revision or "working tree")
    name(".html").write_text(webpage(doc), encoding="utf-8")
    name(".md").write_text(text, encoding="utf-8")
    print(f"{len(doc['findings'])} findings, {len(doc['constraints'])} constraints, {pages} pages. Ledger homes: {count}")


if __name__ == "__main__":
    main()
