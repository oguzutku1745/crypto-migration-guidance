# RealWorld Go + Gin · Password storage

Cryptographic migration guide · public example · de2be2ab883217c609a22b3872f200d9fad9cfb9 · 28 December 2026

## Decision brief

Registration and password changes use the same bcrypt writer. Changing that writer first would leave an older login service unable to verify new records. Start with the reader and prove it works across a mixed deployment.

**A1  Count formats before changing a password.** Inventory stored formats and active writer versions. Keep passwords, verifier strings and user identifiers out of telemetry.

**A1  Prove that a password change wins a race.** Pause an upgrade after it reads an old record. Change the password, resume the upgrade and require the newer credential to remain in force.

**A1  Set a measurable retirement condition.** Include dormant accounts and restored backups in the count. A week of new logins cannot establish that every old record has gone.

This is a worked example for one decision in a public demonstration application. It illustrates the report format and a proposed rollout. It does not establish production behavior, independent approval or a successful migration.

[Public repository](https://github.com/realworld-apps/golang-gin-realworld-example-app/tree/de2be2ab883217c609a22b3872f200d9fad9cfb9) · [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) · [RFC 9106](https://www.rfc-editor.org/rfc/rfc9106.html)

## Algorithms

| ID | Use | Current | Destination | Next step |
|---|---|---|---|---|
| A1 | User passwords | bcrypt, DefaultCost | Argon2id, 64 MiB, 3 passes | Test mixed records and concurrent changes |

## A1  Move password storage from bcrypt to Argon2id

User sign-in · Start now · Application maintainers

A user must be able to sign in during the change, even when different servers handle registration and login. OWASP treats bcrypt as a legacy choice and recommends a memory-hard method for new password records.

**Current operation.** Registration calls setPassword during validation. UserUpdate calls it when the password field is present. The method rejects empty input, passes the password bytes to bcrypt.GenerateFromPassword with DefaultCost and stores the resulting string in PasswordHash on success. UsersLogin validates the request, looks up the account by email and calls checkPassword. A comparison error stops the login before the handler sets the user context.

**Recommendation.** Benchmark Argon2id version 19 using the second RFC 9106 profile with 64 MiB of memory, three passes, four lanes, a fresh random 16-byte salt and a 32-byte output. Store a self-describing encoded record. Bound parameters before allocating memory during verification.

**Start now.** Measure the existing record formats, actual database column capacity and peak concurrent logins. Build and rehearse an independently authorized reset for users who cannot sign in. Demonstrate that operations can retrieve and run a rollback build that reads both formats before enabling new writes.

**Transition.** Deploy both readers everywhere. Select the reader by the stored format and reject malformed or unknown records. Switch registration and password changes together once older writers have drained. After successful legacy verification, compute the new record locally from the submitted password. Update only where the user ID and old hash still match. On conflict discard the result and require fresh authentication. Protect backups of both formats and rehearse a restore that preserves subsequent password changes. Require individual reset and session invalidation for suspected exposure. Resolve dormant accounts through proven resets. Retire bcrypt only after all old writers stop and no live, replicated or restorable legacy record can reappear.

**Compatibility.** The Go bcrypt writer documents a 72-byte limit. The request validators use length tags. Check byte lengths with multibyte inputs and confirm the deployed library version. Never silently truncate input. Sixteen simultaneous hashes at 64 MiB each require 1 GiB before application overhead. Measure queueing and memory pressure under registration and login load.

**Proposed check.** Accept a fresh Argon2id record on every reader. Reject wrong passwords and malformed records without a second algorithm attempt. Race a login upgrade against an explicit change. After retirement verify that a bcrypt-only record is refused by both warm and restarted processes. If a legitimate login fails, pause migration for the account because no independent recovery is proven.

[OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) · [RFC 9106 §4](https://www.rfc-editor.org/rfc/rfc9106.html#section-4) · [Go bcrypt](https://pkg.go.dev/golang.org/x/crypto/bcrypt) · [Model](https://github.com/realworld-apps/golang-gin-realworld-example-app/blob/de2be2ab883217c609a22b3872f200d9fad9cfb9/users/models.go) · [Handlers](https://github.com/realworld-apps/golang-gin-realworld-example-app/blob/de2be2ab883217c609a22b3872f200d9fad9cfb9/users/routers.go) · [Validators](https://github.com/realworld-apps/golang-gin-realworld-example-app/blob/de2be2ab883217c609a22b3872f200d9fad9cfb9/users/validators.go)

**Source evidence**

- users/models.go · 12–28,49–84
- users/routers.go · 69–105,106–141,164–197
- users/validators.go · 12–45,47–63,88–108

## Scope and limits

**Only the password path was traced.** This example follows the user model, input validators and HTTP handlers at the linked revision. It makes no claim about tokens, TLS, RSA, unrelated dependencies or the project as a whole. It contains no copied application source or account data.

- users/models.go · 49–84
- users/routers.go · 69–141,164–197

**DefaultCost comes from the build.** The application selects the library constant. Inspect the version actually linked and the costs embedded in retained hashes before estimating migration throughput. A current package reference cannot identify historical parameters.

- users/models.go · 49–84

**Operational prerequisites remain open.** No server, database or recovery procedure was run. Deployment topology, memory limits, backup retention and reset capabilities are unknown. The example uses proposed team responsibilities and proposed tests. A complete review would also need a repository-wide inventory and independent evidence checks.
