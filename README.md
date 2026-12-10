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
