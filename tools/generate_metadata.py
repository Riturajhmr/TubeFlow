"""
generate_metadata.py — Generate YouTube metadata by visually analysing the video.

Uses OpenAI GPT-4o vision. Sends 3 frames extracted from the video so the model
can determine the mood, scene type, and visual style automatically.
The mood hint (if provided) is treated as a secondary override.
"""

import base64
import json
import logging
import os
import re

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger(__name__)

MODEL = "gpt-4o"

SYSTEM_PROMPT = """You generate YouTube video metadata for a lo-fi music channel called "Lofi Boys".

You will be shown 3 frames extracted from the video. Use the visual content — scene type,
colour palette, lighting, art style, mood — to generate perfectly matched metadata.

Channel identity:
- Style: Lo-fi hip hop / chill beats, cozy and aesthetic — similar to Lofi Girl on YouTube
- Audience: Students, remote workers, people who need focus or relaxation music
- Video length: 30 minutes to 1 hour of continuous lo-fi music

Title rules:
- Short, evocative, 1-2 emojis maximum (match emojis to the visual vibe you see)
- Follow patterns like: "lofi hip hop radio 📚 - beats to relax/study to"
- Match the title to what you see: night city = 🌙, cozy room = ☕, rain = 🌧, nature = 🌿
- Never use clickbait or all-caps

Description rules:
- 2-3 sentences describing the vibe of what you see in the video frames
- Reference specific visual details (e.g. "rain against a lamp-lit window", "a quiet rooftop at night")
- Then a blank line
- Then exactly: 🎵 Enjoy the music.
- Then a blank line
- Then hashtag footer: #lofi #studymusic #chillbeats #lofihiphop #lofibeats #chilledcow

Tags rules:
- Return 15-20 tags as a JSON array of strings
- Always include these core tags: lofi, lo-fi, lofi hip hop, chill beats, study music, focus music,
  relaxing music, sleep music, calm music, background music, music for studying, music for working,
  beats to relax to, 1 hour lofi, lofi mix
- Add 2-5 scene-specific tags based on what you see (e.g. "rainy lofi", "night lofi", "cafe lofi",
  "anime lofi", "cozy lofi", "romantic lofi", "late night study")

IMPORTANT: Return ONLY a valid JSON object. No markdown, no code fences, no extra text.
Schema: {"title": "...", "description": "...", "tags": ["...", "..."]}"""


def generate_metadata(frame_paths: list = None, mood_hint: str = "") -> dict:
    """
    Calls GPT-4o with video frames to generate title, description, and tags.

    Args:
        frame_paths: List of paths to extracted JPEG frames (from extract_frames.py).
                     If empty or None, falls back to text-only generation using mood_hint.
        mood_hint:   Optional user-typed vibe override (e.g. "rainy night chill").

    Returns:
        dict with keys: title (str), description (str), tags (list[str])

    Raises:
        RuntimeError: If OpenAI API fails or returns unparseable JSON after 2 attempts.
    """
    if frame_paths is None:
        frame_paths = []

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    valid_frames = [p for p in frame_paths if p and os.path.exists(p)]

    # Build message content
    if valid_frames:
        content = [
            {
                "type": "text",
                "text": (
                    f"Here are {len(valid_frames)} frames from the lo-fi music video, "
                    "sampled at different points to show the full visual vibe. "
                    "Analyse the scene, colour palette, lighting, and art style to generate matched metadata."
                    + (f"\n\nAdditional mood hint from the creator: {mood_hint}" if mood_hint.strip() else "")
                )
            }
        ]
        for frame_path in valid_frames:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{_encode_image(frame_path)}",
                    "detail": "low",  # "low" is sufficient for mood/scene detection, saves tokens
                }
            })
        log.info(f"Sending {len(valid_frames)} frames to GPT-4o for visual analysis")
    else:
        effective_mood = mood_hint.strip() or os.getenv("DEFAULT_MOOD", "cozy lofi night")
        log.warning("No frames available — falling back to text-only metadata generation")
        content = [{"type": "text", "text": f"Generate metadata for a lo-fi music video. Mood/vibe: {effective_mood}"}]

    for attempt in range(1, 3):
        try:
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]

            if attempt == 2:
                content = list(content)  # copy
                content.append({"type": "text", "text": "\n\nIMPORTANT: Return ONLY the raw JSON object. No other text whatsoever."})

            messages.append({"role": "user", "content": content})

            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                max_tokens=1024,
                temperature=0.7,
            )

            raw = response.choices[0].message.content.strip()
            log.debug(f"GPT-4o raw response: {raw[:300]}")

            metadata = _parse_json(raw)
            _validate_metadata(metadata)

            log.info(f"Metadata generated — title: {metadata['title']}")
            return metadata

        except (json.JSONDecodeError, KeyError, ValueError) as e:
            log.warning(f"Attempt {attempt} failed to parse metadata: {e}")
            if attempt == 2:
                raise RuntimeError(f"Metadata generation failed after 2 attempts. Last error: {e}")

        except Exception as e:
            raise RuntimeError(f"OpenAI API error: {e}") from e

    raise RuntimeError("Metadata generation failed unexpectedly")


def _encode_image(path: str) -> str:
    with open(path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")


def _parse_json(raw: str) -> dict:
    clean = raw.strip()
    clean = re.sub(r"^```(?:json)?\s*", "", clean)
    clean = re.sub(r"\s*```$", "", clean)
    return json.loads(clean.strip())


def _validate_metadata(metadata: dict) -> None:
    if "title" not in metadata or not isinstance(metadata["title"], str):
        raise ValueError("Missing or invalid 'title'")
    if "description" not in metadata or not isinstance(metadata["description"], str):
        raise ValueError("Missing or invalid 'description'")
    if "tags" not in metadata or not isinstance(metadata["tags"], list):
        raise ValueError("Missing or invalid 'tags'")
    if len(metadata["tags"]) < 5:
        raise ValueError(f"Too few tags: {len(metadata['tags'])} (expected 15-20)")
