# Workflow: Upload Video to YouTube

## Objective
Take a finished lo-fi music video (.mp4) and thumbnail image, and publish it to the Lofi Boys YouTube channel with AI-generated metadata — fully automated after one click.

## Trigger
Manual — user opens the web UI and clicks "Upload to YouTube".

```
http://localhost:5001
```

Start the server with:
```bash
cd "/Users/rituraj/Documents/AI Automation/YouTube-Automation"
venv/bin/python3 app.py
```

## Inputs (provided by user via web UI)
| Input | Required | Description |
|-------|----------|-------------|
| `video` | Yes | .mp4 file, 30 min – 1 hour of lo-fi music |
| `thumbnail` | Yes | JPG/PNG/WEBP image, ideally 1280x720px, under 2MB |
| `mood` | No | Short vibe hint (e.g. "rainy night chill"). Defaults to `DEFAULT_MOOD` in .env if left blank |

## Pipeline Steps

### Step 1 — Generate Metadata (`tools/generate_metadata.py`)
- Calls Claude (`claude-sonnet-4-6`) with the mood hint
- Returns: title, description (with hashtags), and 15–20 tags
- Retry once on JSON parse error; raise RuntimeError on second failure

### Step 2 — Upload Video (`tools/upload_to_youtube.py`)
- Builds YouTube Data API v3 service via `tools/youtube_auth.py`
- Calls `videos().insert()` with title, description, tags, categoryId=10, privacyStatus=public
- Uses resumable upload (10 MB chunks) — handles large files and network interruptions
- Returns `video_id`
- **If quota is exceeded (HTTP 403):** Returns error to UI — do not retry

### Step 3 — Set Thumbnail (`tools/set_thumbnail.py`)
- Calls `thumbnails().set(videoId, thumbnail_file)`
- Pre-validates file size < 2MB before calling API
- **Non-fatal:** if it fails for any reason, logs warning and continues
- Common failure: channel not phone-verified (fix: youtube.com/verify)

### Step 4 — Add to Playlist (`tools/add_to_playlist.py`)
- Calls `playlistItems().insert()` using `YOUTUBE_PLAYLIST_ID` from .env
- **Non-fatal:** if playlist not found or API fails, logs warning and continues

### Step 5 — Return Result
- Constructs YouTube URL: `https://www.youtube.com/watch?v={video_id}`
- Streams `complete` SSE event to browser
- Browser displays clickable "Watch on YouTube" button

## Expected Output
- Video is live and public on YouTube
- Title, description, tags, and category (Music) are set
- Thumbnail is attached (if channel is verified)
- Video appears in the configured playlist
- Live URL shown in the browser UI

## Logs
All events logged to `.tmp/youtube_upload.log` and printed to console.

## YouTube API Quota
- Daily free quota: **10,000 units**
- Cost per upload: ~1,700 units (insert ~1,600 + thumbnail ~50 + playlist ~50)
- Safe uploads per day: **5 videos** (leaves ~1,500 unit buffer)
- Quota resets: **midnight Pacific Time (PT)**

## Known Constraints
- `credentials.json` must be present in project root (one-time download from Google Cloud Console)
- `token.json` is created on first upload after browser OAuth — all subsequent uploads are headless
- Thumbnail upload requires YouTube channel to be phone-verified
- Very large video files (>10 GB) will work but take time — resumable upload handles this natively
- YouTube may take a few minutes to finish processing the video after upload — this is normal

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| "credentials.json not found" | File missing | Download from Google Cloud Console, rename, place in project root |
| OAuth browser opens every time | `token.json` missing or corrupt | Delete `token.json`, run once to re-authorize |
| "quotaExceeded" 403 | Daily API limit hit | Wait until midnight PT; check Google Cloud Console for quota usage |
| Thumbnail fails with 403 | Channel not verified | Go to youtube.com/verify and complete phone verification |
| `YOUTUBE_PLAYLIST_ID` missing | .env not configured | Add the playlist ID — get it from YouTube Studio → Playlists |
| Server not reachable | Flask not running | Run `venv/bin/python3 app.py` |
| Claude returns no JSON | API key missing or invalid | Check `ANTHROPIC_API_KEY` in .env |
