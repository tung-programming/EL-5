# Complete Project Context

## 0. Purpose and snapshot

This file is a repository-level implementation map for the project at
`D:\Engineering\RVCEPROJECTS\EL-5`. It describes the current checked-in code,
contracts, assets, tests, generated fixtures, runtime behavior, and known gaps.
It is intended to let a new contributor understand the whole system before
editing any module.

Snapshot taken on 16 December 2026, Asia/Calcutta. The worktree was clean before
this file was created. Updated the same day for the explorer's dynamic
highlighting and guided reading (commit `58e1ac1` on `member_4`) and for the
explorer's Sarvam-first voice. The repository is an accessible, audio-first algebra
learning tool for blind and low-vision learners in classes 1–5. It has two user
areas:

1. **Step Checker:** accepts a previous equation and a proposed next equation,
   verifies whether the real solution set is preserved, infers the likely
   operation, identifies a mistake only when an exact rule proves it, and
   produces concise/detailed/spoken feedback.
2. **Expression Explorer:** parses one equation into a structure-aware tree with
   roles and three levels of speech. The keyboard explorer lets a learner walk
   the tree in reading order and hear quick, detailed, contextual, or whole-tree
   explanations. In Read aloud mode the whole equation is shown large on an
   equation board, and the exact part being spoken (for `2(x + 3) = 12`:
   `(x + 3)`, then `2`, then `=`, then `12`) is highlighted while the voice
   reads it. Opening the explorer plays a guided reading that any key
   interrupts.

The project is deliberately deterministic in its mathematical core. SymPy is
used for exact symbolic work; no ML/LLM decides whether a step is correct. Hindi
(`hi-IN`) and Kannada (`kn-IN`) are implemented as draft translations alongside
English (`en-IN`). Browser speech, Sarvam Bulbul v3 audio, pre-recorded welcome
and help clips, and a screen-reader mode are integrated around the deterministic
text.

## 1. Repository shape

```text
EL-5/
├── app.py                         FastAPI application and API orchestration
├── cli.py                         command-line step checker
├── requirements.txt               Python dependencies
├── pytest.ini                     pytest discovery/configuration
├── README.md                      setup, run commands, ownership summary
├── plan.md                        product plan and PRD
├── context.md                     this implementation context
├── engine/                        parser, symbolic engine, explanations, explorer
├── frontend/                      React 19 + Vite application
├── static/                        classic browser modules shared by page/tests
├── tests/                         Python and JavaScript tests plus fixtures/goldens
├── docs/                          contracts, syntax, audits, guides, reports
├── scripts/                       i18n source-hash and Sarvam experiment tools
└── report/                        final-report outline and slide placeholder
```

The repository also contained ignored/runtime directories during inspection:
`venv/` (local Python environment), `__pycache__/`, `.pytest_cache/`, and
`frontend/node_modules/`. A production build created `frontend/dist/`; it is
ignored by `.gitignore` and is not part of the tracked source. `.git/` is source
control metadata, not application code. `.env` is ignored and may contain
`SARVAM_API_KEY`.

Tracked source surface: 118 files (111 before the dynamic-highlighting work,
which added `engine/marks.py`, `static/explorer_narration.js`,
`frontend/src/components/EquationBoard.jsx`, `frontend/src/lib/highlight.js`,
`tests/test_marks.py`, `tests/js/explorer_narration.test.js`, and
`tests/test_explorer_speech.py`), including six MP3 assets. The full tracked
inventory is listed in section 15.

## 2. Architectural overview

The same request keeps two representations of student input:

```text
typed text
   │
   ▼
engine.parser.tokenize / parse
   │
   ├── OwnAST Node tree: preserves brackets, order, spans, implicit Mul,
   │                     original/rounded number spelling
   │
   └── Node.to_sympy(evaluate=True): exact SymPy expressions for solving
          │
          ├── verifier.verify_step ──────── authoritative valid/invalid/unknown
          ├── infer.infer_operation ─────── likely transformation, never verdict
          ├── mistakes.detect_mistake ───── only for invalid; proven labels only
          └── explain.explain_step ──────── structured messages → whole sentences
                    │
                    ├── explanation.concise / detailed (screen text)
                    ├── spoken.concise / detailed (math symbols verbalized)
                    └── spoken.equation (student's current step verbalized)
```

Explorer flow:

```text
parse(expression).to_dict()
   │
   ▼
engine.explore.build_explorer_tree
   │  validates AST, assigns path ids/roles, writes English speech fields;
   │  every phrase is tagged with the node it talks about (engine/marks.py)
   │  and kept as spoken_runs next to the plain text
   ▼
engine.explore_i18n.localize_tree (only for hi-IN / kn-IN)
   │  deep-copies tree; preserves ids/types/roles/values/shape; tags its
   │  phrases the same way
   ▼
POST /api/parse-expression response
   │
   ▼
ExplorerView → static/explorer_keys.js createView
   ├── ARIA tree, roving tabindex, focus management
   ├── keyboard controller (Up/Down/Space/I/C/R/P/Home/?/Escape)
   ├── speak(text, {nodeId, field}) → static/explorer_narration.js turns the
   │     node's spoken_runs into a timeline of what to light
   ├── lib/speech.js speakTracked: Sarvam first (browser voice fallback),
   │     reports the character being spoken
   ├── lib/highlight.js lights that part on EquationBoard and its tree row
   └── guided reading (P, and on open): a script of {select, text} steps
```

Dynamic highlighting in one line: the server knows which node every phrase is
about because it wrote the phrase from that node; the browser only has to know
where the voice is in the text.

The page is React, but the explorer keyboard engine and language packs are
classic scripts loaded by `frontend/index.html`. They publish `window.ExplorerKeys`,
`window.ExplorerPage`, `window.ExplorerLanguage`, `window.ExplorerNarration`, and
`window.CheckerLanguage` and also export through CommonJS for Node tests.

## 3. Shared contracts and invariants

The authoritative contract is `docs/contracts.md`, currently version 1.2
(Phase 2, 13 November 2026). Serialized mathematical values are strings. Do not
put SymPy objects, Python sets, or dataclass instances into JSON.

### 3.1 OwnAST

Every parser node serializes to:

```json
{
  "type": "Equation",
  "value": null,
  "children": [],
  "span": [0, 1],
  "implicit": false,
  "typed": null
}
```

Allowed types are exactly `Equation`, `Number`, `Variable`, `Add`, `Sub`,
`Mul`, `Div`, `Pow`, `Neg`, and `Group`.

- `Equation` has two children: left then right.
- Binary operator nodes have two children.
- `Neg` and `Group` have one child.
- `Number` and `Variable` have no children.
- `span` is a half-open character range into the original input.
- `Number.value` is the accepted/possibly rounded spelling; `typed` is the
  original spelling only when rounding occurred.
- `Variable.value` is always `"x"`; lowercase and uppercase input are accepted.
- `implicit` is true only for multiplication written without an operator, for
  example `3x` or `2(x+1)`. It is false for explicit `3*x` and all other nodes.
- A negative number is represented by `Neg(Number(...))`, never a signed
  `Number`. In `-3x`, the parser creates `Mul(Neg(Number("3")), Variable("x"))`.
- A typed pair of parentheses is a `Group`; its span includes the parentheses,
  while its child's span excludes them.
- There is no `Fraction` node. Division and fractions are both `Div`, with
  children `[numerator, denominator]`.

### 3.2 InferenceResult

The normal object is:

```json
{
  "operation": "subtract",
  "operand": "5",
  "applied_to": "both_sides",
  "expected": null,
  "got": null,
  "warnings": []
}
```

Operations are `add`, `subtract`, `multiply`, `divide`, `swap_sides`, `rewrite`,
`combined`, and `unknown`. `rewrite` also has a `kind`: `expand`, `factor`,
`collect_like_terms`, `reorder`, or `simplify`. `applied_to` is usually
`both_sides`; rewrite inference may use `left_side_only` or `right_side_only`.
`infer_operation` itself returns `None` when no supported transformation can be
named. The API inserts an explicit `operation:"unknown"` object only for a
valid step whose inference is absent, because the response contract requires an
object in that case. Invalid unsupported steps keep `inference: null`.

### 3.3 MistakeResult

```json
{
  "label": "arithmetic_error",
  "expected": "9",
  "got": "10",
  "location": "right_side",
  "operation": "subtract",
  "operand": "5",
  "before": "14"
}
```

The ten active labels are `one_side_only`, `sign_error`, `wrong_inverse_op`,
`arithmetic_error`, `partial_distribution`, `coefficient_error`,
`exponent_error`, `divide_by_variable`, `lost_solution`, and `extra_solution`.
Structural and solution-set labels generally leave operation evidence null.
`location` is `left_side`, `right_side`, or `unknown`.

### 3.4 CheckStepResponse

The API returns `status` (`valid`, `invalid`, or `unknown`), `inference`,
`mistake`, and `explanation`. `explanation` always has `concise` and `detailed`;
when the API calls the language-aware path it also has `lang` and `spoken`.
`spoken` contains the same two levels with math converted to words and an
`equation` field containing the student's current input in spoken form.

### 3.5 ExplorerNode

The public explorer node is:

```json
{
  "id": "n0.0.1",
  "type": "Number",
  "role": "constant",
  "value": "5",
  "spoken_quick": "Constant term 5",
  "spoken_detailed": "...",
  "spoken_context": "...",
  "spoken_runs": {"quick": [["Constant term 5", []]], "detailed": [...], "context": [...]},
  "children": []
}
```

`spoken_runs` (added for dynamic highlighting) repeats the three texts as runs
`[text, [target, …]]`: targets are node ids or `op:<id>` (only that node's
operator symbol, such as the `=` of the equation), outermost first; `[]` means
the run is about the node that owns the text. Joining the run texts gives
exactly `spoken_<field>`. There are no character offsets, so Python code points
and browser UTF-16 never disagree. Example (root detailed text of
`2(x + 3) = 12`):

```json
[["The whole equation. It says that ", []],
 ["the left side, ", ["n0.0"]],
 ["2", ["n0.0", "n0.0.0"]],
 ["times", ["n0.0", "op:n0.0"]],
 ["the group ", ["n0.0", "n0.0.1"]],
 ["x", ["n0.0", "n0.0.1", "n0.0.1.0", "n0.0.1.0.0"]], …,
 ["has the same value as", ["op:n0"]], [" ", []],
 ["the right side, 12", ["n0.1"]], [".", []]]
```

`docs/contracts.md` notes the field as optional for consumers;
`docs/explorer_contract.md` §B.2 documents it in full.

Explorer output intentionally drops parser spans and does not expose `implicit`
or `typed`; those are input/parser details. IDs are deterministic paths: root
`n0`, then `n0.0`, `n0.0.1`, etc. Child order is never sorted.

## 4. Python backend

### 4.1 `engine/parser.py`

This is a safe tokenizer plus recursive-descent parser. It never uses `eval()` or
`sympy.parse_expr()`. The shared symbol is `X = sympy.Symbol("x")`; all modules
must use it so SymPy sees one variable.

Limits:

- `MAX_LENGTH = 200` characters.
- `MAX_DEPTH = 30` nested parentheses.
- `MAX_NUMBER = 1_000_000`.
- `MAX_DECIMALS = 4`; a fifth decimal place causes school-style `ROUND_HALF_UP`
  rounding and retains the original in `Node.typed`.
- `MAX_EXPONENT = 10`; exponents must be whole integers from -10 through 10,
  with no variable in the exponent.

Public types and functions:

- `Node` dataclass: `type`, ordered `children`, optional `value`, `span`,
  `implicit`, and `typed`. `to_sympy(evaluate=True)` delegates to the module
  converter; `to_dict()` emits plain JSON-compatible values.
- `ParseError`: stable `.kind`, zero-based `.position`, `.details`,
  human-readable `.message`, raw quoted `.snippets`, and `.to_dict()` returning
  `kind`, `position`, and `message`.
- `Token`: frozen token with `kind`, source `text`, `start`, and `end`.
- `tokenize(text)`: whitelists ASCII digits, `x/X`, operators, parentheses,
  equals, whitespace, selected Unicode operators, and selected superscripts.
- `parse(text)`: validates type, blank input, length, then parses one equation.
- `to_sympy(node, evaluate=False)`: preserves form using unevaluated SymPy
  constructors when false; evaluates exact rationals, multiplication, division,
  powers, and signs when true. An equation becomes a two-item `(left, right)`
  tuple.
- `bracketed(node)`: fully bracketed diagnostic rendering; implicit products
  use a middle-dot marker.
- `source_text(node, text)`: slices the original text using the node span.
- `walk(node)`: pre-order traversal, parent before left-to-right children.
- `undefined_parts(tree)`: finds literal zero divisors and zero bases with
  negative powers.
- `notes(tree, text)`: reports rounding and division-by-zero notes after an
  otherwise accepted parse.

Tokenizer details:

- Accepts `3`, `14`, `2.5`, `.5`; rejects `5.`, repeated dots, comma decimals,
  letters other than x, square/curly brackets, and unsupported symbols.
- Maps Unicode minus/en dash to `-`; multiplication glyphs (`×`, middle dot,
  bullet/dot operators, asterisk variant) to `*`; division glyph to `/`.
- Maps superscript digits and superscript minus into `^`, optional `-`, and a
  numeric token, so `x²`, `x¹⁰`, and `x⁻¹` work.
- `**` is tokenized as a power operator equivalent to `^`.

Grammar and precedence:

```text
equation := expr '=' expr
expr     := term (('+' | '-') term)*
term     := unary (('*' | '/') unary | implicit power)*
unary    := ('+' | '-') power | power
power    := primary ('^' unary)?
primary  := NUMBER | x | '(' expr ')'
```

Add/subtract chains associate left-to-right. Power is right-associative because
the exponent calls `unary`, so `2^3^2` means `2^(3^2)`. Implicit multiplication
is recognized before `x` or `(` after a factor. A bare adjacent number is an
`adjacent` error. Unary plus disappears; unary minus creates `Neg`. The parser
rejects ambiguous `1/2x`, `2/3(x+1)`, and `2^3x` and offers two bracketed
interpretations. It rejects consecutive signs unless the learner uses brackets,
for example `-(-3)`.

Power and domain behavior:

- A variable in an exponent raises `variable_exponent`.
- Non-integral/out-of-range exponent raises `unsupported_exponent`.
- Number-only power results and nested x-power growth are bounded by the limits,
  raising `power_too_large`.
- Division by literal zero is accepted as undefined, represented as
  `sympy.nan`, and reported by `undefined_parts`/`notes`; it is not a tokenizer
  or syntax error.

Error catalog keys include `empty`, `too_long`, `too_deep`, `number_too_large`,
`unsupported_exponent`, `variable_exponent`, `power_too_large`, `bad_symbol`,
`bad_number`, `no_equals`, `many_equals`, `empty_side`, `missing_operand`,
`double_sign`, `adjacent`, `unclosed`, `extra_close`, `empty_brackets`,
`ambiguous_division`, `ambiguous_exponent`, and `unexpected`. Messages quote the
student's input rather than depending on a character position, because they are
also read aloud and can be localized.

### 4.2 `engine/speak.py`

Converts any OwnAST node or a whole equation into English math speech:

- `number_to_words` handles integers, decimals, scales through billion, and
  digit-by-digit fallback for very large values; it deliberately omits “and”.
- `to_words` handles equation/equals, addition/ subtraction, division/over,
  grouping/open-close bracket, negation, powers, and multiplication.
- A number directly beside a variable or powered variable is a coefficient and
  is spoken without “times” (`three x`, `negative three x squared`).
- `-x^2` is “negative of x squared”; `(-x)^2` retains the group boundary.
- Exponent 2/3 is “squared/cubed”; complex exponent expressions receive
  “end power” where needed to avoid ambiguity.
- `say(text)` is the parse-then-speak convenience wrapper.

### 4.3 `engine/verifier.py`

`VerificationResult` is an immutable dataclass with `status`, serialized
`previous_solutions`, `current_solutions`, `reason`, and tuple `warnings`.
`to_dict()` intentionally excludes warnings and returns only primitive strings.

`verify_step` accepts parser Equation nodes, SymPy `Equality` objects, and
two-item tuples/lists of SymPy expressions. Raw strings are rejected into an
`unknown` result; text must first pass through the custom parser. Parser nodes
enable exact zero-divisor domain handling because SymPy may cancel a divisor
and lose the student's original structure.

Normal verification:

1. Require one provided SymPy symbol.
2. Form each equation's `lhs - rhs`.
3. Reject unsupported additional symbols.
4. Detect variable-dependent reciprocal/zero-power restrictions when no parser
   tree is available and return `unknown` rather than guessing.
5. Require exact real polynomial scope, degree at most 2, no floating-point
   coefficients, and real coefficients.
6. Solve each expression with `sympy.solveset(..., domain=sp.S.Reals)`.
7. Compare sets exactly: equality is `valid`, provable difference is `invalid`,
   unresolved comparison is `unknown`.

Solution-set comparison first checks equality, then mutual subsets, then provably
non-empty set differences. `ConditionSet` comparisons remain unresolved.

Fallback:

- `FALLBACK_SAMPLES = 20`.
- Uses a deterministic `random.Random(20261113)` and random rational points.
- Looks for a constant ratio where `current_expression = ratio *
  previous_expression` at 20 usable points, then proves the identity exactly by
  expansion. It can prove a valid constant-multiple step outside polynomial
  degree-two scope but never proves invalid from samples.
- It is skipped for floats, undefined values, extra symbols, variable
  denominators, or variable-domain restrictions.

Parser-tree domain handling:

- `_zero_divisors` walks every `Div` denominator and every `Pow` with numeric
  exponent <= 0, solves the divisor for real x, and collects finite excluded
  values.
- Each equation is solved on its own domain by subtracting excluded points.
- Warnings such as `x cannot be 0 here, because the equation divides by x.` are
  deduplicated and attached to the result.
- A whole expression containing literal `nan`/`zoo` returns `unknown` because
  it has no value.

### 4.4 `engine/infer.py`

`infer_operation` is a best-effort description and catches unexpected failures,
returning `None`. `_sides` accepts Equality, pair/list, parser nodes, and the
documented AST dictionary shape.

Checks run in this exact order:

1. **Difference:** if `old_left - new_left == old_right - new_right`, infer
   adding/subtracting a constant. A polynomial x-term difference can also be
   described as moving an x-expression.
2. **Ratio:** if both nonzero new sides have the same nonzero real constant ratio,
   infer multiply or divide. Negative ratios receive a warning.
3. **Swap:** if the sides are exchanged, return `swap_sides`.
4. **Rewrite:** if the evaluated sides are unchanged but parser bracketed forms
   differ, compare group count and signed term counts to classify expand, factor,
   collect-like-terms, reorder, or simplify. It records which side changed.
5. **Generic combined:** if the whole left-minus-right expression is multiplied
   by a constant, return `combined`, unless it can be safely named as a ratio.

Zero sides are handled before forming ratios. Ratios must be real finite
constants. SymPy-only inputs cannot infer rewrite kinds because their source
brackets were already lost.

### 4.5 `engine/mistakes.py`

This module is intentionally conservative. `detect_mistake` returns nothing
unless the supplied verifier result explicitly says `invalid` (string, dict,
object status, or `valid=False`). It catches failures and returns `None`.
The `inference` parameter is accepted for compatibility but does not prove a
label.

Detection order:

1. **Structural, parser trees required:**
   - `partial_distribution`: rebuilds `a(b+c)` as `ab+c` or `b+ac`, including a
     negative multiplier case.
   - `exponent_error`: rebuilds `(a+b)^n` as `a^n+b^n` and the subtraction
     variants.
   - `coefficient_error`: detects multiple x terms collapsed to one with an
     incorrect x coefficient while the constant term stays unchanged.
2. **Operation checks:**
   - `divide_by_variable`: both sides were divided by the same expression
     containing x and the resulting finite solution set is strictly smaller.
   - `one_side_only`: one side displays a plausible school step while the other
     side was unchanged or not transformed as expected.
   - `sign_error`: the other side received the opposite addition/subtraction.
   - `wrong_inverse_op`: division was paired with subtraction, multiplication
     with addition, subtraction with division, or addition with multiplication.
   - `arithmetic_error`: the operation is correct but the computed value is
     wrong; a pure sign flip after division by a negative is deliberately left
     unlabeled.
3. **Solution-set checks:** `lost_solution` when current is a strict subset of
   previous; `extra_solution` when current is a strict superset.

`_side_step` only recognizes educationally plausible single steps: removing a
constant term from an x side, or multiplying/dividing by an integer or unit
fraction. This avoids mislabeling arbitrary rewrites such as `x+7 → x+2`.

### 4.6 `engine/explain.py`

The explanation layer has a “decide messages, then render” design. It does not
re-run algebra. `Msg` holds a catalog key plus values; `Math` marks values that
need bracketed/rendered math; `Values` holds solution lists and a joiner.

Public behavior:

- `explanation_messages` selects valid/invalid/unknown message keys.
- `build_explanation` renders concise and detailed strings, optionally chooses
  `en-IN`, `hi-IN`, or `kn-IN`, and falls back the *whole* explanation to
  English if any requested sentence is missing/stale.
- `explain_step` adapts a string, result object, or result dict and safely uses
  the unknown template for malformed status data.

Valid templates cover fallback validity, add/subtract/multiply/divide, swap,
combined, rewrite kinds, and the balancing tip. Invalid templates cover the ten
mistake labels, solution comparisons, arithmetic calculations, and zero-divisor
warnings. Solution text is only rendered when it has a simple verified form
(finite numeric set, empty set, or all reals); arbitrary/unverified strings are
not echoed as facts.

Math rendering converts SymPy-like strings such as `2*x**2`, `sqrt(5)`, and
`3*x + 2` to readable text while validating operands with safe regular
expressions. It distinguishes “minus” from a negative sign and brackets sums
when they are used as an operand.

### 4.7 `engine/explain_i18n.py`

Contains the Hindi and Kannada whole-sentence catalogs, math words, parser-error
translations, and request-error wrappers. There are no English sentence pieces
joined around translated fragments; this avoids incorrect word order and
postpositions.

- `LANGUAGES = ("hi-IN", "kn-IN")`.
- `TEXT` stores the two hand-written draft catalogs.
- `source_hash` is the first 10 hex characters of SHA-1 over an English source
  sentence.
- `sources()` loads `engine/explain_i18n_sources.json` once through `lru_cache`.
- `sentence(lang, key, english)` returns `None` when missing or stale.
- `stale` lists translated keys whose source hash no longer matches.
- Parser errors are rebuilt from error kind, details, and raw snippets rather
  than translating an already assembled English sentence.
- `invalid_equation` and `blank_equation` localize API wrappers.

The source-hash file is maintained by `scripts/explain_i18n_sources.py`.
Hindi/Kannada text is explicitly marked draft and requires native-speaker review.

### 4.8 `engine/spoken.py`

`speakable(text, lang)` changes only math notation inside a completed sentence:
equals, over, plus, minus, times, negative, roots, powers, and x. Digits remain
digits so Bulbul and browser voices pronounce student numbers reliably. Hindi and
Kannada use explorer math vocabulary and spell x in their scripts. It supports
English, Hindi, Kannada, and falls back to English word rules for unknown codes.
`spoken_explanation` applies it to concise/detailed fields.

### 4.9 `engine/explore.py`

`build_explorer_tree(ast_dict)` is a pure OwnAST-to-ExplorerNode conversion. It
accepts only dictionaries matching the contract, not parser `Node` objects; the
API therefore calls `.to_dict()` first. `ExplorerError` is a `ValueError` with a
path in its message.

Validation:

- `MAX_DEPTH = 100`, matching the JavaScript keyboard module.
- Root must be Equation; nested Equation is rejected.
- `type`, `children`, and `span` are required; spans must be two non-bool ints
  with `0 <= start < end`.
- Number values must be strings matching ASCII decimal spelling; Variable values
  must be non-empty strings; operators may not carry values.
- Exact arity is enforced for all ten node types.
- Extra input fields such as `implicit`/`typed` are ignored; spans are validated
  then removed from output; span nesting is not checked.

Role vocabulary and precedence of role decisions:

`equation`, `left_side`, `right_side`, `variable`, `group`, `fraction`, `power`,
`operator`, `coefficient`, `constant`, `group_multiplier`, `base`, `exponent`,
`numerator`, `denominator`, and fallback `number`.

The decision order is Equation → side root → Variable → Group → Div → Pow →
special negated number → operator → Number position. A side-root role overrides
operator/power/fraction. A Number under Pow is base/exponent; under Div it is
numerator/denominator; in a Mul it is a coefficient when paired with x or x^n,
or a group multiplier when paired with a Group; a Number in an Add/Sub term is a
constant; everything else is a plain number. A `Neg(Number)` next to x/x^n or a
Group receives the corresponding negative coefficient/multiplier role.

IDs are path-based `n0`/`n0.i`. Quick text is node-local; detailed and context
text are generated in a second top-down `_annotate` pass so parent/sibling/side
relationships are available.

Speech behavior includes explicit group wording, “end group” on whole-expression
readings, fraction numerator/denominator descriptions, coefficient vs group
multiplier distinctions, power-specific squared/cubed wording, base/exponent
explanations, side descriptions, and contextual relationships. `spoken_quick`
is intentionally short for arrow/Space navigation; detailed/context are full
teaching sentences.

Phrase tags (dynamic highlighting): `_phrase` wraps each sub-expression it
reads in its node id and its operator word (“plus”, “times”, “to the power
of”, “negative”) in `op:<id>`; `_label`, `_say_factor`, `_entire` and the
quantity wording tag their node; `_placement` tags operator verbs (“is
multiplied by”, “is added to”) with the parent's operator; the Equation's
detailed text tags “the left side, …”, “has the same value as” (`op:n0`) and
“the right side, …”; side texts tag “the equals sign”; coefficient texts tag
the variable they multiply. `_cap`, `_start`, and `_entire` are marker-aware.
`_annotate` converts each marked text with `marks.to_runs` into the plain
`spoken_*` string plus `spoken_runs`. The plain strings are byte-identical to
before the change (checked on 105 expressions × 3 languages).

### 4.10 `engine/explore_i18n.py`

`localize_tree(tree, lang)` deep-copies the English explorer tree and annotates
the copy with Hindi or Kannada tables. IDs, types, roles, values, children, and
shape remain identical, so focus can stay on the same node when the page changes
language. The localizer mirrors English behavior for reading expressions,
operator/group/power/fraction descriptions, role names, quick text, placement,
detailed text, and context text. It preserves bracket boundaries and uses the
same long-base threshold of six words.

It tags phrases like the English builder: `read`, `label`, `number` and `var`
tag their node, and `_fill_op` tags the literal words of an operator template
(`धन` in `"{a} धन {b}"`) as that node's operator, leaving spaces outside the
tag. `annotate` writes `spoken_runs` for all three fields. The fixed wording of
a sentence is about the node itself, so in Hindi/Kannada the "equal" wording of
the whole-equation sentence does not light `=` alone.

### 4.11 `engine/check_speech.py` and `engine/explorer_speech.py`

Both routers call Sarvam's `https://api.sarvam.ai/text-to-speech` using model
`bulbul:v3`, speaker `shubh`, and MP3 output. `api_key()` first checks the
`SARVAM_API_KEY` environment variable, then a root `.env` file parsed as simple
`key=value` lines.

`POST /api/explorer-speech` accepts English, Hindi and Kannada text of 1–1000
characters (English was added when the explorer became Sarvam-first; the page
sends at most about 400 characters per request).
`POST /api/check-speech` accepts any of the three app languages and text of
1–1500 characters. Both have an in-memory `(lang,text)` LRU-style cache of 64
items, a 30-per-IP and 120-global rolling one-minute rate limit, five-second
HTTP timeout, base64 validation, and HTTP 503 on missing key/service failure.
Malformed Pydantic bodies return 422; rate limit returns 429; success returns
`audio/mpeg` bytes.

### 4.12 `engine/marks.py`

Small helper behind `spoken_runs`. `mark(target, text)` wraps text in
private-use characters `U+E000 target U+E001 text U+E002` (marks nest);
`op(node_id, text)` is `mark("op:" + id, text)`. `to_runs(marked)` returns
`(plain, runs)`, merges neighbouring runs with the same target stack, drops a
target repeated directly inside itself, and raises `ValueError` on unbalanced
marks. `plain`, `cap`, `first_word`, and `drop_prefix` are marker-aware string
helpers, so capitalising or slicing a tagged phrase never breaks a tag. Marker
characters never reach the API: every text is converted before it leaves the
builders (tests assert none leak).

## 5. FastAPI application and API orchestration (`app.py`)

`app.py` creates `FastAPI(title="Audio-First Algebra Step Checker", version
`1.0.0`)`, includes both speech routers, enables permissive CORS, mounts
`/static`, and mounts `/assets` only when `frontend/dist/assets` exists.

The root serves the built Vite `frontend/dist/index.html`; if it is absent, `/`
and `/index.html` return a 503 HTML instruction telling the developer to build
the frontend. This is why `npm run build` is required before using the integrated
page through FastAPI.

Private helpers:

- `_extract_text(payload, *names)` requires a JSON object, accepts a string or a
  two-item list/tuple converted to `left = right`, and supports aliases.
- `_parse_equation_text` trims text, produces localized blank/invalid checker
  errors, and wraps parser errors. Explorer parsing intentionally uses the
  default English error path.
- `_add_group_quick_text` recursively adds `spoken_quick` such as “Group
  containing …” to API explorer nodes for actual AST groups, and sets the
  matching `spoken_runs.quick` (the words after “Group containing” are tagged
  with the group's content node). For Hindi/Kannada the localizer then
  rewrites both.
- `_index_page` selects built or unbuilt response.

Routes:

### `GET /api/health`

Returns `{"status":"ok","service":"algebra-step-checker","version":"1.0.0"}`.

### `GET /api/rules`

Returns supported operations, rewrite kinds, all ten mistake labels, the three
status values, and the note that verifier validity is authoritative and mistake
detection runs only for invalid steps.

### `POST /api/check-step`

Accepted equation field aliases are `previous_equation`/`previous`/`previous_step`
and `current_equation`/`current`/`current_step`. `lang` defaults to `en-IN` and
must be one of `en-IN`, `hi-IN`, or `kn-IN`.

Processing is parse previous/current → verify → infer → detect mistake only if
invalid → explain with requested language → add `spoken` text and spoken current
equation. Verdict, inference, and mistake are language-independent. A valid step
with no inferred operation receives the API's explicit unknown inference object.

### `GET|POST /api/parse-expression`

GET uses query parameters; POST uses JSON. Expression aliases are `expression`,
`equation`, `text`, and `expression_text`. `lang` defaults to English and may be
the two explorer translation languages. The response is the ExplorerNode root
directly.

### `GET /` and `GET /index.html`

Both serve the same built-page-or-503 behavior.

## 6. CLI (`cli.py`)

The CLI is a thin adapter over the engine and deliberately does not duplicate
math. `_call_first` supports either `parse_equation` or `parse` for compatibility
with earlier module interfaces. `check(previous_text,current_text)` parses both
inputs, prefers parser nodes (so structure survives), falls back to SymPy forms
only when needed, calls verifier/inference/mistakes/explanation, and validates
that concise/detailed explanations are non-empty strings.

`main` accepts two optional positional equations; with neither, it prompts. A
single missing positional argument is an argparse error. Value/type/syntax,
ImportError, and RuntimeError become clean stderr messages with exit code 2.
Success prints indented UTF-8 JSON and then repeats the concise explanation.

## 7. Frontend (`frontend/`)

### 7.1 Build/configuration

`frontend/package.json` declares React `^19.3.1`, React DOM, Atkinson Hyperlegible
and mono fonts, Noto Sans Devanagari/Kannada, Vite `^8.4.2`, and the React Vite
plugin. Scripts are `dev`, `build`, and `preview`. `package-lock.json` is npm
lockfile version 3 and pins the full dependency graph.

`vite.config.js` enables the React plugin, proxies `/api` and `/static` during
development to FastAPI at `127.0.0.1:8000`, and builds into `frontend/dist` with
`emptyOutDir`.

`index.html` sets `lang="en-IN"`, loads the five classic shared static scripts
(`explorer_language.js`, `explorer_page.js`, `explorer_keys.js`,
`explorer_narration.js`, `checker_language.js`) before the React module, creates `#root`, and includes a no-JavaScript message.
`main.jsx` loads the font CSS and project CSS, then mounts `<App />` under
React StrictMode.

### 7.2 `frontend/src/App.jsx`

App owns global state and cross-area keyboard behavior:

- Current tab comes from `#explorer`, otherwise checker; Q/E update both state and
  the URL hash and increment `focusRequest` so an already-open view refocuses.
- `createRing()` starts English and cycles English → Hindi → Kannada → English.
- Announcement mode is persisted in localStorage under `announcement-mode` and
  defaults to speech; speech rate is persisted under `speech-rate` and defaults
  to 1.
- The root document language follows the selected language.
- The first typed checker starting equation or opened explorer tree marks the
  session started; before that, L plays the selected language's recorded welcome.
- A shared `aria-live` app region receives app-level messages in screen-reader
  mode. `onNote` stores speech status/errors by `app`, `result`, or `explorer`.
- `?` opens the visible key help and plays the matching recorded help clip in
  speech mode, or writes the same text to the live region.
- Escape closes help; Q, E, L, and ? are global unless an event was already
  prevented, is a repeat/composition, or has modifiers.
- Mode toggling cancels current speech. Help and view changes also cancel speech.

### 7.3 Components

- `TopBar.jsx`: sticky black bar with brand, Checker/Explorer tabs, language
  plate showing current and next languages, and Read aloud toggle. Buttons carry
  keyboard shortcut metadata and localized page labels.
- `KeyHelp.jsx`: visible semantic help section generated from the same grouped
  key definitions used to produce recorded speech.
- `Keycap.jsx`: decorative `<kbd>` key rendering, hidden from screen readers.
- `Icon.jsx`: inline SVG paths for correct, wrong, unknown, error, enter, and
  speaker icons. Every icon is decorative and appears beside text.
- `EquationBoard.jsx`: the whole explorer equation, large, above the parts list
  (`aria-hidden`; screen readers use the tree). Every node is a nested
  `<span data-node=id>` and every visible operator symbol a
  `<span data-op=id>` (`=`, `+`, `−`, `×`, `/`, `^`, unary `−`); spacing matches
  `mathText()` in `ExplorerView.jsx`, including implicit `2(x + 3)` and `3x`,
  which have no symbol. Leaves and groups get `eq-pad` so a highlight ring
  drawn inside the box never touches the digits.

### 7.4 `CheckerView.jsx`

The checker maintains previous/current fields, locked state, checking state,
correct-step history, result metadata, debug JSON, repeat/detail refs, and last
checked pair for language re-rendering.

Behavior:

- Starts focus in the previous equation; Q refocuses previous unless the problem
  is locked, in which case it focuses the next-step field.
- Enter in a blank previous field moves to the current field; form submission
  rejects blank fields locally with a localized page message.
- Successful checks lock the previous equation, append the previous equation as
  the starting history row when necessary, add the current equation as the next
  row, move current into previous, clear current, and refocus current unless the
  submitted text looks solved (`x = numeric` or `numeric = x`), in which case it
  focuses Start a new problem.
- Invalid/error checks focus and select the current field. Network or old-server
  errors use script detection to choose a language for the failure message.
- `describe` combines server explanation text with localized follow-up text:
  solved, type next, try again, or change the step. Screen text removes the
  duplicated leading verdict; speech retains it.
- Repeat and More detail use stored display/spoken/language triples. Speech mode
  has Stop and speed choices 0.75, 1, 1.25, and 1.5.
- After L changes language, the same last pair is POSTed again with the new
  language. The verdict and history remain unchanged; the current explanation is
  replaced and read only when appropriate.
- `?debug` shows the raw response in a technical `<details>` block.

### 7.5 `ExplorerView.jsx`

The default expression is `2(x + 3) = 12`. It fetches `/api/parse-expression`
with the current language, validates that Hindi/Kannada responses actually use
the expected script, and stores tree/nodes/text caches in refs because the
keyboard module owns live tree DOM.

Rendering:

- Destroys an existing view before rendering a new tree.
- Passes persistent live/help nodes, speech mode, speech callback, cancellation,
  scheduling, page-message localizer, opening announcement, and extra Q/E/L help
  to `ExplorerKeys.createView`.
- Decorates generated tree items with a visible node name and an aria-hidden math
  notation column. Leaf values are omitted from the visual name when the math
  column already shows them, but remain in the accessible label.
- On Escape, hides the tree and focuses the Explore input.
- On language change, fetches and caches a localized tree if needed, then copies
  the three speech fields and `spoken_runs` into existing node objects/items.
  IDs and focus remain unchanged.
- On mode change, rebuilds the view in place with the same tree/language.
- Shows a non-tree key guide with Down, Up, Space, I, C, R, P, Home, ?, and
  Escape.

Dynamic highlighting and guided reading (Read aloud mode):

- Renders `<EquationBoard>` between the status line and the tree while a tree
  is open. A layout effect sets `--board-top` to the sticky top bar's height so
  the board stays in view while the parts scroll.
- `speakAbout(text, about)` is the keyboard module's `speak`. When `about`
  (`{nodeId, field}`) names the node whose `spoken_<field>` equals `text`, it
  builds segments with `ExplorerNarration.segmentsOf` and calls `narrate`;
  fixed messages narrate with no segments (nothing lit).
- `narrate(text, segments, onDone)` calls `speakTracked`; each progress
  callback looks up `targetAt(timeline, charIndex)` and passes it to
  `highlight.speaking()`; the highlight is cleared when speech ends.
- `playTour(fromId)` builds steps with `ExplorerNarration.buildTour` and runs
  them in sequence: `view.select(step.select)` (stops if focus left the tree),
  `narrate(step.text, step.segments)`, then a 300 ms pause, after which the
  next step runs only if `speechTurn()` shows nothing else was said. While a
  step plays, `prefetchSpeech` fetches the next step's Sarvam audio. Any
  handled key speaks, which cancels the step (`onDone(false)`) and ends the
  tour, so the student continues from the part being named.
- In speech mode `openingText` returns "" and `render()` starts
  `playTour(null)` after `view.open()`; this happens on every render in speech
  mode (a fresh Explore or switching Read aloud on). Screen-reader mode keeps
  the spoken opening in the live region and never tours.
- The tree's `onFocus` handler calls `highlight.selected(id)` so the board
  always marks the selected part.

### 7.6 Frontend libraries

- `languageRing.js`: circular linked-list implementation with `current`, `next`,
  `moveTo(code)`, and `toArray()`. Empty lists throw; one-item lists self-loop.
- `keyHelp.js`: canonical grouped key list for everywhere, checker, and
  explorer; maps symbols to speakable names and builds the exact help sentence
  used by the MP3 tests.
- `legacy.js`: lazy getters for classic scripts on `window`, including
  `ExplorerNarration`.
- `highlight.js`: `createHighlighter(getBoard, getTree)` returns
  `speaking(target)`, `selected(target)`, and `clear()`. It sets
  `data-speaking` / `data-selected` on board spans (an `op:` target uses the
  `data-op` span, or the whole node when the symbol is not drawn) and
  `data-speaking` on the tree row's `.node-row`. The DOM is touched only when
  a target changes; a target set before the board exists is looked up again
  later.
- `recordings.js`: imports the six MP3s and exports language-keyed welcome/help
  maps.
- `welcome.js`: plays welcome once per session using module and sessionStorage
  guards, waits for a gesture when autoplay is blocked, stops on any app key, and
  avoids replay after the learner has started.
- `speech.js`: one global speech channel. It increments a cancellation token,
  aborts pending checker fetches, pauses audio, revokes object URLs, and cancels
  speechSynthesis on every new announcement; `speechTurn()` exposes the token.
  - Explorer text (target `"explorer"`) is **Sarvam first in every language**:
    `voiceChunks` groups sentences into pieces of at most 400 characters,
    `serverVoice` fetches each piece from `/api/explorer-speech` (shared with
    in-flight requests and a 64-blob cache), and `speakWithServer` plays them
    in order while later pieces download. Requests wait for a 250 ms pause in
    arrow presses unless every piece is cached. On an error, a 429, a blocked
    play, or no clip within 4 s, `speakLocally` continues with the browser
    voice from the start of the piece that failed; a 404/503 switches the
    explorer to the browser voice for the rest of the visit.
    `prefetchSpeech(text, lang)` warms the cache for the guided reading's next
    step.
  - `speakTracked(text, lang, {onProgress, onDone})` reports the character
    being spoken and calls `onDone(completed)` exactly once (false on cancel,
    replacement, or failure). With Sarvam, progress is each clip's
    `currentTime / duration` mapped onto that piece's characters; with the
    browser voice, the text is spoken one sentence per utterance (`sentences`
    keeps “2.50” whole), word `onboundary` events give exact positions, and
    otherwise the position is estimated from elapsed time, recalibrated from
    each sentence's real duration.
  - Other short messages (language names) use the browser voice. Checker
    results keep their own Sarvam-first path with a 4 s fallback. Status notes
    are localized. Screen-reader mode uses delayed-cleared live regions.
- `uiText.js`: page labels, state messages, help descriptions (including
  `keyP` for the explorer key guide), welcome text, and speech-status/error
  messages in all three languages. Hindi/Kannada are drafts.

### 7.7 Styles

`tokens.css` defines the high-contrast station-board visual system: white ground,
black ink/bar, enamel yellow, soft yellow, success and failure colors, Atkinson
Hyperlegible/Noto fonts, large rem-based sizes, thick focus rings, and generous
spacing. `base.css` applies global box sizing, inherited control fonts, visible
focus, `hidden` behavior, screen-reader-only utility, Indic line height, and
reduced-motion handling.

`app.css` styles the sticky responsive top bar, tabs, language/mode controls,
yellow equation boards, large math fields, buttons, result plates, speech
controls, history list, debug panel, explorer tree, node selection/focus,
visible help, and error/status notes. The explorer uses `aria-selected` plus a
black-bordered enamel plate; selection is not conveyed by color alone.

Equation board: a white plate with a 6 px ink border, maths at 1.25 ×
`--text-maths`, sticky at `--board-top` (static under 60 rem like the top bar).
`data-speaking` = enamel fill, a 4 px ink ring drawn inside the box
(`box-shadow: inset`, so it never covers the neighbouring symbol), and a thick
underline; `data-selected` = a dashed underline. A spoken tree row that is not
the selected one gets an enamel-soft fill and a dashed outline. In forced
colours the spoken part uses `Highlight`/`HighlightText` with a solid outline.
Nothing animates. At narrow width/high zoom the bar becomes static, controls become grid/full-width, and
indentation/typography shrink without removing content.

## 8. Browser static modules

### 8.1 `static/explorer_keys.js`

UMD-style module with no dependencies. It exposes a pure controller and a DOM
adapter.

The complete key map is:

| Key | Action |
|---|---|
| Arrow Up | previous node in pre-order reading order |
| Arrow Down | next node in pre-order reading order |
| Space | quick text for focused node |
| I | detailed explanation |
| C | contextual connection |
| R | whole-equation detailed text |
| P | guided reading from the selected part (`tour` action) |
| Home | root |
| `?` | explorer key help |
| Escape | exit |

There is intentionally one navigation axis; Left/Right are not consumed. Key
normalization accepts Space/Spacebar, Esc, and upper-case I/C/R/P. Composition and
modified keys are ignored, except a printable AltGraph key. Ctrl/Alt/Meta and
unsupported browser keys pass through.

`indexTree` iteratively validates object nodes, unique ids, children arrays, and
100-level depth; it builds parent/index/level/sibling/order metadata. Reading
order is pre-order. `createController` tracks focus, selection metadata, boundary
messages, repeat suppression, open/closed state, reset, and setFocus. Results
carry handled/preventDefault/action/ok/moved/exit/announce/announceKey/focusText/
focusId/selection.

`createView` validates the DOM container/options, creates ARIA `tree`, `treeitem`,
and `group` elements, assigns levels/positions/set sizes, implements roving
tabindex, owns or reuses a live region/help panel, uses exactly one announcement
channel, updates selection/focus, synchronizes focusin from clicks/Tab, and
cleans up idempotently. Calling it twice on one container destroys the previous
view. A bad replacement tree is validated before the old view is touched. The
required `onExit` callback owns focus return to the Explore button.

Highlighting hooks:

- `options.speak(text, about)` receives a second argument: `{nodeId, field}`
  when the text is that node's `spoken_quick` (movement, Space),
  `spoken_detailed` (I; R uses the root), or `spoken_context` (C), else `null`
  for fixed/translated messages.
- `P` returns `{action: "tour", tour: true}`. In speech mode with
  `options.onTour`, the view cancels speech and calls `onTour(focusId)`;
  otherwise it announces `TOUR_NEEDS_SPEECH` (translated by id). A held P
  does not restart the tour.
- `view.select(id)` moves selection and focus silently, only while focus is
  already inside the tree; it returns false for unknown ids, a destroyed view,
  or focus elsewhere (the tour then stops).
- `HELP_ITEMS` includes P; the Hindi/Kannada `HELP` strings in
  `explorer_language.js` include it too. The global `?` help (`keyHelp.js`,
  recorded MP3s) deliberately does not yet.

Error codes include `tree-invalid`, `tree-too-deep`, `options-invalid`,
`container-invalid`, and `destroyed`.

### 8.2 `static/explorer_page.js`

Pure helpers for browser speech and the global X shortcut:

- `pickVoice` ranks exact language above primary-language matches and local
  voices above network voices.
- `waitForVoices` waits for `voiceschanged` up to 1500 ms, solving Chrome's
  initially empty voice list.
- `isExploreShortcut` opens only for a plain, non-repeat, non-composition X when
  enabled; it ignores inputs/contenteditable/tree descendants and allows an
  explicit target such as the language control.
- `speechLanguage` detects Devanagari/Kannada script and prevents Hindi/Kannada
  text from being sent to an English voice.

### 8.3 `static/explorer_language.js`

Contains fixed explorer messages and opening/help strings in all three languages.
Node text itself comes from the server tree. Keyboard fixed messages carry an
`announceKey` id so translation is by message identity rather than matching
English wording. `opening` creates a language-specific whole-equation opening;
English includes an extra bracket-specific start hint when useful.

`openingPieces(tree, lang)` builds the opening as pieces `{text, runs, owner,
target, guide}` so the guided reading can highlight it (“Start inside the
brackets” → the group, “multiplied by 2” → the multiplier, “The equals sign …”
→ `op:n0`, “Here the right side is 12” → the right side; Hindi/Kannada: OPEN,
the root's detailed runs, GUIDE, with separators as pieces of their own).
`opening()` is the join of the pieces and is byte-identical to the earlier
string. `guide` marks the how-to-use sentences, which the tour moves to its
end. New messages `TOUR_HINT`, `TOUR_PARTS`, `TOUR_END`, `TOUR_NEEDS_SPEECH`
exist in all three packs (Hindi/Kannada drafts); `tour(lang, id)` falls back
to English.

### 8.4 `static/checker_language.js`

Contains checker page messages/status words in all three languages. `message`
fills `{name}` placeholders with fallback to English. `languageOf` identifies
whether a server response really uses the requested Indic script; this prevents
old English servers from being spoken through a Hindi/Kannada voice. The packs
are drafts for Hindi/Kannada, while visible page controls are localized by
`uiText.js`.

### 8.5 `static/explorer_narration.js`

Pure, DOM-free logic for dynamic highlighting and the guided reading (UMD,
`window.ExplorerNarration`, tested in Node):

- `displayTarget(stack, owner, index)`: the **phrase-level rule**. Light the
  innermost target, except that a Group, Div, or Pow inside a bigger phrase
  lights as one block. The owner itself is skipped (so on the group, `x`,
  `+`, `3` light one by one) and a whole side is never one block (so
  `(x + 1)^2 = 9` still lights its parts). Unmarked text lights the owner.
- `segmentsOf(node, field, index)` and `segmentsOfPieces(pieces, index)`
  produce `[[text, target], …]`; runs that do not join to the text (an older
  server) fall back to lighting the owner for the whole text.
- `timeline(segments)` gives merged `{start, end, target}` character ranges,
  with spaces and punctuation attached to the part before them so they never
  move the highlight; `targetAt(line, i)` looks one up.
- `buildTour(tree, lang, fromId, ExplorerLanguage)` returns steps `{select,
  segments, text}`. From the root: hint + opening (without its guide) +
  “Here are its parts”, then every other part's quick text in reading order,
  then `TOUR_END` + the guide with the selection back on the root. From another
  part: that part and every later one, then the end step. Names only, by
  design (decided with the user).

## 9. Audio assets

`frontend/src/assets/audio/` contains six pre-generated Sarvam Bulbul v3 MP3s,
speaker `shubh`, shipped to avoid network calls for the first welcome/help path:

- `welcome_en.mp3`, `welcome_hi.mp3`, `welcome_kn.mp3`
- `help_en.mp3`, `help_hi.mp3`, `help_kn.mp3`

The exact recording wording is documented in `docs/welcome_announcement.md` and
is checked by `tests/js/key_help.test.js`. If key descriptions or order change,
the help recordings and tests must be updated together.

## 10. Tests, fixtures, and golden data

### 10.1 Python test files

- `tests/test_api.py`: health/rules, checker responses, explorer response shape,
  AST forwarding, aliases, language validation, localized errors, and verdict
  language independence.
- `tests/test_cases.py`: CSV existence/UTF-8, required columns, minimum case
  counts, unique IDs/pairs, allowed statuses/labels, foundational cases, and
  reasons.
- `tests/test_check_cases.py`: every CSV row through the real parser → API →
  verifier/inference/mistake/explanation pipeline; named mistake explanation
  checks.
- `tests/test_check_speech.py`: no-key 503, body validation, max text, Sarvam
  payload/voice, cache, per-IP limit, service failure, languages, per-language
  cache.
- `tests/test_cli.py`: valid/invalid JSON output, arithmetic evidence, clean
  parser/missing-input errors, and unavailable explanation adapter.
- `tests/test_explain.py`: explanation catalog behavior and edge/fallback cases.
- `tests/test_explain_golden.py`: English API and fixture golden snapshots.
- `tests/test_explain_i18n.py`: placeholder parity, own-script text, no English
  leakage, spoken math, verdict invariance, stale/missing whole-message fallback,
  localized parser errors, zero-divisor note, and Hindi/Kannada goldens.
- `tests/test_explore.py`: extensive explorer role, text, ordering, IDs, spans,
  groups, powers, fractions, coefficients, negatives, nesting, depth, malformed
  input, determinism, random trees, contract fields (now including
  `spoken_runs`), and speech-boundary tests.
- `tests/test_explore_i18n.py`: same shape/IDs/roles across languages, own-script
  text, localized role wording, group/power/whole-equation behavior, and golden
  trees.
- `tests/test_marks.py`: `engine/marks.py` helpers (nesting, merging,
  duplicates, unbalanced marks, marker-aware string helpers), runs joining to
  the text for every fixture in all three languages with real node targets and
  no leaked markers, the `2(x + 3) = 12` tags (left side, `2`, `times`, group,
  `op:n0`, right side), group/coefficient/translated-operator tags, and the
  API's group quick runs.
- `tests/test_explorer_speech.py`: explorer Sarvam router with a mocked
  transport: all three languages, cache, no-key 503, and 422 bodies.
- `tests/test_explorer_keys_fixture.py`: stored JavaScript engine trees match
  fresh Python explorer output.
- `tests/test_i18n_spike.py`: offline/live experiment record handling, request
  caching/resume, timeout/rate behavior, reports, and decision thresholds.
- `tests/test_infer.py`: difference/ratio/swap/rewrite/combined ordering, zero
  safety, exact decimals, negative/fraction ratios, and parser-tree rewrite kind.
- `tests/test_mistakes.py`: positive, near-miss, and edge cases for every active
  mistake label plus invalid-only gating.
- `tests/test_parser.py`: syntax, AST contract, spans, implicit multiplication,
  exact SymPy conversion, errors, limits, rounding, undefined parts, examples,
  and evaluated forms.
- `tests/test_parser_integration_explorer.py`: real parser output matches hand
  fixtures; groups, powers, divisions, negative coefficients, decimals, and
  child order.
- `tests/test_speak.py`: numbers, all node types, negatives, powers, groups,
  coefficients, and rejection behavior.
- `tests/test_spoken.py`: completed checker sentences become spoken math in each
  language without changing ordinary prose.
- `tests/test_verifier.py`: exact solution sets, identities/contradictions,
  degree/domain scope, fallback, malformed inputs, zero divisors, and tree-vs-
  SymPy behavior.
- `tests/explorer_fixtures.py`: real-shape hand fixtures used during explorer
  development; integration tests prevent drift from the parser.

### 10.2 JavaScript test files

- `tests/js/fake_dom.js`: minimal DOM implementation for DOM adapter tests.
- `tests/js/explorer_trees.json`: stored ExplorerNode outputs for fixtures.
- `tests/js/checker_language.test.js`: checker packs/scripts/placeholders/fallback.
- `tests/js/explorer_language.test.js`: fixed message IDs, opening, extra app keys,
  and language packs.
- `tests/js/explorer_page.test.js`: voice ranking/loading, script voice choice,
  X shortcut rules, and protected input/tree targets.
- `tests/js/explorer_keys.test.js`: controller navigation, repeats, boundaries,
  malformed trees, focus/ARIA, lifecycle, speech vs screen-reader channels,
  depth, AltGraph, and contract behavior.
- `tests/js/explorer_narration.test.js`: the phrase-level rule, timeline
  merging, the `2(x + 3) = 12` reading order (`2`, times, `(x + 3)` as a block,
  `=`, `12`), old-server fallback, opening pieces joining to `opening()` in all
  languages, translated openings lighting parts, tour order/content/language,
  the speak `about` argument, P in speech and screen-reader modes, and
  `view.select`.
- `tests/js/key_help.test.js`: exact key inventory/order and matching MP3 text.
- `tests/js/language_ring.test.js`: circular language semantics.

### 10.3 Data fixtures

- `tests/cases.csv` is the shared end-to-end catalogue. It has 47 rows in the
  current tracked file (foundational and M3-authored cases), with columns
  `case_id`, `category`, `previous_step`, `current_step`, `expected_status`,
  `expected_mistake`, `expected_reason`, and `notes`. It includes valid/invalid/
  unknown, arithmetic, sign, distribution, factorization, powers, solutions,
  identity/contradiction, variable division, and rewrite cases.
- `tests/golden/explanations_en.json` is the English explanation snapshot.
- `tests/golden/explorer_hi.json` and `tests/golden/explorer_kn.json` are tracked
  explorer-tree language snapshots.
- `docs/example_trees.json` is generated by `python -m engine.examples`; it
  stores parser JSON, bracketed form, spoken form, and evaluated SymPy form for
  seven representative equations.
- `tests/js/explorer_trees.json` stores public ExplorerNode trees without spans,
  now including `spoken_runs` (regenerate with
  `python -m tests.test_explorer_keys_fixture`).

## 11. Scripts and experiments

### `scripts/explain_i18n_sources.py`

CLI for recording source hashes for translation keys. Usage is documented in the
script and `docs/checker_i18n.md`:

```powershell
python scripts/explain_i18n_sources.py hi-IN valid.add tip.balanced
python scripts/explain_i18n_sources.py kn-IN --all
```

It prevents a changed English sentence from silently using an outdated
translation.

### `scripts/i18n_spike.py`

This is a paid/remote Sarvam experiment, separate from normal app operation. It
builds a corpus from page templates, glossary terms, and explorer tree speech;
creates translation/speech trials; hashes request bodies for cacheable record
files; paces live calls below 60 requests/minute; records outputs/audio,
latencies, IDs, token/number/glossary/English-term metrics, estimated INR cost,
and timeouts; summarizes p50/p95 and pass rates; computes explorer model/masking
decisions and cost estimates; and writes an HTML listening sheet.

`scripts/spike_inputs/templates.txt` holds checker sentence templates and
`terms.json` holds Hindi/Kannada glossary terms. The script supports offline
inventory, `--live`, `--report`, and section selection (`all`, `text`, `speech`,
`passages`). It requires Sarvam credentials for live requests and is not needed
for ordinary tests or local app use.

## 12. Documentation and reports

- `README.md`: Windows setup/run commands, API smoke test, frontend build/dev
  commands, global keys, and ownership map.
- `plan.md`: complete PRD, goals/users/scope, journeys, phase plan, contracts,
  risks, metrics, and future work. Core principles are deterministic math,
  conservative mistake labeling, unknown over guessing, and keyboard-first use.
- `docs/contracts.md`: frozen cross-module JSON contracts.
- `docs/api.md`: endpoint reference, payloads, response statuses, speech limits,
  language behavior, explorer response shape, and `/api/explorer-speech`
  (Sarvam-first explorer voice, chunking, fallback).
- `docs/syntax.md`: accepted input, grammar, operator ambiguity, limits, error
  kinds, division-by-zero policy, and speech examples.
- `docs/limitations.md`: verifier scope, fallback, zero domains, conservative
  labels, and explanation safety boundaries.
- `docs/project_status.md`: dated MVP status, technologies, documented
  accessibility/release gaps, recommended next steps, and run commands.
- `docs/test_report.md`: historical phase test counts and coverage notes.
- `docs/accessibility_checklist.md`: implemented keyboard/ARIA behavior and the
  still-unperformed manual NVDA/Orca/browser testing procedure/results tables.
- `docs/keyboard_guide.md`: role vocabulary, three speech depths, key behavior
  (including P), “Guided reading and highlighting”, boundaries, screen-reader
  design, conflicts, integration interface, and known wording limitations.
- `docs/explorer_contract.md`: detailed AST/output contract, role algorithm,
  examples, errors, parser compatibility decisions, fixture provenance, and
  §B.2 `spoken_runs`.
- `docs/explorer_audit.md`: Hindi/Kannada explorer audit, voice/language issues,
  tests, decisions, and remaining real-screen-reader work.
- `docs/explorer_hindi_audit.md`: focused Hindi speech audit and ruled-out causes.
- `docs/checker_i18n.md`: checker translation design, whole-message fallback,
  source-hash workflow, draft status, and review checklist.
- `docs/language_audit.md`: why checker text needs a catalog, staged translation
  plan, math speech, API/page integration, and language risks.
- `docs/i18n_review.md`: native-speaker textbook/glossary/listening review plan.
- `docs/i18n_spike.md`: Sarvam experiment scope, measurements, costs, recordings,
  and explorer decision results.
- `docs/welcome_announcement.md`: exact welcome/help recording scripts and
  playback/re-recording rules.
- `docs/member1_files.md`: parser/speech/examples ownership and handoffs.
- `report/final_report.md`: report outline for problem, requirements,
  architecture, parsing, verification, inference/mistakes, explorer/accessibility,
  UI, evaluation, limitations, and contributions.
- `report/slides/.gitkeep`: empty placeholder preserving the slides directory.

## 13. End-to-end behavior by user action

### 13.1 Checking a step

1. User types previous/current text. Focus cancels active speech.
2. React sends both strings and selected language to `/api/check-step`.
3. FastAPI validates body aliases/language and parses both strings with the custom
   parser. Parse errors become HTTP 400; the checker language catalog may rebuild
   them in Hindi/Kannada.
4. `verify_step` compares exact real solution sets and preserves zero-divisor
   restrictions from parser trees.
5. `infer_operation` tries difference, ratio, swap, rewrite, then combined.
6. If status is invalid, `detect_mistake` runs structural/operation/solution
   checks in order and returns either a proven label or null.
7. `explain_step` chooses whole sentences. Missing/stale translation causes all
   explanation text to be English and marks `explanation.lang` accordingly.
8. `spoken_explanation` changes math notation to words; current equation is also
   made speakable.
9. UI shows status icon/word/text, adds valid progress to history, locks the
   starting equation, and announces through Sarvam/browser speech or a live
   region. The answer can be repeated or expanded.

### 13.2 Exploring an equation

1. User submits the Explorer input.
2. The page POSTs expression/lang and hides/destroys any prior tree.
3. API parses to OwnAST dict, builds the English explorer tree, adds group quick
   text, and localizes the speech fields if requested.
4. React creates an ARIA tree, draws the equation board, and focuses root.
   - Screen-reader mode: the opening text (whole equation + keys) goes to the
     live region.
   - Read aloud mode: the guided reading plays instead. A hint that any key
     stops it, the whole equation explained while `(x + 3)`, `2`, `=`, `12`
     light in turn, then each part by name with the selection walking the
     tree, then back to the whole equation with how to explore.
5. Down/Up walk the pre-order node sequence; focus movement itself is the only
   movement announcement in screen-reader mode. Space/I/C/R/? use one live/speech
   announcement channel. Boundaries keep focus and announce once per held key.
   In Read aloud mode every node text is highlighted on the board as it is
   spoken, and any handled key interrupts the guided reading and acts from the
   part it was naming. P replays the reading from the selected part.
6. Escape closes the tree and returns focus to the input. Reopening resets focus
   to root.
7. L can fetch/cache a translated tree and replace text (and `spoken_runs`) in
   place without moving the student's node.

### 13.3 Audio selection

The app uses one global cancellation token/channel. New speech cancels old speech,
aborts fetches, pauses audio, revokes object URLs, and prevents stale network
responses from speaking. Welcome/help prefer shipped MP3s. Explorer text
prefers the Sarvam endpoint in every language (sent in pieces of at most 400
characters, next pieces and the next tour step prefetched), then the browser
voice from the piece that failed after an error, 429, blocked play, or 4 s
without audio; without a key it uses the browser voice for the visit.
Language-name messages use the browser voice. Checker results prefer the
Sarvam endpoint, then browser voice after error/timeout. Screen-reader mode does
not call speech synthesis and writes only to a live region.

## 14. Known limitations and release risks

Mathematical limits:

- Parser syntax is intentionally introductory and centered on one variable x.
- Verifier solves real polynomial equations through degree 2 exactly. Unsupported
  symbols, floats, non-polynomial forms, unresolved sets, and unsafe domains can
  return `unknown`.
- The random fallback can prove only exact constant multiples after sampling and
  identity proof; it cannot prove invalidity.
- SymPy-only input cannot retain source divisions, so domain restrictions are
  conservative/unknown without parser trees.
- Mistake labels are sparse by design. A wrong answer can be invalid with
  `mistake: null` when no rule rebuilds it exactly.
- A negative-sign mistake after division by a negative coefficient is explicitly
  not called arithmetic error.

Language/audio limits:

- Hindi and Kannada checker/explorer wording is draft and has not had native
  textbook or listening review.
- Translation staleness intentionally falls back to all-English, not mixed text.
- Sarvam needs `SARVAM_API_KEY`; in its absence the UI reports unavailable voice
  and falls back to browser/screen-reader paths.
- Real screen-reader/NVDA/Orca behavior, shortcut conflicts, focus mode, and
  speech timing still require manual validation. Automated DOM tests cannot
  establish actual AT behavior.

Dynamic highlighting limits:

- Highlighting follows the page's own voice only (Read aloud). In
  screen-reader mode the page cannot know where the screen reader is, so the
  board shows only the selected part and P explains the reading needs Read
  aloud.
- With Sarvam the position is proportional to each clip's playback time
  (pieces up to 400 characters), so it can run slightly ahead or behind inside
  a long piece. With a browser voice that fires no word boundaries it is
  estimated from elapsed time. Smaller pieces would sync better at the cost of
  more Sarvam calls.
- In Hindi/Kannada the fixed wording of a sentence is not tagged, so the
  “are equal” wording of the whole-equation sentence lights the whole equation
  rather than `=` alone.
- The guided reading names parts only (no I/C texts) by design.
- The tour messages (`TOUR_*`) and `keyP` are draft Hindi/Kannada.
- P is not in the global `?` help because that text must match the recorded
  help MP3s; adding it means re-recording `help_en/hi/kn.mp3`.
- Explorer Sarvam use: a full tour is about 9 requests plus about one per arrow
  stop, against 30 per minute per IP; over the limit the text uses the browser
  voice. All explorer text, including the student's equation, is sent to
  Sarvam.
- Verified with automated tests and a headless browser using a fake
  word-by-word voice and an intercepted Sarvam endpoint; not yet heard with a
  real voice or real Sarvam latency.

Repository quality status observed during this context pass:

- `node --test tests/js/*.test.js`: **142 passed, 0 failed** (125 before the
  dynamic-highlighting work).
- `python -m pytest -q`: **2,924 passed, 46 failed** (2,870 passed before; the
  same 46 failures before and after). All failures
  were explanation snapshot tests: the current explanation catalog wording is
  newer/different from stored English goldens, and tests reference
  `tests/golden/explanations_hi.json` and `tests/golden/explanations_kn.json`
  which are absent in the tracked tree. The failure output showed no parser,
  verifier, API, explorer, or JS-runtime failure.
- `npm.cmd run build` from `frontend/`: **succeeded**. Vite emitted four expected
  warnings because the classic `/static/*.js` scripts in `index.html` lack
  `type="module"`; those scripts are intentionally classic globals and are
  copied/served as external browser scripts. The build output is ignored in
  `frontend/dist`.
- A Starlette/httpx deprecation warning appears through the local environment's
  TestClient integration.

Do not update golden snapshots casually. The intended workflow is to decide
whether wording changed intentionally, regenerate with the documented opt-in
environment variables, review the complete diff, and update translation source
hashes where necessary.

## 15. Complete tracked file inventory

### Root files

- `.gitignore`: ignores Python caches/venvs, env secrets, pytest cache, frontend
  dependencies/build output, and review artifacts.
- `README.md`: practical setup, smoke tests, build/dev commands, global key table,
  multilingual experiment pointer, ownership table, and collaboration rules.
- `app.py`: FastAPI app, routing, API orchestration, static serving, and fallback
  unbuilt-page response.
- `cli.py`: dependency-adapter CLI for one check.
- `plan.md`: product requirements/development plan.
- `pytest.ini`: tests path, naming patterns, and `-ra` output option.
- `requirements.txt`: SymPy, FastAPI, Uvicorn, HTTPX, and pytest constraints.
- `context.md`: this file.

### `engine/`

- `engine/__init__.py`: package description and ownership note.
- `engine/parser.py`: tokenizer, recursive-descent parser, OwnAST, SymPy
  conversion, parse errors, spans, rounding, undefined notes.
- `engine/speak.py`: parser-tree-to-English-math speech.
- `engine/spoken.py`: math-symbol replacement inside completed explanation text.
- `engine/verifier.py`: exact real solution-set verification, fallback, domains,
  warnings, and `VerificationResult`.
- `engine/infer.py`: operation inference and rewrite classification.
- `engine/mistakes.py`: conservative proven mistake detectors.
- `engine/explain.py`: English catalog, structured message selection, rendering,
  solution/warning handling, safe operand filtering.
- `engine/explain_i18n.py`: Hindi/Kannada checker catalog, parser-error
  localization, source-hash lookup, math words.
- `engine/explain_i18n_sources.json`: English-source hashes for translations.
- `engine/explore.py`: OwnAST validation, explorer roles/IDs, English quick/
  detailed/context speech.
- `engine/explore_i18n.py`: deep-copy localizer for Hindi/Kannada explorer speech.
- `engine/explorer_speech.py`: Sarvam explorer audio router (en/hi/kn),
  cache/rate limit/key.
- `engine/marks.py`: phrase tags and `to_runs` behind `spoken_runs`.
- `engine/check_speech.py`: Sarvam checker-result audio router, cache/rate limit.
- `engine/examples.py`: generator for `docs/example_trees.json`.

### `frontend/`

- `frontend/index.html`: document shell and classic static-script loading order.
- `frontend/package.json`: React/Vite/font dependencies and scripts.
- `frontend/package-lock.json`: npm v3 deterministic dependency lockfile.
- `frontend/vite.config.js`: React plugin, dev API/static proxy, build output.
- `frontend/src/main.jsx`: font/CSS imports and React root mount.
- `frontend/src/App.jsx`: global app state, tab/language/mode/help/welcome logic.
- `frontend/src/components/Icon.jsx`: decorative SVG icon set.
- `frontend/src/components/Keycap.jsx`: decorative keyboard-key element.
- `frontend/src/components/KeyHelp.jsx`: visible grouped key-help component.
- `frontend/src/components/TopBar.jsx`: global navigation/language/mode bar.
- `frontend/src/components/EquationBoard.jsx`: large explorer equation with
  per-node and per-symbol spans for highlighting.
- `frontend/src/views/CheckerView.jsx`: checker form/results/history/speech/focus.
- `frontend/src/views/ExplorerView.jsx`: parse/fetch/render/localize explorer
  view, highlighting, and guided reading.
- `frontend/src/lib/keyHelp.js`: canonical key groups and recorded help text.
- `frontend/src/lib/languageRing.js`: circular language data structure.
- `frontend/src/lib/legacy.js`: lazy access to classic global modules.
- `frontend/src/lib/recordings.js`: six MP3 imports and maps.
- `frontend/src/lib/speech.js`: browser/Sarvam speech multiplexer, cache,
  Sarvam-first explorer voice, and position tracking (`speakTracked`).
- `frontend/src/lib/highlight.js`: draws the speaking/selected highlights.
- `frontend/src/lib/uiText.js`: page text catalog and speech-status messages.
- `frontend/src/lib/welcome.js`: once-per-session welcome and autoplay handling.
- `frontend/src/styles/tokens.css`: design tokens, colors, fonts, dimensions.
- `frontend/src/styles/base.css`: global/accessibility/reset styles.
- `frontend/src/styles/app.css`: application layout, controls, results, tree,
  responsive/high-zoom styling.
- `frontend/src/assets/audio/welcome_en.mp3`: English welcome recording.
- `frontend/src/assets/audio/welcome_hi.mp3`: Hindi welcome recording.
- `frontend/src/assets/audio/welcome_kn.mp3`: Kannada welcome recording.
- `frontend/src/assets/audio/help_en.mp3`: English keyboard-help recording.
- `frontend/src/assets/audio/help_hi.mp3`: Hindi keyboard-help recording.
- `frontend/src/assets/audio/help_kn.mp3`: Kannada keyboard-help recording.

### `static/`

- `static/checker_language.js`: checker status/page messages and script detection.
- `static/explorer_language.js`: explorer fixed messages, opening (and its
  tagged pieces), tour messages, extra keys, and announce-by-id localization.
- `static/explorer_page.js`: voice picking/loading, speech-language detection,
  and X shortcut guard.
- `static/explorer_keys.js`: dependency-free keyboard controller and ARIA DOM
  adapter (P/tour, speak context, silent `select`).
- `static/explorer_narration.js`: phrase-level highlight rule, timelines, and
  the guided-reading script.

### `tests/`

- `tests/__init__.py`: test package marker.
- `tests/cases.csv`: shared 47-row end-to-end catalogue.
- `tests/explorer_fixtures.py`: parser-compatible OwnAST fixtures and review trees.
- `tests/test_api.py`: FastAPI route/integration tests.
- `tests/test_cases.py`: catalogue schema/quality tests.
- `tests/test_check_cases.py`: catalogue end-to-end checks.
- `tests/test_check_speech.py`: speech router tests.
- `tests/test_cli.py`: CLI tests.
- `tests/test_explain.py`: explanation unit tests.
- `tests/test_explain_golden.py`: English golden tests.
- `tests/test_explain_i18n.py`: translation and multilingual golden tests.
- `tests/test_explore.py`: explorer engine tests.
- `tests/test_explore_i18n.py`: explorer localization tests.
- `tests/test_marks.py`: phrase-tag and `spoken_runs` tests.
- `tests/test_explorer_speech.py`: explorer Sarvam router tests.
- `tests/test_explorer_keys_fixture.py`: Python/JS fixture parity tests.
- `tests/test_i18n_spike.py`: experiment utility tests.
- `tests/test_infer.py`: inference tests.
- `tests/test_mistakes.py`: mistake detector tests.
- `tests/test_parser.py`: parser/AST/error/limit tests.
- `tests/test_parser_integration_explorer.py`: parser-to-explorer integration.
- `tests/test_speak.py`: math speech tests.
- `tests/test_spoken.py`: completed-sentence speech tests.
- `tests/test_verifier.py`: symbolic verifier tests.
- `tests/golden/explanations_en.json`: English explanation snapshots.
- `tests/golden/explorer_hi.json`: Hindi explorer snapshots.
- `tests/golden/explorer_kn.json`: Kannada explorer snapshots.
- `tests/js/fake_dom.js`: test-only DOM shim.
- `tests/js/explorer_trees.json`: stored public explorer trees.
- `tests/js/checker_language.test.js`: checker language tests.
- `tests/js/explorer_keys.test.js`: controller/DOM/ARIA/lifecycle tests.
- `tests/js/explorer_language.test.js`: fixed explorer-message tests.
- `tests/js/explorer_narration.test.js`: highlighting and guided-reading tests.
- `tests/js/explorer_page.test.js`: voice/X shortcut helper tests.
- `tests/js/key_help.test.js`: help wording/recording tests.
- `tests/js/language_ring.test.js`: language ring tests.

### `docs/`

- `docs/accessibility_checklist.md`: manual accessibility checklist/procedure.
- `docs/api.md`: API reference.
- `docs/checker_i18n.md`: checker Hindi/Kannada design and workflow.
- `docs/contracts.md`: shared JSON contracts.
- `docs/example_trees.json`: generated parser examples.
- `docs/explorer_audit.md`: explorer multilingual/accessibility audit.
- `docs/explorer_contract.md`: detailed explorer contract and parser compatibility.
- `docs/explorer_hindi_audit.md`: Hindi-specific speech audit.
- `docs/i18n_review.md`: language/math terminology review plan.
- `docs/i18n_spike.md`: remote translation/speech experiment report.
- `docs/keyboard_guide.md`: explorer roles, keys, AT behavior, limitations.
- `docs/language_audit.md`: checker localization analysis and implementation plan.
- `docs/limitations.md`: engine/explanation limitations.
- `docs/member1_files.md`: parser/speech ownership notes.
- `docs/project_status.md`: dated MVP status and next steps.
- `docs/syntax.md`: complete accepted syntax/error/speech reference.
- `docs/test_report.md`: historical test report.
- `docs/welcome_announcement.md`: recording scripts and welcome behavior.

### `scripts/`

- `scripts/explain_i18n_sources.py`: translation source-hash maintenance CLI.
- `scripts/i18n_spike.py`: offline/live Sarvam experiment runner/report builder.
- `scripts/spike_inputs/templates.txt`: experiment sentence templates.
- `scripts/spike_inputs/terms.json`: experiment glossary terms.

### `report/`

- `report/final_report.md`: final-report outline and evidence expectations.
- `report/slides/.gitkeep`: empty slide-directory placeholder.

## 16. Safe maintenance map

When changing a concern, update its coupled files and tests:

| Change | Files that usually need coordinated review |
|---|---|
| Parser syntax/AST | `engine/parser.py`, `docs/syntax.md`, `docs/contracts.md`, `engine/examples.py`, parser tests, explorer integration tests, generated examples |
| Numeric limits | parser constants, syntax docs, parser tests, API/error i18n tables |
| Verification scope | `engine/verifier.py`, `docs/limitations.md`, verifier tests, catalogue/goldens |
| Inference output | `engine/infer.py`, contracts, infer tests, explanation templates/goldens |
| Mistake label/rule | `engine/mistakes.py`, `docs/contracts.md`, `tests/cases.csv`, mistake tests, explanation tests/goldens, i18n catalog/source hashes |
| English explanation wording | `engine/explain.py`, English goldens, Hindi/Kannada source hashes and goldens |
| Checker translation | `engine/explain_i18n.py`, `engine/explain_i18n_sources.json`, checker i18n tests/goldens, `static/checker_language.js` if page text changes |
| Spoken math | `engine/speak.py`/`engine/spoken.py`, explorer wording/tests, API spoken tests |
| Explorer role/field | `engine/explore.py`, `engine/explore_i18n.py`, contracts, fixtures, Python/JS tree goldens (`python -m tests.test_explorer_keys_fixture`), keyboard tests |
| Explorer wording or phrase tags | `engine/explore.py`/`explore_i18n.py` (keep phrases wrapped with `mark`/`op`), `engine/marks.py`, `tests/test_marks.py`, `docs/explorer_contract.md` §B.2; check the plain text is unchanged unless intended |
| Highlight rule, board, or guided reading | `static/explorer_narration.js`, `frontend/src/lib/highlight.js`, `EquationBoard.jsx` (keep spans in step with `mathText()`), `ExplorerView.jsx`, `app.css`, `explorer_language.js` tour messages, `tests/js/explorer_narration.test.js`, `docs/keyboard_guide.md` |
| Explorer key behavior | `static/explorer_keys.js`, `docs/keyboard_guide.md`, JS tests, `ExplorerView.jsx`, accessibility checklist |
| Page key/help wording | `frontend/src/lib/keyHelp.js`, `uiText.js`, `static/explorer_language.js`, MP3 recordings, key-help tests |
| Speech fallback/cache | `frontend/src/lib/speech.js`, speech routers, speech tests (`test_check_speech.py`, `test_explorer_speech.py`), API docs, Sarvam rate limits |
| Frontend layout/accessibility | React view/component files, `styles/*.css`, accessibility checklist, build |
| Dependency/runtime setup | `requirements.txt`, `frontend/package.json`, lockfile, README, CI/manual commands |

The central rule is to preserve the parser tree until every feature that needs
student structure has consumed it. Converting to SymPy too early loses brackets,
division spelling, source order, and zero-divisor evidence. The verifier decides
the mathematical truth; every other engine layer must remain an explanation or
classification layer around that decision.

