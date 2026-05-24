"""
Wrap the `gh` CLI for auto-creating GitHub repos for new local projects.

Used when daily_runner finds a local folder that is a git repo but has no
`origin` remote yet — it runs `gh repo create … --push` to publish it,
then returns the new repo URL.

Safety:
  - Requires `gh auth login` to have been run interactively first.
  - Skips any folder that contains a `.no-auto-publish` file at its root
    (an opt-out for things you do NOT want made public).
  - Always creates public repos (the whole point is to share your AI work);
    flip `public=False` if you want private.
"""

import subprocess
from pathlib import Path


def gh_available() -> bool:
    try:
        return subprocess.run(["gh", "--version"], capture_output=True,
                              timeout=3).returncode == 0
    except Exception:
        return False


def gh_authenticated() -> bool:
    try:
        return subprocess.run(["gh", "auth", "status"], capture_output=True,
                              timeout=5).returncode == 0
    except Exception:
        return False


def is_opted_out(local_path: Path) -> bool:
    return (local_path / ".no-auto-publish").exists()


def _run(cmd: list, cwd: Path | None = None, timeout: int = 60) -> tuple:
    """Run a command, return (ok, stdout, stderr)."""
    try:
        r = subprocess.run(cmd, cwd=str(cwd) if cwd else None,
                           capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout.strip(), r.stderr.strip()
    except Exception as e:
        return False, "", str(e)


def create_repo_and_push(local_path: Path, public: bool = True) -> str | None:
    """
    Create a GitHub repo for this local directory and push it.
    Returns the repo URL on success, or None on any failure
    (with errors printed for the launchd log).
    """
    if not gh_available():
        print(f"[gh] gh CLI not installed — skipping {local_path.name}")
        return None
    if not gh_authenticated():
        print(f"[gh] gh CLI not authenticated. Run: gh auth login")
        return None
    if is_opted_out(local_path):
        print(f"[gh] {local_path.name} has .no-auto-publish — skipping")
        return None

    name = local_path.name

    # Initialise git if missing
    if not (local_path / ".git").is_dir():
        ok, _, err = _run(["git", "init"], cwd=local_path, timeout=10)
        if not ok:
            print(f"[gh] git init failed: {err}")
            return None
        _run(["git", "add", "-A"], cwd=local_path, timeout=30)
        ok, _, err = _run(["git", "commit", "-m", "Initial commit"],
                          cwd=local_path, timeout=15)
        if not ok and "nothing to commit" not in err:
            print(f"[gh] initial commit failed: {err}")
            return None

    # Make sure there's at least one commit (gh repo create --push needs that)
    ok, sha, _ = _run(["git", "rev-parse", "HEAD"], cwd=local_path, timeout=5)
    if not ok or not sha:
        print(f"[gh] {name} has no commits yet — skipping")
        return None

    visibility = "--public" if public else "--private"
    ok, out, err = _run(
        ["gh", "repo", "create", name, visibility,
         "--source", ".", "--remote", "origin", "--push"],
        cwd=local_path, timeout=120,
    )
    if not ok:
        print(f"[gh] repo create failed for {name}: {err}")
        return None

    # gh prints the URL on success; otherwise look it up
    if "https://github.com/" in out:
        for tok in out.split():
            if tok.startswith("https://github.com/"):
                return tok.strip().rstrip(".")
    ok, url, _ = _run(["gh", "repo", "view", "--json", "url", "-q", ".url"],
                      cwd=local_path, timeout=10)
    return url if ok else None
