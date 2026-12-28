# Stable release checklist

## Prepare the revision

1. Check the manifest, README, changelog, [release notes](releases/1.0.0.md) and archive names against version `1.0.0`. Review licensing and the publisher name.
2. Confirm that [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/working-with-repository-security-advisories/configuring-private-vulnerability-reporting-for-a-repository) is enabled. Verify the form in [SECURITY.md](../SECURITY.md) from a second account.
3. Follow the [validation steps](../README.md#validate-and-package) in a fresh checkout. Inspect every example PDF page, open the source links and run `python3 tools/example.py --repo /path/to/realworld` against the pinned Git objects.
4. Install each distribution separately in a clean host. Check that the expected skill appears exactly once, then run the inventory and render the public example outside the source tree.

## Prepare the GitHub release

1. Wait for all three Python jobs on the exact commit intended for release. If a branch was merged, use the successful run for the resulting commit on main.
2. Download `crypto-migration-guidance-v1.0.0` from that run. Inspect both archive listings and verify `SHA256SUMS` in the extracted directory. Keep the two ZIPs and their checksum list from the same build.
3. Create a draft with the title **Cryptographic Migration Guidance v1.0.0** and target the verified commit. Use tag `v1.0.0` and leave the pre-release checkbox clear. Paste the versioned release notes and attach both ZIPs and `SHA256SUMS`. Do not attach private evidence or the outer Actions artifact.
4. Publish only after maintainer approval. Download and verify the published assets, then check the tagged documentation links. Plugin directory submission has a separate review process.

Checksums show consistency with the supplied list. Keep a trusted copy or sign the list separately when publisher authentication is needed. Different compression libraries can produce different archive hashes for identical files.
