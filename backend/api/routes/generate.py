"""
api/routes/generate.py
───────────────────────
POST /generate/assets

Accepts the content spec JSON produced by the intelligence engine,
passes it to local_content_gen/main.py, and returns URLs for the
generated PDF, podcast WAV, and video MP4.

Generated files are served at /outputs/<timestamp>/<file> via the
StaticFiles mount in main.py.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(prefix="/generate", tags=["Asset Generation"])

# ── Paths ─────────────────────────────────────────────────────────
BACKEND_DIR      = Path(__file__).resolve().parents[2]          # .../backend
LOCAL_GEN_DIR    = BACKEND_DIR / "local_content_gen"
OUTPUTS_ROOT     = BACKEND_DIR / "local_content_gen" / "outputs"
MAIN_PY          = LOCAL_GEN_DIR / "main.py"

# ── In-progress tracking (simple in-memory; fine for demo) ───────
_jobs: Dict[str, Dict[str, Any]] = {}


class ContentSpec(BaseModel):
    """Accepts any content spec JSON – both rich pedagogical schema and legacy."""
    model_config = {"extra": "allow"}


@router.post("/assets")
async def generate_assets(spec: ContentSpec, background_tasks: BackgroundTasks):
    """
    Kick off content generation in the background.
    Returns a job_id the frontend can poll.
    """
    job_id = str(int(time.time() * 1000))
    _jobs[job_id] = {"status": "queued", "files": {}}
    background_tasks.add_task(_run_generation, job_id, spec.model_dump())
    return {"job_id": job_id, "status": "queued"}


@router.get("/status/{job_id}")
async def generation_status(job_id: str):
    """Poll for generation status and file URLs when ready."""
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


async def _run_generation(job_id: str, spec_data: dict):
    """Background task: write input JSON → run local_content_gen/main.py → record outputs."""
    try:
        _jobs[job_id]["status"] = "running"

        # 1. Write spec to a temp input file inside local_content_gen
        input_path = LOCAL_GEN_DIR / f"_input_{job_id}.json"
        input_path.write_text(json.dumps(spec_data, indent=2), encoding="utf-8")

        # 2. Run the generator using the same Python interpreter
        result = subprocess.run(
            [sys.executable, str(MAIN_PY), str(input_path)],
            cwd=str(LOCAL_GEN_DIR),
            capture_output=True,
            text=True,
            timeout=300,          # 5-minute hard cap
        )

        input_path.unlink(missing_ok=True)  # clean up temp file

        if result.returncode != 0:
            _jobs[job_id]["status"] = "failed"
            err_txt = result.stderr if result.stderr else ""
            _jobs[job_id]["error"]  = err_txt[-2000:]
            return

        # 3. Find the newest timestamped output folder
        output_dirs = sorted(OUTPUTS_ROOT.glob("*"), key=lambda p: p.name, reverse=True)
        if not output_dirs:
            _jobs[job_id]["status"] = "failed"
            _jobs[job_id]["error"]  = "No output directory found after generation."
            return

        latest = output_dirs[0]
        ts = latest.name                                        # e.g. "1710500412"

        files: Dict[str, str] = {}
        for filename in ["output_presentation.pdf", "output_podcast.wav"]:
            fp = latest / filename
            if fp.exists():
                files[filename] = f"/outputs/{ts}/{filename}"

        # Video may have a uuid name – grab the first mp4 found
        mp4s = list(latest.glob("*.mp4"))
        if mp4s:
            files["video.mp4"] = f"/outputs/{ts}/{mp4s[0].name}"

        _jobs[job_id]["status"] = "done"
        _jobs[job_id]["files"]  = files
        out_txt = result.stdout if result.stdout else ""
        _jobs[job_id]["log"]    = out_txt[-1000:]

    except subprocess.TimeoutExpired:
        _jobs[job_id]["status"] = "failed"
        _jobs[job_id]["error"]  = "Generation timed out after 5 minutes."
    except Exception as exc:
        _jobs[job_id]["status"] = "failed"
        _jobs[job_id]["error"]  = str(exc)
