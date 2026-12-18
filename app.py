"""FastAPI application for the algebra step checker.

Owner: Member 5
See plan.md §7.7
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from engine.check_speech import router as check_speech_router
from engine.explorer_speech import router as explorer_speech_router
from engine.explain import LANGUAGES as CHECK_LANGUAGES, explain_step
from engine.explain_i18n import blank_equation, invalid_equation
from engine.explore import build_explorer_tree
from engine.explore_i18n import LANGUAGES as EXPLORER_TRANSLATIONS, localize_tree
from engine.infer import infer_operation
from engine.mistakes import detect_mistake
from engine.parser import ParseError, parse
from engine.speak import to_words
from engine.spoken import speakable, spoken_explanation
from engine.verifier import verify_step
from feedback.api import router as feedback_router


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
# The React page (frontend/, built with Vite into frontend/dist). static/ holds
# only the shared browser modules the page loads (explorer keys and messages).
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"


app = FastAPI(
	title="Audio-First Algebra Step Checker",
	description="Exact verification, inference, mistake detection, and explorer API for algebra steps.",
	version="1.0.0",
)


app.include_router(explorer_speech_router)
app.include_router(check_speech_router)
app.include_router(feedback_router)

app.add_middleware(
	CORSMiddleware,
	allow_origins=["*"],
	allow_credentials=True,
	allow_methods=["*"],
	allow_headers=["*"],
)


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
if (FRONTEND_DIST / "assets").is_dir():
	app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


_NOT_BUILT = (
	"<!DOCTYPE html><html lang=\"en\"><title>Algebra Studio</title>"
	"<p style=\"font: 1.5rem/1.5 system-ui; margin: 2rem\">The page has not been built yet. "
	"In the frontend folder run <code>npm install</code> and <code>npm run build</code>, then refresh.</p></html>"
)


def _index_page() -> Response:
	built = FRONTEND_DIST / "index.html"
	if built.is_file():
		return FileResponse(built)
	return HTMLResponse(_NOT_BUILT, status_code=503)


def _add_group_quick_text(explorer_node: dict[str, Any], ast_node: Any) -> None:
	if ast_node.type == "Group":
		words = to_words(ast_node.children[0])
		explorer_node["spoken_quick"] = f"Group containing {words}"
		# The words are the group's content: the page highlights it while they
		# are spoken (engine/marks.py, "spoken_runs").
		inner_id = explorer_node["children"][0]["id"]
		runs = explorer_node.setdefault("spoken_runs", {})
		runs["quick"] = [["Group containing ", []], [words, [inner_id]]]
	for explorer_child, ast_child in zip(explorer_node["children"], ast_node.children):
		_add_group_quick_text(explorer_child, ast_child)


def _extract_text(payload: Any, *names: str) -> str:
	if not isinstance(payload, dict):
		raise ValueError("Request body must be a JSON object.")

	for name in names:
		value = payload.get(name)
		if value is not None:
			if isinstance(value, str):
				return value
			if isinstance(value, (list, tuple)) and len(value) == 2:
				return str(value[0]) + " = " + str(value[1])
	raise ValueError(f"Expected one of: {', '.join(names)}")


def _parse_equation_text(text: str, label: str, lang: str = "en-IN") -> Any:
	"""Parse one equation. Errors for the student are in `lang` when the
	checker catalog has them whole (engine/explain_i18n.py), else English."""
	if text is None or not isinstance(text, str):
		raise ValueError(f"The {label} equation must be a string.")

	expression = text.strip()
	if not expression:
		raise ValueError(blank_equation(label, lang) or f"The {label} equation cannot be blank.")

	try:
		return parse(expression)
	except ParseError as exc:  # pragma: no cover - the parser owns detailed parse errors.
		message = invalid_equation(exc, label, lang) if lang != "en-IN" else None
		raise ValueError(message or f"The {label} equation is not valid algebra: {exc}") from exc


@app.get("/api/health")
def health() -> dict[str, str]:
	return {"status": "ok", "service": "algebra-step-checker", "version": app.version}


@app.get("/api/rules")
def rules() -> dict[str, Any]:
	return {
		"operations": ["add", "subtract", "multiply", "divide", "swap_sides", "rewrite", "combined", "unknown"],
		"rewrite_kinds": ["expand", "factor", "collect_like_terms", "reorder", "simplify"],
		"mistake_labels": [
			"one_side_only", "sign_error", "wrong_inverse_op", "arithmetic_error",
			"partial_distribution", "coefficient_error", "exponent_error",
			"divide_by_variable", "lost_solution", "extra_solution",
		],
		"status_values": ["valid", "invalid", "unknown"],
		"notes": "The verifier decides validity. Inference suggests the operation. Mistakes are only reported for invalid steps.",
	}


@app.post("/api/check-step")
async def check_step(request: Request) -> dict[str, Any]:
	payload = await request.json()

	try:
		previous_text = _extract_text(payload, "previous_equation", "previous", "previous_step")
		current_text = _extract_text(payload, "current_equation", "current", "current_step")
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc

	# Optional language of the explanation and errors: en-IN (default), hi-IN
	# or kn-IN. The verdict never depends on it.
	lang = payload.get("lang") or "en-IN"
	if lang not in CHECK_LANGUAGES:
		raise HTTPException(status_code=400, detail="lang must be one of: " + ", ".join(CHECK_LANGUAGES) + ".")

	try:
		previous_ast = _parse_equation_text(previous_text, "previous", lang)
		current_ast = _parse_equation_text(current_text, "current", lang)
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc

	# Pass the parser's trees, not SymPy: only the trees keep the student's own
	# brackets and divisions, which rewrites, structural mistakes and zero-divisor
	# checks need. Each module converts to SymPy itself.
	verification = verify_step(previous_ast, current_ast)
	inference = infer_operation(previous_ast, current_ast)
	mistake = detect_mistake(previous_ast, current_ast, inference, verification) if verification.status == "invalid" else None
	# explanation["lang"] is the language the text is actually in: English when
	# a sentence has no up-to-date translation (never a mix of languages).
	explanation = explain_step(verification, inference, mistake, lang=lang)
	# The same text with its maths in words, for Read aloud (engine/spoken.py),
	# and the student's step said the same way for "Now type the step after ...".
	explanation["spoken"] = spoken_explanation(explanation, explanation["lang"])
	explanation["spoken"]["equation"] = speakable(current_text.strip(), explanation["lang"])

	result = {
		"status": verification.status,
		"inference": inference,
		"mistake": mistake,
		"explanation": explanation,
	}

	if verification.status == "valid" and inference is None:
		result["inference"] = {
			"operation": "unknown",
			"operand": None,
			"applied_to": "unknown",
			"expected": None,
			"got": None,
			"warnings": ["The verifier accepted the step, but no supported operation could be inferred."],
		}

	if inference is None and result["status"] != "valid":
		result["inference"] = None

	return result


@app.get("/api/parse-expression")
@app.post("/api/parse-expression")
async def parse_expression(request: Request) -> dict[str, Any]:
	try:
		if request.method == "GET":
			payload = dict(request.query_params)
		else:
			payload = await request.json()
	except Exception:
		payload = {}

	if not isinstance(payload, dict):
		payload = {}

	expression = (
		payload.get("expression")
		or payload.get("equation")
		or payload.get("text")
		or payload.get("expression_text")
	)

	if expression is None:
		raise HTTPException(status_code=400, detail="Request body must include an expression or equation string.")

	# Optional explorer language. English is built by engine/explore.py; Hindi
	# and Kannada are written from the English tree's roles (engine/explore_i18n.py).
	lang = payload.get("lang") or "en-IN"
	if lang != "en-IN" and lang not in EXPLORER_TRANSLATIONS:
		raise HTTPException(status_code=400, detail="lang must be one of: en-IN, " + ", ".join(EXPLORER_TRANSLATIONS) + ".")

	try:
		ast = _parse_equation_text(str(expression), "expression")
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc

	tree = build_explorer_tree(ast.to_dict())
	_add_group_quick_text(tree, ast)
	if lang != "en-IN":
		tree = localize_tree(tree, lang)
	return tree


@app.get("/")
async def index() -> Response:
	return _index_page()


@app.get("/index.html")
async def index_html() -> Response:
	return _index_page()
