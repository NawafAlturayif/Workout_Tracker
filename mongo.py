import os
from datetime import datetime, time, timezone

from bson import Int32
from pymongo import MongoClient

_client = None


def get_db():
    global _client
    if _client is None:
        _client = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27017"))
    return _client[os.environ.get("MONGO_DATABASE", "workout")]


def log_activity(user_id, type, activity_date, duration_min, details=None):
    if not isinstance(activity_date, datetime):
        activity_date = datetime.combine(activity_date, time.min)
    doc = {
        "userId": Int32(user_id),  # validator requires int32, not the default double
        "type": type,
        "date": activity_date,
        "durationMin": duration_min,
    }
    if details:
        doc["details"] = details
    return get_db().activities.insert_one(doc).inserted_id


def add_feed(user_id, kind, payload):
    doc = {
        "userId": Int32(user_id),
        "kind": kind,
        "createdAt": datetime.now(timezone.utc),
        "payload": payload,
    }
    return get_db().feed.insert_one(doc).inserted_id


def recent_activities(user_id, limit=20):

    cursor = (
        get_db()
        .activities.find({"userId": Int32(user_id)}, {"_id": 0})
        .sort("date", -1)
        .limit(limit)
    )
    return list(cursor)


def feed(user_id, limit=20):

    cursor = (
        get_db()
        .feed.find({"userId": Int32(user_id)}, {"_id": 0})
        .sort("createdAt", -1)
        .limit(limit)
    )
    return list(cursor)


def totals_by_type(user_id):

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
