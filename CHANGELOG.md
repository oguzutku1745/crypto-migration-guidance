# Changelog

## 1.0.0 · First stable release

[Release notes](docs/releases/1.0.0.md)

### Migration reports

- Trace cryptographic decisions to a fixed Git revision. Each finding identifies the current method, a proposed replacement, the first action, compatibility requirements and retirement checks.
- Account for locked dependency versions and each pinned runtime stage, including later stages of a container build.
- Record protocol constraints, key ownership, recovery prerequisites and limits of the available evidence.
- Detect stale key and recovery verdicts when the commit, finding or supporting evidence changes.
- Render PDF, HTML and Markdown from the same report draft.

### Distribution

- Build standalone and OpenAI plugin ZIPs from one source directory, with SHA-256 checksums.
- Validate package contents, extracted installations and the public Go + Gin example in CI.
- Provide installation instructions, an Apache-2.0 license and a private reporting policy.
