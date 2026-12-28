# Changelog

## 1.0.0-rc.26 · Release candidate

[Release notes](docs/releases/1.0.0-rc.26.md)

### Changes from rc.25

- Key and recovery verdicts now include review IDs derived from the commit, table row, finding and corresponding evidence. Changed inputs invalidate the affected verdicts.
- The scanner records all runtime locations, including later stages in a build file. The runtime checker rejects missing stages, duplicate assignments and inconsistent version pairs.
- Go module checksums ending in `/go.mod` map to the underlying module version.
- Report validation requires a decision for every distinct locked package version and checks for incomplete migration rows.

### Distribution

- Added standalone and OpenAI-compatible plugin builds, SHA-256 checksums and a GitHub Actions workflow.
- Added a scoped RealWorld Go + Gin example in Markdown, HTML and PDF.
- Added installation instructions, Apache-2.0 licensing and a private reporting policy.
