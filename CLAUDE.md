# Agent Instructions — YouTube Automation (Lofi Boys)

You're working inside the **WAT framework** (Workflows, Agents, Tools). Read the root-level `CLAUDE.md` for the full architecture overview. This file adds project-specific context on top of that.

---

## Project Overview

This project automates the full YouTube publishing pipeline for a lo-fi music channel called **Lofi Boys** (or **Lofi**). The channel publishes long-form lo-fi music videos (30 min – 1 hr), similar in style to the Lofi Girl YouTube channel.

**The core promise:** The user drops a finished video file → the system handles everything else → the video goes live on YouTube.

The user **does not** want to touch titles, descriptions, tags, thumbnails, or upload settings manually. All of that is handled by this automation.

---

## What This System Does

Given a video file, the pipeline:

1. **Generates metadata** — title, description, tags — using Claude AI
2. **Generates a thumbnail** — using an image generation API
3. **Uploads the video** to YouTube via the YouTube Data API v3
4. **Attaches all metadata** — title, description, tags, thumbnail, category
5. **Schedules or publishes** the video (configurable)
6. **Adds the video to the correct playlist** on the channel
7. **Attaches end screens and cards** (subscribe button, next video link)

---

## Channel Identity

- **Channel name:** Lofi Boys (or Lofi — TBD by user)
- **Style:** Lo-fi hip hop / chill beats, slow rhythm, cozy/aesthetic visuals
- **Video length:** 30 minutes to 1 hour
- **Reference channel:** Lofi Girl on YouTube
- **Upload frequency:** 1–2 videos per day (within YouTube API quota)
- **Target audience:** Students, people who work to music, relaxation seekers

---

## Metadata Generation Rules (Claude)

When generating video metadata, follow these rules:

**Titles** — should follow patterns like:
- `lofi hip hop radio 📚 - beats to relax/study to`
- `late night lofi 🌙 - chill beats for focus`
- `cozy lofi beats ☕ - study music for long sessions`
- Keep titles short, evocative, and emoji-accented (1–2 emojis max)
- Never use clickbait or misleading language

**Descriptions** — must include:
- 1–2 sentence intro about the vibe/mood
- "🎵 Enjoy the music. No ads, no interruptions."
- Social/channel links placeholder: `[CHANNEL_LINKS]`
- Standard footer: `#lofi #studymusic #chillbeats #lofihiphop`
- Timestamps if provided by user, otherwise omit

**Tags** — 15–20 tags including:
- Core: `lofi`, `lo-fi`, `lofi hip hop`, `chill beats`, `study music`, `focus music`
- Mood-based: `relaxing music`, `sleep music`, `calm music`, `background music`
- Context-based: `music for studying`, `music for working`, `beats to relax to`
- Long-tail: `1 hour lofi`, `lofi mix`, `lofi playlist`

**Category:** Music (ID: `10` in YouTube API)

---

## Thumbnail Generation Rules

- Style: Aesthetic, cozy, anime-inspired or illustrated (similar to Lofi Girl)
- Common scenes: bedroom at night, rain on window, person studying at desk, city rooftop, cafe
- Color palette: muted blues, purples, warm ambers, soft greens
- Text overlay: channel name or video title (short version only)
- Format: JPG or PNG, under 2MB, ideally 1280x720px (16:9)
- Tool: Use the image generation tool configured in `tools/`

---

## File Structure

```
YouTube-Automation/
├── CLAUDE.md                  # This file — project instructions
├── workflows/
│   ├── upload_video.md        # Main pipeline SOP
│   ├── generate_metadata.md   # Metadata generation SOP
│   └── generate_thumbnail.md  # Thumbnail generation SOP
├── tools/
│   ├── generate_metadata.py   # Calls Claude API for title/description/tags
│   ├── generate_thumbnail.py  # Calls image generation API
│   ├── upload_to_youtube.py   # Handles YouTube Data API v3 upload
│   ├── set_thumbnail.py       # Attaches thumbnail after upload
│   ├── add_to_playlist.py     # Adds video to correct playlist
│   └── watch_folder.py        # Folder watcher — triggers pipeline on new file
├── .env                       # API keys (NEVER commit this)
├── credentials.json           # Google OAuth2 credentials (gitignored)
├── token.json                 # Google OAuth2 token (gitignored)
└── .tmp/                      # Temporary files (generated thumbnails, metadata drafts)
```

---

## Required API Keys & Credentials (in `.env`)

```
ANTHROPIC_API_KEY=           # Claude API — for metadata generation
YOUTUBE_CLIENT_ID=           # Google OAuth2 client ID
YOUTUBE_CLIENT_SECRET=       # Google OAuth2 client secret
IMAGE_GEN_API_KEY=           # Image generation API key (Stability AI / OpenAI / Replicate)
YOUTUBE_PLAYLIST_ID=         # The playlist ID to add videos to
```

---

## Configuration (in `.env` or config block)

```
PUBLISH_MODE=scheduled        # "immediate" or "scheduled"
SCHEDULE_TIME=20:00           # If scheduled, what time to publish (24hr, user's timezone)
SCHEDULE_TIMEZONE=Asia/Kolkata
DEFAULT_MOOD=cozy lofi night  # Default mood hint for metadata/thumbnail if none provided
```

---

## How to Trigger the Pipeline

**Option A — Folder Watcher (fully automatic):**
Run `tools/watch_folder.py`. Drop a `.mp4` file into `input/`. The pipeline fires automatically.

**Option B — Manual command:**
```bash
python tools/upload_to_youtube.py --file "path/to/video.mp4" --mood "rainy night"
```

The `--mood` flag is optional. If omitted, `DEFAULT_MOOD` from `.env` is used.

---

## YouTube API Quota Notes

- Daily free quota: **10,000 units**
- Video upload cost: ~1,600 units per video
- Max uploads per day on free tier: **~6 videos**
- For 1–2 uploads/day, the free tier is sufficient
- If quota is exceeded, the script must wait until midnight Pacific Time (when quota resets)
- Always check quota before running batch uploads

---

## OAuth Setup (One-Time)

The first time `upload_to_youtube.py` runs, it will open a browser for Google OAuth authorization. After approving, a `token.json` is saved locally. All future runs are headless — no browser needed.

If `token.json` is missing or expired, re-run the auth flow by deleting `token.json` and running the script again.

---

## Error Handling Principles

- If metadata generation fails → retry once, then ask the user for a manual title
- If thumbnail generation fails → skip thumbnail (YouTube will use a video frame), log the failure
- If YouTube upload fails → do not retry automatically — ask the user (uploads are expensive on quota)
- If quota is exceeded → log the error, notify the user, do not retry until next day
- All errors go to console and optionally to a log file at `.tmp/run.log`

---

## What This System Does NOT Do

- Does not create the lo-fi video or music (user provides the final `.mp4`)
- Does not manage YouTube comments or community posts
- Does not run ads or manage monetization
- Does not post to other platforms (Instagram, TikTok, etc.) — yet

---

## Bottom Line

The user provides a `.mp4`. The system does everything else. Keep the pipeline simple, fast, and reliable. When in doubt, ask the user rather than guessing — especially before retrying anything that costs API quota or uploads.
