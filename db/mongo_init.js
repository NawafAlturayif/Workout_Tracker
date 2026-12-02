db = db.getSiblingDB("workout");

db.createCollection("activities", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "type", "date", "durationMin"],
      properties: {
        userId: { bsonType: "int" },
        type: { enum: ["run", "ride", "swim", "climb"] },
        date: { bsonType: "date" },
        durationMin: { bsonType: ["int", "double"], minimum: 1 },
      },
    },
  },
});

db.createCollection("feed", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "kind", "createdAt", "payload"],
      properties: {
        userId: { bsonType: "int" },
        kind: { enum: ["pr", "streak", "activity"] },
        createdAt: { bsonType: "date" },
        payload: { bsonType: "object" },
      },
    },
  },
});

db.activities.createIndex({ userId: 1, date: -1 }, { name: "user_recent" });
db.feed.createIndex({ userId: 1, createdAt: -1 }, { name: "user_feed" });
