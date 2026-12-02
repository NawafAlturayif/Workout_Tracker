from datetime import date, timedelta

import streamlit as st

import sql

st.set_page_config(page_title="Workout Tracker", page_icon="🏋️", layout="wide")

st.title("Workout Tracker")


try:
    all_users = sql.users()
except Exception as err: 
    st.error(f"Could not load users from MySQL: {err}")
    st.stop()

if not all_users:
    st.warning("No users found. Run `python db/seed.py` to load the sample data.")
    st.stop()

with st.sidebar:
    st.header("Filters")
    user = st.selectbox(
        "User",
        all_users,
        format_func=lambda u: f"{u['display_name']} (@{u['username']})",
    )
    today = date.today()
    date_range = st.date_input(
        "Date range",
        value=(today - timedelta(days=90), today),
        max_value=today,
    )

if len(date_range) != 2:
    st.info("Pick an end date to apply the date range.")
    st.stop()

user_id = user["user_id"]
start_date, end_date = date_range


log_tab, history_tab, dashboard_tab, feed_tab = st.tabs(
    ["Log", "History", "Dashboard", "Activity & feed"]
)

with log_tab:
    pass

with history_tab:
    pass

with dashboard_tab:
    pass

with feed_tab:
    pass
