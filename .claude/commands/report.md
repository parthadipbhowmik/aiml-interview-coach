---
description: Summarise practice progress from data/results.json
allowed-tools: Read
---

Read `data/results.json` and give a short progress report.

Each entry is a scored round. Expect a `total` (out of `max`, normally 20) and a
`categories` list of `{name, score, max, feedback}`, as in `ScoreResponse` in
`app/models.py`. It may also carry `round` and `question_id`. If an entry is
shaped differently, use whatever fields it has and say what you had to skip.

## Cases

- If the file is missing, empty, or `[]`, reply only: "No results yet. Practise
  a round first, then run /report again." Do not invent numbers.

## Otherwise report

1. **Rounds practised:** the number of entries.
2. **Average total:** the mean of `total`, shown as `x.x/20` and rounded to one
   decimal place.
3. **Weakest category:** average each category's `score` by `name` across all
   entries, and name the lowest, with its average out of 5. On a tie, name all
   tied categories.
4. **Focus next:** one concrete thing to work on, grounded in the weakest
   category and the `feedback` text from its lowest-scoring entries. Say it
   in one or two sentences, and give one focus, not a list.

Keep the whole report under 10 lines. Calculate from the file contents, and
don't estimate.
