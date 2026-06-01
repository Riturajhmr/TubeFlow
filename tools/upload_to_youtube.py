"""
upload_to_youtube.py — Upload a video to YouTube using resumable upload.

Sets title, description, tags, category (Music = 10), and privacy (public)
all in a single videos().insert() call. No separate update() needed.
"""

import logging
import os

from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from tools.youtube_auth import get_youtube_service

log = logging.getLogger(__name__)

MUSIC_CATEGORY_ID = "10"
CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB


def upload_video(
    video_path: str,
    title: str,
    description: str,
    tags: list,
    ai_generated: bool = False,
    channel: str = "main",
) -> str:
    """
    Uploads a video file to YouTube and returns the video ID.

    Sets the video as public immediately. Title, description, tags, category,
    language, license, and optional AI-content disclosure are all applied at
    upload time — no separate update() call required.

    Args:
        video_path:    Absolute path to the .mp4 file.
        title:         Video title.
        description:   Video description.
        tags:          List of tag strings.
        ai_generated:  If True, sets the YouTube "altered/synthetic media" flag.
                       Required by YouTube policy when visuals are AI-generated.
        channel:       Which channel to upload to — "main" or "dilsey".

    Returns:
        video_id: str — the YouTube video ID (e.g. "dQw4w9WgXcQ")

    Raises:
        FileNotFoundError: If video_path does not exist.
        HttpError: On YouTube API errors. 403 quotaExceeded is re-raised with a clear message.
        RuntimeError: If upload completes but no video ID is returned.
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    file_size_mb = os.path.getsize(video_path) / (1024 * 1024)
    log.info(
        f"Starting upload: {os.path.basename(video_path)} ({file_size_mb:.1f} MB)"
        + (" [AI-generated content flagged]" if ai_generated else "")
    )

    youtube = get_youtube_service(channel=channel)

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": MUSIC_CATEGORY_ID,
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
            "license": "youtube",
            "embeddable": True,
            "publicStatsViewable": True,
            **({"containsSyntheticMedia": True} if ai_generated else {}),
        },
    }

    media = MediaFileUpload(
        video_path,
        chunksize=CHUNK_SIZE,
        resumable=True,
        mimetype="video/mp4",
    )

    try:
        request = youtube.videos().insert(
            part="snippet,status,localizations",
            body=body,
            media_body=media,
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                percent = int(status.progress() * 100)
                log.info(f"Upload progress: {percent}%")
                # Yield progress for SSE — caller reads from log or queue
                _report_progress(percent)

    except HttpError as e:
        if e.resp.status == 403:
            reason = _extract_error_reason(e)
            if reason == "quotaExceeded":
                raise HttpError(
                    e.resp,
                    b"YouTube daily quota exceeded. Try again after midnight Pacific Time.",
                ) from e
        raise

    if not response or "id" not in response:
        raise RuntimeError("Upload completed but no video ID was returned by YouTube API")

    video_id = response["id"]
    log.info(f"Upload complete — video ID: {video_id}")
    return video_id


def _report_progress(percent: int) -> None:
    """Hook for progress reporting. app.py overrides this at runtime via monkey-patch."""
    pass  # Default: no-op. app.py sets upload_to_youtube._report_progress = <queue pusher>


def _extract_error_reason(e: HttpError) -> str:
    """Extract the error reason string from a Google API HttpError."""
    import json
    try:
        content = json.loads(e.content.decode())
        return content["error"]["errors"][0].get("reason", "")
    except Exception:
        return ""
