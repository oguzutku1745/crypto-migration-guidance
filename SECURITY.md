# Security policy

## Supported version

Report security issues against the latest stable 1.0.x release. Include the version and exact commit or archive checksum. If the problem affects an older version, say whether it also occurs on the current release. There is no separate backport commitment.

## Report privately

Use [Report a vulnerability](https://github.com/oguzutku1745/crypto-migration-guidance/security/advisories/new) when GitHub private reporting is enabled. If the form is unavailable, open a public issue titled “Private reporting channel requested” with no technical details. Wait for the maintainer to arrange a private channel before sharing evidence.

For a problem in a project you assessed, use that project's own private reporting process. Keep any separate private note with the responsible team.

Include only what the maintainer needs to reproduce the behavior safely.

- Skill version, host, OS, Git and Python versions.
- Expected and actual results, impact and which step produced them.
- A small synthetic fixture and redacted output where possible.

Never attach live keys, real credentials, confidential repositories, private notes, production logs or unredacted reports. Do not test against live third-party systems.

## Handling a report

The maintainer should acknowledge receipt in the private channel, reproduce the issue with synthetic data, agree on disclosure timing and publish remediation guidance when a fix is available. No response deadline is guaranteed.

Examples worth reporting include unexpected writes to a reviewed checkout, private data in external requests, package contamination and stale verdicts accepted as current. Use ordinary issues for documentation corrections and nonsensitive feature requests.
