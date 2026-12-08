# Project Status: Audio-First Algebra Step Checker

**Updated:** 24 November 2026  
**Overall status:** The core MVP is implemented and integrated. The full automated test suite currently passes. Accessibility validation with real screen readers and broader user testing remain the main release-readiness tasks.

## Project overview

This project is an accessible algebra learning tool for blind and low-vision students. It checks whether a student's next equation step preserves the solution, explains supported operations and common mistakes, and lets learners explore equation structure with keyboard controls and spoken descriptions. The current scope is one-variable algebra centered on `x`.

## What is done

- **Algebra input and parsing:** A custom, whitelist-based recursive-descent parser builds a source-aware expression tree, supports implicit multiplication and the documented arithmetic syntax, and reports invalid input. It avoids evaluating user input as Python code.
- **Step checking:** SymPy is used to compare real solution sets. The verifier returns `valid`, `invalid`, or `unknown`; it includes supported-domain and zero-divisor handling.
- **Operation inference and feedback:** The engine identifies supported transformations, detects a set of defined mistake types when the evidence is sufficient, and creates concise and detailed explanations. Math-to-speech wording is provided separately.
- **Expression explorer:** Parsed equations are exposed as a structured tree with roles and quick, detailed, and contextual descriptions. Keyboard navigation, boundary messages, help, and browser speech/screen-reader modes are implemented.
- **Web app and API:** FastAPI serves the HTML/CSS/JavaScript interface and JSON endpoints for health, rules, checking steps, and parsing expressions for exploration.
- **Command-line interface:** A CLI is available for checking algebra steps outside the browser.
- **Documentation and examples:** The repository includes the project plan, syntax and API references, shared contracts, keyboard guide, limitations, accessibility checklist, test catalogue, and final report.
- **Automated checks:** Ran `python -m pytest -q` on 24 November 2026: **1,961 tests passed**. The run reported one Starlette/httpx deprecation warning; it did not cause test failures.

## Technologies

- **Python 3.11** for the application and algebra engine.
- **SymPy** for symbolic expressions and exact equation solving.
- **FastAPI** for the HTTP API and static page serving; **Uvicorn** is the development ASGI server.
- **HTML, CSS, and vanilla JavaScript** for the browser interface and keyboard explorer; browser `speechSynthesis` is available for speech output.
- **pytest** for automated tests, with **HTTPX** used by API tests.
- **Git/GitHub** for source control and collaboration, as indicated by repository history and project documentation.

## Current limitations and readiness

- The verifier deliberately has a bounded mathematical scope. Unsupported or undecidable cases can return `unknown`; the documented target is introductory, single-variable algebra.
- The keyboard guide and accessibility checklist state that **NVDA and Orca have not been tested in real sessions**. Automated keyboard/browser checks do not establish that actual screen-reader announcements, focus behavior, or shortcut interactions work as intended.
- The accessibility checklist has no completed tester results recorded. Testing at different zoom levels, high contrast, and with representative learners is still needed.
- The automated suite passes, but the project still needs user-centered validation and a release checklist before claiming production readiness.
- There is a deprecation warning in the test environment for Starlette's `TestClient` integration with HTTPX. It is non-blocking today but should be reviewed during dependency maintenance.

## Recommended next steps

1. **Run hands-on accessibility sessions:** Test the core journeys using keyboard only with NVDA and Orca, recording screen-reader versions, browsers, outcomes, and conflicts in `docs/accessibility_checklist.md`.
2. **Fix issues found and repeat checks:** Prioritize any barriers in entering equations, receiving results, opening/navigating/exiting the explorer, and stopping or repeating speech. Re-run the automated suite after code changes.
3. **Test with intended learners and educators:** Observe students and teachers using representative examples; collect clarity and usability feedback, especially on mistake explanations and explorer wording.
4. **Review scope and edge cases:** Confirm supported syntax, verifier behavior, `unknown` outcomes, and documented limitations against the intended classroom exercises.
5. **Prepare a usable release:** Write setup/run instructions for a new contributor, review dependency versions and the deprecation warning, and decide how the app will be hosted and distributed.
6. **Prioritize follow-on features from evidence:** After the MVP is validated, consider graduated hints, practice mode, more language options, or expanded algebra. Treat AI-based mistake classification or rephrasing as separate future work; the current correctness decision is deterministic and math-based.

## Running the project

Install the dependencies from `requirements.txt`, then start the web app from the repository root:

```powershell
python -m pip install -r requirements.txt
uvicorn app:app --reload
```

Run the automated tests with:

```powershell
python -m pytest -q
```

## Source documents

- `README.md` and `plan.md` — project overview and product plan
- `docs/api.md` — API endpoints and response contract
- `docs/keyboard_guide.md` — explorer controls and screen-reader design notes
- `docs/accessibility_checklist.md` — manual accessibility test procedure and results tables
- `docs/limitations.md` — current verifier and explanation limits
- `docs/test_report.md` — recorded test milestones
