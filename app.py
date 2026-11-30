"""Streamlit app. Run with:  uv run streamlit run app.py"""

import streamlit as st

import db

st.set_page_config(page_title="SQLite App", layout="wide")


@st.cache_resource  # one shared connection, not a new one on every rerun
def get_conn():
    db.init_db()
    return db.connect()


@st.cache_data(ttl=60)  # cache query results for 60 seconds
def load_products(category: str, max_price: float):
    sql = """
        SELECT name, category, price
        FROM products
        WHERE (? = 'All' OR category = ?) AND price <= ?
        ORDER BY price DESC
        LIMIT 1000
    """
    return db.query(get_conn(), sql, (category, category, max_price))


st.title("Products")

categories = ["All"] + db.query(
    get_conn(), "SELECT DISTINCT category FROM products ORDER BY category"
)["category"].tolist()

col1, col2 = st.columns(2)
category = col1.selectbox("Category", categories)
max_price = col2.slider("Max price", 0.0, 1000.0, 1000.0)

df = load_products(category, max_price)
st.caption(f"{len(df)} rows")
st.dataframe(df, width="stretch", hide_index=True)
st.bar_chart(df, x="name", y="price")
