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


def run_action(action, success_msg, *args):
    try:
        if action(*args):
            st.session_state["flash"] = ("success", success_msg)
        else:
            st.session_state["flash"] = ("error", "That row no longer exists.")
    except Exception as err:  
        st.session_state["flash"] = ("error", f"Could not save: {err}")


def save_set(wid, num):
    run_action(
        sql.update_set,
        f"Updated set {num} of workout {wid}.",
        wid,
        num,
        st.session_state[f"reps_{wid}_{num}"],
        st.session_state[f"weight_{wid}_{num}"],
    )


with history_tab:
    if flash := st.session_state.pop("flash", None):
        kind, message = flash
        (st.success if kind == "success" else st.error)(message)

    search = st.text_input("Search exercises", placeholder="e.g. bench, squat, curl")
    rows = sql.get_history(user_id, start_date, end_date, search)

    if not rows:
        st.info("No sets match this user, date range and search.")
    else:
        workouts = len({r["workout_id"] for r in rows})
        st.caption(f"{len(rows)} sets across {workouts} workouts")
        st.dataframe(
            [{**r, "weight": float(r["weight"])} for r in rows],
            hide_index=True,
            use_container_width=True,
            column_config={
                "date": "Date",
                "workout_id": "Workout",
                "set_number": "Set",
                "exercise": "Exercise",
                "muscle": "Muscle",
                "reps": "Reps",
                "weight": st.column_config.NumberColumn("Weight (lb)", format="%.1f"),
                "notes": "Notes",
            },
        )

        st.divider()
        st.subheader("Edit a set")
        choices = {
            f"{r['date']} · workout {r['workout_id']} · set {r['set_number']} · "
            f"{r['exercise']} · {r['reps']} × {float(r['weight']):.1f} lb": r
            for r in rows
        }
        row = choices[st.selectbox("Pick a set", list(choices))]
        wid, num = row["workout_id"], row["set_number"]

        with st.form(f"edit_set_{wid}_{num}"):
            col_reps, col_weight = st.columns(2)
            col_reps.number_input(
                "Reps", min_value=1, max_value=100, value=int(row["reps"]), step=1, key=f"reps_{wid}_{num}"
            )
            col_weight.number_input(
                "Weight (lb)", min_value=0.0, max_value=2000.0, value=float(row["weight"]),
                step=2.5, format="%.1f", key=f"weight_{wid}_{num}",
            )
            col_save, col_delete = st.columns(2)
            col_save.form_submit_button("Save changes", type="primary", on_click=save_set, args=(wid, num))
            col_delete.form_submit_button(
                "Delete this set",
                on_click=run_action,
                args=(sql.delete_set, f"Deleted set {num} of workout {wid}.", wid, num),
            )

        with st.expander(f"Delete the whole workout ({row['date']}, workout {wid})"):
            st.warning("This removes the workout and every set in it.")
            confirm = st.checkbox("Yes, delete this workout", key=f"confirm_delete_{wid}")
            st.button(
                "Delete workout",
                disabled=not confirm,
                on_click=run_action,
                args=(sql.delete_workout, f"Deleted workout {wid}.", wid),
            )

with dashboard_tab:
    pass

with feed_tab:
    pass
