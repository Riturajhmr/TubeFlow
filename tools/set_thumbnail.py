"""
set_thumbnail.py — Attach a thumbnail image to an uploaded YouTube video.

This step is non-fatal: if it fails (e.g. channel not verified, file too large),
the pipeline logs a warning and continues. The video is already live at this point.

Note: YouTube requires channel phone verification before custom thumbnails are allowed.
If you get a 403 error here, verify your channel at youtube.com/verify.
"""

import logging
import os

from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from tools.youtube_auth import get_youtube_service

log = logging.getLogger(__name__)

MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024  # 2 MB YouTube limit


def set_thumbnail(video_id: str, thumbnail_path: str, channel: str = "main") -> bool:
    """
    Attaches a thumbnail to an already-uploaded YouTube video.

    Args:
        video_id:       The YouTube video ID returned from upload_video().
        thumbnail_path: Absolute path to the thumbnail (JPG/PNG/WEBP, max 2MB).
        channel:        Which channel the video belongs to — "main" or "dilsey".

    Returns:
        True on success, False on any failure (non-fatal — pipeline continues either way).
    """
    if not os.path.exists(thumbnail_path):
        log.warning(f"Thumbnail file not found: {thumbnail_path} — skipping")
        return False

    file_size = os.path.getsize(thumbnail_path)
    if file_size > MAX_THUMBNAIL_BYTES:
        log.warning(
            f"Thumbnail is {file_size / 1024 / 1024:.1f} MB — exceeds 2 MB YouTube limit. Skipping."
        )
        return False

    ext = os.path.splitext(thumbnail_path)[1].lower()
    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
    mimetype = mime_map.get(ext, "image/jpeg")

    try:
        youtube = get_youtube_service(channel=channel)
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(thumbnail_path, mimetype=mimetype),
        ).execute()
        log.info(f"Thumbnail set for video {video_id}")
        return True

    except HttpError as e:
        if e.resp.status == 403:
            log.warning(
                f"Thumbnail 403 error for video {video_id} — channel may not be verified. "
                "Visit youtube.com/verify to enable custom thumbnails. Skipping thumbnail."
            )
        else:
            log.warning(f"Thumbnail upload failed (HTTP {e.resp.status}): {e} — skipping")
        return False

    except Exception as e:
        log.warning(f"Thumbnail upload failed unexpectedly: {e} — skipping")
        return False
