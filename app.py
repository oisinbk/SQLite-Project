"""Streamlit app. Run with:  uv run streamlit run app.py"""

import streamlit as st

import db

st.set_page_config(page_title="SQLite App", layout="wide")


@st.cache_resource  # one shared connection, not a new one on every rerun
def get_conn():
    db.init_db()
    return db.connect()


conn = get_conn()

st.title("SQLite App")
