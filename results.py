"""Results page: the four analysis queries in queries/, each with a chart and its SQL."""

from abc import ABC, abstractmethod

import altair as alt
import pandas as pd
import streamlit as st

from table_style import show_table
from streamlit_db import read_query_file, run_query_file

BAR_COLOR = "#257de0"
# Logged / skipped / dropped out are separate categories, so they get distinct hues.
STATUS_COLORS = ["#257de0", "#f47230", "#00b894"]


def bedtime_colors() -> list[str]:
    """Bedtime groups are ordered (earlier -> later), so they get one hue, faint -> strong.
    "Strong" is dark on a light background and bright on a dark one."""
    if st.context.theme.type == "dark":
        return ["#1b64be", "#338ced", "#6aabf1", "#b6d5f8"]
    return ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]


def strip_order_prefix(label: str) -> str:
    """'1) over 2 h less than usual' -> 'over 2 h less than usual'."""
    return label.split(") ", 1)[-1]


class Analysis(ABC):
    """One finding on the page: a question, answered by one query from queries/.

    Every analysis is shown the same way: the question as a header, then its own
    findings (text, chart, numbers), then the result table and the SQL.
    To add an analysis: write a subclass, then add it to ANALYSES below.
    """

    query_name: str  # file name in queries/, without .sql
    question: str  # shown as the header

    def show(self) -> None:
        result = run_query_file(self.query_name)
        st.header(self.question)
        self.show_findings(result)
        self.show_details(result)

    @abstractmethod
    def show_findings(self, result: pd.DataFrame) -> None:
        """The answer, with a chart or numbers, for this query's result."""

    def show_details(self, result: pd.DataFrame) -> None:
        with st.expander("Result table"):
            show_table(result)
        with st.expander("SQL"):
            st.code(read_query_file(self.query_name), language="sql")


class WithinPersonSleepVsReactionTime(Analysis):
    query_name = "within_person_sleep_vs_reaction_time"
    question = "Are people slower after less sleep than their own usual?"
    # One x-axis label per result row, in the order the query returns them.
    short_labels = ["2+ h less", "1-2 h less", "usual (±1 h)", "1-2 h more", "2+ h more"]

    def show_findings(self, result: pd.DataFrame) -> None:
        much_less_sleep = result.iloc[0]  # first row: over 2 h less than usual
        st.markdown(
            f"After a night over 2 hours shorter than their own usual, the same person "
            f"reacts **{much_less_sleep['avg_rt_vs_usual_ms']:.0f} ms slower** than their own "
            "average. Comparing each person to themselves removes individual differences "
            "(some people are just faster, or just sleep less)."
        )
        st.altair_chart(self.build_chart(result), width="stretch")

    def build_chart(self, result: pd.DataFrame) -> alt.Chart:
        chart_data = result.assign(night=self.short_labels)
        return (
            alt.Chart(chart_data)
            .mark_bar(color=BAR_COLOR, cornerRadiusEnd=4, size=48)
            .encode(
                x=alt.X(
                    "night:N",
                    sort=None,
                    title="Last night's sleep vs the person's usual",
                    axis=alt.Axis(labelAngle=0),
                ),
                y=alt.Y("avg_rt_vs_usual_ms:Q", title="Reaction time vs own average (ms)"),
                tooltip=[
                    alt.Tooltip("night:N", title="Night"),
                    alt.Tooltip("mornings:Q", title="Mornings", format=","),
                    alt.Tooltip("avg_sleep_vs_usual_hours:Q", title="Sleep vs usual (h)"),
                    alt.Tooltip("avg_rt_vs_usual_ms:Q", title="RT vs own average (ms)"),
                ],
            )
            .properties(height=320)
        )


class RollingSleepDebtVsReactionTime(Analysis):
    query_name = "rolling_sleep_debt_vs_reaction_time"
    question = "Does sleep debt from the last 3 nights matter more than last night alone?"

    def show_findings(self, result: pd.DataFrame) -> None:
        last_night, last_three_nights = result.iloc[0], result.iloc[1]
        st.markdown(
            "Last night matters most. A hypothesis the data rejected: adding up the "
            "last 3 nights predicts reaction time *worse* than last night on its own."
        )
        tiles = st.columns(2)
        self.show_predictor_tile(tiles[0], "Last night only", last_night)
        self.show_predictor_tile(tiles[1], "Last 3 nights summed", last_three_nights)
        st.caption(
            "Correlation with reaction time (from -1 to 1; 0 = no relationship). "
            f"Both use the same {int(last_night['mornings']):,} mornings "
            "that had all 3 previous nights logged."
        )

    @staticmethod
    def show_predictor_tile(tile, label: str, predictor: pd.Series) -> None:
        tile.metric(
            label,
            f"{predictor['correlation_with_rt']:.2f}",
            help=f"{predictor['rt_ms_per_hour_of_debt']:.0f} ms slower per hour of sleep debt",
        )


class LateSleepersSleepQuality(Analysis):
    query_name = "late_sleepers_sleep_quality"
    question = "Do late sleepers rate their sleep worse, even at the same length?"
    # Result column -> legend label, from earliest to latest bedtime.
    bedtime_labels = {
        "before_midnight": "Before midnight",
        "midnight_to_1am": "00:00-01:00",
        "one_to_2am": "01:00-02:00",
        "after_2am": "After 02:00",
    }

    def show_findings(self, result: pd.DataFrame) -> None:
        st.markdown(
            "Within every sleep-length band, the later people fell asleep, "
            "the lower they rated their sleep quality."
        )
        st.altair_chart(self.build_chart(result), width="stretch")

    def build_chart(self, result: pd.DataFrame) -> alt.Chart:
        # Wide (one column per bedtime) -> long (one row per sleep length and bedtime),
        # the shape Altair needs to draw one line per bedtime.
        long_table = (
            result.assign(sleep_length=result["sleep_duration_group"].map(strip_order_prefix))
            .melt(
                id_vars=["sleep_length"],
                value_vars=list(self.bedtime_labels),
                var_name="bedtime",
                value_name="avg_quality",
            )
            .assign(bedtime=lambda frame: frame["bedtime"].map(self.bedtime_labels))
        )
        sleep_length_order = [
            strip_order_prefix(group) for group in result["sleep_duration_group"]
        ]
        bedtime_order = list(self.bedtime_labels.values())
        return (
            alt.Chart(long_table)
            .mark_line(point=alt.OverlayMarkDef(size=64, filled=True), strokeWidth=2)
            .encode(
                x=alt.X(
                    "sleep_length:N",
                    sort=sleep_length_order,
                    title="Hours slept",
                    axis=alt.Axis(labelAngle=0),
                ),
                y=alt.Y("avg_quality:Q", title="Average sleep quality (1-10)"),
                color=alt.Color(
                    "bedtime:N",
                    title="Fell asleep",
                    sort=bedtime_order,
                    scale=alt.Scale(domain=bedtime_order, range=bedtime_colors()),
                ),
                tooltip=[
                    alt.Tooltip("sleep_length:N", title="Hours slept"),
                    alt.Tooltip("bedtime:N", title="Fell asleep"),
                    alt.Tooltip("avg_quality:Q", title="Avg quality", format=".2f"),
                ],
            )
            .properties(height=360)
        )


class MissingDataReport(Analysis):
    query_name = "missing_data_report"
    question = "How complete is the data?"
    # Result column -> legend label, in stacking order (bottom to top).
    status_labels = {
        "logged": "Logged",
        "skipped": "Skipped (came back later)",
        "dropped_out": "Dropped out",
    }

    def show_findings(self, result: pd.DataFrame) -> None:
        # The last day is left out: on day 14 every missing morning counts as a dropout.
        first_day, day_before_last = result.iloc[0], result.iloc[-2]
        st.markdown(
            f"**{first_day['logged_percent']:.0f}% of participants logged on day 1, "
            f"{day_before_last['logged_percent']:.0f}% on day {int(day_before_last['day'])}.** "
            "About 10% of mornings are one-off skips; dropouts build up slowly over the two weeks."
        )
        st.altair_chart(self.build_chart(result), width="stretch")
        st.caption(
            "Day 14 has no later day to come back on, so every missing morning that day "
            "counts as a dropout."
        )

    def build_chart(self, result: pd.DataFrame) -> alt.Chart:
        status_order = list(self.status_labels.values())
        long_table = result.melt(
            id_vars=["day"],
            value_vars=list(self.status_labels),
            var_name="status",
            value_name="participants",
        )
        long_table["status"] = long_table["status"].map(self.status_labels)
        long_table["stack_order"] = long_table["status"].map(status_order.index)
        return (
            alt.Chart(long_table)
            .mark_bar(size=28, stroke="white", strokeWidth=1)
            .encode(
                x=alt.X("day:O", title="Study day", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("participants:Q", title="Participants"),
                color=alt.Color(
                    "status:N",
                    title=None,
                    sort=status_order,
                    scale=alt.Scale(domain=status_order, range=STATUS_COLORS),
                    legend=alt.Legend(orient="top"),
                ),
                order=alt.Order("stack_order:Q"),
                tooltip=[
                    alt.Tooltip("day:O", title="Day"),
                    alt.Tooltip("status:N", title="Status"),
                    alt.Tooltip("participants:Q", title="Participants", format=","),
                ],
            )
            .properties(height=320)
        )


# The analyses, in the order they appear on the page.
ANALYSES = [
    WithinPersonSleepVsReactionTime(),
    RollingSleepDebtVsReactionTime(),
    LateSleepersSleepQuality(),
    MissingDataReport(),
]


def render_page() -> None:
    st.title("Results")
    st.caption(
        "Simulated data. Each finding below is one SQL query from the `queries/` folder, "
        "run live against the database."
    )
    for analysis in ANALYSES:
        analysis.show()


# Streamlit runs this file from top to bottom on every interaction.
render_page()
