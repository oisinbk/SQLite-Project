"""Database access shared by the app's pages, cached by Streamlit.
The app only reads: generate_data.py is the one script that writes. On a fresh
server (e.g. the hosted app) the database doesn't exist yet, so it is generated once."""

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

import db
import generate_data

QUERIES_DIR = Path(__file__).parent / "queries"


@st.cache_resource  # one shared connection, not a new one on every rerun
def get_connection() -> sqlite3.Connection:
    if not db.DB_PATH.exists():
        generate_data.main()
    return db.connect_read_only()


@st.cache_data  # the same SQL with the same params is run only once
def run_query(sql: str, params: tuple = ()) -> pd.DataFrame:
    return db.query(get_connection(), sql, params)


def read_query_file(name: str) -> str:
    """The SQL text of queries/<name>.sql."""
    return (QUERIES_DIR / f"{name}.sql").read_text(encoding="utf-8")


def run_query_file(name: str) -> pd.DataFrame:
    """Run queries/<name>.sql and return its result."""
    return run_query(read_query_file(name))
