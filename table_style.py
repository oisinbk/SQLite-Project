"""One look for every result table in the app: readable headers and tidy numbers."""

import pandas as pd
import streamlit as st

UNIT_SUFFIXES = {"_ms": " (ms)", "_hours": " (h)", "_h": " (h)", "_percent": " (%)"}


def readable_label(column: str) -> str:
    """'avg_rt_vs_usual_ms' -> 'Avg rt vs usual (ms)'."""
    unit = ""
    for suffix, unit_label in UNIT_SUFFIXES.items():
        if column.endswith(suffix):
            column, unit = column.removesuffix(suffix), unit_label
            break
    return column.replace("_", " ").capitalize() + unit


def number_format(values: pd.Series) -> str:
    """Whole numbers stored as floats (an integer column with NULLs) show without decimals."""
    is_whole = (values.dropna() % 1 == 0).all()
    return "%d" if is_whole else "%.2f"


def show_table(table: pd.DataFrame, **dataframe_options) -> None:
    """st.dataframe with readable column labels and at most 2 decimals."""
    column_config = {
        column: st.column_config.NumberColumn(readable_label(column), format=number_format(table[column]))
        if pd.api.types.is_float_dtype(table[column])
        else st.column_config.Column(readable_label(column))
        for column in table.columns
    }
    st.dataframe(table, hide_index=True, column_config=column_config, **dataframe_options)
