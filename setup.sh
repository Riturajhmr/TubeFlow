#!/bin/bash
set -e

BASE_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$BASE_DIR"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Lofi Boys · YouTube Automation Setup"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# ── 1. Python virtual environment ────────────────────────────────────────────
if [ ! -d "venv" ]; then
  echo "→ Creating Python virtual environment..."
  python3 -m venv venv
  echo "  ✓ venv created"
else
  echo "  ✓ venv already exists"
fi

# ── 2. Install dependencies ───────────────────────────────────────────────────
echo "→ Installing dependencies..."
venv/bin/pip install --quiet --upgrade pip
venv/bin/pip install --quiet -r requirements.txt
echo "  ✓ Dependencies installed"

# ── 3. Create .tmp/ directory ─────────────────────────────────────────────────
mkdir -p .tmp
echo "  ✓ .tmp/ directory ready"

# ── 4. Create tools/__init__.py so tools/ is importable ──────────────────────
touch tools/__init__.py
echo "  ✓ tools/__init__.py created"

# ── 5. Check .env file ────────────────────────────────────────────────────────
echo ""
echo "── Checking .env configuration ──────────────────────"

if [ ! -f ".env" ]; then
  echo "  ⚠  .env not found — creating from template..."
  cp .env.template .env
  echo "  → Edit .env and fill in your API keys before running."
  ENV_MISSING=true
else
  ENV_MISSING=false
fi

# Check for unfilled placeholders
MISSING_KEYS=()
while IFS= read -r line; do
  if echo "$line" | grep -qE "^[A-Z_]+=your_"; then
    key=$(echo "$line" | cut -d= -f1)
    MISSING_KEYS+=("$key")
  fi
done < .env

if [ ${#MISSING_KEYS[@]} -gt 0 ]; then
  echo ""
  echo "  ⚠  The following keys still have placeholder values in .env:"
  for k in "${MISSING_KEYS[@]}"; do
    echo "     - $k"
  done
  echo ""
  echo "  Fill them in before running. See .env.template for instructions."
else
  echo "  ✓ .env looks configured"
fi

# ── 6. Check credentials.json ────────────────────────────────────────────────
echo ""
echo "── Checking Google OAuth credentials ────────────────"
if [ ! -f "credentials.json" ]; then
  echo "  ⚠  credentials.json not found."
  echo ""
  echo "  To get it:"
  echo "    1. Go to https://console.cloud.google.com"
  echo "    2. Create a project (or select existing)"
  echo "    3. Enable 'YouTube Data API v3'"
  echo "    4. Go to APIs & Services → Credentials"
  echo "    5. Create OAuth 2.0 Client ID — type: Desktop app"
  echo "    6. Download the JSON and rename it to credentials.json"
  echo "    7. Place it in: $BASE_DIR/credentials.json"
else
  echo "  ✓ credentials.json found"
fi

# ── 7. Done ───────────────────────────────────────────────────────────────────
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Setup complete!"
echo ""
echo "  To start the uploader:"
echo "    cd \"$BASE_DIR\""
echo "    venv/bin/python3 app.py"
echo ""
echo "  Then open: http://localhost:5001"
echo ""
echo "  First upload will open a browser for Google OAuth."
echo "  Approve it once — all future uploads are automatic."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
