"""
add_to_playlist.py — Add an uploaded video to a YouTube playlist.

Non-fatal: if the playlist is not found or the API call fails,
the pipeline logs a warning and continues. The video is already live.
"""

import logging
import os

from googleapiclient.errors import HttpError

from tools.youtube_auth import get_youtube_service

log = logging.getLogger(__name__)


def add_to_playlist(video_id: str, playlist_id: str = "", channel: str = "main") -> bool:
    """
    Adds a video to the specified YouTube playlist.

    Args:
        video_id:    The YouTube video ID.
        playlist_id: The playlist ID. If empty, reads from .env based on channel.
        channel:     Which channel — "main" or "dilsey". Used to pick the right
                     playlist ID from .env (YOUTUBE_PLAYLIST_ID or YOUTUBE_PLAYLIST_ID_DILSEY).

    Returns:
        True on success, False on any failure (non-fatal — pipeline continues either way).
    """
    env_key = "YOUTUBE_PLAYLIST_ID_DILSEY" if channel == "dilsey" else "YOUTUBE_PLAYLIST_ID"
    target_playlist = playlist_id or os.getenv(env_key, "")

    if not target_playlist:
        log.warning("YOUTUBE_PLAYLIST_ID not set in .env — skipping playlist step")
        return False

    try:
        youtube = get_youtube_service(channel=channel)
        response = youtube.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": target_playlist,
                    "resourceId": {
                        "kind": "youtube#video",
                        "videoId": video_id,
                    },
                }
            },
        ).execute()

        item_id = response.get("id", "unknown")
        log.info(f"Video {video_id} added to playlist {target_playlist} (item ID: {item_id})")
        return True

    except HttpError as e:
        if e.resp.status == 404:
            log.warning(
                f"Playlist {target_playlist} not found (HTTP 404). "
                "Check YOUTUBE_PLAYLIST_ID in .env — skipping playlist step."
            )
        else:
            log.warning(f"Playlist add failed (HTTP {e.resp.status}): {e} — skipping")
        return False

    except Exception as e:
        log.warning(f"Playlist add failed unexpectedly: {e} — skipping")
        return False
