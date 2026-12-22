# Cypher

**Cypher** turns public GitHub discussions into evidence-backed decision intelligence. Paste a repository, give a topic and date range, and Cypher runs a **blind local AI analysis** with Ollama and **Gemma 4 E2B**. It recovers decisions from the discussion text alone and attaches each one to its original GitHub evidence.

No cloud AI. No cloud fallback. No embeddings. Read-only GitHub access.

## Run it

You need:

- Python 3.9 or newer.
- [Ollama](https://ollama.com) running locally with the model:
  ```bash
  ollama pull gemma4:e2b
  ```
- Internet access for live GitHub reads. The bundled demo works offline without Ollama.

Start Cypher:

```bash
./start.sh
```

Open **http://localhost:8000**. Create an account with your email, then log in to use the workspace.

`start.sh` creates `.venv`, installs `fastapi` and `uvicorn`, builds `data/cypher.db` from the bundled seed, and starts the server. Use another port with `APP_PORT=8080 ./start.sh`. `start.sh` loads `.env` if the file exists.

## Deploy on Render

`render.yaml` defines a free Render web service for this repository. Create a Render account, connect the GitHub repo, and choose **New + Blueprint**. Render runs `pip install -r requirements.txt` and then:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Notes for the hosted copy:

- Live analysis uses a local Ollama model at `127.0.0.1:11434`. A cloud host has no Ollama, so live analysis and replay are off there. The bundled demo at `/a/cpython-match`, email accounts, dashboards, and the Evidence Ledger still work.
- Render's free plan has an ephemeral filesystem. `data/cypher.db` is rebuilt from the seed on each restart, so accounts and saved runs do not survive a restart or redeploy. Add a persistent disk or a managed database with `CYPHER_DB` set to keep data.
- Set `GITHUB_TOKEN` as an environment variable on Render to raise the GitHub rate limit for radar PR lookups.

## Email accounts

Cypher uses email and password accounts. Open **/signup** to create an account or **/login** to sign in. Accounts and sessions are stored in `data/cypher.db`.

- Emails are trimmed and lowercased before storage.
- Passwords need at least 8 characters and are stored as salted PBKDF2-HMAC-SHA256 hashes. Plain passwords are never stored.
- The session uses an `HttpOnly`, `SameSite=Lax` cookie. With **Keep me signed in on this device** ticked (the default), the cookie lasts 30 days. Unticked, the cookie ends when the browser closes.
- Password fields have a show/hide eye button.
- **Forgot password** on the login page sends a 6-digit code that expires in 15 minutes. Enter the code with a new password to reset it. A reset ends all old sessions for that account.
- Reset codes go out by email through [Resend](https://resend.com) when `RESEND_API_KEY` is set. Without a key, the code shows on screen on localhost only. On a hosted server without a key, the reset page says email reset is not set up.
- The app pages and analysis API need a logged-in session. `/api/config` and the auth endpoints stay public.
- This version does not send email verification.

The bundled demo is ready at **http://localhost:8000/a/cpython-match**.

## What you can do

1. **Paste a public GitHub repo URL** and optionally set a topic, date range, and thread count.
2. Cypher fetches the most relevant issues, pull requests, comments, and PR file patches through the read-only GitHub API.
3. The local model reads only the discussion text, with no PEP, design document, or answer key.
4. Every proposed quote is checked against the real GitHub text. Quotes that do not match are dropped.
5. Evidence gates score each decision and store the checks.
6. The run is sealed with a UTC timestamp and SHA-256.
7. You explore **Overview**, **Decisions**, **PR Radar**, **Contributors**, **Activity**, and decision detail pages.

Live analysis runs as a background job. Keep the dashboard tab open while it works. A small repo with a focused topic usually finishes in about one to three minutes on a local machine. Larger or busier threads take longer.

## Core features

| Feature | What Cypher does |
| --- | --- |
| Evidence Ledger | Stores the exact quote, author, date, and GitHub source URL for every decision. Detail pages show verifier checks and an edited-after-fetch check. |
| Decision State Tracker | Marks each ruling **Accepted**, **Rejected**, **Deferred**, **Unresolved**, or **Superseded**. Overview shows counts and a clickable filter. |
| Blind Decision Recovery | The Ollama prompt gets only public thread text. No PEP, docs, or maintainer answer key is sent. |
| Rejected-Idea Radar | Compares a new proposal or a real PR number with rejected options and reasons in the analysis, and links to the original GitHub evidence. Uses weighted text matching, not embeddings. |
| Code Anchors | For decisions from pull requests, matches words from the ruling to a real changed file and line in the PR patch and links to that code on GitHub. |

## Dashboard sections

- **Overview** — repository summary, statistics, blind-run seal, state distribution, adjusted/undone lifecycle signals, top rejected ideas, and recent decisions.
- **Decisions** — search and filter the recovered decisions.
- **PR Radar** — test a new idea or load a real PR from the analyzed repo.
- **Contributors** — people ranked by decision evidence, comments, and threads opened.
- **Activity Explorer** — every saved thread and comment with dates, filters, sort order, and GitHub links.

## Rejected-Idea Radar

Open the **PR Radar** tab for an analysis and do one of these:

- Enter a PR number from that repository. Cypher loads the real PR title and body from GitHub and compares it.
- Type a proposal title and details.
- Click an example chip.

Cypher searches the rejected alternatives and reasons in that analysis. Results show:

- A verdict: **Previously rejected**, **Previously superseded**, **Open · not rejected**, **Related accepted decision**, and so on.
- A weighted term-match percentage and the matched words.
- The rejected option and the stated reason.
- The exact quote and a **Source on GitHub** button.
- A link to the full decision.

Text matching is intentional. There are no embeddings. Ties rank rejected and superseded ideas first. If no idea passes the match floor, Cypher says so.

## Blind-run seal, verification, and replay

Each completed run stores a canonical JSON record with the repo, topic, dates, model, prompt version, run seed, SHA-256 of the blind input, normalized decisions, and UTC seal time. The seal is the SHA-256 of that record.

- **Verify seal** recomputes the hash and compares it with the stored value.
- **Replay saved input** starts a new job from the saved thread text. It makes no new GitHub calls and uses the same run seed and local model. The new run is linked to its parent.
- The seed demo is **human-reviewed** before sealing; its seal proves the stored record is unchanged. Live repo runs use the blind local extraction pipeline.

## Lifecycle features

- **Adjusted Later** and **Undone Later** are shown on Overview and on decision detail pages.
- The bundled `python/cpython` seed has one real example of each: the PEP 634 AST design was adjusted later by the explicit pattern-node change in #88058, and the first ruling against a dataclass `match_args` flag was reversed and superseded by `@dataclass(match_args=False)`.
- For arbitrary repos, the live extractor can recover a decision marked **Superseded** when the text explicitly replaces an earlier ruling. It does not invent cross-thread links when the text gives no proof.
- **People Attribution** shows the exact evidence author and counts other thread participants. It does not guess who supported or opposed an idea.
- **Edited-after-fetch Detection** compares saved comment `updated_at` times with the fetch time and reports when a saved comment changed after retrieval.

## Not included in this version

These items were discussed but are not implemented, so Cypher stays clear about its claims:

- **GitHub login / OAuth.** Cypher reads public repositories without GitHub sign-in. Accounts use email and password. Private repositories are not supported without a server-side token.
- **Full ground-truth blind scoring.** The app seals and verifies blind runs and supports replay, but arbitrary repositories have no hidden maintainer answer set to score against.
- **Rename tracking.**
- **Support/opposition attribution** (for example, “who argued for or against”). Only evidence authors and participation counts are shown.
- **Cloud AI or embeddings.** These are intentionally excluded.

## Local demo seed

`data/cypher_seed.json` contains real data fetched from `python/cpython`:

- 7 threads: 4 issues and 3 pull requests, 168 comments.
- 11 decisions: 6 accepted, 3 rejected, 1 unresolved, 1 superseded, 0 deferred.
- 10 rejected or alternative options.
- 4 code anchors from real PR patches:
  - `Grammar/python.gram` line 211 — `match_stmt`
  - `Parser/Python.asdl` line 129 — explicit `pattern` nodes
  - `Python/compile.c` line 6181 — duplicate-key set
  - `Python/ceval.c` line 855 — `_PyObject_GetMethod`
- 21 contributors computed from saved thread participants.

The bundled seed started from an AI-assisted pass and was then reviewed by a person for accuracy, duplicates, alternatives, and lifecycle links. `scripts/build_cypher_seed.py` rebuilds it from `data/raw_threads.json`. Live runs use the blind local model path in `app/extractor.py`.

`data/cypher.db` is generated from the seed at startup and is gitignored. The seed and raw threads are tracked so the demo runs offline after a clone.

## Evidence integrity checks

Cypher never shows placeholder text such as "not found" as real reasoning. Missing or placeholder extraction values are omitted or shown with an explicit status. Startup validation fails if any stored decision has placeholder reasoning or an invalid GitHub evidence URL.

Audit every stored Evidence link and quote against live GitHub:

```bash
.venv/bin/python scripts/audit_evidence.py
```

The audit writes `data/evidence_audit.json` and exits non-zero if a URL does not resolve, redirects to another page, or the stored quote is missing from the resolved source.

Run the automated evidence checks:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `OLLAMA_MODEL` | `gemma4:e2b` | Local model for blind extraction. |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Local Ollama server. |
| `OLLAMA_TIMEOUT` | `300` | Seconds before a model call is retried or fails. |
| `GITHUB_TOKEN` | unset | Optional read-only token. Raises GitHub's 60 requests/hour public limit. Never put it in code. |
| `RESEND_API_KEY` | unset | Optional Resend API key. Sends password reset codes by email. |
| `RESEND_FROM` | `Cypher <onboarding@resend.dev>` | Sender address for reset emails. Use a verified domain address in production. |
| `APP_PORT` | `8000` | Server port. |
| `APP_HOST` | `127.0.0.1` | Server host. |

For public repos without a token, GitHub allows 60 core requests and 10 search requests per hour. Cypher caps live runs at 2–6 threads, samples at most 34 comments per thread, reads up to 12 patched PR files, and uses at most 10 AI chunks. If the limit is reached, Cypher shows a clear message.

## Project layout

```text
app/main.py                  FastAPI routes and page server
app/auth.py                  Email sign-up, login, password reset, sessions
app/mailer.py                Sends reset codes by email (Resend)
app/cypher_db.py             SQLite schema, queries, seal verification
app/cypher_engine.py         GitHub fetch, analysis job, evidence gates, seal, replay, radar
app/extractor.py             Local Ollama client, blind prompt, quote verification
scripts/build_cypher_seed.py Rebuilds the bundled demo seed from real raw threads
static/index.html            Page shell
static/app.js                Home, dashboard tabs, decision detail, router
static/styles.css            Responsive styles
data/raw_threads.json        Real GitHub threads, comments, and PR patches
data/cypher_seed.json        Bundled demo analysis and blind seal
data/cypher.db               SQLite cache, generated at startup (gitignored)
start.sh                     One-command start
```

## API

| Route | Purpose |
| --- | --- |
| `GET /api/config` | Local Ollama status, model, and prompt version. |
| `POST /api/auth/signup` | Create an email account and start a session. |
| `POST /api/auth/login` | Log in with email and password. |
| `POST /api/auth/forgot` | Send a 6-digit password reset code to an account email. |
| `POST /api/auth/reset` | Set a new password with a reset code, then sign in. |
| `POST /api/auth/logout` | End the current session. |
| `GET /api/auth/me` | Return the current user, or `null`. |
| `GET /api/analyses` | Recent completed analyses. |
| `POST /api/analyze` | Start a live analysis from `repo_url`, `topic`, dates, and `max_threads`. |
| `GET /api/analyses/{id}/status` | Job status, stage, and progress. |
| `GET /api/analyses/{id}` | Analysis summary, stats, lifecycle, and rejected ideas. |
| `GET /api/analyses/{id}/decisions?status=&q=` | Decisions for one analysis. |
| `GET /api/analyses/{id}/decisions/{decision_id}` | One decision with evidence gates, people, timeline, and code anchor. |
| `GET /api/analyses/{id}/contributors` | Contributor attribution. |
| `GET /api/analyses/{id}/activity?kind=&q=&order=&limit=&offset=` | Activity Explorer events. |
| `POST /api/analyses/{id}/radar` | Compare `title`, `body`, or `pr_number` with rejected ideas. |
| `GET /api/analyses/{id}/seal` | Verify the SHA-256 seal. |
| `POST /api/analyses/{id}/replay` | Replay the saved blind input with the local model. |
