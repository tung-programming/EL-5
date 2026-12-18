# Audio-First Algebra Step Checker

The full plan and PRD are in [plan.md](plan.md).

## Run and verify on Windows

In PowerShell at the project root, install the dependencies and run the offline tests.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open the checker at [localhost:8000](http://localhost:8000). In a second PowerShell window, check a live English response.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
$step = @{ previous = '3x+5=14'; current = '3x=10' } | ConvertTo-Json
$result = Invoke-RestMethod http://127.0.0.1:8000/api/check-step -Method Post -ContentType 'application/json' -Body $step
$result.status
$result.explanation.concise
```

Expect `invalid` and an explanation that says 14 minus 5 is 9. Replacing `3x=10` with `3x=9` gives `valid`. With Node.js 22 or later installed, run the browser-side tests using `node --test tests/js/*.test.js`.

## The page (React, in `frontend/`)

The page is a React app built with Vite. Build it once, and FastAPI serves it at `/`. Without a build, `/` shows a short note asking for one. `static/` holds only the shared browser modules the page loads (explorer keys and messages), which `tests/js/` also tests.

```powershell
cd frontend
npm install
npm run build      # writes frontend/dist, served by app.py
npm run dev        # or: live reload on http://localhost:5173, with /api sent to port 8000
```

Keys, which work everywhere, even while typing in an equation box:

| Key | Action |
|---|---|
| `Q` | Step Checker. The cursor goes straight into the equation box |
| `E` | Explorer. The cursor goes into the equation box |
| `L` | Next language: English → हिन्दी → ಕನ್ನಡ → English. The name is read aloud |
| Tab | Next box or button |
| Return | Check the step / explore the equation |
| ↑ / ↓ | Inside the explorer: previous / next part, in reading order |

The multilingual experiment runs separately from the web app. For the Sarvam setup, offline English baseline, paid measurements and pronunciation samples, see [Multilingual experiment](docs/i18n_spike.md).

## Explanation feedback

Rate how easy an explanation was to understand in English, Hindi or Kannada.
An incorrect step can have a good explanation. Ratings never affect the verdict,
history or next problem.

1. Check a step or listen to an Explorer part. Tab out of any editable field.
2. Press **A** or activate **Give feedback**. The heading receives focus.
3. Press **U** for good or **D** for bad. Alternatively use Tab or Shift+Tab,
   then Enter or Space. **Esc** cancels before submission.
4. Wait for confirmation. If saving fails, retry or cancel. Closing during a
   network request cannot recall a write the server has already committed.

The **?** help list outside the tree includes a checkbox for disabling A, U and D.
The buttons stay available. Read aloud uses the existing cached Sarvam speech
channel and speed, then a matching browser voice when available. With Read
aloud off, use the dialog description and status announcements. There is no
live translation request. Hindi and Kannada copy and pronunciation await
native-speaker review. See the [keyboard guide](docs/keyboard_guide.md) and
[manual accessibility checks](docs/accessibility_checklist.md).

### Local developer reports

From the project root, using the backend's Python environment and database
configuration, run the following commands. The first shows individual rows.
The second creates a new UTF-8 file and refuses to overwrite an existing one.

```powershell
python -m feedback.export --format csv
python -m feedback.export --format csv --output feedback-exports/feedback.csv
python -m feedback.summary
```

The write-only `POST /api/feedback` endpoint and these commands open
`data/feedback.sqlite3` on demand. Use `$env:ALGEBRA_FEEDBACK_DB` to override
the path for both the server and reports. Use a persistent private volume
in containers or ephemeral hosting. Restrict access to the database and
exports. Keep them separate from translation benchmark data. The percentages
measure perceived clarity and cannot establish mathematical translation accuracy.

The page generates random IDs per visit, check or tree description, and
submission. Replaying the same description reuses its ID. A fresh check or
parse creates new instances even for identical text. SQLite enforces one
rating per visit and explanation. Reloading starts another anonymous visit.
No login, raw equation, text, audio, IP address or credential goes into the
dataset. See [schema, request limits and retries](docs/api.md#explanation-feedback).

Run `npm --prefix frontend run test:feedback` with Chrome installed after
installing frontend dependencies. Set `$env:PYTHON` to the backend interpreter
if needed. These browser tests use temporary SQLite storage and mocked voice
responses. Backend tests run with the normal pytest suite.

## Layout and owners
| Path | What | Owner |
|---|---|---|
| `engine/parser.py`, `engine/speak.py` | Parser, math → words | Member 1 |
| `engine/infer.py`, `engine/mistakes.py` (operation checks), `cli.py` | Inference, operation mistakes, CLI | Member 2 |
| `engine/verifier.py`, `engine/mistakes.py` (solution checks), `engine/explain.py`, `tests/cases.csv` | Verification, explanations, test catalogue | Member 3 |
| `engine/explore.py`, `engine/explore_i18n.py`, `static/explorer_page.js`, `docs/keyboard_guide.md` | Expression explorer (English, Hindi, Kannada), accessibility | Member 4 |
| `app.py`, `static/`, `docs/api.md` | API, page, speech, integration | Member 5 |
| `tests/` | One test file per module, owned by that module's member | — |
| `docs/` | Each member's docs (see the owner line in each file) | — |
| `report/` | Final report + slides, each member writes their own part | everyone |

## Rules
- Shared data formats live in `docs/contracts.md`. Don't change them without telling the team.
- Everyone adds rows to `tests/cases.csv`.
- One other member reviews every pull request.
- Each member adds their own dependencies and setup steps here as they need them.
