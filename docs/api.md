# API reference

Owner: Member 5

The app serves the browser UI at `/` and static files under `/static/`. Start the
development server from the repository root with:

```powershell
uvicorn app:app --reload
```

All API responses are JSON. Parse and request validation errors return HTTP 400
with a `detail` message. Mathematical results outside the verifier's supported
scope return HTTP 200 with `status: "unknown"`.

## Explanation feedback

`POST /api/feedback` takes a JSON object. The API uses the application's
language codes `en-IN`, `hi-IN` and `kn-IN` for English, Hindi and Kannada.
The browser sends the selected language. `english_fallback` identifies an
explanation served in English for another selected language.

The SQLite table `feedback` contains the following TEXT columns.

| Fields | Values |
|---|---|
| `feedback_id` | UUIDv4 primary key reused on retry |
| `explanation_id`, `anonymous_session_id` | Required UUIDv4 values, unique as a pair |
| `rating`, `language` | Required `good` or `bad`, and a supported language code |
| `feature`, `explanation_type` | Required `step_checker` or `expression_explorer`, and `quick` or `detailed`. Explorer also supports `opening` and `context` |
| `verification_verdict`, `operation_type`, `mistake_category` | Optional checker codes from the result and the rules catalogue |
| `explorer_node_id`, `explorer_node_role` | Explorer requires the structural path such as `n0.1`. The role is optional |
| `translation_source`, `speech_provider` | Optional `original`, `catalogue` or `english_fallback` and `browser`, `sarvam` or `screen_reader` for the explanation. Unknown playback stays null |
| `timestamp_utc`, `application_version`, `translation_model` | Server UTC ISO timestamp, FastAPI app version and null for the current fixed catalogues |

Omit server fields. Extra fields and invalid codes return 422. After commit,
the server returns `{"success":true,"message":"Feedback saved"}`. A repeated
session and explanation returns `{"success":false,"duplicate":true,"message":"Already submitted"}`
without changing the original rating. A submission ID collision across different
instances returns 409. Storage failures return 503.

Send `application/json` with Content-Length up to 4096 bytes. The route rejects
cross-site browser submissions and limits each process to 60 requests per
client address and 600 total per minute. Addresses stay in the temporary rate
limiter only. Configure trusted proxy forwarding and shared limits at the edge
for a public multi-worker deployment. Anonymous ratings are self-reported and
cannot prove unique students. There is no public read endpoint.

## `GET /api/health`

Returns the service status and version.

```json
{"status":"ok","service":"algebra-step-checker","version":"1.0.0"}
```

## `GET /api/rules`

Returns supported operation identifiers, rewrite kinds, all ten mistake
labels, and result statuses.
The verifier owns the validity decision; operation inference does not determine
whether a step is valid. Mistake detection only runs for invalid steps.

## `POST /api/check-step`

Checks whether two equations have the same real solution set. Both equations
must be strings accepted by the project parser.

```json
{"previous_equation":"3x + 5 = 14","current_equation":"3x = 9"}
```

The request also accepts `previous` / `current` aliases. Optional `lang` chooses
the language of the explanation and of parse errors: `en-IN` (default), `hi-IN`
or `kn-IN`; any other value is a 400. The verdict, `inference` and `mistake`
never depend on it.

```json
{"previous_equation":"3x + 5 = 14","current_equation":"3x = 10","lang":"hi-IN"}
```

The response follows
the `CheckStepResponse` shape in [contracts.md](contracts.md): `status`,
`inference`, `mistake`, and `explanation`. `inference` or `mistake` may be
`null` when the corresponding engine cannot establish a supported result.

`explanation` has `concise` and `detailed` text for the screen; `lang`, the
language that text is actually in; and `spoken`: the same two texts with their
maths in words, for Read aloud, plus `equation`, the student's step said the same
way. Only the maths changes (`engine/spoken.py`); digits stay as digits.

`lang` is English when any sentence of the explanation has no up-to-date Hindi
or Kannada translation (`engine/explain_i18n.py`): the whole explanation falls
back, never a mix of languages. Hindi and Kannada are drafts that no native
speaker has reviewed yet (`docs/checker_i18n.md`).

```json
"explanation": {
  "concise": "Not correct. The previous equation has x = 7, but yours has x = 5/2.",
  "detailed": "Not correct. The previous equation has x = 7, but yours has x = 5/2.",
  "spoken": {
    "concise": "Not correct. The previous equation has x equals 7, but yours has x equals 5 over 2.",
    "detailed": "Not correct. The previous equation has x equals 7, but yours has x equals 5 over 2."
  }
}
```

`=` is said "equals", `a/b` "a over b", `-4` "negative 4", ` - ` "minus",
` + ` "plus", `×` "times" and `√5` "square root of 5".
Hindi and Kannada use the explorer's words (बराबर, बटा, ऋण, घटा, धन, गुणा;
ಸಮ, ಭಾಗಿಸು, ಋಣ, ಕಳೆ, ಕೂಡಿಸು, ಗುಣಿಸು) and spell x as एक्स / ಎಕ್ಸ್.

Parse errors (400) have `detail` in the requested language when the whole
message can be written in it, otherwise in English.

## `POST /api/check-speech`

Returns an MP3 of a checker result read by Sarvam (Bulbul v3, speaker
`shubh`, the same voice as the explorer). The page sends
`explanation.spoken` text here in Read aloud mode, and uses the browser's
voice instead on any error or after 4 seconds. Screen-reader mode never calls it.

```json
{"text":"Not correct. 9 minus 5 is 4, not 5. Try this step again.","lang":"en-IN"}
```

`text` is 1 to 1500 characters. `lang` is `en-IN`, `hi-IN` or `kn-IN`: the
page sends `explanation.lang`, so one request is always one language. Responses:

| Status | When |
|---|---|
| 200 | `audio/mpeg` body. Repeated text comes from a 64-entry server cache without calling Sarvam. |
| 422 | Missing or bad `text` or `lang`. |
| 429 | More than 30 Sarvam calls from one IP, or 120 in all, in the last minute. |
| 503 | No `SARVAM_API_KEY` (environment or `.env`), or Sarvam failed. |

The text, including the student's numbers, is sent to Sarvam.

## `POST /api/explorer-speech`

Returns an MP3 of explorer text read by Sarvam (Bulbul v3, speaker `shubh`,
the same voice as checker results). In Read aloud mode the explorer sends
everything it says here first, in every language: part names, I/C/R texts,
the guided reading and its messages. The page (`frontend/src/lib/speech.js`):

- sends long texts a few sentences at a time (at most 400 characters a
  request), and fetches the next pieces, and the guided reading's next step,
  while one plays;
- waits until arrow presses stop for 250 ms before asking, so holding an
  arrow does not use up the limit;
- lights the part being read from each clip's playback time;
- uses the browser's voice from where Sarvam stopped on any error, a 429, or
  no clip within 4 seconds; after a 404 or 503 it uses the browser's voice for
  the rest of the visit.

Screen-reader mode never calls it.

```json
{"text":"Multiplier 2","lang":"en-IN"}
```

`text` is 1 to 1000 characters. `lang` is `en-IN`, `hi-IN` or `kn-IN`.
Responses are as for `/api/check-speech` (200 MP3 from a 64-entry cache, 422,
429 at 30 calls a minute from one IP or 120 in all, 503 with no key or when
Sarvam fails). The explorer's text, including the student's equation, is sent
to Sarvam.

## `POST /api/parse-expression`

Parses an equation string and returns an `ExplorerNode` tree suitable for the
keyboard explorer.

```json
{"expression":"2(x + 3) = 12"}
```

The request also accepts `equation`, `text`, or `expression_text`. The response
is the root explorer node directly, with `id`, `type`, `role`, `value`, the
three `spoken_*` fields, and recursive `children`.

Optional `lang` chooses the language of the three `spoken_*` fields: `en-IN`
(default), `hi-IN` or `kn-IN`. Everything else in the tree (ids, types, roles,
values, children) is the same in every language, so the page can swap the text
without moving focus. Any other value is a 400.

```json
{"expression":"2(x + 3) = 12","lang":"hi-IN"}
```
