"""
Daily orchestrator.

Run once per day (via launchd). Each run:
  1. Scan WATCH_DIR for git repos
  2. For any NEW local repo without a GitHub remote → `gh repo create --push`
  3. Decide what to post about (new repo > most-active updated repo)
  4. Generate the post text
  5. Post via LinkedIn API; on failure, save a copy-pasteable draft

Flags:
  --dry-run      Generate the post but do NOT publish or modify state
  --once <path>  Force a post about a specific repo path (testing)
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Make `lib.*` importable when run via launchd
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.repo_scanner import scan
from lib.post_generator import (
    generate_update_post, generate_new_project_post,
)
from lib.github_helper import create_repo_and_push

# ── Config ────────────────────────────────────────────────────────────────────
WATCH_DIR  = Path.home() / "Documents" / "AI" / "Claude"
STATE_DIR  = Path.home() / ".ai_daily_poster"
STATE_FILE = STATE_DIR / "state.json"
DRAFTS_DIR = STATE_DIR / "drafts"
LOG_FILE   = STATE_DIR / "run.log"

# Folders that should never be posted about (utility repos, not AI projects)
SELF_NAME = Path(__file__).resolve().parent.name
EXCLUDED_NAMES = {SELF_NAME, "ai-project-creator"}


# ── State helpers ─────────────────────────────────────────────────────────────
def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {"known_repos": [], "day_counter": 0, "last_run": None}


def save_state(state: dict):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


def log(msg: str):
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except Exception:
        pass


def save_draft(text: str, kind: str) -> Path:
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H%M")
    path = DRAFTS_DIR / f"{ts}_{kind}.txt"
    path.write_text(text)
    return path


# ── LinkedIn posting (wrapped so import errors don't crash the runner) ───────
def try_post(text: str) -> tuple:
    """Returns (ok, info)."""
    try:
        from lib.linkedin_client import LinkedInClient, LinkedInError
    except ImportError as e:
        return False, f"linkedin_client import failed: {e}"
    try:
        client = LinkedInClient()
        result = client.post_text(text, visibility="PUBLIC")
        return True, f"posted (urn={result.get('post_urn')}, url={result.get('url')})"
    except Exception as e:
        return False, str(e)


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="Generate the post but do not publish or modify state")
    ap.add_argument("--watch-dir", type=Path, default=WATCH_DIR,
                    help=f"Directory to scan (default {WATCH_DIR})")
    ap.add_argument("--no-auto-create", action="store_true",
                    help="Don't auto-create GitHub repos for new local folders")
    args = ap.parse_args()

    state = load_state()
    log(f"=== Daily run start ===  watch={args.watch_dir}  dry_run={args.dry_run}")

    if not args.watch_dir.exists():
        log(f"ERROR: watch dir does not exist: {args.watch_dir}")
        return 1

    found = scan(args.watch_dir, state, since_hours=24)
    new_repos     = [m for m in found["new_repos"]     if m["name"] not in EXCLUDED_NAMES]
    updated_repos = [m for m in found["updated_repos"] if m["name"] not in EXCLUDED_NAMES]
    log(f"Scan: {len(new_repos)} new, {len(updated_repos)} updated repo(s)")

    # ── Auto-create GitHub repos for new local folders missing a remote ──────
    if not args.no_auto_create:
        for meta in new_repos:
            if meta.get("needs_remote"):
                log(f"Auto-creating GitHub repo for: {meta['name']}")
                if args.dry_run:
                    log(f"  (dry-run, skipping actual `gh repo create`)")
                    continue
                url = create_repo_and_push(Path(meta["path"]), public=True)
                if url:
                    meta["remote_url"] = url
                    log(f"  Created and pushed: {url}")
                else:
                    log(f"  Failed (see above). Skipping post for this repo.")

    # ── Pick what to post about ──────────────────────────────────────────────
    post_text, post_kind, posted_about = None, None, None

    publishable_new = [m for m in new_repos if m.get("remote_url")]
    if publishable_new:
        target    = publishable_new[0]
        state["day_counter"] = state.get("day_counter", 0) + 1
        post_text    = generate_new_project_post(target, day_number=state["day_counter"])
        post_kind    = "new-project"
        posted_about = target["path"]
    elif updated_repos:
        target    = updated_repos[0]   # already sorted by commit count
        state["day_counter"] = state.get("day_counter", 0) + 1
        post_text    = generate_update_post(target, state["day_counter"])
        post_kind    = "update"
        posted_about = target["path"]

    if post_text is None:
        log("Nothing posted: no new repos or commits in the last 24 h.")
        if not args.dry_run:
            state["last_run"] = datetime.now().isoformat()
            save_state(state)
        return 0

    log(f"Generated {post_kind} post ({len(post_text)} chars):")
    log("─" * 60)
    for line in post_text.splitlines():
        log("  " + line)
    log("─" * 60)

    if args.dry_run:
        log("DRY RUN: not posting and not updating state.")
        # Still save a draft so user can preview formatted output
        draft = save_draft(post_text, f"{post_kind}_dryrun")
        log(f"Draft written to: {draft}")
        return 0

    # ── Publish ───────────────────────────────────────────────────────────────
    ok, info = try_post(post_text)
    if ok:
        log(f"LinkedIn: {info}")
    else:
        log(f"LinkedIn API failed: {info}")
        draft = save_draft(post_text, post_kind)
        log(f"Saved draft to: {draft}")
        log("Hint: run `python3 setup_linkedin.py` to (re-)authorize the API.")

    # ── Update state ─────────────────────────────────────────────────────────
    # Mark EVERY discovered repo (new + updated) as known so they never
    # resurface as "new" on the next run, even if we only posted about one.
    known = set(state.get("known_repos", []))
    for m in new_repos + updated_repos:
        known.add(m["path"])
    state["known_repos"] = sorted(known)
    state["last_run"] = datetime.now().isoformat()
    save_state(state)

    log("=== Daily run end ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
