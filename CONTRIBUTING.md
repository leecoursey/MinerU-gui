# Contributing

Thank you for helping improve MinerU Archival GUI.

## Project direction

The primary workflow is deliberate, local, one-document-at-a-time archival extraction. Features that make this workflow safer, clearer, or more portable are welcome. Bulk queues, hosted multi-user operation, and large-scale LLM ingestion pipelines are outside the core scope unless they can remain optional and do not complicate the archival workflow.

## Before opening a change

1. Search existing issues.
2. Open an issue for substantial features or behavior changes.
3. Do not attach private documents, generated job JSON, logs containing document names, or model files.
4. Keep MinerU-specific behavior compatible with a documented upstream version.

## Pull requests

- Create a focused branch and pull request.
- Explain the user-facing behavior and how it was tested.
- Update documentation for configuration or workflow changes.
- Keep runtime data out of commits.
- Confirm `docker compose config` succeeds.
- Confirm Python source compiles inside a compatible MinerU container.

By contributing, you agree that your contribution is licensed under the repository's Apache-2.0 license.
