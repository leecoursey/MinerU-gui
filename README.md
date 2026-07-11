# MinerU Archival GUI

A locally hosted, one-document-at-a-time web interface for [MinerU](https://github.com/opendatalab/MinerU).

This project grew from a specific use case: making occasional archival scans of older industry references searchable and easier to reuse. It is designed for someone who wants to choose one document, inspect its page count, run MinerU, watch the command output, and review the resulting files. It is not intended to replace high-volume scripting, document pipelines, or bulk conversion systems built for LLM ingestion.

That focus will not suit everyone, and that is intentional. The interface favors a visible, understandable workflow over automation at scale.

## What it provides

- Drag-and-drop processing for one document at a time
- PDF page counting and automatic start/end page ranges
- MinerU backend, method, effort, and advanced controls
- Native MinerU processing-window size control
- Live command output, job status, and persistent recent-job history
- Compact generated-file tree and direct downloads
- Optional successful-job cleanup for uploaded and diagnostic copies
- Persistent light mode and cyberpunk-inspired dark mode
- Windows Explorer integration when started with the Windows script

## Requirements and support scope

This repository provides the GUI layer. It does **not** redistribute MinerU or its models.

You need:

- Docker with Compose support
- A working MinerU container image, normally tagged `mineru:latest`
- Enough memory and disk space for the documents and MinerU models you use
- Optional NVIDIA Container Toolkit support for GPU acceleration

The intended initial platforms are:

- Windows with Docker Desktop/WSL2
- Linux with Docker Engine and Docker Compose

macOS Docker operation is not currently tested or supported here. Consult MinerU's own platform documentation before trying it.

## Install MinerU first

Follow the upstream [MinerU installation and Docker instructions](https://github.com/opendatalab/MinerU). Confirm the image is available:

```text
docker image inspect mineru:latest
```

If your image has another name, copy `.env.example` to `.env` and change `MINERU_IMAGE`.

## Start on Windows

CPU-compatible Pipeline mode:

```powershell
.\start.ps1
```

NVIDIA GPU mode:

```powershell
.\start.ps1 -Gpu
```

The Windows script also starts a localhost-only helper used by **Open File Location**.

## Start on Linux

```sh
chmod +x start.sh stop.sh
./start.sh
```

For an NVIDIA GPU:

```sh
./start.sh --gpu
```

Then open <http://localhost:8090>. The Windows-only **Open File Location** helper is unavailable; files remain downloadable in the interface and accessible under `data/outputs`.

## Direct Docker Compose commands

CPU-compatible configuration:

```text
docker compose up --build -d
```

NVIDIA configuration:

```text
docker compose -f compose.yaml -f compose.gpu.yaml up --build -d
```

The port is bound to `127.0.0.1` by default because this application has no user authentication and is intended for local use.

## Data and privacy

Documents stay in the local `data` directory mounted into the container:

- `data/uploads` — working input copies
- `data/outputs` — MinerU results
- `data/jobs` — job metadata and captured command output
- `data/staging` — temporary files used for page inspection

The default successful-job cleanup removes the GUI's uploaded working copy and MinerU diagnostic `layout.pdf`, `middle.json`, and `model.json` files. Markdown, referenced images, `origin.pdf`, and content-list JSON files remain. Failed and cancelled jobs retain their source for diagnosis.

Never commit `data/`. It is ignored by Git.

## Stop and update

Windows:

```powershell
.\stop.ps1
```

Linux:

```sh
./stop.sh
```

To update the GUI, pull the new source and run the appropriate start command again. Back up `data/` before major upgrades.

## Troubleshooting

- **`mineru:latest` not found:** install/build MinerU first or set `MINERU_IMAGE` in `.env`.
- **GPU is unavailable:** verify the NVIDIA driver and container toolkit, or start without the GPU override and choose Pipeline in the GUI.
- **Port 8090 is busy:** set `GUI_PORT` in `.env`.
- **Open File Location does nothing:** it is a Windows-only convenience and requires `start.ps1`; use `data/outputs` directly otherwise.
- **First run is slow:** MinerU may need to initialize or obtain models according to its configuration.

## Project status

This is an early `0.1.x` project extracted from a working personal installation. Treat releases as experimental until they have been exercised across the published Windows/Linux test matrix.

See the [product roadmap](ROADMAP.md) for current priorities, release-readiness goals, and explicit non-goals. Roadmap stages describe intended outcomes rather than promised dates.

## MinerU attribution

This project is an independent GUI that invokes MinerU. It is not affiliated with or endorsed by the MinerU maintainers. MinerU is governed by its own [license and additional terms](https://github.com/opendatalab/MinerU/blob/master/LICENSE.md), including attribution requirements for online services. Review those terms for your use case.

## Contributing and security

See [ROADMAP.md](ROADMAP.md), [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

The GUI source in this repository is licensed under Apache License 2.0. MinerU and its models are separate works governed by their respective terms.
