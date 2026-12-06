"""Sleep study app. Run with:  uv run streamlit run app.py"""

import streamlit as st

st.set_page_config(page_title="Sleep Study", layout="wide")

st.navigation(
    [
        st.Page("browser.py", title="Data browser", default=True),
        st.Page("results.py", title="Results"),
        st.Page("participant.py", title="Participant"),
        st.Page("playground.py", title="SQL playground"),
    ]
).run()
