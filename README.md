# Sleep Study: SQLite + Streamlit

**Live app: https://sleep-study-sql.streamlit.app**

![Results page](docs/results.png)

A small research database and web app built to practise SQL and database design.
It models a two-week sleep study: every morning, students log last night's sleep,
rate their sleep quality and mood, and take two short reaction-time tests.

> **The data is simulated.** No real people took part. `generate_data.py` creates
> 1,000 participants over 14 mornings, with effects planted on purpose (e.g. less
> sleep → slower reactions) and realistic mess (skipped days, dropouts, anticipation
> presses under 120 ms), so the analyses can check that they find them again.

## What's in the app

| Page | What it shows |
|---|---|
| Data browser | The raw tables, filtered by participant and day |
| Results | Four analyses, each with its chart, result table and the SQL behind it |
| Participant | One participant's 14 nights: sleep, mood and reaction time |
| SQL playground | Run your own `SELECT` against the data (read-only, limited) |

Example finding, recovered from the simulated data: last night's sleep alone predicts
reaction time better (r = 0.55, about 21 ms slower per hour of sleep debt) than the last 3 nights
summed (r = 0.32).

## SQL and database highlights

- **Schema** ([schema.sql](schema.sql)): composite primary keys, foreign keys with
  `ON DELETE CASCADE` (consent withdrawal), `CHECK` constraints (timestamp format,
  sleep length, day matching the date, value ranges), `STRICT` tables.
- **Analyses** ([queries/](queries)):
  - *Within-person effect*: CTEs and window functions (`AVG() OVER (PARTITION BY ...)`)
    compare each participant to their own average.
  - *Missing-data report*: a recursive CTE builds every expected participant × day,
    and a `LEFT JOIN` finds what's missing.
  - *Rolling sleep debt*: a window frame (`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`)
    and a correlation computed in SQL.
  - *Late sleepers*: conditional aggregation (`FILTER`) into a pivot table.
- **Views and an index**, chosen with `EXPLAIN QUERY PLAN`; findings in
  [queries/performance.md](queries/performance.md).
- **Security**: all user input goes through `?` parameters. The app's connection is
  read-only. The SQL playground is limited by SQLite itself (an authorizer that allows
  only reads, one statement, row, time and size limits).
- **Tests**: 64 pytest tests (constraints, generator, queries) run on every push
  with GitHub Actions.

## Run it locally

Needs [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run python generate_data.py   # optional: the app creates the database on first start
uv run streamlit run app.py
uv run pytest
```

## Files

| File | What it's for |
|---|---|
| `schema.sql` | Tables, constraints, views and index |
| `generate_data.py` | Creates the simulated data in `data/app.db` |
| `db.py` | Connecting to SQLite (read-write and read-only) |
| `queries/` | The analysis SQL, one file per question |
| `app.py` | Page menu; the pages are `browser.py`, `results.py`, `participant.py`, `playground.py` |
| `streamlit_db.py` | The pages' shared, cached database access; generates the database if it's missing |
| `table_style.py` | One look for all result tables: readable column labels, at most 2 decimals |
| `safe_query.py` | The SQL playground's safety limits |
| `tests/` | pytest suite |
