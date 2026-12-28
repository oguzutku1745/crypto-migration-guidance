# Maintainer release checklist

1. Confirm ownership, licensing and the public display name. Enable [GitHub private reporting](https://docs.github.com/en/code-security/security-advisories/working-with-repository-security-advisories/configuring-private-vulnerability-reporting-for-a-repository) and check the link in the security policy from a second account.
2. Confirm that the version in `plugin.json`, changelog, release notes and archive names agree. Read the diff of the skill, including the scripts. Update the package inventory deliberately when files change.
3. Start from a clean checkout. Follow the [validation steps](../README.md#validate-and-package). Regenerate the example and inspect every PDF page and source link. Verify the public revision with `tools/example.py --repo` and a local clone.
4. Require the GitHub Actions matrix to pass for the exact release commit. Download the candidate artifacts from that run. Verify the checksum file and inspect both archive listings. The example and private review evidence must stay outside both ZIPs.
5. In GitHub Releases, create a draft for the reviewed commit. Use tag `v1.0.0-rc.26`, mark it as a pre-release and attach the two ZIPs plus `SHA256SUMS`. Adapt the [draft notes](releases/1.0.0-rc.26.md) using absolute links to the tagged commit.
6. Test the plugin ZIP in a compatible host with the documented runtime. Check discovery, one public example and output location. Obtain maintainer approval before publishing. Directory submission is a separate process with its own identity, validation and review requirements.

Archive hashes verify consistency with the provided checksum list. Record or sign the checksum through a trusted channel if publisher authentication is required. Rebuilds on different compression libraries can differ. Compare extracted files when checking source equivalence.
