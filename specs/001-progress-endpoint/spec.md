# Spec 001: `GET /progress`

Status: draft

## Why

Candidates practise several rounds but can't see whether they're improving or
where they're weak. The `/report` slash command answers this for Claude Code
users only. `GET /progress` gives the same answer through the API, so the
`/docs` page (our "UI") can show it.

## What it returns

`200 OK` with JSON (a Pydantic v2 model, `ProgressResponse`):

| Field | Type | Meaning |
|---|---|---|
| `rounds_practised` | int | Number of saved results |
| `average_total` | float \| null | Mean `total`, rounded to 1 decimal; `null` when there are no results |
| `max` | int | Maximum total per result (20 with the current rubric) |
| `weakest_category` | string \| null | Category with the lowest mean score; `null` when there are no results |
| `category_averages` | list of `{name, average}` | Mean score (0-5) per category, one entry per category |
| `focus_next` | string \| null | One sentence on what to practise next; `null` when there are no results |

## Acceptance criteria

1. With no results (`[]`), it returns `200` with `rounds_practised: 0`, the
   nullable fields `null`, and `category_averages: []`. It does not return an
   error.
2. With results, `rounds_practised` equals the number of entries in
   `data/results.json`.
3. `average_total` is the mean of each entry's `total`, rounded to 1 decimal.
4. `category_averages` groups scores by category `name`. `weakest_category` is
   the lowest average. On a tie, the first by rubric order wins.
5. `focus_next` is derived from the weakest category's saved `feedback`
   and is deterministic. It makes no LLM call.
6. The endpoint is read-only. Calling it never changes `data/results.json`.
7. A missing `data/results.json` is treated the same as an empty one.
8. Tests in `tests/` cover the empty case, a single result, multiple results, and a
   tie for weakest category. Use a temp data dir, not the real `data/`.

## What it reads

- `data/results.json`, a list of scored results. Each entry is expected to have
  `total` and a `categories` list of `{name, score, max, feedback}`, matching
  `ScoreResponse` in `app/models.py`.
- All disk access goes through `app/data.py`, for example a new `load_results()`
  next to `save_result()`. Don't open the file from `main.py`.
- It does not read `data/rubric.md` or `data/questions.json`. Category names come
  from the saved results.

## Prerequisite

`POST /score` is currently a stub: it returns a placeholder and doesn't call
`save_result`. Until scoring saves real results, `/progress` will only ever hit
the empty case in practice. The saved record shape (`total`, `categories`)
should be fixed in the scoring work before this is built. Entries missing those
fields are skipped, not fatal.

## Out of scope

- Per-round or per-question breakdowns, and trends over time.
- Filtering by date or round, pagination, or multiple users and auth.
- Changing how results are saved, or what `POST /score` returns.
- Any LLM call, including for `focus_next`.
- Deleting or resetting results.
- Charts or a front end beyond the `/docs` page.
