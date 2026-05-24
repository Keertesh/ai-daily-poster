"""
LinkedIn UGC Posts API client.

Wraps:
  - Auth token storage (~/.ai_daily_poster/linkedin_credentials.json)
  - GET  /v2/userinfo            → resolve author URN
  - POST /v2/ugcPosts            → publish a text post to the user's feed
"""

import json
import os
from pathlib import Path

import requests

CONFIG_DIR  = Path.home() / ".ai_daily_poster"
CONFIG_FILE = CONFIG_DIR / "linkedin_credentials.json"

API_BASE = "https://api.linkedin.com"


class LinkedInError(Exception):
    pass


class LinkedInClient:
    """Thin wrapper around the UGC Posts API for personal-feed text posts."""

    def __init__(self, config_path: Path = CONFIG_FILE):
        self.config_path = config_path
        self.cfg = self._load_config()
        self.author_urn = self.cfg.get("author_urn")

    # ── Config ────────────────────────────────────────────────────────────────
    def _load_config(self) -> dict:
        if not self.config_path.exists():
            raise LinkedInError(
                f"LinkedIn not configured. Run `python3 setup_linkedin.py` first."
            )
        with open(self.config_path) as f:
            return json.load(f)

    def _save_config(self):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w") as f:
            json.dump(self.cfg, f, indent=2)
        try:
            os.chmod(self.config_path, 0o600)
        except Exception:
            pass

    def _auth_headers(self) -> dict:
        return {
            "Authorization":            f"Bearer {self.cfg['access_token']}",
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type":             "application/json",
            "LinkedIn-Version":         "202405",
        }

    # ── Identity ──────────────────────────────────────────────────────────────
    def whoami(self) -> str:
        """
        Returns the user's URN (e.g. 'urn:li:person:abc123'), caching it
        in the config file so we don't re-query on every post.
        """
        if self.author_urn:
            return self.author_urn

        # Prefer OIDC /userinfo (returns 'sub' as the person id)
        r = requests.get(f"{API_BASE}/v2/userinfo", headers=self._auth_headers(),
                         timeout=10)
        if r.status_code != 200:
            # Fall back to the older /me endpoint
            r = requests.get(f"{API_BASE}/v2/me", headers=self._auth_headers(),
                             timeout=10)
        if r.status_code == 401:
            raise LinkedInError("access_token rejected — re-run setup_linkedin.py")
        if r.status_code != 200:
            raise LinkedInError(f"whoami failed: {r.status_code} {r.text[:200]}")

        data    = r.json()
        user_id = data.get("sub") or data.get("id")
        if not user_id:
            raise LinkedInError(f"no user id in /userinfo response: {data}")

        urn = f"urn:li:person:{user_id}"
        self.cfg["author_urn"] = urn
        self.author_urn        = urn
        self._save_config()
        return urn

    # ── Posting ───────────────────────────────────────────────────────────────
    def post_text(self, text: str, visibility: str = "PUBLIC") -> dict:
        """
        Publish a text-only post to the user's personal feed.

        visibility:
          "PUBLIC"      — anyone on LinkedIn can see it (default)
          "CONNECTIONS" — your network only
        """
        author = self.whoami()
        body = {
            "author":          author,
            "lifecycleState":  "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary":     {"text": text},
                    "shareMediaCategory":  "NONE",
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": visibility,
            },
        }
        r = requests.post(
            f"{API_BASE}/v2/ugcPosts",
            headers=self._auth_headers(),
            json=body,
            timeout=15,
        )
        if r.status_code == 401:
            raise LinkedInError("access_token expired — re-run setup_linkedin.py")
        if r.status_code == 403:
            raise LinkedInError(
                "403 from LinkedIn — your app probably lacks the "
                "'w_member_social' scope. Add the 'Share on LinkedIn' "
                "product to your app at developers.linkedin.com."
            )
        if r.status_code not in (200, 201):
            raise LinkedInError(f"post failed: {r.status_code} {r.text[:300]}")

        post_urn = r.headers.get("x-restli-id") or r.headers.get("X-RestLi-Id")
        return {
            "ok":       True,
            "post_urn": post_urn,
            "url":      f"https://www.linkedin.com/feed/update/{post_urn}/"
                        if post_urn else None,
        }
