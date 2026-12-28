# Report format

Write one Markdown file. The renderer reads this structure and rejects a finding with a missing slot.

## Skeleton

```markdown
# PROJECT NAME

Cryptographic migration guide · BRANCH · FULL COMMIT · DATE

## Decision brief

Two or three sentences: what to change now, what depends on others, what has no replacement yet.

**A1  Imperative headline naming the algorithm.** Two sentences on the first step.
(three to five of these, most actionable first; related rows may share one: **B1, B2  ...**)

One paragraph on why the timing differs between rows.

[Source](https://...) · [Source](https://...)

## Algorithms

| ID | Use | Current | Destination | Next step |
|---|---|---|---|---|
| A1 | ... | ... | ... | ... |

## A1  Title naming the current algorithm, the destination, or both

Use · Status · Owning team

(six slots, below)

## Protocol constraints

### K1  Declarative title

## Scope and limits

**What stays and why.** ...
```

Status is one of: *Start now*, *Provider dependency*, *Device dependency*, *Contract dependency*, *Network dependency*, *Renew by DATE*.

Order rows by what the team can finish alone first, then by dependency.

## A finding: opening plus six slots

One page, at most 580 words without links and sources. Start with an opening paragraph of two or three plain sentences: what the user or system does, which algorithm protects it, and why that has to change. Then these slots, in this order, each one paragraph.

**Current operation.** Name the function that chooses or enforces the algorithm, what goes in, what comes out and what a failed check does. List every check the value passes, in order, since each must accept the new form. List every mode the function supports and what each one sends. Include the locked dependency version when the dependency makes the choice.

**Recommendation.** Say what to replace and with what, then why. Name a specific algorithm and parameter set. If it is a candidate and not proven here, say so and name who has to support it. When hybrid and standalone are both realistic, give one sentence on each and leave the choice to the team.

**Start now.** The first deliverable the team can produce without waiting for anyone, or the exact artifact to request from a named party. Say what to do if they cannot provide it.

**Transition.** The rollout order. It must cover:
- the reader or verifier that accepts the new form goes out first, on every instance and on the rollback build
- new public keys or key identifiers are visible to verifiers before anything is signed with them, including verifiers holding a cached key set
- then producers switch, and old items in flight finish
- every method the change removes, including a sound one, is shown to be unused by logs or by the sender's settings before it is removed
- a stored value rewritten during use, such as a password hash at login, is replaced only if it still equals the value that was read, so a reset at the same moment wins
- rollback at any point goes to a build that reads both forms
- which other row must finish first, when both depend on the same key, record or credential
- what ends the overlap. Old *signing* keys go when the last item they signed has expired, for every kind of item and every client that uses the key. Old *decryption* keys and readers stay until every row, replica, backup and retained message that needs them is gone or converted and checked

**Compatibility.** What gets bigger, slower or rejected: key, signature and encoded sizes against the actual limit in the code, cost to verify or hash, and gas or memory where relevant. Take limits from the configuration the production image uses. Name what must stay unchanged, including normalization and encoding where the application constructs the bytes. For a version change explain whether a smaller supported change achieves the same result, and when to remove temporary overrides.

**Proposed check.** Four results:
- a valid new item is accepted
- an altered or wrong-context item is refused, and the refusal is final, with no retry through the old method
- after retirement, the old algorithm or old key is refused *on its own*, shown by trying it, including in a process that has been running since before the change
- what the team does if a legitimate item fails, as a proven recovery step (below)

Proving that the new key works does not prove that the old one stopped working. Any old key, owner or recovery path that can still authorize alone keeps the old algorithm in force.

When signatures count toward an approval, give the number required, in the code and as configured. Say whether one signature is enough to submit and how many are needed to execute. Cover one and more than one in the check.

A condition such as "when no old items appear" needs something that records it today. If nothing does, adding that record is part of *Start now*.

**Recovery steps.** Include every instruction to restore, retry or use an alternative after failure. Keep business operations outside the guide. If the cryptographic change leaves a pending action in an unknown state, stop before any repeat and identify the evidence needed to resume. People follow it when the normal way is already broken, so a step that sounds sensible and cannot be done is the most harmful sentence in the report.

Trace each one in the code from the moment of failure:
1. Who does it: the user, an administrator, an operator, a provider?
2. What do they sign in or sign with at that moment? If it is the thing that just failed, or is checked by the same function, the step is impossible.
3. Which route, screen or contract call accepts it? Check that it exists, that it is not hidden or refused in this state, and that it accepts a second attempt.
4. How many approvals does it need, at every threshold the code allows, and do that many working keys remain?
5. Does it cover everything affected? Look at each place value or data is held, including accounts a provider holds for the user.
6. What does it delete or replace that something else still needs?
7. Does it work at every stage: before the change is complete, halfway through, and after the old method is gone? A leak or a failure does not wait for the rollout to finish. If a step needs something a later stage builds, say what to do until then.
8. What comes back? A restored backup or an older image also brings back old settings, keys, counts and client choices. Name each and say what to correct before traffic returns.
9. Which states can the affected record or service be in when failure is detected? For each distinct outcome trace the actor who still has authority, including after a handoff. Existence of a client method proves neither availability nor permission.
10. Is the fallback available? Identify the exact retained artifact, required settings and who can retrieve it. A build recipe alone proves none of these. If unverified, make retention and a successful rehearsal with representative data a prerequisite before switching.

A step for a leaked or lost key, or for a restored backup, is a recovery step too.

If no step passes, say whether recovery is impossible or unverified, for example "There is no proven way back after this point." Then make building and rehearsing one the first deliverable in *Start now*, ahead of the change that needs it. Never fill the gap with a plausible action.

Record each step in `OUT/recovery.tsv`, no header, seven cells separated by tabs: `row`, `the sentence exactly as printed`, `who`, `what they use, and why it still works after the failure`, `path · lines of the code that accepts it` (several separated by `;`), `what it covers and what it does not`, `before: ... | during: ... | after: ...`, naming any state where the actor, available artifact or outcome changes and what happens instead. For a step a provider performs, the fifth cell is the link that says they do. Use `NONE` for an explicit point of no return. For a proposed path cite the code it will extend and identify the prerequisite in the report. Distinguish an unknown path from a proven impossibility.

```text
F1	If a valid release is refused, stop the rollout and keep the running image.	release engineer	rollout console; it does not use the image signature	cloud/rollout/pause.py · 20–41	all units not yet updated; updated units already run a valid image	before: works, all units run the old image | during: works, each unit keeps its own image | after: works, only for images signed with the new key
```

**Key life.** A migration adds, replaces and retires keys, and most of the harm comes from a key somebody forgot. For each finding list every key, secret or credential it adds, replaces, retires or keeps as a way back, including spare ones. Answer in the code:
1. *Names.* Every setting, field or file that can load it. Old aliases and fallbacks count: a key removed under one name and still loaded under another is still in use.
2. *Users.* Every program that uses it, including workers, scripts and test tools, and everything it signs, opens or pays for beyond this row. Then every system outside this repository that receives, verifies or opens the same token, message or file. Follow where each client and proxy sends it. An outside system has to accept the new form before the switch, count toward retirement and be told of a leak; ask its owner what the code cannot show.
3. *Holds.* What stays behind when it goes: money for fees, roles, stored data, sessions, records that name it.
4. *Arrives.* How a new secret reaches each holder. A new secret sent under the method being replaced is exposed like the old one.
5. *Copy.* Who keeps a spare, where, and until when. If a recovery step needs the old key after removal, a step must save it before removal. Try a spare once before relying on it.
6. *Leak or loss.* What disables this key alone, for the new key as well as the old. Follow the existing rotate or revoke action and see which records it changes: it does not know about a new key field until someone adds it.
7. *End.* The order: move what it holds, stop its users, remove every name, then show it is refused.

Print the needed steps in the finding, usually in *Transition*; one sentence can answer several questions. Leave out what does not apply. For an outside holder, ask about copy, leak and end together. For each outside verifier establish how it can stop accepting a compromised key, how long this takes and how rejection is observed with a previously populated cache. If unknown, request evidence and require a demonstration before relying on that capability. Check all readers against the mixed key set before publishing a new key, including during emergency replacement. Record each key in `OUT/keys.tsv`, no header, ten cells separated by tabs: `row`, `key`, `names` (separated by `;`, with `!NAME` for a similar name that is not this key, `-` when no setting or field loads it, or `PROPOSED: description` for a future key with no loader yet), `path · lines of every user` (separated by `;`; `folder/*` is allowed; a link when a provider holds it), `systems outside this repository that use it, or none: reason`, `what it holds or controls`, then the exact printed sentence for `arrives`, `copy`, `leak` and `end`, or `N/A: reason`. A finding with no key gets three cells: `row`, `NONE`, `reason`.

```text
F1	old release signing key	RELEASE_KEY; RELEASE_KEY_FILE; !RELEASE_KEYBOARD	tools/release/sign.py · 12–30; tools/nightly/*	field sensors and the factory recovery tool verify with it	signs releases and nightly builds	N/A: existing key	The release lead keeps one sealed copy until the last unit reports the new bootloader.	If the key leaks, publish a manifest that blocks releases signed with it.	Remove both settings after the nightly job has switched, then confirm that a unit refuses the old signature.
```

**Four kinds of row need more.**

- *Limit.* Give the cap and its source. Count every writer that ever used the key, including failed writes, earlier deployments and uses elsewhere. Renewal starts at the cap minus the highest plausible past use, minus a margin for peak traffic during the change. The count must survive restarts, rollbacks and restored backups. If past use cannot be bounded, stop encrypting with that key and keep it for reading. Test two writers with one use left, then restart, roll back and restore. Identifiers that refer to the same key share one allowance. State the rule for the interval before the replacement is ready.
- *Reading old data after a key change.* Say how a reader tells the generations apart, how unlabelled items map to a key, and that a failure is never retried by guessing another key. Authenticate the label together with the ciphertext. Check it by restoring a backup that holds one old and one new item.
- *Connection.* For each client, say how it decides between encrypted and plain, what it does when the setting is absent, and whether it can fall back to plain or unverified; the row covers only routes that are encrypted, and closes for the others. Name every address it may dial, including ones a server hands back, and every other client of that server, such as migrations and scripts. A client offers three separate lists: key-exchange groups with their key shares, handshake signatures, and certificate signatures. Compare each at both versions. Change one at a time and record what was offered and what was chosen, from the old and new build. Check that the application still works, not only that the handshake succeeds. An unchanged result closes the question for that route.
- *Owner or credential that grants control.* Say who holds the new key and on what device. List everything the old one still controls. Prove the recovery path by using it before a sole owner changes, and test a new owner on a spare account, since it has no authority on the real one until it is added. Cover each approval threshold the code allows. A change recorded on a blockchain is not undone by a rollback build.

Then one line of links, each opened during the review, and the sources:

```markdown
[Source name](https://...) · [Source name](https://...)

**Source evidence**

- path/from/root/file.ts · 31–41, 55–63
```

## Constraints and scope notes

A constraint is at most 160 words: the fixed rule, the function that computes it, what it is bound to (account, role, chain, session or pending request), what breaks if it changes, and the comparison to run during the named row's migration. Group callers only when they enforce the same rule. Include scripts and test clients. Say how to tell a failure here from a failure in the migrating row, and which weaker variant must never be used as a fallback. Give one changed or missing input and the exact point of refusal. Say what change would reopen this constraint. Name the row ID and add links and source evidence.

A scope note is one bold sentence and at most 70 words, with source evidence. Use it for methods that stay, algorithms the code does not reveal, and whether RSA was found. Finish with what the review could not see.

## Worked example

> ## F1  Move firmware signatures from RSA-2048 to ML-DSA-65
>
> Firmware updates · Device dependency · Device platform
>
> Field sensors install an update only if its RSA-2048 signature is valid. Sensors stay in service for fifteen years, so a signature scheme that a quantum computer could forge will still be guarding installs late in their life.
>
> **Current operation.** `verify_image` in the bootloader hashes the image with SHA-256 and checks a 256-byte signature against one key compiled into ROM. A failed check leaves the running image in place.
>
> **Recommendation.** Replace RSA-2048 with ML-DSA-65 for firmware images. A forged signature here means control of the device. ML-DSA-65 is standardized; the bootloader's crypto library does not support it yet, so this is the target for the next hardware revision and a candidate for field upgrades.
>
> **Start now.** Build a bootloader for a bench unit with an ML-DSA-65 verifier and record flash, stack and verification time. If it does not fit, ask the chip vendor for ROM support dates and evaluate LMS.
>
> **Transition.** Ship the dual-key bootloader first, signed with RSA, to every unit and to the factory recovery image. Confirm that units report the new key identifier before signing a release with it. Sign releases with both schemes until the last unit reports the new bootloader.
>
> **Compatibility.** The signature grows from 256 to 3,309 bytes and the public key from 270 to 1,952. The image header reserves 512 bytes, so it needs a new version. The SHA-256 image hash in the release manifest stays.
>
> **Proposed check.** Install a release signed with ML-DSA-65. Refuse one with a changed byte, and confirm the bootloader does not then try its RSA signature. After RSA is disabled, refuse a correctly RSA-signed image. If a valid release is refused, stop the rollout and keep the running image.

The same review also saw that sensors retry downloads through a second mirror. A migrated signature travels that path too, but no algorithm changes there: ledger only. The manifest's SHA-256 hash became constraint K1 under F1.

## Wording

Write for an engineer who has never seen the investigation. Explain a term before relying on it. Prefer names from the code to abstractions such as "accepted profile" or "suitable alternative". Separate what the code proves from what production may do. No scores, invented deadlines or claims of compliance. Mention published deadlines only where they bind the row, or on request.

## Ledger

`ledger.tsv` has no header. Each line is `path pattern<TAB>families or *<TAB>home<TAB>reason`. Home is a finding ID, a constraint ID, `SCOPE` or `OUT`. The first matching line wins, so put specific patterns first. `*` matches across folders.

```text
boot/verify*	rsa,hash	F1	image signature check
tools/release/*	hash	K1	manifest hash
cloud/*	jwt	SCOPE	shared-secret sessions
*/test/*	*	OUT	fixtures only
```

For each distinct package and version from `deps.tsv`, add a line with the exact first two cells `dep:name@version` and `package`, then a home and a reason covering all matching locations. Trace each reachable caller even when the package repeats. A dependency name or checksum alone does not prove use. For example, `dep:example-signer@1.2.0` might be OUT when only a test harness imports it.

The renderer lists hits with no home. An `OUT` reason says what the code does. Never use a catch-all for production folders: it hides missed rows.
