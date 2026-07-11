# Product Roadmap

MinerU Archival GUI is a focused, local interface for processing one archival document at a time. This roadmap describes intended outcomes rather than promised release dates. Priorities may change in response to MinerU releases, platform testing, and feedback from people using the archival workflow.

## Guiding principles

- Keep the primary workflow understandable: choose one document, inspect it, process it, and review the result.
- Prefer MinerU's native command-line options and environment settings over reimplementing its processing behavior.
- Keep documents and job data local by default.
- Make storage use, cleanup, and failures visible to the user.
- Add optional capability without turning the interface into a bulk-processing system.
- Support configurations only after they can be tested and documented honestly.

## 0.1 — Working foundation

Status: available

- One-document drag-and-drop workflow
- PDF page counting and automatic page-range controls
- Basic and advanced MinerU controls with plain-language help
- Native processing-window size configuration
- Live command output and copy-to-clipboard support
- Persistent recent-job records and deleted-job tombstones
- Generated-file tree, direct downloads, and Windows folder opening
- Optional cleanup of uploaded sources and diagnostic artifacts after success
- CPU-compatible and optional NVIDIA GPU Docker Compose configurations
- Windows and Linux startup scripts
- Localhost-only default binding and persistent dark mode

## 0.2 — Installation and portability

Goal: make first-run setup easier for people who already use, or are prepared to install, MinerU through Docker.

- Add a startup preflight that checks Docker, Compose, the configured MinerU image, port availability, and data-directory access
- Present clearer errors when the MinerU image or models are unavailable
- Document tested MinerU versions and known compatibility limits
- Exercise and document Windows CPU, Windows NVIDIA, Linux CPU, and Linux NVIDIA configurations
- Improve update instructions while preserving the local `data` directory
- Decide on a practical non-Windows alternative to Open File Location
- Add installation screenshots and a short first-run walkthrough

## 0.3 — Reliability and storage

Goal: make long archival jobs easier to trust, diagnose, and maintain.

- Improve interrupted-job recovery and restart messaging
- Record application and MinerU version information with each job
- Add disk-space checks before starting a job
- Show retained and cleaned storage totals after completion
- Add configurable retention for job logs and deleted records
- Provide an explicit command-log download
- Improve cancellation reporting and partial-output handling
- Add automated tests for path safety, cleanup behavior, persistence, and failed jobs

## 0.4 — Archival workflow improvements

Goal: improve the usefulness of completed one-off extractions without introducing a queue or bulk pipeline.

- Generate a compact job manifest with source name, page range, settings, versions, output list, sizes, and checksums
- Allow optional notes, reference identifiers, and tags on a job
- Add a clear “archive this result” download containing selected retained outputs and the manifest
- Offer simple Markdown and extracted-image previews where safe and practical
- Surface OCR or parsing warnings in a short completion summary
- Make cleanup choices easier to understand through named retention profiles
- Review keyboard navigation, screen-reader labels, contrast, and responsive behavior

## 1.0 — Stable local release

Goal: establish a supportable, documented baseline for the focused archival use case.

- Publish a tested operating-system and MinerU compatibility matrix
- Define upgrade and job-record migration behavior
- Complete security and filesystem-boundary review
- Provide reproducible release validation and versioned release notes
- Document backup, restore, uninstall, and recovery procedures
- Resolve high-severity accessibility and data-loss issues
- Maintain a stable configuration format within the 1.x release line

## Possible later work

These items require evidence of demand and a maintainable implementation:

- Tested macOS support when the upstream MinerU deployment path permits it
- Additional interface languages
- Optional checks for newer GUI and compatible MinerU releases
- A platform-neutral local-folder integration

## Explicit non-goals

The core project does not plan to become:

- A bulk document queue or watched-folder processor
- A distributed or multi-user processing service
- A public internet-facing MinerU host
- A document ingestion pipeline for vector databases or LLM systems
- A replacement for MinerU's CLI, API, or upstream WebUI

Requests in these areas may be declined or kept outside the core project even when they are technically possible. Small optional features are welcome when they preserve the one-document archival workflow and do not complicate local installation or maintenance.

## Proposing roadmap changes

Open a feature request describing the archival use case, the user-visible outcome, and how the proposal stays compatible with the project's scope. A roadmap item indicates direction, not a guaranteed release or delivery date.
