# Tasks: `GET /progress` (spec 001)

Each task is one commit: build it, run it, test it (`pytest -q`), then commit.
Tasks run in order, but each can be reviewed and tested on its own. Criteria
numbers refer to `spec.md`.

## T0. Prerequisite: settle the saved result shape
Not part of this spec's code, but T1-T5 depend on it. `POST /score` must call
`save_result` with a record containing `total` and `categories`
(`{name, score, max, feedback}`). Track it in the scoring work.
- **Done when:** one real saved entry in `data/results.json` matches the shape.
- **Needed for:** a real (non-empty) manual check at the end. T1-T5 are tested
  with fixtures, so they don't block on it.

## T1. `load_results()` in `app/data.py`
Add `load_results() -> list[dict]`. It returns `[]` if the file is missing or
empty. It never writes.
- **Test:** missing file, `[]`, and a file with two entries (temp data dir).
- **Covers:** criteria 6, 7.

## T2. `ProgressResponse` model in `app/models.py`
Add `ProgressResponse` and a small `CategoryAverage` model with the fields in
the spec. Nullable fields are `float | None` / `str | None`. No logic.
- **Test:** the model builds with the empty-case values and with a full example.
- **Covers:** the response shape.

## T3. Summary maths: `summarise_progress(results)` in `app/progress.py`
A pure function from `list[dict]` to `ProgressResponse`. It has no file or
FastAPI access. It computes the count, mean total (1 decimal), per-category
averages, and weakest category (tie goes to first in order seen). It skips
entries missing `total` or `categories`. Leave `focus_next` as `None` for now.
- **Test:** empty, one result, several results, a tie, and a malformed entry.
- **Covers:** criteria 1-4.

## T4. `focus_next` text
Extend `summarise_progress` so `focus_next` is one sentence built from the
weakest category's saved `feedback` (the lowest-scoring entry's text). It is
deterministic and makes no LLM call. `None` when there are no results.
- **Test:** same input gives same output, and the text names the weakest category.
- **Covers:** criterion 5.

## T5. Route `GET /progress` in `app/main.py`
Wire `data.load_results()` into `summarise_progress` and return it, with
`response_model=ProgressResponse`. The route stays a few lines.
- **Test:** with `TestClient`, empty returns `200` and the empty shape, and a
  seeded results file returns the expected summary. Calling it twice leaves
  `results.json` byte-identical.
- **Covers:** criteria 1, 2, 6, 8.

## T6. Check it in the real app
Run `uvicorn app.main:app --reload`, open `/docs`, and call `/progress`. Check
the empty case now. If T0 is done, also check a real result.
- **Done when:** both outputs match the spec. No code change expected.
