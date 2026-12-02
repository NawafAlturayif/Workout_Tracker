from datetime import date, timedelta

import pandas as pd
import streamlit as st

import mongo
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

def save_workout(user_id, workout_date, notes, sets, exercise_names):

    bests = sql.best_weights(user_id)
    workout_id = sql.create_workout(user_id, workout_date, sets, notes or None)

    heaviest = {}
    for exercise_id, _, weight in sets:
        heaviest[exercise_id] = max(heaviest.get(exercise_id, 0.0), weight)
    prs = [
        (exercise_id, weight)
        for exercise_id, weight in heaviest.items()
        if exercise_id in bests and weight > float(bests[exercise_id])
    ]

    feed_errors = []
    for exercise_id, weight in prs:
        try:
            mongo.add_feed(user_id, "pr", {"exercise": exercise_names[exercise_id], "weight": weight})
        except Exception as err: 
            feed_errors.append(str(err))
    return workout_id, prs, feed_errors


with log_tab:
    exercise_ids = {e["name"]: e["exercise_id"] for e in sql.exercises()}
    exercise_names = {i: name for name, i in exercise_ids.items()}

    with st.form("log_workout", clear_on_submit=True):
        col_date, col_notes = st.columns([1, 2])
        workout_date = col_date.date_input("Date", value=today, max_value=today)
        notes = col_notes.text_input("Notes", max_chars=255, placeholder="e.g. Push day, felt strong")
        st.caption("Add one row per set. Use the + at the bottom of the table for more rows.")
        edited = st.data_editor(
            pd.DataFrame([{"Exercise": None, "Reps": 8, "Weight (lb)": 0.0}]),
            num_rows="dynamic",
            hide_index=True,
            use_container_width=True,
            column_config={
                "Exercise": st.column_config.SelectboxColumn("Exercise", options=list(exercise_ids), required=True),
                "Reps": st.column_config.NumberColumn("Reps", min_value=1, max_value=100, step=1, required=True),
                "Weight (lb)": st.column_config.NumberColumn(
                    "Weight (lb)", min_value=0.0, max_value=2000.0, step=2.5, format="%.1f"
                ),
            },
        )
        submitted = st.form_submit_button("Save workout", type="primary")

    if submitted:
        sets, skipped = [], 0
        for row in edited.to_dict("records"):
            if pd.isna(row["Exercise"]) or pd.isna(row["Reps"]):
                skipped += 1
                continue
            weight = 0.0 if pd.isna(row["Weight (lb)"]) else round(float(row["Weight (lb)"]), 1)
            sets.append((exercise_ids[row["Exercise"]], int(row["Reps"]), weight))

        if skipped:
            st.warning(f"Ignored {skipped} row(s) missing an exercise or reps.")
        if not sets:
            st.error("Add at least one set with an exercise and reps.")
        else:
            try:
                workout_id, prs, feed_errors = save_workout(user_id, workout_date, notes, sets, exercise_names)
            except Exception as err:
                st.error(f"Could not save the workout: {err}")
            else:
                st.success(f"Saved workout {workout_id} with {len(sets)} sets.")
                for exercise_id, weight in prs:
                    st.info(f"🏆 New PR: {exercise_names[exercise_id]} at {weight:.1f} lb")
                if feed_errors:
                    st.warning(f"Workout saved, but {len(feed_errors)} feed entry(ies) failed: {feed_errors[0]}")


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
    totals = sql.summary(user_id)
    col_workouts, col_sets, col_volume, col_last = st.columns(4)
    col_workouts.metric("Workouts", f"{totals['workouts']:,}")
    col_sets.metric("Sets", f"{totals['sets']:,}")
    col_volume.metric("Total volume (lb)", f"{float(totals['volume']):,.0f}")
    col_last.metric("Last workout", str(totals["last_workout"]) if totals["last_workout"] else "None yet")

    st.subheader("Weekly volume")
    category = st.selectbox("Category", ["All"] + sql.categories())
    weekly = sql.volume_by_week(user_id, None if category == "All" else category)

    if not weekly:
        what = "" if category == "All" else f" for {category}"
        st.info(f"No workout volume{what} to chart yet for this user. Log a workout to see it here.")
    else:
        chart = pd.DataFrame(weekly)
        chart["volume"] = chart["volume"].astype(float)  
        chart["week_start"] = chart["week_start"].astype(str)  
        chart = chart.rename(columns={"week_start": "Week of", "volume": "Volume (lb)", "category": "Category"})
        st.bar_chart(chart, x="Week of", y="Volume (lb)", color="Category")

    col_muscles, col_bests = st.columns(2)

    with col_muscles:
        st.subheader("Volume by muscle group")
        muscles = sql.muscle_group_volume(user_id)
        if not muscles:
            st.info("No muscle group data yet for this user.")
        else:
            split = pd.DataFrame(muscles)
            split["volume"] = split["volume"].astype(float)
            split = split.rename(columns={"muscle": "Muscle", "volume": "Volume (lb)"})
            st.bar_chart(split, x="Muscle", y="Volume (lb)")

    with col_bests:
        st.subheader("Personal bests")
        bests = sql.personal_bests(user_id)
        if not bests:
            st.info("No lifts logged yet, so there are no personal bests.")
        else:
            st.dataframe(
                [{**b, "best_weight": float(b["best_weight"])} for b in bests],
                hide_index=True,
                use_container_width=True,
                column_config={
                    "exercise": "Exercise",
                    "muscle": "Muscle",
                    "best_weight": st.column_config.NumberColumn("Best weight (lb)", format="%.1f"),
                },
            )

    st.subheader("Leaderboard")
    st.caption("All users, ranked by total volume lifted (reps × weight).")
    board = sql.leaderboard()
    if not board:
        st.info("Nobody has logged a workout yet, so there is no leaderboard.")
    else:
        st.dataframe(
            [
                {
                    "rank": rank,
                    "user": row["display_name"] + (" (you)" if row["username"] == user["username"] else ""),
                    "workouts": row["workouts"],
                    "volume": float(row["volume"]),
                }
                for rank, row in enumerate(board, start=1)
            ],
            hide_index=True,
            use_container_width=True,
            column_config={
                "rank": "Rank",
                "user": "User",
                "workouts": "Workouts",
                "volume": st.column_config.NumberColumn("Total volume (lb)", format="%.0f"),
            },
        )

ACTIVITY_TYPES = ["run", "ride", "swim", "climb"]

with feed_tab:
    st.subheader("Log an activity")
    activity_type = st.selectbox("Activity type", ACTIVITY_TYPES, format_func=str.capitalize)

    with st.form("log_activity", clear_on_submit=True):
        col_date, col_duration = st.columns(2)
        activity_date = col_date.date_input("Date", value=today, max_value=today, key=f"{activity_type}_date")
        duration = col_duration.number_input(
            "Duration (min)", min_value=1, max_value=1440, value=30, step=5, key=f"{activity_type}_duration"
        )

        details = {}
        if activity_type in ("run", "ride"):
            details["distanceMi"] = st.number_input(
                "Distance (mi)", min_value=0.0, max_value=500.0, step=0.5, format="%.1f", key=f"{activity_type}_distance"
            )
        elif activity_type == "swim":
            details["laps"] = st.number_input("Laps", min_value=0, max_value=500, step=1, key="swim_laps")
        elif activity_type == "climb":
            details["routes"] = st.number_input("Routes climbed", min_value=0, max_value=100, step=1, key="climb_routes")
            details["hardestGrade"] = st.text_input("Hardest grade", max_chars=10, placeholder="e.g. V4 or 5.10a", key="climb_grade").strip()

        submitted = st.form_submit_button("Log activity", type="primary")

    if submitted:
        details = {k: v for k, v in details.items() if v} 
        try:
        
            if not sql.user_exists(user_id):
                st.error("That user doesn't exist in MySQL, so the activity was not logged.")
            else:
                mongo.log_activity(user_id, activity_type, activity_date, int(duration), details)
                st.success(f"Logged a {int(duration)}-minute {activity_type} on {activity_date}.")
        except Exception as err:
            st.error(f"Could not log the activity: {err}")

    st.divider()

    ACTIVITY_ICONS = {"run": "🏃", "ride": "🚴", "swim": "🏊", "climb": "🧗"}

    def describe_details(details):
        
        parts = []
        if "distanceMi" in details:
            parts.append(f"{details['distanceMi']:.1f} mi")
        if "laps" in details:
            parts.append(f"{details['laps']} laps")
        if "routes" in details:
            parts.append(f"{details['routes']} routes")
        if "hardestGrade" in details:
            parts.append(f"hardest {details['hardestGrade']}")
        return ", ".join(parts)

    def describe_feed_entry(entry):
        
        payload = entry.get("payload", {})
        if entry["kind"] == "pr":
            return "🏆", f"New PR: {payload.get('exercise', '?')} at {payload.get('weight', 0):.1f} lb"
        if entry["kind"] == "streak":
            return "🔥", f"{payload.get('weeks', '?')}-week training streak"
        kind = payload.get("type", "activity")
        return ACTIVITY_ICONS.get(kind, "🏅"), f"{kind.capitalize()}, {payload.get('durationMin', '?')} min"

    try:
        st.subheader("Activity summary")
        totals = mongo.totals_by_type(user_id)
        weekly = mongo.weekly_minutes(user_id)
        if not totals:
            st.info("No activities logged yet for this user. Log one above to see charts here.")
        else:
            col_types, col_weeks = st.columns(2)
            with col_types:
                st.caption("Total minutes by activity type")
                by_type = pd.DataFrame(totals).rename(
                    columns={"type": "Type", "minutes": "Minutes", "sessions": "Sessions"}
                )
                by_type["Type"] = by_type["Type"].str.capitalize()
                st.bar_chart(by_type, x="Type", y="Minutes")
                st.dataframe(by_type[["Type", "Sessions", "Minutes"]], hide_index=True, use_container_width=True)
            with col_weeks:
                st.caption("Activity minutes per week")
                by_week = pd.DataFrame(weekly).rename(columns={"week_start": "Week of", "minutes": "Minutes"})
                by_week["Week of"] = by_week["Week of"].dt.strftime("%Y-%m-%d")
                st.bar_chart(by_week, x="Week of", y="Minutes")

        st.subheader("Recent activities")
        recent_limit = st.slider("How many to show", min_value=5, max_value=50, value=10, step=5, key="recent_limit")
        recent = mongo.recent_activities(user_id, limit=recent_limit)
        if not recent:
            st.info("No activities to list yet.")
        else:
            st.dataframe(
                [
                    {
                        "date": a["date"].date(),
                        "type": a["type"].capitalize(),
                        "minutes": a["durationMin"],
                        "details": describe_details(a.get("details", {})),
                    }
                    for a in recent
                ],
                hide_index=True,
                use_container_width=True,
                column_config={"date": "Date", "type": "Type", "minutes": "Minutes", "details": "Details"},
            )

        st.subheader("Feed")
        feed_kind = st.selectbox(
            "Show", ["All", "PRs", "Streaks", "Activities"], key="feed_kind"
        )
        kind_filter = {"PRs": "pr", "Streaks": "streak", "Activities": "activity"}.get(feed_kind)
        entries = [e for e in mongo.feed(user_id, limit=50) if kind_filter in (None, e["kind"])]
        if not entries:
            st.info("Nothing in the feed yet." if kind_filter is None else f"No {feed_kind} in the latest feed entries.")
        else:
            for entry in entries[:20]:
                icon, headline = describe_feed_entry(entry)
                st.markdown(f"{icon} **{headline}**")
                st.caption(f"{entry['createdAt']:%Y-%m-%d %H:%M} UTC")
    except Exception as err:
        st.error(f"Could not load activity data from MongoDB: {err}")
