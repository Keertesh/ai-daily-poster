# AI Daily Poster

Automated LinkedIn "build-in-public" bot for AI side-projects.

Every day at 09:00 it:

1. Scans `~/Documents/AI/Claude/` for git repos
2. Detects **new local projects** that don't have a GitHub remote yet,
   and auto-creates one via the `gh` CLI (`gh repo create … --push`)
3. Detects **commits in the last 24 hours** in known repos
4. Picks the most newsworthy item (new project beats update)
5. Generates a LinkedIn-ready post with hashtag rotation
6. Publishes it to your feed via the official LinkedIn UGC Posts API
7. If posting fails, writes the post text to a draft file you can
   copy-paste manually

ToS-compliant (uses the official API, no browser automation).
Token lives at `~/.ai_daily_poster/linkedin_credentials.json` with `0600` perms.

---

## Quick start

```bash
git clone <your-fork-of-this-repo>
cd ai-daily-poster
pip3 install -r requirements.txt

# 1. one-time LinkedIn OAuth (15 min — needs a free LinkedIn Developer App)
python3 setup_linkedin.py

# 2. one-time gh CLI auth so the bot can auto-create new GitHub repos
gh auth login

# 3. dry-run to preview today's post without publishing
python3 daily_runner.py --dry-run

# 4. install the launchd job (runs daily at 09:00)
./schedule/install.sh
```

---

## What gets posted

### "New project" post (when a new repo is detected)

```
Just open-sourced my newest AI experiment.

-> AIFaceTracker

A real-time face tracker that detects faces, recognises people by name,
greets them by voice, and reads 14 distinct emotions from facial expressions...

Built with: Python

Try it: https://github.com/Keertesh/AIFaceTracker

Stay tuned for more daily AI experiments.

#AI #Python #OpenSource #BuildInPublic #ComputerVision #FaceRecognition ...
```

### "Update" post (when an existing repo has commits)

```
Day 5 of getting my hands dirty with AI.

Today's improvements to AIFaceTracker:

- Replace voice prompt with on-screen banner; louder, blocking beep
- Gate the 'ask for name' prompt + add R key to wipe known faces
- Expand emotion detection from 7 to 14 emotions with AU-grounded mapping

Repo: https://github.com/Keertesh/AIFaceTracker

Building daily, sharing publicly. Stay tuned.

#AI #Python #OpenSource #BuildInPublic #ComputerVision #FaceRecognition ...
```

Hashtags are picked from a pool of ~50, with always-include "core" tags
(`#AI`, `#Python`, `#OpenSource`, `#BuildInPublic`, `#100DaysOfCode`)
plus topic-specific tags triggered by keywords in the repo
name / description / commit subjects (e.g. `face` → `#ComputerVision
#FaceRecognition #FacialDetection`).

---

## LinkedIn API setup walkthrough

`setup_linkedin.py` is interactive, but here's what it asks you to do:

1. **Create a free LinkedIn Developer App**
   - Open https://www.linkedin.com/developers/apps/new
   - App name: anything (e.g. *AI Daily Poster*)
   - LinkedIn Page: pick any company page you own. If you don't have
     one, create a free one at https://www.linkedin.com/company/setup/new/
     (takes 2 minutes — you can use your own name as the company).
   - Tick the legal agreement, click **Create app**

2. **Add the right products** (on the app's *Products* tab)
   - `Sign In with LinkedIn using OpenID Connect` (auto-approved)
   - `Share on LinkedIn` (auto-approved) — this is what gives the
     `w_member_social` scope needed for posting

3. **Add the redirect URL** (on the app's *Auth* tab)
   ```
   http://localhost:8765/callback
   ```

4. **Run `python3 setup_linkedin.py`** and paste the *Client ID* and
   *Primary Client Secret* it asks for. The script will open your
   browser, you authorize the app, and the script captures the
   redirect on `localhost:8765` and exchanges the code for an access
   token (~60 days validity).

---

## File layout

```
ai-daily-poster/
├── README.md
├── requirements.txt              requests
├── .gitignore                    (excludes ~/.ai_daily_poster/* secrets)
├── setup_linkedin.py             one-time OAuth wizard
├── daily_runner.py               main orchestrator (the cron entry-point)
├── lib/
│   ├── linkedin_client.py        UGC Posts API wrapper
│   ├── repo_scanner.py           git repo + commit detection
│   ├── post_generator.py         post text + hashtag rotation
│   └── github_helper.py          gh CLI auto-create
└── schedule/
    ├── com.keertesh.aidailyposter.plist.template
    └── install.sh                renders the plist + launchctl load
```

Persistent data (not in the repo) lives in `~/.ai_daily_poster/`:

```
~/.ai_daily_poster/
├── linkedin_credentials.json     access_token (0600 perms)
├── state.json                    known_repos[], day_counter, last_run
├── run.log                       launchd stdout
├── run.error.log                 launchd stderr
└── drafts/
    └── 2026-05-25_0900_update.txt   fallback drafts if API posting fails
```

---

## Controls

| Command | What it does |
|---|---|
| `python3 daily_runner.py --dry-run` | Preview today's post (no posting, no state change) |
| `python3 daily_runner.py` | Run the full daily flow (post + update state) |
| `launchctl start com.keertesh.aidailyposter` | Trigger the launchd job immediately |
| `./schedule/install.sh` | Install / reinstall the launchd job |
| `./schedule/install.sh uninstall` | Remove the launchd job |
| `tail -f ~/.ai_daily_poster/run.log` | Watch the log |

---

## Safety / opt-outs

- Drop a file named `.no-auto-publish` at the root of any local project
  to exclude it from `gh repo create` auto-publishing.
- The `state.json` file remembers which repos have already been posted
  about, so you won't get a duplicate "new project" post.
- All daily posts default to `PUBLIC` visibility. Change `visibility=`
  in `daily_runner.py` to `"CONNECTIONS"` if you only want your network
  to see them.
- Drafts are kept indefinitely in `~/.ai_daily_poster/drafts/` —
  rotate / delete them if you care about disk usage.

---

## Troubleshooting

**`403 Forbidden` when posting**
Your app probably doesn't have `w_member_social`. Open your app's
*Products* tab on developers.linkedin.com and add **Share on LinkedIn**.

**`access_token expired`**
LinkedIn access tokens expire after ~60 days. Re-run
`python3 setup_linkedin.py` (it's idempotent).

**`gh: command not found`**
Install the GitHub CLI: `brew install gh`. Then `gh auth login` once.

**Launchd job not firing at 09:00**
Mac was asleep. `launchd` does *not* wake the machine for jobs unless
you set `WakeFromSleep` (we don't). Either keep your Mac on, or trigger
manually with `launchctl start com.keertesh.aidailyposter`.

---

## License

MIT — fork it and post your own AI grind.
