"""SQL playground page: visitors write their own SELECT and run it on the data."""

import pandas as pd
import streamlit as st

import db
from safe_query import QueryRejected, SafeQueryRunner

MAX_ROWS_SHOWN = 1000
TIME_LIMIT_SECONDS = 5

EXAMPLE_QUERY = """\
-- Average hours slept per study day
SELECT day,
       COUNT(*) AS nights_logged,
       ROUND(AVG(sleep_hours), 2) AS avg_hours_slept
FROM sleep_per_night
GROUP BY day
ORDER BY day;
"""

HOW_IT_IS_KEPT_SAFE = f"""
Your query runs inside limits that **SQLite itself enforces**, not a check of the SQL text:

- **Read-only connection.** The database is opened with `mode=ro`, so SQLite refuses any write.
- **SELECT only.** An *authorizer* callback is asked about every action in the query.
  Only reading tables and calling functions is allowed; `INSERT`, `DROP`, `PRAGMA`,
  `ATTACH` and the rest are refused before the query runs.
- **One statement.** `SELECT 1; DROP TABLE participants` is rejected as a whole.
- **At most {MAX_ROWS_SHOWN:,} rows.** Only the first rows are fetched, so a huge result
  is never built in memory.
- **{TIME_LIMIT_SECONDS}-second limit.** A *progress handler* runs while SQLite works and
  stops the query once time is up.

The code is in `safe_query.py`.
"""

runner = SafeQueryRunner(max_rows=MAX_ROWS_SHOWN, time_limit_seconds=TIME_LIMIT_SECONDS)


def show_intro() -> None:
    st.title("SQL Playground")
    st.caption(
        f"Write your own SELECT and run it on the simulated data. "
        f"Read-only · up to {MAX_ROWS_SHOWN:,} rows · {TIME_LIMIT_SECONDS}-second limit"
    )
    with st.expander("Tables and views (schema.sql)"):
        st.code(db.SCHEMA_PATH.read_text(encoding="utf-8"), language="sql")
    with st.expander("How is this kept safe?"):
        st.markdown(HOW_IT_IS_KEPT_SAFE)


def ask_for_query() -> str | None:
    """Draw the query box. Returns the SQL when Run is pressed, else None."""
    with st.form("query_form"):
        sql = st.text_area("SQL", EXAMPLE_QUERY, height=220)
        run_pressed = st.form_submit_button("Run", type="primary")
    return sql if run_pressed else None


def blobs_as_hex(table: pd.DataFrame) -> pd.DataFrame:
    """BLOB values (e.g. SELECT x'00ff') as text like x'00ff': the table can't show raw bytes."""
    return table.map(lambda value: f"x'{value.hex()}'" if isinstance(value, bytes) else value)


def show_result(sql: str) -> None:
    try:
        result = runner.run(sql)
    except QueryRejected as error:
        st.error(str(error))
        return

    st.caption(f"{len(result.rows):,} rows · {result.seconds:.2f} s")
    if result.has_more_rows:
        st.info(f"The query returned more than {MAX_ROWS_SHOWN:,} rows; only the first are shown.")
    st.dataframe(blobs_as_hex(result.rows), width="stretch", hide_index=True)


def render_page() -> None:
    show_intro()
    sql = ask_for_query()
    if sql is not None:
        show_result(sql)


# Streamlit runs this file from top to bottom on every interaction.
render_page()
