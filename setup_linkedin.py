"""
One-time setup for LinkedIn API posting.

Walks you through:
  1. Registering a free LinkedIn Developer App
  2. OAuth 2.0 authorization-code flow in your browser
  3. Saving the access token to ~/.ai_daily_poster/linkedin_credentials.json

Run once, then daily_runner.py can post automatically.
"""

import http.server
import json
import os
import secrets
import socketserver
import sys
import urllib.parse
import webbrowser
from pathlib import Path

import requests

CONFIG_DIR  = Path.home() / ".ai_daily_poster"
CONFIG_FILE = CONFIG_DIR / "linkedin_credentials.json"

REDIRECT_HOST = "localhost"
REDIRECT_PORT = 8765
REDIRECT_PATH = "/callback"
REDIRECT_URL  = f"http://{REDIRECT_HOST}:{REDIRECT_PORT}{REDIRECT_PATH}"

# Required scopes for posting to the user's own feed
SCOPES = ["openid", "profile", "email", "w_member_social"]


def _print_step(n, title):
    print()
    print("─" * 65)
    print(f"  STEP {n}  —  {title}")
    print("─" * 65)


def main():
    print()
    print("=" * 65)
    print("  LinkedIn API setup for ai-daily-poster")
    print("=" * 65)

    _print_step(1, "Register a free LinkedIn Developer App")
    print("""
  1. Open: https://www.linkedin.com/developers/apps/new
  2. App name      : 'AI Daily Poster'  (anything you like)
  3. LinkedIn Page : pick any company page you own.
                     (If you don't have one, create a free page at
                      https://www.linkedin.com/company/setup/new/ — 2 min)
  4. Tick the legal-agreement box → click  Create app

  Now on the app's dashboard, open the 'Products' tab and ADD:
       • 'Sign In with LinkedIn using OpenID Connect'  (auto-approved)
       • 'Share on LinkedIn'                           (auto-approved)

  Then open the 'Auth' tab and ADD this redirect URL:
""")
    print(f"       {REDIRECT_URL}")
    print()
    input("  Press ENTER once your app is set up... ")

    _print_step(2, "Paste your app credentials")
    print("""
  Still on the 'Auth' tab, you'll see 'Client ID' and 'Primary Client Secret'.
""")
    client_id = input("  Client ID:     ").strip()
    secret    = input("  Client Secret: ").strip()
    if not client_id or not secret:
        print("\nERROR: both Client ID and Client Secret are required.")
        sys.exit(1)

    _print_step(3, "Authorize the app in your browser")
    state = secrets.token_urlsafe(16)
    auth_url = (
        "https://www.linkedin.com/oauth/v2/authorization?"
        + urllib.parse.urlencode({
            "response_type": "code",
            "client_id":     client_id,
            "redirect_uri":  REDIRECT_URL,
            "state":         state,
            "scope":         " ".join(SCOPES),
        })
    )
    print(f"\n  Opening: {auth_url[:90]}...\n  (If the browser doesn't open, paste the URL above into one.)")

    received: dict = {}

    class _CB(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != REDIRECT_PATH:
                self.send_response(404)
                self.end_headers()
                return
            received.update(dict(urllib.parse.parse_qsl(parsed.query)))
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"""
                <!DOCTYPE html><html><head><title>Authorized</title></head>
                <body style="font-family:-apple-system,sans-serif;padding:60px;text-align:center">
                  <h1 style="color:#0a66c2">LinkedIn authorization received.</h1>
                  <p>You can close this tab and return to your terminal.</p>
                </body></html>
            """)

        def log_message(self, *a, **kw):
            return  # silence access log

    try:
        with socketserver.TCPServer(("", REDIRECT_PORT), _CB) as httpd:
            httpd.timeout = 180
            webbrowser.open(auth_url)
            print(f"  Listening on {REDIRECT_URL} for the redirect...")
            httpd.handle_request()
    except OSError as e:
        print(f"\nERROR: cannot bind {REDIRECT_URL} — {e}")
        print("Maybe another process is using port 8765? Close it and retry.")
        sys.exit(1)

    if "error" in received:
        print(f"\nERROR: {received['error']} — "
              f"{received.get('error_description', '(no description)')}")
        sys.exit(1)
    if received.get("state") != state:
        print("\nERROR: CSRF state mismatch — aborting for safety.")
        sys.exit(1)
    if "code" not in received:
        print("\nERROR: no authorization code received.")
        sys.exit(1)

    _print_step(4, "Exchange code for access token")
    r = requests.post(
        "https://www.linkedin.com/oauth/v2/accessToken",
        data={
            "grant_type":    "authorization_code",
            "code":          received["code"],
            "redirect_uri":  REDIRECT_URL,
            "client_id":     client_id,
            "client_secret": secret,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=15,
    )
    if r.status_code != 200:
        print(f"\nERROR: token exchange failed ({r.status_code}): {r.text[:400]}")
        sys.exit(1)

    tok = r.json()
    cfg = {
        "client_id":     client_id,
        "client_secret": secret,
        "access_token":  tok["access_token"],
        "expires_in":    tok.get("expires_in"),
        "refresh_token": tok.get("refresh_token"),
        "scope":         tok.get("scope"),
    }
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except Exception:
        pass

    days = (tok.get("expires_in", 5184000)) // 86400
    print(f"""
  SUCCESS!  Token saved to:
    {CONFIG_FILE}

  Valid for ~{days} days. ({"refresh token: yes" if tok.get('refresh_token') else "no refresh token — re-run this script in 2 months"})

  Verify by running:
    python3 -c "from lib.linkedin_client import LinkedInClient; print(LinkedInClient().whoami())"

  Then trigger a manual test post:
    python3 daily_runner.py --dry-run    # see what would be posted
    python3 daily_runner.py              # actually post
""")


if __name__ == "__main__":
    main()
