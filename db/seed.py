"Seed MySQL and MongoDB with realistic data for the workout tracker."

import argparse
import random
import sys
from collections import Counter, defaultdict, namedtuple
from datetime import date, datetime, time, timedelta
from pathlib import Path

from faker import Faker

SEED = 42
NUM_USERS = 8
WEEKS = 12  
PROGRESS_PER_WEEK = 0.015  
SKIP_CHANCE = 0.10  


MUSCLES = [
    "chest", "back", "shoulders", "biceps", "triceps",
    "quads", "hamstrings", "glutes", "calves", "core",
]


Exercise = namedtuple("Exercise", "name equipment muscle start_lb rep_lo rep_hi")
EXERCISES = [
    Exercise("Barbell Bench Press", "barbell", "chest", 135, 5, 8),
    Exercise("Incline Dumbbell Press", "dumbbell", "chest", 50, 8, 12),
    Exercise("Machine Chest Press", "machine", "chest", 100, 8, 12),
    Exercise("Cable Fly", "cable", "chest", 30, 10, 15),
    Exercise("Push-Up", "bodyweight", "chest", 0, 10, 25),
    Exercise("Deadlift", "barbell", "back", 185, 3, 6),
    Exercise("Barbell Row", "barbell", "back", 115, 6, 10),
    Exercise("Lat Pulldown", "cable", "back", 100, 8, 12),
    Exercise("Seated Cable Row", "cable", "back", 90, 8, 12),
    Exercise("Pull-Up", "bodyweight", "back", 0, 5, 12),
    Exercise("Overhead Press", "barbell", "shoulders", 85, 5, 8),
    Exercise("Machine Shoulder Press", "machine", "shoulders", 70, 8, 12),
    Exercise("Dumbbell Lateral Raise", "dumbbell", "shoulders", 15, 10, 15),
    Exercise("Face Pull", "cable", "shoulders", 40, 12, 15),
    Exercise("Barbell Curl", "barbell", "biceps", 65, 8, 12),
    Exercise("Dumbbell Hammer Curl", "dumbbell", "biceps", 25, 8, 12),
    Exercise("Cable Curl", "cable", "biceps", 40, 10, 15),
    Exercise("Cable Triceps Pushdown", "cable", "triceps", 50, 10, 15),
    Exercise("Skull Crusher", "barbell", "triceps", 55, 8, 12),
    Exercise("Bench Dip", "bodyweight", "triceps", 0, 10, 20),
    Exercise("Barbell Back Squat", "barbell", "quads", 155, 5, 8),
    Exercise("Leg Press", "machine", "quads", 270, 8, 12),
    Exercise("Leg Extension", "machine", "quads", 80, 10, 15),
    Exercise("Bulgarian Split Squat", "dumbbell", "quads", 35, 8, 12),
    Exercise("Romanian Deadlift", "barbell", "hamstrings", 135, 6, 10),
    Exercise("Lying Leg Curl", "machine", "hamstrings", 70, 8, 12),
    Exercise("Barbell Hip Thrust", "barbell", "glutes", 155, 8, 12),
    Exercise("Cable Pull-Through", "cable", "glutes", 50, 10, 15),
    Exercise("Standing Calf Raise", "machine", "calves", 120, 10, 15),
    Exercise("Seated Calf Raise", "machine", "calves", 70, 12, 20),
    Exercise("Cable Crunch", "cable", "core", 60, 10, 15),
    Exercise("Hanging Leg Raise", "bodyweight", "core", 0, 8, 15),
]

SPLITS = {
    "push_pull_legs": [
        ("Push", ["chest", "shoulders", "triceps"]),
        ("Pull", ["back", "biceps"]),
        ("Legs", ["quads", "hamstrings", "glutes", "calves"]),
    ],
    "upper_lower": [
        ("Upper", ["chest", "back", "shoulders", "biceps", "triceps"]),
        ("Lower", ["quads", "hamstrings", "glutes", "calves", "core"]),
    ],
    "full_body": [
        ("Full Body", ["chest", "back", "quads", "shoulders", "core"]),
    ],
    "body_part": [
        ("Chest", ["chest", "triceps"]),
        ("Back", ["back", "biceps"]),
        ("Shoulders", ["shoulders", "core"]),
        ("Legs", ["quads", "hamstrings", "glutes", "calves"]),
        ("Arms", ["biceps", "triceps"]),
    ],
}

SPLIT_DAYS_PER_WEEK = {
    "push_pull_legs": [3, 5, 6],
    "upper_lower": [4],
    "full_body": [3],
    "body_part": [5],
}
SCHEDULES = {
    3: [0, 2, 4],
    4: [0, 1, 3, 4],
    5: [0, 1, 2, 4, 5],
    6: [0, 1, 2, 3, 4, 5],
}

LEVELS = [0.6, 0.8, 1.0, 1.2, 1.4] 
NOTES = [
    "Felt strong", "Short on sleep", "Went for a PR", "Kept it light",
    "Crowded gym", "Great pump", "Rushed, only had 45 min", "Good session",
]


ACTIVITY_DURATIONS = {"run": (20, 60), "ride": (30, 120), "swim": (20, 60), "climb": (45, 120)}
ACTIVITY_WEIGHTS = {"run": 4, "ride": 3, "swim": 2, "climb": 2}

STREAK_MILESTONES = (4, 8, 12)  
STREAK_MIN_WORKOUTS = 2  





def monday_on_or_before(d):
    return d - timedelta(days=d.weekday())


def working_weight(ex, level, week):
    """Weight for an exercise in a given week, rounded to the nearest 2.5 lb."""
    if ex.equipment == "bodyweight":
        return 0.0
    raw = ex.start_lb * level * (1 + PROGRESS_PER_WEEK * week)
    return round(round(raw / 2.5) * 2.5, 1)


def at_time(day, rng, hour_lo, hour_hi):
    return datetime.combine(day, time(rng.randint(hour_lo, hour_hi), rng.randint(0, 59)))


def make_users(rng, fake):
    """User rows plus a training profile for each. user_id is 1..NUM_USERS."""
    users, used = [], {"demo"}
    for i in range(NUM_USERS):
        if i == 0:
            username, display = "demo", "Demo Lifter"
            profile = {"split": "push_pull_legs", "days": 5, "level": 1.0}
        else:
            username = fake.user_name()[:30]
            while username in used:
                username = f"{fake.user_name()[:25]}{rng.randint(1, 99)}"
            display = fake.name()
            split = list(SPLITS)[i % len(SPLITS)]
            profile = {
                "split": split,
                "days": rng.choice(SPLIT_DAYS_PER_WEEK[split]),
                "level": rng.choice(LEVELS),
            }
        used.add(username)
        users.append({"user_id": i + 1, "username": username, "display_name": display, **profile})
    return users


def make_workouts(rng, user, today, first_workout_id):
    """A user's workouts over the last WEEKS weeks, with progressive overload."""
    by_muscle = defaultdict(list)
    for exercise_id, ex in enumerate(EXERCISES, start=1):
        by_muscle[ex.muscle].append((exercise_id, ex))
    favorites = {m: rng.sample(by_muscle[m], k=min(2, len(by_muscle[m]))) for m in MUSCLES}

    rotation = SPLITS[user["split"]]
    schedule = SCHEDULES[user["days"]]
    start = monday_on_or_before(today) - timedelta(weeks=WEEKS)
    workouts, workout_id, session = [], first_workout_id, 0

    for week in range(WEEKS + 1):
        for weekday in schedule:
            day = start + timedelta(weeks=week, days=weekday)
            if day > today or rng.random() < SKIP_CHANCE:
                continue
            day_name, muscles = rotation[session % len(rotation)]
            session += 1

            picks_per_muscle = 2 if len(muscles) <= 3 else 1
            chosen = []
            for muscle in muscles:
                options = favorites[muscle]
                chosen += options[:picks_per_muscle] if picks_per_muscle == 2 else [rng.choice(options)]

            sets, set_number = [], 1
            for exercise_id, ex in chosen[:6]:
                weight = working_weight(ex, user["level"], week)
                for _ in range(rng.randint(3, 4)):
                    sets.append((set_number, exercise_id, rng.randint(ex.rep_lo, ex.rep_hi), weight))
                    set_number += 1

            note = f"{day_name} day"
            if rng.random() < 0.4:
                note += f" - {rng.choice(NOTES)}"
            workouts.append(
                {"workout_id": workout_id, "user_id": user["user_id"], "date": day,
                 "notes": note, "sets": sets, "week": week}
            )
            workout_id += 1
    return workouts


def make_activities(rng, user, today):
    """Cardio/other activities over the same period, for the Mongo side."""
    start = monday_on_or_before(today) - timedelta(weeks=WEEKS)
    types = list(ACTIVITY_WEIGHTS)
    activities = []
    for _ in range(rng.randint(6, 16)):
        kind = rng.choices(types, weights=[ACTIVITY_WEIGHTS[t] for t in types])[0]
        lo, hi = ACTIVITY_DURATIONS[kind]
        day = start + timedelta(days=rng.randint(0, (today - start).days))
        activities.append(
            {"userId": user["user_id"], "type": kind,
             "date": datetime.combine(day, time.min), "durationMin": rng.randint(lo, hi)}
        )
    return activities


def make_feed(rng, user, workouts, activities):
    """Feed entries derived from the data: PRs, streaks and logged activities."""
    feed, best = [], {}
    names = {i: ex.name for i, ex in enumerate(EXERCISES, start=1)}

    for w in workouts:
        heaviest = {}
        for _, exercise_id, _, weight in w["sets"]:
            heaviest[exercise_id] = max(heaviest.get(exercise_id, 0), weight)
        gains = {}
        for exercise_id, weight in heaviest.items():
            if exercise_id in best and weight > best[exercise_id]:
                gains[exercise_id] = weight - best[exercise_id]
            best[exercise_id] = max(best.get(exercise_id, 0), weight)
        if gains:
            top = max(gains, key=gains.get)
            feed.append(
                {"userId": user["user_id"], "kind": "pr",
                 "createdAt": at_time(w["date"], rng, 17, 20),
                 "payload": {"exercise": names[top], "weight": heaviest[top]}}
            )

    by_week = defaultdict(list)
    for w in workouts:
        by_week[w["week"]].append(w["date"])
    streak = 0
    for week in range(WEEKS + 1):
        streak = streak + 1 if len(by_week[week]) >= STREAK_MIN_WORKOUTS else 0
        if streak in STREAK_MILESTONES:
            feed.append(
                {"userId": user["user_id"], "kind": "streak",
                 "createdAt": at_time(max(by_week[week]), rng, 20, 21),
                 "payload": {"weeks": streak}}
            )

    for a in activities:
        feed.append(
            {"userId": user["user_id"], "kind": "activity",
             "createdAt": at_time(a["date"].date(), rng, 6, 20),
             "payload": {"type": a["type"], "durationMin": a["durationMin"]}}
        )
    return feed


def generate(today=None):
    today = today or date.today()
    rng = random.Random(SEED)
    Faker.seed(SEED)
    fake = Faker()

    users = make_users(rng, fake)
    workouts, activities, feed = [], [], []
    for user in users:
        user_workouts = make_workouts(rng, user, today, len(workouts) + 1)
        user_activities = make_activities(rng, user, today)
        workouts += user_workouts
        activities += user_activities
        feed += make_feed(rng, user, user_workouts, user_activities)
    return {"users": users, "workouts": workouts, "activities": activities, "feed": feed}


def load_mysql(data):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import sql

    conn = sql.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in ("workout_set", "workout", "exercise", "muscle_group", "`user`"):
            cur.execute(f"TRUNCATE TABLE {table}")
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")

        muscle_ids = {name: i for i, name in enumerate(MUSCLES, start=1)}
        cur.executemany(
            "INSERT INTO muscle_group (muscle_group_id, name) VALUES (%s, %s)",
            [(i, name) for name, i in muscle_ids.items()],
        )
        cur.executemany(
            "INSERT INTO exercise (exercise_id, name, equipment, primary_muscle_id) VALUES (%s, %s, %s, %s)",
            [(i, ex.name, ex.equipment, muscle_ids[ex.muscle]) for i, ex in enumerate(EXERCISES, start=1)],
        )
        cur.executemany(
            "INSERT INTO `user` (user_id, username, display_name) VALUES (%s, %s, %s)",
            [(u["user_id"], u["username"], u["display_name"]) for u in data["users"]],
        )
        cur.executemany(
            "INSERT INTO workout (workout_id, user_id, workout_date, notes) VALUES (%s, %s, %s, %s)",
            [(w["workout_id"], w["user_id"], w["date"], w["notes"]) for w in data["workouts"]],
        )
        cur.executemany(
            "INSERT INTO workout_set (workout_id, set_number, exercise_id, reps, weight_lb) "
            "VALUES (%s, %s, %s, %s, %s)",
            [(w["workout_id"], n, ex_id, reps, weight)
             for w in data["workouts"] for n, ex_id, reps, weight in w["sets"]],
        )
        conn.commit()
    finally:
        conn.close()


def load_mongo(data):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import mongo

    db = mongo.get_db()
    missing = {"activities", "feed"} - set(db.list_collection_names())
    if missing:
        sys.exit(f"Mongo collections {sorted(missing)} don't exist. Run db/mongo_init.js first "
                 "so the validators and indexes are in place.")

    db.activities.delete_many({})
    db.feed.delete_many({})
    db.activities.insert_many(data["activities"])
    db.feed.insert_many(data["feed"])


def summarize(data):
    sets = sum(len(w["sets"]) for w in data["workouts"])
    print(f"users:      {len(data['users'])}")
    print(f"workouts:   {len(data['workouts'])}")
    print(f"sets:       {sets}")
    print(f"activities: {len(data['activities'])}")
    print("feed:       " + ", ".join(f"{k}={v}" for k, v in sorted(Counter(f["kind"] for f in data["feed"]).items())))
    print("\nuser  username              split            days  level  workouts")
    for u in data["users"]:
        count = sum(1 for w in data["workouts"] if w["user_id"] == u["user_id"])
        print(f"{u['user_id']:<5} {u['username']:<20}  {u['split']:<15}  {u['days']:<4}  {u['level']:<5}  {count}")


def already_seeded():
    """True if both databases already hold data (MySQL users and Mongo activities)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import mongo
    import sql

    conn = sql.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM `user`")
        has_users = cur.fetchone()[0] > 0
    finally:
        conn.close()
    return has_users and mongo.get_db().activities.count_documents({}) > 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="generate and summarize only")
    parser.add_argument(
        "--if-empty", action="store_true",
        help="do nothing if the databases already have data (used by docker compose on every start)",
    )
    args = parser.parse_args()

    if args.if_empty and not args.dry_run and already_seeded():
        print("Databases already contain data; skipping seed. (Run without --if-empty to reset.)")
        return

    data = generate()
    summarize(data)
    if args.dry_run:
        print("\nDry run: nothing written.")
        return
    load_mysql(data)
    load_mongo(data)
    print("\nSeeded MySQL and MongoDB.")


if __name__ == "__main__":
    main()
