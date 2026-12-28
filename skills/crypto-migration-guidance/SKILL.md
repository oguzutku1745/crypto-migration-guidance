---
name: crypto-migration-guidance
description: Use when a team wants to know which cryptographic algorithms its codebase and dependencies rely on, which should be replaced, and how to move to the recommended ones. Covers post-quantum readiness, crypto agility, RSA, elliptic curves, deprecated hashes, password hashing, key-usage limits and signature verifiers. Produces a report. Not for implementing the change, security audits or vulnerability testing.
---

# Cryptographic migration guidance

Write a guide that helps a team move the cryptographic algorithms in its system to the recommended ones. **The report is a migration table with one page of explanation per row.**

| Use | Current | Destination |
|---|---|---|
| Firmware update signature | RSA-2048 with SHA-256 | ML-DSA-65, once the bootloader can verify it |

Anything that cannot be written as such a row is not a finding. Scope is decided by filling in the row, never by arguing that a topic is relevant.

## What earns a row

Establish four facts before admitting a row.

1. **Current.** The algorithm, curve, hash or key format in use, read from the code that *enforces or performs* it: an allowed-algorithms list, a curve check, a hash call, a key parser, a contract verifier, a locked library's fixed choice, a type or serializer that permits only one scheme. When a known restriction forces a change, keep the row even if its curve, recipient or successor is unknown. State what is unknown. A configuration option alone does not establish deployed use. A call that asks someone else to sign or encrypt, a library's feature list, a test fixture and a product name do not identify an algorithm. Neither does the length of a signature. When the code names a public contract or library version that does the checking, open that version's source and cite it.
2. **Destination.** The algorithm, parameter set or format to move to. When no deployable one exists, name the best standardized candidate and who has to support it. When the only candidate is a draft, put the word *draft* in the cell.
3. **Reason.** One of these, with a primary source:
   - *Quantum-vulnerable*: public-key cryptography (RSA, DSA, ECDSA, EdDSA, DH, ECDH) that signs, verifies, exchanges or wraps keys.
   - *Deprecated or legacy*: a standards body, the provider or current professional guidance has moved on from this method for this purpose.
   - *Ending*: an upstream or provider has published an end date or changed format for something this code depends on. A pinned key or root certificate with an announced successor qualifies: the row is `old root` to `new root`. Choosing or configuring trust without such an announcement does not.
   - *Limit*: a documented cap on uses or lifetime for this construction. The row is `same algorithm, uncounted key` to `same algorithm, counted key with a renewal threshold`.
   - *Inherited*: an upgrade that another row needs also changes a cryptographic default, such as the key shares or signature algorithms a client offers. The row is `old default` to `new default`. Each changed default is its own row, because each is tested by changing it alone.
4. **Place.** The exact lines that must change for the destination to work.

One row per verifier or writer that has to change separately. Two places belong in one row when the same team changes them in the same step. A server check and an on-chain contract that both use P-256 are two rows. So are two owners or keys that can each authorize alone. An outside issuer and the local verifier of its tokens are one row, placed at the verifier. Limiting how long a key may encrypt and being able to read old data after a key change are two rows: the first can pass while the second fails.

Judge every method on its own purpose. Password hashing and webhook tags get rows even when the big story is signatures. A row does not wait for a mandate, a deadline or supplier support: those affect *Start now*, not whether the row exists.

## What goes elsewhere

- **Constraint.** A digest, encoding or message format that must stay byte-identical while a named row migrates. It gets a short entry under *Protocol constraints* naming that row. Typical: a hash that identifies a stored or signed object, a protocol-fixed challenge method, a typed-data digest, a proof tree. For each row that replaces a signature, find the exact bytes being signed, and write a constraint when this code builds, stores or compares them in its own format. Bytes defined by a library or network need none unless this code repeats the calculation. Look for these deliberately, since changing them along with the signature is the common overreach.
- **Scope note.** A method that was checked and stays (AES-256, HMAC-SHA-256, shared-secret sessions), TLS whose negotiated algorithms the code does not fix, or a signature whose algorithm the code does not reveal. Say what was seen and which fact would identify it. One kind of TLS connection does earn a row: this code opens it, the same organization runs both ends, and it carries data that must stay confidential for years. Its key exchange is quantum-vulnerable today unless a hybrid group is negotiated. Use one row for all such connections, and treat a proxy's connection to its backend as separate from the browser's connection to the proxy.
- **Ledger only.** Everything else, including permissions, replay handling, certificate trust setup, broker or proxy configuration, provider onboarding, business continuity, asset or balance handling, and general testing. This holds even when the code sits next to cryptography or would be affected by a migration. The same filter applies to each sentence inside a finding.
- **Private note.** A flaw met while tracing that lets someone skip authentication, forge an approval or read a secret. Write it to `OUT/private-note.md`: the lines, what is missing, how it could be reached, and that it was not tested. Name it first in your reply and leave it out of the report. Do not search for more.

## Steps

1. **Fix the target.** Record the full commit. Read only; never run, build or edit the reviewed code, and never execute a downloaded package or script to test a claim. Read its published source instead. Write outside its tree. For a blind review, use only the target, this skill and public sources.
   **Search rule.** A web request may name public products, standards and libraries, never this system: no project or company name, no identifier or path from the code. Test each search first with `python3 SKILL_DIR/scripts/webcheck.py --repo REPO --revision COMMIT --forbid INTERNAL_NAME -- "QUERY"` and rephrase what it blocks. If the host supports hooks before tool use, install it there with `--hook`.
2. **Scan.** `python3 SKILL_DIR/scripts/scan.py --repo REPO --revision COMMIT --out OUT`. It writes `hits.tsv` (files with cryptographic terms, by family) and `deps.tsv` (locked cryptographic packages).
3. **Trace.** Before reading the hits, walk the tree from build and deployment entry points, external interfaces and stored records. Identify who can create, accept or refuse each protected value. Reconcile these paths with the scan, including operations in files without hits. Open every non-test hit. Follow each operation from who produces it to who verifies it, in code and in the locked dependency version. Read the published source of a dependency when it makes the choice. Include deployment files, CI identity, database column limits and contracts. Follow every mode the code supports, every check a value passes in sequence, and the configuration the production image uses, not only the local one. Follow indirect dependencies through to the enforcing version. Check every candidate in `deps.tsv` for actual use. Include providers, wallets, hardware and cloud services the scan cannot see.
4. **Compare each pinned tool.** `runtime` hits are languages, base images and tools fixed to a version. For each one, compare the pinned version with the newest patch of the same line, in the published source as well as the release and security notes, since notes can omit a change. Compare the functions that filter or override a list as well as the list itself. Answer five questions for each:
   - `key-exchange`: which groups and key shares does it offer or accept by default?
   - `handshake-signatures`: which signature algorithms does it offer or accept in a handshake?
   - `certificate-signatures`: which does it offer or accept in certificates?
   - `downloads`: which signatures or hashes does it check on the packages, modules or toolchains it downloads, with which keys, and what happens when one is missing?
   - `other-defaults`: which other cryptographic defaults differ, such as minimum key sizes, hashes, random numbers or built-in module versions?

   Write `OUT/tools.tsv`, no header, eight cells separated by tabs: `tool`, `pinned -> newest patch`, `paths that pin it` (separated by `;`, patterns allowed), `question`, `answer at the pinned version`, `answer at the newest patch`, `links for both versions` (separated by `;`), `home`. Home is the finding ID, `SCOPE`, or `SAME` when the two answers are equal, written in the same words. A question that cannot apply gets `N/A: reason` in the fifth cell. A tool that does not matter here, such as an image used only in tests, gets one line with the question `ALL` and that reason. Use `path:line` for files with multiple pins, or `path:1,8` for two pins of the same build. Use separate tool labels for distinct builds or versions and repeat the same locations and versions for all answers. One source suffices when both versions are identical.

   A private tag or moving channel does not establish the installed version. Write `UNKNOWN: tag -> candidate`, `UNKNOWN: how to identify the build` for the pinned answer, the candidate answer and its source, and `SCOPE` until resolved. Keep any independently established migration. Compare a feasible patch with the proposed upgrade. Name which changes each route introduces and why any larger jump is chosen. A side effect of an optional route is conditional on that choice. A changed answer warrants a row only when it reaches a used operation and meets the row criteria.
5. **Draft the table first.** Write all rows before any prose. Then delete any row whose Current cell is a guess or whose Destination cell is an activity ("test", "confirm", "keep available"). Check the reverse: each quantum-vulnerable or deprecated method seen in step 3 has a row, a constraint or a scope note.
6. **Research each row.** Read [references/guidance.md](references/guidance.md). Confirm standards, provider statements, library versions and sizes at the source today. Open every page you cite.
7. **Write.** Follow [references/report.md](references/report.md) exactly. It has the template, the slots each finding must fill, and a worked example. Prove each recovery step in `OUT/recovery.tsv` as you write it; a step you cannot prove is not written as advice. Follow each key through its life in `OUT/keys.tsv`.
8. **Close the ledger.** Give every hit and distinct package version a home in `OUT/ledger.tsv` as described in report.md.
9. **Check and render.** Use the commands below. The renderer needs ReportLab. Inspect the rendered pages. A successful check confirms structure and evidence links. Only the reviewer can decide whether the evidence supports the instructions.
10. **Review independently.** Give a fresh reviewer [references/review.md](references/review.md), SKILL_DIR, REPO, COMMIT and OUT, without your reasoning. Respect host and user limits on agents. A replacement reviewer must recheck inherited claims. If independent review is unavailable, perform a separate pass, mark self-reviewed evidence `self:` after the verdict prefix and label the output a draft.
11. **Correct and close.** Resolve every `review.tsv` entry against the code or source. Correct it or document contrary evidence in a sixth column. Replace harmful, blocked or unproven actions, or state the stop point and what must be built and rehearsed first. Print the missing step for each key gap. Return changed findings and any dependent steps to the reviewer. Only the reviewer may refresh verdicts after retracing them. Repeat all checks on the final draft, adding the matching `--verdicts OUT/recovery-check.tsv` and `--verdicts OUT/keys-check.tsv` to their respective commands. Inspect the final pages again. Read each in isolation. Check the current mechanism, replacement, first action, rollout order and proof of retirement.

```sh
python3 SKILL_DIR/scripts/render.py OUT/report.md --repo REPO --revision COMMIT --hits OUT/hits.tsv --deps OUT/deps.tsv --ledger OUT/ledger.tsv --out OUT/NAME
python3 SKILL_DIR/scripts/tools.py OUT/report.md --tools OUT/tools.tsv --hits OUT/hits.tsv
python3 SKILL_DIR/scripts/recovery.py OUT/report.md --recovery OUT/recovery.tsv --repo REPO --revision COMMIT
python3 SKILL_DIR/scripts/keys.py OUT/report.md --keys OUT/keys.tsv --repo REPO --revision COMMIT
```

Add `--forbid WORD` to the renderer for each private name. Deliver the PDF, HTML and Markdown from the same checked draft. State unverified deployment facts and inaccessible sources beside the affected decisions, including in the table when they change the choice. All proposed tests remain unexecuted.
