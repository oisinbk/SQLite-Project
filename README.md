# streamlit-sqlite-app

A Streamlit app backed by a SQLite database.

| File | What it's for |
|---|---|
| `schema.sql` | Your tables, indexes and views (SQL) |
| `db.py` | Connecting to SQLite and running queries |
| `app.py` | The Streamlit web page |
| `data/app.db` | The database file (created by `generate_data.py`, not committed to git; the app only reads it) |

## Run it

Open this folder in VS Code and press **F5** ("Run Streamlit app"), or in the terminal:

```
uv run streamlit run app.py
```

Create or refresh the database from `schema.sql` on its own:

```
uv run python db.py
```

Open `data/app.db` in **DB Browser for SQLite** to look at tables or try SQL by hand.

## Adding packages

```
uv add <package-name>
```
