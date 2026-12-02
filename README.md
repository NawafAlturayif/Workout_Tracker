# Workout Tracker

A full-stack workout tracking app for CS 4400 (Phase IV). Users log lifting workouts and other activities (runs, rides, swims, climbs), browse and edit their history, see a dashboard of charts and rankings, and get a feed of personal records and streaks.

- **Frontend and application logic:** Streamlit (Python)
- **Relational data (MySQL 8.4):** users, exercises, workouts and sets
- **Non-relational data (MongoDB 7):** activities and the feed

## Quick start (Docker)

You only need **Docker Desktop** (or Docker Engine with the Compose plugin). No other setup is required.

```bash
docker compose -f Docker/docker-compose.yml up --build
```

Then open **http://localhost:8501**.

This one command:

1. starts MySQL and loads `db/schema.sql`,
2. starts MongoDB and runs `db/mongo_init.js` (collections, validators, indexes),
3. runs `db/seed.py` once both databases are healthy, and
4. starts the app.

The first run downloads the database images, so it needs internet access and takes a few minutes. Wait for the `app-1` log line `You can now view your Streamlit app in your browser`.

| Needed | Details |
|---|---|
| Free ports | `8501` (app), `3307` (MySQL), `27018` (MongoDB) |
| Stop | `docker compose -f Docker/docker-compose.yml down` (keeps data) |
| Reset to fresh sample data | `docker compose -f Docker/docker-compose.yml down -v`, then `up --build` again |

Restarting keeps anything you have logged: the seed step skips itself when data already exists (`--if-empty`).

### Sample data

The seed script loads 8 users with about 12 weeks of history: about 400 workouts, 6,500 sets, 85 activities and 360 feed entries. It is deterministic, and dates are relative to the day it first runs. In the app's sidebar, choose **Demo Lifter (@demo)** for a user with plenty of data.

### Connecting database tools

| Database | Connection |
|---|---|
| MySQL | host `127.0.0.1`, port `3307`, user `root`, password `workout`, schema `workout` |
| MongoDB | `mongodb://localhost:27018`, database `workout` (no authentication) |

These are throwaway credentials for a local demo.

## Running without Docker

Requirements: Python 3.11, MySQL 8.0.16 or newer (needed for `CHECK` constraints; 8.4 is used in Docker), MongoDB 5.0 or newer (needed for `$dateTrunc`; 7 is used in Docker).

```bash
pip install -r Docker/requirements.txt

mysql -u root -p -e "CREATE DATABASE workout"
mysql -u root -p workout < db/schema.sql
mongosh --file db/mongo_init.js

python db/seed.py        # loads the sample data (empties the tables first)
streamlit run app.py
```

Connection settings come from environment variables; the defaults suit a local install:

| Variable | Default |
|---|---|
| `MYSQL_HOST` / `MYSQL_PORT` | `localhost` / `3306` |
| `MYSQL_USER` / `MYSQL_PASSWORD` | `root` / empty |
| `MYSQL_DATABASE` | `workout` |
| `MONGO_URI` | `mongodb://localhost:27017` |
| `MONGO_DATABASE` | `workout` |

## Project layout

```
app.py                  Streamlit UI (the four tabs); calls only sql.py and mongo.py
sql.py                  All MySQL queries and writes
mongo.py                All MongoDB reads and writes
db/schema.sql           MySQL tables, keys, constraints, indexes
db/mongo_init.js        MongoDB collections, validators, indexes
db/seed.py              Generates and loads sample data into both databases
Docker/                 Dockerfile, docker-compose.yml, requirements.txt
```

## How to find each component

The app has a sidebar (choose a **user** and a **date range**) and four tabs: **Log**, **History**, **Dashboard**, **Activity & feed**. The date range applies to the History tab only.

### 1. Connected SQL data (3+ related tables)

| Where in the app | Function | Tables joined |
|---|---|---|
| History tab, the table of sets | `sql.get_history` | `workout`, `workout_set`, `exercise`, `muscle_group` |
| Dashboard, "Weekly volume" chart | `sql.volume_by_week` | same four |
| Dashboard, "Volume by muscle group" | `sql.muscle_group_volume` | same four |
| Dashboard, "Personal bests" | `sql.personal_bests` | same four |
| Dashboard, "Leaderboard" | `sql.leaderboard` | `user`, `workout`, `workout_set` |

The summary cards at the top of the Dashboard come from `sql.summary`.

### 2. NoSQL and indexing

The MongoDB database `workout` has two collections, `activities` and `feed`, defined in `db/mongo_init.js`, each with a secondary index:

| Collection | Index | Access pattern | Function | Where in the app |
|---|---|---|---|---|
| `activities` | `user_recent` on `{ userId: 1, date: -1 }` | a user's latest activities | `mongo.recent_activities` | Activity & feed, "Recent activities" |
| `feed` | `user_feed` on `{ userId: 1, createdAt: -1 }` | a user's latest feed entries | `mongo.feed` | Activity & feed, "Feed" |

Two aggregations also read `activities` (filtering on `userId` first): `mongo.totals_by_type` and `mongo.weekly_minutes`, shown as the charts under "Activity summary".

**To see the index in use**, run these `explain` commands (with Docker):

```bash
# With the index: the plan is LIMIT <- FETCH <- IXSCAN(user_recent), with no SORT stage
docker compose -f Docker/docker-compose.yml exec mongo mongosh workout --eval \
  'db.activities.find({userId: 1}).sort({date: -1}).limit(20).explain("executionStats")'

# Forcing a collection scan for comparison: SORT <- COLLSCAN, and totalDocsExamined is the whole collection
docker compose -f Docker/docker-compose.yml exec mongo mongosh workout --eval \
  'db.activities.find({userId: 1}).sort({date: -1}).limit(20).hint({$natural: 1}).explain("executionStats")'

# The feed index
docker compose -f Docker/docker-compose.yml exec mongo mongosh workout --eval \
  'db.feed.find({userId: 1}).sort({createdAt: -1}).limit(20).explain("executionStats")'
```

In the output, compare `winningPlan`, `totalKeysExamined` and `totalDocsExamined` between the indexed and forced-scan versions.

### 3. Dynamic interaction (user input changes the result)

| Where | Input | What changes |
|---|---|---|
| Sidebar | User | every tab reloads for that user |
| History tab | Search box, plus the sidebar date range | the table of sets (`sql.get_history`) |
| Dashboard | Category dropdown | the weekly volume chart (`sql.volume_by_week`) |
| Activity & feed | "How many to show" slider | the recent activities table |
| Activity & feed | Feed "Show" filter | the feed entries (All, PRs, Streaks, Activities) |
| Activity & feed | Activity type dropdown | the fields in the log-activity form |

### 4. Database updates reflected elsewhere in the app

| Action | Where | Then see it in |
|---|---|---|
| Save a workout (`sql.create_workout`) | Log tab | History table; Dashboard summary cards, weekly volume chart, muscle group chart, leaderboard |
| Beat a previous best weight | Log tab | a new PR entry in Activity & feed, "Feed" (`mongo.add_feed`); the Dashboard's Personal bests |
| Edit a set (`sql.update_set`) | History tab, "Edit a set" | the History table and Dashboard figures |
| Delete a set or a whole workout (`sql.delete_set`, `sql.delete_workout`) | History tab | the History table and Dashboard figures |
| Log an activity (`mongo.log_activity`) | Activity & feed, "Log an activity" | "Recent activities" and the "Activity summary" charts |

A new lift counts as a PR only if the user has a previous best for that exercise and the new weight is heavier. A first-ever lift does not count.

## Requirement map

### SQL database (`db/schema.sql`, `sql.py`)

| Requirement | Where |
|---|---|
| 5 entities with keys, relationships and constraints | `user`, `muscle_group`, `exercise`, `workout`, `workout_set` in `db/schema.sql` (primary keys, foreign keys, `UNIQUE`, `ENUM`, `CHECK`, composite key on `workout_set`) |
| Sample data | `db/seed.py` |
| Operations over 3+ tables | the functions in section 1 above |
| Aggregation, summary, ranking | `summary`, `volume_by_week`, `muscle_group_volume`, `personal_bests` (`MAX`), `leaderboard` (ranked by total volume) |
| Create, update, delete from the app | `create_workout` (Log tab); `update_set`, `delete_set`, `delete_workout` (History tab) |
| User-controlled queries | History search and date range; Dashboard category filter |

### NoSQL database (`db/mongo_init.js`, `mongo.py`)

| Requirement | Where |
|---|---|
| 2 collections | `activities`, `feed` |
| Seed data | `db/seed.py` (`load_mongo`) |
| 2 access patterns | recent activities per user; feed per user (table in section 2) |
| App features that read and write | read: Activity & feed tab; write: "Log an activity" form (`log_activity`) and PR detection on the Log tab (`add_feed`) |
| Secondary index and its diagnostics | `user_recent` and `user_feed`; `explain` commands in section 2 |

### Dynamic outputs

Charts, tables and rankings drawn from live database queries: the Dashboard (SQL, 3 or more tables), the History table (SQL), and the Activity & feed charts, tables and feed (MongoDB). Section 3 lists the inputs that change them.

## Troubleshooting

| Problem | Fix |
|---|---|
| "port is already allocated" | Another program is using `8501`, `3307` or `27018`. Stop it, or change the left-hand port numbers in `Docker/docker-compose.yml`. |
| Docker commands fail with an internal API error | Restart Docker Desktop. If a VPN is active, disconnect it first, then restart Docker Desktop. |
| App shows "Could not load users from MySQL" | The databases are still starting. Wait for the `mysql` and `mongo` containers to report `healthy` (`docker compose -f Docker/docker-compose.yml ps`). |
| Charts look empty or stale | The sample data is dated relative to the day it was first loaded. Run `down -v`, then `up --build` for fresh data. |
| Check what the containers are doing | `docker compose -f Docker/docker-compose.yml logs seed` (or `app`, `mysql`, `mongo`) |
