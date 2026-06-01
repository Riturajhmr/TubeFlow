"""
extract_frames.py — Extract frames from a video file for visual analysis.

Uses opencv-python-headless (no system ffmpeg required).
Pulls 3 frames at 10%, 40%, and 70% through the video to capture
the beginning, middle, and later visual feel of the lo-fi scene.
"""

import logging
import os

log = logging.getLogger(__name__)


def extract_frames(video_path: str, output_dir: str, job_id: str) -> list[str]:
    """
    Extracts 3 representative frames from a video file.

    Args:
        video_path:  Absolute path to the .mp4 file.
        output_dir:  Directory to save extracted frame images (e.g. .tmp/).
        job_id:      Used to namespace the output filenames.

    Returns:
        List of absolute paths to the extracted JPEG frame files.
        May be shorter than 3 if some frames could not be read.

    Raises:
        RuntimeError: If the video file cannot be opened at all.
        ImportError:  If opencv-python-headless is not installed.
    """
    try:
        import cv2
    except ImportError:
        raise ImportError(
            "opencv-python-headless is required for frame extraction.\n"
            "Run: venv/bin/pip install opencv-python-headless"
        )

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration_sec = total_frames / fps if fps > 0 else 0

    log.info(
        f"Video info — frames: {total_frames}, fps: {fps:.1f}, "
        f"duration: {duration_sec / 60:.1f} min"
    )

    # Sample at 10%, 40%, 70% — avoids black intro/outro frames at edges
    sample_points = [0.10, 0.40, 0.70]
    frame_paths = []

    for i, pct in enumerate(sample_points):
        frame_num = int(total_frames * pct)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
        ret, frame = cap.read()

        if not ret:
            log.warning(f"Could not read frame at {int(pct * 100)}% — skipping")
            continue

        # Resize to 640px wide for smaller payload to Claude (preserves aspect ratio)
        h, w = frame.shape[:2]
        if w > 640:
            scale = 640 / w
            frame = cv2.resize(frame, (640, int(h * scale)))

        out_path = os.path.join(output_dir, f"{job_id}_frame_{i + 1}.jpg")
        cv2.imwrite(out_path, frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        frame_paths.append(out_path)
        log.debug(f"Frame {i + 1} saved: {out_path}")

    cap.release()
    log.info(f"Extracted {len(frame_paths)} frames from video")
    return frame_paths
