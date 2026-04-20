# Job Application Tracker

A lightweight Streamlit app for tracking job applications, 
with Gmail integration for automated data entry, powered by Claude.

## Stack

| Layer        | Choice                                | Why                                        |
|--------------|---------------------------------------|--------------------------------------------|
| UI           | Streamlit                             | Fast to iterate, zero frontend boilerplate |
| Storage      | JSON (`data/applications.json`)       | Human-readable, portable, inspectable      |
| Email fetch  | Gmail API (OAuth2, read-only scope)   | Secure; never stores your password         |
| Extraction   | Claude Haiku                          | Fast, cheap, good enough for emails        |

## Setup

### 1. Install dependencies

```bash
uv venv
source .venv/bin/activate
uv sync
```

### 2. Set your Anthropic API key in your terminal

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Add to your shell profile (`~/.zshrc`, `~/.bashrc`) to persist it.

### 3. Set up Gmail API credentials (for email import)

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project (or select an existing one)
3. Enable the **Gmail API** (APIs & Services → Library → search "Gmail API")
4. Create credentials:
   - APIs & Services → Credentials → Create Credentials → OAuth client ID
   - Application type: **Desktop app**
   - Download the JSON file
5. Save it as `credentials/google_credentials.json`
6. Under **OAuth consent screen**, add your Gmail address as a test user

On first use, the app will open a browser window for you to authorize access.
The token is saved to `credentials/token.json` (gitignored).

> **Scope:** The app requests `gmail.readonly` only — it cannot send, delete, or
> modify any email.

### 4. Run

```bash
cd job_tracker
streamlit run presentation/app.py

# If you get errors reading the api key for Anthropic, run:
ANTHROPIC_API_KEY=$(echo $ANTHROPIC_API_KEY) streamlit run app.py
```

## File layout

```
job_tracker/
├── app.py              # Streamlit UI (all pages)
├── db.py               # JSON read/write layer
├── gmail_parser.py     # Gmail OAuth2 + Claude extraction pipeline
├── models.py           # JobApplication dataclass + ApplicationStatus enum
├── config.py           # Paths, constants, search query tuning
├── credentials/
│     ├── google_credentials.json   # You provide this (see Setup)
│     └── token.json                # Auto-generated on first auth
└── data/
      └── applications.json         # Auto-created on first save
.gitignore              # Excludes /credentials and /data
```

## Customizing the Gmail search query

Edit `GMAIL_SEARCH_QUERY` in `config.py` to tune which emails are fetched.
The default catches confirmation emails, recruiter outreach, and rejections
from the past 30 days. Gmail search operators are documented
[here](https://support.google.com/mail/answer/7190).
