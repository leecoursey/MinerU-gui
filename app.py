from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import signal
import subprocess
import threading
import time
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pypdf import PdfReader


BASE = Path(os.getenv("MINERU_GUI_DATA", "/data")).resolve()
UPLOADS = BASE / "uploads"
OUTPUTS = BASE / "outputs"
JOB_RECORDS = BASE / "jobs"
STAGING = BASE / "staging"
for directory in (UPLOADS, OUTPUTS, JOB_RECORDS, STAGING):
    directory.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".docx", ".pptx", ".xlsx"}
jobs: dict[str, dict[str, Any]] = {}
jobs_lock = threading.Lock()

APP_VERSION = "0.1.0"
OPEN_FOLDER_ENABLED = os.getenv("MINERU_GUI_OPEN_FOLDER", "false").lower() == "true"
app = FastAPI(title="MinerU Archival GUI", version=APP_VERSION, docs_url=None, redoc_url=None)
app.mount("/assets", StaticFiles(directory="/app/static"), name="assets")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_name(name: str) -> str:
    cleaned = Path(name).name.replace("\x00", "").strip()
    return cleaned or "document.pdf"


def public_job(job: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in job.items() if key not in {"process", "input_path", "output_path"} and not key.startswith("_")}


def persist_job(job: dict[str, Any]) -> None:
    data = {key: value for key, value in job.items() if key != "process" and not key.startswith("_")}
    target = JOB_RECORDS / f"{job['id']}.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)


def update_job(job_id: str, **values: Any) -> None:
    snapshot = None
    with jobs_lock:
        if job_id in jobs:
            jobs[job_id].update(values)
            snapshot = dict(jobs[job_id])
    if snapshot is not None:
        persist_job(snapshot)


def count_document_pages(path: Path) -> tuple[int | None, str]:
    suffix = path.suffix.lower()
    try:
        if suffix == ".pdf":
            return len(PdfReader(str(path)).pages), "pages"
        if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
            return 1, "page"
        if suffix in {".tif", ".tiff"}:
            from PIL import Image
            with Image.open(path) as image:
                return getattr(image, "n_frames", 1), "pages"
        if suffix == ".pptx":
            from pptx import Presentation
            return len(Presentation(str(path)).slides), "slides"
        if suffix == ".xlsx":
            from openpyxl import load_workbook
            workbook = load_workbook(str(path), read_only=True, data_only=True)
            count = len(workbook.sheetnames)
            workbook.close()
            return count, "sheets"
        if suffix == ".docx":
            import re
            with zipfile.ZipFile(path) as archive:
                properties = archive.read("docProps/app.xml").decode("utf-8", errors="ignore")
            match = re.search(r"<Pages>(\d+)</Pages>", properties)
            return (int(match.group(1)), "pages") if match else (None, "pages")
    except Exception:
        pass
    return None, "pages"


def cleanup_staging(max_age_seconds: int = 86400) -> None:
    cutoff = time.time() - max_age_seconds
    for path in STAGING.iterdir():
        try:
            if path.is_dir() and path.stat().st_mtime < cutoff:
                shutil.rmtree(path, ignore_errors=True)
        except OSError:
            continue


def flatten_office_output(output_root: Path) -> None:
    """Remove MinerU's redundant <document>/office nesting for Office inputs."""
    office_dirs = [path for path in output_root.glob("*/office") if path.is_dir()]
    if len(office_dirs) != 1:
        return
    office_dir = office_dirs[0]
    for source in office_dir.iterdir():
        destination = output_root / source.name
        if destination.exists():
            continue
        shutil.move(str(source), str(destination))
    parent = office_dir.parent
    office_dir.rmdir()
    if not any(parent.iterdir()):
        parent.rmdir()


def load_persisted_jobs() -> None:
    loaded_ids: set[str] = set()
    for record_path in JOB_RECORDS.glob("*.json"):
        try:
            data = json.loads(record_path.read_text(encoding="utf-8"))
            job_id = str(data.get("id", ""))
            if not re.fullmatch(r"[a-f0-9]{12}", job_id):
                continue
            loaded_ids.add(job_id)
            data["process"] = None
            output_path = Path(data.get("output_path", OUTPUTS / job_id))
            if data.get("status") == "deleted":
                jobs[job_id] = data
                continue
            if not output_path.is_dir():
                data.update(status="deleted", deleted_at=now(), deletion_reason="Output folder is missing", process=None)
                persist_job(data)
                jobs[job_id] = data
                continue
            if data.get("status") in {"queued", "running"}:
                data.update(status="interrupted", finished_at=now(), process=None)
                data["log"] = (data.get("log", "") + "\nInterrupted because MinerU Local restarted.\n")[-200_000:]
                persist_job(data)
            jobs[job_id] = data
        except Exception:
            continue

    # Recover older output folders created before job metadata persistence existed.
    for output_path in OUTPUTS.iterdir():
        if not output_path.is_dir() or not re.fullmatch(r"[a-f0-9]{12}", output_path.name) or output_path.name in loaded_ids:
            continue
        job_id = output_path.name
        upload_dir = UPLOADS / job_id
        input_files = [path for path in upload_dir.iterdir() if path.is_file()] if upload_dir.is_dir() else []
        input_path = input_files[0] if input_files else upload_dir / "Recovered document"
        filename = input_path.name
        page_count, count_unit = count_document_pages(input_path) if input_path.is_file() else (None, "pages")
        generated_count = sum(1 for path in output_path.rglob("*") if path.is_file())
        created_at = datetime.fromtimestamp(output_path.stat().st_mtime, timezone.utc).isoformat()
        data = {
            "id": job_id, "filename": filename, "status": "completed" if generated_count else "interrupted",
            "created_at": created_at, "started_at": None, "finished_at": created_at, "exit_code": None,
            "log": "Recovered from an existing output folder after job persistence was enabled.\n",
            "command": "", "page_count": page_count, "count_unit": count_unit, "block_size": 64,
            "current_batch": 0, "completed_batches": 0, "total_batches": 1,
            "input_path": str(input_path), "output_path": str(output_path), "process": None,
            "settings": {"method": "unknown", "backend": "unknown", "effort": "unknown", "block_size": 64},
            "generated_count": generated_count,
        }
        jobs[job_id] = data
        persist_job(data)


load_persisted_jobs()


def run_job(job_id: str, command: list[str], job_env: dict[str, str]) -> None:
    update_job(job_id, status="running", started_at=now(), command=" ".join(command))
    try:
        with jobs_lock:
            jobs[job_id]["log"] += "\n── MinerU native processing-window run ──\n"
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
            env={**os.environ, **job_env, "PYTHONUNBUFFERED": "1"}, start_new_session=True,
        )
        update_job(job_id, process=process)
        assert process.stdout is not None
        for line in iter(process.stdout.readline, ""):
            window = re.search(r"processing window\s+(\d+)/(\d+)", line, re.IGNORECASE)
            if window:
                update_job(job_id, current_batch=int(window.group(1)), total_batches=int(window.group(2)))
            snapshot = None
            with jobs_lock:
                if job_id not in jobs:
                    return
                jobs[job_id]["log"] = (jobs[job_id]["log"] + line)[-200_000:]
                monotonic_now = time.monotonic()
                if monotonic_now - jobs[job_id].get("_last_persist", 0) >= 2:
                    jobs[job_id]["_last_persist"] = monotonic_now
                    snapshot = dict(jobs[job_id])
            if snapshot is not None:
                persist_job(snapshot)
        code = process.wait()
        with jobs_lock:
            if job_id not in jobs:
                return
            cancelled = jobs[job_id]["status"] == "cancelled"
        if cancelled:
            update_job(job_id, exit_code=code, finished_at=now(), process=None)
            return
        if code != 0:
            update_job(job_id, status="failed", exit_code=code, finished_at=now(), process=None)
            return
        with jobs_lock:
            completed_windows = jobs[job_id]["total_batches"]
        update_job(job_id, completed_batches=completed_windows, process=None)
        with jobs_lock:
            output_root = Path(jobs[job_id]["output_path"])
            input_path = Path(jobs[job_id]["input_path"])
            delete_source = jobs[job_id].get("settings", {}).get("delete_source_after_success", "true") == "true"
            delete_diagnostics = jobs[job_id].get("settings", {}).get("delete_diagnostics_after_success", "true") == "true"
            source_suffix = Path(jobs[job_id]["filename"]).suffix.lower()
            if source_suffix in {".docx", ".pptx", ".xlsx"}:
                flatten_office_output(output_root)
            diagnostics_deleted = 0
            diagnostics_bytes = 0
            if delete_diagnostics:
                diagnostic_suffixes = ("_layout.pdf", "_middle.json", "_model.json")
                for artifact in output_root.rglob("*"):
                    if artifact.is_file() and artifact.name.lower().endswith(diagnostic_suffixes):
                        try:
                            diagnostics_bytes += artifact.stat().st_size
                            artifact.unlink()
                            diagnostics_deleted += 1
                        except OSError:
                            pass
            generated_count = sum(1 for path in output_root.rglob("*") if path.is_file())
            if source_suffix in {".docx", ".pptx", ".xlsx"} and generated_count:
                summary = (
                    f"\nSUCCESS: Office document extraction completed; {generated_count} output files generated.\n"
                    "NOTE: MinerU's 'No valid PDF or image files' and 'missing origin.pdf' warnings refer "
                    "to optional PDF-only parsing/visualization stages and can be ignored for this file.\n"
                )
            else:
                summary = f"\nSUCCESS: Extraction completed; {generated_count} output files generated.\n"
            if diagnostics_deleted:
                summary += f"STORAGE: Removed {diagnostics_deleted} diagnostic files ({diagnostics_bytes / (1024 * 1024):.1f} MB): layout PDF, middle JSON, and model JSON.\n"
            source_deleted = False
            if delete_source:
                try:
                    input_path.unlink(missing_ok=True)
                    try:
                        input_path.parent.rmdir()
                    except OSError:
                        pass
                    source_deleted = not input_path.exists()
                    if source_deleted:
                        summary += "STORAGE: Uploaded source removed after successful extraction.\n"
                except OSError as exc:
                    summary += f"WARNING: Could not remove uploaded source: {exc}\n"
            jobs[job_id]["log"] = (jobs[job_id]["log"] + summary)[-200_000:]
        update_job(job_id, status="completed", exit_code=0, finished_at=now(), process=None, generated_count=generated_count, source_deleted=source_deleted, diagnostics_deleted=diagnostics_deleted, diagnostics_bytes_deleted=diagnostics_bytes)
    except Exception as exc:
        update_job(job_id, status="failed", finished_at=now(), process=None, log=f"Unable to start MinerU: {exc}\n")


@app.get("/")
def index() -> FileResponse:
    return FileResponse("/app/static/index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": APP_VERSION}


@app.get("/api/config")
def config() -> dict[str, Any]:
    return {"open_folder_enabled": OPEN_FOLDER_ENABLED, "version": APP_VERSION}


@app.get("/api/jobs")
def list_jobs() -> list[dict[str, Any]]:
    tombstones = []
    with jobs_lock:
        for job_id, job in list(jobs.items()):
            if job.get("status") != "deleted" and not Path(job["output_path"]).is_dir():
                job.update(status="deleted", deleted_at=now(), deletion_reason="Output folder is missing", process=None)
                tombstones.append(dict(job))
        visible = [public_job(job) for job in sorted(jobs.values(), key=lambda item: item["created_at"], reverse=True)]
    for tombstone in tombstones:
        persist_job(tombstone)
    return visible


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        return public_job(job)


@app.post("/api/inspect", status_code=201)
async def inspect_upload(file: UploadFile = File(...)) -> JSONResponse:
    cleanup_staging()
    filename = safe_name(file.filename or "document.pdf")
    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Unsupported file type")
    token = uuid.uuid4().hex
    stage_dir = STAGING / token
    stage_dir.mkdir(parents=True)
    staged_path = stage_dir / filename
    with staged_path.open("wb") as destination:
        shutil.copyfileobj(file.file, destination)
    page_count, count_unit = count_document_pages(staged_path)
    (stage_dir / "upload.json").write_text(json.dumps({"filename": filename}, ensure_ascii=False), encoding="utf-8")
    return JSONResponse({"upload_token": token, "filename": filename, "page_count": page_count, "count_unit": count_unit}, status_code=201)


@app.post("/api/jobs", status_code=202)
async def create_job(
    file: UploadFile | None = File(None),
    upload_token: str = Form(""),
    method: str = Form("auto"),
    backend: str = Form("hybrid-engine"),
    effort: str = Form("medium"),
    block_size: str = Form("64"),
    start_page: str = Form(""),
    end_page: str = Form(""),
    formula_enabled: str = Form("true"),
    table_enabled: str = Form("true"),
    table_merge_enabled: str = Form("true"),
    image_analysis: str = Form("true"),
    client_side_output: str = Form("false"),
    language: str = Form(""),
    render_timeout: str = Form("300"),
    render_threads: str = Form("3"),
    hybrid_batch_ratio: str = Form(""),
    api_concurrency: str = Form("3"),
    delete_source_after_success: str = Form("true"),
    delete_diagnostics_after_success: str = Form("true"),
) -> JSONResponse:
    staged_path: Path | None = None
    stage_dir: Path | None = None
    if upload_token:
        if not re.fullmatch(r"[a-f0-9]{32}", upload_token):
            raise HTTPException(400, "Invalid inspected upload")
        stage_dir = STAGING / upload_token
        metadata_path = stage_dir / "upload.json"
        if not metadata_path.is_file():
            raise HTTPException(400, "Inspected upload expired; choose the file again")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        filename = safe_name(metadata.get("filename", "document.pdf"))
        candidate = (stage_dir / filename).resolve()
        if stage_dir.resolve() not in candidate.parents or not candidate.is_file():
            raise HTTPException(400, "Inspected upload is unavailable")
        staged_path = candidate
    elif file is not None:
        filename = safe_name(file.filename or "document.pdf")
    else:
        raise HTTPException(400, "Choose a document")
    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Unsupported file type")
    if method not in {"auto", "txt", "ocr"}:
        raise HTTPException(400, "Invalid method")
    if backend not in {"pipeline", "vlm-engine", "hybrid-engine"}:
        raise HTTPException(400, "Invalid backend")
    if effort not in {"medium", "high"}:
        raise HTTPException(400, "Invalid effort")
    boolean_values = {formula_enabled, table_enabled, table_merge_enabled, image_analysis, client_side_output, delete_source_after_success, delete_diagnostics_after_success}
    if not boolean_values.issubset({"true", "false"}):
        raise HTTPException(400, "Invalid advanced on/off setting")
    allowed_languages = {"", "ch", "ch_server", "korean", "ta", "te", "ka", "th", "el", "arabic", "east_slavic", "cyrillic", "devanagari"}
    if language not in allowed_languages:
        raise HTTPException(400, "Invalid OCR language")

    job_id = uuid.uuid4().hex[:12]
    upload_dir = UPLOADS / job_id
    output_dir = OUTPUTS / job_id
    upload_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    input_path = upload_dir / filename
    if staged_path is not None:
        shutil.move(str(staged_path), str(input_path))
        shutil.rmtree(stage_dir, ignore_errors=True)
    else:
        assert file is not None
        with input_path.open("wb") as destination:
            shutil.copyfileobj(file.file, destination)

    page_count, count_unit = count_document_pages(input_path)
    try:
        parsed_block_size = int(block_size)
        if parsed_block_size < 1 or parsed_block_size > 1000:
            raise ValueError
    except ValueError:
        shutil.rmtree(upload_dir, ignore_errors=True)
        shutil.rmtree(output_dir, ignore_errors=True)
        raise HTTPException(400, "Processing window size must be between 1 and 1000 pages")

    try:
        parsed_render_timeout = int(render_timeout)
        parsed_render_threads = int(render_threads)
        parsed_api_concurrency = int(api_concurrency)
        parsed_hybrid_ratio = int(hybrid_batch_ratio) if hybrid_batch_ratio.strip() else None
        if not 1 <= parsed_render_timeout <= 86400 or not 1 <= parsed_render_threads <= 64 or not 1 <= parsed_api_concurrency <= 32:
            raise ValueError
        if parsed_hybrid_ratio is not None and not 1 <= parsed_hybrid_ratio <= 64:
            raise ValueError
    except ValueError:
        shutil.rmtree(upload_dir, ignore_errors=True)
        shutil.rmtree(output_dir, ignore_errors=True)
        raise HTTPException(400, "Invalid advanced numeric setting")

    command = ["mineru", "-p", str(input_path), "-o", str(output_dir), "-m", method, "-b", backend]
    if backend == "hybrid-engine":
        command += ["--effort", effort]
    command += ["--formula", formula_enabled, "--table", table_enabled, "--image-analysis", image_analysis, "--client-side-output-generation", client_side_output]
    if language:
        command += ["--lang", language]
    try:
        requested_start = max(0, int(start_page)) if start_page.strip() else 0
        requested_end = max(0, int(end_page)) if end_page.strip() else ((page_count - 1) if page_count else None)
    except ValueError:
        shutil.rmtree(upload_dir, ignore_errors=True)
        shutil.rmtree(output_dir, ignore_errors=True)
        raise HTTPException(400, "Page numbers must be whole numbers")

    if input_path.suffix.lower() == ".pdf" and page_count:
        requested_end = min(requested_end if requested_end is not None else page_count - 1, page_count - 1)
        if requested_start > requested_end:
            shutil.rmtree(upload_dir, ignore_errors=True)
            shutil.rmtree(output_dir, ignore_errors=True)
            raise HTTPException(400, "Start page must be before the end page")
        command += ["-s", str(requested_start), "-e", str(requested_end)]
        selected_pages = requested_end - requested_start + 1
        total_windows = (selected_pages + parsed_block_size - 1) // parsed_block_size
    else:
        total_windows = 1

    job_env = {
        "MINERU_PROCESSING_WINDOW_SIZE": str(parsed_block_size),
        "MINERU_TABLE_MERGE_ENABLE": table_merge_enabled,
        "MINERU_PDF_RENDER_TIMEOUT": str(parsed_render_timeout),
        "MINERU_PDF_RENDER_THREADS": str(parsed_render_threads),
        "MINERU_API_MAX_CONCURRENT_REQUESTS": str(parsed_api_concurrency),
    }
    if parsed_hybrid_ratio is not None:
        job_env["MINERU_HYBRID_BATCH_RATIO"] = str(parsed_hybrid_ratio)

    job = {
        "id": job_id,
        "filename": filename,
        "status": "queued",
        "created_at": now(),
        "started_at": None,
        "finished_at": None,
        "exit_code": None,
        "log": "Queued…\n",
        "command": "",
        "page_count": page_count,
        "count_unit": count_unit,
        "block_size": parsed_block_size,
        "current_batch": 0,
        "completed_batches": 0,
        "total_batches": total_windows,
        "input_path": str(input_path),
        "output_path": str(output_dir),
        "process": None,
        "settings": {"method": method, "backend": backend, "effort": effort, "block_size": parsed_block_size, "formula": formula_enabled, "table": table_enabled, "table_merge": table_merge_enabled, "image_analysis": image_analysis, "client_side_output": client_side_output, "language": language or "auto", "delete_source_after_success": delete_source_after_success, "delete_diagnostics_after_success": delete_diagnostics_after_success},
    }
    with jobs_lock:
        jobs[job_id] = job
    persist_job(job)
    threading.Thread(target=run_job, args=(job_id, command, job_env), daemon=True).start()
    return JSONResponse(public_job(job), status_code=202)


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str) -> dict[str, Any]:
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        process = job.get("process")
        if job["status"] not in {"queued", "running"}:
            return public_job(job)
        job["status"] = "cancelled"
        job["log"] += "\nCancellation requested…\n"
        snapshot = dict(job)
    persist_job(snapshot)
    if process and process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            process.terminate()
    return get_job(job_id)


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str) -> dict[str, bool]:
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        process = job.get("process")
        if job["status"] in {"queued", "running"}:
            job["status"] = "cancelled"
            job["log"] += "\nDeletion requested; stopping MinerU…\n"
        upload_path = Path(job["input_path"]).parent
        output_path = Path(job["output_path"])

    if process and process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.wait(timeout=5)

    shutil.rmtree(upload_path, ignore_errors=True)
    shutil.rmtree(output_path, ignore_errors=True)
    archive = BASE / f"mineru-{job_id}.zip"
    archive.unlink(missing_ok=True)
    with jobs_lock:
        job["status"] = "deleted"
        job["deleted_at"] = now()
        job["deletion_reason"] = "Deleted from Recent Jobs"
        job["process"] = None
        tombstone = dict(job)
        jobs[job_id] = tombstone
    persist_job(tombstone)
    return {"deleted": True}


@app.delete("/api/jobs/{job_id}/record")
def forget_deleted_job(job_id: str) -> dict[str, bool]:
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        if job.get("status") != "deleted":
            raise HTTPException(409, "Only deleted job records can be forgotten")
        jobs.pop(job_id, None)
    (JOB_RECORDS / f"{job_id}.json").unlink(missing_ok=True)
    return {"forgotten": True}


@app.get("/api/jobs/{job_id}/files")
def job_files(job_id: str) -> list[dict[str, Any]]:
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        root = Path(job["output_path"])
    return [
        {"path": str(path.relative_to(root)).replace("\\", "/"), "size": path.stat().st_size}
        for path in root.rglob("*") if path.is_file()
    ]


@app.get("/api/jobs/{job_id}/files/{file_path:path}")
def download_file(job_id: str, file_path: str) -> FileResponse:
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        root = Path(job["output_path"]).resolve()
    target = (root / file_path).resolve()
    if root not in target.parents or not target.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(target, filename=target.name)


@app.get("/api/jobs/{job_id}/download")
def download_zip(job_id: str) -> FileResponse:
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        root = Path(job["output_path"])
    archive = BASE / f"mineru-{job_id}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in root.rglob("*"):
            if path.is_file():
                bundle.write(path, path.relative_to(root))
    return FileResponse(archive, filename=f"mineru-{Path(job['filename']).stem}.zip")
