"""
Gmail integration: OAuth2 authentication and email fetching

Authentication flow:
  1. First run: opens a browser window for Google OAuth consent.
  2. Token saved to credentials/token.json — never committed to git.
  3. Subsequent runs refresh silently.
"""

import base64
from streamlit.logger import get_logger
import socket
import wsgiref.simple_server
import wsgiref.util

from job_tracker import db
from job_tracker.config import settings
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import webbrowser
from google_auth_oauthlib.flow import _RedirectWSGIApp, _WSGIRequestHandler


logger = get_logger(__name__)


class GmailParser:
    def __init__(self):
        self.gmail_service = None

    def get_gmail_service(self):
        creds = self._get_credentials()
        if not creds or not creds.valid:
            raise RuntimeError("Failed to obtain valid credentials.")
        return build("gmail", "v1", credentials=creds)

    def _get_credentials(self):
        creds = None
        if settings.token_file.exists():
            try:
                creds = Credentials.from_authorized_user_file(
                    str(settings.token_file), settings.gmail_scopes
                )
            except Exception as e:
                logger.warning(f"Malformed token file, wiping. Cause: {e}")
                settings.token_file.unlink()
                creds = None

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                logger.error(f"Token refresh failed, forcing re-auth: {e}")
                settings.token_file.unlink()
                creds = None

        if not creds or not creds.valid:
            self._authorize()

        return creds

    def _authorize(self):
        flow = InstalledAppFlow.from_client_secrets_file(
            str(settings.credentials_file), settings.gmail_scopes
        )
        creds = self._run_local_server_force_port(flow)
        with settings.token_file.open("w") as f:
            f.write(creds.to_json())
        return creds

    @staticmethod
    def _run_local_server_force_port(self, flow):
        wsgi_app = _RedirectWSGIApp(
            "Authorization complete. You may close this window."
        )
        server = wsgiref.simple_server.make_server(
            "localhost",
            8080,
            wsgi_app,
            handler_class=_WSGIRequestHandler,
        )
        server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        redirect_uri = "http://localhost:8080/"
        flow.redirect_uri = redirect_uri

        auth_url, _ = flow.authorization_url()
        webbrowser.open(auth_url)

        server.handle_request()
        server.server_close()

        auth_response = wsgi_app.last_request_uri
        flow.fetch_token(authorization_response=auth_response)
        return flow.credentials

    def fetch_recent_job_emails(self, max_results: int = 25):
        service = self.get_gmail_service()

        result = (
            service.users()
            .messages()
            .list(
                userId="me",
                q=settings.gmail_search_query,
                maxResults=max_results,
            )
            .execute()
        )

        messages = result.get("messages", [])
        return [
            self._parse_email(msg_ref, service)
            for msg_ref in messages
            if not db.email_id_exists(msg_ref["id"])
        ]

    def _decode_body(self, payload: dict) -> str:
        """Recursively extract plain-text body from a Gmail message payload."""
        mime = payload.get("mimeType", "")

        if mime == "text/plain":
            data = payload.get("body", {}).get("data", "")
            return base64.urlsafe_b64decode(data + "==").decode(
                "utf-8", errors="replace"
            )

        if mime.startswith("multipart/"):
            parts = payload.get("parts", [])
            # Prefer plain text; fall back to HTML
            for part in parts:
                if part.get("mimeType") == "text/plain":
                    return self._decode_body(part)
            for part in parts:
                text = self._decode_body(part)
                if text:
                    return text

        return ""

    def _parse_email(self, msg_ref, service):
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=msg_ref["id"], format="full")
            .execute()
        )

        headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
        body = self._decode_body(msg["payload"])

        return {
            "id": msg_ref["id"],
            "subject": headers.get("Subject", "(no subject)"),
            "sender": headers.get("From", ""),
            "body": body[:4000],
        }
