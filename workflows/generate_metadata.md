# Workflow: Generate YouTube Metadata

## Objective
Given a mood/vibe string, use Claude to generate an SEO-optimised YouTube title, description, and tag list tailored to the Lofi Boys channel identity.

## Script
`tools/generate_metadata.py` → function `generate_metadata(mood: str) -> dict`

## Inputs
| Input | Required | Description |
|-------|----------|-------------|
| `mood` | No | Vibe hint, e.g. "rainy night chill". Uses `DEFAULT_MOOD` from .env if blank |

## Output
```json
{
  "title": "late night lofi 🌙 - chill beats for focus",
  "description": "Settle in for an hour of late-night lo-fi beats...\n\n🎵 Enjoy the music.\n\n#lofi #studymusic ...",
  "tags": ["lofi", "lo-fi", "lofi hip hop", "chill beats", ...]
}
```

## Title Rules
- Short and evocative — under 70 characters
- 1–2 emojis maximum
- Pattern: `[vibe] [emoji] - [purpose phrase]`
- Examples:
  - `lofi hip hop radio 📚 - beats to relax/study to`
  - `late night lofi 🌙 - chill beats for focus`
  - `cozy lofi beats ☕ - study music for long sessions`
- Never: clickbait, all-caps, excessive punctuation

## Description Rules
- 2–3 sentences about the vibe (incorporate mood hint if provided)
- Blank line
- `🎵 Enjoy the music.`
- Blank line
- Hashtag footer: `#lofi #studymusic #chillbeats #lofihiphop #lofibeats #chilledcow`

## Tag Rules
- 15–20 tags total
- Core (always included): `lofi`, `lo-fi`, `lofi hip hop`, `chill beats`, `study music`, `focus music`, `relaxing music`, `sleep music`, `calm music`, `background music`, `music for studying`, `music for working`, `beats to relax to`, `1 hour lofi`, `lofi mix`
- Mood-specific: 2–4 tags derived from the mood hint (e.g. "rainy" → `rainy lofi`, `rain music`)

## Error Handling
1. First attempt: request metadata from Claude, parse JSON response
2. If JSON parse fails: retry once with stricter "return ONLY JSON" instruction
3. If second attempt fails: raise `RuntimeError` — Flask returns HTTP 500 to the browser

## Model
`claude-sonnet-4-6` — current recommended model as of April 2026.

## Channel Context (embedded in system prompt)
- Channel name: Lofi Boys
- Style: Lo-fi hip hop / chill beats, cozy and aesthetic
- Reference: Similar to Lofi Girl on YouTube
- Audience: Students, remote workers, relaxation seekers
- Video length: 30 min – 1 hour
