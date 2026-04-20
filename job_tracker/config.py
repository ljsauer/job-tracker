"""
Configuration and path constants.
"""

from pathlib import Path

# --- Directory layout ---
ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
CREDENTIALS_DIR = ROOT_DIR / "credentials"

DATA_FILE = DATA_DIR / "applications.json"
TOKEN_FILE = CREDENTIALS_DIR / "token.json"
CREDENTIALS_FILE = CREDENTIALS_DIR / "google_credentials.json"

# Ensure dirs exist at import time
DATA_DIR.mkdir(exist_ok=True)
CREDENTIALS_DIR.mkdir(exist_ok=True)

# --- Gmail ---
GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# Keywords used to pre-filter emails before sending to Claude.
# Tuned to catch application confirmations and recruiter outreach.
GMAIL_SEARCH_QUERY = (
    "(subject:(application OR applied OR applying OR opportunity OR position OR role OR interview "
    "newer_than:2d"
)

# --- Anthropic ---
# Model used for email extraction. Haiku is fast and cheap for this task.
ANTHROPIC_MODEL = "claude-haiku-4-5-20251001"
