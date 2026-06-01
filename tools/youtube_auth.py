"""
youtube_auth.py — OAuth2 helper for YouTube Data API v3.

Shared by all other tools. Call get_youtube_service() to get an authenticated
API client. Handles token loading, auto-refresh, and first-time browser OAuth.

CHANNEL SWITCHING
-----------------
Each YouTube channel (including Brand Accounts) requires its own OAuth token.
- "main"   → token.json          (rituraj kushwaha main channel)
- "dilsey" → token_dilsey.json   (Dilsey Frame brand account)

When token_dilsey.json is missing, this module opens a browser OAuth flow.
IMPORTANT: In the browser, you MUST click "Switch account" and select
"Dilsey Frame" (the brand account), NOT the personal Google account.
If you pick the wrong account, the upload will go to the main channel again.
After authorizing, the system verifies the token is for a different channel
than the main one and raises an error if it isn't.
"""

import os
import logging

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREDENTIALS_PATH = os.path.join(BASE_DIR, "credentials.json")

# Known channels and their token files
CHANNEL_TOKENS = {
    "main":   os.path.join(BASE_DIR, "token.json"),
    "dilsey": os.path.join(BASE_DIR, "token_dilsey.json"),
}


def get_youtube_service(channel: str = "main"):
    """
    Returns an authenticated YouTube Data API v3 service object for the given channel.

    Args:
        channel: One of "main" or "dilsey". Determines which token file is used.

    - If the channel's token file exists and is valid, uses it directly.
    - If expired, auto-refreshes using the saved refresh_token.
    - If missing or refresh fails, opens a browser OAuth flow and saves a new token.
      For "dilsey": after OAuth, verifies the token is NOT for the main channel.

    Raises:
        FileNotFoundError: If credentials.json is missing.
        ValueError: If an unknown channel name is provided, or if "dilsey" OAuth
                    was completed but the main account was selected in the browser.
        Exception: If OAuth flow fails.
    """
    if channel not in CHANNEL_TOKENS:
        raise ValueError(f"Unknown channel '{channel}'. Valid options: {list(CHANNEL_TOKENS.keys())}")

    token_path = CHANNEL_TOKENS[channel]

    if not os.path.exists(CREDENTIALS_PATH):
        raise FileNotFoundError(
            f"credentials.json not found at {CREDENTIALS_PATH}.\n"
            "Download it from Google Cloud Console:\n"
            "  APIs & Services → Credentials → OAuth 2.0 Client IDs → Download JSON\n"
            "Rename the file to credentials.json and place it in the YouTube-Automation/ folder."
        )

    creds = None
    needs_fresh_oauth = False

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        log.debug(f"Loaded {os.path.basename(token_path)} for channel '{channel}'")
    else:
        needs_fresh_oauth = True

    if creds and creds.expired and creds.refresh_token:
        log.info(f"Access token expired for '{channel}' — refreshing...")
        try:
            creds.refresh(Request())
            _save_token(creds, token_path)
            log.info("Token refreshed successfully")
        except Exception as e:
            log.warning(f"Token refresh failed ({e}) — running full OAuth flow")
            creds = None
            needs_fresh_oauth = True

    if not creds or not creds.valid:
        needs_fresh_oauth = True

    if needs_fresh_oauth:
        if channel == "dilsey":
            log.info(
                "\n"
                "╔══════════════════════════════════════════════════════════════╗\n"
                "║  DILSEY FRAME — AUTHORIZATION REQUIRED                      ║\n"
                "║                                                              ║\n"
                "║  A browser window will open. Steps:                         ║\n"
                "║  1. Sign in with riturajhmr@gmail.com as usual              ║\n"
                "║  2. Google will show a 'Choose a channel' screen            ║\n"
                "║  3. Select 'Dilsey Frame' from the list                     ║\n"
                "║  4. Click Allow                                              ║\n"
                "║                                                              ║\n"
                "║  If no channel picker appears, see the terminal for help.   ║\n"
                "╚══════════════════════════════════════════════════════════════╝"
            )
        else:
            log.info(f"No valid token for '{channel}' — starting browser OAuth flow")

        flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)

        if channel == "dilsey":
            # prompt=consent forces Google to show the full OAuth flow again,
            # including the YouTube "Choose a channel" step where the user
            # must select "Dilsey Frame" instead of the default main channel.
            creds = flow.run_local_server(
                port=0,
                authorization_prompt_message="",
                prompt="select_account consent",
            )
        else:
            creds = flow.run_local_server(port=0, authorization_prompt_message="")
        _save_token(creds, token_path)
        log.info(f"OAuth complete — {os.path.basename(token_path)} saved")

        # For dilsey: verify the authorized channel is different from the main one
        if channel == "dilsey":
            _verify_dilsey_token(creds, token_path)

    return build("youtube", "v3", credentials=creds)


def _verify_dilsey_token(creds: Credentials, token_path: str) -> None:
    """
    After OAuth for the dilsey channel, confirm the token is NOT for the main channel.
    If it is, delete the bad token and raise a clear error with instructions.
    """
    try:
        # Get the main channel ID from the main token (if it exists)
        main_token_path = CHANNEL_TOKENS["main"]
        main_channel_id = None
        if os.path.exists(main_token_path):
            main_creds = Credentials.from_authorized_user_file(main_token_path, SCOPES)
            main_yt = build("youtube", "v3", credentials=main_creds)
            main_resp = main_yt.channels().list(part="id", mine=True).execute()
            items = main_resp.get("items", [])
            if items:
                main_channel_id = items[0]["id"]

        # Get the channel ID from the new dilsey token
        dilsey_yt = build("youtube", "v3", credentials=creds)
        dilsey_resp = dilsey_yt.channels().list(part="snippet,id", mine=True).execute()
        dilsey_items = dilsey_resp.get("items", [])

        if not dilsey_items:
            os.remove(token_path)
            raise ValueError(
                "Could not identify the YouTube channel for the Dilsey Frame token. "
                "Please try authorizing again."
            )

        dilsey_channel_id   = dilsey_items[0]["id"]
        dilsey_channel_name = dilsey_items[0]["snippet"]["title"]

        log.info(f"Dilsey token authorized as channel: '{dilsey_channel_name}' (id: {dilsey_channel_id})")

        if main_channel_id and dilsey_channel_id == main_channel_id:
            os.remove(token_path)
            raise ValueError(
                f"\n\n"
                f"  ❌  Wrong account selected during Dilsey Frame authorization!\n\n"
                f"  You signed in as '{dilsey_channel_name}' — which is the MAIN channel.\n"
                f"  Videos will still go to the main channel.\n\n"
                f"  To fix this:\n"
                f"  1. Try uploading to Dilsey Frame again — the browser will open.\n"
                f"  2. In the browser, click 'Switch account' or 'Use another account'.\n"
                f"  3. Select 'Dilsey Frame' (it appears as a separate account option).\n"
                f"  4. Complete the authorization.\n\n"
                f"  If Dilsey Frame doesn't appear, go to youtube.com → click your avatar\n"
                f"  → 'Switch account' to confirm Dilsey Frame is a channel on this Google account.\n"
            )

        log.info(f"Dilsey Frame token verified — uploads will go to '{dilsey_channel_name}'")

    except ValueError:
        raise
    except Exception as e:
        log.warning(f"Could not verify Dilsey Frame token ({e}) — proceeding anyway")


def _save_token(creds: Credentials, token_path: str) -> None:
    with open(token_path, "w") as f:
        f.write(creds.to_json())
