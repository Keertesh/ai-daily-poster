"""
Scan a directory for git repos and pick out:
  - NEW repos       (not seen in state file before)
  - UPDATED repos   (commits authored in the last N hours)

Each result carries metadata used by the post generator:
  - human-readable name
  - description       (first paragraph of README.md)
  - top file types    (rough tech-stack hint)
  - clickable GitHub URL (derived from `git remote get-url origin`)
"""

import subprocess
from datetime import datetime, timedelta
from pathlib import Path


def is_git_repo(path: Path) -> bool:
    return (path / ".git").is_dir()


def git_remote_url(repo: Path) -> str | None:
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=5,
        )
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
    except Exception:
        return None


def recent_commits(repo: Path, since_iso: str) -> list:
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "log",
             f"--since={since_iso}",
             "--pretty=format:%H%x09%s",
             "--no-merges"],
            capture_output=True, text=True, timeout=10,
        )
    except Exception:
        return []
    out = []
    for line in (r.stdout or "").strip().split("\n"):
        if "\t" in line:
            sha, subj = line.split("\t", 1)
            out.append({"sha": sha, "subject": subj.strip()})
    return out


def _readme_description(readme: Path) -> str:
    """Pull the first non-heading paragraph from README.md, capped at 240 chars."""
    if not readme.exists():
        return ""
    try:
        text = readme.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""
    para, started = [], False
    for line in text.splitlines()[1:]:    # skip title
        s = line.strip()
        if s.startswith("#") or s.startswith("---") or s.startswith("==="):
            if started:
                break
            continue
        if not s:
            if started:
                break
            continue
        # Skip badges and links-only lines
        if s.startswith("![") or s.startswith("[!["):
            continue
        started = True
        para.append(s)
    out = " ".join(para).strip()
    return out[:240]


def _detect_languages(repo: Path) -> list:
    """Cheap language detection by file extension counts (top 4 returned)."""
    exts = {
        "py":   "Python",
        "js":   "JavaScript",
        "ts":   "TypeScript",
        "tsx":  "TypeScript",
        "jsx":  "JavaScript",
        "rs":   "Rust",
        "go":   "Go",
        "java": "Java",
        "kt":   "Kotlin",
        "swift":"Swift",
        "rb":   "Ruby",
        "cpp":  "C++",
        "c":    "C",
        "cs":   "C#",
        "html": "HTML",
        "css":  "CSS",
        "scss": "CSS",
        "sh":   "Shell",
        "ipynb":"Jupyter",
    }
    skip = {".git", "node_modules", "venv", "env", "__pycache__",
            ".venv", "dist", "build", "target", ".next"}
    counts: dict = {}
    for f in repo.rglob("*"):
        if not f.is_file():
            continue
        if any(p in skip for p in f.parts):
            continue
        e = f.suffix.lower().lstrip(".")
        if e in exts:
            counts[exts[e]] = counts.get(exts[e], 0) + 1
    return [k for k, _ in sorted(counts.items(), key=lambda kv: -kv[1])][:4]


def latest_commit_timestamp(repo: Path) -> float:
    """Return the Unix timestamp of the most recent commit (0.0 if unavailable)."""
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "log", "-1", "--format=%ct"],
            capture_output=True, text=True, timeout=5,
        )
        if r.returncode == 0 and r.stdout.strip():
            return float(r.stdout.strip())
    except Exception:
        pass
    return 0.0


def repo_metadata(repo: Path) -> dict:
    return {
        "path":             str(repo),
        "name":             repo.name,
        "description":      _readme_description(repo / "README.md"),
        "languages":        _detect_languages(repo),
        "remote_url":       git_remote_url(repo),
        "commit_timestamp": latest_commit_timestamp(repo),
    }


def scan(watch_dir: Path, state: dict, since_hours: int = 24) -> dict:
    """
    Returns:
      {
        "new_repos":     [meta, …],     # not in state.known_repos
        "updated_repos": [meta+commits, …]  # known repos with new commits
      }

    `state` is the loaded state.json (used to remember what we've seen).
    """
    since_iso = (datetime.now() - timedelta(hours=since_hours)).isoformat()
    known     = set(state.get("known_repos", []))

    new_repos, updated_repos = [], []

    if not watch_dir.exists():
        return {"new_repos": [], "updated_repos": []}

    for entry in sorted(watch_dir.iterdir()):
        if not entry.is_dir() or not is_git_repo(entry):
            continue

        meta = repo_metadata(entry)
        path = meta["path"]

        if path not in known:
            # New repo. Flag whether it needs a GitHub remote created.
            meta["needs_remote"] = meta["remote_url"] is None
            new_repos.append(meta)
        else:
            commits = recent_commits(entry, since_iso)
            if commits:
                meta["commits"] = commits
                updated_repos.append(meta)

    # Sort new repos newest-first so today's auto-generated project
    # always beats stale repos that were never pushed.
    new_repos.sort(key=lambda m: m.get("commit_timestamp", 0), reverse=True)

    # Sort updated repos by commit count (most active first).
    updated_repos.sort(key=lambda m: len(m.get("commits", [])), reverse=True)

    return {"new_repos": new_repos, "updated_repos": updated_repos}
