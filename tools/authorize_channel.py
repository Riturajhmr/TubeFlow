"""
authorize_channel.py — One-time setup script to authorize the Dilsey Frame channel.

Run this ONCE from the terminal before using Dilsey Frame in the upload UI.
After this succeeds, uploads to Dilsey Frame are fully automatic — no browser needed.

Usage:
    cd YouTube-Automation
    source venv/bin/activate
    python tools/authorize_channel.py
"""

import os
import sys

# Add parent dir to path so we can import from tools/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREDENTIALS_PATH = os.path.join(BASE_DIR, "credentials.json")
MAIN_TOKEN_PATH   = os.path.join(BASE_DIR, "token.json")
DILSEY_TOKEN_PATH = os.path.join(BASE_DIR, "token_dilsey.json")


def get_channel_name(token_path: str) -> tuple[str, str]:
    """Return (channel_name, channel_id) for the given token."""
    # Don't pass scopes here — we're just reading channel info, not authorizing.
    # Passing scopes causes a mismatch warning if the saved token has different scopes.
    creds = Credentials.from_authorized_user_file(token_path)
    yt = build("youtube", "v3", credentials=creds)
    resp = yt.channels().list(part="snippet,id", mine=True).execute()
    items = resp.get("items", [])
    if not items:
        return ("unknown", "unknown")
    return (items[0]["snippet"]["title"], items[0]["id"])


def main():
    print()
    print("═" * 57)
    print("  DILSEY FRAME — ONE-TIME AUTHORIZATION")
    print("═" * 57)
    print()

    # Check credentials.json exists
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"  ❌ credentials.json not found at:")
        print(f"     {CREDENTIALS_PATH}")
        print()
        print("  Download it from Google Cloud Console:")
        print("  APIs & Services → Credentials → OAuth 2.0 Client IDs → Download JSON")
        print("  Rename to credentials.json and place it in YouTube-Automation/")
        sys.exit(1)

    # Delete any existing (potentially wrong) dilsey token
    if os.path.exists(DILSEY_TOKEN_PATH):
        os.remove(DILSEY_TOKEN_PATH)
        print("  ℹ Removed previous token_dilsey.json (starting fresh)")
        print()

    # Get main channel name for comparison
    main_channel_id = None
    main_channel_name = "main channel"
    if os.path.exists(MAIN_TOKEN_PATH):
        try:
            main_channel_name, main_channel_id = get_channel_name(MAIN_TOKEN_PATH)
        except Exception:
            pass

    print("  A browser window will open in a few seconds.")
    print()
    print("  WHAT TO DO IN THE BROWSER:")
    print("  " + "─" * 45)
    print("  Step 1: Google will show a 'Choose an account' screen")
    print("  Step 2: You will see TWO options:")
    print(f"            riturajhmr@gmail.com    ← DO NOT click this")
    print(f"            Dilsey Frame            ← CLICK THIS ONE")
    print("  Step 3: Click Allow")
    print()
    print("  If you only see riturajhmr@gmail.com, click")
    print("  'Use another account' and look for Dilsey Frame.")
    print("═" * 57)
    print()
    input("  Press Enter to open the browser...")
    print()

    # Run OAuth with select_account + consent to force full account picker
    flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
    creds = flow.run_local_server(
        port=0,
        authorization_prompt_message="",
        prompt="select_account consent",
    )

    # Save token temporarily to verify it
    with open(DILSEY_TOKEN_PATH, "w") as f:
        f.write(creds.to_json())

    # Verify which channel was authorized
    print()
    print("  Checking which channel was authorized...")
    print()

    try:
        authorized_name, authorized_id = get_channel_name(DILSEY_TOKEN_PATH)
    except Exception as e:
        os.remove(DILSEY_TOKEN_PATH)
        print(f"  ❌ Could not verify the authorized channel: {e}")
        print("  token_dilsey.json was NOT saved. Please try again.")
        sys.exit(1)

    if main_channel_id and authorized_id == main_channel_id:
        # Wrong account — delete the bad token
        os.remove(DILSEY_TOKEN_PATH)
        print("  ❌ Wrong account selected!")
        print()
        print(f"     You authorized as: {authorized_name}")
        print(f"     That is the MAIN channel — uploads would still go there.")
        print(f"     token_dilsey.json was NOT saved.")
        print()
        print("  To fix this:")
        print("  1. Run this script again: python tools/authorize_channel.py")
        print("  2. In the browser — look for 'Dilsey Frame' as a SEPARATE")
        print("     account entry, NOT the riturajhmr@gmail.com email.")
        print("  3. Click 'Dilsey Frame', then click Allow.")
        print()
        print("  If Dilsey Frame never appears as a separate option:")
        print("  → Go to youtube.com, switch to Dilsey Frame channel,")
        print("    then Settings → Permissions → add riturajhmr@gmail.com")
        print("    as a Manager. That makes it appear in the OAuth picker.")
        sys.exit(1)
    else:
        print(f"  ✅ Success! Authorized as: {authorized_name} ({authorized_id})")
        print(f"     token_dilsey.json saved.")
        print()
        print("  From now on, selecting 'Dilsey Frame' in the upload UI")
        print("  will automatically upload to this channel — no browser needed.")
        print()


if __name__ == "__main__":
    main()
