"""Participant page: one participant's 14 nights (sleep, mood, reaction time),
from two parameterized queries in queries/."""

from dataclasses import dataclass

import altair as alt
import pandas as pd
import streamlit as st

from table_style import show_table
from streamlit_db import read_query_file, run_query

BAR_COLOR = "#257de0"  # same blue as the bars on the Results page
STUDY_NIGHTS = 14
FIRST_EXAM_DAY = 8
NIGHTS_QUERY = "participant_nights"
SUMMARY_QUERY = "participant_summary"


@dataclass(frozen=True)
class NightlyMeasure:
    """One column of the nights query, drawn as its own bar chart."""

    column: str
    title: str
    axis_title: str
    value_format: str  # for the tooltip, e.g. ".2f"
    y_domain: tuple[int, int] | None = None  # fixed y-axis range, None = fit the data


# To add a chart, add a column to participant_nights.sql and an entry here.
MEASURES = [
    NightlyMeasure("hours_slept", "Hours slept", "Hours", ".2f"),
    NightlyMeasure("sleep_quality", "Sleep quality", "Rating (1-10)", "d", y_domain=(0, 10)),
    NightlyMeasure("mood", "Mood", "Rating (1-10)", "d", y_domain=(0, 10)),
    NightlyMeasure("avg_rt_ms", "Reaction time (physical)", "Average ms", ".0f"),
]


def load_nights(participant_id: int) -> pd.DataFrame:
    """One row per study day, NULLs on skipped days."""
    return run_query(read_query_file(NIGHTS_QUERY), (participant_id,))


def load_summary(participant_id: int) -> pd.Series:
    """The participant's single summary row."""
    return run_query(read_query_file(SUMMARY_QUERY), (participant_id,)).iloc[0]


def format_average(value: float, value_format: str, unit: str = "") -> str:
    """A dash instead of 'nan' when there was nothing to average."""
    return "–" if pd.isna(value) else f"{value:{value_format}}{unit}"


def choose_participant() -> int | None:
    """Draw the sidebar picker and return the chosen id (None if there are no participants)."""
    participant_ids = run_query("SELECT id FROM participants ORDER BY id")["id"].tolist()
    with st.sidebar:
        return st.selectbox("Participant", participant_ids)


def show_summary(summary: pd.Series) -> None:
    st.caption(f"Age {summary['age']} · Sex {summary['sex']}")
    tiles = st.columns(5)
    tiles[0].metric("Nights logged", f"{summary['nights_logged']} / {STUDY_NIGHTS}")
    tiles[1].metric("Average sleep", format_average(summary["avg_hours_slept"], ".2f", " h"))
    tiles[2].metric("Average sleep quality", format_average(summary["avg_sleep_quality"], ".1f"))
    tiles[3].metric("Average mood", format_average(summary["avg_mood"], ".1f"))
    tiles[4].metric("Average reaction time", format_average(summary["avg_rt_ms"], ".0f", " ms"))


def build_measure_chart(nights: pd.DataFrame, measure: NightlyMeasure) -> alt.Chart:
    y_scale = alt.Scale(domain=measure.y_domain) if measure.y_domain else alt.Undefined
    return (
        alt.Chart(nights)
        .mark_bar(color=BAR_COLOR, cornerRadiusEnd=4, size=20)
        .encode(
            # Every day has a row (NULL when skipped), so a skipped night is an empty slot.
            x=alt.X("day:O", title="Study day", axis=alt.Axis(labelAngle=0)),
            y=alt.Y(f"{measure.column}:Q", title=measure.axis_title, scale=y_scale),
            tooltip=[
                alt.Tooltip("day:O", title="Day"),
                alt.Tooltip("morning:N", title="Morning"),
                alt.Tooltip(f"{measure.column}:Q", title=measure.title, format=measure.value_format),
            ],
        )
        .properties(title=measure.title, height=220)
    )


def show_night_charts(nights: pd.DataFrame) -> None:
    """The measures as a grid of bar charts, two per row."""
    st.caption(f"Empty slots are mornings the participant skipped. Exams start on day {FIRST_EXAM_DAY}.")
    chart_columns = st.columns(2)
    for index, measure in enumerate(MEASURES):
        with chart_columns[index % 2]:
            st.altair_chart(build_measure_chart(nights, measure), width="stretch")


def show_details(nights: pd.DataFrame, participant_id: int) -> None:
    with st.expander("Result table"):
        show_table(nights)
    with st.expander("SQL"):
        st.caption(
            f"Each `?1` is filled in with participant id {participant_id} by SQLite itself "
            "(a parameter, never pasted into the SQL text)."
        )
        st.code(read_query_file(SUMMARY_QUERY), language="sql")
        st.code(read_query_file(NIGHTS_QUERY), language="sql")


def render_page() -> None:
    st.title("Participant")
    participant_id = choose_participant()
    if participant_id is None:
        st.warning("The database is empty. Run `uv run python generate_data.py` first.")
        st.stop()

    summary = load_summary(participant_id)
    st.header(f"Participant {participant_id}")
    show_summary(summary)
    nights = load_nights(participant_id)
    if summary["nights_logged"] == 0:
        st.info("This participant never logged a morning.")
    else:
        show_night_charts(nights)
    show_details(nights, participant_id)


# Streamlit runs this file from top to bottom on every interaction.
render_page()
