import os
from contextlib import contextmanager

import mysql.connector
from mysql.connector.constants import ClientFlag


def get_connection():
    """Open a new connection to the workout database."""
    return mysql.connector.connect(
        host=os.environ.get("MYSQL_HOST", "localhost"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ.get("MYSQL_USER", "root"),
        password=os.environ.get("MYSQL_PASSWORD", ""),
        database=os.environ.get("MYSQL_DATABASE", "workout"),
        client_flags=[ClientFlag.FOUND_ROWS],
    )


@contextmanager
def get_cursor(dictionary=False):
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=dictionary)
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
    finally:
        conn.close()


def get_history(user_id, start, end, search=""):
    query = """
        SELECT w.workout_date AS date, w.workout_id, s.set_number, e.name AS exercise,
               m.name AS muscle, s.reps, s.weight_lb AS weight, w.notes
        FROM workout w
        JOIN workout_set s  ON s.workout_id = w.workout_id
        JOIN exercise e     ON e.exercise_id = s.exercise_id
        JOIN muscle_group m ON m.muscle_group_id = e.primary_muscle_id
        WHERE w.user_id = %s AND w.workout_date BETWEEN %s AND %s AND e.name LIKE %s
        ORDER BY w.workout_date DESC, w.workout_id DESC, s.set_number
    """
    with get_cursor(dictionary=True) as cur:
        cur.execute(query, ((user_id, start, end, f"%{search}%")))
        return cur.fetchall()


def users():
    query = "SELECT user_id, username, display_name FROM user ORDER BY display_name"
    with get_cursor(dictionary=True) as cur:
        cur.execute(query)
        return cur.fetchall()


def user_exists(user_id):
    with get_cursor() as cur:
        cur.execute("SELECT 1 FROM user WHERE user_id = %s", (user_id,))
        return cur.fetchone() is not None


def categories():
    with get_cursor() as cur:
        cur.execute("SELECT name FROM muscle_group ORDER BY name")
        return [name for (name,) in cur.fetchall()]


def exercises():
    query = """
        SELECT e.exercise_id, e.name, e.equipment, m.name AS muscle
        FROM exercise e
        JOIN muscle_group m ON m.muscle_group_id = e.primary_muscle_id
        ORDER BY m.name, e.name
    """
    with get_cursor(dictionary=True) as cur:
        cur.execute(query)
        return cur.fetchall()


def best_weights(user_id):
    query = """
        SELECT s.exercise_id, MAX(s.weight_lb) AS best_weight
        FROM workout w
        JOIN workout_set s ON s.workout_id = w.workout_id
        WHERE w.user_id = %s
        GROUP BY s.exercise_id
    """
    with get_cursor() as cur:
        cur.execute(query, (user_id,))
        return {exercise_id: best for exercise_id, best in cur.fetchall()}


def summary(user_id):
    query = """
        SELECT COUNT(DISTINCT w.workout_id)             AS workouts,
               COUNT(s.set_number)                      AS sets,
               COALESCE(SUM(s.reps * s.weight_lb), 0)   AS volume,
               MAX(w.workout_date)                      AS last_workout
        FROM workout w
        LEFT JOIN workout_set s ON s.workout_id = w.workout_id
        WHERE w.user_id = %s
    """
    with get_cursor(dictionary=True) as cur:
        cur.execute(query, (user_id,))
        return cur.fetchone()


def volume_by_week(user_id, category=None):
    """Weekly volume per muscle group (category), oldest week first.

    Returns dicts with week_start (the Monday), category and volume. Pass a
    category name to keep only that muscle group; None keeps all of them.
    """
    query = """
        SELECT DATE_SUB(w.workout_date, INTERVAL WEEKDAY(w.workout_date) DAY) AS week_start,
               m.name                                                         AS category,
               SUM(s.reps * s.weight_lb)                                      AS volume
        FROM workout w
        JOIN workout_set s  ON s.workout_id = w.workout_id
        JOIN exercise e     ON e.exercise_id = s.exercise_id
        JOIN muscle_group m ON m.muscle_group_id = e.primary_muscle_id
        WHERE w.user_id = %s AND (%s IS NULL OR m.name = %s)
        GROUP BY week_start, m.name
        ORDER BY week_start, m.name
    """
    with get_cursor(dictionary=True) as cur:
        cur.execute(query, (user_id, category, category))
        return cur.fetchall()


def muscle_group_volume(user_id):
    query = """
        SELECT m.name                   AS muscle,
               COUNT(*)                 AS sets,
               SUM(s.reps * s.weight_lb) AS volume
        FROM workout w
        JOIN workout_set s  ON s.workout_id = w.workout_id
        JOIN exercise e     ON e.exercise_id = s.exercise_id
        JOIN muscle_group m ON m.muscle_group_id = e.primary_muscle_id
        WHERE w.user_id = %s
        GROUP BY m.muscle_group_id, m.name
        ORDER BY volume DESC, m.name
    """
    with get_cursor(dictionary=True) as cur:
        cur.execute(query, (user_id,))
        return cur.fetchall()


def personal_bests(user_id):
    query = """
        SELECT e.name AS exercise, m.name AS muscle, MAX(s.weight_lb) AS best_weight
        FROM workout w
        JOIN workout_set s  ON s.workout_id = w.workout_id
        JOIN exercise e     ON e.exercise_id = s.exercise_id
        JOIN muscle_group m ON m.muscle_group_id = e.primary_muscle_id
        WHERE w.user_id = %s
        GROUP BY e.exercise_id, e.name, m.name
        ORDER BY best_weight DESC, e.name
    """
    with get_cursor(dictionary=True) as cur:
        cur.execute(query, (user_id,))
        return cur.fetchall()


def leaderboard(limit=10):
    query = """
        SELECT u.username, u.display_name,
               COUNT(DISTINCT w.workout_id) AS workouts,
               SUM(s.reps * s.weight_lb)    AS volume
        FROM user u
        JOIN workout w     ON w.user_id = u.user_id
        JOIN workout_set s ON s.workout_id = w.workout_id
        GROUP BY u.user_id, u.username, u.display_name
        ORDER BY volume DESC, u.username
        LIMIT %s
    """
    with get_cursor(dictionary=True) as cur:
        cur.execute(query, (limit,))
        return cur.fetchall()


def create_workout(user_id, workout_date, sets, notes=None):
    workout_query = "INSERT INTO workout (user_id, workout_date, notes) VALUES (%s, %s, %s)"
    set_query = """
        INSERT INTO workout_set (workout_id, set_number, exercise_id, reps, weight_lb)
        VALUES (%s, %s, %s, %s, %s)
    """
    with get_cursor() as cur:
        cur.execute(workout_query, (user_id, workout_date, notes))
        workout_id = cur.lastrowid
        rows = [
            (workout_id, number, exercise_id, reps, weight_lb)
            for number, (exercise_id, reps, weight_lb) in enumerate(sets, start=1)
        ]
        cur.executemany(set_query, rows)
        return workout_id


def update_set(workout_id, set_number, reps, weight_lb):
    query = """
        UPDATE workout_set
        SET reps = %s, weight_lb = %s
        WHERE workout_id = %s AND set_number = %s
    """
    with get_cursor() as cur:
        cur.execute(query, (reps, weight_lb, workout_id, set_number))
        return cur.rowcount == 1


def delete_set(workout_id, set_number):
    query = "DELETE FROM workout_set WHERE workout_id = %s AND set_number = %s"
    with get_cursor() as cur:
        cur.execute(query, (workout_id, set_number))
        return cur.rowcount == 1


def delete_workout(workout_id):
    query = "DELETE FROM workout WHERE workout_id = %s"
    with get_cursor() as cur:
        cur.execute(query, (workout_id,))
        return cur.rowcount == 1
