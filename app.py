"""
app.py — Flask web server and pipeline orchestrator for Lofi Boys YouTube Automation.

Routes:
  GET  /          → Web UI
  POST /upload    → Receive video + thumbnail + mood, kick off pipeline in background
  GET  /stream/<job_id>  → SSE stream of pipeline status
  GET  /health    → OAuth and config health check
"""

import json
import logging
import os
import queue
import sys
import threading
import time
import uuid
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request
from dotenv import load_dotenv
from werkzeug.utils import secure_filename

load_dotenv()

# ── Logging setup ────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent
LOG_FILE = BASE_DIR / ".tmp" / "youtube_upload.log"
LOG_FILE.parent.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)

# ── Flask app ─────────────────────────────────────────────────────────────────

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024 * 1024  # 20 GB max upload

ALLOWED_VIDEO_EXTS = {".mp4"}
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
TMP_DIR = BASE_DIR / ".tmp"

# Per-job SSE queues: job_id → queue.Queue of dicts
job_queues: dict[str, queue.Queue] = {}


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    token_path = BASE_DIR / "token.json"
    creds_path = BASE_DIR / "credentials.json"
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID", "")
    playlist_warning = " ⚠ remove trailing '/videos' from the ID" if playlist_id.endswith("/videos") else ""

    return jsonify({
        "status": "ok",
        "credentials_json": "present" if creds_path.exists() else "MISSING",
        "token_json": "present" if token_path.exists() else "not yet (run first upload to authorize)",
        "openai_key": "set" if os.getenv("OPENAI_API_KEY") else "MISSING",
        "playlist_id": ("set" + playlist_warning) if playlist_id else "MISSING",
    })


@app.route("/upload", methods=["POST"])
def upload():
    video_file = request.files.get("video")
    thumbnail_file = request.files.get("thumbnail")
    mood = request.form.get("mood", "").strip()
    ai_generated = request.form.get("ai_generated", "false").lower() == "true"
    channel = request.form.get("channel", "main").strip()
    if channel not in ("main", "dilsey"):
        channel = "main"

    # ── Validation ────────────────────────────────────────────────────────────
    if not video_file or not video_file.filename:
        return jsonify({"status": "error", "message": "No video file provided"}), 400

    if not thumbnail_file or not thumbnail_file.filename:
        return jsonify({"status": "error", "message": "No thumbnail file provided"}), 400

    video_ext = Path(video_file.filename).suffix.lower()
    thumb_ext = Path(thumbnail_file.filename).suffix.lower()

    if video_ext not in ALLOWED_VIDEO_EXTS:
        return jsonify({"status": "error", "message": f"Video must be .mp4 (got {video_ext})"}), 400

    if thumb_ext not in ALLOWED_IMAGE_EXTS:
        return jsonify({"status": "error", "message": f"Thumbnail must be JPG, PNG, or WEBP (got {thumb_ext})"}), 400

    # ── Save files to .tmp/ ───────────────────────────────────────────────────
    job_id = str(uuid.uuid4())
    video_filename = f"{job_id}_video{video_ext}"
    thumb_filename = f"{job_id}_thumb{thumb_ext}"
    video_path = str(TMP_DIR / video_filename)
    thumb_path = str(TMP_DIR / thumb_filename)

    video_file.save(video_path)
    thumbnail_file.save(thumb_path)
    log.info(f"[{job_id}] Files saved — video: {video_filename}, thumb: {thumb_filename}")

    # ── Start background pipeline ─────────────────────────────────────────────
    job_queues[job_id] = queue.Queue()
    thread = threading.Thread(
        target=_run_pipeline,
        args=(job_id, video_path, thumb_path, mood, ai_generated, channel),
        daemon=True,
    )
    thread.start()

    return jsonify({"status": "started", "job_id": job_id})


@app.route("/stream/<job_id>")
def stream(job_id: str):
    """Server-Sent Events endpoint. Streams pipeline status to the browser."""

    def generate():
        if job_id not in job_queues:
            yield _sse({"step": "error", "message": "Job not found"})
            return

        q = job_queues[job_id]
        deadline = time.time() + 600  # 10-minute timeout

        while time.time() < deadline:
            try:
                event = q.get(timeout=1.0)
                yield _sse(event)
                if event.get("step") in ("complete", "error"):
                    break
            except queue.Empty:
                yield ": heartbeat\n\n"  # keep connection alive

        job_queues.pop(job_id, None)

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── Pipeline ──────────────────────────────────────────────────────────────────

def _run_pipeline(job_id: str, video_path: str, thumb_path: str, mood: str, ai_generated: bool = False, channel: str = "main"):
    """
    Runs the full upload pipeline in a background thread.
    Pushes SSE events to job_queues[job_id] at each step.

    Steps:
      1. Extract frames from video (opencv)
      2. Analyse frames with Claude vision → generate title, description, tags
      3. Upload video to YouTube (resumable)
      4. Set thumbnail (non-fatal)
      5. Add to playlist (non-fatal)
    """
    from tools.extract_frames import extract_frames
    from tools.generate_metadata import generate_metadata
    from tools.upload_to_youtube import upload_video
    import tools.upload_to_youtube as _upload_mod
    from tools.set_thumbnail import set_thumbnail
    from tools.add_to_playlist import add_to_playlist

    q = job_queues[job_id]
    frame_paths = []

    def push(step: str, status: str, **kwargs):
        q.put({"step": step, "status": status, **kwargs})

    try:
        # Step 1 — Extract frames from video
        push("analyse", "running")
        log.info(f"[{job_id}] Extracting frames for visual analysis...")
        try:
            frame_paths = extract_frames(video_path, str(TMP_DIR), job_id)
            push("analyse", "done", frame_count=len(frame_paths))
            log.info(f"[{job_id}] Extracted {len(frame_paths)} frames")
        except Exception as e:
            log.warning(f"[{job_id}] Frame extraction failed ({e}) — will use mood hint only")
            push("analyse", "skipped", reason=str(e))
            frame_paths = []

        # Step 2 — Generate metadata (vision + mood hint)
        push("metadata", "running")
        log.info(f"[{job_id}] Generating metadata with Claude...")
        metadata = generate_metadata(frame_paths=frame_paths, mood_hint=mood)
        push("metadata", "done", title=metadata["title"])
        log.info(f"[{job_id}] Metadata ready — title: {metadata['title']}")

        # Step 3 — Upload video (wire up progress reporting)
        push("upload", "running", progress=0)
        log.info(f"[{job_id}] Starting video upload...")

        def _on_progress(percent: int):
            push("upload", "running", progress=percent)

        _upload_mod._report_progress = _on_progress

        video_id = upload_video(
            video_path=video_path,
            title=metadata["title"],
            description=metadata["description"],
            tags=metadata["tags"],
            ai_generated=ai_generated,
            channel=channel,
        )
        push("upload", "done", video_id=video_id)
        log.info(f"[{job_id}] Upload done — video ID: {video_id}")

        # Step 4 — Set thumbnail (non-fatal)
        push("thumbnail", "running")
        log.info(f"[{job_id}] Setting thumbnail...")
        thumb_ok = set_thumbnail(video_id, thumb_path, channel=channel)
        push("thumbnail", "done", ok=thumb_ok)

        # Step 5 — Add to playlist (non-fatal)
        push("playlist", "running")
        log.info(f"[{job_id}] Adding to playlist...")
        playlist_ok = add_to_playlist(video_id, channel=channel)
        push("playlist", "done", ok=playlist_ok)

        # Done
        youtube_url = f"https://www.youtube.com/watch?v={video_id}"
        push("complete", "done", url=youtube_url)
        log.info(f"[{job_id}] Pipeline complete — {youtube_url}")

    except Exception as e:
        log.error(f"[{job_id}] Pipeline failed: {e}", exc_info=True)
        push("error", "failed", message=str(e))

    finally:
        _cleanup(video_path, thumb_path, frame_paths, job_id)


def _cleanup(video_path: str, thumb_path: str, frame_paths: list, job_id: str):
    for path in [video_path, thumb_path] + (frame_paths or []):
        try:
            if path and os.path.exists(path):
                os.remove(path)
        except Exception as e:
            log.warning(f"[{job_id}] Could not delete temp file {path}: {e}")


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", 5001))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    log.info(f"Lofi Boys Uploader starting on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=debug, threaded=True)
