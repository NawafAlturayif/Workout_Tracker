import os
from datetime import datetime, time, timezone

from bson import Int32
from pymongo import MongoClient

_client = None


def get_db():
    """Return the workout database, creating the client on first use."""
    global _client
    if _client is None:
        _client = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27017"))
    return _client[os.environ.get("MONGO_DATABASE", "workout")]


def log_activity(user_id, type, activity_date, duration_min):
    """Log a non-lifting activity (run, ride, swim or climb). Returns the new _id.

    activity_date may be a date or datetime; it is stored as a BSON date.
    The collection validator rejects an unknown type or a duration below 1
    by raising pymongo.errors.WriteError.
    """
    if not isinstance(activity_date, datetime):
        activity_date = datetime.combine(activity_date, time.min)
    doc = {
        "userId": Int32(user_id),  # validator requires int32, not the default double
        "type": type,
        "date": activity_date,
        "durationMin": duration_min,
    }
    return get_db().activities.insert_one(doc).inserted_id


def add_feed(user_id, kind, payload):
    """Add an entry to the feed (kind: pr, streak or activity). Returns the new _id.

    payload is a dict of whatever the entry needs to display, e.g.
    {"exercise": "Bench Press", "weight": 225.0}. createdAt is set to now (UTC).
    """
    doc = {
        "userId": Int32(user_id),
        "kind": kind,
        "createdAt": datetime.now(timezone.utc),
        "payload": payload,
    }
    return get_db().feed.insert_one(doc).inserted_id


def recent_activities(user_id, limit=20):
    """A user's most recent activities, newest first, as a list of dicts.

    Uses the user_recent index (userId, date desc), so no in-memory sort.
    """
    cursor = (
        get_db()
        .activities.find({"userId": Int32(user_id)}, {"_id": 0})
        .sort("date", -1)
        .limit(limit)
    )
    return list(cursor)


def feed(user_id, limit=20):
    """A user's feed entries (PRs, streaks, activities), newest first, as dicts.

    Uses the user_feed index (userId, createdAt desc), so no in-memory sort.
    """
    cursor = (
        get_db()
        .feed.find({"userId": Int32(user_id)}, {"_id": 0})
        .sort("createdAt", -1)
        .limit(limit)
    )
    return list(cursor)


def totals_by_type(user_id):
    """Activity count and total minutes per type, most minutes first.

    Returns dicts with type, sessions and minutes. Types the user has never
    logged are not included.
    """
    pipeline = [
        {"$match": {"userId": Int32(user_id)}},
        {
            "$group": {
                "_id": "$type",
                "sessions": {"$sum": 1},
                "minutes": {"$sum": "$durationMin"},
            }
        },
        {"$sort": {"minutes": -1, "_id": 1}},
        {"$project": {"_id": 0, "type": "$_id", "sessions": 1, "minutes": 1}},
    ]
    return list(get_db().activities.aggregate(pipeline))


def weekly_minutes(user_id):
    """Total activity minutes per week, oldest week first.

    Returns dicts with week_start (the Monday of that week, as a datetime) and
    minutes. Weeks with no activities are not included. Needs MongoDB 5.0+
    for $dateTrunc.
    """
    pipeline = [
        {"$match": {"userId": Int32(user_id)}},
        {
            "$group": {
                "_id": {
                    "$dateTrunc": {
                        "date": "$date",
                        "unit": "week",
                        "startOfWeek": "monday",
                    }
                },
                "minutes": {"$sum": "$durationMin"},
            }
        },
        {"$sort": {"_id": 1}},
        {"$project": {"_id": 0, "week_start": "$_id", "minutes": 1}},
    ]
    return list(get_db().activities.aggregate(pipeline))
